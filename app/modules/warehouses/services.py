"""Tính toán trên tồn kho. Không hàm nào commit: việc đó do route làm."""
from app.extensions import db
from app.modules.warehouses.models import Stock


def total_stock(product_id):
    """Tổng tồn của một sản phẩm ở mọi kho. Chưa có dòng nào trong bảng stocks thì trả về 0."""
    total = db.func.coalesce(db.func.sum(Stock.quantity), 0)
    query = db.select(total).where(Stock.product_id == product_id)
    return db.session.scalar(query)
