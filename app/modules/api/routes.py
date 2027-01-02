from flask import jsonify
from app.modules.api import api_bp
from app.modules.products.models import Product
from app.extensions import db
from  app.modules.warehouses.services import total_stock

@api_bp.get("/products/<code>")
def get_product(code):
    code = code.strip().upper()
    product = db.session.scalar(
        db.select(
            Product
        ).where(Product.code == code)
    )
    if not product:
        return jsonify(error = "không tìm thấy sản phẩm"),404
    return jsonify(code=product.code, name = product.name, price = product.price, unit = product.unit, quantity = total_stock(product.id),
                   status = product.status  
                   )