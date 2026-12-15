"""Mô phỏng phản hồi kiểu Chat Completions để thử vòng lặp khi không có khóa."""

import json
import re

from .schema import Intent, asks_order_count, asks_order_list, asks_stock, plain_text, single_phone


def propose(name, **args):
    return {"tool_calls": [{
        "type": "function", "id": f"demo_{name}",
        "function": {"name": name, "arguments": json.dumps(args)},
    }]}


def chat(messages: list[dict], tools: list[dict] | None = None) -> dict:
    text = messages[1]["content"].lower()
    order = re.search(r"\bmm[0-9]{4}\b", text)
    sku = re.search(r"\b[a-z]{2}[0-9]{2}\b", text)
    wants_stock = bool(sku or asks_stock(text))
    normalized = plain_text(text)
    if asks_order_count(text):
        label = "order_count"
    elif asks_order_list(text):
        label = "order_list"
    elif re.search(r"\bhuy\b", normalized):
        label = "cancel_order"
    elif "dia chi" in normalized:
        label = "change_address"
    elif re.search(r"\b(?:doi|tra hang|tra lai)\b", normalized):
        label = "return_exchange"
    elif order or re.search(r"\bdon\b", normalized):
        label = "order_status"
    else:
        label = "stock" if wants_stock else "other"

    if not tools:
        intent = Intent(intent=label, order_id=order and order[0], phone=single_phone(text))
        return {"content": intent.model_dump_json()}

    if messages[-1]["role"] == "tool":
        data = json.loads(messages[-1]["content"])
        if "error" in data:
            return {"content": data["error"]}
        if "available" in data:
            if data["available"] == 0:
                return {"content": f'{data["product"]} hiện đã hết hàng.'}
            return {"content": f'{data["product"]} còn {data["available"]} sản phẩm.'}
        if wants_stock:
            return propose("check_stock", sku=data["sku"])
        return {"content": f'Đơn {data["order_id"]} có trạng thái “{data["status"]}”.'}

    if label == "order_status":
        if not order:
            return {"content": "Bạn cho mình xin mã đơn nhé."}
        return propose("track_order", order_id=order[0])
    if label == "stock":
        if not sku:
            return {"content": "Bạn cho mình xin mã sản phẩm nhé."}
        return propose("check_stock", sku=sku[0])
    return {"content": "Bạn vui lòng liên hệ nhân viên cửa hàng để được hỗ trợ."}
