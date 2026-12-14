"""main.py-এর ডিফল্ট-বিহেভিয়ার, crash-নিরাপত্তা ও লোকাল-স্ক্রিপ্ট রানার টেস্ট।"""

import argparse
import builtins
import os
import shutil
import tempfile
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


class RunCommandTest(unittest.TestCase):
    """নিজের লোকাল স্ক্রিপ্ট চালানোর ফিচার।"""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.script = os.path.join(self.tmpdir, "script.py")
        with open(self.script, "w", encoding="utf-8") as fh:
            fh.write("import sys\nprint('RAN', sys.argv[1:])\n")

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_run_executes_script(self):
        ns = argparse.Namespace(file=self.script, rest=[])
        self.assertEqual(main.cmd_run(ns), 0)

    def test_run_passes_extra_args(self):
        ns = argparse.Namespace(file=self.script, rest=["a", "b"])
        self.assertEqual(main.cmd_run(ns), 0)

    def test_missing_file_returns_one(self):
        ns = argparse.Namespace(file=os.path.join(self.tmpdir, "nope.py"), rest=[])
        self.assertEqual(main.cmd_run(ns), 1)

    def test_no_file_returns_one(self):
        self.assertEqual(main.cmd_run(argparse.Namespace(file="", rest=[])), 1)

    def test_payload_is_autodetected_by_no_arg_run(self):
        payload = os.path.join(self.tmpdir, "payload.py")
        with open(payload, "w", encoding="utf-8") as fh:
            fh.write("print('PAYLOAD')\n")
        original = main.LOCAL_SCRIPT
        main.LOCAL_SCRIPT = payload
        try:
            self.assertEqual(main.main([]), 0)
        finally:
            main.LOCAL_SCRIPT = original

class FindLocalScriptTest(unittest.TestCase):
    """টুলকিট-বহির্ভূত .py ফাইল অটো-ডিটেকশন।"""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _touch(self, name):
        path = os.path.join(self.tmpdir, name)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("print(1)\n")
        return path

    def test_none_when_folder_has_no_script(self):
        path, candidates = main.find_local_script(self.tmpdir)
        self.assertIsNone(path)
        self.assertEqual(candidates, [])

    def test_single_file_is_selected(self):
        target = self._touch("my_tool.py")
        path, candidates = main.find_local_script(self.tmpdir)
        self.assertEqual(path, target)
        self.assertEqual(len(candidates), 1)

    def test_payload_has_priority(self):
        payload = self._touch("payload.py")
        self._touch("my_tool.py")
        path, _ = main.find_local_script(self.tmpdir)
        self.assertEqual(path, payload)

    def test_toolkit_modules_are_never_selected(self):
        for name in main.TOOLKIT_MODULES:
            self._touch(name)
        path, candidates = main.find_local_script(self.tmpdir)
        self.assertIsNone(path)
        self.assertEqual(candidates, [])

    def test_multiple_scripts_need_manual_choice(self):
        self._touch("a_tool.py")
        self._touch("b_tool.py")
        path, candidates = main.find_local_script(self.tmpdir)
        self.assertIsNone(path)
        self.assertEqual(len(candidates), 2)

    def test_underscore_files_are_ignored(self):
        self._touch("_helper.py")
        path, candidates = main.find_local_script(self.tmpdir)
        self.assertIsNone(path)
        self.assertEqual(candidates, [])

if __name__ == "__main__":
    unittest.main()
