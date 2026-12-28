"""Tính toán trên tồn kho. Không hàm nào commit: việc đó do route làm."""
from sqlalchemy.dialects.postgresql import insert

from app.extensions import db
from app.modules.warehouses.models import Stock


def total_stock(product_id):
    """Tổng tồn của một sản phẩm ở mọi kho. Chưa có dòng nào trong bảng stocks thì trả về 0."""
    total = db.func.coalesce(db.func.sum(Stock.quantity), 0)
    query = db.select(total).where(Stock.product_id == product_id)
    return db.session.scalar(query)


def stock_quantities(product_ids):
    """Tổng tồn của nhiều sản phẩm bằng một câu truy vấn. Sản phẩm chưa có dòng tồn nào thì không có trong dict."""
    return dict(db.session.execute(
        db.select(Stock.product_id, db.func.sum(Stock.quantity))
        .where(Stock.product_id.in_(product_ids))
        .group_by(Stock.product_id)
    ).all())


def lock_stocks(warehouse_id, product_ids):
    """Khóa dòng tồn của các sản phẩm. Trả về {id sản phẩm: Stock}. (BR-02, NFR-05)"""
    product_ids = sorted(product_ids)
    rows = []
    for product_id in product_ids:
        rows.append({"product_id": product_id, "warehouse_id": warehouse_id, "quantity": 0})
    db.session.execute(insert(Stock).values(rows).on_conflict_do_nothing())

    stocks = db.session.scalars(
        db.select(Stock)
        .where(Stock.warehouse_id == warehouse_id, Stock.product_id.in_(product_ids))
        .order_by(Stock.product_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).all()

    result = {}
    for stock in stocks:
        result[stock.product_id] = stock
    return result
