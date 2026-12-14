import unittest

from helpdesk.tools import track_order


class OrderTests(unittest.TestCase):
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
