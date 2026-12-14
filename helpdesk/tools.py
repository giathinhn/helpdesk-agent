"""Các tool chỉ đọc dữ liệu giả của Mực Mây."""

import json
from pathlib import Path

from pydantic import BaseModel

from .schema import OrderId, Phone

DATA = Path(__file__).resolve().parent.parent / "data"


class OrderQuery(BaseModel, extra="forbid"):
    order_id: OrderId
    phone: Phone | None = None


def track_order(order_id: str, phone: str | None = None) -> dict:
    """Tra trạng thái và sản phẩm theo mã đơn. Kiểm tra cả SĐT nếu khách cung cấp."""
    query = OrderQuery(order_id=order_id, phone=phone)
    orders = json.loads((DATA / "orders.json").read_text(encoding="utf-8"))
    order = orders.get(query.order_id)
    if not order or (query.phone and query.phone != order["phone"]):
        return {"error": "Không tìm thấy đơn phù hợp. Vui lòng kiểm tra mã đơn và số điện thoại."}
    return {"order_id": query.order_id, **{k: v for k, v in order.items() if k != "phone"}}
