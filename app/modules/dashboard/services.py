"""Câu truy vấn cho trang Tổng quan. Chỉ đọc dữ liệu, không sửa gì."""
from datetime import date, timedelta

from sqlalchemy.orm import joinedload

from app.extensions import db
from app.modules.categories.models import Category
from app.modules.documents.models import StockDocument, StockMovement
from app.modules.orders.models import Order
from app.modules.products.models import Product
from app.modules.reports.services import stock_report
from app.modules.suppliers.models import Supplier
from app.modules.warehouses.models import Stock

ALERT_ROWS = 5
MOVEMENT_ROWS = 8
FLOW_DAYS = 14
WEEKDAYS = ["T2", "T3", "T4", "T5", "T6", "T7", "CN"]
UNFINISHED = ["pending", "approved", "partially_received"]     # đơn chưa nhập, xuất xong


def low_stock_alerts():
    """Hàng sắp hết, còn ít nhất so với mức tối thiểu thì xếp trước. Chỉ tốn một câu truy vấn, vì trang nào cũng gọi.

    Trả về {"rows": vài mặt hàng đầu, "total": số mặt hàng sắp hết, "out": số mặt hàng đã hết}.
    """
    low = stock_report(low_only=True).order_by(None).subquery()
    # over(): đếm trên mọi dòng, dù LIMIT chỉ lấy vài dòng đầu
    rows = db.session.execute(
        db.select(
            low.c.id, low.c.code, low.c.name, low.c.unit, low.c.quantity, low.c.min_stock,
            db.func.count().over().label("total"),
            db.func.count().filter(low.c.quantity == 0).over().label("out"),
        )
        .order_by(low.c.quantity * 1.0 / low.c.min_stock, low.c.name, low.c.id)
        .limit(ALERT_ROWS)
    ).all()
    return {"rows": rows, "total": rows[0].total if rows else 0, "out": rows[0].out if rows else 0}


def count_rows(model, *conditions):
    return db.select(db.func.count()).select_from(model).where(*conditions).scalar_subquery()


def summary():
    """Các con số trên trang, lấy bằng một câu truy vấn."""
    today = date.today()
    active, unfinished = Product.status == "active", Order.status.in_(UNFINISHED)

    def total(column, *conditions):
        return db.select(db.func.coalesce(db.func.sum(column), 0)).where(*conditions).scalar_subquery()

    return db.session.execute(db.select(
        count_rows(Product, active).label("products"),
        count_rows(Product, active, Product.created_at >= today - timedelta(days=30)).label("new_products"),
        count_rows(Category).label("categories"),
        count_rows(Supplier, Supplier.status == "active").label("suppliers"),
        count_rows(Order, unfinished, Order.type == "purchase").label("purchases"),
        count_rows(Order, unfinished, Order.type == "sales").label("sales"),
        count_rows(StockMovement, StockMovement.created_at >= today).label("movements_today"),
        total(Stock.quantity).label("stock"),
        total(StockMovement.quantity, StockMovement.created_at >= today - timedelta(days=7)).label("week_change"),
    )).one()


def percent_change(stock, change):
    """Tồn kho tăng giảm bao nhiêu phần trăm so với trước. Trước đó kho trống thì không tính được, trả về None."""
    before = stock - change
    return float(change / before * 100) if before > 0 else None


def recent_movements():
    return db.session.scalars(
        db.select(StockMovement)
        .options(
            joinedload(StockMovement.product), joinedload(StockMovement.creator),
            joinedload(StockMovement.document).options(
                joinedload(StockDocument.purchase_order), joinedload(StockDocument.sales_order),
            ),
        )
        .order_by(StockMovement.id.desc())
        .limit(MOVEMENT_ROWS)
    ).all()


def daily_flow(start, end):
    """Số lượng nhập và xuất của từng ngày, từ start đến hết end. Ngày không có gì vẫn phải có, với số 0.

    Trả về danh sách (ngày, nhập, xuất), vd: [(date(2026, 12, 1), 20, 8), (date(2026, 12, 2), 0, 0)].
    """
    day = db.func.date(StockMovement.created_at)
    
    def total(movement_type):
        return db.func.coalesce(db.func.sum(StockMovement.quantity).filter(StockMovement.type == movement_type), 0)
    
    stmt = (
        db.select(
            day,
            total('import'),
            (-total('export'))
        ).where(start <= StockMovement.created_at, StockMovement.created_at < end + timedelta(days=1))
        .group_by(day)
    )
    rows = db.session.execute(stmt)
    found = { day: (imported, exported) for day, imported, exported in rows}
    result = []
    while start <= end:
        imported, exported = found.get(start,(0,0))
        result.append((start, imported, exported))
        start +=timedelta(days=1)
    return result

def flow_chart():
    """Dữ liệu biểu đồ 14 ngày gần nhất, đúng dạng index.js cần."""
    today = date.today()
    return [
        {"day": WEEKDAYS[day.weekday()], "date": f"{day:%d/%m}", "in": imported, "out": exported}
        for day, imported, exported in daily_flow(today - timedelta(days=FLOW_DAYS - 1), today)
    ]


def overview():
    """Mọi thứ trang Tổng quan cần, trừ hàng sắp hết (đã có sẵn ở mọi trang)."""
    stats = summary()
    return {
        "stats": stats, "stock_percent": percent_change(stats.stock, stats.week_change),
        "movements": recent_movements(), "flow": flow_chart(),
    }
