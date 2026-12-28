from flask import render_template, request
from flask_login import login_required
from sqlalchemy.orm import contains_eager, joinedload

from app.extensions import db
from app.modules.documents.models import TYPES, StockDocument, StockMovement
from app.modules.products.models import Product
from app.modules.stock_movements import stock_movements_bp
from app.search import matches

PER_PAGE = 20


@stock_movements_bp.get("")
@login_required
def index():
    """UC-01.10: xem thẻ kho. BR-26: chỉ xem, không sửa, không xóa. Có ?product=<id> là xem riêng một sản phẩm."""
    q = request.args.get("q", "").strip()
    movement_type = request.args.get("type", "")
    product_id = request.args.get("product", type=int)
    product = db.session.get(Product, product_id) if product_id else None

    stmt = (
        db.select(StockMovement)
        .join(StockMovement.product)
        .join(StockMovement.document)
        .options(
            contains_eager(StockMovement.product), contains_eager(StockMovement.document),
            joinedload(StockMovement.creator),
        )
        .order_by(StockMovement.id.desc())
    )
    if q:
        stmt = stmt.where(matches(q, Product.code, Product.name, StockDocument.code))
    if movement_type in TYPES:
        stmt = stmt.where(StockMovement.type == movement_type)
    if product:
        stmt = stmt.where(StockMovement.product_id == product.id)

    pagination = db.paginate(stmt, per_page=PER_PAGE, error_out=False)
    filters = {
        k: v for k, v in {"q": q, "type": movement_type, "product": product.id if product else None}.items() if v
    }

    return render_template(
        "stock_movements/index.html", pagination=pagination, filters=filters, types=TYPES, product=product,
    )
