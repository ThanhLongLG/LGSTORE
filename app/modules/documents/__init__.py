from flask import Blueprint

documents_bp = Blueprint("documents", __name__, url_prefix="/documents")

from app.modules.documents import models, routes  # noqa: E402, F401
