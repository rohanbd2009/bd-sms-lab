"""bd_ops ইউনিট টেস্ট।"""

import unittest

import bd_ops


class NormalizeTest(unittest.TestCase):
    def test_national_form(self):
        self.assertEqual(bd_ops.normalize("01712345678"), "+8801712345678")

    def test_e164_form(self):
        self.assertEqual(bd_ops.normalize("+8801712345678"), "+8801712345678")

    def test_country_form(self):
        self.assertEqual(bd_ops.normalize("8801712345678"), "+8801712345678")

    def test_spaces_and_dashes(self):
        self.assertEqual(bd_ops.normalize("017-1234-5678"), "+8801712345678")

    def test_too_short(self):
        self.assertIsNone(bd_ops.normalize("0171234"))

    def test_too_long(self):
        self.assertIsNone(bd_ops.normalize("017123456789"))

    def test_empty(self):
        self.assertIsNone(bd_ops.normalize(""))

    def test_non_digit(self):
        self.assertIsNone(bd_ops.normalize("abcdefghijk"))


class OperatorTest(unittest.TestCase):
    def test_gramenphone(self):
        self.assertEqual(bd_ops.operator_for("01712345678"), "Grameenphone")

    def test_robi(self):
        self.assertEqual(bd_ops.operator_for("01612345678"), "Robi")

    def test_banglalink(self):
        self.assertEqual(bd_ops.operator_for("01012345678"), "Banglalink")

    def test_teletalk(self):
        self.assertEqual(bd_ops.operator_for("01212345678"), "Teletalk")

    def test_prefix_extraction(self):
        self.assertEqual(bd_ops.operator_prefix("+8801712345678"), "017")

    def test_shared_prefix_flag(self):
        self.assertTrue(bd_ops.has_shared_prefix("01912345678"))
        self.assertFalse(bd_ops.has_shared_prefix("01712345678"))


class DescribeTest(unittest.TestCase):
    def test_valid_description(self):
        info = bd_ops.describe("01712345678")
        self.assertTrue(info["valid"])
        self.assertEqual(info["national"], "01712345678")
        self.assertEqual(info["subscriber"], "12345678")
        self.assertIsNone(info["reason"])

    def test_invalid_description(self):
        info = bd_ops.describe("012345")
        self.assertFalse(info["valid"])
        self.assertIsNotNone(info["reason"])

    def test_operator_table_sorted(self):
        table = bd_ops.operator_table()
        self.assertEqual(len(table), len(bd_ops.PREFIX_TABLE))
        self.assertEqual(table, sorted(table))


if __name__ == "__main__":
    unittest.main()
