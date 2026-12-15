"""Máy chủ web chỉ chạy trên máy cá nhân, dùng lại agent của CLI."""

import json
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from time import perf_counter
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from . import fitai, offline
from .agent import run
from .context import Context
from .tools import DATA

STATIC = Path(__file__).with_name("static")
ASSETS = {
    "/": ("index.html", "text/html"),
    "/app.js": ("app.js", "text/javascript"),
    "/checks.js": ("checks.js", "text/javascript"),
    "/app.css": ("app.css", "text/css"),
    "/assistant.png": ("assistant.png", "image/png"),
    "/logo.svg": ("logo.svg", "image/svg+xml"),
}
for icon in ("delivery_truck", "check_mark_button", "package", "notebook", "pen", "bookmark"):
    ASSETS[f"/fluent/{icon}.png"] = (f"fluent/{icon}.png", "image/png")


class ChatRequest(BaseModel, extra="forbid", strict=True, str_strip_whitespace=True):
    question: str = Field(min_length=1, max_length=2000)
    mode: Literal["fitai", "offline"]
    budget: int = Field(ge=1, le=16)
    waiting_for_phone: bool = False
    context: Context | None = None


def encode(obj):
    return json.dumps(obj, ensure_ascii=False).encode("utf-8") + b"\n"


class Handler(BaseHTTPRequestHandler):
    def allowed(self):
        host = self.headers.get("Host")
        port = self.server.server_port
        origin = self.headers.get("Origin")
        return host in (f"127.0.0.1:{port}", f"localhost:{port}") and (
            origin is None or origin == f"http://{host}"
        )

    def respond(self, code, mime, body=None):
        self.send_response(code)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'; base-uri 'none'")
        if body is not None:
            self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body is not None:
            self.wfile.write(body)

    def error(self, status, message):
        self.respond(status, "application/json", encode({"error": message}))

    def do_GET(self):
        if not self.allowed():
            return self.error(403, "Chỉ cho phép truy cập cục bộ.")
        if self.path in ASSETS:
            name, mime = ASSETS[self.path]
            return self.respond(200, mime, (STATIC / name).read_bytes())
        if self.path != "/api/data":
            return self.error(404, "Không tìm thấy tài nguyên.")
        try:
            data = {
                key: json.loads((DATA / f"{key}.json").read_text(encoding="utf-8"))
                for key in ("orders", "inventory")
            }
        except (OSError, ValueError):
            return self.error(500, "Không đọc được dữ liệu. Hãy kiểm tra hai tệp JSON trong data/.")
        configured = False
        if not self.server.offline:
            try:
                fitai.client()
                configured = True
            except RuntimeError:
                pass
        self.respond(200, "application/json", encode({
            **data, "configured": configured, "model": fitai.MODEL,
            "mode": "fitai" if configured else "offline", "offlineOnly": self.server.offline,
            "budget": self.server.budget,
        }))

    def do_POST(self):
        if not self.allowed():
            return self.error(403, "Nguồn yêu cầu không hợp lệ.")
        if self.path != "/api/chat":
            return self.error(404, "Không tìm thấy tài nguyên.")
        if self.headers.get_content_type() != "application/json":
            return self.error(415, "Yêu cầu phải là JSON.")
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 16384:
                return self.error(413, "Kích thước yêu cầu không hợp lệ.")
            req = ChatRequest.model_validate_json(self.rfile.read(size))
        except ValueError:
            return self.error(400, "Kiểm tra câu hỏi (1–2.000 ký tự), chế độ và số bước (1–16).")
        if self.server.offline and req.mode != "offline":
            return self.error(403, "Máy chủ đang ở chế độ ngoại tuyến.")

        # Mỗi dòng là một sự kiện, trình duyệt có thể hiển thị ngay khi tool chạy xong.
        self.respond(200, "application/x-ndjson")

        def emit(event):
            self.wfile.write(encode(event))
            self.wfile.flush()

        start = perf_counter()
        calls = 0
        tokens = 0

        def chat(messages, tools=None):
            nonlocal calls, tokens
            if req.mode == "offline":
                return offline.chat(messages, tools)
            calls += 1
            reply = fitai.chat(messages, tools)
            usage = reply.get("total_tokens")
            tokens = tokens + usage if tokens is not None and usage is not None else None
            return reply

        try:
            result = run(
                req.question, budget=req.budget, chat=chat,
                waiting_for_phone=req.waiting_for_phone, context=req.context, on_event=emit,
            )
            emit({
                "type": "done", "answer": result.answer, "steps": result.steps,
                "context": result.context.model_dump(exclude_none=True),
                "api_calls": calls, "total_tokens": tokens,
                "stop": result.stop_reason, "ms": round(1000 * (perf_counter() - start)),
            })
        except (BrokenPipeError, ConnectionResetError):
            return
        except ValidationError:
            emit({"type": "error", "error": "Phân loại của mô hình không đúng schema. Hãy thử lại."})
        except RuntimeError as exc:
            emit({"type": "error", "error": str(exc)})
        except (ValueError, TypeError, KeyError, IndexError, OSError):
            emit({"type": "error", "error": "Không đọc được dữ liệu hoặc phản hồi của mô hình."})


class Server(ThreadingHTTPServer):
    def __init__(self, port, budget=8, offline=False):
        super().__init__(("127.0.0.1", port), Handler)
        self.budget = budget
        self.offline = offline


def serve(port, budget, offline, open_browser):
    with Server(port, budget, offline) as server:
        url = f"http://127.0.0.1:{server.server_port}/"
        print(f"Helpdesk Agent · {url}  (Ctrl+C để dừng)", flush=True)
        if open_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
