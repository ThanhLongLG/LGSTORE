"""Thẻ kho: UC-01.10, BR-26."""
import re

import pytest

from app.extensions import db
from app.modules.documents.models import StockMovement


@pytest.fixture
def ids(make_user, make_category, make_product, make_supplier, make_warehouse):
    """Dữ liệu nền để ghi thẻ kho. Trả về id của từng thứ."""
    drinks = make_category("Đồ uống")
    return {
        "user": make_user("lan"), "warehouse": make_warehouse(), "supplier": make_supplier("Lavie", "0123456789"),
        "water": make_product("SP1", drinks, name="Nước suối"),
        "tea": make_product("SP10", drinks, name="Trà đá"),
    }


@pytest.fixture
def add_movement(app, ids, make_document):
    """Trả về một hàm ghi thẳng một dòng thẻ kho kèm phiếu của nó. Không làm đổi bảng stocks."""
    def _add_movement(code, product, quantity, balance_after, movement_type="import"):
        fields = {"supplier_id": ids["supplier"]} if movement_type == "import" else {}
        document_id = make_document(
            code, ids["user"], ids["warehouse"], {ids[product]: (quantity, 5000)}, status="approved", **fields)
        with app.app_context():
            db.session.add(StockMovement(
                product_id=ids[product], warehouse_id=ids["warehouse"], document_id=document_id,
                type=movement_type, quantity=quantity, balance_after=balance_after, created_by=ids["user"],
            ))
            db.session.commit()
    return _add_movement


@pytest.fixture
def sample(ids, add_movement):
    add_movement("PN-0001", "water", 10, 10)
    add_movement("PN-0002", "tea", 5, 5)
    add_movement("DC-0003", "water", -3, 7, "adjustment")
    return ids


def rows(page):
    """Các dòng trong bảng, dạng [(mã phiếu, thay đổi, tồn sau đó)], theo đúng thứ tự trên trang."""
    return re.findall(r">([A-Z]{2}-\d+)</a>.*?<b>([+-]\d+)</b>.*?<td>(\d+ \w+)</td>", page, re.DOTALL)


def test_tc126_everyone_can_view_but_nobody_can_change(client, staff_client, sample):
    """BR-26: không có đường nào để sửa hoặc xóa thẻ kho."""
    assert client.get("/stock-movements").location.startswith("/login")
    assert staff_client.get("/stock-movements").status_code == 200
    for method in ["POST", "PUT", "PATCH", "DELETE"]:
        assert staff_client.open("/stock-movements", method=method).status_code == 405


@pytest.mark.parametrize("query, expected", [
    ("", ["DC-0003", "PN-0002", "PN-0001"]),        # mới nhất đứng trước
    ("q=nuoc", ["DC-0003", "PN-0001"]),             # tên sản phẩm, không cần dấu
    ("q=sp10", ["PN-0002"]),
    ("q=pn-0001", ["PN-0001"]),                     # mã phiếu
    ("type=adjustment", ["DC-0003"]),
    ("type=abc&product=xyz", ["DC-0003", "PN-0002", "PN-0001"]),    # giá trị lạ thì bỏ qua
    ("q=khongco", []),
])
def test_tc127_search_and_filter(staff_client, sample, query, expected):
    page = staff_client.get(f"/stock-movements?{query}").text

    assert [code for code, _, _ in rows(page)] == expected


def test_tc128_card_of_one_product(staff_client, sample):
    """Lọc đúng SP1, không lẫn SP10. Mỗi dòng có số thay đổi mang dấu và tồn ngay sau đó."""
    url = f"/stock-movements?product={sample['water']}"
    assert url in staff_client.get(f"/products/{sample['water']}").text

    page = staff_client.get(url).text

    assert "Thẻ kho: Nước suối" in page
    assert rows(page) == [("DC-0003", "-3", "7 hộp"), ("PN-0001", "+10", "10 hộp")]
    # Lọc tiếp trong thẻ kho thì vẫn ở lại sản phẩm đó
    assert f'name="product" value="{sample["water"]}"' in page
    assert [code for code, _, _ in rows(staff_client.get(f"{url}&type=import").text)] == ["PN-0001"]


def test_tc129_query_count_does_not_grow(staff_client, ids, add_movement, make_category, make_product, count_queries):
    add_movement("PN-0001", "water", 10, 10)
    with count_queries() as few:
        staff_client.get("/stock-movements")

    drinks = make_category("Bánh kẹo")
    for number in range(2, 6):
        ids[f"product{number}"] = make_product(f"BK{number}", drinks)
        add_movement(f"PN-000{number}", f"product{number}", 5, 5)
    with count_queries() as many:
        page = staff_client.get("/stock-movements").text

    assert len(rows(page)) == 5
    assert len(many) == len(few)


def test_tc130_approved_voucher_appears_on_card(admin_client, ids, make_document, make_stock):
    """Từ đầu tới cuối: duyệt phiếu xong thì thẻ kho có ngay dòng mới (BR-26)."""
    make_stock(ids["water"], ids["warehouse"], 12)
    document_id = make_document("PN-0001", ids["user"], ids["warehouse"], {ids["water"]: (5, 5000)},
                                supplier_id=ids["supplier"])
    assert rows(admin_client.get("/stock-movements").text) == []

    admin_client.post(f"/documents/{document_id}/approve")

    page = admin_client.get("/stock-movements").text
    assert rows(page) == [("PN-0001", "+5", "17 hộp")]
    assert "<td>Test admin</td>" in page
