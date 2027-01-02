"""API cho web bán hàng (GĐ2): xem sản phẩm và số tồn, kiểm tra API key."""
import re

import pytest

from app.extensions import db
from app.modules.api.models import ApiKey
from app.modules.api.services import hash_key

URL = "/api/v1/products/NUOC-01"


@pytest.fixture
def make_api_key(app):
    """Trả về một hàm cấp key, vd: make_api_key("kho_abc", is_active=False)."""
    def _make_api_key(raw_key, **fields):
        with app.app_context():
            db.session.add(ApiKey(name=f"Web {raw_key}", key_hash=hash_key(raw_key), **fields))
            db.session.commit()
        return raw_key
    return _make_api_key


@pytest.fixture
def api_client(app, make_api_key):
    """Web bán hàng giả: request nào cũng gửi kèm key đúng."""
    client = app.test_client()
    client.environ_base["HTTP_X_API_KEY"] = make_api_key("kho_dung")
    return client


@pytest.fixture
def water(make_category, make_product, make_warehouse, make_stock):
    """Nước suối NUOC-01, giá 5000, còn 12 chai."""
    product_id = make_product("NUOC-01", make_category("Đồ uống"), name="Nước suối", unit="chai", price=5000)
    make_stock(product_id, make_warehouse(), 12)
    return product_id


def test_tc199_product_data_and_stock(api_client, water):
    response = api_client.get("/api/v1/products/NUOC-01")

    assert response.status_code == 200
    assert response.get_json() == {
        "code": "NUOC-01", "name": "Nước suối", "unit": "chai",
        "price": "5000.00",     # NFR-07: giá là chuỗi để không bị sai số như số thực
        "quantity": 12, "status": "active",
    }


def test_tc200_lowercase_code_is_accepted(api_client, water):
    """BR-05: nuoc-01 và NUOC-01 là một."""
    response = api_client.get("/api/v1/products/nuoc-01")

    assert response.status_code == 200
    assert response.get_json()["code"] == "NUOC-01"


def test_tc201_unknown_code_returns_json_404(api_client, water):
    """Bên gọi là chương trình nên lỗi cũng phải là JSON, không phải trang HTML."""
    response = api_client.get("/api/v1/products/ABC-99")

    assert response.status_code == 404
    assert response.is_json
    assert response.get_json()["error"]


def test_tc202_discontinued_product_without_stock(api_client, make_category, make_product):
    """Ngừng bán khác với tạm hết hàng; chưa nhập kho lần nào thì tồn là 0."""
    make_product("KEO-01", make_category("Bánh kẹo"), status="discontinued")

    data = api_client.get("/api/v1/products/KEO-01").get_json()

    assert (data["status"], data["quantity"]) == ("discontinued", 0)


# ---- API key ----

@pytest.mark.parametrize("headers", [{}, {"X-API-Key": ""}])
def test_tc203_missing_key_is_rejected(client, water, headers):
    response = client.get(URL, headers=headers)

    assert response.status_code == 401
    assert response.is_json
    assert "quantity" not in response.get_json()


def test_tc204_invalid_keys_are_rejected(client, water, make_api_key):
    """Key bịa, key đã thu hồi, và bản băm lấy từ database đều không dùng được."""
    revoked = make_api_key("kho_thu_hoi", is_active=False)
    active = make_api_key("kho_con_dung")

    errors = set()
    for key in ["kho_bia", revoked, hash_key(active)]:
        response = client.get(URL, headers={"X-API-Key": key})
        assert response.status_code == 401, key
        errors.add(response.get_json()["error"])

    assert len(errors) == 1      # báo chung một câu, không để lộ key nào từng có thật
    assert client.get(URL, headers={"X-API-Key": active}).status_code == 200


def test_tc205_create_key_command(app, client, water):
    """Key in ra dùng được ngay, còn database chỉ lưu bản băm."""
    result = app.test_cli_runner().invoke(args=["api", "create-key", "--name", "  Web bán hàng "])

    assert result.exit_code == 0
    raw_key = re.search(r"kho_[0-9a-f]{32}", result.output)[0]
    with app.app_context():
        api_key = db.session.scalars(db.select(ApiKey)).one()
        assert (api_key.name, api_key.key_hash) == ("Web bán hàng", hash_key(raw_key))
    assert client.get(URL, headers={"X-API-Key": raw_key}).status_code == 200


@pytest.mark.parametrize("name", ["   ", "Web bán hàng"])
def test_tc206_create_key_rejects_empty_or_duplicate_name(app, name):
    invoke = app.test_cli_runner().invoke
    invoke(args=["api", "create-key", "--name", "Web bán hàng"])

    result = invoke(args=["api", "create-key", "--name", name])

    assert result.exit_code == 1
    assert "Error:" in result.output       # câu báo lỗi dễ hiểu, không phải lỗi thô của database
    assert "kho_" not in result.output
    with app.app_context():
        assert db.session.scalar(db.select(db.func.count()).select_from(ApiKey)) == 1
