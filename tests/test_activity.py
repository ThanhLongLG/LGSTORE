"""Nhật ký hoạt động: BR-21, NFR-03 (UC-08.7)."""
from contextlib import contextmanager

import pytest
from sqlalchemy import event

from app.extensions import db
from app.modules.activity.models import ActivityLog


@pytest.fixture
def get_logs(app):
    """Trả về một hàm đọc toàn bộ nhật ký, dòng cũ đứng trước."""
    def _get_logs():
        with app.app_context():
            return db.session.scalars(db.select(ActivityLog).order_by(ActivityLog.id)).all()
    return _get_logs


@pytest.fixture
def add_log(app):
    """Trả về một hàm thêm thẳng một dòng nhật ký vào database."""
    def _add_log(user_id, action="lock_user", detail=None):
        with app.app_context():
            db.session.add(ActivityLog(user_id=user_id, action=action, detail=detail))
            db.session.commit()
    return _add_log


@pytest.fixture
def count_queries(app):
    """Đếm số câu SQL chạy bên trong khối with."""
    @contextmanager
    def _count_queries():
        queries = []

        def remember(conn, cursor, statement, *args):
            queries.append(statement)

        with app.app_context():
            engine = db.engine
        event.listen(engine, "before_cursor_execute", remember)
        try:
            yield queries
        finally:
            event.remove(engine, "before_cursor_execute", remember)
    return _count_queries


# ---- NFR-03: ghi nhật ký ----

def test_tc17_action_is_logged(make_user, login, get_logs):
    admin_id = make_user("admin", role="admin")
    lan_id = make_user("lan")

    login("admin").post(f"/users/{lan_id}/lock")

    logs = get_logs()
    assert len(logs) == 1
    assert logs[0].action == "lock_user"
    assert logs[0].user_id == admin_id      # ai làm
    assert logs[0].target_id == lan_id      # làm với ai


def test_tc18_rejected_action_is_not_logged(make_user, login, get_logs):
    admin_id = make_user("admin", role="admin")

    login("admin").post(f"/users/{admin_id}/lock")   # BR-19: tự khóa mình, bị từ chối

    assert get_logs() == []


# ---- BR-21: chỉ xem ----

@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH", "DELETE"])
def test_tc19_log_page_is_read_only(admin_client, method):
    response = admin_client.open("/activity-logs", method=method)

    assert response.status_code == 405


# ---- Trang nhật ký ----

def test_tc20_filter_by_action(admin_client, make_user, add_log):
    lan_id = make_user("lan")
    add_log(lan_id, "lock_user", "dong-khoa")
    add_log(lan_id, "unlock_user", "dong-mo-khoa")

    response = admin_client.get("/activity-logs?action=lock_user")

    assert "dong-khoa" in response.text
    assert "dong-mo-khoa" not in response.text


def test_tc21_query_count_does_not_grow_with_users(admin_client, make_user, add_log, count_queries):
    add_log(make_user("nv0"))
    with count_queries() as few:
        admin_client.get("/activity-logs")

    for i in range(1, 6):
        add_log(make_user(f"nv{i}"))
    with count_queries() as many:
        response = admin_client.get("/activity-logs")

    assert "Test nv5" in response.text      # trang có hiện tên người làm
    assert len(few) > 0                     # bộ đếm có hoạt động
    assert len(many) == len(few)            # thêm 5 người mà không thêm câu SQL nào
    
def test_tc22_password_is_never_logged(admin_client, make_user, get_logs):
    lan_id = make_user("lan")
    
    admin_client.post(f"/users/{lan_id}/reset-password", data={"new_password": "bi-mat-123"})
    
    logs = get_logs()
    assert len(logs) == 1
    assert "bi-mat-123" not in logs[0].detail