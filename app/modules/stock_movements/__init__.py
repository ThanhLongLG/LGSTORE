from flask import Blueprint

stock_movements_bp = Blueprint("stock_movements", __name__, url_prefix="/stock-movements")

from app.modules.stock_movements import routes  # noqa: E402, F401
