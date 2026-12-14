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
    parser.add_argument("--output", type=Path, help="Đường dẫn lưu kết quả UTF-8")
    parser.add_argument("--budget", type=int, default=8, help="Số bước tối đa sau phân loại")
    parser.add_argument("--offline", action="store_true", help="Mô phỏng bằng từ khóa, không gọi API")
    args = parser.parse_args()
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
