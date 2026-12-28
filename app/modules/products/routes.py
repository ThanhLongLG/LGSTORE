from flask import flash, redirect, render_template, request, url_for
from flask_login import login_required
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

from app.errors import BusinessError
from app.extensions import db
from app.formatting import format_money
from app.modules.activity.services import log_action
from app.modules.auth.decorators import admin_required
from app.modules.categories.models import Category
from app.modules.products import products_bp, services
from app.modules.products.forms import LABELS, product_to_form, read_product, validate_product
from app.modules.products.models import Product
from app.modules.warehouses.services import total_stock
from app.search import matches

PER_PAGE = 20

# Giá trị trong database -> nhãn hiện trên giao diện
STATUSES = {"active": "Đang kinh doanh", "discontinued": "Ngừng kinh doanh"}


# Có người vừa lưu trùng mã hoặc xóa danh mục, sau lúc ta kiểm tra và trước lúc ta lưu
CONFLICT = "Mã sản phẩm vừa có người dùng, hoặc danh mục vừa bị xóa. Hãy kiểm tra lại."


def list_categories():
    """Danh mục cho ô chọn, chỉ cần id và tên."""
    return db.session.execute(db.select(Category.id, Category.name).order_by(Category.name)).all()


@products_bp.get("")
@login_required
def index():
    """UC-02.1, UC-02.2: mọi người đều xem và tìm được sản phẩm."""
    q = request.args.get("q", "").strip()
    category_id = request.args.get("category", type=int)   # không phải số thì thành None
    status = request.args.get("status", "")

    stmt = (
        db.select(Product)
        .options(joinedload(Product.category))   # lấy luôn tên danh mục, tránh N+1
        .order_by(Product.name, Product.id)
    )
    if q:
        stmt = stmt.where(matches(q, Product.code, Product.name))
    if category_id:
        stmt = stmt.where(Product.category_id == category_id)
    if status in STATUSES:
        stmt = stmt.where(Product.status == status)

    pagination = db.paginate(stmt, per_page=PER_PAGE, error_out=False)
    filters = {k: v for k, v in {"q": q, "category": category_id, "status": status}.items() if v}

    return render_template(
        "products/index.html",
        pagination=pagination, filters=filters, categories=list_categories(), statuses=STATUSES,
    )


@products_bp.get("/<int:product_id>")
@login_required
def detail(product_id):
    """UC-02.3"""
    product = db.get_or_404(Product, product_id)
    return render_template(
        "products/detail.html", product=product, statuses=STATUSES, stock=total_stock(product.id),
    )


def render_form(product, data, errors):
    return render_template(
        "products/form.html", product=product, data=data, errors=errors, categories=list_categories(),
    )


@products_bp.route("/new", methods=["GET", "POST"])
@admin_required
def create():
    """UC-02.4"""
    if request.method == "GET":
        return render_form(None, {"min_stock": "0"}, {})

    data = read_product()
    values, errors = validate_product(data)

    if not errors:
        product = Product(**values)
        try:
            db.session.add(product)
            db.session.flush()            # gửi INSERT ngay để có product.id
            log_action("create_product", "product", product.id,
                       f"Thêm {values['code']}, giá {format_money(values['price'])}")
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            errors["form"] = CONFLICT
        else:
            flash(f"Đã thêm sản phẩm {values['name']}.", "success")
            return redirect(url_for("products.detail", product_id=product.id))

    return render_form(None, data, errors), 400


@products_bp.route("/<int:product_id>/edit", methods=["GET", "POST"])
@admin_required
def edit(product_id):
    """UC-02.5"""
    product = db.get_or_404(Product, product_id)
    old = product_to_form(product)

    if request.method == "GET":
        return render_form(product, old, {})

    data = read_product()
    values, errors = validate_product(data, product)

    if not errors:
        changed = [name for name in LABELS if getattr(product, name) != values[name]]
        if not changed:
            flash("Không có gì thay đổi.", "info")
            return redirect(url_for("products.detail", product_id=product_id))

        category_names = {str(c.id): c.name for c in list_categories()}
        details = []
        for name in changed:
            before, after = old[name], data[name]
            if name == "category_id":      # ghi tên danh mục, không ghi số id
                before, after = category_names[before], category_names[after]
            elif name == "price":
                before, after = format_money(product.price), format_money(values["price"])
            details.append(f"{LABELS[name]}: {before} → {after}")

        try:
            for name in changed:
                setattr(product, name, values[name])
            log_action("update_product", "product", product_id, f"{old['code']}: " + "; ".join(details))
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            errors["form"] = CONFLICT
        else:
            flash(f"Đã lưu sản phẩm {values['name']}.", "success")
            return redirect(url_for("products.detail", product_id=product_id))

    return render_form(product, data, errors), 400


def run_action(product_id, action):
    """Chạy một thao tác trong services.py, rồi quay về trang chi tiết kèm thông báo."""
    product = services.get_for_update(product_id)
    try:
        message = action(product)
        db.session.commit()
        flash(message, "success")
    except BusinessError as error:
        db.session.rollback()
        flash(str(error), "error")
    return redirect(url_for("products.detail", product_id=product_id))


# Các thao tác dưới đây đổi dữ liệu nên chỉ nhận POST (NFR-06)

@products_bp.post("/<int:product_id>/discontinue")
@admin_required
def discontinue(product_id):
    return run_action(product_id, services.discontinue)


@products_bp.post("/<int:product_id>/reactivate")
@admin_required
def reactivate(product_id):
    return run_action(product_id, services.reactivate)


@products_bp.post("/<int:product_id>/delete")
@admin_required
def delete(product_id):
    # Không dùng run_action: xóa xong thì trang chi tiết không còn, phải về danh sách
    product = services.get_for_update(product_id)
    try:
        message = services.delete(product)
        db.session.commit()
        flash(message, "success")
    except BusinessError as error:
        db.session.rollback()
        flash(str(error), "error")
        return redirect(url_for("products.detail", product_id=product_id))
    return redirect(url_for("products.index"))
