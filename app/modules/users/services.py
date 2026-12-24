"""Thao tác trên tài khoản: phân quyền, khóa/mở, cho nghỉ việc, đặt lại mật khẩu.

Mỗi hàm kiểm tra quy tắc, sửa user, ghi nhật ký rồi trả về câu thông báo.
Sai quy tắc thì báo AccountError. Không hàm nào commit: việc đó do route làm.
"""
from datetime import datetime, timezone

from flask import abort
from flask_login import current_user

from app.extensions import db
from app.modules.activity.services import log_action
from app.modules.auth.models import User
from app.modules.auth.routes import MIN_PASSWORD_LENGTH
from app.modules.users.forms import ROLES


class AccountError(Exception):
    """Thao tác trái quy tắc nghiệp vụ. Nội dung lỗi hiện thẳng cho người dùng."""


def get_for_update(user_id):
    """Khóa dòng của người đang thao tác và người bị tác động, đọc lại dữ liệu mới nhất.

    BR-19 (luôn còn ít nhất một admin): hai admin có thể hạ quyền nhau cùng lúc.
    Nhờ khóa, người đến sau phải chờ, rồi thấy mình không còn là admin và bị chặn.
    Người thao tác chắc chắn là admin đang hoạt động và không được tự hạ quyền,
    tự khóa hay tự nghỉ việc, nên luôn còn ít nhất người đó.
    """
    rows = db.session.scalars(
        db.select(User)
        .where(User.id.in_([current_user.id, user_id]))
        .order_by(User.id)                          # luôn khóa cùng thứ tự để không chờ vòng nhau
        .with_for_update()
        .execution_options(populate_existing=True)  # ghi đè dữ liệu cũ đang có trong session
    ).all()

    if not (current_user.is_active and current_user.is_admin):
        abort(403)
    for user in rows:
        if user.id == user_id:
            return user
    abort(404)


def _check_target(user, self_message):
    """Các điều kiện chung của mọi thao tác."""
    if user.id == current_user.id:
        raise AccountError(self_message)        # BR-19
    if user.resigned_at is not None:
        # BR-17
        raise AccountError(f"{user.full_name} đã nghỉ việc nên không thay đổi được tài khoản này.")


def change_role(user, role):
    """UC-08.3"""
    _check_target(user, "Bạn không thể tự đổi vai trò của mình.")
    if role not in ROLES:
        raise AccountError("Vai trò không hợp lệ.")
    if role == user.role:
        raise AccountError(f"{user.full_name} đang có vai trò {ROLES[role]} rồi.")

    log_action("change_role", "user", user.id, f"{user.username}: {ROLES[user.role]} → {ROLES[role]}")
    user.role = role
    return f"Đã đổi vai trò của {user.full_name} thành {ROLES[role]}."


def lock(user):
    """UC-08.4, BR-18: không xóa tài khoản, chỉ khóa."""
    _check_target(user, "Bạn không thể tự khóa tài khoản của mình.")
    if not user.is_active_account:
        raise AccountError(f"Tài khoản của {user.full_name} đang bị khóa rồi.")

    user.is_active_account = False
    log_action("lock_user", "user", user.id, f"Khóa {user.username}")
    return f"Đã khóa tài khoản của {user.full_name}."


def unlock(user):
    """UC-08.4, BR-17: người đã nghỉ việc thì không mở lại được."""
    _check_target(user, "Bạn không thể tự mở khóa tài khoản của mình.")
    if user.is_active_account:
        raise AccountError(f"Tài khoản của {user.full_name} đang hoạt động rồi.")

    user.is_active_account = True
    log_action("unlock_user", "user", user.id, f"Mở khóa {user.username}")
    return f"Đã mở khóa tài khoản của {user.full_name}."


def resign(user, confirmed):
    """UC-07.5, BR-17: ghi ngày nghỉ và khóa tài khoản, không xóa dữ liệu."""
    _check_target(user, "Bạn không thể tự cho mình nghỉ việc.")
    if not confirmed:
        raise AccountError("Hãy đánh dấu ô xác nhận trước khi cho nghỉ việc.")

    user.resigned_at = datetime.now(timezone.utc)
    user.is_active_account = False
    log_action("resign_user", "user", user.id, f"Cho {user.username} nghỉ việc")
    return f"Đã cho {user.full_name} nghỉ việc."


def reset_password(user, new_password):
    """UC-08.5, BR-20: người dùng phải đổi lại ở lần đăng nhập kế tiếp."""
    _check_target(user, "Hãy dùng trang Đổi mật khẩu để đổi mật khẩu của mình.")
    if len(new_password) < MIN_PASSWORD_LENGTH:
        raise AccountError(f"Mật khẩu mới phải có ít nhất {MIN_PASSWORD_LENGTH} ký tự.")

    user.set_password(new_password)
    user.must_change_password = True
    # Không bao giờ ghi mật khẩu vào nhật ký
    log_action("reset_password", "user", user.id, f"Đặt lại mật khẩu của {user.username}")
    return f"Đã đặt lại mật khẩu của {user.full_name}. Hãy đưa mật khẩu mới cho họ."
