from flask_login import current_user

from app.extensions import db
from app.modules.activity.models import ActivityLog


def log_action(action, target_type=None, target_id=None, detail=None):
    """NFR-03: ghi lại thao tác của người đang đăng nhập.

    Hàm này KHÔNG commit. Route gọi nó phải tự commit, để thao tác và nhật ký
    cùng thành công hoặc cùng bị hủy.
    """
    db.session.add(ActivityLog(
        user_id=current_user.id,
        action=action,
        target_type=target_type,
        target_id=target_id,
        detail=detail,
    ))
