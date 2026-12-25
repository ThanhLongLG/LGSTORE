"""Định dạng số liệu để hiện trên giao diện."""


def format_money(amount):
    """Decimal("25000.00") -> "25.000 đ". Trong template: {{ product.price|money }}"""
    text = f"{amount:,.0f}"
    text = text.replace(",",".")
    return text + " đ"
