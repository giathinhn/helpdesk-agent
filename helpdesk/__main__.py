import argparse
from pathlib import Path

from pydantic import ValidationError

from . import fitai, offline
from .agent import run

SAMPLES = [
    "Đơn MM1001 của mình, số điện thoại 0900 000 001, giao đến đâu rồi?",
    "Shop còn bao nhiêu bút gel xanh mã BG02?",
    "Mình muốn mua lại sản phẩm trong đơn MM1002. Đó là sản phẩm gì và còn hàng không?",
]


def main():
    parser = argparse.ArgumentParser(description="Helpdesk Agent của tiệm Mực Mây")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("question", nargs="?", help="Câu hỏi của khách")
    group.add_argument("--samples", action="store_true", help="Chạy ba câu hỏi mẫu")
    group.add_argument("--ui", action="store_true", help="Mở máy chủ giao diện web cục bộ")
    parser.add_argument("--port", type=int, default=8765, help="Cổng cho giao diện web")
    parser.add_argument("--open", action="store_true", help="Tự mở trình duyệt khi dùng --ui")
    parser.add_argument("--output", type=Path, help="Đường dẫn lưu kết quả UTF-8")
    parser.add_argument("--budget", type=int, default=8, help="Số bước tối đa sau phân loại")
    parser.add_argument("--offline", action="store_true", help="Mô phỏng bằng từ khóa, không gọi API")
    args = parser.parse_args()
    if args.ui:
        from .web import serve

        if args.output or not 1 <= args.budget <= 16 or not 1 <= args.port <= 65535:
            parser.error("Giao diện dùng 1–16 bước, cổng 1–65535 và không dùng --output.")
        try:
            serve(args.port, args.budget, args.offline, args.open)
        except OSError as exc:
            parser.error(f"Không mở được cổng {args.port}. Thử --port 8766. ({exc})")
        return
    chat = offline.chat if args.offline else fitai.chat
    lines = [f"Mô hình: {'Mô phỏng ngoại tuyến' if args.offline else fitai.MODEL}"]
    try:
        for question in SAMPLES if args.samples else [args.question]:
            result = run(question, budget=args.budget, chat=chat)
            lines.extend([
                "", f"Khách: {question}",
                f"Phân loại: {result.intent.model_dump_json()}",
                *result.trace, f"Trả lời: {result.answer}",
                f"Dừng: {result.stop_reason} · {result.steps}/{args.budget} bước",
            ])
    except ValidationError:
        parser.error("Kết quả phân loại không đúng schema.")
    except (ValueError, RuntimeError) as exc:
        parser.error(str(exc))
    output = "\n".join(lines) + "\n"
    print(output, end="")
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(output, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
