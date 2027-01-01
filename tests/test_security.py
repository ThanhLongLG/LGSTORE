"""Header bảo mật và cookie đăng nhập (NFR-08)."""
import re
from pathlib import Path

import pytest

from app.modules.dashboard import services as dashboard
from tests.conftest import PASSWORD


def assert_has_security_headers(response):
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Referrer-Policy"] == "same-origin"
    # Tên có đuôi -Report-Only thì trình duyệt chỉ ghi lỗi chứ không chặn
    assert "Content-Security-Policy" in response.headers


@pytest.mark.parametrize("url, status", [("/login", 200), ("/khong-co", 404), ("/static/css/base.css", 200)])
def test_tc194_every_response_has_security_headers(client, url, status):
    response = client.get(url)

    assert response.status_code == status
    assert_has_security_headers(response)


def test_tc195_server_error_page_has_security_headers(app, admin_client, monkeypatch):
    def crash():
        raise RuntimeError("hỏng")

    monkeypatch.setitem(app.config, "PROPAGATE_EXCEPTIONS", False)
    monkeypatch.setattr(dashboard, "overview", crash)

    response = admin_client.get("/")

    assert response.status_code == 500
    assert_has_security_headers(response)


def test_tc196_policy_blocks_inline_scripts(client):
    policy = client.get("/login").headers.get("Content-Security-Policy", "")
    rules = dict(rule.split(" ", 1) for rule in policy.split("; ") if rule)

    # Không có script-src thì trình duyệt dùng default-src cho script
    assert rules.get("script-src", rules.get("default-src")) == "'self'"
    assert rules["frame-ancestors"] == "'none'"
    assert rules["form-action"] == "'self'"


def test_tc197_login_cookies_are_not_sent_by_other_sites(client, make_user):
    make_user("lan")

    response = client.post("/login", data={"identity": "lan", "password": PASSWORD, "remember": "on"})

    cookies = {line.split("=", 1)[0]: line for line in response.headers.getlist("Set-Cookie")}
    for name in ("session", "remember_token"):
        assert "SameSite=Lax" in cookies[name]
        assert "HttpOnly" in cookies[name]


def test_tc198_templates_have_no_inline_scripts(app):
    """CSP chặn script viết thẳng trong HTML mà pytest không thấy, nên kiểm tra ngay trong template."""
    for path in Path(app.root_path, "templates").rglob("*.html"):
        html = path.read_text(encoding="utf-8")
        for tag in re.findall(r"<script\b[^>]*>", html):
            assert "src=" in tag or 'type="application/json"' in tag, f"{path.name}: {tag}"
        assert not re.search(r"<[^>]*\son\w+\s*=", html), f"{path.name} có onclick, onsubmit..."
