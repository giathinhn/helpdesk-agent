import unittest

from helpdesk.tools import check_stock


class StockTests(unittest.TestCase):
    def test_available_stock(self):
        self.assertEqual(check_stock(" bg02 ")["available"], 8)

    def test_out_of_stock_is_not_unknown(self):
        self.assertEqual(check_stock("BM03")["available"], 0)
        self.assertIn("error", check_stock("ZZ99"))
