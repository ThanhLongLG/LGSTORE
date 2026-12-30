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
