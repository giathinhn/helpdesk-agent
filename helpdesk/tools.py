"""Các tool chỉ đọc dữ liệu giả của Helpdesk Agent."""

import json
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, StringConstraints, model_validator

from .schema import OrderId, OrderStatus, Phone

DATA = Path(__file__).resolve().parent.parent / "data"


class OrderQuery(BaseModel, extra="forbid"):
    order_id: OrderId | None = None
    phone: Phone | None = None

    @model_validator(mode="after")
    def require_identifier(self):
        if not self.order_id and not self.phone:
            raise ValueError("Cần mã đơn hoặc số điện thoại.")
        return self


def track_order(order_id: str | None = None, phone: str | None = None, *,
                status: OrderStatus | None = None, list_orders: bool = False) -> dict:
    """Tra trạng thái theo mã đơn, đối chiếu SĐT nếu có. Chỉ có SĐT thì đếm đơn của số đó."""
    query = OrderQuery(order_id=order_id, phone=phone)
    orders = json.loads((DATA / "orders.json").read_text(encoding="utf-8"))
    if query.order_id is None:
        matches = {key: order for key, order in orders.items()
                   if order["phone"] == query.phone and (not status or order["status"] == status)}
        result = {"count": len(matches)}
        if list_orders:
            result["orders"] = [{"order_id": key, "status": order["status"]}
                                for key, order in matches.items()]
        return result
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
