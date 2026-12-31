"""Lệnh `flask seed-demo`: sinh dữ liệu mẫu cho 45 ngày gần nhất, để xem thử giao diện và báo cáo.

Đơn và phiếu được tạo, duyệt qua đúng các hàm trong services.py, nên tồn kho, thẻ kho và trạng thái đơn luôn khớp nhau.
Chỉ thêm, không sửa hay xóa dữ liệu đang có. Lỗi giữa chừng thì không lưu gì.
"""
import random
import secrets
from datetime import datetime, timedelta
from math import ceil

import click
from flask import current_app
from flask.cli import with_appcontext
from flask_login import login_user
from sqlalchemy import event

from app.extensions import db
from app.modules.auth.models import User
from app.modules.categories.models import Category
from app.modules.documents import services as document_services
from app.modules.orders import services as order_services
from app.modules.products.models import Product
from app.modules.suppliers.models import Supplier
from app.modules.warehouses.models import Warehouse

DAYS = 45
RUN_DOWN_DAYS = 10      # mấy ngày cuối bán dần một số mặt hàng để có hàng sắp hết

STAFF = [("nv.mau01", "Nguyễn Văn Mẫu"), ("nv.mau02", "Trần Thị Mẫu")]

# Mã số thuế bắt đầu bằng 00000 nên không trùng công ty thật
SUPPLIERS = [
    ("NPP Đồ uống Mẫu", "0000000001", "0900000001"),
    ("Thực phẩm Mẫu Miền Nam", "0000000002", "0900000002"),
    ("Hóa phẩm Mẫu Xanh", "0000000003", "0900000003"),
]
STOPPED_SUPPLIER = ("Bao bì Mẫu (dừng hợp tác)", "0000000004", "0900000004")

# mã, tên, đơn vị, giá bán, tồn tối thiểu. Mỗi danh mục do một nhà cung cấp giao
CATALOG = [
    ("Đồ uống", 0, [
        ("MAU-DU01", "Nước suối 500ml", "chai", 5000, 80),
        ("MAU-DU02", "Nước cam ép 1L", "hộp", 42000, 30),
        ("MAU-DU03", "Trà xanh chai 455ml", "chai", 10000, 60),
        ("MAU-DU04", "Cà phê hòa tan hộp 20 gói", "hộp", 58000, 25),
        ("MAU-DU05", "Sữa tươi tiệt trùng 1L", "hộp", 36000, 50),
    ]),
    ("Thực phẩm khô", 1, [
        ("MAU-TP01", "Gạo thơm túi 5kg", "túi", 135000, 40),
        ("MAU-TP02", "Mì gói thùng 30 gói", "thùng", 115000, 30),
        ("MAU-TP03", "Dầu ăn chai 1L", "chai", 52000, 40),
        ("MAU-TP04", "Nước mắm chai 500ml", "chai", 38000, 35),
        ("MAU-TP05", "Đường tinh luyện 1kg", "gói", 26000, 40),
    ]),
    ("Bánh kẹo", 1, [
        ("MAU-BK01", "Bánh quy bơ hộp 400g", "hộp", 65000, 25),
        ("MAU-BK02", "Kẹo trái cây gói 300g", "gói", 28000, 30),
        ("MAU-BK03", "Khoai tây chiên gói 100g", "gói", 22000, 40),
    ]),
    ("Hóa phẩm gia dụng", 2, [
        ("MAU-HP01", "Nước rửa chén 750ml", "chai", 29000, 40),
        ("MAU-HP02", "Bột giặt túi 3kg", "túi", 125000, 20),
        ("MAU-HP03", "Nước lau sàn 1L", "chai", 34000, 25),
    ]),
    ("Giấy và vệ sinh", 2, [
        ("MAU-VS01", "Khăn giấy rút 3 lớp", "gói", 18000, 60),
        ("MAU-VS02", "Giấy vệ sinh lốc 10 cuộn", "lốc", 75000, 30),
        ("MAU-VS03", "Bàn chải đánh răng", "cây", 20000, 30),
    ]),
]
NEVER_RECEIVED = "MAU-VS03"                     # chưa từng nhập kho, nên không có dòng nào trong bảng stocks
DISCONTINUED = ("MAU-BK99", "Kẹo dẻo mẫu cũ", "gói", 15000, 20)
NEW_PRODUCTS = {"MAU-BK03", "MAU-HP03", NEVER_RECEIVED}     # mới thêm gần đây
# Mặt hàng sẽ bán xuống dưới mức tối thiểu: còn lại bao nhiêu phần của mức đó
RUN_DOWN = {"MAU-VS01": 0, "MAU-HP01": 0.15, "MAU-DU05": 0.3, "MAU-TP01": 0.55, "MAU-BK01": 0.8}

RECIPIENTS = [
    ("Chị Hoa", "0900000011", "12 Đường Mẫu, Quận 1"), ("Anh Minh", "0900000012", "45 Đường Mẫu, Quận 3"),
    ("Cô Lan", "0900000013", "8 Đường Mẫu, Quận 5"), ("Anh Tuấn", "0900000014", "102 Đường Mẫu, Quận 7"),
    ("Tạp hóa Mẫu Bình An", "0900000015", "27 Đường Mẫu, Thủ Đức"),
]
LOSSES = ["Vỡ khi xếp hàng", "Rách bao bì", "Đếm lại thấy thiếu"]


class DemoData:
    def __init__(self, admin):
        self.random = random.Random(2026)       # số cố định: lần nào chạy cũng ra dữ liệu giống nhau
        self.now = datetime.now().astimezone()
        self.clock = self.now - timedelta(days=DAYS + 15)
        self.admin = admin
        self.quantity = {}      # tồn hiện tại, dạng {Product: số lượng}
        self.waiting = []       # đơn mua mới nhận một phần
        event.listen(db.session(), "before_flush", self.set_created_at)

    # ---- Đồng hồ giả: dữ liệu phải trải đều nhiều ngày, không dồn hết vào lúc chạy lệnh ----

    def set_created_at(self, session, *_):
        for item in session.new:
            if hasattr(item, "created_at") and item.created_at is None:
                item.created_at = self.clock

    def go_to(self, days_ago, hour=8):
        day = (self.now - timedelta(days=days_ago)).replace(hour=hour, minute=0, second=0, microsecond=0)
        self.clock = min(day, self.now)         # không tạo dữ liệu ở tương lai

    def act_as(self, user):
        """Thao tác tiếp theo do user làm, sau thao tác trước 5 đến 20 phút."""
        self.clock = min(self.clock + timedelta(minutes=self.random.randint(5, 20)), self.now)
        login_user(user)

    # ---- Danh mục, nhà cung cấp, sản phẩm, nhân viên ----

    def add_catalog(self):
        self.staff = [User(username=name, email=f"{name}@example.com", full_name=full_name, role="staff",
                           must_change_password=True) for name, full_name in STAFF]
        for user in self.staff:
            user.set_password(secrets.token_urlsafe(24))    # không ai biết: admin đặt lại mật khẩu thì mới dùng được
        self.suppliers = [Supplier(name=name, tax_code=tax_code, phone=phone) for name, tax_code, phone in SUPPLIERS]
        name, tax_code, phone = STOPPED_SUPPLIER
        db.session.add_all([*self.staff, *self.suppliers,
                            Supplier(name=name, tax_code=tax_code, phone=phone, status="stopped")])

        self.supplier_of, self.products = {}, {}
        for category_name, supplier_number, rows in CATALOG:
            category = db.session.scalar(db.select(Category).where(Category.name == category_name))
            category = category or Category(name=category_name)
            for row in rows:
                product = self.add_product(category, row)
                self.supplier_of[product] = self.suppliers[supplier_number]
                self.quantity[product] = 0
                if product.code in NEW_PRODUCTS:
                    product.created_at = self.now - timedelta(days=12)
            if category_name == "Bánh kẹo":
                self.add_product(category, DISCONTINUED, status="discontinued")
        db.session.flush()

        self.run_down = {self.products[code]: int(self.products[code].min_stock * share)
                         for code, share in RUN_DOWN.items()}
        # Mặt hàng mới thì chưa có lúc bắt đầu kỳ, nên không cho vào các đơn sinh ngẫu nhiên
        self.regular = [p for p in self.quantity if p.code not in NEW_PRODUCTS]

    def add_product(self, category, row, **fields):
        code, name, unit, price, min_stock = row
        product = Product(code=code, name=name, unit=unit, price=price, min_stock=min_stock, category=category, **fields)
        db.session.add(product)
        self.products[code] = product
        return product

    # ---- Đơn và phiếu ----

    def approve(self, services, item):
        db.session.flush()
        self.act_as(self.admin)
        services.approve(item)
        item.approved_at = self.clock           # services ghi giờ hiện tại, ở đây cần giờ của đồng hồ giả
        db.session.flush()
        return item

    def approve_document(self, document):
        self.approve(document_services, document)
        sign = -1 if document.type == "export" else 1
        for line in document.lines:
            self.quantity[line.product] += sign * line.quantity

    def purchase(self, supplier, quantities, note=None):
        """quantities: {Product: số lượng}. Giá nhập bằng 70% giá bán."""
        self.act_as(self.random.choice(self.staff))
        lines = {p.id: (quantity, p.price * 7 // 10) for p, quantity in quantities.items()}
        return order_services.create_order("purchase", {"supplier_id": supplier.id, "note": note, "lines": lines})

    def receive(self, order, share=1.0):
        """Lập phiếu nhập cho phần còn thiếu của đơn, share=0.5 là chỉ giao một nửa. Chưa duyệt."""
        db.session.flush()
        self.act_as(self.random.choice(self.staff))
        remaining = document_services.remaining_quantities(order)
        lines = {line.product_id: (ceil(remaining[line.product_id] * share), line.unit_price)
                 for line in order.lines if remaining[line.product_id]}
        return document_services.create_import(order.id, {"supplier_id": order.supplier_id, "note": None, "lines": lines})

    def sell(self, quantities, note=None):
        self.act_as(self.random.choice(self.staff))
        name, phone, address = self.random.choice(RECIPIENTS)
        lines = {p.id: (quantity, p.price) for p, quantity in quantities.items()}
        return order_services.create_order("sales", {
            "recipient_name": name, "recipient_phone": phone, "shipping_address": address, "note": note, "lines": lines,
        })

    def ship(self, order):
        """Lập phiếu xuất cho đơn bán đã duyệt. Chưa duyệt phiếu."""
        db.session.flush()
        self.act_as(self.random.choice(self.staff))
        return document_services.create_export(order.id, {"note": None})

    def sell_and_ship(self, quantities):
        order = self.approve(order_services, self.sell(quantities))
        self.approve_document(self.ship(order))

    def adjust(self, product, quantity, reason):
        """BR-27: chỉ admin lập phiếu điều chỉnh."""
        self.act_as(self.admin)
        return document_services.create_adjustment({"note": None, "lines": {product.id: (quantity, reason)}})

    # ---- Từng ngày ----

    def restock(self, products, times):
        """Đặt và nhận hàng cho products, mỗi nhà cung cấp một đơn."""
        for supplier in self.suppliers:
            quantities = {p: p.min_stock * times for p in products if self.supplier_of[p] is supplier}
            if quantities:
                order = self.approve(order_services, self.purchase(supplier, quantities))
                partial = times < 4 and self.random.random() < 0.3
                self.approve_document(self.receive(order, 0.6 if partial else 1))
                if partial:
                    self.waiting.append(order)

    def run_day(self, days_ago):
        self.go_to(days_ago)
        for order in self.waiting:
            self.approve_document(self.receive(order))
        self.waiting = []

        running_down = days_ago < RUN_DOWN_DAYS
        products = [p for p in self.regular if not (running_down and p in self.run_down)]
        low = [p for p in products if self.quantity[p] < p.min_stock * 1.5]
        if low:
            self.restock(low, times=3)

        sunday = self.clock.weekday() == 6
        for _ in range(1 if sunday else self.random.randint(2, 4)):
            chosen = self.random.sample(products, self.random.randint(1, 4))
            self.sell_and_ship({p: self.random.randint(1, max(2, p.min_stock // 3)) for p in chosen})
        if running_down:
            # Chia đều phần còn phải bán cho những ngày còn lại, ngày cuối thì vừa chạm mức đã định
            quantities = {p: ceil((self.quantity[p] - target) / (days_ago + 1))
                          for p, target in self.run_down.items() if self.quantity[p] > target}
            if quantities:
                self.sell_and_ship(quantities)
        if days_ago % 6 == 3:
            product = self.random.choice(products)
            self.approve_document(self.adjust(product, -self.random.randint(1, 3), self.random.choice(LOSSES)))
        if days_ago % 15 == 7:
            self.approve_document(self.adjust(self.random.choice(products), 2, "Đếm lại thấy thừa"))
        if days_ago % 12 == 5:
            order = self.sell({self.random.choice(products): 2}, note="Khách đổi ý")
            db.session.flush()
            self.act_as(self.admin)
            order_services.cancel(order)

    def add_unfinished_work(self):
        """Việc còn dang dở lúc này: đủ các trạng thái chờ duyệt, đã duyệt, nhận một phần."""
        drinks, food, household = self.suppliers
        water, tea, rice = (self.products[code] for code in ("MAU-DU01", "MAU-DU03", "MAU-TP01"))
        soap, powder, oil = (self.products[code] for code in ("MAU-HP01", "MAU-HP02", "MAU-TP03"))

        self.purchase(household, {soap: 120, powder: 40}, note="Đặt gấp, sắp hết hàng")
        self.approve(order_services, self.purchase(food, {rice: 100}))
        partly_received = self.approve(order_services, self.purchase(drinks, {water: 200, tea: 100}))
        self.approve_document(self.receive(partly_received, 0.5))
        self.receive(partly_received)                                           # phiếu nhập chờ duyệt

        self.sell({water: 12, oil: 2})
        self.sell({tea: 24}, note="Giao buổi sáng")
        self.approve(order_services, self.sell({oil: 5}))
        self.ship(self.approve(order_services, self.sell({water: 24, tea: 6})))  # phiếu xuất chờ duyệt
        self.adjust(water, -2, "Chai bị móp")                                   # phiếu điều chỉnh chờ duyệt
        db.session.flush()

    def build(self):
        self.add_catalog()
        self.go_to(DAYS)
        self.restock(self.regular, times=4)
        for days_ago in range(DAYS - 1, -1, -1):
            if days_ago == 11:
                self.go_to(days_ago)
                self.restock([p for p in self.quantity if p.code in NEW_PRODUCTS and p.code != NEVER_RECEIVED], times=4)
            self.run_day(days_ago)
        self.add_unfinished_work()


def check_ready():
    """Trả về admin sẽ đứng tên người duyệt. Chưa đủ điều kiện, hoặc đã có dữ liệu mẫu, thì báo lỗi."""
    codes = [row[0] for _, _, rows in CATALOG for row in rows] + [DISCONTINUED[0]]
    tax_codes = [row[1] for row in [*SUPPLIERS, STOPPED_SUPPLIER]]
    taken = [
        db.select(Product.id).where(Product.code.in_(codes)),
        db.select(Supplier.id).where(Supplier.tax_code.in_(tax_codes)),
        db.select(User.id).where(User.username.in_([name for name, _ in STAFF])),
    ]
    if any(db.session.scalar(stmt.limit(1)) for stmt in taken):
        raise click.ClickException("Database này đã có dữ liệu mẫu rồi.")
    if not db.session.scalar(db.select(Warehouse.id).limit(1)):
        raise click.ClickException("Chưa có kho. Hãy chạy flask db upgrade trước.")
    admin = db.session.scalar(
        db.select(User).where(User.role == "admin", User.is_active_account.is_(True)).order_by(User.id).limit(1)
    )
    if admin is None:
        raise click.ClickException("Chưa có admin. Hãy chạy flask auth create-admin trước.")
    return admin


@click.command("seed-demo")
@click.option("--yes", is_flag=True, help="Không hỏi lại.")
@with_appcontext
def seed_demo(yes):
    """Thêm dữ liệu mẫu cho 45 ngày gần nhất (chỉ dùng khi phát triển)."""
    # Các hàm trong services.py cần current_user, nên phải có request giả để đăng nhập
    with current_app.test_request_context():
        admin = check_ready()
        if not yes:
            click.confirm(
                f"Thêm dữ liệu mẫu vào database '{db.engine.url.database}'? Dữ liệu đang có được giữ nguyên, "
                "nhưng sau này không có lệnh xóa riêng dữ liệu mẫu.", abort=True,
            )
        demo = DemoData(admin)
        demo.build()
        db.session.commit()
        click.echo(f"Đã thêm dữ liệu mẫu: {len(demo.products)} sản phẩm, đơn và phiếu trong {DAYS} ngày.")
