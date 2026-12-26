"""Danh mục sản phẩm: BR-08 (UC-02.7)."""
import pytest

from app.extensions import db
from app.modules.categories.models import Category


@pytest.fixture
def category_names(app):
    """Trả về một hàm đọc tên các danh mục đang có trong database."""
    def _category_names():
        with app.app_context():
            return sorted(db.session.scalars(db.select(Category.name)))
    return _category_names


def test_tc23_list_shows_product_count(admin_client, make_category, make_product):
    drinks_id = make_category("Đồ uống")
    make_category("Bánh kẹo")                 # danh mục chưa có sản phẩm nào
    make_product("SP01", drinks_id)
    make_product("SP02", drinks_id)

    page = " ".join(admin_client.get("/categories").text.split())   # gộp khoảng trắng cho dễ so

    assert "<b>Đồ uống</b></td> <td>—</td> <td>2</td>" in page
    assert "<b>Bánh kẹo</b></td> <td>—</td> <td>0</td>" in page


def test_tc24_staff_does_not_see_category_link(admin_client, staff_client):
    assert 'href="/categories"' in admin_client.get("/").text
    assert 'href="/categories"' not in staff_client.get("/").text


def test_tc25_create_and_edit(admin_client, make_category, category_names):
    category_id = make_category("Bánh")

    admin_client.post("/categories/new", data={"name": "  Đồ   uống ", "description": ""})
    admin_client.post(f"/categories/{category_id}/edit", data={"name": "Bánh kẹo", "description": ""})

    assert category_names() == ["Bánh kẹo", "Đồ uống"]


def test_tc26_duplicate_name_is_rejected(admin_client, make_category, category_names):
    make_category("Đồ uống")
    other_id = make_category("Bánh kẹo")

    created = admin_client.post("/categories/new", data={"name": "ĐỒ UỐNG"})
    edited = admin_client.post(f"/categories/{other_id}/edit", data={"name": "đồ uống"})

    assert created.status_code == edited.status_code == 400
    assert "Tên danh mục này đã có." in created.text
    assert category_names() == ["Bánh kẹo", "Đồ uống"]


@pytest.mark.parametrize("count", [1, 2])
def test_tc27_category_with_products_cannot_be_deleted(
    admin_client, make_category, make_product, category_names, count
):
    category_id = make_category("Đồ uống")
    for i in range(count):
        make_product(f"SP{i}", category_id)

    response = admin_client.post(f"/categories/{category_id}/delete", follow_redirects=True)

    assert f"còn {count} sản phẩm" in response.text
    assert category_names() == ["Đồ uống"]


def test_tc28_empty_category_can_be_deleted(admin_client, make_category, category_names):
    category_id = make_category("Đồ uống")

    admin_client.post(f"/categories/{category_id}/delete")

    assert category_names() == []
    assert "Xóa danh mục Đồ uống" in admin_client.get("/activity-logs").text   # NFR-03


def test_tc29_staff_cannot_delete(staff_client, make_category, category_names):
    category_id = make_category("Đồ uống")

    assert staff_client.post(f"/categories/{category_id}/delete").status_code == 403
    assert category_names() == ["Đồ uống"]
