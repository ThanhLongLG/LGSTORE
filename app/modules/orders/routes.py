from flask import flash, redirect, render_template, request, url_for
from flask_login import login_required
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import contains_eager, joinedload, selectinload

from app.errors import BusinessError
from app.extensions import db
from app.modules.auth.decorators import admin_required
from app.modules.orders import orders_bp, services
from app.modules.orders.forms import order_to_form, read_order, validate_order
from app.modules.orders.models import Order, OrderLine
from app.modules.products.models import Product
from app.modules.suppliers.models import Supplier
from app.search import matches

PER_PAGE = 20

# Giá trị trong database -> nhãn hiện trên giao diện
TYPES = {"purchase": "Đơn mua", "sales": "Đơn bán"}
STATUSES = {
    "pending": "Chờ duyệt", "approved": "Đã duyệt", "partially_received": "Đã nhận một phần",
    "completed": "Hoàn thành", "shipped": "Đã xuất kho", "cancelled": "Đã hủy",
}

# Có người vừa xóa sản phẩm, sau lúc ta kiểm tra và trước lúc ta lưu
CONFLICT = "Có sản phẩm vừa bị xóa. Hãy kiểm tra lại các dòng."


@orders_bp.get("")
@login_required
def index():
    """UC-03.4, UC-03.5"""
    q = request.args.get("q", "").strip()
    order_type = request.args.get("type", "")
    status = request.args.get("status", "")

    stmt = (
        db.select(Order)
        .outerjoin(Order.supplier)      # đơn bán không có nhà cung cấp nên phải dùng outer join
        # Lấy luôn nhà cung cấp và các dòng (để tính tổng tiền), tránh N+1
        .options(contains_eager(Order.supplier), selectinload(Order.lines))
        .order_by(Order.id.desc())
    )
    if q:
        stmt = stmt.where(matches(
            q, Order.code, Supplier.name, Order.recipient_name, Order.recipient_phone
        ))
    if order_type in TYPES:
        stmt = stmt.where(Order.type == order_type)
    if status in STATUSES:
        stmt = stmt.where(Order.status == status)

    pagination = db.paginate(stmt, per_page=PER_PAGE, error_out=False)
    filters = {k: v for k, v in {"q": q, "type": order_type, "status": status}.items() if v}

    return render_template(
        "orders/index.html", pagination=pagination, filters=filters, types=TYPES, statuses=STATUSES,
    )


@orders_bp.get("/<int:order_id>")
@login_required
def detail(order_id):
    order = db.get_or_404(Order, order_id, options=[
        joinedload(Order.supplier), joinedload(Order.creator), joinedload(Order.approver),
        selectinload(Order.lines).joinedload(OrderLine.product),
    ])
    return render_template("orders/detail.html", order=order, types=TYPES, statuses=STATUSES)


def render_form(order_type, order, data, errors):
    """Ô chọn chỉ có mục còn dùng được, cộng mục đang nằm trong đơn để không bị mất khi sửa."""
    def options(model, chosen):
        chosen = [int(i) for i in chosen if i.isdecimal() and len(i) < 10]
        return db.session.scalars(
            db.select(model)
            .where(db.or_(model.status == "active", model.id.in_(chosen)))
            .order_by(model.name, model.id)
        ).all()

    return render_template(
        "orders/form.html", order=order, order_type=order_type, data=data, errors=errors,
        products=options(Product, [line["product_id"] for line in data["lines"]]),
        suppliers=options(Supplier, [data["supplier_id"]]) if order_type == "purchase" else [],
    )


@orders_bp.route("/new/<any(purchase, sales):order_type>", methods=["GET", "POST"])
@login_required
def create(order_type):
    """UC-03.1, UC-03.3: mọi người đều tạo được đơn."""
    if request.method == "GET":
        return render_form(order_type, None, {"supplier_id": "", "lines": []}, {})

    data = read_order(order_type)
    values, errors = validate_order(order_type, data)

    if not errors:
        try:
            order = services.create_order(order_type, values)
            db.session.commit()
        except (BusinessError, IntegrityError) as error:
            db.session.rollback()
            errors["form"] = str(error) if isinstance(error, BusinessError) else CONFLICT
        else:
            flash(f"Đã tạo đơn {order.code}.", "success")
            return redirect(url_for("orders.detail", order_id=order.id))

    return render_form(order_type, None, data, errors), 400


@orders_bp.route("/<int:order_id>/edit", methods=["GET", "POST"])
@login_required
def edit(order_id):
    """UC-03.7"""
    # Khóa đơn TRƯỚC khi kiểm tra trạng thái: không khóa thì admin có thể duyệt chen vào giữa
    if request.method == "POST":
        order = services.get_for_update(order_id)
    else:
        order = db.get_or_404(Order, order_id)

    try:
        services.require_pending(order)       # BR-09
    except BusinessError as error:
        db.session.rollback()
        flash(str(error), "error")
        return redirect(url_for("orders.detail", order_id=order_id))

    if request.method == "GET":
        return render_form(order.type, order, order_to_form(order), {})

    data = read_order(order.type)
    values, errors = validate_order(order.type, data)

    if not errors:
        try:
            changed = services.update_order(order, values)
            db.session.commit()
        except (BusinessError, IntegrityError) as error:
            db.session.rollback()
            errors["form"] = str(error) if isinstance(error, BusinessError) else CONFLICT
        else:
            if changed:
                flash(f"Đã lưu đơn {order.code}.", "success")
            else:
                flash("Không có gì thay đổi.", "info")
            return redirect(url_for("orders.detail", order_id=order_id))

    return render_form(order.type, order, data, errors), 400


def run_action(order_id, action):
    """Chạy một thao tác trong services.py, rồi quay về trang chi tiết kèm thông báo."""
    order = services.get_for_update(order_id)
    try:
        message = action(order)
        db.session.commit()
        flash(message, "success")
    except BusinessError as error:
        db.session.rollback()
        flash(str(error), "error")
    return redirect(url_for("orders.detail", order_id=order_id))


# Các thao tác dưới đây đổi dữ liệu nên chỉ nhận POST (NFR-06)

@orders_bp.post("/<int:order_id>/approve")
@admin_required
def approve(order_id):
    return run_action(order_id, services.approve)


@orders_bp.post("/<int:order_id>/cancel")
@admin_required
def cancel(order_id):
    return run_action(order_id, services.cancel)
