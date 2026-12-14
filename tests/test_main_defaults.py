"""main.py-এর ডিফল্ট-বিহেভিয়ার ও crash-নিরাপত্তা টেস্ট।"""

import argparse
import builtins
import unittest

import main


class _EofInput:
    """input() EOFError ছুঁড়ে দেয় — যাতে টেস্ট টার্মিনালে আটকে না যায়।"""

    def __enter__(self):
        self.original = builtins.input
        builtins.input = self._raise
        return self

    def __exit__(self, *exc):
        builtins.input = self.original
        return False

    @staticmethod
    def _raise(prompt=""):
        raise EOFError()


class NoCrashTest(unittest.TestCase):
    def test_check_without_number_does_not_crash(self):
        self.assertEqual(main.cmd_check(argparse.Namespace()), 1)

    def test_check_with_none_number_returns_one(self):
        self.assertEqual(main.cmd_check(argparse.Namespace(number=None)), 1)

    def test_check_with_number_works(self):
        self.assertEqual(main.cmd_check(argparse.Namespace(number="01712345678")), 0)

    def test_check_with_json_flag_works(self):
        ns = argparse.Namespace(number="01712345678", json=True)
        self.assertEqual(main.cmd_check(ns), 0)

    def test_simulate_with_empty_namespace_works(self):
        self.assertEqual(main.cmd_simulate(argparse.Namespace()), 0)

    def test_send_with_empty_namespace_is_blocked(self):
        self.assertEqual(main.cmd_send(argparse.Namespace()), 2)

    def test_unknown_command_gives_clean_exit(self):
        with self.assertRaises(SystemExit) as ctx:
            main.main(["__nope__"])
        self.assertEqual(ctx.exception.code, 2)


class EofDefaultsTest(unittest.TestCase):
    def test_safe_input_returns_default_on_eof(self):
        with _EofInput():
            self.assertEqual(main.safe_input("x: ", "fallback"), "fallback")

    def test_no_arg_main_runs_without_crashing(self):
        with _EofInput():
            self.assertEqual(main.main([]), 0)


if __name__ == "__main__":
    unittest.main()
