from flask import flash, redirect, render_template, request, url_for
from sqlalchemy import and_, or_
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.modules.activity.services import log_action
from app.modules.auth.decorators import admin_required
from app.modules.auth.models import User
from app.modules.users import services, users_bp
from app.modules.users.forms import (
    ROLES, read_account, read_profile, validate_account, validate_profile,
)

PER_PAGE = 20

# Giá trị trên URL -> nhãn hiện trong ô lọc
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


@users_bp.route("/new", methods=["GET", "POST"])
@admin_required
def create():
    """UC-07.3: thêm nhân viên là tạo luôn tài khoản."""
    if request.method == "GET":
        return render_template("users/form.html", user=None, data={"role": "staff"}, errors={}, roles=ROLES)

    data = read_profile() | read_account()
    password = request.form.get("password", "")
    errors = validate_profile(data) | validate_account(data, password)

    if not errors:
        user = User(
            full_name=data["full_name"], email=data["email"], phone=data["phone"] or None,
            username=data["username"], role=data["role"],
            must_change_password=True,    # BR-20: admin đang biết mật khẩu này
        )
        user.set_password(password)
        try:
            db.session.add(user)
            db.session.flush()            # gửi INSERT ngay để có user.id, nhưng chưa lưu hẳn
            log_action("create_user", "user", user.id, f"Thêm {user.username}, vai trò {ROLES[user.role]}")
            db.session.commit()
        except IntegrityError:
            # Có người vừa tạo trùng, sau lúc ta kiểm tra và trước lúc ta lưu
            db.session.rollback()
            errors["form"] = "Tên đăng nhập hoặc email vừa có người dùng. Hãy kiểm tra lại."
        else:
            flash(f"Đã thêm nhân viên {data['full_name']}.", "success")
            return redirect(url_for("users.index"))

    return render_template("users/form.html", user=None, data=data, errors=errors, roles=ROLES), 400


@users_bp.route("/<int:user_id>/edit", methods=["GET", "POST"])
@admin_required
def edit(user_id):
    """UC-07.4: sửa họ tên, email, số điện thoại. Vai trò và khóa tài khoản làm riêng ở UC-08."""
    user = db.get_or_404(User, user_id)
    old = {"full_name": user.full_name, "email": user.email, "phone": user.phone or ""}

    if request.method == "GET":
        return render_template("users/form.html", user=user, data=old, errors={},
                               roles=ROLES, statuses=STATUSES)

    data = read_profile()
    errors = validate_profile(data, user)

    if not errors:
        changes = [f"{name}: {old[name] or 'trống'} → {data[name] or 'trống'}"
                   for name in old if old[name] != data[name]]
        if not changes:
            flash("Không có gì thay đổi.", "info")
            return redirect(url_for("users.index"))

        user.full_name = data["full_name"]
        user.email = data["email"]
        user.phone = data["phone"] or None
        log_action("update_user", "user", user.id, "; ".join(changes))
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            errors["form"] = "Email vừa có người dùng. Hãy kiểm tra lại."
        else:
            flash(f"Đã lưu thông tin của {data['full_name']}.", "success")
            return redirect(url_for("users.index"))

    return render_template("users/form.html", user=user, data=data, errors=errors,
                           roles=ROLES, statuses=STATUSES), 400


def run_action(user_id, action, *args):
    """Chạy một thao tác trong services.py, rồi quay về trang sửa kèm thông báo."""
    user = services.get_for_update(user_id)
    try:
        message = action(user, *args)
        db.session.commit()       # lưu thay đổi và nhật ký cùng lúc, nhả khóa dòng
        flash(message, "success")
    except services.AccountError as error:
        db.session.rollback()
        flash(str(error), "error")
    return redirect(url_for("users.edit", user_id=user_id))


# Các thao tác dưới đây đổi dữ liệu nên chỉ nhận POST (NFR-06)

@users_bp.post("/<int:user_id>/role")
@admin_required
def change_role(user_id):
    return run_action(user_id, services.change_role, request.form.get("role", ""))


@users_bp.post("/<int:user_id>/lock")
@admin_required
def lock(user_id):
    return run_action(user_id, services.lock)


@users_bp.post("/<int:user_id>/unlock")
@admin_required
def unlock(user_id):
    return run_action(user_id, services.unlock)


@users_bp.post("/<int:user_id>/resign")
@admin_required
def resign(user_id):
    return run_action(user_id, services.resign, request.form.get("confirm") == "yes")


@users_bp.post("/<int:user_id>/reset-password")
@admin_required
def reset_password(user_id):
    return run_action(user_id, services.reset_password, request.form.get("new_password", ""))
