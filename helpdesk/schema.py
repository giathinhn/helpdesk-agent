"""Phân loại câu hỏi và kiểm tra dữ liệu trích xuất từ câu khách gửi."""

import json
import re
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, StringConstraints


def normalize_phone(value: str) -> str:
    if not isinstance(value, str):
        raise ValueError("Số điện thoại phải là chuỗi")
    value = re.sub(r"[\s.-]", "", value)
    return re.sub(r"^\+84", "0", value)


OrderId = Annotated[
    str, StringConstraints(strip_whitespace=True, to_upper=True, pattern=r"^[Mm]{2}[0-9]{4}$")
]
Phone = Annotated[
    str, StringConstraints(pattern=r"^0[0-9]{9}$"), BeforeValidator(normalize_phone)
]


class Intent(BaseModel, extra="forbid"):
    intent: Literal["order_status", "stock", "change_address", "cancel_order", "return_exchange", "other"]
    order_id: OrderId | None = None
    phone: Phone | None = None


def classify(question: str, chat) -> Intent:
    prompt = (
        "Phân loại yêu cầu khách hàng. Chỉ xuất một đối tượng JSON đúng schema sau. "
        "Nếu hỏi cả về đơn hàng và tồn kho, ý định chính là order_status. "
        "Mã đơn dạng MM và 4 chữ số. Số điện thoại gồm 10 chữ số bắt đầu bằng 0. "
        "Nếu khách không cung cấp trường nào thì để null, không suy đoán. "
        + json.dumps(Intent.model_json_schema(), ensure_ascii=False)
    )
    reply = chat([
        {"role": "system", "content": prompt},
        {"role": "user", "content": question},
    ])
    return Intent.model_validate_json(reply["content"])
