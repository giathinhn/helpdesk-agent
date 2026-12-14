import argparse

from pydantic import ValidationError

from . import fitai, offline
from .agent import run


def main():
    parser = argparse.ArgumentParser(description="Helpdesk Agent của tiệm Mực Mây")
    parser.add_argument("question", help="Câu hỏi của khách")
    parser.add_argument("--budget", type=int, default=8, help="Số bước tối đa sau phân loại")
    parser.add_argument("--offline", action="store_true", help="Mô phỏng bằng từ khóa, không gọi API")
    args = parser.parse_args()
    try:
        chat = offline.chat if args.offline else fitai.chat
        result = run(args.question, budget=args.budget, chat=chat)
    except ValidationError:
        parser.error("Kết quả phân loại không đúng schema.")
    except (ValueError, RuntimeError) as exc:
        parser.error(str(exc))
    print(f"Mô hình: {'Mô phỏng ngoại tuyến' if args.offline else fitai.MODEL}")
    print(f"Khách: {args.question}")
    print(f"Phân loại: {result.intent.model_dump_json()}")
    for line in result.trace:
        print(line)
    print(f"Trả lời: {result.answer}")
    print(f"Dừng: {result.stop_reason} · {result.steps}/{args.budget} bước")


if __name__ == "__main__":
    main()
