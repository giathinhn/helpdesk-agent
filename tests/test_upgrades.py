import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from helpdesk import offline
from helpdesk.agent import run


def ask(text, **kwargs):
    return run(text, chat=offline.chat, **kwargs)


class VerificationTests(unittest.TestCase):
    def test_find_product_without_sku(self):
        for text, code in [("Bút gel xanh còn hàng không?", "BG02"), ("So tay con khong?", "ST01"),
                           ("Thẻ đánh dấu sách còn hàng không?", "BM03")]:
            result = ask(text)
            self.assertIn(code, result.answer)
            self.assertEqual(result.context.sku, code)
            self.assertEqual(result.steps, 2)
        self.assertNotIn("BG02", ask("Bút gel tím còn hàng không?").answer)
        self.assertIn("tên hoặc mã", ask("Còn hàng không?").answer)

    def test_ambiguous_name_needs_clarification(self):
        with TemporaryDirectory() as folder, patch("helpdesk.tools.DATA", Path(folder)):
            items = {"BG02": {"product": "Bút gel xanh", "available": 8},
                     "BG03": {"product": "Bút gel tím", "available": 6}}
            (Path(folder) / "inventory.json").write_text(json.dumps(items), encoding="utf-8")
            answer = ask("Bút gel còn hàng không?").answer
            self.assertIn("BG02", answer)
            self.assertIn("BG03", answer)
            self.assertNotIn("8 sản phẩm", answer)

    def test_stock_answer_is_from_tool_even_if_model_disagrees(self):
        chat = Mock(side_effect=[
            {"content": '{"intent":"stock"}'}, offline.propose("check_stock", sku="BG02"),
            {"content": "Đã hết hàng."},
        ])
        result = run("BG02 còn không?", chat=chat)
        self.assertIn("8 sản phẩm", result.answer)
        self.assertNotIn("hết hàng", result.answer)

    def test_incomplete_order_to_stock_lookup(self):
        replies = [{"content": '{"intent":"stock"}'}, offline.propose("track_order", order_id="MM1002"),
                   {"content": "Còn 5 món."}]
        result = run("Món trong đơn MM1002 còn hàng không?", chat=Mock(side_effect=replies))
        self.assertIn("check_stock", result.trace[1])
        self.assertEqual(result.steps, 3)
        self.assertIn("hết hàng", result.answer)
        self.assertNotIn("Còn 5", result.answer)
        no_call = Mock(side_effect=[replies[0], replies[-1]])
        self.assertEqual(run("Đơn MM1002 còn hàng không?", chat=no_call).stop_reason, "unverified")

    def test_missing_model_phone_cannot_skip_check(self):
        chat = Mock(side_effect=[
            {"content": '{"intent":"order_status","phone":null}'},
            offline.propose("track_order", order_id="MM1001"), {"content": "Đơn đã giao."},
        ])
        result = run("Tra đơn MM1001, số 0900000002", chat=chat)
        self.assertIn("Không tìm thấy", result.answer)
        self.assertNotIn("Đã giao", result.answer)

    def test_delivery_time_quantity_and_return(self):
        eta = ask("Đơn MM1001 còn bao lâu nữa thì giao?")
        self.assertEqual(len(eta.trace), 1)
        self.assertIn("chưa có thời gian", eta.answer)
        self.assertNotIn("12 sản phẩm", eta.answer)
        self.assertIn("× 2", ask("Trong đơn MM1001 tôi đã mua bao nhiêu cuốn sổ?").answer)
        for text in ["Tôi muốn trả lại bút gel BG02", "Tôi muốn trả lại đơn MM1001"]:
            result = ask(text)
            self.assertIn("nhân viên", result.answer)
            self.assertEqual(result.trace, [])


class FilterTests(unittest.TestCase):
    def test_grouped_phone_overrides_previous_customer(self):
        first = ask("Số 0900000001 có mấy đơn?")
        result = ask("Liệt kê các đơn của 09 00 00 00 02", context=first.context)
        self.assertIn("MM1002", result.answer)
        self.assertNotIn("MM1001", result.answer)
        start = ask("Liệt kê các đơn")
        self.assertIn("MM1002", ask("09 00 00 00 02", context=start.context).answer)
        self.assertFalse(ask("Tra MM1001 với 09 00 00 00 01, 09 00 00 00 02").trace)

    def test_change_filter_and_drill_down(self):
        first = ask("Số 0900000001 có mấy đơn đã giao?")
        shipping = ask("Còn đang giao thì sao?", context=first.context)
        self.assertIn("1 đơn hàng đang giao", shipping.answer)
        orders = ask("Cho tôi xem danh sách", context=shipping.context)
        self.assertIn("MM1001 · Đang giao", orders.answer)
        self.assertIn("12 sản phẩm", ask("Món đó còn hàng không?", context=orders.context).answer)
        self.assertIn("MM1001 · Đang giao", ask("Đơn đó đang ở đâu?", context=shipping.context).answer)
        self.assertNotIn("MM1001", ask("Cho tôi xem danh sách", context=first.context).answer)

    def test_change_product_instead_of_reusing_old_sku(self):
        first = ask("Bút gel xanh còn hàng không?")
        self.assertIn("ST01", ask("Thế còn sổ tay?", context=first.context).answer)
        self.assertIn("ST01", ask("Còn bao nhiêu sản phẩm sổ tay?", context=first.context).answer)
        self.assertEqual(ask("Đơn MM1001 vận chuyển đến đâu?").intent.intent, "order_status")

    def test_several_orders_and_several_skus(self):
        orders = ask("Kiểm tra trạng thái hai đơn mm1001 và MM1002 giúp mình.")
        self.assertIn("MM1001 · Đang giao", orders.answer)
        self.assertIn("MM1002 · Đã giao", orders.answer)
        self.assertIsNone(orders.context.order_id)
        self.assertIsNone(orders.context.sku)
        items = ask("ST01 và BG02 và st01 còn bao nhiêu?")
        self.assertEqual(len(items.trace), 2)
        self.assertIn("12 sản phẩm", items.answer)
        self.assertIn("8 sản phẩm", items.answer)
        self.assertIn("ZZ99 · Không tìm thấy", ask("Tra kho ST01, ZZ99").answer)
        self.assertEqual(ask("Tra kho ST01, BG02", budget=2).stop_reason, "budget")

    def test_phone_check_on_multiple_orders(self):
        result = ask("Tra MM1001, MM1002 với số 0900000001")
        self.assertIn("Đang giao", result.answer)
        self.assertNotIn("Đã giao", result.answer)
        self.assertIn("MM1002 · Không tìm thấy", result.answer)
        self.assertFalse(ask("Tra MM1001, SĐT 0900000001 và 0900000002").trace)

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
