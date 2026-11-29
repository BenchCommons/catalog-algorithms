"""language.json and meta.json that cannot be loaded give path-specific errors, never a traceback (#25)."""
import argparse
import contextlib
import io
import os
import subprocess
import sys
import unittest
from unittest import mock

from tests import test_hello as th

hello = th.hello

# (name, file bytes or None for "missing", expected words in the reason)
BAD_FILES = [
    ("empty", b"", "is empty"),
    ("blank", b"  \n\t", "is empty"),
    ("bom", b"\xef\xbb\xbf{\"name\": \"C\"}", "UTF-8 byte order mark"),
    ("invalid utf-8", b"{\"name\": \"\xff\"}", "not valid UTF-8"),
    ("invalid json", b"{\"name\": \"C\",}", "not valid JSON"),
    ("truncated", b"{\"name\": ", "not valid JSON"),
    ("list", b"[1, 2]", "JSON object, not list"),
    ("string", b"\"C\"", "JSON object, not str"),
    ("null", b"null", "JSON object, not NoneType"),
    ("nested", b"[" * 200000 + b"]" * 200000, None),  # RecursionError or invalid JSON, by Python version
]


class MetadataErrors(th.TreeCase):
    def setUp(self):
        super().setUp()
        th.make_tree(self.tmp, None, {"d/hello-world": th.meta(run="echo Hello World", group="base"),
                                      "c/hello-world": th.meta(run="echo Hello World", group="base"),
                                      "c/other": th.meta(run="echo Hello World", group="base")})
        self.lang_file = os.path.join(self.tmp, "languages", "c", "language.json")
        self.meta_file = os.path.join(self.tmp, "languages", "c", "other", "meta.json")

    def write(self, path, data):
        if data is None:
            os.remove(path)
        else:
            with open(path, "wb") as fh:
                fh.write(data)

    def run_cmd(self, fn, args):
        with open(hello.README, "w") as fh:
            fh.write("previous README")
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), \
                mock.patch.object(hello, "run_once", return_value=(True, "ok")):
            rc = fn(args)
        return rc, out.getvalue() + err.getvalue()

    def cmd_args(self):
        return argparse.Namespace(changed_since=None, group=None, lang=None, algorithm=None, shard=None,
                                  strict=True, retries=0, timeout=10)

    def assert_all_commands_fail(self, where, words):
        for name, fn, args in (("check", hello.cmd_check, argparse.Namespace()),
                               ("readme", hello.cmd_readme, argparse.Namespace()),
                               ("test", hello.cmd_test, self.cmd_args()),
                               ("apt-packages", hello.cmd_apt, argparse.Namespace(group=None, changed_since=None))):
            with self.subTest(command=name):
                rc, out = self.run_cmd(fn, args)
                self.assertEqual(rc, 1, out)
                self.assertIn(where + ":", out)
                if words:
                    self.assertIn(words, out)
                self.assertNotIn("Traceback", out)
        with open(hello.README) as fh:
            self.assertEqual(fh.read(), "previous README")  # readme refused to write a partial README

    def test_language_json_errors(self):
        for name, data, words in BAD_FILES + [("missing", None, "missing")]:
            with self.subTest(case=name):
                self.write(self.lang_file, data if data is not None else None)
                self.assert_all_commands_fail("languages/c/language.json", words)
                th.write_json(self.lang_file, {"name": "C", "section": "general"})

    def test_meta_json_errors(self):
        for name, data, words in BAD_FILES + [("missing", None, "missing")]:
            with self.subTest(case=name):
                self.write(self.meta_file, data)
                self.assert_all_commands_fail("languages/c/other/meta.json", words)
                th.write_json(self.meta_file, th.meta(run="echo Hello World", group="base"))

    def test_skipped_language_is_named_with_its_implementations(self):
        self.write(self.lang_file, b"[]")
        self.impls()
        self.assertEqual(hello.LOAD_ERRORS, [
            "languages/c/language.json: must contain a JSON object, not list; "
            "the language and its implementations were not loaded"])

    def test_dangling_and_looping_symlinks(self):
        os.remove(self.meta_file)
        os.symlink("nowhere.json", self.meta_file)
        self.impls()
        self.assertEqual(hello.LOAD_ERRORS, ["languages/c/other/meta.json: is a dangling symlink"])
        os.remove(self.meta_file)
        loop = os.path.join(os.path.dirname(self.meta_file), "loop.json")
        os.symlink("meta.json", loop)
        os.symlink("loop.json", self.meta_file)
        self.impls()
        self.assertEqual(len(hello.LOAD_ERRORS), 1)
        self.assertRegex(hello.LOAD_ERRORS[0], r"^languages/c/other/meta\.json: (is a symlink loop|resolves outside)")
        rc, out = self.run_cmd(hello.cmd_check, argparse.Namespace())
        self.assertEqual(rc, 1)
        self.assertNotIn("Traceback", out)

    def test_directory_and_unreadable_file(self):
        os.remove(self.meta_file)
        os.makedirs(self.meta_file)
        self.impls()
        self.assertEqual(hello.LOAD_ERRORS, ["languages/c/other/meta.json: is not a regular file"])
        os.rmdir(self.meta_file)
        th.write_json(self.meta_file, th.meta())
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            self.skipTest("root can read any file")
        os.chmod(self.meta_file, 0)
        self.addCleanup(os.chmod, self.meta_file, 0o644)
        self.impls()
        self.assertEqual(len(hello.LOAD_ERRORS), 1)
        self.assertIn("languages/c/other/meta.json: cannot be read", hello.LOAD_ERRORS[0])

    def test_json_error_message_has_line_and_column(self):
        self.write(self.meta_file, b'{\n  "files": [\n  "x",\n}\n')
        self.impls()
        self.assertRegex(hello.LOAD_ERRORS[0], r"not valid JSON: .* \(line \d+, column \d+\)$")

    def test_valid_catalog_has_no_load_errors_and_readme_is_stable(self):
        self.assertEqual(sorted(self.impls()), ["c/hello-world", "c/other", "d/hello-world"])
        self.assertEqual(hello.LOAD_ERRORS, [])
        outputs = []
        for _ in range(2):
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertFalse(hello.cmd_readme(argparse.Namespace()))
            with open(hello.README, "rb") as fh:
                outputs.append(fh.read())
        self.assertEqual(outputs[0], outputs[1])

    def test_errors_do_not_leak_from_a_previous_load(self):
        self.write(self.meta_file, b"[]")
        self.impls()
        self.assertEqual(len(hello.LOAD_ERRORS), 1)
        th.write_json(self.meta_file, th.meta())
        self.impls()
        self.assertEqual(hello.LOAD_ERRORS, [])


class CommandLine(unittest.TestCase):
    """The real script, run as a subprocess against a copy, exits 1 with no traceback."""

    def test_check_exit_code_and_stderr(self):
        import shutil
        import tempfile
        tmp = tempfile.mkdtemp(prefix="hello-meta-")
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        os.makedirs(os.path.join(tmp, "scripts"))
        shutil.copy(th.SCRIPT, os.path.join(tmp, "scripts", "hello.py"))
        th.make_tree(tmp, None, {"c/hello-world": th.meta()})
        with open(os.path.join(tmp, "languages", "c", "language.json"), "wb") as fh:
            fh.write(b"\xef\xbb\xbf{}")
        with open(os.path.join(tmp, "README.md"), "w") as fh:
            fh.write("x")
        for cmd in ("check", "readme", "apt-packages"):
            with self.subTest(cmd=cmd):
                r = subprocess.run([sys.executable, os.path.join(tmp, "scripts", "hello.py"), cmd],
                                   capture_output=True, text=True, timeout=60, env=th.clean_env())
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertNotIn("Traceback", r.stdout + r.stderr)
                self.assertIn("languages/c/language.json: starts with a UTF-8 byte order mark", r.stdout + r.stderr)


class RealCatalog(unittest.TestCase):
    def test_real_catalog_loads_without_errors(self):
        impls = hello.load_implementations()
        self.assertEqual(hello.LOAD_ERRORS, [])
        self.assertEqual(sum(1 for i in impls if i["algorithm"] == hello.BASELINE), 452)


if __name__ == "__main__":
    unittest.main()
