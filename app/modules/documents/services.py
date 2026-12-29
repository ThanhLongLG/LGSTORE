"""Lập, sửa, duyệt và hủy phiếu kho.

Mỗi hàm kiểm tra quy tắc, sửa phiếu, ghi nhật ký rồi trả về kết quả.
Sai quy tắc thì báo BusinessError. Không hàm nào commit: việc đó do route làm.
"""
from flask import abort
from flask_login import current_user

from app.errors import BusinessError
from app.extensions import db
from app.modules.activity.services import log_action
from app.modules.documents.models import StockDocument, StockDocumentLine, StockMovement
from app.modules.orders import services as order_services
from app.modules.orders.models import Order
from app.modules.products.models import Product
from app.modules.warehouses.models import Warehouse
from app.modules.warehouses.services import lock_stocks

PREFIXES = {"import": "PN", "export": "PX", "adjustment": "DC"}
IMPORT_FIELDS = ["supplier_id", "note"]


def get_for_update(document_id):
    """Khóa dòng phiếu và đọc dữ liệu mới nhất, để hai người không thao tác chồng lên nhau."""
    document = db.session.get(StockDocument, document_id, with_for_update=True)
    if document is None:
        abort(404)
    return document


def require_pending(document):
    """BR-01, BR-04: chỉ phiếu đang chờ duyệt mới được sửa, duyệt hoặc hủy."""
    if not document.is_pending:
        raise BusinessError(f"Phiếu {document.code} không còn chờ duyệt.")


# ---- Đơn mua ----

def require_can_receive(order):
    if not order.can_receive:
        raise BusinessError(f"Đơn {order.code} không ở trạng thái nhận hàng nên không lập phiếu nhập được.")


def lock_order_to_receive(order_id):
    """Giữ đơn mua ở trạng thái nhận hàng cho tới khi lưu xong phiếu.

    FOR SHARE: ai muốn hủy đơn (cần FOR UPDATE) thì phải chờ, rồi sẽ thấy phiếu mới này (BR-10).
    """
    order = db.session.get(Order, order_id, with_for_update={"read": True}, populate_existing=True)
    require_can_receive(order)
    return order


def remaining_quantities(order):
    """Số lượng còn thiếu của từng sản phẩm trên đơn mua, dạng {id sản phẩm: số lượng}.

    Chỉ trừ phiếu nhập ĐÃ DUYỆT: phiếu chờ duyệt thì hàng chưa vào kho (BR-03).
    """
    received = dict(db.session.execute(
        db.select(StockDocumentLine.product_id, db.func.sum(StockDocumentLine.quantity))
        .join(StockDocument, StockDocument.id == StockDocumentLine.document_id)
        .where(StockDocument.purchase_order_id == order.id, StockDocument.status == "approved")
        .group_by(StockDocumentLine.product_id)
    ).all())
    return {line.product_id: line.quantity - received.get(line.product_id, 0) for line in order.lines}


def check_remaining(order, quantities):
    """BR-30: chỉ nhập sản phẩm có trên đơn và không quá số còn thiếu. quantities: {id sản phẩm: số lượng}."""
    remaining = remaining_quantities(order)
    if not quantities.keys() <= remaining.keys():
        raise BusinessError(f"Có sản phẩm không nằm trong đơn {order.code}. Hãy lập phiếu nhập riêng cho sản phẩm đó.")
    for line in order.lines:
        if quantities.get(line.product_id, 0) > remaining[line.product_id]:
            raise BusinessError(
                f"{line.product.name} chỉ còn thiếu {remaining[line.product_id]} {line.product.unit}"
                f" trên đơn {order.code}. Hàng giao dư thì lập phiếu nhập riêng."
            )


# ---- Đơn bán ----

def require_can_ship(order):
    if not order.can_ship:
        raise BusinessError(f"Đơn {order.code} không ở trạng thái chờ xuất kho nên không xuất được.")


def require_no_pending_export(order):
    """Mỗi phiếu xuất cả đơn (BR-24), nên đã có phiếu chờ duyệt thì phiếu thứ hai luôn thừa."""
    code = db.session.scalar(
        db.select(StockDocument.code)
        .where(StockDocument.sales_order_id == order.id, StockDocument.status == "pending")
        .limit(1)
    )
    if code:
        raise BusinessError(f"Đơn {order.code} đã có phiếu xuất {code} đang chờ duyệt.")


def new_document(document_type, **fields):
    """Tạo phiếu mới kèm mã, chưa có dòng sản phẩm và chưa thêm vào session."""
    # Lấy trước số id kế tiếp để làm mã phiếu. Hai người cùng lập cũng không bao giờ nhận trùng số
    document_id = db.session.scalar(db.select(db.func.nextval("stock_documents_id_seq")))
    return StockDocument(
        id=document_id, code=f"{PREFIXES[document_type]}-{document_id:04d}", type=document_type,
        warehouse_id=db.session.scalars(db.select(Warehouse.id)).one(),     # GĐ1 chỉ có một kho
        created_by=current_user.id, **fields,
    )


# ---- Phiếu nhập ----

def check_import(order_id, values):
    """Khóa và kiểm tra những thứ phiếu nhập dựa vào. Phiếu theo đơn thì nhà cung cấp lấy theo đơn."""
    if order_id:
        order = lock_order_to_receive(order_id)
        check_remaining(order, {product_id: line[0] for product_id, line in values["lines"].items()})
        values["supplier_id"] = order.supplier_id
    order_services.lock_active_supplier(values["supplier_id"])


def create_import(order_id, values):
    """UC-01.1. order_id là None nếu nhập không theo đơn. values là kết quả của validate_order."""
    check_import(order_id, values)
    document = new_document(
        "import", purchase_order_id=order_id, **{name: values[name] for name in IMPORT_FIELDS},
    )
    order_services.sync_lines(document, values["lines"], StockDocumentLine)
    db.session.add(document)
    log_action("create_document", "stock_document", document.id,
               f"Lập {document.code}: {len(document.lines)} sản phẩm")
    return document


def update_import(document, values):
    """UC-01.6. Trả về False nếu không có gì thay đổi."""
    require_pending(document)
    check_import(document.purchase_order_id, values)

    changes = order_services.describe_changes(document, values, IMPORT_FIELDS)
    if not changes:
        return False
    for name in IMPORT_FIELDS:
        setattr(document, name, values[name])
    order_services.sync_lines(document, values["lines"], StockDocumentLine)
    log_action("update_document", "stock_document", document.id, f"{document.code}: " + "; ".join(changes))
    return True


# ---- Phiếu xuất ----

def create_export(order_id, values):
    """UC-01.3. Xuất đủ số lượng trên đơn (BR-24). values chỉ có ghi chú."""
    order = order_services.get_for_update(order_id)
    require_can_ship(order)
    require_no_pending_export(order)
    document = new_document("export", sales_order_id=order_id, note=values["note"])
    lines = {line.product_id: (line.quantity,line.unit_price) for line in order.lines}
    order_services.sync_lines(document,lines,StockDocumentLine)
    db.session.add(document)
    log_action("create_document", "stock_document", document.id,
                f"Lập {document.code}: {len(document.lines)} sản phẩm")
    return document


def update_export(document, values):
    """UC-01.6. Chỉ sửa được ghi chú: số lượng luôn theo đơn (BR-24). Trả về False nếu không có gì thay đổi."""
    require_pending(document)
    before, after = document.note, values["note"]
    if before == after:
        return False
    document.note = after
    log_action("update_document", "stock_document", document.id,
               f"{document.code}: ghi chú: {before or 'trống'} → {after or 'trống'}")
    return True

# ---- Phiếu điều chỉnh ----

def create_adjustment(values):
    """UC-01.11, BR-27. values["lines"] có dạng {id sản phẩm: (số lượng tăng giảm, lý do)}."""
    document = new_document("adjustment", note=values["note"])
    for product_id, (quantity, reason) in values["lines"].items():
        document.lines.append(StockDocumentLine(product_id=product_id, quantity=quantity, reason=reason))
    db.session.add(document)
    log_action("create_document", "stock_document", document.id,
               f"Lập {document.code}: {len(document.lines)} sản phẩm")
    return document


def describe_adjustment_changes(document, values):
    """Danh sách câu mô tả thay đổi để ghi nhật ký, vd: 'Nước suối: -2 (Vỡ chai) → -3 (Vỡ thùng)'. Rỗng là không đổi gì."""
    changes = []
    if document.note != values["note"]:
        changes.append(f"ghi chú: {document.note or 'trống'} → {values['note'] or 'trống'}")

    old = {line.product_id: (line.quantity, line.reason) for line in document.lines}
    new = values["lines"]
    names = dict(db.session.execute(
        db.select(Product.id, Product.name).where(Product.id.in_(old.keys() | new.keys()))
    ).all())

    def text(line):
        return f"{line[0]:+d} ({line[1]})" if line else "không có"

    for product_id in [*old, *(i for i in new if i not in old)]:
        before, after = old.get(product_id), new.get(product_id)
        if before != after:
            changes.append(f"{names[product_id]}: {text(before)} → {text(after)}")
    return changes

def update_adjustment(document, values):
    """UC-01.6, BR-27. Trả về False nếu không có gì thay đổi."""
    require_pending(document)
    changes = describe_adjustment_changes(document, values)
    if not changes:
        return False
    document.note = values['note']
    old = {line.product_id: line for line in document.lines}
    for product_id, line in old.items():
        if product_id not in values["lines"]:    
            document.lines.remove(line)
    for product_id, (quantity, reason) in values["lines"].items():
        if product_id in old:
            line = old[product_id]
            line.quantity = quantity
            line.reason = reason
        else:
            document.lines.append(StockDocumentLine(product_id=product_id, quantity=quantity, reason=reason))
    log_action("update_document", "stock_document", document.id, f"{document.code}: " + "; ".join(changes))
    return True

            
# ---- Duyệt và hủy ----

def apply_to_stock(document):
    """Đổi tồn kho theo phiếu và ghi thẻ kho. (BR-02, BR-03, BR-26)"""
    product_ids = [line.product_id for line in document.lines]
    stocks = lock_stocks(document.warehouse_id, product_ids)
    for line in document.lines:
        stock = stocks[line.product_id]
        if document.type == "export":
            change = -line.quantity
        else:
            change = line.quantity
        if stock.quantity + change < 0:
            raise BusinessError(f"{line.product.name} chỉ còn {stock.quantity} {line.product.unit} trong kho")
        stock.quantity += change
        db.session.add(
            StockMovement(
                product_id=line.product_id,
                warehouse_id=document.warehouse_id,
                document_id=document.id,
                type=document.type,
                quantity=change,
                balance_after=stock.quantity,
                created_by=current_user.id,
            )
        )


def update_received_status(order):
    """Đổi trạng thái đơn mua theo số hàng đã nhận."""
    remaining = remaining_quantities(order)
    if all(quantity == 0 for quantity in remaining.values()):
        order.status = "completed"
    else:
        order.status = "partially_received"


def approve(document):
    """UC-01.7. Trả về câu thông báo thành công."""
    require_pending(document)
    if document.purchase_order_id:
        order = order_services.get_for_update(document.purchase_order_id)
        require_can_receive(order)
        quantities = {line.product_id: line.quantity for line in document.lines}
        check_remaining(order, quantities)
    if document.sales_order_id:
        order = order_services.get_for_update(document.sales_order_id)
        require_can_ship(order)
    apply_to_stock(document)
    document.status = "approved"
    document.approved_by = current_user.id
    document.approved_at = db.func.now()
    if document.purchase_order_id:
        update_received_status(order)
    if document.sales_order_id:
        order.status = "shipped"
    log_action("approve_document", "stock_document", document.id, f"Duyệt {document.code}")
    return f"Đã duyệt phiếu {document.code}"


def cancel(document):
    """UC-01.8, BR-04. Trả về câu thông báo thành công."""
    require_pending(document)
    document.status = "cancelled"
    log_action("cancel_document", "stock_document", document.id, f"Hủy {document.code}")
    return f"Đã hủy phiếu {document.code}"
