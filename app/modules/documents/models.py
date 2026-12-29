from app.extensions import db

# Giá trị trong database -> nhãn hiện trên giao diện
TYPES = {"import": "Phiếu nhập", "export": "Phiếu xuất", "adjustment": "Phiếu điều chỉnh"}
STATUSES = {"pending": "Chờ duyệt", "approved": "Đã duyệt", "cancelled": "Đã hủy"}


class StockDocument(db.Model):
    """Phiếu nhập, xuất, điều chỉnh chung một bảng, phân biệt bằng type (UC-01)."""

    __tablename__ = "stock_documents"
    __table_args__ = (
        db.CheckConstraint("type IN ('import', 'export', 'adjustment')", name="ck_docs_type"),
        db.CheckConstraint("status IN ('pending', 'approved', 'cancelled')", name="ck_docs_status"),
        # Mỗi loại phiếu chỉ dùng những cột của riêng nó
        db.CheckConstraint(
            "type <> 'import' OR (supplier_id IS NOT NULL AND sales_order_id IS NULL)",
            name="ck_docs_import_fields",
        ),
        db.CheckConstraint(
            "type <> 'export' OR (sales_order_id IS NOT NULL AND supplier_id IS NULL"
            " AND purchase_order_id IS NULL)",
            name="ck_docs_export_fields",
        ),
        db.CheckConstraint(
            "type <> 'adjustment' OR (supplier_id IS NULL AND purchase_order_id IS NULL"
            " AND sales_order_id IS NULL)",
            name="ck_docs_adjustment_fields",
        ),
        # Chỉ phiếu đã duyệt mới có người duyệt và thời điểm duyệt
        db.CheckConstraint(
            "(status = 'approved') = (approved_by IS NOT NULL AND approved_at IS NOT NULL)",
            name="ck_docs_approved",
        ),
        db.CheckConstraint(
            "(approved_by IS NULL) = (approved_at IS NULL)", name="ck_docs_approved_pair"
        ),
        db.Index("ix_docs_type_status", "type", "status"),          # lọc danh sách phiếu
        db.Index("ix_docs_purchase_order", "purchase_order_id"),    # BR-10: tìm phiếu theo đơn
        db.Index("ix_docs_sales_order", "sales_order_id"),
        # BR-24: mỗi đơn bán chỉ có một phiếu xuất được duyệt. Phiếu đã hủy thì không tính
        db.Index(
            "uq_docs_one_approved_export", "sales_order_id", unique=True,
            postgresql_where=db.text("type = 'export' AND status = 'approved'"),
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False)
    type = db.Column(db.String(12), nullable=False)
    status = db.Column(db.String(12), nullable=False, server_default="pending")
    warehouse_id = db.Column(
        db.Integer, db.ForeignKey("warehouses.id", ondelete="RESTRICT"), nullable=False
    )
    supplier_id = db.Column(db.Integer, db.ForeignKey("suppliers.id", ondelete="RESTRICT"))
    # Database không biết đơn được trỏ tới là đơn mua hay đơn bán, nên services.py phải kiểm tra
    purchase_order_id = db.Column(db.Integer, db.ForeignKey("orders.id", ondelete="RESTRICT"))
    sales_order_id = db.Column(db.Integer, db.ForeignKey("orders.id", ondelete="RESTRICT"))
    created_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    approved_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="RESTRICT"))
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, server_default=db.func.now())
    approved_at = db.Column(db.DateTime(timezone=True))
    note = db.Column(db.Text)

    warehouse = db.relationship("Warehouse")
    supplier = db.relationship("Supplier")
    # Hai khóa ngoại cùng trỏ tới một bảng nên phải nói rõ quan hệ nào dùng cột nào
    purchase_order = db.relationship("Order", foreign_keys=[purchase_order_id])
    sales_order = db.relationship("Order", foreign_keys=[sales_order_id])
    creator = db.relationship("User", foreign_keys=[created_by])
    approver = db.relationship("User", foreign_keys=[approved_by])
    lines = db.relationship(
        "StockDocumentLine", order_by="StockDocumentLine.id",
        cascade="all, delete-orphan", passive_deletes=True,
    )

    @property
    def is_pending(self):
        return self.status == "pending"

    def editable_by(self, user):
        """BR-27: chỉ admin được sửa phiếu điều chỉnh. Phiếu nhập, xuất thì ai cũng sửa được."""
        return self.type != "adjustment" or user.is_admin

    @property
    def status_label(self):
        return STATUSES[self.status]

    @property
    def order(self):
        """Đơn hàng của phiếu, None nếu phiếu không theo đơn."""
        return self.purchase_order or self.sales_order

    @property
    def total(self):
        return sum(line.amount for line in self.lines)

    def __repr__(self):
        return f"<StockDocument {self.code}>"


class StockDocumentLine(db.Model):
    __tablename__ = "stock_document_lines"
    __table_args__ = (
        # Một sản phẩm chỉ có một dòng, nên mỗi dòng phiếu sinh đúng một dòng thẻ kho
        db.UniqueConstraint("document_id", "product_id", name="uq_doc_lines_product"),
        db.CheckConstraint("quantity <> 0", name="ck_doc_lines_quantity"),
        db.CheckConstraint("unit_price >= 0", name="ck_doc_lines_unit_price"),
    )

    id = db.Column(db.Integer, primary_key=True)
    document_id = db.Column(
        db.Integer, db.ForeignKey("stock_documents.id", ondelete="CASCADE"), nullable=False
    )
    product_id = db.Column(
        db.Integer, db.ForeignKey("products.id", ondelete="RESTRICT"), nullable=False
    )
    quantity = db.Column(db.Integer, nullable=False)    # nhập, xuất: dương. Điều chỉnh: + tăng, - giảm (BR-27)
    unit_price = db.Column(db.Numeric(12, 2))           # NFR-07. Phiếu điều chỉnh có thể để trống
    reason = db.Column(db.String(255))                  # bắt buộc với phiếu điều chỉnh (BR-27)

    product = db.relationship("Product")

    @property
    def amount(self):
        return self.quantity * (self.unit_price or 0)

    def __repr__(self):
        return f"<StockDocumentLine document={self.document_id} product={self.product_id}: {self.quantity}>"


class StockMovement(db.Model):
    """Thẻ kho (UC-01.10). BR-26: chỉ thêm mới, không sửa, không xóa."""

    __tablename__ = "stock_movements"
    __table_args__ = (
        db.CheckConstraint("type IN ('import', 'export', 'adjustment')", name="ck_movements_type"),
        db.CheckConstraint("quantity <> 0", name="ck_movements_quantity"),
        db.CheckConstraint("balance_after >= 0", name="ck_movements_balance"),      # BR-02
        db.CheckConstraint(
            "(type = 'import' AND quantity > 0) OR (type = 'export' AND quantity < 0)"
            " OR type = 'adjustment'",
            name="ck_movements_sign",
        ),
        # Lỡ duyệt một phiếu hai lần thì lần sau bị database chặn
        db.UniqueConstraint(
            "document_id", "product_id", "warehouse_id", name="uq_movements_document_product"
        ),
        db.Index("ix_movements_product_time", "product_id", "warehouse_id", "created_at"),
    )

    id = db.Column(db.BigInteger, primary_key=True)
    product_id = db.Column(
        db.Integer, db.ForeignKey("products.id", ondelete="RESTRICT"), nullable=False
    )
    warehouse_id = db.Column(
        db.Integer, db.ForeignKey("warehouses.id", ondelete="RESTRICT"), nullable=False
    )
    document_id = db.Column(
        db.Integer, db.ForeignKey("stock_documents.id", ondelete="RESTRICT"), nullable=False
    )
    type = db.Column(db.String(12), nullable=False)             # chép từ phiếu, để xem thẻ kho không cần JOIN
    quantity = db.Column(db.Integer, nullable=False)            # mang dấu: + vào kho, - ra kho
    balance_after = db.Column(db.Integer, nullable=False)       # tồn ngay sau biến động này
    created_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, server_default=db.func.now())

    product = db.relationship("Product")
    warehouse = db.relationship("Warehouse")
    document = db.relationship("StockDocument")
    creator = db.relationship("User")

    def __repr__(self):
        return f"<StockMovement product={self.product_id}: {self.quantity:+d}>"
