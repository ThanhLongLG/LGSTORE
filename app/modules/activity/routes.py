from flask import render_template

from app.extensions import db
from app.modules.activity import activity_bp
from app.modules.activity.models import ActivityLog
from app.modules.auth.decorators import admin_required
from sqlalchemy.orm import joinedload

PER_PAGE = 20

@activity_bp.get("")
@admin_required
def index():
    """UC-08.7: xem nhật ký hoạt động. BR-21: chỉ xem, không sửa, không xóa."""
    stmt = (
        db.select(ActivityLog)
        .options(joinedload(ActivityLog.user))   # lấy luôn người làm, tránh N+1
        .order_by(ActivityLog.id.desc())
    )
    pagination = db.paginate(stmt, per_page=PER_PAGE, error_out=False)

    return render_template("activity/index.html", pagination=pagination, filters={})