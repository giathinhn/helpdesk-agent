"""Các tool chỉ đọc dữ liệu giả của Helpdesk Agent."""

import json
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, StringConstraints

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


class StockQuery(BaseModel, extra="forbid"):
    sku: Annotated[
        str, StringConstraints(strip_whitespace=True, to_upper=True, pattern=r"^[a-zA-Z]{2}[0-9]{2}$")
    ]


def check_stock(sku: str) -> dict:
    """Tra số lượng hàng hiện có theo mã sản phẩm (SKU) gồm hai chữ cái và hai chữ số."""
    query = StockQuery(sku=sku)
    inventory = json.loads((DATA / "inventory.json").read_text(encoding="utf-8"))
    if query.sku not in inventory:
        return {"error": "Không tìm thấy sản phẩm. Vui lòng kiểm tra lại mã SKU."}
    return {"sku": query.sku, **inventory[query.sku]}
