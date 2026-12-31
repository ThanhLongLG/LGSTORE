from flask import flash, render_template, request, redirect, url_for
from flask_login import login_user, logout_user, login_required, current_user
from sqlalchemy import or_

from app.extensions import db, login_manager
from app.modules.auth import auth_bp
from app.modules.auth.models import User

def is_safe_next(url):
    """Chỉ cho quay lại trang trong app, chặn link dẫn sang trang khác (open redirect)."""
    if not url:
        return False
    if not url.isprintable():
        return False
    return url.startswith("/") and not url.startswith(("//", "/\\"))
    

@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    # Đã đăng nhập rồi thì về trang chủ
    if current_user.is_authenticated:
        return redirect(url_for("home"))

    # Mới mở trang: chỉ hiện form
    if request.method == "GET":
        return render_template("login.html")

    # Bấm nút Đăng nhập: lấy dữ liệu từ form
    identity = request.form.get("identity", "").strip()
    password = request.form.get("password", "")
    remember = bool(request.form.get("remember"))

    # Tìm user theo email hoặc username
    user = User.query.filter(
        or_(User.email == identity.lower(), User.username == identity)
    ).first()

    if user is None or not user.check_password(password):
        error = "Tài khoản hoặc mật khẩu không đúng."
    elif not user.is_active:
        error = "Tài khoản đã bị khóa. Liên hệ quản trị viên."
    else:
        login_user(user, remember=remember)
        next_url = request.args.get("next")
        if is_safe_next(next_url):
            return redirect(next_url)
        return redirect(url_for("home"))

    return render_template("login.html", error=error, identity=identity), 401


@auth_bp.post("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("auth.login"))


@login_manager.unauthorized_handler
def go_to_login():
    """Người chưa đăng nhập thì sang trang đăng nhập, chỉ nhớ lại trang mở bằng GET."""
    flash(login_manager.login_message)
    next_url = None
    if request.method == "GET":               
        next_url = request.full_path    
    return redirect(url_for("auth.login", next=next_url))

MIN_PASSWORD_LENGTH = 8  # trùng với lệnh flask auth create-admin


@auth_bp.route("/change-password", methods=["GET", "POST"])
@login_required
def change_password():
    if request.method == "GET":
        return render_template("change_password.html")

    current = request.form.get("current_password", "")
    new = request.form.get("new_password", "")
    confirm = request.form.get("confirm_password", "")

    # Kiểm tra lần lượt, gặp lỗi đầu tiên thì dừng
    if not current_user.check_password(current):
        error = "Mật khẩu hiện tại không đúng."
    elif len(new) < MIN_PASSWORD_LENGTH:
        error = f"Mật khẩu mới phải có ít nhất {MIN_PASSWORD_LENGTH} ký tự."
    elif new != confirm:
        error = "Nhập lại mật khẩu mới không khớp."
    elif new == current:
        error = "Mật khẩu mới phải khác mật khẩu hiện tại."
    else:
        current_user.set_password(new)             # trộn pepper rồi băm (NFR-01)
        current_user.must_change_password = False  # BR-20: đã đổi xong
        db.session.commit()
        return redirect(url_for("home"))

    return render_template("change_password.html", error=error), 400


# BR-20: những endpoint vẫn vào được khi đang bị bắt đổi mật khẩu
ALLOWED_WHILE_MUST_CHANGE = {"auth.change_password", "auth.logout", "static"}


@auth_bp.before_app_request
def require_password_change():
    """BR-20: mật khẩu do admin đặt (tạo mới hoặc đặt lại) thì phải đổi trước khi làm việc khác."""
    if (
        current_user.is_authenticated
        and current_user.must_change_password
        and request.endpoint not in ALLOWED_WHILE_MUST_CHANGE
    ):
        return redirect(url_for("auth.change_password"))
