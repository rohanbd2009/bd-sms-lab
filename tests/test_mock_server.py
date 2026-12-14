"""mock server টেস্ট।"""

import json
import unittest
import urllib.request

import mock_server


class MockServerTest(unittest.TestCase):
    def setUp(self):
        self.server, self.port = mock_server.start()
        self.url = f"http://127.0.0.1:{self.port}"

    def tearDown(self):
        mock_server.stop(self.server)

    def _post(self, path, payload):
        req = urllib.request.Request(self.url + path,
                                     data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"},
                                     method="POST")
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode())

    def test_send_returns_otp(self):
        data = self._post("/otp/send", {"phone": "01700000000"})
        self.assertEqual(data["status"], "sent")

    def test_verify_returns_verified(self):
        data = self._post("/otp/verify", {"code": "123456"})
        self.assertEqual(data["status"], "verified")

    def test_unknown_path_404(self):
        with self.assertRaises(Exception):
            self._post("/nope", {})

    def test_stats_endpoint(self):
        self._post("/otp/send", {"phone": "01700000000"})
        with urllib.request.urlopen(self.url + "/stats", timeout=10) as resp:
            data = json.loads(resp.read().decode())
        self.assertGreaterEqual(data["count"], 1)


if __name__ == "__main__":
    unittest.main()
