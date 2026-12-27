"""Đơn hàng: UC-03, BR-09, BR-10, BR-25."""
from datetime import datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError

from app.extensions import db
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
