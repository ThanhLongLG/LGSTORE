from flask import Blueprint

orders_bp = Blueprint("orders", __name__, url_prefix="/orders")

from app.modules.orders import models, routes  # noqa: E402, F401
