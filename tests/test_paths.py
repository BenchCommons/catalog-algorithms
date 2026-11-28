"""Implementation file paths must stay inside their directory (issue #27)."""
import argparse
import contextlib
import io
import os
import subprocess
import unittest
from unittest import mock

from tests import test_hello as th

hello = th.hello


class ContainedFile(th.TreeCase):
    def setUp(self):
        super().setUp()
        self.base = os.path.join(self.tmp, "impl")
        os.makedirs(os.path.join(self.base, "sub"))
        for rel in ("a.c", os.path.join("sub", "b.c")):
            with open(os.path.join(self.base, rel), "w") as fh:
                fh.write("x")
        self.outside = os.path.join(self.tmp, "secret.txt")
        with open(self.outside, "w") as fh:
            fh.write("secret")

    def test_valid_names(self):
        for name in ("a.c", "./a.c", "sub/b.c", "sub//b.c", "sub/./b.c"):
            with self.subTest(name=name):
                path, reason = hello.contained_file(self.base, name)
                self.assertIsNone(reason)
                self.assertTrue(path.startswith(os.path.realpath(self.base)))

    def test_rejected_names(self):
        cases = [
            ("/etc/passwd", "relative"), (self.outside, "relative"), ("\\\\server\\share", "relative"),
            ("../secret.txt", "'..'"), ("sub/../../secret.txt", "'..'"), ("..", "'..'"),
            ("", "non-empty"), ("a\0b", "non-empty"), (5, "non-empty"), (None, "non-empty"),
            ("\ud800.c", "valid Unicode"), ("sub/\udfff", "valid Unicode"),
            (["a.c"], "non-empty"), (".", "outside"), ("sub", "not found"), ("missing.c", "not found"),
        ]
        for name, word in cases:
            with self.subTest(name=name):
                path, reason = hello.contained_file(self.base, name)
                self.assertIsNone(path)
                self.assertIn(word, reason)

    def test_symlink_escaping_the_directory_is_rejected(self):
        os.symlink(self.outside, os.path.join(self.base, "link.c"))
        os.symlink(self.tmp, os.path.join(self.base, "dirlink"))
        for name in ("link.c", "dirlink/secret.txt"):
            with self.subTest(name=name):
                path, reason = hello.contained_file(self.base, name)
                self.assertIsNone(path)
                self.assertIn("outside", reason)

    def test_symlink_inside_the_directory_is_accepted(self):
        os.symlink("a.c", os.path.join(self.base, "alias.c"))
        os.symlink("sub", os.path.join(self.base, "subalias"))
        for name in ("alias.c", "subalias/b.c"):
            with self.subTest(name=name):
                self.assertIsNone(hello.contained_file(self.base, name)[1])

    def test_dangling_symlink_is_rejected(self):
        os.symlink(os.path.join(self.tmp, "nowhere"), os.path.join(self.base, "dangling.c"))
        path, reason = hello.contained_file(self.base, "dangling.c")
        self.assertIsNone(path)
        self.assertIn(reason, ("not found", "resolves outside the implementation directory"))


def read_json(path):
    with open(path, encoding="utf-8") as fh:
        return th.json.load(fh)


class FilesEntries(th.TreeCase):
    def tree_with_files(self, files, algorithm="hello-world", **test):
        th.make_tree(self.tmp, None, {"c/%s" % algorithm: th.meta(run="echo Hello World", group="base", **test)})
        impl_dir = os.path.join(self.tmp, "languages", "c", algorithm)
        meta = read_json(os.path.join(impl_dir, "meta.json"))
        meta["files"] = files
        th.write_json(os.path.join(impl_dir, "meta.json"), meta)
        with open(os.path.join(self.tmp, "secret.txt"), "w") as fh:
            fh.write("secret")
        return impl_dir

    def run_check(self):
        with open(hello.README, "w") as fh:
            fh.write("stale")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = hello.cmd_check(argparse.Namespace())
        return rc, buf.getvalue()

    def test_check_reports_each_escape_without_a_traceback(self):
        impl_dir = self.tree_with_files(["prog.txt", "/etc/passwd", "../../../secret.txt", 7])
        os.symlink(os.path.join(self.tmp, "secret.txt"), os.path.join(impl_dir, "link.txt"))
        hello_files = read_json(os.path.join(impl_dir, "meta.json"))
        hello_files["files"].append("link.txt")
        th.write_json(os.path.join(impl_dir, "meta.json"), hello_files)
        rc, out = self.run_check()
        self.assertEqual(rc, 1)
        self.assertIn("files entry '/etc/passwd' must be a relative path", out)
        self.assertIn("files entry '../../../secret.txt' must not contain '..'", out)
        self.assertIn("files entry 7 must be a non-empty string", out)
        self.assertIn("files entry 'link.txt' resolves outside the implementation directory", out)

    def test_check_still_reports_missing_files_as_before(self):
        self.tree_with_files(["prog.txt", "gone.c"])
        _, out = self.run_check()
        self.assertIn("file 'gone.c' not found", out)

    def args(self):
        return argparse.Namespace(timeout=10)

    def test_run_once_refuses_without_copying_or_creating_a_directory(self):
        self.tree_with_files(["prog.txt", "../../../secret.txt"])
        impl = self.impls()["c/hello-world"]
        with mock.patch.object(hello.shutil, "copy") as copy, \
                mock.patch.object(hello.tempfile, "mkdtemp") as mkdtemp, \
                mock.patch.object(hello.subprocess, "run") as run:
            ok, msg = hello.run_once(impl, impl["test"], self.args())
        self.assertFalse(ok)
        self.assertTrue(msg.startswith(hello.INVALID), msg)
        copy.assert_not_called()
        mkdtemp.assert_not_called()
        run.assert_not_called()

    def test_outside_file_never_reaches_the_test_directory(self):
        impl_dir = self.tree_with_files(["prog.txt"])
        os.symlink(os.path.join(self.tmp, "secret.txt"), os.path.join(impl_dir, "link.txt"))
        meta = read_json(os.path.join(impl_dir, "meta.json"))
        meta["files"].append("link.txt")
        meta["test"]["run"] = "ls; cat link.txt"
        th.write_json(os.path.join(impl_dir, "meta.json"), meta)
        impl = self.impls()["c/hello-world"]
        ok, msg = hello.run_once(impl, impl["test"], self.args())
        self.assertFalse(ok)
        self.assertNotIn("secret", msg)

    def test_valid_nested_entry_is_still_copied(self):
        impl_dir = self.tree_with_files(["prog.txt"])
        meta = read_json(os.path.join(impl_dir, "meta.json"))
        meta["test"]["run"] = "cat prog.txt; echo Hello World"
        th.write_json(os.path.join(impl_dir, "meta.json"), meta)
        impl = self.impls()["c/hello-world"]
        ok, msg = hello.run_once(impl, impl["test"], self.args())
        self.assertTrue(ok, msg)

    def test_internal_symlink_keeps_its_logical_name_in_the_test_directory(self):
        impl_dir = self.tree_with_files(["prog.txt"])
        with open(os.path.join(impl_dir, "impl.txt"), "w") as fh:
            fh.write("real")
        os.symlink("impl.txt", os.path.join(impl_dir, "main.txt"))
        os.remove(os.path.join(impl_dir, "prog.txt"))
        meta = read_json(os.path.join(impl_dir, "meta.json"))
        meta["files"] = ["main.txt"]
        meta["test"]["run"] = "test -f main.txt && ! test -e impl.txt && cat main.txt && echo Hello World"
        th.write_json(os.path.join(impl_dir, "meta.json"), meta)
        impl = self.impls()["c/hello-world"]
        ok, msg = hello.run_once(impl, impl["test"], self.args())
        self.assertTrue(ok, msg)

    def test_nested_entry_is_copied_by_its_base_name_as_before(self):
        impl_dir = self.tree_with_files(["sub/b.txt"])
        os.makedirs(os.path.join(impl_dir, "sub"))
        with open(os.path.join(impl_dir, "sub", "b.txt"), "w") as fh:
            fh.write("x")
        os.remove(os.path.join(impl_dir, "prog.txt"))
        meta = read_json(os.path.join(impl_dir, "meta.json"))
        meta["test"]["run"] = "test -f b.txt && echo Hello World"
        th.write_json(os.path.join(impl_dir, "meta.json"), meta)
        impl = self.impls()["c/hello-world"]
        ok, msg = hello.run_once(impl, impl["test"], self.args())
        self.assertTrue(ok, msg)

    def outside_tree(self, with_language=True):
        """An implementation (and optionally a language) outside languages/, whose metadata must never be
        read: language.json and meta.json are traps that make any read visible."""
        elsewhere = os.path.join(self.tmp, "elsewhere")
        os.makedirs(os.path.join(elsewhere, "hello-world"))
        with open(os.path.join(elsewhere, "hello-world", "prog.txt"), "w") as fh:
            fh.write("outside")
        th.write_json(os.path.join(elsewhere, "hello-world", "meta.json"),
                      {"files": ["prog.txt"], "test": {"group": "base", "run": "echo Hello World"}})
        if with_language:
            th.write_json(os.path.join(elsewhere, "language.json"), {"name": "Outside", "section": "general"})
        # one ordinary language next to it, so the rest of `check` has a catalog to look at
        th.make_tree(self.tmp, None, {"d/hello-world": th.meta(run="echo Hello World", group="base")})
        return elsewhere

    def reads(self):
        """Paths opened while the block runs."""
        opened = []
        real_open = open

        def spy(file, *a, **k):
            opened.append(os.path.realpath(file) if isinstance(file, str) else file)
            return real_open(file, *a, **k)
        return opened, mock.patch("builtins.open", spy)

    def test_symlinked_implementation_directory_is_never_read(self):
        elsewhere = self.outside_tree(with_language=False)
        lang = os.path.join(self.tmp, "languages", "c")
        os.makedirs(lang, exist_ok=True)
        th.write_json(os.path.join(lang, "language.json"), {"name": "C", "section": "general"})
        os.symlink(os.path.join(elsewhere, "hello-world"), os.path.join(lang, "hello-world"))
        opened, spy = self.reads()
        with spy:
            impls = self.impls()
        self.assertNotIn("c/hello-world", impls)
        self.assertFalse([p for p in opened if isinstance(p, str) and p.startswith(os.path.realpath(elsewhere))])
        self.assertEqual(hello.UNSAFE_DIRS,
                         ["languages/c/hello-world: implementation directory resolves outside languages/"])
        rc, out = self.run_check()
        self.assertEqual(rc, 1)
        self.assertIn("languages/c/hello-world: implementation directory resolves outside languages/", out)

    def test_symlinked_language_directory_is_never_read(self):
        elsewhere = self.outside_tree()
        os.symlink(elsewhere, os.path.join(self.tmp, "languages", "c"))
        opened, spy = self.reads()
        with spy:
            impls = self.impls()
        self.assertEqual(list(impls), ["d/hello-world"])
        self.assertFalse([p for p in opened if isinstance(p, str) and p.startswith(os.path.realpath(elsewhere))])
        rc, out = self.run_check()
        self.assertEqual(rc, 1)
        self.assertIn("languages/c: language directory resolves outside languages/", out)
        self.assertNotIn("Outside", out)

    def test_cmd_test_fails_for_an_unsafe_directory_and_runs_nothing_from_it(self):
        elsewhere = self.outside_tree()
        os.symlink(elsewhere, os.path.join(self.tmp, "languages", "c"))
        with mock.patch.object(hello, "run_once", return_value=(True, "ok")) as run_once, \
                contextlib.redirect_stdout(io.StringIO()) as out:
            rc = hello.cmd_test(argparse.Namespace(
                changed_since=None, group=None, lang=None, algorithm=None, shard=None, strict=True,
                retries=0, timeout=10))
        self.assertEqual(rc, 1)
        self.assertEqual([c.args[0]["id"] for c in run_once.call_args_list], ["d/hello-world"])
        self.assertIn("FAIL languages/c: language directory resolves outside languages/", out.getvalue())

    def secret_metadata(self):
        secret = os.path.join(self.tmp, "secret.json")
        th.write_json(secret, {"name": "LEAKED-SECRET", "section": "general", "files": ["prog.txt"],
                               "test": {"group": "base", "run": "echo Hello World"}})
        return secret

    def test_symlinked_language_json_outside_is_never_read(self):
        th.make_tree(self.tmp, None, {"d/hello-world": th.meta(run="echo Hello World", group="base"),
                                      "c/hello-world": th.meta(run="echo Hello World", group="base")})
        secret = self.secret_metadata()
        lang_file = os.path.join(self.tmp, "languages", "c", "language.json")
        os.remove(lang_file)
        os.symlink(secret, lang_file)
        opened, spy = self.reads()
        with spy:
            impls = self.impls()
        self.assertEqual(list(impls), ["d/hello-world"])
        self.assertNotIn(os.path.realpath(secret), opened)
        self.assertEqual(hello.UNSAFE_DIRS, ["languages/c/language.json: resolves outside its directory"])
        rc, out = self.run_check()
        self.assertEqual(rc, 1)
        self.assertIn("languages/c/language.json: resolves outside its directory", out)
        self.assertNotIn("LEAKED-SECRET", out)

    def test_symlinked_meta_json_outside_is_never_read(self):
        th.make_tree(self.tmp, None, {"c/hello-world": th.meta(run="echo Hello World", group="base"),
                                      "c/other": th.meta(run="echo Hello World", group="base")})
        secret = self.secret_metadata()
        meta_file = os.path.join(self.tmp, "languages", "c", "other", "meta.json")
        os.remove(meta_file)
        os.symlink(secret, meta_file)
        opened, spy = self.reads()
        with spy:
            impls = self.impls()
        self.assertEqual(list(impls), ["c/hello-world"])
        self.assertNotIn(os.path.realpath(secret), opened)
        self.assertEqual(hello.UNSAFE_DIRS, ["languages/c/other/meta.json: resolves outside its directory"])
        with th.mock.patch.object(hello, "run_once", return_value=(True, "ok")) as run_once, \
                contextlib.redirect_stdout(io.StringIO()) as out:
            rc = hello.cmd_test(argparse.Namespace(
                changed_since=None, group=None, lang=None, algorithm=None, shard=None, strict=True,
                retries=0, timeout=10))
        self.assertEqual(rc, 1)
        self.assertEqual([c.args[0]["id"] for c in run_once.call_args_list], ["c/hello-world"])
        self.assertIn("FAIL languages/c/other/meta.json: resolves outside its directory", out.getvalue())

    def test_metadata_symlink_inside_its_directory_is_still_read(self):
        th.make_tree(self.tmp, None, {"c/hello-world": th.meta(run="echo Hello World", group="base")})
        impl_dir = os.path.join(self.tmp, "languages", "c", "hello-world")
        os.rename(os.path.join(impl_dir, "meta.json"), os.path.join(impl_dir, "real-meta.json"))
        os.symlink("real-meta.json", os.path.join(impl_dir, "meta.json"))
        self.assertIn("c/hello-world", self.impls())
        self.assertEqual(hello.UNSAFE_DIRS, [])

    def test_metadata_symlink_to_a_sibling_directory_is_rejected(self):
        # inside languages/ but outside the file's own directory: still another implementation's data
        th.make_tree(self.tmp, None, {"c/hello-world": th.meta(run="echo Hello World", group="base"),
                                      "d/hello-world": th.meta(run="echo Hello World", group="base")})
        meta_file = os.path.join(self.tmp, "languages", "d", "hello-world", "meta.json")
        os.remove(meta_file)
        os.symlink(os.path.join(self.tmp, "languages", "c", "hello-world", "meta.json"), meta_file)
        self.assertEqual(list(self.impls()), ["c/hello-world"])
        self.assertEqual(hello.UNSAFE_DIRS, ["languages/d/hello-world/meta.json: resolves outside its directory"])

    def test_lone_surrogate_file_entry_is_a_normal_error(self):
        impl_dir = self.tree_with_files(["prog.txt"])
        with open(os.path.join(impl_dir, "meta.json"), "w", encoding="utf-8") as fh:
            fh.write('{"files": ["prog.txt", "\\ud800.c", "\\udcff.c"], '
                     '"test": {"group": "base", "run": "echo Hello World"}}')
        rc, out = self.run_check()
        self.assertEqual(rc, 1)
        self.assertIn("files entry '\\ud800.c' must be valid Unicode text", out)
        self.assertIn("files entry '\\udcff.c' must be valid Unicode text", out)
        impl = self.impls()["c/hello-world"]
        ok, msg = hello.run_once(impl, impl["test"], self.args())
        self.assertFalse(ok)
        self.assertTrue(msg.startswith(hello.INVALID), msg)
        self.assertIn("valid Unicode", msg)

    def test_run_once_rejects_an_implementation_dir_outside_languages(self):
        elsewhere = self.outside_tree()
        impl = {"slug": "c", "algorithm": "hello-world", "id": "c/hello-world",
                "dir": os.path.join(elsewhere, "hello-world"), "files": ["prog.txt"],
                "test": {"group": "base", "run": "echo Hello World"}}
        with mock.patch.object(hello.subprocess, "run") as run:
            ok, msg = hello.run_once(impl, impl["test"], self.args())
        self.assertFalse(ok)
        self.assertIn("resolves outside languages/", msg)
        run.assert_not_called()

    def test_invalid_metadata_is_not_retried(self):
        self.tree_with_files(["../../../secret.txt"])
        with mock.patch.object(hello, "run_once", wraps=hello.run_once) as m, \
                mock.patch.object(hello.time, "sleep") as sleep, contextlib.redirect_stdout(io.StringIO()):
            rc = hello.cmd_test(argparse.Namespace(
                changed_since=None, group=None, lang=None, algorithm=None, shard=None, strict=True,
                retries=2, timeout=10))
        self.assertEqual((rc, m.call_count), (1, 1))
        sleep.assert_not_called()


class OtherDrive(unittest.TestCase):
    """os.path.commonpath raises ValueError on Windows for paths on different drives (for example a
    junction from C:\\repo\\languages\\x to D:\\other). That must count as outside, not crash."""

    def test_is_inside_treats_other_drive_as_outside(self):
        import ntpath
        with mock.patch.object(hello.os.path, "commonpath", ntpath.commonpath):
            self.assertFalse(hello.is_inside("C:\\repo\\languages", "D:\\other\\impl"))
            self.assertTrue(hello.is_inside("C:\\repo\\languages", "C:\\repo\\languages\\c"))
            self.assertFalse(hello.is_inside("C:\\repo\\languages", "C:\\repo\\other"))

    def test_contained_file_and_dir_problem_do_not_raise(self):
        with mock.patch.object(hello.os.path, "commonpath", side_effect=ValueError("different drives")):
            self.assertEqual(hello.contained_file(th.REPO, "README.md"),
                             (None, "resolves outside the implementation directory"))
            self.assertEqual(hello.dir_problem(os.path.join(hello.LANG_DIR, "c")), "resolves outside languages/")


class RealCatalog(unittest.TestCase):
    def test_every_existing_implementation_file_is_contained(self):
        impls = hello.load_implementations()
        self.assertGreater(len(impls), 400)
        bad = [(i["id"], f, hello.contained_file(i["dir"], f)[1]) for i in impls for f in i["files"]
               if hello.contained_file(i["dir"], f)[1]]
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
