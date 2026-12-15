"""Phân loại câu hỏi và kiểm tra dữ liệu trích xuất từ câu khách gửi."""

import json
import re
import unicodedata
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, StringConstraints


def normalize_phone(value: str) -> str:
    if not isinstance(value, str):
        raise ValueError("Số điện thoại phải là chuỗi")
    value = re.sub(r"[\s.-]", "", value)
    return re.sub(r"^\+84", "0", value)


def plain_text(text: str) -> str:
    text = unicodedata.normalize("NFD", text.casefold().replace("đ", "d"))
    return "".join(c for c in text if not unicodedata.combining(c))


def asks_order_count(text: str) -> bool:
    return bool(re.search(
        r"\b(?:(?:bao nhieu|may|so luong|tong so|dem)(?: cai)? don\b"
        r"|(?:bao nhieu|may) (?:don )?hang da dat\b"
        r"|don(?: hang)? (?:da giao|dang giao|dang dong goi) (?:la |co )?bao nhieu\b"
        r"|dem (?:giup |cho )?(?:toi |minh )?(?:cac )?don\b"
        r"|don hang (?:cua (?:toi|minh) )?(?:la |co )?bao nhieu\s*[?!.]*$)",
        plain_text(text),
    ))


def asks_stock(question: str) -> bool:
    return bool(re.search(
        r"\b(?:ton kho|trong kho|con hang|het hang|mua lai|con khong|con san pham|"
        r"con bao nhieu|con may (?:cay|cai|cuon|san pham)|con ban|co san|co hang|tra kho)\b",
        plain_text(question),
    ))


def asks_order_list(text: str) -> bool:
    text = plain_text(text)
    if re.search(r"\bmm\d{4}\b", text):
        return False
    return bool(re.search(r"\bdon\b", text) and re.search(
        r"\b(?:liet ke|danh sach|cac don|nhung don|tat ca|lich su|don nao|don hang nao)\b",
        text,
    ) and not re.search(r"\b(?:doi|tra lai|huy giup|muon huy|dia chi|o dau|den dau|giao chua)\b", text))


OrderStatus = Literal["Đang giao", "Đã giao", "Đang đóng gói", "Đã hủy"]


def status_filters(question: str) -> list[OrderStatus]:
    text = plain_text(question)
    patterns = {
        "Đang giao": r"dang (?:duoc )?(?:giao|van chuyen)|dang tren duong",
        "Đã giao": r"da (?:duoc )?(?:giao|nhan)|giao thanh cong|giao xong",
        "Đang đóng gói": r"(?:dang )?dong goi|dang chuan bi",
        "Đã hủy": r"da (?:bi )?huy",
    }
    return [label for label, pattern in patterns.items() if re.search(rf"\b(?:{pattern})\b", text)]


def unsupported_filter(question: str) -> str | None:
    text = plain_text(question)
    if re.search(r"\b(?:hom nay|hom qua|ngay|tuan|thang|nam nay|nam truoc|gan day|quy|20\d\d)\b|\d+/\d+", text):
        return "Dữ liệu đơn hàng chưa có ngày đặt nên mình chưa thể lọc theo thời gian."
    if len(status_filters(question)) > 1 or re.search(r"\b(?:chua|khong tinh|ngoai tru|tru don|cho giao|cho xac nhan)\b", text):
        return "Bạn chọn một trạng thái để tra nhé (đang đóng gói, đang giao, đã giao hoặc đã hủy)."
    return None


def has_phone_input(text: str) -> bool:
    """Nhận cả số bị gõ sai hoặc viết cách nhóm để tránh dùng lại số cũ."""
    return bool(re.search(r"(?<!\w)(?:\+?\d[ .()-]*){3,}", text))


def single_phone(text: str) -> str | None:
    """Chỉ dùng đúng một số do khách cung cấp, kể cả khi mô hình đoán một số khác."""
    numbers = re.findall(r"(?<!\w)(?:0|\+84)(?:[ .-]?[0-9])+(?!\w)", text)
    if len(numbers) != 1:
        return None
    phone = normalize_phone(numbers[0])
    return phone if re.fullmatch(r"0[0-9]{9}", phone) else None


OrderId = Annotated[
    str, StringConstraints(strip_whitespace=True, to_upper=True, pattern=r"^[Mm]{2}[0-9]{4}$")
]
Sku = Annotated[str, StringConstraints(strip_whitespace=True, to_upper=True, pattern=r"^[a-zA-Z]{2}[0-9]{2}$")]
Phone = Annotated[
    str, StringConstraints(pattern=r"^0[0-9]{9}$"), BeforeValidator(normalize_phone)
]


class Intent(BaseModel, extra="forbid"):
    intent: Literal["order_status", "order_count", "order_list", "stock", "change_address", "cancel_order", "return_exchange", "other"]
    order_id: OrderId | None = None
    phone: Phone | None = None


def classify(question: str, chat) -> Intent:
    prompt = (
        "Phân loại yêu cầu khách hàng. Chỉ xuất một đối tượng JSON đúng schema sau. "
        "Hỏi có bao nhiêu đơn hàng là order_count, kể cả khi chưa có số điện thoại. "
        "Muốn liệt kê danh sách đơn hàng là order_list. "
        "Hỏi trạng thái một đơn là order_status. Hỏi còn bao nhiêu sản phẩm là stock. "
        "Nếu hỏi cả về đơn hàng và tồn kho, ý định chính là order_status. "
        "Mã đơn dạng MM và 4 chữ số. Số điện thoại gồm 10 chữ số bắt đầu bằng 0. "
        "Nếu khách không cung cấp trường nào thì để null, không suy đoán. "
        + json.dumps(Intent.model_json_schema(), ensure_ascii=False)
    )
    reply = chat([
        {"role": "system", "content": prompt},
        {"role": "user", "content": question},
    ])
    # Không để một mã do mô hình tự điền biến câu hỏi đếm đơn thành tra chi tiết.
    candidate = json.loads(reply["content"])
    if isinstance(candidate, dict):
        label = candidate.get("intent")
        codes = re.findall(r"\bMM[0-9]{4}\b", question.upper())
        if not codes and (label == "order_count" or asks_order_count(question)):
            return Intent(intent="order_count", phone=single_phone(question))
        if not codes and (label == "order_list" or (asks_order_list(question) and label in ("order_status", "other"))):
            return Intent(intent="order_list", phone=single_phone(question))
        if codes and label in ("order_list", "order_count", "other"):
            candidate["intent"] = "order_status"
        candidate["order_id"] = codes[0] if codes else None
        candidate["phone"] = single_phone(question)
    return Intent.model_validate(candidate)
