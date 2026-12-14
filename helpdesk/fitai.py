"""Gọi Chat Completions của FIT-AI bằng SDK OpenAI."""

import os
from functools import lru_cache

from openai import APIConnectionError, APIStatusError, OpenAI

BASE_URL = "https://api-fit.hcmus.edu.vn/v1"
MODEL = "Qwen-27B"


@lru_cache(maxsize=1)
def client() -> OpenAI:
    key = os.environ.get("FITAI_API_KEY")
    if not key:
        raise RuntimeError("Thiếu biến môi trường FITAI_API_KEY.")
    return OpenAI(base_url=BASE_URL, api_key=key, timeout=90, max_retries=0)


def chat(messages: list[dict], tools: list[dict] | None = None) -> dict:
    options = {"tools": tools} if tools else {"response_format": {"type": "json_object"}}
    try:
        reply = client().chat.completions.create(
            model=MODEL, messages=messages, temperature=0, **options,
        )
    except APIStatusError as exc:
        raise RuntimeError(f"FIT-AI trả về HTTP {exc.status_code}.") from exc
    except APIConnectionError as exc:
        raise RuntimeError("Không kết nối được với FIT-AI.") from exc
    return reply.choices[0].message.model_dump(include={"content", "tool_calls"}, exclude_none=True)
