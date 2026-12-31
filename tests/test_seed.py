"""Lệnh flask seed-demo."""
from datetime import datetime, timedelta

import pytest

from app.extensions import db
from app.modules.auth.models import User
from app.modules.documents.models import StockDocument, StockMovement
from app.modules.orders.models import Order
from app.modules.products.models import Product
from app.modules.warehouses.models import Stock


@pytest.fixture
def seed(app):
    """Chạy lệnh với các tham số cho trước, vd: seed("--yes")."""
    return lambda *args, **options: app.test_cli_runner().invoke(args=["seed-demo", *args], **options)


def test_tc178_seed_demo(app, seed, make_user, make_warehouse, admin_client):
    make_warehouse()
    result = seed("--yes")
    assert result.exit_code == 0, result.output

    with app.app_context():
        # Tồn kho bằng đúng tổng thẻ kho (BR-03, BR-26)
        moved = dict(db.session.execute(
            db.select(StockMovement.product_id, db.func.sum(StockMovement.quantity)).group_by(StockMovement.product_id)
        ).all())
        assert moved == {s.product_id: s.quantity for s in db.session.scalars(db.select(Stock))}
        # balance_after của mỗi dòng bằng tổng cộng dồn tới dòng đó, xếp theo thời gian cũng như theo id
        running = {}
        movements = db.session.scalars(db.select(StockMovement).order_by(StockMovement.created_at, StockMovement.id)).all()
        for movement in movements:
            running[movement.product_id] = running.get(movement.product_id, 0) + movement.quantity
            assert movement.balance_after == running[movement.product_id]

        # Đủ mọi trạng thái, trải đều nhiều ngày, không có gì ở tương lai
        assert set(db.session.execute(db.select(Order.type, Order.status)).all()) == {
            ("purchase", "pending"), ("purchase", "approved"), ("purchase", "partially_received"),
            ("purchase", "completed"), ("sales", "pending"), ("sales", "approved"), ("sales", "shipped"),
            ("sales", "cancelled"),
        }
        assert set(db.session.execute(db.select(StockDocument.type, StockDocument.status)).all()) == {
            (type_, status) for type_ in ("import", "export", "adjustment") for status in ("pending", "approved")
        }
        now = datetime.now().astimezone()
        assert len({m.created_at.date() for m in movements}) >= 40
        assert now - timedelta(days=46) < movements[0].created_at and movements[-1].created_at <= now
        for model in (Order, StockDocument):
            for item in db.session.scalars(db.select(model).where(model.approved_at.is_not(None))):
                assert timedelta(0) <= item.approved_at - item.created_at < timedelta(hours=1)

        # Có hàng hết, hàng sắp hết và hàng chưa từng nhập
        left = {code: moved.get(id_, 0) for id_, code in db.session.execute(db.select(Product.id, Product.code))}
        assert (left["MAU-VS01"], left["MAU-HP01"], left["MAU-DU05"]) == (0, 6, 15)
        assert "MAU-VS03" in left and left["MAU-VS03"] == 0

    for page in ["/", "/orders", "/documents", "/stock-movements", "/reports/stock", "/reports/movements"]:
        assert admin_client.get(page).status_code == 200


def test_tc179_seed_demo_refuses(app, seed, make_user, make_warehouse, make_category, make_product):
    """Thiếu kho hoặc admin, đã có dữ liệu mẫu, hay trả lời không: đều không ghi gì vào database."""
    assert "Chưa có kho" in seed("--yes").output
    make_warehouse()
    make_user("lan")
    assert "Chưa có admin" in seed("--yes").output
    make_user("sep", role="admin")
    assert seed(input="n\n").exit_code != 0
    make_product("MAU-DU01", make_category("Đồ uống"))
    result = seed("--yes")
    assert result.exit_code != 0 and "đã có dữ liệu mẫu" in result.output

    with app.app_context():
        assert db.session.scalar(db.select(db.func.count(Product.id))) == 1
        assert db.session.scalar(db.select(db.func.count(User.id))) == 2
        assert db.session.scalar(db.select(db.func.count(Order.id))) == 0
