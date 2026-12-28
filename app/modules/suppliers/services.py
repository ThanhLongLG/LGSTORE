"""Dừng hợp tác, hợp tác lại với nhà cung cấp.

Mỗi hàm kiểm tra quy tắc, sửa nhà cung cấp, ghi nhật ký rồi trả về câu thông báo.
Sai quy tắc thì báo BusinessError. Không hàm nào commit: việc đó do route làm.
"""
from flask import abort

from app.errors import BusinessError
from app.extensions import db
from app.modules.activity.services import log_action
from app.modules.suppliers.models import Supplier
from app.modules.orders.models import Order

UNFINISHED = ("pending","approved","partially_received")


def get_for_update(supplier_id):
    """Khóa dòng nhà cung cấp và đọc dữ liệu mới nhất, để hai người không thao tác chồng lên nhau."""
    supplier = db.session.get(Supplier, supplier_id, with_for_update=True)
    if supplier is None:
        abort(404)
    return supplier


def stop_cooperation(supplier):
    """UC-06.6. Còn đơn chưa hoàn thành thì không cho dừng (BR-16)."""
    if not supplier.is_active:
        raise BusinessError("Nhà cung cấp này đã dừng hợp tác rồi.")
    
    codes =  db.session.scalars(db.select(Order.code).where(Order.supplier_id == supplier.id,Order.status.in_(UNFINISHED))).all()
    if codes:
        raise BusinessError(f"Không thể dừng hợp tác: còn đơn chưa hoàn thành ({', '.join(codes)}).")        
    supplier.status = "stopped" 
    log_action("stop_supplier", "supplier", supplier.id,
               f"Dừng hợp tác {supplier.name}, mã số thuế {supplier.tax_code}")
    return f"Đã dừng hợp tác với {supplier.name}."


def resume_cooperation(supplier):
    """UC-06.6, BR-29: hợp tác lại, giữ nguyên thông tin và lịch sử."""
    if supplier.is_active:
        raise BusinessError("Nhà cung cấp này đang hợp tác rồi.")
    supplier.status = "active"
    log_action("resume_supplier", "supplier", supplier.id,
               f"Hợp tác lại {supplier.name}, mã số thuế {supplier.tax_code}")
    return f"Đã hợp tác lại với {supplier.name}."
