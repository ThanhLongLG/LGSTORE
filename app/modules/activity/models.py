from app.extensions import db


class ActivityLog(db.Model):
    """Nhật ký thao tác. BR-21: chỉ thêm mới, không sửa, không xóa."""

    __tablename__ = "activity_logs"
    __table_args__ = (
        db.Index("ix_logs_user_time", "user_id", "created_at"),   # xem nhật ký theo người
        db.Index("ix_logs_target", "target_type", "target_id"),   # xem lịch sử của một đối tượng
    )

    id = db.Column(db.BigInteger, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )                                                             # người thực hiện
    action = db.Column(db.String(50), nullable=False)             # vd: change_role
    target_type = db.Column(db.String(50))                        # vd: user
    target_id = db.Column(db.Integer)
    detail = db.Column(db.Text)                                   # vd: đổi quyền staff → admin
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, server_default=db.func.now())

    user = db.relationship("User")

    def __repr__(self):
        return f"<ActivityLog {self.action} by user {self.user_id}>"
