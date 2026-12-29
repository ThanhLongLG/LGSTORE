from app.extensions import db


class Order(db.Model):
    """Đơn mua và đơn bán chung một bảng, phân biệt bằng type (UC-03)."""

    __tablename__ = "orders"
    __table_args__ = (
        db.CheckConstraint("type IN ('purchase', 'sales')", name="ck_orders_type"),
        # Mỗi loại đơn chỉ nhận trạng thái của riêng nó
        db.CheckConstraint(
            "(type = 'purchase' AND status IN"
            " ('pending', 'approved', 'partially_received', 'completed', 'cancelled'))"
            " OR (type = 'sales' AND status IN ('pending', 'approved', 'shipped', 'cancelled'))",
            name="ck_orders_status",
        ),
        db.CheckConstraint(
            "type <> 'purchase' OR (supplier_id IS NOT NULL AND recipient_name IS NULL"
            " AND recipient_phone IS NULL AND shipping_address IS NULL)",
            name="ck_orders_purchase_fields",
        ),
        # BR-25: đơn bán chỉ cần tên, số điện thoại, địa chỉ của người nhận
        db.CheckConstraint(
            "type <> 'sales' OR (supplier_id IS NULL AND recipient_name IS NOT NULL"
            " AND recipient_phone IS NOT NULL AND shipping_address IS NOT NULL)",
            name="ck_orders_sales_fields",
        ),
        db.CheckConstraint(
            "(approved_by IS NULL) = (approved_at IS NULL)", name="ck_orders_approved_pair"
        ),
        # Chờ duyệt thì chưa có người duyệt, duyệt rồi thì phải có. Đơn hủy thì có hoặc không đều được
        db.CheckConstraint(
            "(status <> 'pending' OR approved_by IS NULL)"
            " AND (status IN ('pending', 'cancelled') OR approved_by IS NOT NULL)",
            name="ck_orders_approved_status",
        ),
        db.Index("ix_orders_type_status", "type", "status"),    # lọc danh sách đơn
        db.Index("ix_orders_supplier", "supplier_id"),          # BR-16: tìm đơn của nhà cung cấp
    )

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False)
    type = db.Column(db.String(10), nullable=False)
    status = db.Column(db.String(30), nullable=False, server_default="pending")
    supplier_id = db.Column(db.Integer, db.ForeignKey("suppliers.id", ondelete="RESTRICT"))
    recipient_name = db.Column(db.String(100))
    recipient_phone = db.Column(db.String(20))
    shipping_address = db.Column(db.String(255))
    created_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    approved_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="RESTRICT"))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, server_default=db.func.now())
    approved_at = db.Column(db.DateTime(timezone=True))
    note = db.Column(db.Text)

    supplier = db.relationship("Supplier")
    # Hai khóa ngoại cùng trỏ tới users nên phải nói rõ quan hệ nào dùng cột nào
    creator = db.relationship("User", foreign_keys=[created_by])
    approver = db.relationship("User", foreign_keys=[approved_by])
    # Dòng đơn không tồn tại nếu thiếu đơn: bỏ dòng khỏi order.lines là xóa dòng đó
    lines = db.relationship(
        "OrderLine", order_by="OrderLine.id", cascade="all, delete-orphan", passive_deletes=True
    )

    @property
    def is_purchase(self):
        return self.type == "purchase"

    @property
    def is_pending(self):
        return self.status == "pending"

    @property
    def can_receive(self):
        """Đơn mua đã duyệt mà chưa nhận đủ hàng thì mới lập được phiếu nhập."""
        return self.is_purchase and self.status in ("approved", "partially_received")

    @property
    def can_ship(self):
        """BR-24: đơn bán đã duyệt mà chưa xuất kho thì mới lập được phiếu xuất."""
        return not self.is_purchase and self.status == "approved"

    @property
    def total(self):
        return sum(line.amount for line in self.lines)

    def __repr__(self):
        return f"<Order {self.code}>"


class OrderLine(db.Model):
    __tablename__ = "order_lines"
    __table_args__ = (
        # Một sản phẩm chỉ có một dòng trong đơn, muốn thêm thì tăng số lượng
        db.UniqueConstraint("order_id", "product_id", name="uq_order_lines_product"),
        db.CheckConstraint("quantity > 0", name="ck_order_lines_quantity"),
        db.CheckConstraint("unit_price >= 0", name="ck_order_lines_unit_price"),
    )

    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey("orders.id", ondelete="CASCADE"), nullable=False)
    product_id = db.Column(
        db.Integer, db.ForeignKey("products.id", ondelete="RESTRICT"), nullable=False
    )
    quantity = db.Column(db.Integer, nullable=False)
    unit_price = db.Column(db.Numeric(12, 2), nullable=False)    # NFR-07: giá lúc đặt, không đổi theo sản phẩm

    product = db.relationship("Product")

    @property
    def amount(self):
        return self.quantity * self.unit_price

    def __repr__(self):
        return f"<OrderLine order={self.order_id} product={self.product_id}: {self.quantity}>"
