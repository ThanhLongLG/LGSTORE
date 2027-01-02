"""API cho web bán hàng (GĐ2): xem sản phẩm và số tồn."""
import pytest


@pytest.fixture
def water(make_category, make_product, make_warehouse, make_stock):
    """Nước suối NUOC-01, giá 5000, còn 12 chai."""
    product_id = make_product("NUOC-01", make_category("Đồ uống"), name="Nước suối", unit="chai", price=5000)
    make_stock(product_id, make_warehouse(), 12)
    return product_id


def test_tc199_product_data_and_stock(client, water):
    response = client.get("/api/v1/products/NUOC-01")

    assert response.status_code == 200
    assert response.get_json() == {
        "code": "NUOC-01", "name": "Nước suối", "unit": "chai",
        "price": "5000.00",     # NFR-07: giá là chuỗi để không bị sai số như số thực
        "quantity": 12, "status": "active",
    }


def test_tc200_lowercase_code_is_accepted(client, water):
    """BR-05: nuoc-01 và NUOC-01 là một."""
    response = client.get("/api/v1/products/nuoc-01")

    assert response.status_code == 200
    assert response.get_json()["code"] == "NUOC-01"


def test_tc201_unknown_code_returns_json_404(client, water):
    """Bên gọi là chương trình nên lỗi cũng phải là JSON, không phải trang HTML."""
    response = client.get("/api/v1/products/ABC-99")

    assert response.status_code == 404
    assert response.is_json
    assert response.get_json()["error"]


def test_tc202_discontinued_product_without_stock(client, make_category, make_product):
    """Ngừng bán khác với tạm hết hàng; chưa nhập kho lần nào thì tồn là 0."""
    make_product("KEO-01", make_category("Bánh kẹo"), status="discontinued")

    data = client.get("/api/v1/products/KEO-01").get_json()

    assert (data["status"], data["quantity"]) == ("discontinued", 0)
