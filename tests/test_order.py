import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from pydantic import ValidationError

from helpdesk.tools import track_order


class OrderTests(unittest.TestCase):
    def test_count_by_phone_only(self):
        self.assertEqual(track_order(phone="+84 900 000 001"), {"count": 1})
        self.assertEqual(track_order(phone="0900000099"), {"count": 0})

    def test_count_orders_not_products_or_other_customers(self):
        orders = {
            "MM1001": {"phone": "0900000001", "quantity": 2},
            "MM1002": {"phone": "0900000002", "quantity": 1},
            "MM1003": {"phone": "0900000001", "quantity": 5},
        }
        with TemporaryDirectory() as folder, patch("helpdesk.tools.DATA", Path(folder)):
            (Path(folder) / "orders.json").write_text(json.dumps(orders), encoding="utf-8")
            self.assertEqual(track_order(phone="0900-000-001"), {"count": 2})

    def test_never_count_without_valid_phone(self):
        for phone in (None, "", "01234", "09000000010"):
            with self.subTest(phone=phone), self.assertRaises(ValidationError):
                track_order(phone=phone)

    def test_order_details_without_phone_in_result(self):
        order = track_order("mm1001", "0900 000 001")
        self.assertEqual(order["status"], "Đang giao")
        self.assertEqual(order["sku"], "ST01")
        self.assertNotIn("phone", order)

    def test_order_id_only(self):
        self.assertEqual(track_order("MM1002")["sku"], "BM03")

    def test_missing_order_or_wrong_phone(self):
        self.assertIn("error", track_order("MM9999"))
        self.assertEqual(track_order("MM1001", "0900000002"), track_order("MM9999"))
