from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import contains_eager, joinedload, selectinload

from app.errors import BusinessError
from app.extensions import db
from app.formatting import format_money
from app.modules.auth.decorators import admin_required
from app.modules.documents import documents_bp, services
from app.modules.documents.forms import adjustment_to_form, read_adjustment, validate_adjustment
from app.modules.documents.models import STATUSES, TYPES, StockDocument, StockDocumentLine
from app.modules.orders.forms import CONFLICT, LIMITS, load_options, order_to_form, read_order, validate_order
from app.modules.orders.models import Order, OrderLine
from app.modules.products.models import Product
from app.modules.suppliers.models import Supplier
from app.modules.warehouses.services import stock_quantities
from app.search import matches

PER_PAGE = 20


@documents_bp.get("")
@login_required
def index():
    """UC-01.4"""
    q = request.args.get("q", "").strip()
    document_type = request.args.get("type", "")
    status = request.args.get("status", "")

    stmt = (
        db.select(StockDocument)
        .outerjoin(StockDocument.supplier)
        # Mỗi phiếu theo nhiều nhất một đơn, nên nối bảng orders một lần là đủ
        .outerjoin(Order, Order.id == db.func.coalesce(
            StockDocument.purchase_order_id, StockDocument.sales_order_id
        ))
        .options(
            contains_eager(StockDocument.supplier),
            joinedload(StockDocument.purchase_order), joinedload(StockDocument.sales_order),
        )
        .order_by(StockDocument.id.desc())
    )
    if q:
        stmt = stmt.where(matches(q, StockDocument.code, Supplier.name, Order.code))
    if document_type in TYPES:
        stmt = stmt.where(StockDocument.type == document_type)
    if status in STATUSES:
        stmt = stmt.where(StockDocument.status == status)

    pagination = db.paginate(stmt, per_page=PER_PAGE, error_out=False)
    filters = {k: v for k, v in {"q": q, "type": document_type, "status": status}.items() if v}

    return render_template(
        "documents/index.html", pagination=pagination, filters=filters, types=TYPES, statuses=STATUSES,
    )


@documents_bp.get("/<int:document_id>")
@login_required
def detail(document_id):
    """UC-01.4"""
    document = db.get_or_404(StockDocument, document_id, options=[
        joinedload(StockDocument.supplier), joinedload(StockDocument.warehouse),
        joinedload(StockDocument.purchase_order), joinedload(StockDocument.sales_order),
        joinedload(StockDocument.creator), joinedload(StockDocument.approver),
        selectinload(StockDocument.lines).joinedload(StockDocumentLine.product),
    ])
    return render_template("documents/detail.html", document=document, types=TYPES, statuses=STATUSES)


# ---- Phiếu nhập ----

def read_import(order):
    """Form phiếu nhập giống form đơn mua. Phiếu theo đơn thì bỏ qua nhà cung cấp gửi lên, lấy theo đơn."""
    data = read_order("purchase")
    if order:
        data["supplier_id"] = str(order.supplier_id)
    return data, *validate_order("purchase", data)


def render_import_form(document, order, data, errors):
    chosen = [line["product_id"] for line in data["lines"]]
    products, prices, remaining = load_options(Product, chosen), {}, {}
    if order:
        # BR-30: chỉ chọn được sản phẩm còn thiếu trên đơn, cộng sản phẩm đang nằm trong form
        prices = {line.product_id: line.unit_price for line in order.lines}
        remaining = services.remaining_quantities(order)
        products = [p for p in products if remaining.get(p.id, 0) > 0 or str(p.id) in chosen]
    return render_template(
        "documents/import_form.html", document=document, order=order, data=data, errors=errors,
        products=products, prices=prices, remaining=remaining,
        suppliers=[] if order else load_options(Supplier, [data["supplier_id"]]),
    )


def lines_from_order(order):
    """Điền sẵn mọi sản phẩm còn thiếu, để hàng về đủ thì chỉ cần bấm lưu."""
    remaining = services.remaining_quantities(order)
    return [
        {
            "product_id": str(line.product_id), "quantity": str(remaining[line.product_id]),
            "unit_price": format_money(line.unit_price).removesuffix(" đ"),
        }
        for line in order.lines if remaining[line.product_id] > 0
    ]


@documents_bp.route("/new/import", methods=["GET", "POST"])
@login_required
def create_import():
    """UC-01.1: mọi người đều lập được. Có ?order=<id> là nhập theo đơn mua đó."""
    order = None
    if "order" in request.args:
        order = db.get_or_404(Order, request.args.get("order", type=int) or 0)
        try:
            services.require_can_receive(order)
        except BusinessError as error:
            flash(str(error), "error")
            return redirect(url_for("orders.detail", order_id=order.id))

    if request.method == "GET":
        lines = lines_from_order(order) if order else []
        return render_import_form(None, order, {"supplier_id": "", "note": "", "lines": lines}, {})

    data, values, errors = read_import(order)

    if not errors:
        try:
            document = services.create_import(order.id if order else None, values)
            db.session.commit()
        except (BusinessError, IntegrityError) as error:
            db.session.rollback()
            errors["form"] = str(error) if isinstance(error, BusinessError) else CONFLICT
        else:
            flash(f"Đã lập phiếu {document.code}.", "success")
            return redirect(url_for("documents.detail", document_id=document.id))

    return render_import_form(None, order, data, errors), 400


# ---- Phiếu xuất ----

def read_export():
    """Phiếu xuất chỉ có ô ghi chú: sản phẩm và số lượng luôn chép từ đơn (BR-24)."""
    note = " ".join(request.form.get("note", "").split())
    errors = {"note": f"Tối đa {LIMITS['note']} ký tự."} if len(note) > LIMITS["note"] else {}
    return {"note": note}, {"note": note or None}, errors


def render_export_form(document, order, data, errors):
    stocks = stock_quantities([line.product_id for line in order.lines])
    rows = [
        {
            "product": line.product, "quantity": line.quantity, "stock": stocks.get(line.product_id, 0),
            "missing": max(line.quantity - stocks.get(line.product_id, 0), 0),
        }
        for line in order.lines
    ]
    return render_template(
        "documents/export_form.html", document=document, order=order, rows=rows, data=data, errors=errors,
    )


def get_order_to_ship(order_id):
    return db.get_or_404(Order, order_id, options=[selectinload(Order.lines).joinedload(OrderLine.product)])


@documents_bp.route("/new/export", methods=["GET", "POST"])
@login_required
def create_export():
    """UC-01.3: mọi người đều lập được. Phải có ?order=<id> là đơn bán cần xuất."""
    order = get_order_to_ship(request.args.get("order", type=int) or 0)
    data, values, errors = read_export()
    if errors:
        return render_export_form(None, order, data, errors), 400

    try:
        if request.method == "GET":
            services.require_can_ship(order)
            services.require_no_pending_export(order)
            return render_export_form(None, order, data, errors)
        document = services.create_export(order.id, values)
        db.session.commit()
    except BusinessError as error:
        # Lỗi nằm ở đơn, sửa form không giải quyết được, nên quay về trang đơn
        db.session.rollback()
        flash(str(error), "error")
        return redirect(url_for("orders.detail", order_id=order.id))
    flash(f"Đã lập phiếu {document.code}.", "success")
    return redirect(url_for("documents.detail", document_id=document.id))


def edit_export(document):
    order = get_order_to_ship(document.sales_order_id)
    if request.method == "GET":
        return render_export_form(document, order, {"note": document.note}, {})

    data, values, errors = read_export()
    if errors:
        return render_export_form(document, order, data, errors), 400
    changed = services.update_export(document, values)
    db.session.commit()
    if changed:
        flash(f"Đã lưu phiếu {document.code}.", "success")
    else:
        flash("Không có gì thay đổi.", "info")
    return redirect(url_for("documents.detail", document_id=document.id))


# ---- Phiếu điều chỉnh ----

def render_adjustment_form(document, data, errors):
    products = load_options(Product, [line["product_id"] for line in data["lines"]])
    return render_template(
        "documents/adjustment_form.html", document=document, data=data, errors=errors, products=products,
        stocks=stock_quantities([product.id for product in products]),
    )


@documents_bp.route("/new/adjustment", methods=["GET", "POST"])
@admin_required
def create_adjustment():
    """UC-01.11, BR-27: chỉ admin được lập."""
    if request.method == "GET":
        return render_adjustment_form(None, {"note": "", "lines": []}, {})

    data = read_adjustment()
    values, errors = validate_adjustment(data)

    if not errors:
        try:
            document = services.create_adjustment(values)
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            errors["form"] = CONFLICT
        else:
            flash(f"Đã lập phiếu {document.code}.", "success")
            return redirect(url_for("documents.detail", document_id=document.id))

    return render_adjustment_form(None, data, errors), 400


def edit_adjustment(document):
    if request.method == "GET":
        return render_adjustment_form(document, adjustment_to_form(document), {})

    document_id = document.id
    data = read_adjustment()
    values, errors = validate_adjustment(data)

    if not errors:
        try:
            changed = services.update_adjustment(document, values)
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            errors["form"] = CONFLICT
        else:
            if changed:
                flash(f"Đã lưu phiếu {document.code}.", "success")
            else:
                flash("Không có gì thay đổi.", "info")
            return redirect(url_for("documents.detail", document_id=document_id))

    return render_adjustment_form(document, data, errors), 400


# ---- Sửa phiếu ----

@documents_bp.route("/<int:document_id>/edit", methods=["GET", "POST"])
@login_required
def edit(document_id):
    """UC-01.6"""
    # Khóa phiếu TRƯỚC khi kiểm tra trạng thái: không khóa thì admin có thể duyệt chen vào giữa
    if request.method == "POST":
        document = services.get_for_update(document_id)
    else:
        document = db.get_or_404(StockDocument, document_id)
    if not document.editable_by(current_user):       # BR-27
        abort(403)

    try:
        services.require_pending(document)       # BR-01
    except BusinessError as error:
        db.session.rollback()
        flash(str(error), "error")
        return redirect(url_for("documents.detail", document_id=document_id))

    if document.type == "export":
        return edit_export(document)
    if document.type == "adjustment":
        return edit_adjustment(document)

    order = document.purchase_order
    if request.method == "GET":
        return render_import_form(document, order, order_to_form(document, services.IMPORT_FIELDS), {})

    data, values, errors = read_import(order)

    if not errors:
        try:
            changed = services.update_import(document, values)
            db.session.commit()
        except (BusinessError, IntegrityError) as error:
            db.session.rollback()
            errors["form"] = str(error) if isinstance(error, BusinessError) else CONFLICT
        else:
            if changed:
                flash(f"Đã lưu phiếu {document.code}.", "success")
            else:
                flash("Không có gì thay đổi.", "info")
            return redirect(url_for("documents.detail", document_id=document_id))

    return render_import_form(document, order, data, errors), 400


def run_action(document_id, action):
    """Chạy một thao tác trong services.py, rồi quay về trang chi tiết kèm thông báo."""
    document = services.get_for_update(document_id)
    try:
        message = action(document)
        db.session.commit()
        flash(message, "success")
    except BusinessError as error:
        db.session.rollback()
        flash(str(error), "error")
    return redirect(url_for("documents.detail", document_id=document_id))


# Các thao tác dưới đây đổi dữ liệu nên chỉ nhận POST (NFR-06)

@documents_bp.post("/<int:document_id>/approve")
@admin_required
def approve(document_id):
    return run_action(document_id, services.approve)


@documents_bp.post("/<int:document_id>/cancel")
@admin_required
def cancel(document_id):
    return run_action(document_id, services.cancel)
