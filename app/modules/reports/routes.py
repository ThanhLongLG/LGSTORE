from flask import redirect, render_template, request, url_for
from sqlalchemy.orm import selectinload

from app.modules.auth.decorators import admin_required
from app.modules.products.models import Product
from app.modules.products.routes import list_categories
from app.modules.reports import reports_bp, services
from app.pagination import RowPagination
from app.search import matches

PER_PAGE = 20

# UC-05.1: chỉ Manager được xem báo cáo, nên route nào ở đây cũng phải có @admin_required


@reports_bp.get("")
@admin_required
def index():
    return redirect(url_for("reports.stock"))


def filter_products(stmt):
    """UC-05.7: lọc theo tên, mã hoặc danh mục. Trả về (câu truy vấn, bộ lọc đang dùng)."""
    q = request.args.get("q", "").strip()
    category_id = request.args.get("category", type=int)   # không phải số thì thành None
    if q:
        stmt = stmt.where(matches(q, Product.code, Product.name))
    if category_id:
        stmt = stmt.where(Product.category_id == category_id)
    return stmt, {k: v for k, v in {"q": q, "category": category_id}.items() if v}


def render_stock_report(low_only):
    stmt, filters = filter_products(services.stock_report(low_only))
    # selectinload lấy danh mục bằng một câu riêng: joinedload sẽ thêm cột vào câu đang GROUP BY và bị lỗi
    pagination = RowPagination(
        stmt=stmt.options(selectinload(Product.category)), per_page=PER_PAGE, error_out=False,
    )
    return render_template(
        "reports/stock.html", low_only=low_only, pagination=pagination, filters=filters,
        categories=list_categories(), total_value=None if low_only else services.total_value(stmt),
    )


@reports_bp.get("/stock")
@admin_required
def stock():
    """UC-05.2"""
    return render_stock_report(low_only=False)


@reports_bp.get("/low-stock")
@admin_required
def low_stock():
    """UC-05.5"""
    return render_stock_report(low_only=True)
