from functools import wraps

from flask import abort
from flask_login import current_user, login_required


def admin_required(view):
    """NFR-02: chỉ admin được vào. Đặt NGAY DƯỚI dòng @..._bp.route(...)."""

    @wraps(view)       # giữ tên hàm gốc, vì Flask lấy tên hàm làm endpoint
    @login_required    # chưa đăng nhập thì chuyển về /login
    def wrapped(*args, **kwargs):
        if not current_user.is_admin:
            abort(403)
        return view(*args, **kwargs)

    return wrapped
