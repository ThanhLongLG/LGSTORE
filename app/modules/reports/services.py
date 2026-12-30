"""Câu truy vấn cho báo cáo (UC-05). Chỉ đọc dữ liệu, không sửa gì.

BR-13: chỉ tính phiếu đã duyệt. Bảng stocks và thẻ kho chỉ đổi khi duyệt phiếu, nên lấy số liệu từ đó là đúng.
"""
from datetime import timedelta

from app.extensions import db
from app.modules.documents.models import StockMovement
from app.modules.orders.models import Order, OrderLine
from app.modules.products.models import Product
from app.modules.warehouses.models import Stock


def stock_report(low_only):
    """UC-05.2, UC-05.5: mỗi dòng gồm (sản phẩm, tổng tồn ở mọi kho)."""
    quantity = db.func.coalesce(db.func.sum(Stock.quantity), 0)
    stmt = (
        db.select(Product, quantity.label("quantity"))
        .outerjoin(Stock, Stock.product_id == Product.id)
        .group_by(Product.id)
        .order_by(Product.name, Product.id)
    )
    if low_only:
        stmt = (
            stmt.where(Product.status == "active")
            .having(quantity < Product.min_stock)
        )
    return stmt


def movement_report(start, end):
    """UC-05.3: mỗi dòng gồm (sản phẩm, tồn đầu kỳ, nhập, xuất, điều chỉnh, tồn cuối kỳ)."""
    def total(*conditions):
        return db.func.coalesce(db.func.sum(StockMovement.quantity).filter(*conditions), 0)

    in_period = StockMovement.created_at >= start
    stmt = (
        db.select(
            Product,
            total(StockMovement.created_at < start).label("opening"),
            total(in_period, StockMovement.type == "import").label("imported"),
            (-total(in_period, StockMovement.type == "export")).label("exported"),
            total(in_period, StockMovement.type == "adjustment").label("adjusted"),
            total().label("closing"),
        )
        .join(StockMovement, StockMovement.product_id == Product.id)
        .where(StockMovement.created_at < end + timedelta(days=1))
        .group_by(Product.id)
        .having(db.func.count().filter(in_period) > 0)
        .order_by(Product.name, Product.id)
    )
    return stmt

def order_report(start, end):
    """UC-05.6: mỗi dòng gồm (loại đơn, trạng thái, số đơn, tổng tiền)."""
    stmt = (
        db.select(
            Order.type,
            Order.status,
            db.func.count(Order.id.distinct()).label("count"),
            db.func.sum(OrderLine.quantity * OrderLine.unit_price).label("value")
        )
        .join(OrderLine, Order.id == OrderLine.order_id)
        .where(Order.created_at >= start , Order.created_at < end + timedelta(days=1))
        .group_by(Order.type, Order.status)
    )
    return stmt

def total_value(stmt):
    """Tổng giá trị tồn theo giá bán của MỌI dòng trong báo cáo tồn kho, không chỉ của trang đang xem."""
    rows = stmt.order_by(None).subquery()
    return db.session.scalar(db.select(db.func.coalesce(db.func.sum(rows.c.quantity * rows.c.price), 0)))
