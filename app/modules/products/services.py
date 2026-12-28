"""Ngừng kinh doanh, bán lại, xóa sản phẩm.

Mỗi hàm kiểm tra quy tắc, sửa sản phẩm, ghi nhật ký rồi trả về câu thông báo.
Sai quy tắc thì báo BusinessError. Không hàm nào commit: việc đó do route làm.
"""
from flask import abort

from app.errors import BusinessError
from app.extensions import db
from app.modules.activity.services import log_action
from app.modules.documents.models import StockDocumentLine
from app.modules.orders.models import OrderLine
from app.modules.products.models import Product
from app.modules.warehouses.services import total_stock


def get_for_update(product_id):
    """Khóa dòng sản phẩm và đọc dữ liệu mới nhất, để hai người không thao tác chồng lên nhau."""
    product = db.session.get(Product, product_id, with_for_update=True)
    if product is None:
        abort(404)
    return product


def discontinue(product):
    """UC-02.6, BR-06: ngừng kinh doanh, không xóa dữ liệu."""
    if product.is_active is False:
        raise BusinessError("Sản phẩm này đã ngừng kinh doanh rồi.")
    # BR-07: còn tồn kho thì không cho ngừng
    quantity = total_stock(product.id)
    if quantity > 0:
        raise BusinessError(f"Sản phẩm còn {quantity} {product.unit} không thể ngừng kinh doanh")

    product.status = "discontinued"
    log_action("discontinue_product", "product", product.id,
               f"Ngừng kinh doanh {product.code}: {product.name}")
    return f"Đã ngừng kinh doanh sản phẩm {product.name}."


def reactivate(product):
    """UC-02.6, BR-28: bán lại, giữ nguyên mã và lịch sử."""
    if product.is_active:
        raise BusinessError("Sản phẩm này đang kinh doanh rồi.")
    product.status = "active"
    log_action("reactivate_product", "product", product.id, f"Bán lại {product.code}: {product.name}")
    return f"Đã mở bán lại sản phẩm {product.name}."


def delete(product):
    """UC-02.6, BR-06: đã có trong đơn hàng hoặc phiếu kho thì không xóa."""
    document_line = db.session.scalar(
        db.select(StockDocumentLine.id).where(StockDocumentLine.product_id == product.id).limit(1)
    )
    if document_line:
        raise BusinessError("Sản phẩm đã có trong phiếu kho nên không xóa được. Hãy ngừng kinh doanh thay vì xóa.")
    line = db.session.scalar(db.select(OrderLine.id).where(OrderLine.product_id == product.id).limit(1))
    if line:
        raise BusinessError("Sản phẩm đã có trong đơn hàng nên không xóa được. Hãy ngừng kinh doanh thay vì xóa.")
    log_action("delete_product", "product", product.id, f"Xóa {product.code}: {product.name}")
    db.session.delete(product)
    return f"Đã xóa sản phẩm {product.name}."
