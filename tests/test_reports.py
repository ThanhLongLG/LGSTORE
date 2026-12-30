"""Báo cáo: UC-05, BR-13."""
import re
from datetime import date, datetime

import pytest

from app.extensions import db
from app.modules.documents.models import StockMovement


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


# ---- Nhập xuất ----

DECEMBER = "/reports/movements?from=2025-12-01&to=2025-12-31"


@pytest.fixture
def move(app, ids, make_document):
    """Trả về một hàm ghi một dòng thẻ kho, vd: move("water", "import", 20, datetime(2025, 12, 5)).

    Báo cáo chỉ đọc thẻ kho, nên phiếu đi kèm luôn là phiếu điều chỉnh cho gọn.
    """
    numbers = iter(range(1, 1000))

    def _move(product, movement_type, quantity, created_at):
        product_id = ids.get(product, product)
        document_id = make_document(
            f"DC-{next(numbers):04}", ids["user"], ids["warehouse"], {product_id: (quantity, None)}, status="approved")
        with app.app_context():
            db.session.add(StockMovement(
                product_id=product_id, warehouse_id=ids["warehouse"], document_id=document_id, type=movement_type,
                quantity=quantity, balance_after=100, created_by=ids["user"], created_at=created_at,
            ))
            db.session.commit()
    return _move


def test_tc169_movement_report(admin_client, ids, move, make_document):
    """UC-05.3. Mỗi cột một tổng riêng, cột Xuất là số dương. BR-13: phiếu chờ duyệt không được tính."""
    move("water", "import", 10, datetime(2025, 11, 20))
    move("water", "import", 15, datetime(2025, 12, 5))
    move("water", "import", 5, datetime(2025, 12, 6))
    move("water", "export", -8, datetime(2025, 12, 10))
    move("water", "adjustment", -2, datetime(2025, 12, 15))
    move("tea", "import", 6, datetime(2025, 12, 7))
    make_document("DC-9999", ids["user"], ids["warehouse"], {ids["water"]: (50, None)})

    page = admin_client.get(DECEMBER).text

    assert table(page) == [
        ["Nước suối NUOC01", "Đồ uống", "10", "20", "8", "-2", "20 chai"],
        ["Trà đá TRA01", "Đồ uống", "0", "6", "0", "0", "6 hộp"],
    ]
    assert summary(page) == "2 sản phẩm có biến động Từ 01/12/2025 đến 31/12/2025"


def test_tc170_movement_report_period_edges(admin_client, move):
    """Tính trọn ngày đầu và ngày cuối: 23:59 ngày cuối còn trong kỳ, 0:00 hôm sau thì không."""
    move("water", "import", 1, datetime(2025, 11, 30, 23, 59))
    move("water", "import", 10, datetime(2025, 12, 1))
    move("water", "import", 5, datetime(2025, 12, 31, 23, 59))
    move("water", "import", 7, datetime(2026, 1, 1))

    assert table(admin_client.get(DECEMBER).text) == [
        ["Nước suối NUOC01", "Đồ uống", "1", "15", "0", "0", "16 chai"],
    ]


def test_tc171_movement_report_skips_idle_products(admin_client, move):
    """Không có biến động trong kỳ thì không hiện. Tăng rồi giảm bằng nhau vẫn là có biến động."""
    move("water", "import", 10, datetime(2025, 11, 20))
    move("tea", "import", 10, datetime(2026, 1, 5))
    move("cake", "adjustment", 3, datetime(2025, 12, 1))
    move("cake", "adjustment", -3, datetime(2025, 12, 1))

    assert table(admin_client.get(DECEMBER).text) == [
        ["Bánh quy BANH01", "Bánh kẹo", "0", "0", "0", "0", "0 hộp"],
    ]
    assert "Không có sản phẩm nào nhập, xuất" in admin_client.get("/reports/movements?from=2025-10-01&to=2025-10-31").text


def test_tc172_filter_movement_report(admin_client, ids, move):
    """UC-05.7. Không chọn ngày, hoặc ngày sai định dạng, thì xem từ đầu tháng này đến hôm nay."""
    move("water", "import", 10, datetime(2025, 12, 5))
    move("cake", "import", 4, datetime(2025, 12, 5))
    move("tea", "import", 6, datetime.now())

    def codes(url):
        return [row[0].split()[-1] for row in table(admin_client.get(url).text)]

    assert codes(DECEMBER + "&q=nuoc") == ["NUOC01"]
    assert codes(DECEMBER + f"&category={ids['sweets']}") == ["BANH01"]
    for url in ["/reports/movements", "/reports/movements?from=abc&to=2025-13-45", "/reports/movements?to=9999-12-31"]:
        assert codes(url) == ["TRA01"]
    assert f'value="{date.today().replace(day=1)}"' in admin_client.get("/reports/movements").text


def test_tc173_movement_report_wrong_period(admin_client, move):
    move("water", "import", 10, datetime(2025, 12, 5))
    page = admin_client.get("/reports/movements?from=2025-12-31&to=2025-12-01").text
    assert "Ngày bắt đầu phải trước hoặc trùng ngày kết thúc" in page
    assert table(page) == []
    assert 'value="2025-12-31"' in page     # giữ lại ngày đã chọn để sửa


def test_tc174_movement_report_pages(admin_client, ids, move, make_product, count_queries):
    """Sang trang vẫn giữ khoảng ngày. Nhiều dòng thì số câu truy vấn không tăng."""
    def add(number):
        move(make_product(f"SP{number:02}", ids["drinks"]), "import", 1, datetime(2025, 12, 5))

    add(0)
    with count_queries() as few:
        admin_client.get(DECEMBER)
    for number in range(1, 25):
        add(number)
    with count_queries() as many:
        first = admin_client.get(DECEMBER).text

    assert (len(table(first)), len(many)) == (20, len(few))
    link = re.search(r'href="([^"]*page=2[^"]*)"', first)[1].replace("&amp;", "&")
    assert [row[0].split()[-1] for row in table(admin_client.get(link).text)] == ["SP20", "SP21", "SP22", "SP23", "SP24"]


# ---- Đơn hàng ----

ORDERS = "/reports/orders?from=2025-12-01&to=2025-12-31"


def test_tc175_order_report(admin_client, ids, make_order, make_supplier):
    """UC-05.6. Đơn có nhiều dòng hàng chỉ đếm một lần. Tiền tính theo giá lúc đặt, đơn hủy không cộng vào tổng."""
    user, water, tea, cake = ids["user"], ids["water"], ids["tea"], ids["cake"]
    day, buy = datetime(2025, 12, 5), {"supplier_id": make_supplier("Lavie", "0123456789")}
    make_order("DB-0001", user, {water: (1, 7000)}, created_at=day, status="cancelled")
    make_order("DB-0002", user, {water: (2, 6000), tea: (1, 4000)}, created_at=day)
    make_order("DM-0001", user, {water: (10, 4000), tea: (5, 2000), cake: (1, 15000)}, created_at=day,
               status="completed", **buy)
    make_order("DM-0002", user, {cake: (2, 15000)}, created_at=day, status="completed", **buy)
    make_order("DM-0003", user, {cake: (1, 15000)}, created_at=day, status="approved", **buy)

    page = admin_client.get(ORDERS).text

    assert table(page) == [
        ["Đơn mua", "Đã duyệt", "1", "15.000 đ"],
        ["Đơn mua", "Hoàn thành", "2", "95.000 đ"],
        ["Đơn bán", "Chờ duyệt", "1", "16.000 đ"],
        ["Đơn bán", "Đã hủy", "1", "7.000 đ"],
    ]
    assert summary(page) == "Đơn mua: 110.000 đ Đơn bán: 16.000 đ (không tính đơn đã hủy)"


def test_tc176_order_report_period(admin_client, ids, make_order):
    """Tính theo ngày tạo đơn, trọn ngày đầu và ngày cuối. Không chọn ngày thì xem tháng này."""
    days = [datetime(2025, 11, 30, 23, 59), datetime(2025, 12, 1), datetime(2025, 12, 31, 23, 59), datetime(2026, 1, 1)]
    for number, day in enumerate(days):
        make_order(f"DB-{number:04}", ids["user"], {ids["water"]: (1, 10 ** number * 1000)}, created_at=day)
    make_order("DB-0009", ids["user"], {ids["water"]: (1, 9000)})

    assert table(admin_client.get(ORDERS).text) == [["Đơn bán", "Chờ duyệt", "2", "110.000 đ"]]
    assert table(admin_client.get("/reports/orders").text) == [["Đơn bán", "Chờ duyệt", "1", "9.000 đ"]]


def test_tc177_order_report_empty_or_wrong_period(admin_client):
    assert "Không có đơn hàng nào được tạo" in admin_client.get(ORDERS).text
    page = admin_client.get("/reports/orders?from=2025-12-31&to=2025-12-01").text
    assert "Ngày bắt đầu phải trước hoặc trùng ngày kết thúc" in page
