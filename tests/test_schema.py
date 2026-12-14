import unittest

from pydantic import ValidationError

from helpdesk.schema import Intent, classify


class IntentTests(unittest.TestCase):
    def test_parse_model_reply(self):
        def chat(messages):
            return {"content": '{"intent":"order_status","order_id":"mm1001","phone":"+84 900 000 001"}'}

        result = classify("Đơn MM1001, số +84 900 000 001", chat)
        self.assertEqual(result.model_dump(), {
            "intent": "order_status", "order_id": "MM1001", "phone": "0900000001",
        })

    def test_missing_fields_are_null(self):
        self.assertEqual(Intent(intent="stock").model_dump(), {
            "intent": "stock", "order_id": None, "phone": None,
        })

    def test_reject_invalid_data(self):
        for bad in ({"intent": "guess"}, {"phone": 900000001}, {"phone": "012"},
                    {"order_id": "ST01"}, {"extra": "unexpected"}):
            with self.subTest(bad=bad), self.assertRaises(ValidationError):
                Intent.model_validate({"intent": "stock", **bad})
