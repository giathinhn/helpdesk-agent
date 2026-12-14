"""Gọi Chat Completions của FIT-AI bằng thư viện chuẩn Python."""

import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

URL = "https://api-fit.hcmus.edu.vn/v1/chat/completions"
MODEL = "Qwen-27B"


def chat(messages: list[dict], tools: list[dict] | None = None) -> dict:
    key = os.environ.get("FITAI_API_KEY")
    if not key:
        raise RuntimeError("Thiếu biến môi trường FITAI_API_KEY.")
    payload = {"model": MODEL, "messages": messages, "temperature": 0}
    if tools:
        payload["tools"] = tools
    else:
        payload["response_format"] = {"type": "json_object"}
    request = Request(
        URL, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
    )
    try:
        with urlopen(request, timeout=90) as response:
            return json.load(response)["choices"][0]["message"]
    except HTTPError as exc:
        raise RuntimeError(f"FIT-AI trả về HTTP {exc.code}.") from exc
    except (URLError, TimeoutError) as exc:
        raise RuntimeError("Không kết nối được với FIT-AI.") from exc
