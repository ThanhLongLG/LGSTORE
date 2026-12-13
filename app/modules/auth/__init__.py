from flask import Blueprint

auth_bp = Blueprint("auth", __name__)

from app.modules.auth import models, routes, cli # noqa: F401