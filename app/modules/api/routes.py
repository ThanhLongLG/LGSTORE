from flask import jsonify,request
from app.modules.api import api_bp
from app.modules.products.models import Product
from app.modules.api.models import ApiKey
from app.extensions import db
from app.modules.warehouses.services import total_stock
from app.modules.api.services import hash_key

@api_bp.before_request
def require_key():
    key = request.headers.get("X-API-Key")
    if not key:
        return jsonify(error="vui lòng thêm key"),401
        
    apikey = db.session.scalar(
        db.select(ApiKey).where(ApiKey.key_hash == hash_key(key), ApiKey.is_active.is_(True))
    )
    if not apikey:
        return jsonify(error="key không tồn tại"),401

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