"""Sản phẩm: UC-02, BR-05, BR-06, BR-28, NFR-07."""
import re
from decimal import Decimal

import pytest

from app.extensions import db
from app.formatting import format_money, parse_money
from app.modules.products.models import Product


@pytest.fixture
def sample(make_category, make_product):
    """Ba sản phẩm mẫu. Trả về id của từng danh mục và sản phẩm."""
    drinks, cakes = make_category("Đồ uống"), make_category("Bánh kẹo")
    return {
        "drinks": drinks,
        "water": make_product("NUOC01", drinks, name="Nước suối"),
        "tea": make_product("TRA01", drinks, name="Trà đá", status="discontinued"),
        "cake": make_product("BANH01", cakes, name="Bánh quy"),
    }


def test_tc30_staff_can_view_but_anonymous_cannot(client, staff_client, sample):
    for url in ["/products", f"/products/{sample['water']}"]:
        assert "Nước suối" in staff_client.get(url).text
        assert client.get(url).location.startswith("/login")


@pytest.mark.parametrize("query, expected", [
    ("q=nuoc", {"Nước suối"}),                        # tên, không dấu
    ("q=banh01", {"Bánh quy"}),                       # mã, chữ thường
    ("category={drinks}", {"Nước suối", "Trà đá"}),
    ("status=discontinued", {"Trà đá"}),
    ("category={drinks}&status=active", {"Nước suối"}),
    ("category=abc&status=xyz", {"Nước suối", "Trà đá", "Bánh quy"}),   # giá trị lạ thì bỏ qua
])
def test_tc31_search_and_filter(staff_client, sample, query, expected):
    page = staff_client.get("/products?" + query.format(**sample)).text

    found = {name for name in ["Nước suối", "Trà đá", "Bánh quy"] if name in page}
    assert found == expected


def test_tc32_unknown_product_is_404(staff_client):
    assert staff_client.get("/products/999").status_code == 404


def test_tc33_query_count_does_not_grow_with_categories(
    staff_client, make_category, make_product, count_queries
):
    make_product("SP0", make_category("Nhóm 0"))
    with count_queries() as few:
        staff_client.get("/products")

    for i in range(1, 6):
        make_product(f"SP{i}", make_category(f"Nhóm {i}"))
    with count_queries() as many:
        staff_client.get("/products")

    assert len(few) > 0
    assert len(many) == len(few)


@pytest.mark.parametrize("amount, text", [
    ("0", "0 đ"),
    ("500.00", "500 đ"),
    ("25000.00", "25.000 đ"),
    ("1250000.00", "1.250.000 đ"),
])
def test_tc34_format_money(amount, text):
    assert format_money(Decimal(amount)) == text


# ---- Thêm, sửa ----

@pytest.fixture
def get_product(app):
    """Trả về một hàm đọc sản phẩm theo mã, không có thì ra None."""
    def _get_product(code):
        with app.app_context():
            return db.session.scalar(db.select(Product).where(Product.code == code))
    return _get_product


def form(category, **changes):
    """Dữ liệu form hợp lệ; truyền thêm ô nào thì ghi đè ô đó."""
    return {
        "code": "SP01", "name": "Nước suối", "category_id": category,
        "unit": "chai", "price": "5.000", "min_stock": "10",
    } | changes


@pytest.mark.parametrize("text, amount", [
    ("0", Decimal("0")),
    ("25000", Decimal("25000")),
    ("25.000", Decimal("25000")),
    ("1.250.000", Decimal("1250000")),
    ("", None), ("abc", None), ("-5", None), ("25.50", None), ("1.2500", None),
])
def test_tc35_parse_money(text, amount):
    assert parse_money(text) == amount


def test_tc36_create_product(admin_client, make_category, get_product):
    category_id = make_category("Đồ uống")

    admin_client.post("/products/new", data=form(category_id, code=" sp01 "))

    product = get_product("SP01")              # mã được đổi thành chữ hoa
    assert product.name == "Nước suối"
    assert product.price == Decimal("5000")
    assert product.min_stock == 10
    assert product.status == "active"


def test_tc37_duplicate_code_is_rejected(admin_client, make_category, make_product, get_product):
    category_id = make_category("Đồ uống")
    make_product("SP01", category_id)
    other_id = make_product("SP02", category_id)

    created = admin_client.post("/products/new", data=form(category_id, code="sp01"))
    edited = admin_client.post(f"/products/{other_id}/edit", data=form(category_id, code="sp01"))

    assert created.status_code == edited.status_code == 400
    assert "Mã sản phẩm này đã có." in created.text
    assert get_product("SP02") is not None     # sửa bị từ chối nên mã cũ còn nguyên


@pytest.mark.parametrize("field, value", [
    ("code", ""), ("code", "SP 01"), ("name", ""), ("unit", ""),
    ("category_id", ""), ("category_id", "999"),
    ("price", "-1"), ("price", "25.50"), ("price", "99999999999"),
    ("min_stock", "-1"), ("min_stock", "1.5"), ("min_stock", "9999999999"),
])
def test_tc38_invalid_input_is_rejected(admin_client, make_category, get_product, field, value):
    category_id = make_category("Đồ uống")

    response = admin_client.post("/products/new", data=form(category_id, **{field: value}))

    assert response.status_code == 400
    assert response.text.count("is-error") == 1     # chỉ báo lỗi đúng ô nhập sai
    assert get_product("SP01") is None


def test_tc39_edit_is_logged(admin_client, make_category, make_product, get_product):
    old_id, new_id = make_category("Đồ uống"), make_category("Nước giải khát")
    product_id = make_product("SP01", old_id, name="Nước suối", unit="chai", price=5000, min_stock=10)

    admin_client.post(f"/products/{product_id}/edit", data=form(new_id, price="6.000"))

    assert get_product("SP01").price == Decimal("6000")
    log_page = admin_client.get("/activity-logs").text
    assert "SP01: danh mục: Đồ uống → Nước giải khát; giá: 5.000 đ → 6.000 đ" in log_page


def test_tc40_staff_cannot_edit(staff_client, make_category, make_product, get_product):
    category_id = make_category("Đồ uống")
    product_id = make_product("SP01", category_id, price=5000)
    url = f"/products/{product_id}/edit"

    assert staff_client.post(url, data=form(category_id, price="1")).status_code == 403
    assert get_product("SP01").price == Decimal("5000")
    for page in ["/products", f"/products/{product_id}"]:
        assert url not in staff_client.get(page).text      # không thấy nút Sửa


def test_tc45_admin_sees_edit_link(admin_client, make_category, make_product):
    product_id = make_product("SP01", make_category("Đồ uống"))

    for page in ["/products", f"/products/{product_id}"]:
        assert f"/products/{product_id}/edit" in admin_client.get(page).text


# ---- Ngừng kinh doanh, bán lại, xóa ----

def test_tc62_cannot_discontinue_while_in_stock(
    admin_client, make_category, make_product, make_warehouse, make_stock, get_product
):
    """BR-07"""
    product_id = make_product("SP01", make_category("Đồ uống"), unit="chai")
    make_stock(product_id, make_warehouse(), 12)

    response = admin_client.post(f"/products/{product_id}/discontinue", follow_redirects=True)

    assert "flash--error" in response.text
    assert "còn 12 chai" in response.text                               # nói rõ còn bao nhiêu
    assert get_product("SP01").status == "active"
    assert "SP01" not in admin_client.get("/activity-logs").text


def test_tc63_can_discontinue_when_stock_is_zero(
    admin_client, make_category, make_product, make_warehouse, make_stock, get_product
):
    """Từng có hàng nhưng đã xuất hết: dòng tồn vẫn còn, số lượng bằng 0."""
    product_id = make_product("SP01", make_category("Đồ uống"))
    make_stock(product_id, make_warehouse(), 0)

    admin_client.post(f"/products/{product_id}/discontinue")

    assert get_product("SP01").status == "discontinued"


def test_tc41_discontinue(admin_client, make_category, make_product, get_product):
    product_id = make_product("SP01", make_category("Đồ uống"))

    response = admin_client.post(f"/products/{product_id}/discontinue")

    assert response.location == f"/products/{product_id}"
    assert get_product("SP01").status == "discontinued"
    assert "SP01" in admin_client.get("/activity-logs?action=discontinue_product").text


def test_tc42_discontinue_twice_is_rejected(admin_client, make_category, make_product):
    product_id = make_product("SP01", make_category("Đồ uống"), status="discontinued")

    response = admin_client.post(f"/products/{product_id}/discontinue", follow_redirects=True)

    assert "flash--error" in response.text                              # báo lỗi, không phải trang 500
    assert "SP01" not in admin_client.get("/activity-logs").text        # bị từ chối thì không ghi nhật ký


def test_tc43_delete(admin_client, make_category, make_product, get_product):
    product_id = make_product("SP01", make_category("Đồ uống"))

    response = admin_client.post(f"/products/{product_id}/delete")

    assert response.location == "/products"
    assert get_product("SP01") is None
    assert "SP01" in admin_client.get("/activity-logs?action=delete_product").text


@pytest.mark.parametrize("status", ["pending", "cancelled"])      # đơn đã hủy vẫn là lịch sử, không được mất
def test_tc88_cannot_delete_product_in_order(
    admin_client, make_category, make_product, make_user, make_order, get_product, status
):
    product_id = make_product("SP01", make_category("Đồ uống"))
    make_order("DB-0001", make_user("lan"), {product_id: (10, 5000)}, status=status)

    response = admin_client.post(f"/products/{product_id}/delete")

    assert response.location == f"/products/{product_id}"       # sản phẩm còn đó nên ở lại trang chi tiết
    assert "flash--error" in admin_client.get(response.location).text
    assert get_product("SP01") is not None
    assert "SP01" not in admin_client.get("/activity-logs").text        # bị từ chối thì không ghi nhật ký


@pytest.mark.parametrize("status", ["pending", "cancelled"])      # phiếu đã hủy cũng là lịch sử
def test_tc125_cannot_delete_product_in_voucher(
    admin_client, make_category, make_product, make_user, make_supplier, make_warehouse, make_document, get_product, status
):
    """BR-06. Sản phẩm nhập không theo đơn, nên chỉ có trong phiếu chứ không có trong đơn nào."""
    product_id = make_product("SP01", make_category("Đồ uống"))
    make_document("PN-0001", make_user("lan"), make_warehouse(), {product_id: (10, 5000)}, status=status,
                  supplier_id=make_supplier("Lavie", "0123456789"))

    response = admin_client.post(f"/products/{product_id}/delete")

    assert response.location == f"/products/{product_id}"
    [message] = re.findall(r"flash--error.*?</", admin_client.get(response.location).text, re.DOTALL)
    assert "phiếu kho" in message
    assert get_product("SP01") is not None
    assert "SP01" not in admin_client.get("/activity-logs").text


@pytest.mark.parametrize("action", ["discontinue", "reactivate", "delete"])
def test_tc44_staff_cannot_run_actions(staff_client, make_category, make_product, get_product, action):
    product_id = make_product("SP01", make_category("Đồ uống"))

    assert staff_client.post(f"/products/{product_id}/{action}").status_code == 403
    assert get_product("SP01").status == "active"


def test_tc46_reactivate_keeps_the_same_product(admin_client, make_category, make_product, get_product):
    product_id = make_product("SP01", make_category("Đồ uống"), status="discontinued")
    url = f"/products/{product_id}/reactivate"

    admin_client.post(url)
    again = admin_client.post(url, follow_redirects=True)      # đang bán rồi thì báo lỗi

    product = get_product("SP01")
    assert (product.id, product.status) == (product_id, "active")
    assert "flash--error" in again.text


def test_tc118_detail_shows_stock(staff_client, make_category, make_product, make_warehouse, make_stock):
    category_id = make_category("Đồ uống")
    water, tea = make_product("SP01", category_id, unit="chai"), make_product("SP02", category_id)
    make_stock(water, make_warehouse(), 12)

    assert "<dt>Tồn kho</dt><dd>12 chai</dd>" in staff_client.get(f"/products/{water}").text
    assert "<dt>Tồn kho</dt><dd>0 hộp</dd>" in staff_client.get(f"/products/{tea}").text      # chưa từng nhập kho
