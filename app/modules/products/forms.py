"""Đọc và kiểm tra form sản phẩm. Không ghi gì vào database."""
import re

from flask import request

from app.extensions import db
from app.formatting import format_money, parse_money
from app.modules.categories.models import Category
from app.modules.products.models import Product

CODE_RE = re.compile(r"[A-Z0-9._-]{1,30}")
MAX_PRICE = 9_999_999_999      # cột price là numeric(12, 2): 10 chữ số trước dấu phẩy
MAX_MIN_STOCK = 999_999_999

LABELS = {
    "code": "mã", "name": "tên", "category_id": "danh mục",
    "unit": "đơn vị", "price": "giá", "min_stock": "tồn tối thiểu",
}


def read_product():
    """Lấy các ô từ form, giữ nguyên dạng chữ để hiện lại nếu có lỗi."""
    def text(name):
        return " ".join(request.form.get(name, "").split())

    data = {name: text(name) for name in LABELS}
    data["code"] = data["code"].upper()     # BR-05: sp01 và SP01 là một
    return data


def product_to_form(product):
    """Dữ liệu trong database -> chữ để điền sẵn vào form sửa."""
    return {
        "code": product.code, "name": product.name, "unit": product.unit,
        "category_id": str(product.category_id),
        "price": format_money(product.price).removesuffix(" đ"),
        "min_stock": str(product.min_stock),
    }


def validate_product(data, product=None):
    """Trả về (values, errors). values đã đổi đúng kiểu, chỉ dùng khi errors rỗng."""
    values, errors = dict(data), {}

    if not CODE_RE.fullmatch(data["code"]):
        errors["code"] = "Dùng 1 đến 30 ký tự: chữ không dấu, số, dấu chấm, gạch ngang, gạch dưới."
    else:
        same = db.session.scalar(db.select(Product).where(Product.code == data["code"]))
        if same is not None and same != product:
            errors["code"] = "Mã sản phẩm này đã có."     # BR-05

    for name, limit in {"name": 150, "unit": 20}.items():
        if not data[name]:
            errors[name] = f"Hãy nhập {LABELS[name]}."
        elif len(data[name]) > limit:
            errors[name] = f"Tối đa {limit} ký tự."

    category = None
    if re.fullmatch(r"[0-9]{1,9}", data["category_id"]):
        category = db.session.get(Category, int(data["category_id"]))
    if category is None:
        errors["category_id"] = "Hãy chọn danh mục."
    else:
        values["category_id"] = category.id

    values["price"] = parse_money(data["price"])          # NFR-07: Decimal, không dùng float
    if values["price"] is None:
        errors["price"] = "Nhập số tiền không âm, ví dụ: 25000 hoặc 25.000."
    elif values["price"] > MAX_PRICE:
        errors["price"] = "Giá quá lớn."

    if not re.fullmatch(r"[0-9]{1,9}", data["min_stock"]):
        errors["min_stock"] = "Nhập số nguyên từ 0 đến 999999999."
    else:
        values["min_stock"] = int(data["min_stock"])

    return values, errors
