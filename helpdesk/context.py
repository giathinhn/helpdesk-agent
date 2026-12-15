"""Chỉ ghi nhớ định danh trong tab hiện tại. Mỗi lần hỏi đều tra lại dữ liệu."""

import re
from typing import Literal

from pydantic import BaseModel

from .schema import Intent, OrderId, OrderStatus, Phone, Sku, classify, has_phone_input, plain_text

Summary = Literal["order_count", "order_list"]


class Context(BaseModel, extra="forbid"):
    pending: Summary | None = None
    last_summary: Summary | None = None
    status: OrderStatus | None = None
    phone: Phone | None = None
    order_id: OrderId | None = None
    sku: Sku | None = None


def phone_reply(question: str) -> bool:
    """Chấp nhận cả câu đầy đủ nhưng không nối một yêu cầu mới."""
    text = plain_text(question)
    if not has_phone_input(text):
        return False
    words = set(re.findall("[a-z]+", text))
    return words <= set(("day so dien thoai sdt phone cua minh toi em la dat hang da nhe a nha gui "
                         "ban shop co hoac va nay dung de lien he xin chinh do ne anh chi").split())


def resolve(question: str, memory: Context, chat) -> tuple[str, Intent]:
    text = plain_text(question).strip(" .?!")
    explicit = re.search(r"\b[a-z]{2}\d+\b", text) or has_phone_input(text)
    if not explicit:
        this_order = re.search(r"\bdon (?:do|nay|vua roi|ay)\b", text)
        this_item = re.search(r"\b(?:mon|san pham|mat hang) (?:do|nay|ay)\b", text)
        if memory.last_summary and memory.phone:
            if re.fullmatch(r"(?:the )?(?:con )?(?:don )?(?:dang giao|da giao|dang dong goi|da huy)(?: thi sao)?", text):
                return question, Intent(intent=memory.last_summary, phone=memory.phone)
            list_reply = re.fullmatch(r"(?:cho (?:toi|minh) )?(?:xem )?(?:danh sach|liet ke)(?: di| nhe)?", text)
            if list_reply or (this_order and not memory.order_id and re.search(r"o dau|den dau|trang thai", text)):
                if memory.status:
                    question += " " + memory.status
                return question, Intent(intent="order_list", phone=memory.phone)
        if memory.order_id and (this_order or (this_item and not memory.sku)):
            question += f" (đơn {memory.order_id})"
        elif memory.sku and (this_item or re.fullmatch(r"con (?:hang khong|bao nhieu(?: san pham)?|khong)", text)):
            question += f" (mã {memory.sku})"
        elif memory.sku and re.fullmatch(r"the con .+", text):
            question = question.split(maxsplit=2)[2].rstrip(" ?!") + " còn hàng không?"
    intent = classify(question, chat)
    # Số mới (kể cả nhập sai) luôn thay thế số cũ. Không gửi số đã nhớ lên mô hình.
    if intent.intent in ("order_count", "order_list") and not intent.phone and not re.search(r"\d", text):
        intent.phone = memory.phone
    return question, intent


def remember(memory: Context, intent: Intent, observations: list[dict],
             status: OrderStatus | None = None) -> Context:
    phone = intent.phone or memory.phone
    if any("error" in item for item in observations):
        return Context()
    if intent.intent in ("order_count", "order_list"):
        rows = observations[0].get("orders", [])
        return Context(phone=phone, last_summary=intent.intent, status=status,
                       order_id=rows[0]["order_id"] if len(rows) == 1 else None)
    orders = {item["order_id"] for item in observations if "order_id" in item}
    skus = {item["sku"] for item in observations if "sku" in item}
    sku = next(iter(skus)) if len(skus) == 1 else None
    order_id = next(iter(orders)) if len(orders) == 1 else None
    if not orders and sku and sku == memory.sku:
        order_id = memory.order_id
    elif orders and order_id != memory.order_id:
        phone = intent.phone
    return Context(phone=phone, order_id=order_id, sku=sku)
