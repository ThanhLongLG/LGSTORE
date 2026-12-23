"""Tìm kiếm tiếng Việt không phân biệt dấu và hoa thường, dùng chung cho các trang danh sách."""
import unicodedata

from sqlalchemy import func, or_


def strip_accents(text):
    """'Đỗ Văn Đức' -> 'do van duc'"""
    # NFD tách "ứ" thành "u" + dấu móc + dấu sắc, rồi bỏ các dấu (loại Mn).
    # Riêng "đ" là một chữ cái, không tách được, nên phải thay tay.
    decomposed = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    return "".join(c for c in decomposed if unicodedata.category(c) != "Mn")


_LOWER = "àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ"
_ACCENTED = _LOWER + _LOWER.upper()
_PLAIN = strip_accents(_ACCENTED)


def matches(q, *columns):
    """Điều kiện WHERE: ít nhất một cột có chứa q."""
    keyword = strip_accents(q)
    return or_(*(
        # translate() của PostgreSQL thay từng ký tự: à -> a, Đ -> d...
        func.lower(func.translate(column, _ACCENTED, _PLAIN)).contains(keyword, autoescape=True)
        for column in columns
    ))
