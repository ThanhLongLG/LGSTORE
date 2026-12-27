"""Đọc và kiểm tra form kho. Không ghi gì vào database."""
from flask import request

# Không có mã kho: sidebar và chân trang ghi thẳng WH-01 nên không cho sửa
LABELS = {"name": "tên", "address": "địa chỉ"}


def read_warehouse():
    """Lấy các ô từ form. Địa chỉ bỏ trống thì thành None."""
    def text(name):
        return " ".join(request.form.get(name, "").split())

    return {"name": text("name"), "address": text("address") or None}


def validate_warehouse(data):
    """Trả về dict {tên ô: câu báo lỗi}. Rỗng nghĩa là hợp lệ."""
    errors = {}

    if not data["name"]:
        errors["name"] = "Hãy nhập tên kho."
    elif len(data["name"]) > 100:
        errors["name"] = "Tối đa 100 ký tự."

    if data["address"] and len(data["address"]) > 255:
        errors["address"] = "Tối đa 255 ký tự."

    return errors
