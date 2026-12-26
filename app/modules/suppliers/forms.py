"""Đọc và kiểm tra form nhà cung cấp. Không ghi gì vào database."""
import re

from flask import request

from app.extensions import db
from app.modules.suppliers.models import Supplier
from app.modules.users.forms import EMAIL_RE

# 10 số (công ty), 10 số-3 số (chi nhánh), hoặc 12 số (cá nhân, hộ kinh doanh dùng số căn cước)
TAX_CODE_RE = re.compile(r"[0-9]{10}(-[0-9]{3})?|[0-9]{12}")
PHONE_RE = re.compile(r"\+?[0-9]{8,15}")      # từ 8 số, vì tổng đài dạng 1900 1234

LABELS = {
    "name": "tên", "tax_code": "mã số thuế", "phone": "số điện thoại",
    "email": "email", "address": "địa chỉ",
}


def read_supplier():
    """Lấy các ô từ form và chuẩn hóa. Ô không bắt buộc mà bỏ trống thì thành None."""
    def text(name):
        return " ".join(request.form.get(name, "").split())

    tax_code = re.sub(r"[\s.-]", "", text("tax_code"))
    if len(tax_code) == 13:            # 0123456789001 và 0123456789-001 là một
        tax_code = f"{tax_code[:10]}-{tax_code[10:]}"

    return {
        "name": text("name"),
        "tax_code": tax_code,
        "phone": re.sub(r"[\s.()-]", "", text("phone")) or None,
        "email": text("email").lower() or None,
        "address": text("address") or None,
    }


def check_tax_code(tax_code, supplier=None):
    """BR-15: trả về câu báo lỗi, hoặc None nếu mã số thuế dùng được.

    supplier: nhà cung cấp đang được sửa; None nghĩa là đang thêm mới.
    """
    if not TAX_CODE_RE.fullmatch(tax_code):
        return "Mã số thuế gồm 10 số, 12 số, hoặc 10 số-3 số."
    owner = db.session.scalar(db.select(Supplier).where(Supplier.tax_code == tax_code))
    if not owner or owner is supplier:
        return None
    if not owner.is_active:
        return f"Mã số thuế này là của {owner.name}, đã dừng hợp tác. Hãy mở hợp tác lại thay vì thêm mới."
    return f"Mã số thuế này là của {owner.name}."


def validate_supplier(data, supplier=None):
    """Trả về dict {tên ô: câu báo lỗi}. Rỗng nghĩa là hợp lệ."""
    errors = {}

    if not data["name"]:
        errors["name"] = "Hãy nhập tên nhà cung cấp."
    elif len(data["name"]) > 150:
        errors["name"] = "Tối đa 150 ký tự."

    tax_code_error = check_tax_code(data["tax_code"], supplier)
    if tax_code_error:
        errors["tax_code"] = tax_code_error

    if data["phone"] and not PHONE_RE.fullmatch(data["phone"]):
        errors["phone"] = "Số điện thoại gồm 8 đến 15 chữ số."

    if data["email"] and not EMAIL_RE.fullmatch(data["email"]):
        errors["email"] = "Email không đúng, ví dụ đúng: lienhe@congty.vn."
    elif data["email"] and len(data["email"]) > 120:
        errors["email"] = "Tối đa 120 ký tự."

    if data["address"] and len(data["address"]) > 255:
        errors["address"] = "Tối đa 255 ký tự."

    return errors
