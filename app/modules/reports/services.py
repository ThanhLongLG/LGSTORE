"""Câu truy vấn cho báo cáo (UC-05). Chỉ đọc dữ liệu, không sửa gì.

BR-13: chỉ tính phiếu đã duyệt. Bảng stocks và thẻ kho chỉ đổi khi duyệt phiếu, nên lấy số liệu từ đó là đúng.
"""
from app.extensions import db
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
                .having(quantity<Product.min_stock)
            )
    return stmt
    
    
def total_value(stmt):
    """Tổng giá trị tồn theo giá bán của MỌI dòng trong báo cáo tồn kho, không chỉ của trang đang xem."""
    rows = stmt.order_by(None).subquery()
    return db.session.scalar(db.select(db.func.coalesce(db.func.sum(rows.c.quantity * rows.c.price), 0)))
