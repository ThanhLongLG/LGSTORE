from flask import render_template, request
from sqlalchemy import and_, or_

from app.extensions import db
from app.modules.auth.decorators import admin_required
from app.modules.auth.models import User
from app.modules.users import users_bp

PER_PAGE = 20

# Giá trị trên URL -> nhãn hiện trong ô lọc
ROLES = {"admin": "Quản trị", "staff": "Nhân viên"}
STATUSES = {"active": "Đang hoạt động", "locked": "Đã khóa", "resigned": "Đã nghỉ việc"}

# Giá trị trên URL -> điều kiện WHERE
STATUS_CONDITIONS = {
    "active": User.is_active_account.is_(True),
    "locked": and_(User.is_active_account.is_(False), User.resigned_at.is_(None)),
    "resigned": User.resigned_at.is_not(None),
}


@users_bp.get("")
@admin_required
def index():
    """UC-07.1, UC-07.2, UC-08.1, UC-08.2: xem và tìm nhân viên."""
    # 1. Đọc bộ lọc từ URL, vd: /users?q=lan&role=staff&page=2
    q = request.args.get("q", "").strip()
    role = request.args.get("role", "")
    status = request.args.get("status", "")

    # 2. Dựng câu truy vấn, có bộ lọc nào thì thêm điều kiện đó
    stmt = db.select(User).order_by(User.full_name, User.id)
    if q:
        stmt = stmt.where(or_(
            User.full_name.icontains(q, autoescape=True),
            User.username.icontains(q, autoescape=True),
            User.email.icontains(q, autoescape=True),
            User.phone.icontains(q, autoescape=True),
        ))
    if role in ROLES:
        stmt = stmt.where(User.role == role)
    if status in STATUSES:
        stmt = stmt.where(STATUS_CONDITIONS[status])

    # 3. Chỉ lấy một trang; số trang tự đọc từ ?page=
    pagination = db.paginate(stmt, per_page=PER_PAGE, error_out=False)

    # Bộ lọc đang dùng, để link sang trang khác không làm mất
    filters = {k: v for k, v in {"q": q, "role": role, "status": status}.items() if v}

    return render_template(
        "users/index.html",
        pagination=pagination, filters=filters, roles=ROLES, statuses=STATUSES,
    )
