from flask import render_template, request
from sqlalchemy.orm import joinedload

from app.extensions import db
from app.modules.activity import activity_bp
from app.modules.activity.models import ActivityLog
from app.modules.activity.services import ACTIONS
from app.modules.auth.decorators import admin_required

PER_PAGE = 20


@activity_bp.get("")
@admin_required
def index():
    """UC-08.7: xem nhật ký hoạt động. BR-21: chỉ xem, không sửa, không xóa."""
    action = request.args.get("action", "")

    stmt = (
        db.select(ActivityLog)
        .options(joinedload(ActivityLog.user))   # lấy luôn người làm, tránh N+1
        .order_by(ActivityLog.id.desc())
    )
    if action in ACTIONS:
        stmt = stmt.where(ActivityLog.action == action)

    pagination = db.paginate(stmt, per_page=PER_PAGE, error_out=False)

    filters = {"action": action} if action else {}

    return render_template(
        "activity/index.html", pagination=pagination, filters=filters, actions=ACTIONS,
    )
