from flask import render_template, request, redirect, url_for
from flask_login import login_user, logout_user, login_required, current_user
from sqlalchemy import or_

from app.modules.auth import auth_bp
from app.modules.auth.models import User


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
        return redirect(url_for("home"))

    return render_template("login.html", error=error, identity=identity), 401


@auth_bp.post("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("auth.login"))