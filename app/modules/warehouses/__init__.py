from flask import Blueprint

warehouses_bp = Blueprint("warehouses", __name__, url_prefix="/warehouses")

from app.modules.warehouses import models, routes  # noqa: E402, F401
