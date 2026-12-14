"""mock server failure-rate নিয়ন্ত্রণের টেস্ট।"""

import unittest

import mock_server


class FailureRateTest(unittest.TestCase):
    def test_default_is_deterministic(self):
        self.assertEqual(mock_server.FAILURE_RATE, 0.0)

    def test_set_failure_rate_returns_previous(self):
        previous = mock_server.set_failure_rate(0.5)
        try:
            self.assertEqual(mock_server.FAILURE_RATE, 0.5)
        finally:
            mock_server.set_failure_rate(previous)

    def test_rate_is_clamped(self):
        previous = mock_server.set_failure_rate(5.0)
        try:
            self.assertEqual(mock_server.FAILURE_RATE, 1.0)
        finally:
            mock_server.set_failure_rate(previous)

    def test_full_failure_returns_500(self):
        server, port = mock_server.start()
        previous = mock_server.set_failure_rate(1.0)
        try:
            import urllib.error
            import urllib.request

            req = urllib.request.Request(f"http://127.0.0.1:{port}/otp/send",
                                         data=b"{}", method="POST")
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(req, timeout=10)
            self.assertEqual(ctx.exception.code, 500)
        finally:
            mock_server.set_failure_rate(previous)
            mock_server.stop(server)


if __name__ == "__main__":
    unittest.main()
