import html
import re

import pytest

from tests.conftest import PASSWORD

ADMIN_PAGES = ["/users", "/users/new", "/activity-logs", "/categories", "/categories/new", "/products/new",
               "/suppliers", "/suppliers/new", "/warehouses", "/documents/new/adjustment",
               "/reports/stock", "/reports/low-stock", "/reports/movements", "/reports/orders"]
ADMIN_ACTIONS = ["role", "lock", "unlock", "resign", "reset-password"]


# ---- Phân quyền ----

@pytest.mark.parametrize("url", ["/", *ADMIN_PAGES])
def test_tc02_anonymous_goes_to_login(client, url):
    response = client.get(url)

    assert response.status_code == 302
    assert response.location.startswith("/login")


@pytest.mark.parametrize("url", ADMIN_PAGES)
def test_tc03_staff_cannot_open_admin_pages(staff_client, url):
    assert staff_client.get(url).status_code == 403


@pytest.mark.parametrize("action", ADMIN_ACTIONS)
def test_tc04_staff_cannot_call_admin_actions(staff_client, make_user, action):
    target_id = make_user("lan")

    response = staff_client.post(f"/users/{target_id}/{action}")

    assert response.status_code == 403


@pytest.mark.parametrize("url", ["/", *ADMIN_PAGES])
def test_tc05_admin_can_open_all_pages(admin_client, url):
    assert admin_client.get(url).status_code == 200


# ---- Đăng nhập ----

@pytest.mark.parametrize("identity", ["lan", "lan@example.com", "LAN@Example.com"])
def test_tc06_login_with_username_or_email(client, make_user, identity):
    make_user("lan")

    response = client.post("/login", data={"identity": identity, "password": PASSWORD})

    assert response.status_code == 302
    assert client.get("/").status_code == 200


def test_tc07_wrong_password_is_rejected(client, make_user):
    make_user("lan")

    response = client.post("/login", data={"identity": "lan", "password": "sai-mat-khau"})

    assert response.status_code == 401
    assert "Tài khoản hoặc mật khẩu không đúng." in response.text
    assert client.get("/").status_code == 302   # vẫn chưa vào được
    
def test_tc08_locked_account_cannot_login(client, make_user):
    make_user("lan", is_active_account = False)
    
    response = client.post("/login", data={"identity": "lan", "password": PASSWORD})
    assert response.status_code == 401
    assert "Tài khoản đã bị khóa." in response.text


# ---- Quay lại trang đang mở sau khi đăng nhập (?next=) ----

@pytest.mark.parametrize("url, safe", [
    ("/", True),
    ("/orders?type=sales", True),
    ("/products?q=nước mắm", True),
    (None, False),
    ("", False),
    ("orders", False),
    ("https://evil.com", False),
    ("javascript:alert(1)", False),
    ("//evil.com", False),
    ("///evil.com", False),
    ("/\\evil.com", False),
    ("/\t/evil.com", False),    # trình duyệt bỏ dấu tab, còn lại //evil.com
    ("/\n/evil.com", False),
])
def test_tc186_only_paths_inside_the_app_are_safe(url, safe):
    from app.modules.auth.routes import is_safe_next

    assert is_safe_next(url) is safe


def test_tc187_login_returns_to_the_requested_page(client, make_user):
    make_user("lan")
    login_page = client.get("/orders?type=sales").location

    # Gõ sai mật khẩu một lần thì form vẫn phải giữ next
    page = client.post(login_page, data={"identity": "lan", "password": "sai-mat-khau"}).text
    action = re.search(r'<form class="form" action="([^"]*)"', page)[1]
    response = client.post(html.unescape(action), data={"identity": "lan", "password": PASSWORD})

    assert response.location == "/orders?type=sales"


@pytest.mark.parametrize("query", ["", "?next=", "?next=https://evil.com", "?next=//evil.com", "?next=/%09/evil.com"])
def test_tc188_login_ignores_unsafe_next(client, make_user, query):
    make_user("lan")

    response = client.post(f"/login{query}", data={"identity": "lan", "password": PASSWORD})

    assert response.location == "/"


def test_tc189_post_after_logout_does_not_become_next(client):
    # Trang chỉ nhận POST mà thành next thì đăng nhập xong sẽ gặp lỗi 405
    response = client.post("/documents/5/approve")

    assert response.location == "/login"
    assert "Vui lòng đăng nhập để tiếp tục." in client.get("/login").text
