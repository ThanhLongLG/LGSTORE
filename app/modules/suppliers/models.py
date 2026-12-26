from app.extensions import db


class Supplier(db.Model):
    """Nhà cung cấp. Không xóa, chỉ dừng hợp tác (BR-16, BR-29)."""

    __tablename__ = "suppliers"
    __table_args__ = (
        db.CheckConstraint("status IN ('active', 'stopped')", name="ck_suppliers_status"),
    )

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    tax_code = db.Column(db.String(20), unique=True, nullable=False)    # BR-15
    phone = db.Column(db.String(20))
    email = db.Column(db.String(120))
    address = db.Column(db.String(255))
    status = db.Column(db.String(20), nullable=False, server_default="active")

    @property
    def is_active(self):
        return self.status == "active"

    def __repr__(self):
        return f"<Supplier {self.name}>"
