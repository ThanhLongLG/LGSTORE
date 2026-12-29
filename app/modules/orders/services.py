"""Tạo và sửa đơn hàng.

Mỗi hàm kiểm tra quy tắc, sửa đơn, ghi nhật ký rồi trả về kết quả.
Sai quy tắc thì báo BusinessError. Không hàm nào commit: việc đó do route làm.
"""
from flask import abort
from flask_login import current_user

from app.errors import BusinessError
from app.extensions import db
from app.formatting import format_money
from app.modules.activity.services import log_action
from app.modules.documents.models import StockDocument
from app.modules.orders.forms import FIELDS, LABELS
from app.modules.orders.models import Order, OrderLine
from app.modules.products.models import Product
from app.modules.suppliers.models import Supplier

PREFIXES = {"purchase": "DM", "sales": "DB"}


def get_for_update(order_id):
    """Khóa dòng đơn hàng và đọc dữ liệu mới nhất, để hai người không thao tác chồng lên nhau."""
    # populate_existing: lỡ đã đọc đơn từ trước thì vẫn phải lấy lại dữ liệu mới nhất sau khi khóa
    order = db.session.get(Order, order_id, with_for_update=True, populate_existing=True)
    if order is None:
        abort(404)
    return order


def lock_active_supplier(supplier_id):
    """Giữ nhà cung cấp ở trạng thái đang hợp tác cho tới khi lưu xong đơn.

    FOR SHARE: nhiều người cùng tạo đơn thì không phải chờ nhau, nhưng ai bấm "Dừng hợp tác"
    (cần FOR UPDATE) thì phải chờ, nên không có đơn mới lọt vào sau khi đã dừng (BR-16).
    """
    supplier = db.session.get(
        Supplier, supplier_id, with_for_update={"read": True}, populate_existing=True
    )
    if supplier is None or not supplier.is_active:
        raise BusinessError("Nhà cung cấp này vừa dừng hợp tác. Hãy chọn nhà cung cấp khác.")


def create_order(order_type, values):
    """UC-03.1, UC-03.3. values là kết quả của validate_order."""
    if order_type == "purchase":
        lock_active_supplier(values["supplier_id"])

    # Lấy trước số id kế tiếp để làm mã đơn. Hai người cùng tạo cũng không bao giờ nhận trùng số
    order_id = db.session.scalar(db.select(db.func.nextval("orders_id_seq")))
    order = Order(
        id=order_id, code=f"{PREFIXES[order_type]}-{order_id:04d}", type=order_type,
        created_by=current_user.id, **{name: values[name] for name in FIELDS[order_type]},
    )
    sync_lines(order, values["lines"])
    db.session.add(order)
    log_action("create_order", "order", order_id,
               f"Tạo {order.code}: {len(order.lines)} sản phẩm, tổng {format_money(order.total)}")
    return order


def require_pending(order):
    """BR-09: chỉ đơn đang chờ duyệt mới được sửa."""
    if not order.is_pending:
        raise BusinessError(f"Đơn {order.code} không còn chờ duyệt.")


def sync_lines(order, lines, line_model=OrderLine):
    """Sửa order.lines cho khớp với lines, dạng {id sản phẩm: (số lượng, đơn giá)}.

    Phiếu kho cũng dùng hàm này, với line_model=StockDocumentLine.
    """
    old = {line.product_id: line for line in order.lines}
    for product_id, line in old.items():
        if product_id not in lines:
            order.lines.remove(line)
        else:
            line.quantity, line.unit_price = lines[product_id]
    for product_id, line in lines.items():
        if product_id not in old:
            order.lines.append(line_model(product_id=product_id, quantity=line[0], unit_price=line[1]))


def update_order(order, values):
    """UC-03.7. Trả về False nếu không có gì thay đổi."""
    require_pending(order)
    if order.is_purchase:
        lock_active_supplier(values["supplier_id"])

    changes = describe_changes(order, values)
    if not changes:
        return False
    for name in FIELDS[order.type]:
        setattr(order, name, values[name])
    sync_lines(order, values["lines"])
    log_action("update_order", "order", order.id, f"{order.code}: " + "; ".join(changes))
    return True


def approve(order):
    """UC-03.8. Trả về câu thông báo thành công."""
    require_pending(order)
    order.status = "approved"
    order.approved_by = current_user.id
    order.approved_at = db.func.now()
    log_action("approve_order", "order", order.id, f"Duyệt {order.code}")
    return f"Đã duyệt đơn {order.code}"


def cancel(order):
    """UC-03.9, BR-10. Trả về câu thông báo thành công."""
    if order.status not in ("pending", "approved"):
        raise BusinessError(f"Không thể hủy đơn {order.code}: đơn đã hủy, hoặc đã nhập/xuất kho.")
    codes = db.session.scalars(
        db.select(StockDocument.code)
        .where(
            StockDocument.status == "pending",
            db.or_(StockDocument.purchase_order_id == order.id, StockDocument.sales_order_id == order.id),
        )
        .order_by(StockDocument.id)
    ).all()
    if codes:
        raise BusinessError(f"Không thể hủy đơn {order.code}: còn phiếu {', '.join(codes)} chờ duyệt.")
    order.status = "cancelled"
    log_action("cancel_order", "order", order.id, f"Hủy {order.code}")
    return f"Đã hủy đơn {order.code}"


def describe_changes(order, values, fields=None):
    """Danh sách câu mô tả thay đổi để ghi nhật ký, vd: 'Nước suối: 10 × 5.000 đ → 12 × 5.000 đ'.

    Phiếu nhập cũng dùng hàm này, với fields riêng.
    """
    changes = []
    for name in fields or FIELDS[order.type]:
        before, after = getattr(order, name), values[name]
        if before != after:
            if name == "supplier_id":      # ghi tên, không ghi số id
                before, after = order.supplier.name, db.session.get(Supplier, after).name
            changes.append(f"{LABELS[name]}: {before or 'trống'} → {after or 'trống'}")

    old = {line.product_id: (line.quantity, line.unit_price) for line in order.lines}
    new = values["lines"]
    names = dict(db.session.execute(
        db.select(Product.id, Product.name).where(Product.id.in_(old.keys() | new.keys()))
    ).all())

    def text(line):
        return f"{line[0]} × {format_money(line[1])}" if line else "không có"

    for product_id in [*old, *(i for i in new if i not in old)]:
        before, after = old.get(product_id), new.get(product_id)
        if before != after:
            changes.append(f"{names[product_id]}: {text(before)} → {text(after)}")
    return changes
