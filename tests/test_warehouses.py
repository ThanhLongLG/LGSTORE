"""Kho: UC-09.1, UC-09.3."""
import pytest

from app.extensions import db
from app.modules.warehouses.models import Warehouse
from app.modules.warehouses.services import total_stock


@pytest.fixture
def get_warehouse(app):
    """Trả về một hàm đọc lại kho từ database."""
    def _get_warehouse(warehouse_id):
        with app.app_context():
            return db.session.get(Warehouse, warehouse_id)
    return _get_warehouse


def test_tc58_edit_warehouse_is_logged(admin_client, make_warehouse, get_warehouse):
    warehouse_id = make_warehouse()
    url = f"/warehouses/{warehouse_id}/edit"
    assert url in admin_client.get("/warehouses").text

    # Gửi kèm code để chắc chắn mã kho không sửa được
    admin_client.post(url, data={"name": "Kho Long An", "address": "Tân An", "code": "WH-99"})

    warehouse = get_warehouse(warehouse_id)
    assert (warehouse.code, warehouse.name, warehouse.address) == ("WH-01", "Kho Long An", "Tân An")
    log_page = admin_client.get("/activity-logs?action=update_warehouse").text
    assert "WH-01: tên: Kho chính → Kho Long An; địa chỉ: trống → Tân An" in log_page


@pytest.mark.parametrize("field, value", [("name", " "), ("name", "a" * 101), ("address", "a" * 256)])
def test_tc59_invalid_input_is_rejected(admin_client, make_warehouse, get_warehouse, field, value):
    warehouse_id = make_warehouse()

    response = admin_client.post(
        f"/warehouses/{warehouse_id}/edit", data={"name": "Kho mới", "address": ""} | {field: value})

    assert response.status_code == 400
    assert response.text.count("is-error") == 1
    assert get_warehouse(warehouse_id).name == "Kho chính"


def test_tc60_staff_cannot_edit(staff_client, make_warehouse, get_warehouse):
    warehouse_id = make_warehouse()

    response = staff_client.post(f"/warehouses/{warehouse_id}/edit", data={"name": "Kho khác"})

    assert response.status_code == 403
    assert get_warehouse(warehouse_id).name == "Kho chính"
    assert 'href="/warehouses"' not in staff_client.get("/").text      # sidebar và ô tắt đều ẩn


def test_tc61_total_stock(app, make_category, make_product, make_warehouse, make_stock):
    """Cộng mọi kho, không lẫn sản phẩm khác; chưa có dòng tồn nào thì là 0."""
    category_id = make_category("Đồ uống")
    water, tea, new = (make_product(code, category_id) for code in ["SP01", "SP02", "SP03"])
    first, second = make_warehouse("WH-01"), make_warehouse("WH-02")
    make_stock(water, first, 10)
    make_stock(water, second, 5)
    make_stock(tea, first, 100)

    with app.app_context():
        assert total_stock(water) == 15
        assert total_stock(new) == 0
