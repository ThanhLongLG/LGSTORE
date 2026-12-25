"""Xóa danh mục. Sai quy tắc thì báo BusinessError. Không hàm nào commit: việc đó do route làm."""
from flask import abort

from app.errors import BusinessError
from app.extensions import db
from app.modules.activity.services import log_action
from app.modules.categories.models import Category
from app.modules.products.models import Product


def get_for_update(category_id):
    """Khóa dòng danh mục, để không ai thêm sản phẩm vào đúng lúc đang xóa (BR-08)."""
    category = db.session.get(Category, category_id, with_for_update=True)
    if category is None:
        abort(404)
    return category


def count_products(category):
    return db.session.scalar(
        db.select(db.func.count(Product.id)).where(Product.category_id == category.id)
    )


def delete(category):
    """UC-02.7, BR-08: còn sản phẩm thì không xóa được."""
    count = count_products(category)
    if count:
        raise BusinessError(f"Không thể xóa danh mục vì còn {count} sản phẩm.")

    log_action("delete_category", "category", category.id, f"Xóa danh mục {category.name}")
    db.session.delete(category)
    return f"Đã xóa danh mục {category.name}."
