"""Đọc và kiểm tra form danh mục. Không ghi gì vào database."""
from flask import request

from app.extensions import db
from app.modules.categories.models import Category


def read_category():
    return {
        "name": " ".join(request.form.get("name", "").split()),   # bỏ khoảng trắng thừa
        "description": request.form.get("description", "").strip(),
    }


def validate_category(data, category=None):
    """Trả về dict {tên ô: câu báo lỗi}. category: danh mục đang sửa, để không báo trùng với chính nó."""
    errors = {}

    if not data["name"]:
        errors["name"] = "Hãy nhập tên danh mục."
    elif len(data["name"]) > 100:
        errors["name"] = "Tên danh mục tối đa 100 ký tự."
    else:
        # "Đồ uống" và "đồ uống" coi là trùng; UNIQUE của database thì phân biệt hoa thường
        same = db.session.scalar(
            db.select(Category).where(db.func.lower(Category.name) == data["name"].lower()).limit(1)
        )
        if same is not None and same != category:
            errors["name"] = "Tên danh mục này đã có."

    if len(data["description"]) > 500:
        errors["description"] = "Mô tả tối đa 500 ký tự."

    return errors
