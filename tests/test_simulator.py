"""simulator ও main-এর ডিফল্ট-বিহেভিয়ার টেস্ট।"""

import unittest

import main
import mock_server
import simulator


class E164Test(unittest.TestCase):
    def test_national_form(self):
        self.assertEqual(simulator._national("01700000000"), "01700000000")

    def test_e164_form(self):
        self.assertEqual(simulator._national("+8801700000000"), "01700000000")

    def test_country_form(self):
        self.assertEqual(simulator._national("8801700000000"), "01700000000")

    def test_display(self):
        self.assertEqual(simulator._e164("01700000000"), "+8801700000000")

    def test_display_from_e164(self):
        self.assertEqual(simulator._e164("+8801700000000"), "+8801700000000")


class MockEndpointTest(unittest.TestCase):
    def test_unknown_path_is_404(self):
        server, port = mock_server.start()
        try:
            import urllib.error
            import urllib.request

            req = urllib.request.Request(f"http://127.0.0.1:{port}/nope",
                                         data=b"{}", method="POST")
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(req, timeout=10)
            self.assertEqual(ctx.exception.code, 404)
        finally:
            mock_server.stop(server)

    def test_all_endpoints_declared(self):
        self.assertGreaterEqual(len(mock_server.ENDPOINTS), 5)


class RunFloodTest(unittest.TestCase):
    def test_summary_shape(self):
        summary = simulator.run_flood(count=8, interval=0.0, concurrency=3,
                                     show_panel=False)
        self.assertEqual(summary["requested"], 8)
        self.assertGreaterEqual(summary["sent"] + summary["failed"], 8)
        self.assertIn("per_endpoint", summary)
        self.assertIn("127.0.0.1", summary["mode"])

    def test_no_real_network_target(self):
        summary = simulator.run_flood(count=3, interval=0.0, concurrency=2,
                                     show_panel=False)
        self.assertTrue(summary["target"].startswith("+880"))


class DefaultCommandTest(unittest.TestCase):
    def test_no_command_means_interactive(self):
        self.assertIsNone(main.build_parser().parse_args([]).command)

    def test_check_still_works(self):
        self.assertEqual(main.main(["check", "01712345678"]), 0)

    def test_invalid_check_returns_one(self):
        self.assertEqual(main.main(["check", "12345"]), 1)


if __name__ == "__main__":
    unittest.main()
