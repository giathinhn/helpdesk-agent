import json
import unittest
from unittest.mock import Mock

from helpdesk import offline
from helpdesk.agent import run


def tool_call(name, **args):
    return {"tool_calls": [{
        "type": "function", "id": f"call_{name}",
        "function": {"name": name, "arguments": json.dumps(args)},
    }]}


ORDER = {"content": '{"intent":"order_status","order_id":"MM1002"}'}
TRACK = tool_call("track_order", order_id="MM1002")


class AgentTests(unittest.TestCase):
    def test_ask_for_phone_instead_of_order_id(self):
        for text in ["tôi có bao nhiêu đơn hàng", "Mình có mấy đơn?", "Đếm đơn giúp tôi", "toi co bao nhieu don"]:
            with self.subTest(text=text):
                result = run(text, chat=offline.chat)
                self.assertEqual(result.stop_reason, "missing_phone")
                self.assertIn("số điện thoại", result.answer)
                self.assertNotIn("mã đơn", result.answer)
                self.assertEqual(result.trace, [])

    def test_count_uses_supplied_number_and_never_guesses(self):
        chat = Mock(return_value={"content": '{"intent":"order_status","phone":"0900000001"}'})
        question = "Tôi có bao nhiêu đơn hàng?"
        self.assertEqual(run(question, chat=chat).stop_reason, "missing_phone")
        self.assertIn("chưa tìm thấy", run(question + " SĐT 0900 000 099", chat=chat).answer)
        events = []
        result = run("Số +84 900 000 001 có mấy đơn?", chat=offline.chat, on_event=events.append)
        self.assertEqual(result.intent.intent, "order_count")
        self.assertIn("1 đơn hàng", result.answer)
        self.assertEqual(events[1]["args"], {"phone": "0900000001"})
        self.assertEqual(events[1]["result"], {"count": 1})
        self.assertNotIn("0900000001", result.answer)

    def test_phone_followup_and_budget(self):
        chat = Mock()
        for reply in ("0900000001", "SĐT của mình là 0900 000 001", "+84 900 000 001 ạ"):
            with self.subTest(reply=reply):
                result = run(reply, chat=chat, waiting_for_phone=True)
                self.assertIn("1 đơn hàng", result.answer)
        self.assertEqual(run("0900000001", chat=chat, waiting_for_phone=True, budget=1).stop_reason, "budget")
        for bad in ("12345", "09000000010", "0900000001 0900000002"):
            self.assertEqual(run(bad, chat=chat, waiting_for_phone=True).stop_reason, "missing_phone")
        chat.assert_not_called()

    def test_followup_does_not_override_a_new_question(self):
        result = run("Bút BG02 còn bao nhiêu?", waiting_for_phone=True, chat=offline.chat)
        self.assertEqual(result.intent.intent, "stock")
        self.assertIn("8 sản phẩm", result.answer)
        self.assertEqual(run("Đơn MM1001 có bao nhiêu sản phẩm?", chat=offline.chat).intent.intent, "order_status")

    def test_live_events_match_observations(self):
        events = []
        result = run("Món trong đơn MM1002 còn không?", chat=offline.chat, on_event=events.append)
        self.assertEqual(events[0], {"type": "intent", "intent": result.intent.model_dump()})
        order, stock = events[1:]
        self.assertEqual((order["name"], order["step"]), ("track_order", 1))
        self.assertEqual(stock["args"]["sku"], order["result"]["sku"])
        self.assertEqual(stock["result"]["available"], 0)
        self.assertNotIn("phone", order["result"])

    def test_offline_order_lookup_checks_phone(self):
        result = run("Đơn MM1001, số 0900 000 002 giao chưa?", chat=offline.chat)
        self.assertIn("Không tìm thấy", result.answer)
        self.assertNotIn("Đang giao", result.answer)

    def test_ask_for_missing_code(self):
        result = run("Đơn của mình đến đâu rồi?", chat=offline.chat)
        self.assertIn("mã đơn", result.answer)
        self.assertIn("MM1001", result.answer)
        self.assertNotIn("điện thoại", result.answer)
        self.assertEqual(result.trace, [])

    def test_internal_json_is_not_a_customer_message(self):
        for prefix in (ORDER["content"], "```json\n" + ORDER["content"] + "\n```"):
            chat = Mock(side_effect=[ORDER, TRACK, {"content": prefix + "\n\nĐơn đã giao."}])
            result = run("Tra đơn MM1002", chat=chat)
            self.assertIn("MM1002 · Đã giao", result.answer)
            self.assertNotIn("{", result.answer)
            self.assertNotIn("intent", result.answer)
            self.assertNotIn(ORDER["content"], chat.call_args.args[0][0]["content"])

    def test_only_json_is_not_a_valid_answer(self):
        result = run("Tra đơn MM1002", chat=Mock(side_effect=[ORDER, TRACK, ORDER]))
        self.assertEqual(result.stop_reason, "empty_reply")
        self.assertNotIn("intent", result.answer)

    def test_order_then_inventory(self):
        chat = Mock(side_effect=[
            ORDER, TRACK, tool_call("check_stock", sku="BM03"), {"content": "Đã hết hàng."},
        ])
        result = run("Món trong đơn MM1002 còn không?", chat=chat, budget=3)
        self.assertEqual((result.steps, result.stop_reason), (3, "final"))
        messages = chat.call_args.args[0]
        observations = [m for m in messages if m["role"] == "tool"]
        self.assertEqual(observations[0]["tool_call_id"], "call_track_order")
        self.assertEqual(json.loads(observations[0]["content"])["sku"], "BM03")
        self.assertEqual(json.loads(observations[1]["content"])["available"], 0)

    def test_budget_preserves_partial_results(self):
        chat = Mock(side_effect=[ORDER, TRACK])
        result = run("Tra đơn MM1002", chat=chat, budget=1)
        self.assertEqual(result.stop_reason, "budget")
        self.assertEqual(len(result.trace), 1)
        self.assertEqual(chat.call_count, 2)  # Một lần phân loại, một bước trong vòng lặp.

    def test_third_equivalent_call_is_blocked_before_execution(self):
        repeat = tool_call("track_order", order_id="mm1002")
        repeat["tool_calls"][0]["id"] = "another_id"
        chat = Mock(side_effect=[ORDER, TRACK, TRACK, repeat])
        events = []
        result = run("Tra đơn MM1002", chat=chat, budget=8, on_event=events.append)
        self.assertEqual([e["type"] for e in events], ["intent", "tool", "tool", "blocked"])
        self.assertEqual((result.steps, result.stop_reason), (3, "repeat"))
        messages = chat.call_args.args[0]
        self.assertEqual(sum(m["role"] == "tool" for m in messages), 2)

    def test_interleaved_repetition(self):
        stock = tool_call("check_stock", sku="BM03")
        chat = Mock(side_effect=[ORDER, TRACK, stock, TRACK, stock, TRACK])
        result = run("Món trong đơn MM1002 còn không?", chat=chat)
        self.assertEqual((result.steps, result.stop_reason), (5, "repeat"))

    def test_different_skus_do_not_trigger_repetition(self):
        chat = Mock(side_effect=[
            {"content": '{"intent":"stock"}'},
            tool_call("check_stock", sku="BM03"), tool_call("check_stock", sku="ST01"),
            tool_call("check_stock", sku="BG02"), {"content": "BM03 đã hết."},
        ])
        result = run("Tra kho BM03, ST01, BG02", chat=chat)
        self.assertEqual((result.steps, result.stop_reason), (4, "final"))

    def test_invalid_budget_makes_no_api_call(self):
        chat = Mock()
        with self.assertRaises(ValueError):
            run("Tra đơn", chat=chat, budget=0)
        chat.assert_not_called()

    def test_no_claim_about_order_without_lookup(self):
        chat = Mock(side_effect=[ORDER, {"content": "Đơn đã hủy."}])
        result = run("Tra đơn MM1002", chat=chat)
        self.assertEqual(result.stop_reason, "unverified")
        self.assertNotIn("đã hủy", result.answer)

    def test_reject_unsupported_tool_or_invented_arguments(self):
        for action, reason in [
            (tool_call("delete_order"), "invalid_tool"),
            (tool_call("track_order", order_id="bad"), "invalid_args"),
            (tool_call("track_order", order_id="MM1001"), "missing_id"),
            (tool_call("check_stock", sku="ST01"), "missing_sku"),
        ]:
            with self.subTest(reason=reason):
                result = run("Tra đơn MM1002", chat=Mock(side_effect=[ORDER, action]))
                self.assertEqual(result.stop_reason, reason)
                self.assertEqual(result.trace, [])
