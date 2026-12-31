"""Trang lỗi 400, 404, 405, 500."""
import re

import pytest

from app.modules.dashboard import services as dashboard


@pytest.mark.parametrize("url, status", [("/khong-co", 404), ("/logout", 405)])
def test_tc190_wrong_address_shows_error_page(client, url, status):
    response = client.get(url)

    assert response.status_code == status
    assert f"Lỗi {status}" in response.text
    assert "Về trang tổng quan" in response.text


def test_tc191_expired_form_shows_error_page(app, client, monkeypatch):
    # Test chạy với CSRF tắt, nên bật lại riêng cho test này
    monkeypatch.setitem(app.config, "WTF_CSRF_ENABLED", True)

    response = client.post("/login", data={"identity": "lan", "password": "x"})

    assert response.status_code == 400
    assert "Lỗi 400" in response.text
    assert "CSRF" not in response.text      # người dùng không cần biết từ này


@pytest.fixture
def crash(app, monkeypatch):
    """Làm trang Tổng quan bị lỗi, kể cả phần hỏi hàng sắp hết, giống như khi database hỏng."""
    def _crash():
        raise RuntimeError("chi tiết bí mật")

    monkeypatch.setitem(app.config, "PROPAGATE_EXCEPTIONS", False)   # mặc định khi test, lỗi bay thẳng ra ngoài
    monkeypatch.setattr(dashboard, "overview", _crash)
    monkeypatch.setattr(dashboard, "low_stock_alerts", _crash)


def test_tc192_server_error_shows_reference_code(admin_client, crash):
    pages = [admin_client.get("/") for _ in range(2)]

    assert [page.status_code for page in pages] == [500, 500]
    assert "chi tiết bí mật" not in pages[0].text
    codes = [re.search(r"Mã lỗi: <b[^>]*>([0-9A-F]{6})</b>", page.text)[1] for page in pages]
    assert codes[0] != codes[1]     # mỗi lần lỗi một mã riêng


def test_tc193_reference_code_is_in_the_log(make_user, login, crash, caplog):
    user_id = make_user("lan")

    page = login("lan").get("/").text

    code = re.search(r"Mã lỗi: <b[^>]*>([0-9A-F]{6})</b>", page)[1]
    line = next(record.getMessage() for record in caplog.records if code in record.getMessage())
    assert "GET /" in line
    assert f"user {user_id}" in line
