"""Phiếu kho: UC-01, BR-01, BR-24, BR-30."""
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from decimal import Decimal

import pytest
from flask_login import login_user
from sqlalchemy.exc import IntegrityError

from app.errors import BusinessError
from app.extensions import db
from app.modules.auth.models import User
from app.modules.documents import services
from app.modules.documents.models import StockDocument, StockDocumentLine, StockMovement
from app.modules.orders.models import Order
from app.modules.warehouses.models import Stock

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


@pytest.fixture
def ids(make_user, make_category, make_product, make_supplier, make_warehouse, make_order):
    """Dữ liệu nền để tạo phiếu. Trả về id của từng thứ."""
    user = make_user("lan")
    drinks = make_category("Đồ uống")
    water = make_product("NUOC01", drinks, name="Nước suối", price=5000)
    tea = make_product("TRA01", drinks, name="Trà đá", price=3000)
    supplier = make_supplier("Lavie", "0123456789")
    return {
        "user": user, "water": water, "tea": tea, "supplier": supplier, "warehouse": make_warehouse(),
        "purchase": make_order("DM-0001", user, {water: (10, 5000)}, supplier_id=supplier, status="approved"),
        "sales": make_order("DB-0002", user, {water: (3, 5000)}, status="approved"),
    }


def build(ids, code="PK-0001", **fields):
    """Tạo phiếu chưa lưu. Giá trị là tên trong ids thì đổi thành id thật (id chỉ có khi test chạy)."""
    fields = {name: ids.get(value, value) if isinstance(value, str) else value for name, value in fields.items()}
    return StockDocument(code=code, warehouse_id=ids["warehouse"], created_by=ids["user"], **fields)


def broken_constraint(*rows):
    """Lưu các dòng, trả về tên ràng buộc bị vi phạm."""
    db.session.add_all(rows)
    with pytest.raises(IntegrityError) as error:
        db.session.commit()
    db.session.rollback()
    return error.value.orig.diag.constraint_name


@pytest.mark.parametrize("constraint, fields", [
    ("ck_docs_type", {"type": "gift"}),
    ("ck_docs_status", {"type": "adjustment", "status": "done"}),
    ("ck_docs_import_fields", {"type": "import"}),                                      # thiếu nhà cung cấp
    ("ck_docs_import_fields", {"type": "import", "supplier_id": "supplier", "sales_order_id": "sales"}),
    ("ck_docs_export_fields", {"type": "export"}),                                      # BR-24: thiếu đơn bán
    ("ck_docs_adjustment_fields", {"type": "adjustment", "supplier_id": "supplier"}),
    ("ck_docs_approved", {"type": "adjustment", "status": "approved"}),                 # thiếu người duyệt
    ("ck_docs_approved", {"type": "adjustment", "approved_by": "user", "approved_at": NOW}),    # chưa duyệt
    ("ck_docs_approved_pair", {"type": "adjustment", "approved_at": NOW}),
])
def test_tc90_database_rejects_invalid_documents(app, ids, constraint, fields):
    with app.app_context():
        assert broken_constraint(build(ids, **fields)) == constraint


@pytest.mark.parametrize("constraint, lines", [
    ("ck_doc_lines_quantity", [(0, 5000)]),
    ("ck_doc_lines_unit_price", [(1, -1)]),
    ("uq_doc_lines_product", [(1, 5000), (2, 5000)]),       # một sản phẩm hai dòng
])
def test_tc91_database_rejects_invalid_lines(app, ids, constraint, lines):
    with app.app_context():
        document = build(ids, type="import", supplier_id="supplier", purchase_order_id="purchase")
        document.lines = [
            StockDocumentLine(product_id=ids["water"], quantity=quantity, unit_price=price)
            for quantity, price in lines
        ]
        assert broken_constraint(document) == constraint


def test_tc92_only_one_approved_export_per_sales_order(app, ids):
    """BR-24: phiếu chờ duyệt hoặc đã hủy thì không giới hạn, phiếu đã duyệt chỉ được một."""
    approved = {"status": "approved", "approved_by": "user", "approved_at": NOW}
    export = {"type": "export", "sales_order_id": "sales"}
    with app.app_context():
        db.session.add_all([
            build(ids, "PX-0001", **export, status="cancelled"),
            build(ids, "PX-0002", **export),
            build(ids, "PX-0003", **export, **approved),
        ])
        db.session.commit()

        assert broken_constraint(build(ids, "PX-0004", **export, **approved)) == "uq_docs_one_approved_export"


@pytest.mark.parametrize("constraint, rows", [
    ("ck_movements_sign", [("import", -5, 5)]),
    ("ck_movements_sign", [("export", 5, 5)]),
    ("ck_movements_quantity", [("adjustment", 0, 5)]),
    ("ck_movements_balance", [("adjustment", -5, -1)]),                             # BR-02
    ("uq_movements_document_product", [("import", 5, 5), ("import", 5, 10)]),       # duyệt hai lần
])
def test_tc93_database_rejects_invalid_movements(app, ids, constraint, rows):
    with app.app_context():
        document = build(ids, type="adjustment")
        db.session.add(document)
        db.session.commit()

        assert broken_constraint(*[
            StockMovement(
                product_id=ids["water"], warehouse_id=ids["warehouse"], document_id=document.id,
                type=type_, quantity=quantity, balance_after=balance, created_by=ids["user"],
            )
            for type_, quantity, balance in rows
        ]) == constraint


# ---- Danh sách, chi tiết ----

@pytest.fixture
def make_import(ids, make_document):
    """Trả về một hàm tạo phiếu nhập nước suối, mặc định theo đơn DM-0001."""
    def _make_import(code="PN-0001", quantity=4, order="purchase", **fields):
        return make_document(
            code, ids["user"], ids["warehouse"], {ids["water"]: (quantity, 5000)},
            supplier_id=ids["supplier"], purchase_order_id=ids.get(order), **fields,
        )
    return _make_import


@pytest.fixture
def get_documents(app):
    """Trả về một hàm đọc mọi phiếu thành dict dễ so sánh."""
    def _get_documents():
        with app.app_context():
            return [
                {
                    "code": d.code, "type": d.type, "status": d.status, "supplier_id": d.supplier_id,
                    "order_id": d.purchase_order_id, "note": d.note, "creator": d.creator.username,
                    "lines": {line.product_id: (line.quantity, line.unit_price) for line in d.lines},
                }
                for d in db.session.scalars(db.select(StockDocument).order_by(StockDocument.id))
            ]
    return _get_documents


@pytest.mark.parametrize("query, expected", [
    ("", {"PN-0001", "PN-0002", "PX-0003"}),
    ("q=px", {"PX-0003"}),
    ("q=lavie", {"PN-0001", "PN-0002"}),           # tên nhà cung cấp
    ("q=dm-0001", {"PN-0001"}),                    # mã đơn mua
    ("q=db-0002", {"PX-0003"}),                    # mã đơn bán
    ("type=import&status=approved", {"PN-0002"}),
    ("type=abc&status=xyz", {"PN-0001", "PN-0002", "PX-0003"}),     # giá trị lạ thì bỏ qua
])
def test_tc94_search_and_filter(staff_client, ids, make_import, make_document, query, expected):
    make_import("PN-0001")
    make_import("PN-0002", order=None, status="approved")
    make_document("PX-0003", ids["user"], ids["warehouse"], {ids["water"]: (3, 5000)}, sales_order_id=ids["sales"])

    page = staff_client.get("/documents?" + query).text

    assert {code for code in ["PN-0001", "PN-0002", "PX-0003"] if code in page} == expected


def test_tc95_detail_and_login_required(client, staff_client, make_import):
    document_id = make_import(quantity=4)

    page = staff_client.get(f"/documents/{document_id}").text

    for text in ["PN-0001", "DM-0001", "Lavie", "Kho chính", "4 hộp", "20.000 đ"]:
        assert text in page
    assert staff_client.get("/documents/999999").status_code == 404
    for url in ["/documents", f"/documents/{document_id}", "/documents/new/import", f"/documents/{document_id}/edit"]:
        assert client.get(url).location.startswith("/login")


def test_tc96_query_count_does_not_grow(staff_client, ids, make_import, make_supplier, make_order, count_queries):
    def count():
        with count_queries() as queries:
            assert staff_client.get("/documents").status_code == 200
        return len(queries)

    make_import("PN-0")
    few = count()
    for i in range(1, 6):
        ids["supplier"] = make_supplier(f"NCC {i}", f"999999999{i}")
        ids["purchase"] = make_order(f"DM-{i}", ids["user"], {ids["water"]: (9, 1)}, supplier_id=ids["supplier"])
        make_import(f"PN-{i}")

    assert count() == few


@pytest.mark.parametrize("document_type, signer", [
    ("import", "Người giao hàng"), ("export", "Người nhận hàng"), ("adjustment", "Người duyệt"),
])
def test_tc163_detail_page_can_be_printed(admin_client, ids, make_document, document_type, signer):
    """UC-01.5: ba loại phiếu đều in được, chỗ ký tên đúng với từng loại."""
    fields = {"import": {"supplier_id": ids["supplier"]}, "export": {"sales_order_id": ids["sales"]}}
    document_id = make_document("PK-0001", ids["user"], ids["warehouse"], {ids["water"]: (3, 5000)},
                                **fields.get(document_type, {}))

    page = admin_client.get(f"/documents/{document_id}").text

    assert "data-print" in page
    assert re.search(r'css/print\.css[^>]*media="print"', page)
    assert re.findall(r"<p><b>(.*?)</b>", page) == ["Người lập phiếu", signer, "Thủ kho"]
    # Nút bấm và phần duyệt, hủy không được lọt vào bản in
    assert 'order-buttons no-print"' in page and 'order-page no-print" aria-label="Thao tác' in page


# ---- Lập phiếu nhập ----

def import_form(ids, **changes):
    """Dữ liệu form phiếu nhập hợp lệ; truyền thêm ô nào thì ghi đè ô đó."""
    return {
        "supplier_id": ids["supplier"], "note": "", "product_id": ids["water"], "quantity": "4", "unit_price": "5.000",
    } | changes


def test_tc97_create_import_without_order(admin_client, ids, get_documents):
    response = admin_client.post("/documents/new/import", data=import_form(ids, product_id=ids["tea"], quantity="99"))

    [document] = get_documents()
    assert response.status_code == 302
    assert document["code"].startswith("PN-")
    assert (document["type"], document["status"], document["creator"]) == ("import", "pending", "admin")
    assert (document["supplier_id"], document["order_id"]) == (ids["supplier"], None)
    assert document["lines"] == {ids["tea"]: (99, Decimal("5000"))}
    assert f"Lập {document['code']}: 1 sản phẩm" in admin_client.get("/activity-logs").text


def test_tc98_import_by_order_is_prefilled_and_uses_its_supplier(
    staff_client, ids, make_import, make_supplier, get_documents
):
    """Điền sẵn số CÒN THIẾU: đơn đặt 10, đã duyệt nhập 4 thì còn 6. Phiếu chờ duyệt thì chưa tính."""
    make_import("PN-0001", quantity=4, status="approved")
    make_import("PN-0002", quantity=1)
    url = f"/documents/new/import?order={ids['purchase']}"
    assert url in staff_client.get(f"/orders/{ids['purchase']}").text       # có nút trên trang đơn

    page = staff_client.get(url).text
    assert 'name="quantity" value="6"' in page
    assert "còn thiếu 6" in page and "Trà đá" not in page

    other = make_supplier("Khác", "0999999999")                             # cố gửi nhà cung cấp khác
    staff_client.post(url, data=import_form(ids, supplier_id=other, quantity="6"))
    document = get_documents()[-1]
    assert (document["supplier_id"], document["order_id"]) == (ids["supplier"], ids["purchase"])


@pytest.mark.parametrize("changes, message", [
    ({"quantity": "7"}, "Nước suối chỉ còn thiếu 6 hộp trên đơn DM-0001."),
    ({"product_id": "tea"}, "Có sản phẩm không nằm trong đơn DM-0001."),
])
def test_tc99_cannot_import_more_than_ordered(staff_client, ids, make_import, get_documents, changes, message):
    """BR-30"""
    make_import(quantity=4, status="approved")
    changes = {name: ids.get(value, value) for name, value in changes.items()}

    response = staff_client.post(f"/documents/new/import?order={ids['purchase']}", data=import_form(ids, **changes))

    assert response.status_code == 400
    assert message in response.text
    assert len(get_documents()) == 1


@pytest.mark.parametrize("order_type, status", [
    ("purchase", "pending"), ("purchase", "completed"), ("purchase", "cancelled"), ("sales", "approved"),
])
def test_tc100_order_must_be_receiving(staff_client, ids, make_order, get_documents, order_type, status):
    supplier = {"supplier_id": ids["supplier"]} if order_type == "purchase" else {}
    order_id = make_order("DH-0009", ids["user"], {ids["water"]: (10, 5000)}, status=status, **supplier)
    url = f"/documents/new/import?order={order_id}"

    assert url not in staff_client.get(f"/orders/{order_id}").text
    for response in [staff_client.get(url, follow_redirects=True),
                     staff_client.post(url, data=import_form(ids), follow_redirects=True)]:
        assert "flash--error" in response.text
    assert get_documents() == []


def test_tc101_unknown_order_is_404(staff_client, ids):
    """?order= sai thì báo 404, không được âm thầm lập phiếu không theo đơn."""
    for value in ["999999", "abc", ""]:
        assert staff_client.post(f"/documents/new/import?order={value}", data=import_form(ids)).status_code == 404


@pytest.mark.parametrize("changes", [
    {"supplier_id": ""}, {"product_id": []}, {"quantity": "0"}, {"unit_price": "25.50"}, {"note": "x" * 501},
])
def test_tc102_invalid_input_is_rejected(staff_client, ids, get_documents, changes):
    response = staff_client.post("/documents/new/import", data=import_form(ids, **changes))

    assert response.status_code == 400
    assert response.text.count('class="field__msg') == 1       # chỉ báo lỗi đúng chỗ nhập sai
    assert get_documents() == []


# ---- Sửa phiếu nhập ----

def test_tc103_edit_updates_lines_and_is_logged(admin_client, ids, make_import, get_documents):
    document_id = make_import(quantity=4)
    url = f"/documents/{document_id}/edit"
    assert 'name="quantity" value="4"' in admin_client.get(url).text

    admin_client.post(url, data=import_form(ids))                           # không đổi gì thì không ghi
    assert "PN-0001" not in admin_client.get("/activity-logs").text

    admin_client.post(url, data=import_form(ids, quantity="10", note="Giao sớm"))

    [document] = get_documents()
    assert document["lines"] == {ids["water"]: (10, Decimal("5000"))}
    assert (document["note"], document["creator"]) == ("Giao sớm", "lan")
    log_page = admin_client.get("/activity-logs").text
    for text in ["ghi chú: trống → Giao sớm", "Nước suối: 4 × 5.000 đ → 10 × 5.000 đ"]:
        assert text in log_page


def test_tc104_edit_cannot_exceed_order(staff_client, ids, make_import, get_documents):
    """BR-30"""
    document_id = make_import(quantity=4)

    response = staff_client.post(f"/documents/{document_id}/edit", data=import_form(ids, quantity="11"))

    assert "chỉ còn thiếu 10 hộp" in response.text
    assert get_documents()[0]["lines"] == {ids["water"]: (4, Decimal("5000"))}


@pytest.mark.parametrize("status", ["approved", "cancelled"])
def test_tc01_editing_an_approved_voucher_is_rejected(staff_client, ids, make_import, get_documents, status):
    """BR-01"""
    document_id = make_import(status=status)
    url = f"/documents/{document_id}/edit"
    before = get_documents()

    for page in ["/documents", f"/documents/{document_id}"]:
        assert url not in staff_client.get(page).text       # không thấy nút Sửa
    for response in [staff_client.get(url, follow_redirects=True),
                     staff_client.post(url, data=import_form(ids, quantity="9"), follow_redirects=True)]:
        assert "flash--error" in response.text
    assert get_documents() == before


def test_tc105_edit_locks_document_order_and_supplier(staff_client, ids, make_import, count_queries):
    """Khóa phiếu, rồi đơn, rồi nhà cung cấp. Luôn theo một thứ tự để không kẹt nhau."""
    document_id = make_import()

    with count_queries() as queries:
        staff_client.post(f"/documents/{document_id}/edit", data=import_form(ids))

    locks = [q for q in queries if "FOR UPDATE" in q or "FOR SHARE" in q]
    assert ["FROM stock_documents" in locks[0], "FROM orders" in locks[1], "FROM suppliers" in locks[2]] == [True] * 3


# ---- Duyệt phiếu: đổi tồn kho và ghi thẻ kho (BR-02, BR-03, BR-26) ----

@pytest.fixture
def apply(app, make_user):
    """Trả về một hàm chạy apply_to_stock dưới tên người duyệt "sep" rồi lưu lại."""
    approver = make_user("sep", role="admin")

    def _apply(document_id):
        with app.test_request_context():
            login_user(db.session.get(User, approver))
            services.apply_to_stock(db.session.get(StockDocument, document_id))
            db.session.commit()
    return _apply


@pytest.fixture
def get_stock(app):
    """Trả về một hàm đọc (tồn kho, thẻ kho) từ database, đều xếp theo id sản phẩm."""
    def _get_stock():
        with app.app_context():
            stocks = {s.product_id: s.quantity for s in db.session.scalars(db.select(Stock))}
            movements = [
                (m.product_id, m.type, m.quantity, m.balance_after, m.creator.username, m.document.code)
                for m in db.session.scalars(db.select(StockMovement).order_by(StockMovement.product_id))
            ]
            return stocks, movements
    return _get_stock


def test_tc109_import_adds_stock_and_movements(ids, make_document, make_stock, apply, get_stock):
    """Nước suối đang còn 12, trà đá chưa từng nhập kho."""
    water, tea = ids["water"], ids["tea"]
    make_stock(water, ids["warehouse"], 12)

    apply(make_document("PN-0001", ids["user"], ids["warehouse"], {water: (5, 5000), tea: (3, 3000)},
                        supplier_id=ids["supplier"]))

    assert get_stock() == ({water: 17, tea: 3}, [
        (water, "import", 5, 17, "sep", "PN-0001"),     # người ghi là người duyệt, không phải người lập
        (tea, "import", 3, 3, "sep", "PN-0001"),
    ])


@pytest.mark.parametrize("document_type, quantity, change", [
    ("export", 3, -3),
    ("export", 12, -12),            # xuất vừa hết kho thì vẫn được
    ("adjustment", -2, -2),         # phiếu điều chỉnh đã mang sẵn dấu (BR-27)
    ("adjustment", 4, 4),
])
def test_tc110_movement_quantity_is_signed(ids, make_document, make_stock, apply, get_stock,
                                           document_type, quantity, change):
    water = ids["water"]
    make_stock(water, ids["warehouse"], 12)
    fields = {"sales_order_id": ids["sales"]} if document_type == "export" else {}

    apply(make_document("PK-0001", ids["user"], ids["warehouse"], {water: (quantity, 5000)}, **fields))

    assert get_stock() == ({water: 12 + change},
                           [(water, document_type, change, 12 + change, "sep", "PK-0001")])


@pytest.mark.parametrize("document_type, quantity", [("export", 13), ("adjustment", -13)])
def test_tc111_stock_cannot_go_negative(ids, make_document, make_stock, apply, get_stock, document_type, quantity):
    """BR-02: báo tên sản phẩm và số còn trong kho, không để lộ lỗi của database."""
    water = ids["water"]
    make_stock(water, ids["warehouse"], 12)
    fields = {"sales_order_id": ids["sales"]} if document_type == "export" else {}
    document_id = make_document("PK-0001", ids["user"], ids["warehouse"], {water: (quantity, 5000)}, **fields)

    with pytest.raises(BusinessError, match="Nước suối.* 12 hộp"):
        apply(document_id)
    assert get_stock() == ({water: 12}, [])


@pytest.mark.parametrize("order", ["purchase", None])
def test_tc112_approve_import(admin_client, app, ids, make_import, make_stock, get_stock, order):
    """UC-01.7, BR-03. Nhập đủ 10 hộp của đơn: phiếu không được tự tính chính nó là đã nhận."""
    make_stock(ids["water"], ids["warehouse"], 12)
    document_id = make_import(quantity=10, order=order)
    url = f"/documents/{document_id}/approve"
    assert url in admin_client.get(f"/documents/{document_id}").text

    page = admin_client.post(url, follow_redirects=True).text

    assert "flash--success" in page and "PN-0001" in page
    assert url not in page          # duyệt rồi thì hết nút Duyệt
    with app.app_context():
        document = db.session.get(StockDocument, document_id)
        assert (document.status, document.approver.username) == ("approved", "admin")
        assert document.approved_at is not None
    assert get_stock() == ({ids["water"]: 22}, [(ids["water"], "import", 10, 22, "admin", "PN-0001")])
    assert "PN-0001" in admin_client.get("/activity-logs?action=approve_document").text


@pytest.mark.parametrize("status", ["approved", "cancelled"])
def test_tc113_only_pending_vouchers_can_be_approved(admin_client, make_import, get_stock, status):
    """BR-04"""
    document_id = make_import(status=status)

    page = admin_client.post(f"/documents/{document_id}/approve", follow_redirects=True).text

    assert "không còn chờ duyệt" in page
    assert get_stock() == ({}, [])


@pytest.mark.parametrize("problem, message", [
    ("order cancelled", "không ở trạng thái nhận hàng"),            # BR-10
    ("order already received", "chỉ còn thiếu 3 hộp"),              # BR-30
])
def test_tc114_order_is_checked_again(admin_client, app, ids, make_import, get_documents, get_stock,
                                      problem, message):
    """Lúc lập phiếu thì hợp lệ, nhưng tới lúc duyệt thì đơn đã khác."""
    document_id = make_import(quantity=4)
    if problem == "order cancelled":
        with app.app_context():
            db.session.get(Order, ids["purchase"]).status = "cancelled"
            db.session.commit()
    else:
        make_import("PN-0002", quantity=7, status="approved")

    page = admin_client.post(f"/documents/{document_id}/approve", follow_redirects=True).text

    assert message in page
    assert get_documents()[0]["status"] == "pending"
    assert get_stock() == ({}, [])


@pytest.mark.parametrize("action", ["approve", "cancel"])
def test_tc115_staff_cannot_approve_or_cancel(staff_client, make_import, get_documents, action):
    document_id = make_import()
    url = f"/documents/{document_id}/{action}"

    assert url not in staff_client.get(f"/documents/{document_id}").text
    assert staff_client.post(url).status_code == 403
    assert get_documents()[0]["status"] == "pending"


def test_tc116_approve_locks_document_order_and_stocks(admin_client, make_import, count_queries):
    """Đơn phải khóa bằng FOR UPDATE: với FOR SHARE, hai phiếu cùng đơn sẽ cùng lọt qua BR-30."""
    document_id = make_import()

    with count_queries() as queries:
        admin_client.post(f"/documents/{document_id}/approve")

    locks = [q for q in queries if "FOR UPDATE" in q or "FOR SHARE" in q]
    assert ["FROM stock_documents" in locks[0], "FROM orders" in locks[1], "FROM stocks" in locks[2]] == [True] * 3
    assert "FOR UPDATE" in locks[1]


def test_tc117_concurrent_approvals_cannot_exceed_order(app, make_user, login, ids, make_import, get_documents, get_stock):
    """BR-30, NFR-05: đơn cần 10, hai admin cùng lúc duyệt hai phiếu, mỗi phiếu 6. Chỉ một phiếu được duyệt."""
    jobs = []
    for number in (1, 2):
        make_user(f"admin{number}", role="admin")
        jobs.append((login(f"admin{number}"), make_import(f"PN-000{number}", quantity=6)))

    with ThreadPoolExecutor() as pool:
        list(pool.map(lambda job: job[0].post(f"/documents/{job[1]}/approve"), jobs))

    assert sorted(d["status"] for d in get_documents()) == ["approved", "pending"]
    stocks, movements = get_stock()
    assert (stocks, len(movements)) == ({ids["water"]: 6}, 1)


# ---- Trạng thái đơn mua theo số hàng đã nhận ----

@pytest.fixture
def approve_import(admin_client, app, ids, make_document):
    """Trả về một hàm lập phiếu nhập theo đơn, duyệt, rồi trả về trạng thái mới của đơn."""
    def _approve_import(code, order_id, lines):
        document_id = make_document(
            code, ids["user"], ids["warehouse"], {product_id: (quantity, 5000) for product_id, quantity in lines.items()},
            supplier_id=ids["supplier"], purchase_order_id=order_id,
        )
        page = admin_client.post(f"/documents/{document_id}/approve", follow_redirects=True).text
        assert "flash--success" in page
        with app.app_context():
            return db.session.get(Order, order_id).status
    return _approve_import


def test_tc119_order_status_follows_received_quantity(admin_client, ids, approve_import):
    """Đơn cần 10 hộp: nhận 4 là nhận một phần, nhận thêm 6 là hoàn thành."""
    order_id, water = ids["purchase"], ids["water"]
    import_url = f"/documents/new/import?order={order_id}"

    assert approve_import("PN-0001", order_id, {water: 4}) == "partially_received"
    assert import_url in admin_client.get(f"/orders/{order_id}").text

    assert approve_import("PN-0002", order_id, {water: 6}) == "completed"
    assert import_url not in admin_client.get(f"/orders/{order_id}").text       # đủ hàng rồi thì hết nút Lập phiếu nhập


def test_tc120_order_is_completed_only_when_every_product_is_received(ids, make_order, approve_import):
    """Đủ nước suối nhưng trà đá chưa về thì đơn vẫn là nhận một phần."""
    water, tea = ids["water"], ids["tea"]
    order_id = make_order("DM-0003", ids["user"], {water: (10, 5000), tea: (5, 3000)},
                          supplier_id=ids["supplier"], status="approved")

    assert approve_import("PN-0001", order_id, {water: 10}) == "partially_received"
    assert approve_import("PN-0002", order_id, {tea: 5}) == "completed"


# ---- Hủy phiếu ----

def test_tc121_cancel_keeps_stock_and_order(admin_client, app, ids, make_import, make_stock, get_documents, get_stock):
    """UC-01.8, BR-03. Phiếu hủy vẫn nằm trong danh sách, đơn mua vẫn chờ nhận hàng."""
    make_stock(ids["water"], ids["warehouse"], 12)
    document_id = make_import()
    [before] = get_documents()
    url = f"/documents/{document_id}/cancel"
    assert url in admin_client.get(f"/documents/{document_id}").text

    page = admin_client.post(url, follow_redirects=True).text

    assert "flash--success" in page and "PN-0001" in page
    assert url not in page                                              # hủy rồi thì hết nút Hủy
    assert get_documents() == [before | {"status": "cancelled"}]
    assert get_stock() == ({ids["water"]: 12}, [])
    with app.app_context():
        assert db.session.get(Order, ids["purchase"]).status == "approved"
    assert "PN-0001" in admin_client.get("/activity-logs?action=cancel_document").text


@pytest.mark.parametrize("status", ["approved", "cancelled"])
def test_tc122_only_pending_vouchers_can_be_cancelled(admin_client, make_import, get_documents, status):
    """BR-04: phiếu đã duyệt mà sai thì lập phiếu điều chỉnh, không hủy."""
    document_id = make_import(status=status)
    before = get_documents()

    page = admin_client.post(f"/documents/{document_id}/cancel", follow_redirects=True).text

    assert "không còn chờ duyệt" in page
    assert get_documents() == before
