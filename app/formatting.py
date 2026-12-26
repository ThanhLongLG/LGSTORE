"""Đổi số tiền giữa dạng lưu trong database và dạng người dùng nhìn thấy."""
import re
from decimal import Decimal

# "25000" hoặc "25.000". Không nhận "25.50": dễ nhầm giữa 25,5 đồng và 2550 đồng
MONEY_RE = re.compile(r"[0-9]+|[0-9]{1,3}(\.[0-9]{3})+")


def format_money(amount):
    """Decimal("25000.00") -> "25.000 đ". Trong template: {{ product.price|money }}"""
    text = f"{amount:,.0f}"
    text = text.replace(",",".")
    return text + " đ"


def parse_money(text):
    """Ngược với format_money: "25.000" -> Decimal("25000"). Sai định dạng thì trả về None."""
    if not MONEY_RE.fullmatch(text):
        return None
    text = text.replace('.','')
    return Decimal(text)
