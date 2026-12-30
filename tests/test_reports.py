"""Báo cáo: UC-05, BR-13."""
import re

import pytest


@pytest.fixture
def ids(make_user, make_category, make_product, make_warehouse, make_stock):
    """Nước suối còn 12 (tối thiểu 20), bánh quy còn đúng mức tối thiểu 5, trà đá chưa từng nhập kho."""
    drinks, sweets = make_category("Đồ uống"), make_category("Bánh kẹo")
    water = make_product("NUOC01", drinks, name="Nước suối", unit="chai", price=5000, min_stock=20)
    tea = make_product("TRA01", drinks, name="Trà đá", price=3000, min_stock=4)
    cake = make_product("BANH01", sweets, name="Bánh quy", price=20000, min_stock=5)
    warehouse = make_warehouse()
    make_stock(water, warehouse, 12)
    make_stock(cake, warehouse, 5)
    return {"user": make_user("lan"), "drinks": drinks, "sweets": sweets, "water": water, "tea": tea, "cake": cake,
            "warehouse": warehouse}


def table(page):
    """Các dòng của bảng trên trang, mỗi dòng là danh sách chữ trong từng ô."""
    body = re.search(r"<tbody>(.*?)</tbody>", page, re.DOTALL)
    if not body:
        return []
    return [
        [" ".join(re.sub(r"<[^>]+>", " ", cell).split()) for cell in re.findall(r"<td[^>]*>(.*?)</td>", row, re.DOTALL)]
        for row in re.findall(r"<tr>(.*?)</tr>", body[1], re.DOTALL)
    ]


def summary(page):
    return " ".join(re.sub(r"<[^>]+>", " ", re.search(r'<p class="report-sum">(.*?)</p>', page, re.DOTALL)[1]).split())


# ---- Phân quyền ----

def test_tc164_only_admin_sees_reports(admin_client, staff_client):
    """UC-05.1. Trang báo cáo trả 403 cho nhân viên: xem ADMIN_PAGES trong test_auth.py."""
    assert admin_client.get("/reports").location == "/reports/stock"
    assert staff_client.get("/reports").status_code == 403
    assert 'href="/reports"' in admin_client.get("/").text
    assert 'href="/reports"' not in staff_client.get("/").text


# ---- Tồn kho ----

def test_tc165_stock_report(admin_client, ids, make_warehouse, make_stock):
    """UC-05.2. Trà đá chưa có dòng nào trong bảng stocks vẫn phải hiện, với tồn 0. Hai kho thì cộng lại."""
    make_stock(ids["water"], make_warehouse("WH-02", "Kho phụ"), 3)

    page = admin_client.get("/reports/stock").text

    assert table(page) == [
        ["Bánh quy BANH01", "Bánh kẹo", "5 hộp", "20.000 đ", "100.000 đ"],
        ["Nước suối NUOC01", "Đồ uống", "15 chai", "5.000 đ", "75.000 đ"],
        ["Trà đá TRA01", "Đồ uống", "0 hộp", "3.000 đ", "0 đ"],
    ]
    assert summary(page) == "3 sản phẩm Tổng giá trị theo giá bán: 175.000 đ"


@pytest.mark.parametrize("query, codes, total", [
    ("q=nuoc", ["NUOC01"], "60.000 đ"),
    ("q=banh01", ["BANH01"], "100.000 đ"),
    ("category=drinks", ["NUOC01", "TRA01"], "60.000 đ"),
    ("category=abc", ["BANH01", "NUOC01", "TRA01"], "160.000 đ"),        # giá trị lạ thì bỏ qua
])
def test_tc166_filter_stock_report(admin_client, ids, query, codes, total):
    """UC-05.7: tổng giá trị cũng phải tính theo bộ lọc."""
    page = admin_client.get("/reports/stock?" + query.replace("drinks", str(ids["drinks"]))).text

    assert [row[0].split()[-1] for row in table(page)] == codes
    assert summary(page).endswith(total)
    assert "Không có sản phẩm nào khớp" in admin_client.get("/reports/stock?q=khongco").text


def test_tc167_stock_report_pages(admin_client, make_category, make_product, make_warehouse, make_stock, count_queries):
    """Tổng giá trị là của mọi trang, không chỉ 20 dòng đang xem. Nhiều dòng thì số câu truy vấn không tăng."""
    category, warehouse = make_category("Đồ uống"), make_warehouse()

    def count(url="/reports/stock"):
        with count_queries() as queries:
            page = admin_client.get(url).text
        return page, len(queries)

    make_stock(make_product("SP00", category, price=1000), warehouse, 1)
    _, few = count()
    for number in range(1, 25):
        make_stock(make_product(f"SP{number:02}", category, price=1000), warehouse, 1)

    first, many = count()
    assert (len(table(first)), many) == (20, few)
    second, _ = count("/reports/stock?page=2")
    assert [row[0].split()[-1] for row in table(second)] == ["SP20", "SP21", "SP22", "SP23", "SP24"]
    assert summary(first) == summary(second) == "25 sản phẩm Tổng giá trị theo giá bán: 25.000 đ"


# ---- Hàng sắp hết ----

def test_tc168_low_stock_report(admin_client, ids, make_product):
    """UC-05.5. Vừa đúng mức tối thiểu thì chưa phải sắp hết. Hàng ngừng bán, hoặc không đặt mức tối thiểu thì bỏ qua."""
    make_product("CU01", ids["drinks"], name="Hàng cũ", min_stock=10, status="discontinued")
    make_product("MOI01", ids["drinks"], name="Hàng mới", min_stock=0)

    page = admin_client.get("/reports/low-stock").text

    assert table(page) == [
        ["Nước suối NUOC01", "Đồ uống", "12 chai", "20 chai", "8 chai"],
        ["Trà đá TRA01", "Đồ uống", "Hết hàng", "4 hộp", "4 hộp"],
    ]
    assert summary(page) == "2 sản phẩm dưới mức tối thiểu"
    assert [row[0] for row in table(admin_client.get("/reports/low-stock?q=tra").text)] == ["Trà đá TRA01"]
    assert table(admin_client.get(f"/reports/low-stock?category={ids['sweets']}").text) == []
