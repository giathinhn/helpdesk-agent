import unittest
from unittest.mock import patch

from helpdesk import fitai


class FitAITests(unittest.TestCase):
    @patch.dict("os.environ", {}, clear=True)
    def test_missing_key(self):
        fitai.client.cache_clear()
        with self.assertRaisesRegex(RuntimeError, "FITAI_API_KEY"):
            fitai.chat([])

    @patch("helpdesk.fitai.client")
    def test_request_modes(self, client):
        create = client.return_value.chat.completions.create
        message = create.return_value.choices[0].message
        message.model_dump.return_value = {"content": "OK"}
        messages = [{"role": "user", "content": "Tra đơn MM1001"}]
        fitai.chat(messages)
        self.assertEqual(create.call_args.kwargs["response_format"], {"type": "json_object"})
        self.assertNotIn("tools", create.call_args.kwargs)

        tools = [{"type": "function", "function": {"name": "track_order"}}]
        fitai.chat(messages, tools)
        self.assertEqual(create.call_args.kwargs["tools"], tools)
        self.assertNotIn("response_format", create.call_args.kwargs)
