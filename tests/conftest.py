import pytest
from sqlalchemy.engine import make_url

from app import Create_app
from app.config import TestConfig
from app.extensions import db


def check_test_database(url):
    """Chặn test chạy nhầm vào database thật, vì test xóa sạch dữ liệu."""
    name = make_url(url).database if url else None
    if not name or not name.endswith("_test"):
        pytest.exit(
            f"TEST_DATABASE_URL phải trỏ tới database có tên kết thúc bằng _test (đang là: {name})",
            returncode=1,
        )


@pytest.fixture(scope="session")
def app():
    """Tạo app và các bảng một lần cho cả lượt chạy."""
    check_test_database(TestConfig.SQLALCHEMY_DATABASE_URI)
    app = Create_app(TestConfig)
    with app.app_context():
        db.drop_all()      # dọn phần còn sót nếu lần trước bị dừng giữa chừng
        db.create_all()
    yield app
    with app.app_context():
        db.drop_all()


@pytest.fixture(autouse=True)
def clean_tables(app):
    """Xóa dữ liệu sau mỗi test, để test này không ảnh hưởng test kia."""
    yield
    with app.app_context():
        for table in reversed(db.metadata.sorted_tables):
            db.session.execute(table.delete())
        db.session.commit()


@pytest.fixture
def client(app):
    """Trình duyệt giả, dùng để gửi request."""
    return app.test_client()