"""Quy tắc tài khoản: BR-17 đến BR-20 (UC-07, UC-08)."""
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from app.extensions import db
from app.modules.auth.models import User
from tests.conftest import PASSWORD

NEW_PASSWORD = "matkhau-moi"


# ---- BR-17: nghỉ việc ----

def test_tc09_resign_locks_account_and_keeps_data(admin_client, make_user, get_user):
    lan_id = make_user("lan")

    admin_client.post(f"/users/{lan_id}/resign", data={"confirm": "yes"})

    lan = get_user(lan_id)
    assert lan is not None
    assert lan.resigned_at is not None
    assert lan.is_active_account is False


def test_tc10_resigned_account_cannot_be_unlocked(admin_client, make_user, get_user):
    lan_id = make_user("lan")
    admin_client.post(f"/users/{lan_id}/resign", data={"confirm": "yes"})

    response = admin_client.post(f"/users/{lan_id}/unlock", follow_redirects=True)

    assert "đã nghỉ việc nên không thay đổi được" in response.text
    assert get_user(lan_id).is_active_account is False


# ---- BR-18: khóa tài khoản ----

def test_tc11_locked_user_is_logged_out_at_once(admin_client, make_user, login):
    lan_id = make_user("lan")
    lan_client = login("lan")
    assert lan_client.get("/").status_code == 200

    admin_client.post(f"/users/{lan_id}/lock")

    response = lan_client.get("/")
    assert response.status_code == 302
    assert response.location.startswith("/login")


# ---- BR-19: admin không tự làm mất quyền của mình ----

@pytest.mark.parametrize("action, data", [
    ("role", {"role": "staff"}),
    ("lock", {}),
    ("resign", {"confirm": "yes"}),
])
def test_tc12_admin_cannot_act_on_self(make_user, login, get_user, action, data):
    admin_id = make_user("admin", role="admin")

    login("admin").post(f"/users/{admin_id}/{action}", data=data)

    admin = get_user(admin_id)
    assert admin.role == "admin"
    assert admin.is_active_account is True
    assert admin.resigned_at is None


def test_tc13_two_admins_cannot_demote_each_other(app, make_user, login, get_user):
    an_id = make_user("an", role="admin")
    binh_id = make_user("binh", role="admin")
    an_client, binh_client = login("an"), login("binh")

    with ThreadPoolExecutor() as pool, app.app_context():
        # Giữ khóa cả hai dòng, để hai request cùng phải đứng chờ
        db.session.execute(db.select(User.id).with_for_update())

        an_request = pool.submit(an_client.post, f"/users/{binh_id}/role", data={"role": "staff"})
        binh_request = pool.submit(binh_client.post, f"/users/{an_id}/role", data={"role": "staff"})
        time.sleep(1)           # chờ cả hai chạy tới chỗ bị chặn
        db.session.rollback()   # nhả khóa, hai request chạy tiếp

        statuses = sorted([an_request.result().status_code, binh_request.result().status_code])

    assert statuses == [302, 403]   # một người làm được, người kia bị chặn
    assert sorted([get_user(an_id).role, get_user(binh_id).role]) == ["admin", "staff"]


# ---- BR-20: mật khẩu do admin đặt thì phải đổi ----

def test_tc14_new_account_must_change_password(admin_client, login):
    response = admin_client.post("/users/new", data={
        "full_name": "Trần Lan", "email": "lan@example.com", "phone": "",
        "username": "lan", "role": "staff", "password": PASSWORD,
    })
    assert response.status_code == 302

    assert login("lan").get("/").location == "/change-password"


def test_tc15_reset_password_must_be_changed(admin_client, make_user, client):
    lan_id = make_user("lan")
    admin_client.post(f"/users/{lan_id}/reset-password", data={"new_password": NEW_PASSWORD})

    # Mật khẩu cũ không dùng được nữa, mật khẩu mới vào được nhưng bị bắt đổi
    old = client.post("/login", data={"identity": "lan", "password": PASSWORD})
    assert old.status_code == 401
    client.post("/login", data={"identity": "lan", "password": NEW_PASSWORD})
    assert client.get("/").location == "/change-password"

    # Đổi xong thì vào được trang chủ
    client.post("/change-password", data={
        "current_password": NEW_PASSWORD,
        "new_password": "lan-tu-dat", "confirm_password": "lan-tu-dat",
    })
    assert client.get("/").status_code == 200

def test_tc16_unlocked_user_can_login_again(admin_client, make_user, login):
    lan_id = make_user("lan", is_active_account=False)

    admin_client.post(f"/users/{lan_id}/unlock")

    assert login("lan").get("/").status_code == 200