from datetime import date

from flask import redirect, render_template, request, url_for
from sqlalchemy.orm import selectinload

from app.extensions import db
from app.modules.auth.decorators import admin_required
from app.modules.orders.routes import STATUSES, TYPES
from app.modules.products.models import Product
from app.modules.products.routes import list_categories
from app.modules.reports import reports_bp, services
from app.pagination import RowPagination
from app.search import matches

PER_PAGE = 20
WRONG_PERIOD = "Ngày bắt đầu phải trước hoặc trùng ngày kết thúc, và không được ở tương lai."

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


def read_period():
    """UC-05.7: đọc ?from=2026-12-01&to=2026-12-31, trả về (từ ngày, đến ngày), tính cả hai ngày đó.

    Thiếu hoặc sai định dạng thì lấy từ đầu tháng đến hôm nay. Ngày kết thúc ở tương lai thì đổi thành hôm nay.
    """
    today = date.today()
    end = min(request.args.get("to", today, type=date.fromisoformat), today)
    start = request.args.get("from", end.replace(day=1), type=date.fromisoformat)
    return start, end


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


@reports_bp.get("/movements")
@admin_required
def movements():
    """UC-05.3"""
    start, end = read_period()
    if start > end:
        return render_template(
            "reports/movements.html", start=start, end=end, filters={}, categories=list_categories(), pagination=None,
            error=WRONG_PERIOD,
        )
    stmt, filters = filter_products(services.movement_report(start, end))
    pagination = RowPagination(
        stmt=stmt.options(selectinload(Product.category)), per_page=PER_PAGE, error_out=False,
    )
    # Giữ khoảng ngày trong link chuyển trang
    filters |= {"from": start.isoformat(), "to": end.isoformat()}
    return render_template(
        "reports/movements.html", start=start, end=end, filters=filters, categories=list_categories(),
        pagination=pagination,
    )


@reports_bp.get("/orders")
@admin_required
def orders():
    """UC-05.6. Tính theo ngày tạo đơn, vì đơn chờ duyệt chưa có ngày duyệt."""
    start, end = read_period()
    error = WRONG_PERIOD if start > end else None
    rows = [] if error else db.session.execute(services.order_report(start, end)).all()
    # Xếp theo thứ tự xử lý đơn (chờ duyệt, đã duyệt...), không theo bảng chữ cái
    types, statuses = list(TYPES), list(STATUSES)
    rows = sorted(rows, key=lambda row: (types.index(row.type), statuses.index(row.status)))
    # Đơn đã hủy có dòng riêng nhưng không cộng vào tổng tiền
    totals = {
        label: sum(value for type_, status, _, value in rows if type_ == order_type and status != "cancelled")
        for order_type, label in TYPES.items()
    }
    return render_template(
        "reports/orders.html", start=start, end=end, rows=rows, totals=totals, types=TYPES, statuses=STATUSES,
        error=error,
    )
