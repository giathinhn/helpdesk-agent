"""Chỉ ghi nhớ định danh trong tab hiện tại. Mỗi lần hỏi đều tra lại dữ liệu."""

import re
from typing import Literal

from pydantic import BaseModel

from .schema import Intent, OrderId, OrderStatus, Phone, Sku, classify, plain_text


class Context(BaseModel, extra="forbid"):
    pending: Literal["order_count", "order_list"] | None = None
    status: OrderStatus | None = None
    phone: Phone | None = None
    order_id: OrderId | None = None
    sku: Sku | None = None


def phone_reply(question: str) -> bool:
    """Chấp nhận cả câu đầy đủ nhưng không nối một yêu cầu mới."""
    text = plain_text(question)
    if not re.search(r"\d{3}", text):
        return False
    words = set(re.findall("[a-z]+", text))
    return words <= set(("day so dien thoai sdt phone cua minh toi em la dat hang da nhe a nha gui "
                         "ban shop co hoac va nay dung de lien he xin chinh do ne anh chi").split())


def resolve(question: str, memory: Context, chat) -> tuple[str, Intent]:
    text = plain_text(question)
    explicit = re.search(r"\b(?:mm\d+|[a-z]{2}\d+)\b", text)
    if not explicit and not re.search(r"\d{3}", text):
        if memory.order_id and re.search(r"\bdon (?:do|nay|vua roi|ay)\b", text):
            question += f" (đơn {memory.order_id})"
        elif memory.sku and re.search(r"\b(?:(?:mon|san pham|mat hang) (?:do|nay|ay)|^con hang khong|^con bao nhieu san pham)\b", text):
            question += f" (mã {memory.sku})"
    intent = classify(question, chat)
    # Số mới (kể cả nhập sai) luôn thay thế số cũ. Không gửi số đã nhớ lên mô hình.
    if intent.intent in ("order_count", "order_list") and not re.search(r"\d{3}", text):
        intent.phone = memory.phone
    return question, intent


def remember(memory: Context, intent: Intent, observations: list[dict]) -> Context:
    phone = intent.phone or memory.phone
    if any("error" in item for item in observations):
        return Context()
    if intent.intent in ("order_count", "order_list"):
        rows = observations[0].get("orders", [])
        return Context(phone=phone, order_id=rows[0]["order_id"] if len(rows) == 1 else None)
    orders = {item["order_id"] for item in observations if "order_id" in item}
    skus = {item["sku"] for item in observations if "sku" in item}
    sku = next(iter(skus)) if len(skus) == 1 else None
    order_id = next(iter(orders)) if len(orders) == 1 else None
    if not orders and sku and sku == memory.sku:
        order_id = memory.order_id
    elif orders and order_id != memory.order_id:
        phone = intent.phone
    return Context(phone=phone, order_id=order_id, sku=sku)
