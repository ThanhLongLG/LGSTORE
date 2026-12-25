from flask import render_template, request
from flask_login import login_required
from sqlalchemy.orm import joinedload

from app.extensions import db
from app.modules.categories.models import Category
from app.modules.products import products_bp
from app.modules.products.models import Product
from app.search import matches

PER_PAGE = 20

# Giá trị trong database -> nhãn hiện trên giao diện
STATUSES = {"active": "Đang kinh doanh", "discontinued": "Ngừng kinh doanh"}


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
    categories = db.session.execute(
        db.select(Category.id, Category.name).order_by(Category.name)
    ).all()

    return render_template(
        "products/index.html",
        pagination=pagination, filters=filters, categories=categories, statuses=STATUSES,
    )


@products_bp.get("/<int:product_id>")
@login_required
def detail(product_id):
    """UC-02.3"""
    product = db.get_or_404(Product, product_id)
    return render_template("products/detail.html", product=product, statuses=STATUSES)
