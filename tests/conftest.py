from contextlib import contextmanager

import pytest
from sqlalchemy import event
from sqlalchemy.engine import make_url

from app import Create_app
from app.config import TestConfig
from app.extensions import db
from app.modules.auth.models import User
from app.modules.categories.models import Category
from app.modules.documents.models import StockDocument, StockDocumentLine, StockMovement
from app.modules.orders.models import Order, OrderLine
from app.modules.products.models import Product
from app.modules.suppliers.models import Supplier
from app.modules.warehouses.models import Stock, Warehouse

PASSWORD = "matkhau-test"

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

@pytest.fixture
def make_user(app):
    """Trả về một hàm tạo tài khoản, vd: make_user("lan", role="admin")."""
    def _make_user(username, role="staff", **fields):
        with app.app_context():
            user = User(
                username=username, email=f"{username}@example.com",
                full_name=f"Test {username}", role=role, **fields,
            )
            user.set_password(PASSWORD)
            db.session.add(user)
            db.session.commit()
            return user.id
    return _make_user


@pytest.fixture
def login(app):
    """Trả về một hàm đăng nhập, kết quả là trình duyệt giả của người đó."""
    def _login(username):
        client = app.test_client()
        response = client.post("/login", data={"identity": username, "password": PASSWORD})
        assert response.status_code == 302, "Đăng nhập trong test không thành công"
        return client
    return _login


@pytest.fixture
def admin_client(make_user, login):
    make_user("admin", role="admin")
    return login("admin")


@pytest.fixture
def staff_client(make_user, login):
    make_user("staff")
    return login("staff")

@pytest.fixture
def get_user(app):
    """Trả về một hàm đọc lại tài khoản từ database, để xem đã đổi thật chưa."""
    def _get_user(user_id):
        with app.app_context():
            return db.session.get(User, user_id)
    return _get_user


@pytest.fixture
def make_category(app):
    """Trả về một hàm tạo danh mục, vd: make_category("Đồ uống")."""
    def _make_category(name, description=None):
        with app.app_context():
            category = Category(name=name, description=description)
            db.session.add(category)
            db.session.commit()
            return category.id
    return _make_category


@pytest.fixture
def make_product(app):
    """Trả về một hàm tạo sản phẩm, vd: make_product("SP01", category_id, price=5000)."""
    def _make_product(code, category_id, **fields):
        with app.app_context():
            values = {"name": f"Test {code}", "unit": "hộp"} | fields
            product = Product(code=code, category_id=category_id, **values)
            db.session.add(product)
            db.session.commit()
            return product.id
    return _make_product


@pytest.fixture
def make_supplier(app):
    """Trả về một hàm tạo nhà cung cấp, vd: make_supplier("Lavie", "0123456789")."""
    def _make_supplier(name, tax_code, **fields):
        with app.app_context():
            supplier = Supplier(name=name, tax_code=tax_code, **fields)
            db.session.add(supplier)
            db.session.commit()
            return supplier.id
    return _make_supplier


@pytest.fixture
def make_warehouse(app):
    """Trả về một hàm tạo kho. Test không chạy migration nên không có sẵn kho WH-01."""
    def _make_warehouse(code="WH-01", name="Kho chính", **fields):
        with app.app_context():
            warehouse = Warehouse(code=code, name=name, **fields)
            db.session.add(warehouse)
            db.session.commit()
            return warehouse.id
    return _make_warehouse


@pytest.fixture
def make_stock(app):
    """Trả về một hàm đặt sẵn tồn kho, vd: make_stock(product_id, warehouse_id, 12)."""
    def _make_stock(product_id, warehouse_id, quantity):
        with app.app_context():
            db.session.add(Stock(product_id=product_id, warehouse_id=warehouse_id, quantity=quantity))
            db.session.commit()
    return _make_stock


@pytest.fixture
def make_order(app):
    """Trả về một hàm tạo đơn, vd: make_order("DM-0001", user_id, {product_id: (10, 5000)}, supplier_id=1).

    Có supplier_id là đơn mua, không có là đơn bán.
    """
    def _make_order(code, user_id, lines, **fields):
        if "supplier_id" in fields:
            values = {"type": "purchase"}
        else:
            values = {"type": "sales", "recipient_name": "Chị Hoa", "recipient_phone": "0901234567",
                      "shipping_address": "12 Lê Lợi"}
        values |= fields
        if values.get("status", "pending") not in ("pending", "cancelled"):     # đã duyệt thì phải có người duyệt
            values |= {"approved_by": user_id, "approved_at": db.func.now()}
        with app.app_context():
            order = Order(code=code, created_by=user_id, **values)
            order.lines = [
                OrderLine(product_id=product_id, quantity=quantity, unit_price=price)
                for product_id, (quantity, price) in lines.items()
            ]
            db.session.add(order)
            db.session.commit()
            return order.id
    return _make_order


@pytest.fixture
def make_document(app):
    """Trả về một hàm tạo phiếu, vd: make_document("PN-0001", user_id, warehouse_id, {product_id: (10, 5000)},
    supplier_id=1, purchase_order_id=2). Có supplier_id là phiếu nhập, có sales_order_id là phiếu xuất.

    Chỉ ghi thẳng phiếu vào database: phiếu "approved" tạo ở đây KHÔNG làm đổi tồn kho.
    """
    def _make_document(code, user_id, warehouse_id, lines, **fields):
        document_type = "import" if "supplier_id" in fields else "export" if "sales_order_id" in fields else "adjustment"
        if fields.get("status") == "approved":
            fields |= {"approved_by": user_id, "approved_at": db.func.now()}
        with app.app_context():
            document = StockDocument(
                code=code, type=document_type, created_by=user_id, warehouse_id=warehouse_id, **fields
            )
            document.lines = [
                StockDocumentLine(product_id=product_id, quantity=quantity, unit_price=price)
                for product_id, (quantity, price) in lines.items()
            ]
            db.session.add(document)
            db.session.commit()
            return document.id
    return _make_document


@pytest.fixture
def make_movement(app, make_document):
    """Trả về một hàm ghi một dòng thẻ kho kèm phiếu đã duyệt của nó, vd:
    make_movement(product_id, user_id, warehouse_id, "import", 20, datetime(2025, 12, 5)).

    Không làm đổi bảng stocks. Phiếu luôn là phiếu điều chỉnh, trừ khi có supplier_id hoặc sales_order_id.
    """
    numbers = iter(range(1, 1000))

    def _make_movement(product_id, user_id, warehouse_id, movement_type, quantity, created_at=None, **fields):
        document_id = make_document(
            f"PK-{next(numbers):04}", user_id, warehouse_id, {product_id: (abs(quantity), None)},
            status="approved", **fields)
        with app.app_context():
            db.session.add(StockMovement(
                product_id=product_id, warehouse_id=warehouse_id, document_id=document_id, type=movement_type,
                quantity=quantity, balance_after=100, created_by=user_id, created_at=created_at,
            ))
            db.session.commit()
        return document_id
    return _make_movement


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
