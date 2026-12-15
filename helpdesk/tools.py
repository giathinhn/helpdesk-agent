"""Các tool chỉ đọc dữ liệu giả của Helpdesk Agent."""

import json
import re
from pathlib import Path

from pydantic import BaseModel, model_validator

from .schema import OrderId, OrderStatus, Phone, Sku, plain_text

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
    sku: Sku


def product_terms(text: str) -> str:
    """Bỏ cụm từ hỏi tồn kho, giữ đặc điểm sản phẩm như màu và kích thước."""
    text = re.sub(r"\b(?:cua hang|san pham|mat hang|tim giup|kiem tra|ton kho|bao nhieu|"
                  r"con hang|co hang|het hang|co san|hien tai|mua lai|trong kho|tra kho|"
                  r"shop|minh|toi|ban|cho|xin|hoi|giup|muon|con|khong|may|cay|"
                  r"cuon|cai|co|hang|kho|chua|nhe|nao|a|vay|nha|nay|ma)\b",
                  " ", plain_text(text))
    return " ".join(re.findall(r"[a-z0-9]+", text))


def check_stock(sku: str | None = None, *, product: str | None = None) -> dict:
    """Tra số lượng hàng hiện có theo mã sản phẩm (SKU) gồm hai chữ cái và hai chữ số."""
    inventory = json.loads((DATA / "inventory.json").read_text(encoding="utf-8"))
    if product is not None:
        terms = product_terms(product)
        if not terms:
            return {"error": "Bạn cho mình xin tên hoặc mã sản phẩm để tra kho nhé."}
        matches = [code for code, row in inventory.items()
                   if f" {terms} " in f' {product_terms(row["product"])} ']
        if not matches:
            return {"error": "Mình chưa tìm thấy tên sản phẩm này. Bạn gửi mã sản phẩm để mình kiểm tra nhé."}
        if len(matches) > 1:
            options = ", ".join(f'{inventory[code]["product"]} ({code})' for code in matches)
            return {"error": f"Có nhiều sản phẩm phù hợp. Bạn muốn tra mã nào trong các sản phẩm sau? {options}"}
        sku = matches[0]
    query = StockQuery(sku=sku)
    if query.sku not in inventory:
        return {"error": "Không tìm thấy sản phẩm. Vui lòng kiểm tra lại mã SKU."}
    return {"sku": query.sku, **inventory[query.sku]}
