from flask import Blueprint

api_bp = Blueprint("api",__name__,url_prefix="/api/v1")

from app.modules.api import routes,models,cli  # noqa: E402, F401
