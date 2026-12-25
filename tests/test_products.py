"""Sản phẩm: UC-02.1 đến UC-02.3."""
from decimal import Decimal

import pytest

from app.formatting import format_money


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
