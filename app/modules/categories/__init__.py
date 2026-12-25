from flask import Blueprint

categories_bp = Blueprint("categories", __name__,url_prefix="/categories")

from app.modules.categories import models  # noqa: E402, F401