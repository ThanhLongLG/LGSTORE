from app.extensions import db


class Product(db.Model):
    __tablename__ = "products"
    __table_args__ = (
        db.CheckConstraint("price >= 0", name="ck_products_price"),
        db.CheckConstraint("min_stock >= 0", name="ck_products_min_stock"),
        db.CheckConstraint("status IN ('active', 'discontinued')", name="ck_products_status"),
        db.Index("ix_products_category", "category_id"),   # lọc sản phẩm theo danh mục
    )

    id = db.Column(db.Integer, primary_key=True)
    category_id = db.Column(
        db.Integer, db.ForeignKey("categories.id", ondelete="RESTRICT"), nullable=False
    )                                                                           # BR-08
    code = db.Column(db.String(30), unique=True, nullable=False)                # BR-05, luôn lưu chữ hoa
    name = db.Column(db.String(150), nullable=False)
    unit = db.Column(db.String(20), nullable=False)                             # thùng, chai, hộp...
    price = db.Column(db.Numeric(12, 2), nullable=False, server_default="0")    # NFR-07
    min_stock = db.Column(db.Integer, nullable=False, server_default="0")       # báo cáo hàng sắp hết
    status = db.Column(db.String(20), nullable=False, server_default="active")  # BR-06, BR-28
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, server_default=db.func.now())

    category = db.relationship("Category")

    @property
    def is_active(self):
        return self.status == "active"

    def __repr__(self):
        return f"<Product {self.code}>"