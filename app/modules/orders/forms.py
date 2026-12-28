"""Đọc và kiểm tra form đơn hàng. Không ghi gì vào database."""
import re

from flask import request

from app.extensions import db
from app.formatting import format_money, parse_money
from app.modules.products.forms import MAX_PRICE
from app.modules.products.models import Product
from app.modules.suppliers.forms import PHONE_RE
from app.modules.suppliers.models import Supplier

ID_RE = re.compile(r"[0-9]{1,9}")
QUANTITY_RE = re.compile(r"0*[1-9][0-9]{0,8}")      # số nguyên từ 1 đến 999999999

# Các ô ở đầu đơn, tùy loại đơn (BR-25: đơn bán chỉ lưu người nhận, không quản lý khách hàng)
FIELDS = {
    "purchase": ["supplier_id", "note"],
    "sales": ["recipient_name", "recipient_phone", "shipping_address", "note"],
}
LABELS = {
    "supplier_id": "nhà cung cấp", "recipient_name": "tên người nhận",
    "recipient_phone": "số điện thoại", "shipping_address": "địa chỉ giao", "note": "ghi chú",
}
LIMITS = {"recipient_name": 100, "shipping_address": 255, "note": 500}

# Có người vừa xóa sản phẩm, sau lúc ta kiểm tra và trước lúc ta lưu
CONFLICT = "Có sản phẩm vừa bị xóa. Hãy kiểm tra lại các dòng."


def load_options(model, chosen):
    """Mục cho ô chọn: những mục còn dùng được, cộng mục đang chọn để không bị mất khi sửa."""
    chosen = [int(i) for i in chosen if ID_RE.fullmatch(i)]
    return db.session.scalars(
        db.select(model)
        .where(db.or_(model.status == "active", model.id.in_(chosen)))
        .order_by(model.name, model.id)
    ).all()


def read_order(order_type):
    """Lấy các ô từ form, giữ nguyên dạng chữ để hiện lại nếu có lỗi."""
    def clean(text):
        return " ".join(text.split())

    data = {name: clean(request.form.get(name, "")) for name in FIELDS[order_type]}
    if order_type == "sales":
        data["recipient_phone"] = re.sub(r"[\s.()-]", "", data["recipient_phone"])

    # Mỗi dòng sản phẩm gửi lên 3 ô cùng tên, ghép lại theo thứ tự
    columns = [request.form.getlist(name) for name in ("product_id", "quantity", "unit_price")]
    rows = [[clean(text) for text in row] for row in zip(*columns)]
    data["lines"] = [
        {"product_id": product_id, "quantity": quantity, "unit_price": price}
        for product_id, quantity, price in rows
        if product_id or quantity or price             # bỏ qua dòng để trống hoàn toàn
    ]
    return data


def order_to_form(order, fields=None):
    """Dữ liệu trong database -> chữ để điền sẵn vào form sửa. Phiếu nhập cũng dùng, với fields riêng."""
    data = {name: str(getattr(order, name) or "") for name in fields or FIELDS[order.type]}
    data["lines"] = [
        {
            "product_id": str(line.product_id), "quantity": str(line.quantity),
            "unit_price": format_money(line.unit_price).removesuffix(" đ"),
        }
        for line in order.lines
    ]
    return data


def validate_order(order_type, data):
    """Trả về (values, errors). values đã đổi đúng kiểu, chỉ dùng khi errors rỗng.

    values["lines"] có dạng {id sản phẩm: (số lượng, đơn giá)}.
    errors["rows"] có dạng {số thứ tự dòng: câu báo lỗi}.
    """
    values = {name: data[name] or None for name in FIELDS[order_type]}
    errors = {}

    for name, limit in LIMITS.items():
        if len(data.get(name, "")) > limit:
            errors[name] = f"Tối đa {limit} ký tự."

    if order_type == "purchase":
        supplier = None
        if ID_RE.fullmatch(data["supplier_id"]):
            supplier = db.session.get(Supplier, int(data["supplier_id"]))
        if supplier is None:
            errors["supplier_id"] = "Hãy chọn nhà cung cấp."
        elif not supplier.is_active:
            errors["supplier_id"] = f"{supplier.name} đã dừng hợp tác."
        else:
            values["supplier_id"] = supplier.id
    else:
        for name in ("recipient_name", "shipping_address"):
            if not data[name]:
                errors[name] = f"Hãy nhập {LABELS[name]}."
        if not PHONE_RE.fullmatch(data["recipient_phone"]):
            errors["recipient_phone"] = "Số điện thoại gồm 8 đến 15 chữ số."

    values["lines"], rows = validate_lines(data["lines"])
    if not data["lines"]:
        errors["lines"] = "Phải có ít nhất một sản phẩm."
    if rows:
        errors["rows"] = rows
    return values, errors


def validate_lines(lines):
    """Kiểm tra từng dòng sản phẩm. Mỗi dòng chỉ báo lỗi đầu tiên."""
    ids = {int(line["product_id"]) for line in lines if ID_RE.fullmatch(line["product_id"])}
    # Lấy mọi sản phẩm bằng một câu truy vấn, không hỏi database từng dòng
    products = {p.id: p for p in db.session.scalars(db.select(Product).where(Product.id.in_(ids)))}

    values, rows = {}, {}
    for number, line in enumerate(lines):
        product = products.get(int(line["product_id"])) if ID_RE.fullmatch(line["product_id"]) else None
        price = parse_money(line["unit_price"])        # NFR-07: Decimal, không dùng float

        if product is None:
            rows[number] = "Hãy chọn sản phẩm."
        elif not product.is_active:
            rows[number] = f"{product.name} đã ngừng kinh doanh."
        elif product.id in values:
            rows[number] = f"{product.name} đã có ở dòng trên. Hãy tăng số lượng dòng đó."
        elif not QUANTITY_RE.fullmatch(line["quantity"]):
            rows[number] = "Số lượng là số nguyên từ 1 đến 999999999."
        elif price is None:
            rows[number] = "Đơn giá là số tiền không âm, ví dụ: 25000 hoặc 25.000."
        elif price > MAX_PRICE:
            rows[number] = "Đơn giá quá lớn."
        else:
            values[product.id] = (int(line["quantity"]), price)
    return values, rows
