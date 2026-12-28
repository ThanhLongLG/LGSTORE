from flask_login import current_user

from app.extensions import db
from app.modules.activity.models import ActivityLog


# Mã lưu trong database -> nhãn hiện trên giao diện
ACTIONS = {
    "create_user": "Thêm nhân viên",
    "update_user": "Sửa thông tin",
    "change_role": "Đổi vai trò",
    "lock_user": "Khóa tài khoản",
    "unlock_user": "Mở khóa tài khoản",
    "resign_user": "Cho nghỉ việc",
    "reset_password": "Đặt lại mật khẩu",
    "create_category": "Thêm danh mục",
    "update_category": "Sửa danh mục",
    "delete_category": "Xóa danh mục",
    "create_product": "Thêm sản phẩm",
    "update_product": "Sửa sản phẩm",
    "discontinue_product": "Ngừng kinh doanh",
    "reactivate_product": "Bán lại sản phẩm",
    "delete_product": "Xóa sản phẩm",
    "create_supplier": "Thêm nhà cung cấp",
    "update_supplier": "Sửa nhà cung cấp",
    "stop_supplier": "Dừng hợp tác",
    "resume_supplier": "Hợp tác lại",
    "update_warehouse": "Sửa thông tin kho",
    "create_order": "Tạo đơn hàng",
    "update_order": "Sửa đơn hàng",
    "approve_order": "Duyệt đơn hàng",
    "cancel_order": "Hủy đơn hàng",
    "create_document": "Lập phiếu kho",
    "update_document": "Sửa phiếu kho",
    "approve_document": "Duyệt phiếu kho",
    "cancel_document": "Hủy phiếu kho",
}


def log_action(action, target_type=None, target_id=None, detail=None):
    """NFR-03: ghi lại thao tác của người đang đăng nhập.

    Hàm này KHÔNG commit. Route gọi nó phải tự commit, để thao tác và nhật ký
    cùng thành công hoặc cùng bị hủy.
    """
    db.session.add(ActivityLog(
        user_id=current_user.id,
        action=action,
        target_type=target_type,
        target_id=target_id,
        detail=detail,
    ))
