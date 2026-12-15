import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from helpdesk import offline
from helpdesk.agent import run


def ask(text, **kwargs):
    return run(text, chat=offline.chat, **kwargs)


class FilterTests(unittest.TestCase):
    def test_keep_status_and_phone_across_turns(self):
        first = ask("Tôi có bao nhiêu đơn đã giao?")
        for text in ["Số điện thoại đặt hàng của mình là 0900000001", "Đây là số của tôi 0900 000 001"]:
            result = ask(text, context=first.context)
            self.assertIn("0 đơn hàng đã giao", result.answer)
            self.assertIn("MM1001", ask("Liệt kê các đơn đang giao", context=result.context).answer)
            self.assertEqual(ask("Số 0900000 có mấy đơn?", context=result.context).stop_reason, "missing_phone")
        self.assertIn("Đã giao", ask("Tra đơn MM1002, số 0900000002", context=first.context).answer)

    def test_last_product_and_new_order(self):
        order = ask("Đơn MM1001 giao chưa?")
        item = ask("Món đó còn hàng không?", context=order.context)
        self.assertIn("12 sản phẩm", item.answer)
        self.assertIn("Đang giao", ask("Đơn đó đang ở đâu?", context=item.context).answer)
        self.assertIn("Đã giao", ask("Đơn MM1002 thì sao?", context=order.context).answer)

    def test_list_only_the_requested_customers_orders(self):
        result = ask("Liệt kê các đơn đang giao của số 0900000001")
        self.assertEqual(result.intent.intent, "order_list")
        self.assertIn("MM1001 · Đang giao", result.answer)
        self.assertNotIn("MM1002", result.answer)
        self.assertNotIn("0900000001", result.answer)
        self.assertNotIn("MM1001", ask("Danh sách đơn đã giao của số 0900000001").answer)
        self.assertEqual(ask("Cho tôi xem các đơn hàng").stop_reason, "missing_phone")

    def test_count_only_matching_status(self):
        self.assertIn("0 đơn hàng đã giao", ask("Số 0900000001 có mấy đơn đã giao?").answer)
        self.assertIn("1 đơn hàng đang giao", ask("So 0900000001 co may don dang giao?").answer)
        self.assertIn("0 đơn hàng đã hủy", ask("Số 0900000001 có mấy đơn đã hủy?").answer)
        with TemporaryDirectory() as folder, patch("helpdesk.tools.DATA", Path(folder)):
            orders = {
                "MM1001": {"phone": "0900000001", "status": "Đã giao"},
                "MM1002": {"phone": "0900000001", "status": "Đang giao"},
                "MM1003": {"phone": "0900000002", "status": "Đã giao"},
            }
            (Path(folder) / "orders.json").write_text(json.dumps(orders), encoding="utf-8")
            self.assertIn("1 đơn hàng đã giao", ask("Số 0900000001 có mấy đơn đã giao?").answer)
            self.assertIn("2 đơn hàng", ask("Số 0900000001 có mấy đơn?").answer)

    def test_unsupported_conditions_do_not_return_total(self):
        for qualifier in ["tháng này", "đang giao hoặc đã giao", "chưa giao"]:
            result = ask(f"Số 0900000001 có mấy đơn {qualifier}?")
            self.assertEqual(result.stop_reason, "unsupported_filter")
            self.assertFalse(result.trace)
