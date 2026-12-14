"""Vòng lặp chọn hành động, gọi tool và gửi kết quả lại cho mô hình."""

import json
import re
from dataclasses import dataclass

from pydantic import ValidationError

from . import fitai
from .schema import Intent, classify
from .tools import OrderQuery, StockQuery, check_stock, track_order

TOOLS = {
    "track_order": (OrderQuery, track_order),
    "check_stock": (StockQuery, check_stock),
}
SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": name, "description": function.__doc__,
            "parameters": query.model_json_schema(),
        },
    }
    for name, (query, function) in TOOLS.items()
]

SYSTEM = """Bạn là nhân viên tiệm văn phòng phẩm Mực Mây. Trả lời ngắn gọn bằng tiếng Việt.
Chỉ tra đơn và tồn kho qua tool. Không tự đặt mã, số lượng, ngày giao hay thông tin khác.
Nếu thiếu mã đơn hoặc mã sản phẩm thì hỏi lại. Nếu khách hỏi tồn kho của món từng mua,
hãy tra đơn trước, rồi dùng SKU trong kết quả để tra kho. Khi có lỗi, báo lỗi cho khách.
Với yêu cầu thay đổi đơn hoặc đổi trả, hướng dẫn liên hệ nhân viên. Không hứa đã thực hiện."""


@dataclass
class Result:
    intent: Intent
    steps: int
    stop_reason: str
    answer: str
    trace: list[str]


def run(question: str, *, budget: int = 8, chat=fitai.chat) -> Result:
    if budget < 1:
        raise ValueError("Ngân sách phải có ít nhất một bước.")

    intent = classify(question, chat)
    messages = [
        {"role": "system", "content": SYSTEM + "\nPhân loại: " + intent.model_dump_json()},
        {"role": "user", "content": question},
    ]
    trace = []
    known_skus = set(re.findall(r"\b[A-Z]{2}[0-9]{2}\b", question.upper()))
    order_ids = set(re.findall(r"\bMM[0-9]{4}\b", question.upper()))
    needs_lookup = (intent.intent == "order_status" and bool(order_ids)) or (
        intent.intent == "stock" and bool(known_skus)
    )

    for step in range(1, budget + 1):
        reply = chat(messages, SCHEMAS)
        calls = reply.get("tool_calls") or []
        if not calls:
            answer = (reply.get("content") or "").strip()
            if needs_lookup and not trace:
                return Result(intent, step, "unverified", "Chưa tra được dữ liệu để xác nhận.", trace)
            if not answer:
                return Result(intent, step, "empty_reply", "Chưa nhận được câu trả lời.", trace)
            return Result(intent, step, "final", answer, trace)

        messages.append({"role": "assistant", "content": None, "tool_calls": calls})
        for call in calls:
            function = call["function"]
            name = function["name"]
            if name not in TOOLS:
                return Result(intent, step, "invalid_tool", "Tool này không được hỗ trợ.", trace)
            query, execute = TOOLS[name]
            try:
                args = query.model_validate_json(function["arguments"]).model_dump(exclude_none=True)
            except ValidationError:
                return Result(intent, step, "invalid_args", "Thông tin tra cứu không hợp lệ.", trace)

            # Chỉ dùng mã khách gửi hoặc mã sản phẩm vừa nhận từ đơn hàng.
            if name == "track_order":
                if args["order_id"] != intent.order_id or intent.order_id not in order_ids:
                    return Result(intent, step, "missing_id", "Bạn kiểm tra lại mã đơn giúp mình nhé.", trace)
                args["phone"] = intent.phone
            elif args["sku"] not in known_skus:
                return Result(intent, step, "missing_sku", "Bạn cho mình xin mã sản phẩm nhé.", trace)

            observation = execute(**args)
            if "sku" in observation:
                known_skus.add(observation["sku"])
            content = json.dumps(observation, ensure_ascii=False)
            trace.append(f"Bước {step} · {name}({json.dumps(args, ensure_ascii=False)}) → {content}")
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": content})

    return Result(intent, budget, "budget", "Đã hết ngân sách bước. Cần nhân viên kiểm tra tiếp.", trace)
