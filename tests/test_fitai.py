import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from helpdesk import fitai


class FitAITests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.env_file = Path(directory.name) / ".env"
        env_path = patch.object(fitai, "ENV_FILE", self.env_file)
        env_path.start()
        self.addCleanup(env_path.stop)
        fitai.client.cache_clear()
        self.addCleanup(fitai.client.cache_clear)

    @patch.dict("os.environ", {}, clear=True)
    def test_missing_key(self):
        with self.assertRaisesRegex(RuntimeError, "FITAI_API_KEY"):
            fitai.chat([])

    @patch.dict("os.environ", {}, clear=True)
    def test_empty_key(self):
        self.env_file.write_text("FITAI_API_KEY=\n", encoding="utf-8")
        with self.assertRaisesRegex(RuntimeError, "FITAI_API_KEY"):
            fitai.client()

    @patch.dict("os.environ", {}, clear=True)
    @patch("helpdesk.fitai.OpenAI")
    def test_read_dotenv(self, sdk):
        self.env_file.write_text("FITAI_API_KEY=file-value\n", encoding="utf-8-sig")
        fitai.client()
        self.assertEqual(sdk.call_args.kwargs["api_key"], "file-value")

    @patch.dict("os.environ", {"FITAI_API_KEY": "session-value"})
    @patch("helpdesk.fitai.OpenAI")
    def test_environment_takes_priority(self, sdk):
        self.env_file.write_text("FITAI_API_KEY=file-value\n", encoding="utf-8")
        fitai.client()
        self.assertEqual(sdk.call_args.kwargs["api_key"], "session-value")

    @patch("helpdesk.fitai.client")
    def test_request_modes(self, client):
        create = client.return_value.chat.completions.create
        message = create.return_value.choices[0].message
        message.model_dump.return_value = {"content": "OK"}
        messages = [{"role": "user", "content": "Tra đơn MM1001"}]
        create.return_value.usage.total_tokens = 42
        self.assertEqual(fitai.chat(messages)["total_tokens"], 42)
        self.assertEqual(create.call_args.kwargs["response_format"], {"type": "json_object"})
        self.assertNotIn("tools", create.call_args.kwargs)

        tools = [{"type": "function", "function": {"name": "track_order"}}]
        fitai.chat(messages, tools)
        self.assertEqual(create.call_args.kwargs["tools"], tools)
        self.assertNotIn("response_format", create.call_args.kwargs)
