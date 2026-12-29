"""Phiếu xuất kho theo đơn bán: UC-01.3, BR-02, BR-24."""
import re
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

import pytest

from app.extensions import db
from app.modules.documents.models import StockDocument
from app.modules.orders.models import Order
from app.modules.warehouses.models import Stock


@pytest.fixture
def ids(make_user, make_category, make_product, make_warehouse, make_order):
    """Đơn bán DB-0001 đã duyệt, cần 3 nước suối và 2 trà đá. Trả về id của từng thứ."""
    user = make_user("lan")
    drinks = make_category("Đồ uống")
    water, tea = make_product("NUOC01", drinks, name="Nước suối"), make_product("TRA01", drinks, name="Trà đá")
    return {
        "user": user, "water": water, "tea": tea, "warehouse": make_warehouse(),
        "sales": make_order("DB-0001", user, {water: (3, 5000), tea: (2, 3000)}, status="approved"),
    }


@pytest.fixture
def make_export(ids, make_document):
    """Trả về một hàm tạo phiếu xuất cho đơn DB-0001."""
    def _make_export(code="PX-0001", **fields):
        return make_document(code, ids["user"], ids["warehouse"], {ids["water"]: (3, 5000), ids["tea"]: (2, 3000)},
                             sales_order_id=ids["sales"], **fields)
    return _make_export


@pytest.fixture
def get_exports(app):
    """Trả về một hàm đọc mọi phiếu xuất thành dict dễ so sánh."""
    def _get_exports():
        with app.app_context():
            return [
                {
                    "code": d.code, "status": d.status, "order_id": d.sales_order_id, "note": d.note,
                    "creator": d.creator.username,
                    "lines": {line.product_id: (line.quantity, line.unit_price) for line in d.lines},
                }
                for d in db.session.scalars(
                    db.select(StockDocument).where(StockDocument.type == "export").order_by(StockDocument.id))
            ]
    return _get_exports


def flash_error(page):
    """Câu báo lỗi trên trang. Không tìm cả trang, vì trang chi tiết đơn vốn đã liệt kê mã phiếu."""
    [message] = re.findall(r"flash--error.*?</", page, re.DOTALL)
    return message


def new_url(order_id):
    return f"/documents/new/export?order={order_id}"


# ---- Trang lập phiếu ----

def test_tc132_form_shows_order_lines_and_shortage(staff_client, ids, make_stock):
    """Trà đá chưa từng nhập kho nên thiếu cả 2. Vẫn mở được form, tới lúc duyệt mới chặn (BR-02)."""
    make_stock(ids["water"], ids["warehouse"], 3)       # vừa đủ
    assert new_url(ids["sales"]) in staff_client.get(f"/orders/{ids['sales']}").text

    page = staff_client.get(new_url(ids["sales"])).text

    cells = [re.sub(r"<[^>]+>|\s+", " ", cell).strip() for cell in re.findall(r"<td>(.*?)</td>", page, re.DOTALL)]
    assert cells == ["Nước suối NUOC01", "3 hộp", "3", "–", "Trà đá TRA01", "2 hộp", "0", "Thiếu 2"]
    assert "Kho chưa đủ hàng" in page

    make_stock(ids["tea"], ids["warehouse"], 5)
    assert "Kho chưa đủ hàng" not in staff_client.get(new_url(ids["sales"])).text


@pytest.mark.parametrize("status", ["pending", "shipped", "cancelled"])
def test_tc133_only_approved_sales_orders_can_ship(staff_client, ids, make_order, status):
    """BR-24"""
    order_id = make_order("DB-0009", ids["user"], {ids["water"]: (1, 5000)}, status=status)

    assert new_url(order_id) not in staff_client.get(f"/orders/{order_id}").text
    assert "không xuất được" in flash_error(staff_client.get(new_url(order_id), follow_redirects=True).text)


def test_tc134_purchase_orders_cannot_ship(staff_client, ids, make_order, make_supplier):
    order_id = make_order("DM-0009", ids["user"], {ids["water"]: (1, 5000)}, status="approved",
                          supplier_id=make_supplier("Lavie", "0123456789"))

    assert new_url(order_id) not in staff_client.get(f"/orders/{order_id}").text
    assert "không xuất được" in flash_error(staff_client.get(new_url(order_id), follow_redirects=True).text)


def test_tc135_order_with_pending_export_cannot_have_another(staff_client, ids, make_export):
    make_export("PX-0001", status="cancelled")          # phiếu đã hủy thì không tính
    assert new_url(ids["sales"]) in staff_client.get(f"/orders/{ids['sales']}").text
    assert staff_client.get(new_url(ids["sales"])).status_code == 200

    make_export("PX-0002")
    assert new_url(ids["sales"]) not in staff_client.get(f"/orders/{ids['sales']}").text
    assert "PX-0002" in flash_error(staff_client.get(new_url(ids["sales"]), follow_redirects=True).text)


def test_tc136_login_and_valid_order_are_required(client, staff_client, ids):
    assert client.get(new_url(ids["sales"])).location.startswith("/login")
    for value in ["999999", "abc", ""]:
        assert staff_client.get(new_url(value)).status_code == 404


def test_tc137_query_count_does_not_grow(staff_client, ids, make_category, make_product, make_order, count_queries):
    def count(order_id):
        with count_queries() as queries:
            assert staff_client.get(new_url(order_id)).status_code == 200
        return len(queries)

    sweets = make_category("Bánh kẹo")
    products = [make_product(f"BK{number}", sweets) for number in range(6)]
    few = make_order("DB-0002", ids["user"], {products[0]: (1, 5000)}, status="approved")
    many = make_order("DB-0003", ids["user"], {product: (1, 5000) for product in products}, status="approved")

    assert count(many) == count(few)


# ---- Lập phiếu ----

def test_tc141_export_copies_every_order_line(admin_client, app, ids, get_exports):
    """BR-24: xuất đủ số lượng trên đơn, gửi kèm số lượng khác thì cũng bị bỏ qua. BR-03: lập phiếu chưa đổi tồn."""
    response = admin_client.post(new_url(ids["sales"]), data={
        "note": "Giao buổi sáng", "product_id": ids["water"], "quantity": "1", "unit_price": "1",
    })

    [export] = get_exports()
    assert re.fullmatch(r"PX-\d{4,}", export.pop("code"))
    assert export == {
        "status": "pending", "order_id": ids["sales"], "note": "Giao buổi sáng", "creator": "admin",
        "lines": {ids["water"]: (3, Decimal("5000")), ids["tea"]: (2, Decimal("3000"))},
    }
    assert "flash--success" in admin_client.get(response.location).text
    assert "PX-" in admin_client.get("/activity-logs?action=create_document").text
    with app.app_context():
        assert db.session.get(Order, ids["sales"]).status == "approved"
        assert db.session.scalars(db.select(Stock)).all() == []


def test_tc142_order_is_checked_when_creating(staff_client, ids, make_order, make_export, get_exports):
    """Mở form lúc đơn còn hợp lệ, nhưng tới lúc bấm Lập phiếu thì đơn đã khác."""
    shipped = make_order("DB-0009", ids["user"], {ids["water"]: (1, 5000)}, status="shipped")
    assert "không xuất được" in flash_error(staff_client.post(new_url(shipped), follow_redirects=True).text)

    make_export("PX-0001")
    assert "PX-0001" in flash_error(staff_client.post(new_url(ids["sales"]), follow_redirects=True).text)

    assert [export["code"] for export in get_exports()] == ["PX-0001"]


def test_tc143_creating_locks_the_order(staff_client, ids, count_queries):
    """Phải là FOR UPDATE: với FOR SHARE, hai người cùng thấy "chưa có phiếu nào" rồi cùng lập."""
    with count_queries() as queries:
        staff_client.post(new_url(ids["sales"]))

    assert any("FROM orders" in q and "FOR UPDATE" in q for q in queries)


def test_tc144_concurrent_requests_create_one_export(make_user, login, ids, get_exports):
    """Hai người cùng bấm Lập phiếu cho một đơn: chỉ được một phiếu."""
    clients = []
    for name in ("mai", "nam"):
        make_user(name)
        clients.append(login(name))

    with ThreadPoolExecutor() as pool:
        list(pool.map(lambda client: client.post(new_url(ids["sales"])), clients))

    assert len(get_exports()) == 1


# ---- Sửa phiếu ----

def test_tc138_only_the_note_can_be_edited(admin_client, ids, make_export, get_exports):
    """BR-24: gửi kèm số lượng khác thì cũng bị bỏ qua."""
    document_id = make_export()
    url = f"/documents/{document_id}/edit"
    [before] = get_exports()
    assert "Sửa phiếu xuất PX-0001" in admin_client.get(url).text

    page = admin_client.post(url, follow_redirects=True, data={
        "note": " Giao   buổi sáng ", "product_id": ids["water"], "quantity": "99", "unit_price": "1",
    }).text

    assert "flash--success" in page
    assert "Chị Hoa" in page and "12 Lê Lợi" in page        # phiếu xuất phải có nơi giao hàng
    assert get_exports() == [before | {"note": "Giao buổi sáng"}]
    assert "PX-0001: ghi chú: trống → Giao buổi sáng" in admin_client.get("/activity-logs?action=update_document").text


def test_tc139_edit_rejects_long_note_and_skips_unchanged(admin_client, make_export, get_exports):
    url = f"/documents/{make_export()}/edit"
    before = get_exports()

    assert admin_client.post(url, data={"note": "x" * 501}).status_code == 400
    assert "Không có gì thay đổi" in admin_client.post(url, data={"note": ""}, follow_redirects=True).text

    assert get_exports() == before
    assert "PX-0001" not in admin_client.get("/activity-logs").text


@pytest.mark.parametrize("status", ["approved", "cancelled"])
def test_tc140_only_pending_exports_can_be_edited(staff_client, make_export, get_exports, status):
    """BR-01"""
    url = f"/documents/{make_export(status=status)}/edit"
    before = get_exports()

    for response in [staff_client.get(url, follow_redirects=True),
                     staff_client.post(url, data={"note": "Sửa"}, follow_redirects=True)]:
        assert "không còn chờ duyệt" in flash_error(response.text)
    assert get_exports() == before
