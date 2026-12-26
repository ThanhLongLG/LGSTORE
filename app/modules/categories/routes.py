from flask import flash, redirect, render_template, request, url_for
from sqlalchemy.exc import IntegrityError

from app.errors import BusinessError
from app.extensions import db
from app.modules.activity.services import log_action
from app.modules.auth.decorators import admin_required
from app.modules.categories import categories_bp, services
from app.modules.categories.forms import read_category, validate_category
from app.modules.categories.models import Category
from app.modules.products.models import Product


@categories_bp.get("")
@admin_required
def index():
    """UC-02.7: xem danh mục, kèm số sản phẩm của từng danh mục."""
    stmt = (
        db.select(Category, db.func.count(Product.id))
        .outerjoin(Product, Product.category_id == Category.id)   # giữ cả danh mục chưa có sản phẩm
        .group_by(Category.id)
        .order_by(Category.name)
    )
    rows = db.session.execute(stmt).all()
    return render_template("categories/index.html", rows=rows)


@categories_bp.route("/new", methods=["GET", "POST"])
@admin_required
def create():
    if request.method == "GET":
        return render_template("categories/form.html", category=None, data={}, errors={})

    data = read_category()
    errors = validate_category(data)

    if not errors:
        category = Category(name=data["name"], description=data["description"] or None)
        try:
            db.session.add(category)
            db.session.flush()            # gửi INSERT ngay để có category.id
            log_action("create_category", "category", category.id, f"Thêm danh mục {data['name']}")
            db.session.commit()
        except IntegrityError:            # có người vừa tạo trùng tên
            db.session.rollback()
            errors["name"] = "Tên danh mục này vừa có người tạo."
        else:
            flash(f"Đã thêm danh mục {data['name']}.", "success")
            return redirect(url_for("categories.index"))

    return render_template("categories/form.html", category=None, data=data, errors=errors), 400


@categories_bp.route("/<int:category_id>/edit", methods=["GET", "POST"])
@admin_required
def edit(category_id):
    category = db.get_or_404(Category, category_id)
    old = {"name": category.name, "description": category.description or ""}

    if request.method == "GET":
        return render_template("categories/form.html", category=category, data=old, errors={})

    data = read_category()
    errors = validate_category(data, category)

    if not errors:
        changes = [f"{name}: {old[name] or 'trống'} → {data[name] or 'trống'}"
                   for name in old if old[name] != data[name]]
        if not changes:
            flash("Không có gì thay đổi.", "info")
            return redirect(url_for("categories.index"))

        category.name = data["name"]
        category.description = data["description"] or None
        log_action("update_category", "category", category.id, "; ".join(changes))
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            errors["name"] = "Tên danh mục này vừa có người tạo."
        else:
            flash(f"Đã lưu danh mục {data['name']}.", "success")
            return redirect(url_for("categories.index"))

    return render_template("categories/form.html", category=category, data=data, errors=errors), 400


@categories_bp.post("/<int:category_id>/delete")
@admin_required
def delete(category_id):
    category = services.get_for_update(category_id)
    try:
        message = services.delete(category)
        db.session.commit()
    except BusinessError as error:
        db.session.rollback()
        flash(str(error), "error")
        return redirect(url_for("categories.edit", category_id=category_id))
    flash(message, "success")
    return redirect(url_for("categories.index"))
