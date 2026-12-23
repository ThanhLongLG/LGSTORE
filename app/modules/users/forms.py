"""Đọc và kiểm tra dữ liệu form nhân viên. Không ghi gì vào database."""
import re

from flask import request

from app.extensions import db
from app.modules.auth.models import User
from app.modules.auth.routes import MIN_PASSWORD_LENGTH

ROLES = {"admin": "Quản trị", "staff": "Nhân viên"}

# Không cho ký tự @ trong username: ô đăng nhập nhận cả email lẫn username,
# cho phép @ thì username của người này có thể trùng email của người khác.
USERNAME_RE = re.compile(r"[a-z0-9._-]{3,50}")
EMAIL_RE = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
PHONE_RE = re.compile(r"\+?[0-9]{9,15}")


def read_profile():
    """Lấy các ô hồ sơ từ form và chuẩn hóa."""
    return {
        "full_name": " ".join(request.form.get("full_name", "").split()),   # bỏ khoảng trắng thừa
        "email": request.form.get("email", "").strip().lower(),             # email luôn lưu chữ thường
        "phone": re.sub(r"[\s.-]", "", request.form.get("phone", "")),      # 0912 345 678 -> 0912345678
    }


def read_account():
    """Lấy các ô chỉ có khi thêm mới."""
    return {
        "username": request.form.get("username", "").strip().lower(),
        "role": request.form.get("role", ""),
    }


def validate_profile(data, user=None):
    """Trả về dict {tên ô: câu báo lỗi}. Rỗng nghĩa là hợp lệ.

    user: người đang được sửa, để không báo trùng email với chính họ.
    """
    errors = {}

    if not data["full_name"]:
        errors["full_name"] = "Hãy nhập họ tên."
    elif len(data["full_name"]) > 120:
        errors["full_name"] = "Họ tên tối đa 120 ký tự."

    if not EMAIL_RE.fullmatch(data["email"]):
        errors["email"] = "Email không đúng, ví dụ đúng: lan@congty.vn."
    elif len(data["email"]) > 120:
        errors["email"] = "Email tối đa 120 ký tự."
    else:
        owner = db.session.scalar(db.select(User).where(User.email == data["email"]))
        if owner is not None and owner != user:
            errors["email"] = "Email này đã có người dùng."

    if data["phone"] and not PHONE_RE.fullmatch(data["phone"]):
        errors["phone"] = "Số điện thoại gồm 9 đến 15 chữ số."

    return errors


def validate_account(data, password):
    errors = {}

    if not USERNAME_RE.fullmatch(data["username"]):
        errors["username"] = "Dùng 3 đến 50 ký tự: chữ không dấu, số, dấu chấm, gạch ngang, gạch dưới."
    elif db.session.scalar(
        db.select(User).where(db.func.lower(User.username) == data["username"])
    ):
        errors["username"] = "Tên đăng nhập này đã có người dùng."

    if data["role"] not in ROLES:
        errors["role"] = "Hãy chọn vai trò."

    if len(password) < MIN_PASSWORD_LENGTH:
        errors["password"] = f"Mật khẩu phải có ít nhất {MIN_PASSWORD_LENGTH} ký tự."

    return errors
