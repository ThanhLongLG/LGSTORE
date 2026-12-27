from app.extensions import db


class Warehouse(db.Model):
    """GĐ1 chỉ có một kho WH-01, tạo sẵn trong migration."""

    __tablename__ = "warehouses"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    address = db.Column(db.String(255))

    def __repr__(self):
        return f"<Warehouse {self.code}>"


class Stock(db.Model):
    """Tồn của một sản phẩm trong một kho. BR-03: chỉ thay đổi khi duyệt phiếu."""

    __tablename__ = "stocks"
    __table_args__ = (
        db.CheckConstraint("quantity >= 0", name="ck_stocks_quantity"),    # BR-02
    )

    # Khóa chính gồm 2 cột: mỗi cặp sản phẩm - kho chỉ có một dòng
    product_id = db.Column(
        db.Integer, db.ForeignKey("products.id", ondelete="RESTRICT"), primary_key=True
    )
    warehouse_id = db.Column(
        db.Integer, db.ForeignKey("warehouses.id", ondelete="RESTRICT"), primary_key=True
    )
    quantity = db.Column(db.Integer, nullable=False, server_default="0")

    def __repr__(self):
        return f"<Stock product={self.product_id} warehouse={self.warehouse_id}: {self.quantity}>"
