"""Regression tests for languages/c/fannkuch-redux (issue #32).

The program must reject n outside 1..MAX_N before it touches an array, keep the registered outputs, and
have no undefined behaviour. It is compiled with AddressSanitizer and UBSan when the compiler supports
them. The n=12 run takes about a minute, so it only runs with BENCH_SLOW_TESTS=1.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(REPO, "languages", "c", "fannkuch-redux", "fannkuchredux.c")
DEFINITION = os.path.join(REPO, "algorithms", "fannkuch-redux.json")
CC = shutil.which("cc") or shutil.which("gcc") or shutil.which("clang")
SANITIZE = ["-fsanitize=address,undefined", "-fno-sanitize-recover=all"]


def compile_c(out, extra):
    cmd = [CC, "-Wall", "-Wextra", "-Werror", "-g", *extra, "-o", out, SOURCE]
    return subprocess.run(cmd, capture_output=True, text=True)


def run(binary, *args, timeout=10):
    return subprocess.run([binary, *args], capture_output=True, timeout=timeout)


def expected():
    with open(DEFINITION, encoding="utf-8") as fh:
        return json.load(fh)["expected"]


@unittest.skipIf(CC is None, "no C compiler")
class FannkuchLimits(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="fannkuch-")
        cls.binary = os.path.join(cls.tmp, "sanitized")
        built = compile_c(cls.binary, ["-O1", *SANITIZE])
        cls.sanitized = built.returncode == 0
        if not cls.sanitized:  # compiler without sanitizer support: still test behaviour, not UB
            built = compile_c(cls.binary, ["-O1"])
            if built.returncode:
                raise RuntimeError(built.stderr)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_max_n_is_the_largest_registered_size(self):
        with open(SOURCE, encoding="utf-8") as fh:
            max_n = int(re.search(r"^#define MAX_N (\d+)$", fh.read(), re.M).group(1))
        self.assertEqual(max_n, max(int(n) for n in expected()))

    def test_invalid_n_is_rejected_cleanly(self):
        for arg in ("0", "-1", "abc", "", "13", "33", "100000", "99999999999", "99999999999999999999",
                    " 7", "+7", "7x", "1e1", "0x7", "７"):
            with self.subTest(arg=arg):
                r = run(self.binary, arg, timeout=5)
                self.assertEqual(r.returncode, 2, r.stderr)
                self.assertEqual(r.stdout, b"")
                self.assertIn(b"usage:", r.stderr)
                self.assertNotIn(b"Sanitizer", r.stderr)

    def test_wrong_argument_count_is_rejected(self):
        for args in ((), ("7", "8")):
            with self.subTest(args=args):
                r = run(self.binary, *args, timeout=5)
                self.assertEqual(r.returncode, 2)
                self.assertEqual(r.stdout, b"")

    def launcher(self):
        src = os.path.join(self.tmp, "launch.c")
        with open(src, "w") as fh:
            fh.write("#include <string.h>\n#include <unistd.h>\n"
                     "int main(int c, char **v) {\n"
                     "  (void)c;\n"
                     "  char *none[] = {NULL};\n"
                     "  char *blank[] = {(char *)\"\", NULL};\n"
                     "  execv(v[2], strcmp(v[1], \"null\") == 0 ? none : blank);\n"
                     "  return 127;\n}\n")
        exe = os.path.join(self.tmp, "launch")
        built = subprocess.run([CC, "-o", exe, src], capture_output=True)
        if built.returncode:
            self.skipTest("cannot build the launcher")
        return exe

    def test_missing_or_empty_program_name_is_not_printed(self):
        # execve can start a program with argv == {NULL} (Linux 5.18+ rewrites it to {""}) or with an
        # explicit empty argv[0]. Printing a NULL with %s is undefined and an empty name is useless.
        exe = self.launcher()
        for mode in ("null", "empty"):
            with self.subTest(argv=mode):
                r = run(exe, mode, self.binary, timeout=5)
                self.assertEqual(r.returncode, 2, r.stderr)
                self.assertEqual(r.stdout, b"")
                self.assertTrue(r.stderr.startswith(b"usage: fannkuchredux N"), r.stderr)
                self.assertNotIn(b"(null)", r.stderr)
                self.assertNotIn(b"Sanitizer", r.stderr)

    def test_small_boundaries(self):
        self.assertEqual(run(self.binary, "1").stdout, b"0\nPfannkuchen(1) = 0\n")
        self.assertEqual(run(self.binary, "2").stdout, b"-1\nPfannkuchen(2) = 1\n")
        self.assertEqual(run(self.binary, "07").stdout, run(self.binary, "7").stdout)

    def test_registered_outputs_up_to_10(self):
        for n, entry in expected().items():
            if int(n) > 10:
                continue
            with self.subTest(n=n):
                r = run(self.binary, n, timeout=60)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(hashlib.sha256(r.stdout).hexdigest(), entry["sha256"])
                self.assertEqual(len(r.stdout), entry["bytes"])

    @unittest.skipUnless(os.environ.get("BENCH_SLOW_TESTS") == "1", "set BENCH_SLOW_TESTS=1 (about a minute)")
    def test_largest_registered_size(self):
        binary = os.path.join(self.tmp, "fast")
        flags = ["-O2", "-fsanitize=signed-integer-overflow", "-fno-sanitize-recover=all"]
        if compile_c(binary, flags).returncode != 0:
            self.assertEqual(compile_c(binary, ["-O2"]).returncode, 0)
        r = run(binary, "12", timeout=600)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(hashlib.sha256(r.stdout).hexdigest(), expected()["12"]["sha256"])


if __name__ == "__main__":
    unittest.main()
