"""Vòng lặp chọn hành động, gọi tool và gửi kết quả lại cho mô hình."""

import json
import re
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field

from pydantic import ValidationError

from . import fitai
from .answers import details
from .context import Context, phone_reply, remember, resolve
from .schema import Intent, asks_stock, single_phone, status_filters, unsupported_filter
from .tools import OrderQuery, StockQuery, check_stock, track_order

WINDOW = 5
REPEAT_LIMIT = 3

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

SYSTEM = """Bạn là Helpdesk Agent, trợ lý của cửa hàng văn phòng phẩm. Trả lời ngắn gọn bằng tiếng Việt.
Chỉ viết lời nhắn cho khách. Không đưa JSON, nhãn phân loại, tên tool hay nhật ký vào câu trả lời.
Chỉ tra đơn và tồn kho qua tool. Không tự đặt mã, số lượng, ngày giao hay thông tin khác.
Để tra trạng thái, cần mã đơn gồm MM và 4 chữ số, ví dụ MM1001. Số điện thoại chỉ để đối chiếu.
Nếu thiếu mã sản phẩm thì hỏi lại. Nếu khách hỏi tồn kho của món từng mua,
hãy tra đơn trước, rồi dùng SKU trong kết quả để tra kho. Khi có lỗi, báo lỗi cho khách.
Với yêu cầu thay đổi đơn hoặc đổi trả, hướng dẫn liên hệ nhân viên. Không hứa đã thực hiện."""

ASK_ORDER = "Bạn cho mình xin mã đơn gồm MM và 4 chữ số (ví dụ MM1001) để kiểm tra trạng thái nhé."
ASK_PHONE = "Bạn cho mình xin số điện thoại đặt hàng để mình đếm số đơn nhé."
RETRY_PHONE = "Bạn nhập một số điện thoại gồm 10 chữ số bắt đầu bằng 0 hoặc dùng đầu số +84 nhé."


def customer_answer(content: str) -> str:
    """Giữ phần văn bản nếu mô hình lặp lại JSON phân loại hoặc kết quả tool."""
    text = re.sub(r"```(?:json)?\s*[\[{].*?```", "", content, flags=re.I | re.S)
    text = re.sub(r'\{\s*"[^"]+"\s*:[^{}]*\}', "", text).strip()
    if "{" in text or "}" in text:
        return ""
    return text


@dataclass
class Result:
    intent: Intent
    steps: int
    stop_reason: str
    answer: str
    trace: list[str]
    context: Context = field(default_factory=Context)


def run(
    question: str, *, budget: int = 8, chat=fitai.chat,
    waiting_for_phone: bool = False,
    context: Context | None = None,
    on_event: Callable[[dict], None] | None = None,
) -> Result:
    if budget < 1:
        raise ValueError("Ngân sách phải có ít nhất một bước.")

    memory = context or Context(pending="order_count" if waiting_for_phone else None)
    continuing = memory.pending and phone_reply(question)
    if continuing:
        intent = Intent(intent=memory.pending, phone=single_phone(question))
    else:
        question, intent = resolve(question, memory, chat)
    if on_event:
        on_event({"type": "intent", "intent": intent.model_dump()})
    messages = [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": question},
    ]
    trace = []
    observations = []

    def run_tool(name, args, step):
        observation = TOOLS[name][1](**args)
        observations.append(observation)
        if on_event:
            on_event({
                "type": "tool", "step": step, "name": name,
                "args": args, "result": observation,
            })
        content = json.dumps(observation, ensure_ascii=False)
        trace.append(f"Bước {step} · {name}({json.dumps(args, ensure_ascii=False)}) → {content}")
        return observation

    summary = intent.intent in ("order_count", "order_list")
    if summary:
        problem = unsupported_filter(question)
        if problem:
            return Result(intent, 1, "unsupported_filter", problem, trace, Context(phone=intent.phone))
        filters = [memory.status] if continuing and memory.status else status_filters(question)
        if not intent.phone:
            prompt = ASK_PHONE if intent.intent == "order_count" else "Bạn cho mình xin số điện thoại đặt hàng để xem danh sách đơn nhé."
            if re.search(r"\b[0-9]{3}", question):
                prompt = RETRY_PHONE
            pending = Context(pending=intent.intent, status=filters[0] if filters else None)
            return Result(intent, 1, "missing_phone", prompt, trace, pending)

    recent_calls = deque(maxlen=WINDOW)
    skus = list(dict.fromkeys(re.findall(r"\b[A-Z]{2}[0-9]{2}\b", question.upper())))
    known_skus = set(skus)
    order_ids = list(dict.fromkeys(re.findall(r"\bMM[0-9]{4}\b", question.upper())))
    if order_ids and not intent.phone and re.search(r"(?<!\w)(?:\+84|0)[ .-]?\d{2}", question):
        return Result(intent, 1, "invalid_args", "Bạn gửi lại mã đơn kèm đúng một số điện thoại hợp lệ nhé.", trace)
    if intent.intent == "order_status" and not order_ids:
        return Result(intent, 1, "missing_id", ASK_ORDER, trace)
    if intent.intent in ("change_address", "cancel_order", "return_exchange"):
        answer = "Bạn vui lòng liên hệ nhân viên cửa hàng để được hỗ trợ. Mình chỉ có thể tra cứu thông tin."
        return Result(intent, 1, "final", answer, trace)
    needs_lookup = bool(order_ids or skus) or intent.intent in ("order_status", "stock")
    wants_stock = intent.intent == "stock" or asks_stock(question)

    # Schema phân loại chỉ có một mã. Tra từng mã khách đã nhập, theo thứ tự.
    batch = len(order_ids) + len(skus) > 1
    pending_orders = deque(order_ids if batch else [])
    pending_skus = deque(skus if batch else [])
    overview = None
    for step in range(1, budget + 1):
        if intent.intent == "stock" and not order_ids and not skus:
            if not observations:
                run_tool("check_stock", {"product": question}, step)
                continue
            answer = details(question, observations)
            return Result(intent, step, "final", answer, trace, remember(memory, intent, observations))
        if batch:
            if pending_orders:
                code = pending_orders.popleft()
                data = run_tool("track_order", {"order_id": code, "phone": intent.phone}, step)
                if not skus and wants_stock and "sku" in data and data["sku"] not in known_skus:
                    known_skus.add(data["sku"])
                    pending_skus.append(data["sku"])
            elif pending_skus:
                code = pending_skus.popleft()
                data = run_tool("check_stock", {"sku": code}, step)
            else:
                answer = details(question, observations)
                return Result(intent, step, "final", answer, trace, remember(memory, intent, observations))
            if "error" in data:
                observations[-1] = {"error": f'{code} · {data["error"]}'}
            continue

        # Việc đếm chỉ cần một lần tra và một câu trả lời trực tiếp từ kết quả.
        if summary:
            if overview is None:
                query = {"phone": intent.phone}
                if filters:
                    query["status"] = filters[0]
                if intent.intent == "order_list":
                    query["list_orders"] = True
                overview = run_tool("track_order", query, step)
                continue
            count = overview["count"]
            answer = (f"Bạn có {count} đơn hàng với số điện thoại này." if count
                      else "Mình chưa tìm thấy đơn hàng nào với số điện thoại này.")
            if filters:
                answer = f"Bạn có {count} đơn hàng {filters[0].lower()} với số điện thoại này."
            for order in overview.get("orders", []):
                answer += f'\n• {order["order_id"]} · {order["status"]}'
            next_context = remember(memory, intent, observations, filters[0] if filters else None)
            return Result(intent, step, "final", answer, trace, next_context)

        reply = chat(messages, SCHEMAS)
        calls = reply.get("tool_calls") or []
        if not calls:
            answer = customer_answer(reply.get("content") or "")
            if needs_lookup and not observations:
                return Result(intent, step, "unverified", "Chưa tra được dữ liệu để xác nhận.", trace)
            if not answer:
                return Result(intent, step, "empty_reply", "Chưa nhận được câu trả lời.", trace)
            if observations:
                # Nếu mô hình dừng ngay sau khi tra đơn, dùng bước này để tra kho.
                if wants_stock and "order_id" in observations[-1] and not any(
                    "available" in row or "error" in row for row in observations
                ):
                    run_tool("check_stock", {"sku": observations[-1]["sku"]}, step)
                    batch = True
                    continue
                answer = details(question, observations)
            return Result(intent, step, "final", answer, trace, remember(memory, intent, observations))

        messages.append({"role": "assistant", "content": None, "tool_calls": calls})
        for call in calls:
            function = call["function"]
            name = function["name"]
            if name not in TOOLS:
                return Result(intent, step, "invalid_tool", "Tool này không được hỗ trợ.", trace)
            query, _ = TOOLS[name]
            try:
                args = query.model_validate_json(function["arguments"]).model_dump(exclude_none=True)
            except ValidationError:
                return Result(intent, step, "invalid_args", "Thông tin tra cứu không hợp lệ.", trace)

            # Chỉ dùng mã khách gửi hoặc mã sản phẩm vừa nhận từ đơn hàng.
            if name == "track_order":
                if args.get("order_id") not in order_ids:
                    return Result(intent, step, "missing_id", ASK_ORDER, trace)
                args["phone"] = intent.phone
            elif args["sku"] not in known_skus:
                return Result(intent, step, "missing_sku", "Bạn cho mình xin mã sản phẩm nhé.", trace)

            # s1_04: so sánh hành động đã chuẩn hóa, bỏ qua ID của lời gọi.
            signature = (name, json.dumps(args, sort_keys=True))
            recent_calls.append(signature)
            if recent_calls.count(signature) >= REPEAT_LIMIT:
                if on_event:
                    on_event({"type": "blocked", "step": step, "name": name, "args": args})
                trace.append(f"Bước {step} · Chặn {name} lặp lại với cùng tham số.")
                return Result(
                    intent, step, "repeat",
                    "Tra cứu bị lặp. Vui lòng liên hệ nhân viên cửa hàng để kiểm tra tiếp.", trace,
                )

            observation = run_tool(name, args, step)
            if "sku" in observation:
                known_skus.add(observation["sku"])
            content = json.dumps(observation, ensure_ascii=False)
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": content})

    return Result(intent, budget, "budget", "Đã hết ngân sách bước. Cần nhân viên kiểm tra tiếp.", trace)
