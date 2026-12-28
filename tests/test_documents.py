"""Phiếu kho: UC-01, BR-24."""
from datetime import datetime, timezone

import pytest
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.modules.documents.models import StockDocument, StockDocumentLine, StockMovement

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


@pytest.fixture
def ids(make_user, make_category, make_product, make_supplier, make_warehouse, make_order):
    """Dữ liệu nền để tạo phiếu. Trả về id của từng thứ."""
    user = make_user("lan")
    water = make_product("NUOC01", make_category("Đồ uống"), name="Nước suối", price=5000)
    supplier = make_supplier("Lavie", "0123456789")
    return {
        "user": user, "water": water, "supplier": supplier, "warehouse": make_warehouse(),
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
