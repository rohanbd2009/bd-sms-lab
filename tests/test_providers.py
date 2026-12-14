"""providers-এর নিরাপত্তা-বাধা যাচাই করার টেস্ট।"""

import os
import tempfile
import unittest

import providers


class AllowlistTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False,
                                               encoding="utf-8")
        self.tmp.write("# আমার নিজের নম্বর\n01712345678\n+8801612345678\n")
        self.tmp.close()
        self.allow = providers.load_allowlist(self.tmp.name)

    def tearDown(self):
        os.unlink(self.tmp.name)

    def test_loads_numbers(self):
        self.assertEqual(len(self.allow), 2)

    def test_ignores_comments(self):
        self.assertNotIn("# আমার নিজের নম্বর", self.allow)

    def test_allows_listed_number(self):
        self.assertTrue(providers.is_allowed("01712345678", self.allow))

    def test_allows_e164_equivalent(self):
        self.assertTrue(providers.is_allowed("+8801712345678", self.allow))

    def test_blocks_unlisted_number(self):
        self.assertFalse(providers.is_allowed("01999999999", self.allow))

    def test_empty_allowlist_blocks_everything(self):
        self.assertFalse(providers.is_allowed("01712345678", set()))


class SendGuardTest(unittest.TestCase):
    def setUp(self):
        self.allow = {"01712345678"}

    def test_blocks_unlisted_target(self):
        with self.assertRaises(providers.SendBlocked):
            providers.send_test_message("fast2sms", "01999999999", "hi", "KEY",
                                         self.allow, live=False)

    def test_blocks_too_many_messages(self):
        with self.assertRaises(providers.SendBlocked):
            providers.send_test_message("fast2sms", "01712345678", "hi", "KEY",
                                         self.allow, live=True,
                                         count=providers.MAX_MESSAGES_PER_RUN + 1)

    def test_blocks_too_fast_interval(self):
        with self.assertRaises(providers.SendBlocked):
            providers.send_test_message("fast2sms", "01712345678", "hi", "KEY",
                                         self.allow, live=True, interval=0.1)

    def test_dry_run_sends_nothing(self):
        result = providers.send_test_message("fast2sms", "01712345678", "hi", "KEY",
                                              self.allow, live=False)
        self.assertTrue(result["dry_run"])
        self.assertEqual(result["sent"], 0)

    def test_unknown_provider_blocked(self):
        with self.assertRaises(providers.SendBlocked):
            providers.build_request("nosuchprovider", "01712345678", "hi", "KEY")

    def test_missing_api_key_blocked(self):
        with self.assertRaises(providers.SendBlocked):
            providers.build_request("fast2sms", "01712345678", "hi", "")

    def test_twilio_requires_sid_token_format(self):
        with self.assertRaises(providers.SendBlocked):
            providers.build_request("twilio", "01712345678", "hi", "notsidtoken")


if __name__ == "__main__":
    unittest.main()
