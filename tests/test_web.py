import json
import unittest
from http.client import HTTPConnection
from threading import Thread
from unittest.mock import patch

from helpdesk import fitai
from helpdesk.web import ASSETS, Handler, Server


class WebTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        logger = patch.object(Handler, "log_message")
        logger.start()
        cls.addClassCleanup(logger.stop)
        cls.server = Server(0, offline=True)
        thread = Thread(target=cls.server.serve_forever, daemon=True)
        thread.start()
        cls.addClassCleanup(cls.server.server_close)
        cls.addClassCleanup(cls.server.shutdown)

    def request(self, path, obj=None, *, binary=False, **headers):
        conn = HTTPConnection(*self.server.server_address, timeout=5)
        self.addCleanup(conn.close)
        if obj is None:
            conn.request("GET", path, headers=headers)
        else:
            headers.setdefault("Content-Type", "application/json")
            conn.request("POST", path, json.dumps(obj), headers)
        r = conn.getresponse()
        body = r.read()
        return r.status, body if binary else body.decode()

    def chat(self, **changes):
        params = dict(question="Món trong đơn MM1002 còn không?", budget=8, mode="offline")
        status, text = self.request("/api/chat", {**params, **changes})
        self.assertEqual(status, 200)
        return [json.loads(line) for line in text.splitlines()]

    def test_local_data_only(self):
        status, text = self.request("/api/data")
        self.assertEqual(status, 200)
        data = json.loads(text)
        self.assertEqual(data["orders"]["MM1002"]["sku"], "BM03")
        self.assertEqual(data["inventory"]["BM03"]["available"], 0)
        self.assertEqual(data["mode"], "offline")
        for path in ("/.env", "/../.env", "/helpdesk/fitai.py", "/.git/config"):
            self.assertEqual(self.request(path)[0], 404)

    def test_assets_are_served(self):
        for path, (_, mime) in ASSETS.items():
            with self.subTest(path=path):
                code, body = self.request(path, binary=True)
                self.assertEqual(code, 200)
                self.assertTrue(body.strip())
                if mime == "image/png":
                    self.assertTrue(body.startswith(b"\x89PNG\r\n\x1a\n"))

    def test_home_page_brand_and_illustration(self):
        code, page = self.request("/")
        self.assertEqual(code, 200)
        self.assertIn("<title>Helpdesk Agent</title>", page)
        self.assertIn('src="/assistant.png"', page)
        self.assertIn('href="/logo.svg"', page)

    @patch.object(fitai, "client")
    @patch.object(fitai, "chat")
    def test_fitai_mode_and_api_errors(self, chat, client):
        with patch.object(self.server, "offline", False):
            client.return_value.api_key = "test-only-secret"
            status, text = self.request("/api/data")
            self.assertEqual(status, 200)
            self.assertNotIn("test-only-secret", text)
            self.assertEqual(json.loads(text)["mode"], "fitai")
            chat.side_effect = RuntimeError("FIT-AI trả về HTTP 429.")
            events = self.chat(mode="fitai")
            self.assertEqual(events, [{"type": "error", "error": "FIT-AI trả về HTTP 429."}])

    def test_events_and_budget(self):
        events = self.chat()
        self.assertEqual((events[-1]["api_calls"], events[-1]["total_tokens"]), (0, 0))
        self.assertEqual([e["type"] for e in events], ["intent", "tool", "tool", "done"])
        self.assertEqual(events[1]["result"]["sku"], events[2]["args"]["sku"])
        self.assertEqual(events[3]["stop"], "final")
        self.assertEqual(self.chat(budget=1)[-1]["stop"], "budget")
        self.assertIn("error", self.chat(question="Tra đơn MM9999")[1]["result"])

    @patch.object(fitai, "chat")
    def test_usage_includes_classification_and_unknown_tokens(self, chat):
        from helpdesk.offline import propose

        replies = [
            {"content": '{"intent":"order_status"}', "total_tokens": 21},
            {**propose("track_order", order_id="MM1001"), "total_tokens": 120},
            {"content": "Đang giao.", "total_tokens": 135},
        ]
        with patch.object(self.server, "offline", False):
            chat.side_effect = replies
            result = self.chat(mode="fitai", question="Tra đơn MM1001")[-1]
            self.assertEqual((result["api_calls"], result["total_tokens"]), (3, 276))
            replies[0].pop("total_tokens")
            chat.side_effect = replies
            self.assertIsNone(self.chat(mode="fitai", question="Tra đơn MM1001")[-1]["total_tokens"])

    def test_count_clarification_is_scoped_to_current_chat(self):
        start = self.chat(question="tôi có bao nhiêu đơn hàng")
        self.assertEqual([e["type"] for e in start], ["intent", "done"])
        self.assertEqual(start[-1]["stop"], "missing_phone")
        self.assertNotIn("intent", start[-1]["answer"])
        followup = self.chat(question="0900 000 001", waiting_for_phone=True)
        self.assertEqual(followup[1]["name"], "track_order")
        self.assertEqual(followup[1]["result"], {"count": 1})
        self.assertIn("1 đơn hàng", followup[-1]["answer"])
        fresh_chat = self.chat(question="0900 000 001")
        self.assertNotIn("tool", [event["type"] for event in fresh_chat])

    def test_missing_order_prompt(self):
        event = self.chat(question="Tra đơn M0000 giúp tôi")[-1]
        self.assertIn("MM1001", event["answer"])
        self.assertNotIn("M0000", event["answer"])

    def test_tab_context_and_new_chat(self):
        first = self.chat(question="Liệt kê các đơn đã giao")[-1]
        reply = self.chat(question="Số điện thoại đặt hàng của mình là 0900000002", context=first["context"])[-1]
        self.assertIn("MM1002", reply["answer"])
        self.assertEqual(self.chat(question="Đơn đó ra sao?", context=reply["context"])[1]["result"]["sku"], "BM03")
        self.assertEqual(self.chat(question="Đơn đó ra sao?")[-1]["stop"], "missing_id")

    @patch.object(fitai, "chat")
    def test_invalid_requests_never_call_fitai(self, chat):
        good = dict(question="MM1001", budget=8, mode="offline")
        for changes in ({"question": " "}, {"budget": 0}, {"budget": True},
                        {"budget": 17}, {"mode": "x"}, {"extra": 1}):
            self.assertEqual(self.request("/api/chat", {**good, **changes})[0], 400)
        self.assertEqual(self.request("/api/chat", {**good, "mode": "fitai"})[0], 403)
        self.assertEqual(self.request("/api/chat", good, Origin="https://example.org")[0], 403)
        self.assertEqual(self.request("/api/chat", good, Host="example.org")[0], 403)
        self.assertEqual(self.request("/api/chat", good, **{"Content-Type": "text/plain"})[0], 415)
        chat.assert_not_called()
