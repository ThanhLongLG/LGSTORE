from flask import Blueprint

activity_bp = Blueprint("activity", __name__, url_prefix="/activity-logs")

from app.modules.activity import models, routes  # noqa: E402, F401
