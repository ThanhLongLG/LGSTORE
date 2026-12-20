from datetime import datetime
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from app.extensions import db, login_manager
from flask import current_app
import hashlib
import hmac

def _apply_pepper(raw_password):
    """Trộn mật khẩu với PASSWORD_PEPPER bằng HMAC-SHA256 trước khi băm."""
    key = current_app.config["PASSWORD_PEPPER"].encode()
    return hmac.new(key, raw_password.encode(), hashlib.sha256).hexdigest()

class User(UserMixin, db.Model):
    __tablename__ = "users"
    __table_args__ = (
        db.CheckConstraint("role IN ('admin', 'staff')", name="ck_users_role"),
        # BR-17: đã nghỉ việc thì tài khoản phải bị khóa
        db.CheckConstraint(
            "resigned_at IS NULL OR is_active_account = false",
            name="ck_users_resigned_locked",
        ),
    )
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)    # mã NV, vd: nv.kho01
    email = db.Column(db.String(120), unique=True, nullable=False)
    full_name = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(20))
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="staff")   # "admin" hoặc "staff"
    is_active_account = db.Column(db.Boolean, nullable=False, default=True)
    must_change_password = db.Column(
        db.Boolean, nullable=False, default=False, server_default=db.false()
    )                                                                      # BR-20
    resigned_at = db.Column(db.DateTime(timezone=True))                    # BR-17: có giá trị = đã nghỉ việc
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, server_default=db.func.now())
    
    def set_password(self, raw_password):
        self.password_hash = generate_password_hash(_apply_pepper(raw_password))

    def check_password(self, raw_password):
        return check_password_hash(self.password_hash, _apply_pepper(raw_password))
    
    @property
    def is_active(self):
        # Flask-Login gọi hàm này: tài khoản bị khóa sẽ không đăng nhập được
        return self.is_active_account

    @property
    def is_admin(self):
        return self.role == "admin"

    def __repr__(self):
        return f"<User {self.username}>"


@login_manager.user_loader
def load_user(user_id):
    # Mỗi request, Flask-Login lấy id trong cookie và gọi hàm này để biết ai đang đăng nhập
    return db.session.get(User, int(user_id))