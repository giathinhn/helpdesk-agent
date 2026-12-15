"""Câu trả lời chỉ dùng những trường lấy được từ tool."""

import re

from .schema import plain_text


def describe(data: dict) -> str:
    if "error" in data:
        return data["error"]
    if "order_id" in data:
        return (f'Đơn {data["order_id"]} · {data["status"]}. '
                f'{data["product"]} ({data["sku"]}) × {data["quantity"]}.')
    available = data["available"]
    stock = f"còn {available} sản phẩm" if available else "hiện đã hết hàng"
    return f'{data["product"]} ({data["sku"]}) {stock}.'


def details(question: str, observations: list[dict]) -> str:
    lines = list(dict.fromkeys(describe(row) for row in observations))
    if any("order_id" in row for row in observations) and re.search(
        r"\b(?:bao lau|khi nao|may gio|ngay nao|luc nao|du kien|bao gio)\b", plain_text(question)
    ):
        lines.append("Hiện chưa có thời gian giao dự kiến cho đơn này.")
    return "\n".join(lines)
