from flask import flash, redirect, render_template, request, url_for
from sqlalchemy.exc import IntegrityError

from app.errors import BusinessError
from app.extensions import db
from app.modules.activity.services import log_action
from app.modules.auth.decorators import admin_required
from app.modules.suppliers import services, suppliers_bp
from app.modules.suppliers.forms import LABELS, read_supplier, validate_supplier
from app.modules.suppliers.models import Supplier
from app.search import matches

PER_PAGE = 20

# Giá trị trong database -> nhãn hiện trên giao diện
STATUSES = {"active": "Đang hợp tác", "stopped": "Dừng hợp tác"}

# Có người vừa lưu trùng mã số thuế, sau lúc ta kiểm tra và trước lúc ta lưu
CONFLICT = "Mã số thuế này vừa có người dùng."


@suppliers_bp.get("")
@admin_required
def index():
    """UC-06.1, UC-06.2"""
    q = request.args.get("q", "").strip()
    status = request.args.get("status", "")

    stmt = db.select(Supplier).order_by(Supplier.name, Supplier.id)
    if q:
        stmt = stmt.where(matches(q, Supplier.name, Supplier.tax_code))
    if status in STATUSES:
        stmt = stmt.where(Supplier.status == status)

    pagination = db.paginate(stmt, per_page=PER_PAGE, error_out=False)
    filters = {k: v for k, v in {"q": q, "status": status}.items() if v}

    return render_template(
        "suppliers/index.html", pagination=pagination, filters=filters, statuses=STATUSES,
    )


@suppliers_bp.get("/<int:supplier_id>")
@admin_required
def detail(supplier_id):
    supplier = db.get_or_404(Supplier, supplier_id)
    return render_template("suppliers/detail.html", supplier=supplier, statuses=STATUSES)


@suppliers_bp.route("/new", methods=["GET", "POST"])
@admin_required
def create():
    """UC-06.4"""
    if request.method == "GET":
        return render_template("suppliers/form.html", supplier=None, data={}, errors={})

    data = read_supplier()
    errors = validate_supplier(data)

    if not errors:
        supplier = Supplier(**data)
        try:
            db.session.add(supplier)
            db.session.flush()            # gửi INSERT ngay để có supplier.id
            log_action("create_supplier", "supplier", supplier.id,
                       f"Thêm {data['name']}, mã số thuế {data['tax_code']}")
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            errors["tax_code"] = CONFLICT
        else:
            flash(f"Đã thêm nhà cung cấp {data['name']}.", "success")
            return redirect(url_for("suppliers.detail", supplier_id=supplier.id))

    return render_template("suppliers/form.html", supplier=None, data=data, errors=errors), 400


@suppliers_bp.route("/<int:supplier_id>/edit", methods=["GET", "POST"])
@admin_required
def edit(supplier_id):
    """UC-06.5"""
    supplier = db.get_or_404(Supplier, supplier_id)
    old = {name: getattr(supplier, name) for name in LABELS}

    if request.method == "GET":
        return render_template("suppliers/form.html", supplier=supplier, data=old, errors={})

    data = read_supplier()
    errors = validate_supplier(data, supplier)

    if not errors:
        changed = [name for name in LABELS if old[name] != data[name]]
        if not changed:
            flash("Không có gì thay đổi.", "info")
            return redirect(url_for("suppliers.detail", supplier_id=supplier_id))

        details = [f"{LABELS[name]}: {old[name] or 'trống'} → {data[name] or 'trống'}"
                   for name in changed]
        try:
            for name in changed:
                setattr(supplier, name, data[name])
            log_action("update_supplier", "supplier", supplier_id,
                       f"{old['name']}: " + "; ".join(details))
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            errors["tax_code"] = CONFLICT
        else:
            flash(f"Đã lưu nhà cung cấp {data['name']}.", "success")
            return redirect(url_for("suppliers.detail", supplier_id=supplier_id))

    return render_template("suppliers/form.html", supplier=supplier, data=data, errors=errors), 400


def run_action(supplier_id, action):
    """Chạy một thao tác trong services.py, rồi quay về trang chi tiết kèm thông báo."""
    supplier = services.get_for_update(supplier_id)
    try:
        message = action(supplier)
        db.session.commit()
        flash(message, "success")
    except BusinessError as error:
        db.session.rollback()
        flash(str(error), "error")
    return redirect(url_for("suppliers.detail", supplier_id=supplier_id))


# Các thao tác dưới đây đổi dữ liệu nên chỉ nhận POST (NFR-06)

@suppliers_bp.post("/<int:supplier_id>/stop")
@admin_required
def stop(supplier_id):
    return run_action(supplier_id, services.stop_cooperation)


@suppliers_bp.post("/<int:supplier_id>/resume")
@admin_required
def resume(supplier_id):
    return run_action(supplier_id, services.resume_cooperation)
