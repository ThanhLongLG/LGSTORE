"""Đọc và kiểm tra form phiếu điều chỉnh. Không ghi gì vào database.

Phiếu nhập dùng chung form với đơn mua (orders/forms.py), phiếu xuất chỉ có ô ghi chú (routes.py).
"""
import re

from flask import request

from app.extensions import db
from app.modules.orders.forms import ID_RE, LIMITS
from app.modules.products.models import Product

CHANGE_RE = re.compile(r"[+-]?0*[1-9][0-9]{0,8}")       # BR-27: số nguyên khác 0, có thể có dấu
MAX_REASON = 255


def read_adjustment():
    """Lấy các ô từ form, giữ nguyên dạng chữ để hiện lại nếu có lỗi."""
    def clean(text):
        return " ".join(text.split())

    # Mỗi dòng gửi lên 3 ô cùng tên, ghép lại theo thứ tự
    columns = [request.form.getlist(name) for name in ("product_id", "quantity", "reason")]
    rows = [[clean(text) for text in row] for row in zip(*columns)]
    return {
        "note": clean(request.form.get("note", "")),
        "lines": [
            # Chép số từ Word, Excel thì dấu trừ thường là ký tự khác, đổi về dấu trừ trên bàn phím
            {"product_id": product_id, "quantity": re.sub("[−–]", "-", quantity).replace(" ", ""), "reason": reason}
            for product_id, quantity, reason in rows
            if product_id or quantity or reason         # bỏ qua dòng để trống hoàn toàn
        ],
    }


def adjustment_to_form(document):
    """Dữ liệu trong database -> chữ để điền sẵn vào form sửa."""
    return {
        "note": document.note or "",
        "lines": [
            {"product_id": str(line.product_id), "quantity": f"{line.quantity:+d}", "reason": line.reason}
            for line in document.lines
        ],
    }


def validate_adjustment(data):
    """Trả về (values, errors). values đã đổi đúng kiểu, chỉ dùng khi errors rỗng.

    values["lines"] có dạng {id sản phẩm: (số lượng tăng giảm, lý do)}.
    errors["rows"] có dạng {số thứ tự dòng: câu báo lỗi}.
    """
    values, errors = {"note": data["note"] or None}, {}
    if len(data["note"]) > LIMITS["note"]:
        errors["note"] = f"Tối đa {LIMITS['note']} ký tự."

    values["lines"], rows = validate_lines(data["lines"])
    if not data["lines"]:
        errors["lines"] = "Phải có ít nhất một sản phẩm."
    if rows:
        errors["rows"] = rows
    return values, errors


def validate_lines(lines):
    """Kiểm tra từng dòng. Mỗi dòng chỉ báo lỗi đầu tiên."""
    ids = {int(line["product_id"]) for line in lines if ID_RE.fullmatch(line["product_id"])}
    # Lấy mọi sản phẩm bằng một câu truy vấn, không hỏi database từng dòng
    products = {p.id: p for p in db.session.scalars(db.select(Product).where(Product.id.in_(ids)))}

    values, rows = {}, {}
    for number, line in enumerate(lines):
        product = products.get(int(line["product_id"])) if ID_RE.fullmatch(line["product_id"]) else None

        if product is None:
            rows[number] = "Hãy chọn sản phẩm."
        elif not product.is_active:
            rows[number] = f"{product.name} đã ngừng kinh doanh."
        elif product.id in values:
            rows[number] = f"{product.name} đã có ở dòng trên. Hãy gộp vào dòng đó."
        elif not CHANGE_RE.fullmatch(line["quantity"]):
            rows[number] = "Số lượng là số nguyên khác 0, ví dụ: 5 để tăng, -5 để giảm."
        elif not line["reason"]:
            rows[number] = "Hãy nhập lý do."
        elif len(line["reason"]) > MAX_REASON:
            rows[number] = f"Lý do tối đa {MAX_REASON} ký tự."
        else:
            values[product.id] = (int(line["quantity"]), line["reason"])
    return values, rows
