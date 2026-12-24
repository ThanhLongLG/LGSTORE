from flask_login import current_user

from app.extensions import db
from app.modules.activity.models import ActivityLog


# Mã lưu trong database -> nhãn hiện trên giao diện
ACTIONS = {
    "create_user": "Thêm nhân viên",
    "update_user": "Sửa thông tin",
    "change_role": "Đổi vai trò",
    "lock_user": "Khóa tài khoản",
    "unlock_user": "Mở khóa tài khoản",
    "resign_user": "Cho nghỉ việc",
    "reset_password": "Đặt lại mật khẩu",
}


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
