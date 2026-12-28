"""Phiếu kho: UC-01, BR-01, BR-24, BR-30."""
from datetime import datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.modules.documents.models import StockDocument, StockDocumentLine, StockMovement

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
