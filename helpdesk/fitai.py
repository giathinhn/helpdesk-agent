"""Gọi Chat Completions của FIT-AI bằng SDK OpenAI."""

import os
from functools import lru_cache
from pathlib import Path

from dotenv import dotenv_values
from openai import APIConnectionError, APIStatusError, OpenAI

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
BASE_URL = "https://api-fit.hcmus.edu.vn/v1"
MODEL = "Qwen-27B"


@lru_cache(maxsize=1)
def client() -> OpenAI:
    key = os.getenv("FITAI_API_KEY") or dotenv_values(
        ENV_FILE, encoding="utf-8-sig", interpolate=False
    ).get("FITAI_API_KEY")
    if not key or not key.strip():
        raise RuntimeError("Hãy điền FITAI_API_KEY vào tệp .env ở thư mục gốc hoặc đặt biến môi trường này.")
    return OpenAI(base_url=BASE_URL, api_key=key.strip(), timeout=90, max_retries=0)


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
