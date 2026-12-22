from flask import Blueprint

activity_bp = Blueprint("activity", __name__)

from app.modules.activity import models  # noqa: E402, F401
