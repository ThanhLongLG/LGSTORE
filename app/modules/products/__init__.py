from flask import Blueprint

products_bp = Blueprint("products", __name__, url_prefix="/products")

from app.modules.products import models, routes  # noqa: E402, F401
