"""Đơn hàng: UC-03, BR-09, BR-10, BR-25."""
import re
from datetime import datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.modules.activity.models import ActivityLog
from app.modules.orders import services
from app.modules.orders.models import Order, OrderLine

RECIPIENT = {"recipient_name": "Chị Hoa", "recipient_phone": "0901234567", "shipping_address": "12 Lê Lợi"}
NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)
APPROVED = {"approved_by": None, "approved_at": NOW}


@pytest.fixture
def ids(make_user, make_category, make_product, make_supplier):
    """Dữ liệu nền để tạo đơn. Trả về id của từng thứ."""
    drinks = make_category("Đồ uống")
    return {
        "user": make_user("lan"),
        "supplier": make_supplier("Lavie", "0123456789"),
        "water": make_product("NUOC01", drinks, name="Nước suối", price=5000),
        "tea": make_product("TRA01", drinks, name="Trà đá", price=3000),
    }


def test_tc64_order_keeps_its_own_prices(app, ids):
    with app.app_context():
        order = Order(code="DB-0001", type="sales", created_by=ids["user"], **RECIPIENT)
        order.lines = [
            OrderLine(product_id=ids["water"], quantity=10, unit_price=Decimal("5000")),
            OrderLine(product_id=ids["tea"], quantity=2, unit_price=Decimal("3000")),
        ]
        db.session.add(order)
        db.session.commit()

        order.lines[0].product.price = Decimal("9000")      # sản phẩm tăng giá sau khi đặt
        db.session.commit()

        assert order.status == "pending"
        assert order.creator.username == "lan"
        assert order.total == Decimal("56000")

        order.lines.pop()                                   # bỏ một dòng khỏi đơn là xóa hẳn
        db.session.commit()
        assert db.session.scalar(db.select(db.func.count(OrderLine.id))) == 1


@pytest.mark.parametrize("constraint, fields", [
    ("ck_orders_status", {"type": "gift"}),                                         # loại đơn lạ
    ("ck_orders_status", {"type": "sales", "status": "completed", **APPROVED, **RECIPIENT}),    # của đơn mua
    ("ck_orders_purchase_fields", {"type": "purchase"}),                            # thiếu nhà cung cấp
    ("ck_orders_sales_fields", {"type": "sales", "recipient_name": "Chị Hoa"}),     # BR-25: thiếu SĐT, địa chỉ
    ("ck_orders_approved_status", {"type": "sales", "status": "approved", **RECIPIENT}),    # thiếu người duyệt
    ("ck_orders_approved_pair", {"type": "sales", "status": "cancelled", "approved_at": NOW, **RECIPIENT}),
])
def test_tc65_database_rejects_invalid_orders(app, ids, constraint, fields):
    if "approved_by" in fields:
        fields = fields | {"approved_by": ids["user"]}      # id thật chỉ có khi test chạy
    with app.app_context():
        db.session.add(Order(code="X-0001", created_by=ids["user"], **fields))
        with pytest.raises(IntegrityError) as error:
            db.session.commit()
        db.session.rollback()
    assert error.value.orig.diag.constraint_name == constraint


@pytest.mark.parametrize("constraint, lines", [
    ("ck_order_lines_quantity", [(0, 5000)]),
    ("ck_order_lines_unit_price", [(1, -1)]),
    ("uq_order_lines_product", [(1, 5000), (2, 5000)]),      # một sản phẩm hai dòng
])
def test_tc66_database_rejects_invalid_lines(app, ids, constraint, lines):
    with app.app_context():
        order = Order(code="DM-0001", type="purchase", supplier_id=ids["supplier"], created_by=ids["user"])
        order.lines = [
            OrderLine(product_id=ids["water"], quantity=quantity, unit_price=price)
            for quantity, price in lines
        ]
        db.session.add(order)
        with pytest.raises(IntegrityError) as error:
            db.session.commit()
        db.session.rollback()
    assert error.value.orig.diag.constraint_name == constraint


# ---- Danh sách, chi tiết ----

@pytest.fixture
def sample(ids, make_order):
    """Ba đơn mẫu, thêm id của chúng vào ids."""
    line = {ids["water"]: (10, 5000)}
    return ids | {
        "purchase": make_order("DM-0001", ids["user"], line, supplier_id=ids["supplier"]),
        "sales": make_order("DB-0002", ids["user"], line, recipient_name="Trần Đức"),
        "approved": make_order("DB-0003", ids["user"], line, recipient_name="Lê Mai", status="approved"),
    }


@pytest.mark.parametrize("query, expected", [
    ("", {"DM-0001", "DB-0002", "DB-0003"}),
    ("q=db-", {"DB-0002", "DB-0003"}),
    ("q=lavie", {"DM-0001"}),                      # tên nhà cung cấp
    ("q=tran duc", {"DB-0002"}),                   # tên người nhận, không dấu
    ("type=purchase", {"DM-0001"}),
    ("type=sales&status=approved", {"DB-0003"}),
    ("type=abc&status=xyz", {"DM-0001", "DB-0002", "DB-0003"}),     # giá trị lạ thì bỏ qua
])
def test_tc67_search_and_filter(staff_client, sample, query, expected):
    page = staff_client.get("/orders?" + query).text

    assert {code for code in ["DM-0001", "DB-0002", "DB-0003"] if code in page} == expected


def test_tc68_detail_shows_lines_and_total(client, staff_client, ids, make_order):
    lines = {ids["water"]: (10, 5000), ids["tea"]: (2, 3000)}
    order_id = make_order("DM-0001", ids["user"], lines, supplier_id=ids["supplier"])

    page = staff_client.get(f"/orders/{order_id}").text

    for text in ["DM-0001", "Lavie", "10 hộp", "50.000 đ", "56.000 đ"]:
        assert text in page
    assert staff_client.get("/orders/999999").status_code == 404
    for url in ["/orders", f"/orders/{order_id}", "/orders/new/sales", f"/orders/{order_id}/edit"]:
        assert client.get(url).location.startswith("/login")


def test_tc69_query_count_does_not_grow(
    staff_client, ids, make_supplier, make_category, make_product, make_order, count_queries
):
    def add(i):
        """Mỗi đơn một nhà cung cấp và một sản phẩm riêng; đơn 'to' có thêm một dòng nữa."""
        product_id = make_product(f"SP{i}", make_category(f"Nhóm {i}"))
        make_order(f"DM-{i}", ids["user"], {product_id: (1, 1)}, supplier_id=make_supplier(f"NCC {i}", f"999999999{i}"))
        big[product_id] = (1, 1)

    def count(url):
        with count_queries() as queries:
            assert staff_client.get(url).status_code == 200
        return len(queries)

    big = {}
    add(0)
    small_order = make_order("DB-0", ids["user"], dict(big))
    few = [count("/orders"), count(f"/orders/{small_order}")]
    for i in range(1, 6):
        add(i)
    big_order = make_order("DB-9", ids["user"], big)

    assert [count("/orders"), count(f"/orders/{big_order}")] == few


# ---- Tạo đơn ----

@pytest.fixture
def get_orders(app):
    """Trả về một hàm đọc mọi đơn thành dict dễ so sánh."""
    def _get_orders():
        with app.app_context():
            return [
                {
                    "code": order.code, "type": order.type, "status": order.status,
                    "supplier_id": order.supplier_id, "recipient_phone": order.recipient_phone,
                    "note": order.note, "creator": order.creator.username,
                    "approver": order.approver and order.approver.username, "approved_at": order.approved_at,
                    "lines": {line.product_id: (line.quantity, line.unit_price) for line in order.lines},
                }
                for order in db.session.scalars(db.select(Order).order_by(Order.id))
            ]
    return _get_orders


def purchase_form(ids, **changes):
    """Dữ liệu form đơn mua hợp lệ; truyền thêm ô nào thì ghi đè ô đó."""
    return {
        "supplier_id": ids["supplier"], "note": "",
        "product_id": [ids["water"], ids["tea"]], "quantity": ["10", "2"], "unit_price": ["4.000", "2500"],
    } | changes


def sales_form(ids, **changes):
    return RECIPIENT | {"product_id": ids["water"], "quantity": "3", "unit_price": "5.000"} | changes


def test_tc70_staff_can_create_purchase_order(staff_client, ids, get_orders):
    data = purchase_form(ids, product_id=[ids["water"], "", ids["tea"]], quantity=["10", "", "2"],
                         unit_price=["4.000", "", "2500"])       # dòng để trống thì bỏ qua

    response = staff_client.post("/orders/new/purchase", data=data)

    [order] = get_orders()
    assert response.status_code == 302
    assert order["code"].startswith("DM-")
    assert (order["type"], order["status"], order["creator"]) == ("purchase", "pending", "staff")
    assert order["supplier_id"] == ids["supplier"]
    assert order["lines"] == {ids["water"]: (10, Decimal("4000")), ids["tea"]: (2, Decimal("2500"))}


def test_tc71_create_sales_order_is_logged(admin_client, ids, get_orders):
    admin_client.post("/orders/new/sales", data=sales_form(ids, recipient_phone="090 123.4567"))

    [order] = get_orders()
    assert order["code"].startswith("DB-")
    assert order["recipient_phone"] == "0901234567"
    assert f"Tạo {order['code']}: 1 sản phẩm, tổng 15.000 đ" in admin_client.get("/activity-logs").text


@pytest.mark.parametrize("make_form, changes", [
    (purchase_form, {"supplier_id": ""}), (purchase_form, {"supplier_id": "999"}),
    (purchase_form, {"product_id": [], "quantity": [], "unit_price": []}),      # đơn không có sản phẩm
    (purchase_form, {"quantity": ["0", "2"]}), (purchase_form, {"quantity": ["1.5", "2"]}),
    (purchase_form, {"quantity": ["-1", "2"]}), (purchase_form, {"quantity": ["9999999999", "2"]}),
    (purchase_form, {"unit_price": ["", "1"]}), (purchase_form, {"unit_price": ["25.50", "1"]}),
    (purchase_form, {"unit_price": ["99999999999", "1"]}),
    (sales_form, {"product_id": ""}), (sales_form, {"product_id": "999"}),
    (sales_form, {"recipient_name": ""}), (sales_form, {"recipient_phone": "123"}),
    (sales_form, {"shipping_address": ""}), (sales_form, {"note": "x" * 501}),
])
def test_tc72_invalid_input_is_rejected(staff_client, ids, get_orders, make_form, changes):
    url = "/orders/new/" + ("purchase" if make_form is purchase_form else "sales")

    response = staff_client.post(url, data=make_form(ids, **changes))

    assert response.status_code == 400
    assert response.text.count('class="field__msg') == 1       # chỉ báo lỗi đúng chỗ nhập sai
    assert get_orders() == []


def test_tc73_unusable_choices_are_rejected(
    staff_client, ids, make_supplier, make_category, make_product, get_orders
):
    stopped = make_supplier("Cũ", "0999999999", status="stopped")
    old = make_product("CU01", make_category("Cũ"), name="Hàng cũ", status="discontinued")

    page = staff_client.get("/orders/new/purchase").text
    assert "Hàng cũ" not in page and f'value="{stopped}">Cũ' not in page

    for data, message in [
        (purchase_form(ids, supplier_id=stopped), "Cũ đã dừng hợp tác."),
        (purchase_form(ids, product_id=[ids["water"], old]), "Hàng cũ đã ngừng kinh doanh."),
        (purchase_form(ids, product_id=[ids["water"], ids["water"]]), "Nước suối đã có ở dòng trên."),
    ]:
        assert message in staff_client.post("/orders/new/purchase", data=data).text
    assert get_orders() == []


# ---- Sửa đơn ----

def test_tc74_edit_updates_lines(admin_client, ids, make_category, make_product, make_order, get_orders):
    cake = make_product("BANH01", make_category("Bánh"), name="Bánh quy")
    lines = {ids["water"]: (10, 4000), ids["tea"]: (2, 2500)}
    order_id = make_order("DM-0001", ids["user"], lines, supplier_id=ids["supplier"])

    # Nước suối đổi số lượng, bỏ trà đá, thêm bánh quy
    admin_client.post(f"/orders/{order_id}/edit", data=purchase_form(
        ids, note="Giao sớm", product_id=[ids["water"], cake], quantity=["12", "5"], unit_price=["4.000", "9000"],
    ))

    [order] = get_orders()
    assert order["lines"] == {ids["water"]: (12, Decimal("4000")), cake: (5, Decimal("9000"))}
    assert (order["note"], order["creator"]) == ("Giao sớm", "lan")
    log_page = admin_client.get("/activity-logs").text
    for text in ["ghi chú: trống → Giao sớm", "Nước suối: 10 × 4.000 đ → 12 × 4.000 đ",
                 "Trà đá: 2 × 2.500 đ → không có", "Bánh quy: không có → 5 × 9.000 đ"]:
        assert text in log_page


def test_tc75_edit_without_changes_is_not_logged(admin_client, ids, make_order):
    lines = {ids["water"]: (10, 4000), ids["tea"]: (2, 2500)}
    order_id = make_order("DM-0001", ids["user"], lines, supplier_id=ids["supplier"])

    admin_client.post(f"/orders/{order_id}/edit", data=purchase_form(ids))

    assert "DM-0001" not in admin_client.get("/activity-logs").text


@pytest.mark.parametrize("status", ["approved", "cancelled"])
def test_tc76_only_pending_orders_can_be_edited(staff_client, ids, make_order, get_orders, status):
    """BR-09"""
    order_id = make_order("DB-0001", ids["user"], {ids["water"]: (3, 5000)}, status=status)
    url = f"/orders/{order_id}/edit"
    before = get_orders()

    assert url not in staff_client.get(f"/orders/{order_id}").text      # không thấy nút Sửa
    for response in [
        staff_client.get(url, follow_redirects=True),
        staff_client.post(url, data=sales_form(ids, quantity="99"), follow_redirects=True),
    ]:
        assert "flash--error" in response.text
        assert "DB-0001" in response.text
    assert get_orders() == before


def test_tc77_edit_locks_order_and_supplier(staff_client, ids, make_order, count_queries):
    """Khóa đơn trước khi kiểm tra (BR-09), khóa nhà cung cấp để không ai dừng hợp tác giữa chừng (BR-16)."""
    order_id = make_order("DM-0001", ids["user"], {ids["water"]: (1, 1)}, supplier_id=ids["supplier"])

    with count_queries() as queries:
        staff_client.post(f"/orders/{order_id}/edit", data=purchase_form(ids))

    locks = [q for q in queries if "FOR UPDATE" in q or "FOR SHARE" in q]
    assert ["FROM orders" in locks[0], "FROM suppliers" in locks[1]] == [True, True]


# ---- Duyệt, hủy đơn ----

@pytest.fixture
def make_any_order(ids, make_order):
    """Trả về một hàm tạo đơn mua hoặc đơn bán ở trạng thái cho trước. Người duyệt (nếu có) là "lan"."""
    def _make(order_type, status):
        supplier = {"supplier_id": ids["supplier"]} if order_type == "purchase" else {}
        return make_order("DH-0001", ids["user"], {ids["water"]: (3, 5000)}, status=status, **supplier)
    return _make


@pytest.fixture
def get_logs(app):
    """Trả về một hàm đọc nhật ký về đơn hàng, dạng [(thao tác, id đơn, có ghi mã đơn không)]."""
    def _get_logs():
        with app.app_context():
            logs = db.session.scalars(db.select(ActivityLog).where(ActivityLog.target_type == "order"))
            return [(log.action, log.target_id, "DH-0001" in log.detail) for log in logs]
    return _get_logs


@pytest.mark.parametrize("order_type", ["purchase", "sales"])
def test_tc78_admin_approves_pending_order(admin_client, make_any_order, get_orders, get_logs, order_type):
    """UC-03.8"""
    order_id = make_any_order(order_type, "pending")

    page = admin_client.post(f"/orders/{order_id}/approve", follow_redirects=True).text

    [order] = get_orders()
    assert (order["status"], order["approver"]) == ("approved", "admin")
    assert abs(datetime.now(timezone.utc) - order["approved_at"]).total_seconds() < 60
    assert "flash--success" in page and "Ngày duyệt" in page
    assert f"/orders/{order_id}/approve" not in page        # duyệt rồi thì hết nút Duyệt
    assert get_logs() == [("approve_order", order_id, True)]


@pytest.mark.parametrize("status", ["approved", "shipped", "cancelled"])
def test_tc79_only_pending_orders_can_be_approved(admin_client, make_any_order, get_orders, get_logs, status):
    order_id = make_any_order("sales", status)
    before = get_orders()

    page = admin_client.post(f"/orders/{order_id}/approve", follow_redirects=True).text

    assert "flash--error" in page
    assert get_orders() == before                           # vẫn giữ người duyệt và ngày duyệt cũ
    assert get_logs() == []


@pytest.mark.parametrize("order_type", ["purchase", "sales"])
@pytest.mark.parametrize("status", ["pending", "approved"])
def test_tc80_admin_cancels_order(admin_client, make_any_order, get_orders, get_logs, order_type, status):
    """UC-03.9"""
    order_id = make_any_order(order_type, status)
    [before] = get_orders()

    page = admin_client.post(f"/orders/{order_id}/cancel", follow_redirects=True).text

    assert get_orders() == [before | {"status": "cancelled"}]       # không xóa lịch sử duyệt
    assert "flash--success" in page
    assert f"/orders/{order_id}/cancel" not in page
    assert get_logs() == [("cancel_order", order_id, True)]


@pytest.mark.parametrize("order_type, status", [
    ("purchase", "partially_received"), ("purchase", "completed"), ("sales", "shipped"), ("sales", "cancelled"),
])
def test_tc81_received_or_shipped_orders_cannot_be_cancelled(
    admin_client, make_any_order, get_orders, get_logs, order_type, status
):
    """BR-10"""
    order_id = make_any_order(order_type, status)
    before = get_orders()

    page = admin_client.post(f"/orders/{order_id}/cancel", follow_redirects=True).text

    assert "flash--error" in page
    assert f"/orders/{order_id}/cancel" not in page
    assert get_orders() == before
    assert get_logs() == []


@pytest.fixture
def make_voucher(ids, make_warehouse, make_document):
    """Trả về một hàm lập phiếu nhập hoặc phiếu xuất theo đơn cho trước."""
    warehouse = make_warehouse()

    def _make_voucher(code, order_type, order_id, status="pending"):
        fields = ({"supplier_id": ids["supplier"], "purchase_order_id": order_id} if order_type == "purchase"
                  else {"sales_order_id": order_id})
        return make_document(code, ids["user"], warehouse, {ids["water"]: (1, 5000)}, status=status, **fields)
    return _make_voucher


@pytest.mark.parametrize("order_type", ["purchase", "sales"])
def test_tc123_cannot_cancel_order_with_pending_vouchers(
    admin_client, make_any_order, make_voucher, get_orders, get_logs, order_type
):
    """BR-10: báo rõ mã những phiếu còn chờ duyệt, để biết phải hủy phiếu nào trước."""
    order_id = make_any_order(order_type, "approved")
    for code, status in [("PK-0001", "pending"), ("PK-0002", "cancelled"), ("PK-0003", "pending")]:
        make_voucher(code, order_type, order_id, status)
    before = get_orders()

    page = admin_client.post(f"/orders/{order_id}/cancel", follow_redirects=True).text

    # Chỉ tìm trong câu thông báo, vì trang chi tiết đơn vốn đã liệt kê mọi phiếu
    [message] = re.findall(r'flash--error.*?</', page, re.DOTALL)
    assert re.findall(r"PK-\d+", message) == ["PK-0001", "PK-0003"]
    assert get_orders() == before
    assert get_logs() == []


def test_tc124_cancelled_or_unrelated_vouchers_do_not_block(
    admin_client, ids, make_any_order, make_order, make_voucher, get_orders
):
    order_id = make_any_order("purchase", "approved")
    other_id = make_order("DM-0002", ids["user"], {ids["water"]: (3, 5000)}, status="approved", supplier_id=ids["supplier"])
    make_voucher("PK-0001", "purchase", order_id, "cancelled")
    make_voucher("PK-0002", "purchase", other_id)           # phiếu của đơn khác
    make_voucher("PK-0003", "purchase", None)               # phiếu không theo đơn

    page = admin_client.post(f"/orders/{order_id}/cancel", follow_redirects=True).text

    assert "flash--success" in page
    assert {order["status"] for order in get_orders()} == {"cancelled", "approved"}


@pytest.mark.parametrize("action", ["approve", "cancel"])
def test_tc82_staff_cannot_approve_or_cancel(staff_client, make_any_order, get_orders, action):
    order_id = make_any_order("sales", "pending")
    url = f"/orders/{order_id}/{action}"

    assert url not in staff_client.get(f"/orders/{order_id}").text
    assert staff_client.post(url).status_code == 403
    assert get_orders()[0]["status"] == "pending"


@pytest.mark.parametrize("action", ["approve", "cancel"])
def test_tc83_approve_and_cancel_lock_the_order(admin_client, make_any_order, count_queries, action):
    """Hai admin bấm cùng lúc thì người sau phải chờ, rồi đọc trạng thái mới."""
    order_id = make_any_order("sales", "pending")

    with count_queries() as queries:
        admin_client.post(f"/orders/{order_id}/{action}")

    assert any("FROM orders" in q and "FOR UPDATE" in q for q in queries)


def test_tc131_locking_an_order_reads_its_latest_status(app, make_any_order):
    """Đã đọc đơn từ trước, rồi có người khác hủy đơn: sau khi khóa phải thấy trạng thái mới."""
    order_id = make_any_order("sales", "approved")
    with app.app_context():
        before = db.session.get(Order, order_id)        # giữ lại trong biến, không thì session quên mất
        assert before.status == "approved"
        with db.engine.begin() as other:                # người khác, kết nối khác
            other.execute(db.update(Order.__table__).values(status="cancelled"))

        assert services.get_for_update(order_id).status == "cancelled"


@pytest.mark.parametrize("status, can_edit", [("pending", True), ("approved", False), ("cancelled", False)])
def test_tc84_edit_link_is_shown_only_for_pending_orders(staff_client, make_any_order, status, can_edit):
    """BR-09: danh sách và trang chi tiết chỉ có nút Sửa khi đơn còn chờ duyệt."""
    order_id = make_any_order("purchase", status)

    for url in ["/orders", f"/orders/{order_id}"]:
        assert (f'href="/orders/{order_id}/edit"' in staff_client.get(url).text) == can_edit


@pytest.mark.parametrize("order_type", ["purchase", "sales"])
def test_tc89_detail_page_can_be_printed(admin_client, make_any_order, order_type):
    """UC-03.6: có nút in, có CSS cho bản in, và khối duyệt/hủy không lọt vào bản in."""
    page = admin_client.get(f"/orders/{make_any_order(order_type, 'pending')}").text

    assert "data-print" in page
    assert re.search(r'css/print\.css[^>]*media="print"', page)
    assert 'order-page no-print" aria-label="Thao tác' in page
