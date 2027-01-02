from flask import jsonify
from app.modules.api import api_bp

@api_bp.get("/products/<code>")
def get_product(code):
    return jsonify(code=code)