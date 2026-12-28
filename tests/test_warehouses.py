"""Kho: UC-09.1, UC-09.3."""
import pytest

from app.extensions import db
from app.modules.warehouses import services
from app.modules.warehouses.models import Stock, Warehouse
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


# ---- Khóa dòng tồn khi duyệt phiếu (BR-02, NFR-05) ----

@pytest.fixture
def stocked(make_category, make_product, make_warehouse, make_stock):
    """Nước suối còn 12, trà đá chưa từng nhập kho. Trả về (id kho, id nước suối, id trà đá)."""
    drinks = make_category("Đồ uống")
    water, tea = make_product("NUOC01", drinks), make_product("TRA01", drinks)
    warehouse = make_warehouse()
    make_stock(water, warehouse, 12)
    return warehouse, water, tea


def test_tc106_lock_stocks_creates_missing_rows(app, stocked):
    warehouse, water, tea = stocked
    with app.app_context():
        for _ in range(2):      # gọi lần hai thì dòng đã có, không được lỗi trùng khóa
            stocks = services.lock_stocks(warehouse, [tea, water])
            assert {product_id: stock.quantity for product_id, stock in stocks.items()} == {water: 12, tea: 0}


def test_tc107_lock_stocks_locks_rows_in_product_order(app, stocked, count_queries):
    warehouse, water, tea = stocked
    with app.app_context(), count_queries() as queries:
        services.lock_stocks(warehouse, [tea, water])

    [lock] = [q for q in queries if "FOR UPDATE" in q]
    assert "ORDER BY stocks.product_id" in lock      # hai phiếu khóa cùng thứ tự thì không kẹt nhau


def test_tc108_lock_stocks_reads_the_latest_quantity(app, stocked):
    """Đã đọc tồn từ trước, rồi có người khác duyệt phiếu: sau khi khóa phải thấy số mới."""
    warehouse, water, _ = stocked
    with app.app_context():
        before = db.session.get(Stock, (water, warehouse))      # giữ lại trong biến, không thì session quên mất
        assert before.quantity == 12
        with db.engine.begin() as other:            # người khác, kết nối khác
            other.execute(db.update(Stock.__table__).values(quantity=30))

        assert services.lock_stocks(warehouse, [water])[water].quantity == 30
