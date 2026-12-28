"""Nhà cung cấp: UC-06, BR-15, BR-29."""
import pytest

from app.extensions import db
from app.modules.suppliers.models import Supplier


@pytest.fixture
def get_supplier(app):
    """Trả về một hàm đọc nhà cung cấp theo mã số thuế, không có thì ra None."""
    def _get_supplier(tax_code):
        with app.app_context():
            return db.session.scalar(db.select(Supplier).where(Supplier.tax_code == tax_code))
    return _get_supplier


def form(**changes):
    """Dữ liệu form hợp lệ; truyền thêm ô nào thì ghi đè ô đó."""
    return {
        "name": "Công ty Lavie", "tax_code": "0123456789",
        "phone": "0912345678", "email": "lienhe@lavie.vn", "address": "Long An",
    } | changes


@pytest.mark.parametrize("query, expected", [
    ("q=do uong", {"Đồ uống Lavie"}),              # tên, không dấu
    ("q=99999", {"Bánh kẹo Hữu Nghị"}),            # một phần mã số thuế
    ("status=stopped", {"Bánh kẹo Hữu Nghị"}),
    ("status=xyz", {"Đồ uống Lavie", "Bánh kẹo Hữu Nghị"}),    # giá trị lạ thì bỏ qua
])
def test_tc47_search_and_filter(admin_client, make_supplier, query, expected):
    make_supplier("Đồ uống Lavie", "0123456789")
    make_supplier("Bánh kẹo Hữu Nghị", "0999999999", status="stopped")

    page = admin_client.get("/suppliers?" + query).text

    assert {name for name in ["Đồ uống Lavie", "Bánh kẹo Hữu Nghị"] if name in page} == expected


@pytest.mark.parametrize("typed, saved", [
    (" 0123 456 789 ", "0123456789"),
    ("0123456789001", "0123456789-001"),           # chi nhánh, gõ thiếu gạch ngang
    ("0123456789-001", "0123456789-001"),
    ("012345678901", "012345678901"),
])
def test_tc48_create_supplier(admin_client, get_supplier, typed, saved):
    admin_client.post("/suppliers/new", data=form(
        tax_code=typed, phone="(028) 3812-3456", email="LienHe@Lavie.vn", address=" "))

    supplier = get_supplier(saved)
    assert (supplier.name, supplier.status) == ("Công ty Lavie", "active")
    assert (supplier.phone, supplier.email) == ("02838123456", "lienhe@lavie.vn")
    assert supplier.address is None                # bỏ trống thì lưu NULL


@pytest.mark.parametrize("field, value", [
    ("name", ""), ("name", "a" * 151),
    ("tax_code", ""), ("tax_code", "123"), ("tax_code", "01234567890"), ("tax_code", "01234abcde"),
    ("phone", "123"), ("email", "lavie.vn"), ("address", "a" * 256),
])
def test_tc49_invalid_input_is_rejected(admin_client, get_supplier, field, value):
    response = admin_client.post("/suppliers/new", data=form(**{field: value}))

    assert response.status_code == 400
    assert response.text.count("is-error") == 1    # chỉ báo lỗi đúng ô nhập sai
    assert get_supplier("0123456789") is None


def test_tc50_duplicate_tax_code_is_rejected(admin_client, make_supplier, get_supplier):
    make_supplier("Nước Vĩnh Hảo", "0123456789")
    other_id = make_supplier("Công ty Khác", "0999999999")

    created = admin_client.post("/suppliers/new", data=form())
    edited = admin_client.post(f"/suppliers/{other_id}/edit", data=form())

    assert created.status_code == edited.status_code == 400
    assert "Nước Vĩnh Hảo" in created.text         # nói rõ đang trùng với ai
    assert get_supplier("0999999999").name == "Công ty Khác"


def test_tc51_duplicate_of_stopped_supplier_suggests_resuming(admin_client, make_supplier):
    make_supplier("Nước Vĩnh Hảo", "0123456789", status="stopped")

    response = admin_client.post("/suppliers/new", data=form())

    assert response.status_code == 400
    assert "hợp tác lại" in response.text          # BR-29


def test_tc52_edit_keeps_own_tax_code_and_is_logged(admin_client, make_supplier, get_supplier):
    supplier_id = make_supplier("Công ty Lavie", "0123456789", phone="0912345678",
                                email="lienhe@lavie.vn", address="Long An")

    response = admin_client.post(f"/suppliers/{supplier_id}/edit", data=form(phone="", address="Hà Nội"))

    assert response.status_code == 302             # không báo trùng với chính mình
    assert get_supplier("0123456789").phone is None
    log_page = admin_client.get("/activity-logs").text
    assert "số điện thoại: 0912345678 → trống; địa chỉ: Long An → Hà Nội" in log_page


def test_tc53_database_blocks_duplicate_when_two_people_save_at_once(
    admin_client, make_supplier, monkeypatch
):
    make_supplier("Nước Vĩnh Hảo", "0123456789")
    # Giả lập: lúc kiểm tra thì chưa trùng, đến lúc lưu mới trùng
    monkeypatch.setattr("app.modules.suppliers.forms.check_tax_code", lambda *args: None)

    response = admin_client.post("/suppliers/new", data=form())

    assert response.status_code == 400             # báo lỗi ở form, không phải trang lỗi 500
    assert "vừa có người dùng" in response.text


def test_tc54_staff_cannot_view_or_change(staff_client, make_supplier, get_supplier):
    supplier_id = make_supplier("Nước Vĩnh Hảo", "0123456789")

    assert staff_client.get(f"/suppliers/{supplier_id}").status_code == 403
    assert staff_client.post("/suppliers/new", data=form(tax_code="0999999999")).status_code == 403
    assert staff_client.post(f"/suppliers/{supplier_id}/edit", data=form()).status_code == 403
    assert get_supplier("0123456789").name == "Nước Vĩnh Hảo"
    assert 'href="/suppliers"' not in staff_client.get("/").text     # sidebar và ô tắt đều ẩn


# ---- Dừng hợp tác, hợp tác lại ----

@pytest.mark.parametrize("before, action, after, log_code", [
    ("active", "stop", "stopped", "stop_supplier"),
    ("stopped", "resume", "active", "resume_supplier"),
])
def test_tc55_stop_and_resume(admin_client, make_supplier, get_supplier, before, action, after, log_code):
    supplier_id = make_supplier("Nước Vĩnh Hảo", "0123456789", status=before)
    url = f"/suppliers/{supplier_id}/{action}"
    assert url in admin_client.get(f"/suppliers/{supplier_id}").text       # có nút trên trang

    response = admin_client.post(url)

    assert response.location == f"/suppliers/{supplier_id}"
    supplier = get_supplier("0123456789")
    assert (supplier.id, supplier.status) == (supplier_id, after)
    assert "Nước Vĩnh Hảo" in admin_client.get(f"/activity-logs?action={log_code}").text


@pytest.mark.parametrize("status, action", [("stopped", "stop"), ("active", "resume")])
def test_tc56_repeated_action_is_rejected(admin_client, make_supplier, status, action):
    supplier_id = make_supplier("Nước Vĩnh Hảo", "0123456789", status=status)

    response = admin_client.post(f"/suppliers/{supplier_id}/{action}", follow_redirects=True)

    assert "flash--error" in response.text
    assert "Nước Vĩnh Hảo" not in admin_client.get("/activity-logs").text   # bị từ chối thì không ghi


@pytest.mark.parametrize("status, action", [("active", "stop"), ("stopped", "resume")])
def test_tc57_staff_cannot_run_actions(staff_client, make_supplier, get_supplier, status, action):
    supplier_id = make_supplier("Nước Vĩnh Hảo", "0123456789", status=status)

    assert staff_client.post(f"/suppliers/{supplier_id}/{action}").status_code == 403
    assert get_supplier("0123456789").status == status


# ---- BR-16: còn đơn chưa hoàn thành thì không được dừng ----

@pytest.fixture
def make_purchase(make_supplier, make_user, make_category, make_product, make_order):
    """Trả về một hàm tạo nhà cung cấp kèm một đơn mua DM-0001, vd: make_purchase("approved")."""
    def _make_purchase(status):
        supplier_id = make_supplier("Nước Vĩnh Hảo", "0123456789")
        product_id = make_product("SP001", make_category("Đồ uống"))
        make_order("DM-0001", make_user("lan"), {product_id: (10, 5000)},
                   supplier_id=supplier_id, status=status)
        return supplier_id
    return _make_purchase


@pytest.mark.parametrize("status", ["pending", "approved", "partially_received"])
def test_tc85_cannot_stop_with_unfinished_orders(admin_client, make_purchase, get_supplier, status):
    supplier_id = make_purchase(status)

    response = admin_client.post(f"/suppliers/{supplier_id}/stop", follow_redirects=True)

    assert "flash--error" in response.text
    assert "DM-0001" in response.text                   # báo rõ đơn nào còn dở
    assert get_supplier("0123456789").status == "active"


@pytest.mark.parametrize("status", ["completed", "cancelled"])
def test_tc86_can_stop_when_orders_are_finished(admin_client, make_purchase, get_supplier, status):
    supplier_id = make_purchase(status)

    admin_client.post(f"/suppliers/{supplier_id}/stop")

    assert get_supplier("0123456789").status == "stopped"


def test_tc87_orders_of_other_suppliers_do_not_block(
    admin_client, make_purchase, make_supplier, get_supplier
):
    make_purchase("pending")
    other_id = make_supplier("Bánh kẹo Hữu Nghị", "0999999999")

    admin_client.post(f"/suppliers/{other_id}/stop")

    assert get_supplier("0999999999").status == "stopped"
