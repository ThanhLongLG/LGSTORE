"""Trang Tổng quan và chuông cảnh báo hàng sắp hết."""
import json
import re
from datetime import datetime, timedelta

import pytest


@pytest.fixture
def ids(make_user, make_category, make_warehouse):
    return {"user": make_user("lan"), "drinks": make_category("Đồ uống"), "warehouse": make_warehouse()}


def text(html):
    return " ".join(re.sub(r"<[^>]+>", " ", html).split())


def kpis(page):
    """Chữ trong 4 ô chỉ số, theo thứ tự."""
    return [text(card) for card in re.findall(r'<(?:article|a) class="kpi.*?</(?:article|a)>', page, re.DOTALL)]


def alerts(page):
    """Mã các mặt hàng trong phần Cảnh báo kho."""
    return re.findall(r'data-alert-item="low"\s+data-sku="([^"]+)"', page)


def test_tc180_empty_dashboard(admin_client, staff_client):
    """Database trống vẫn mở được, và không còn số liệu mẫu nào."""
    for client in (admin_client, staff_client):
        page = client.get("/").text
        assert kpis(page) == [
            "K-01 Tổng sản phẩm 0 0 danh mục · +0 trong 30 ngày",
            "K-02 Tổng tồn kho 0 đơn vị 7 ngày qua: 0 đơn vị",
            "K-03 Đơn đang xử lý 0 đơn 0 đơn mua · 0 đơn bán",
            "K-04 Hàng sắp hết 0 mặt hàng Dưới tối thiểu · 0 đã hết",
        ]
        assert "Không có mặt hàng nào sắp hết." in page
        assert "Chưa có giao dịch nào." in page
        for sample in ("SKU-", "SM-26", "1.284", "48.215", "Ca 02", "#339", "Sơ đồ kệ"):
            assert sample not in page


def test_tc181_dashboard_numbers(admin_client, ids, make_product, make_stock, make_order, make_supplier, make_movement):
    """Chỉ đếm hàng đang bán và đơn chưa xong. Tồn 7 ngày trước là 100, nay 120 nên tăng 20%."""
    user, warehouse, now = ids["user"], ids["warehouse"], datetime.now()
    water = make_product("SP1", ids["drinks"])
    make_product("SP2", ids["drinks"], created_at=now - timedelta(days=60))
    make_product("SP3", ids["drinks"], status="discontinued")
    make_stock(water, warehouse, 120)
    make_movement(water, user, warehouse, "import", 100, now - timedelta(days=20))
    make_movement(water, user, warehouse, "import", 30, now - timedelta(days=2))
    make_movement(water, user, warehouse, "export", -10, now)
    supplier = make_supplier("Lavie", "0123456789")
    for number, status in enumerate(["pending", "approved", "partially_received", "completed", "cancelled"]):
        make_order(f"DM-{number:04}", user, {water: (1, 1000)}, supplier_id=supplier, status=status)
    for number, status in enumerate(["pending", "shipped", "cancelled"]):
        make_order(f"DB-{number:04}", user, {water: (1, 1000)}, status=status)

    page = admin_client.get("/").text

    assert kpis(page)[:3] == [
        "K-01 Tổng sản phẩm 2 1 danh mục · +1 trong 30 ngày",
        "K-02 Tổng tồn kho ↑ 20,0% 120 đơn vị 7 ngày qua: +20 đơn vị",
        "K-03 Đơn đang xử lý 4 đơn 3 đơn mua · 1 đơn bán",
    ]
    assert "1 dòng hôm nay" in page and "1 đang hợp tác" in page


def test_tc182_low_stock_alerts(admin_client, staff_client, ids, make_product, make_stock):
    """Còn ít nhất so với mức tối thiểu thì xếp trước. Chỉ hiện 5, nhưng đếm đủ. Chuông có ở mọi trang."""
    for code, quantity, min_stock in [("A", 9, 10), ("B", 30, 100), ("C", 0, 5), ("D", 2, 4), ("E", 1, 10), ("F", 7, 10),
                                      ("G", 10, 10)]:
        make_stock(make_product(code, ids["drinks"], min_stock=min_stock), ids["warehouse"], quantity)

    page = admin_client.get("/").text
    assert alerts(page) == ["C", "E", "B", "D", "F"]
    assert kpis(page)[3] == "K-04 Hàng sắp hết 6 mặt hàng Dưới tối thiểu · 1 đã hết"

    bell = r'id="topbar-notif".*?</ul>'
    products = admin_client.get("/products").text
    assert "Test C đã hết hàng" in re.search(bell, products, re.DOTALL)[0]
    assert 'href="/reports/low-stock"' in products
    # Báo cáo chỉ dành cho admin (UC-05.1)
    for url in ("/", "/products"):
        page = staff_client.get(url).text
        assert "Test C đã hết hàng" in re.search(bell, page, re.DOTALL)[0]
        assert "/reports" not in page and "/documents/new/adjustment" not in page


def test_tc183_recent_movements(admin_client, ids, make_product, make_order, make_movement):
    """8 dòng mới nhất, có link tới phiếu và mã đơn của phiếu."""
    water = make_product("SP1", ids["drinks"], name="Nước suối")
    place = (water, ids["user"], ids["warehouse"])
    for _ in range(8):
        make_movement(*place, "adjustment", 1)
    order = make_order("DB-0001", ids["user"], {water: (3, 5000)}, status="shipped")
    document = make_movement(*place, "export", -3, datetime(2025, 12, 5, 9, 30), sales_order_id=order)

    page = admin_client.get("/").text
    rows = re.findall(r"<tr\s+tabindex.*?</tr>", page, re.DOTALL)

    assert len(rows) == 8
    assert text(rows[0]) == "Nước suối SP1 Xuất −3 PK-0009 DB-0001 05/12 09:30"
    assert f'data-url="/documents/{document}"' in rows[0]
    assert "PK-0001" not in page


def test_tc184_flow_chart(admin_client, ids, make_product, make_movement):
    """14 ngày tính đến hôm nay. Ngày không có gì vẫn hiện với số 0, và phiếu điều chỉnh không tính vào nhập, xuất."""
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    place = (make_product("SP1", ids["drinks"]), ids["user"], ids["warehouse"])
    for days_ago, movement_type, quantity in [
        (14, "import", 500), (13, "import", 20), (3, "import", 7), (3, "import", 5), (3, "export", -4),
        (3, "adjustment", -1), (2, "adjustment", 9), (0, "export", -4),
    ]:
        make_movement(*place, movement_type, quantity, today - timedelta(days=days_ago))
    # Phút cuối ngày vẫn thuộc ngày đó, kể cả hôm nay
    for days_ago in (3, 0):
        make_movement(*place, "export", -2, today - timedelta(days=days_ago) + timedelta(hours=23, minutes=59))

    page = admin_client.get("/").text
    flow = json.loads(re.search(r"data-flow-json>(.*?)</script>", page, re.DOTALL)[1])

    assert [item["date"] for item in flow] == [f"{today - timedelta(days=n):%d/%m}" for n in range(13, -1, -1)]
    assert {n: (item["in"], item["out"]) for n, item in zip(range(13, -1, -1), flow) if item["in"] or item["out"]} == {
        13: (20, 0), 3: (12, 6), 0: (0, 6),
    }
    assert flow[-1]["day"] == ["T2", "T3", "T4", "T5", "T6", "T7", "CN"][today.weekday()]
    assert "Tổng nhập +32" in text(page) and "Tổng xuất −12" in text(page)


def test_tc185_dashboard_queries(admin_client, ids, make_product, make_stock, make_order, make_movement, count_queries):
    """Nhiều dữ liệu hơn thì số câu truy vấn không tăng."""
    def add(number):
        product = make_product(f"SP{number}", ids["drinks"], min_stock=10)
        make_stock(product, ids["warehouse"], number)
        order = make_order(f"DB-{number:04}", ids["user"], {product: (1, 1000)}, status="shipped")
        make_movement(product, ids["user"], ids["warehouse"], "export", -1, sales_order_id=order)

    add(1)
    with count_queries() as few:
        admin_client.get("/")
    for number in range(2, 8):
        add(number)
    with count_queries() as many:
        admin_client.get("/")
    assert len(many) == len(few) <= 6
