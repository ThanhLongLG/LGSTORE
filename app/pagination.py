"""Phân trang cho câu truy vấn trả về nhiều cột."""
from flask_sqlalchemy.pagination import Pagination

from app.extensions import db


class RowPagination(Pagination):
    """Dùng như db.paginate, nhưng giữ đủ mọi cột của từng dòng (db.paginate chỉ giữ cột đầu tiên).

    Ví dụ: RowPagination(stmt=db.select(Product, quantity), per_page=20, error_out=False)
    """

    def _query_items(self):
        stmt = self._query_args["stmt"].limit(self.per_page).offset(self._query_offset)
        return db.session.execute(stmt).all()

    def _query_count(self):
        rows = self._query_args["stmt"].order_by(None).subquery()
        return db.session.scalar(db.select(db.func.count()).select_from(rows))
