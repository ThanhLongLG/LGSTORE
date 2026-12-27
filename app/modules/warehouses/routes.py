from flask import flash, redirect, render_template, request, url_for

from app.extensions import db
from app.modules.activity.services import log_action
from app.modules.auth.decorators import admin_required
from app.modules.warehouses import warehouses_bp
from app.modules.warehouses.forms import LABELS, read_warehouse, validate_warehouse
from app.modules.warehouses.models import Warehouse


@warehouses_bp.get("")
@admin_required
def index():
    """UC-09.1. GĐ1 chỉ có một kho nên không cần tìm kiếm và phân trang."""
    warehouses = db.session.scalars(db.select(Warehouse).order_by(Warehouse.code)).all()
    return render_template("warehouses/index.html", warehouses=warehouses)


@warehouses_bp.route("/<int:warehouse_id>/edit", methods=["GET", "POST"])
@admin_required
def edit(warehouse_id):
    """UC-09.3"""
    warehouse = db.get_or_404(Warehouse, warehouse_id)
    old = {name: getattr(warehouse, name) for name in LABELS}

    if request.method == "GET":
        return render_template("warehouses/form.html", warehouse=warehouse, data=old, errors={})

    data = read_warehouse()
    errors = validate_warehouse(data)
    if errors:
        return render_template("warehouses/form.html", warehouse=warehouse, data=data, errors=errors), 400

    changed = [name for name in LABELS if old[name] != data[name]]
    if not changed:
        flash("Không có gì thay đổi.", "info")
        return redirect(url_for("warehouses.index"))

    details = [f"{LABELS[name]}: {old[name] or 'trống'} → {data[name] or 'trống'}" for name in changed]
    for name in changed:
        setattr(warehouse, name, data[name])
    log_action("update_warehouse", "warehouse", warehouse_id, f"{warehouse.code}: " + "; ".join(details))
    db.session.commit()
    flash(f"Đã lưu thông tin kho {warehouse.code}.", "success")
    return redirect(url_for("warehouses.index"))
