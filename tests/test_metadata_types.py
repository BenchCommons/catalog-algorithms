"""Field types of language.json and meta.json are checked before use (issue #26)."""
import argparse
import contextlib
import io
import os
import unittest
from unittest import mock

from tests import test_hello as th

hello = th.hello

# (field path, wrong value, expected words). The path uses "." for test.* and tiobe.*; None removes the field.
LANGUAGE_CASES = [
    ("name", None, "field 'name' is required (a non-empty string)"),
    ("name", 5, "field 'name' must be a non-empty string, not int"),
    ("name", "", "field 'name' must be a non-empty string, not an empty string"),
    ("name", ["C"], "field 'name' must be a non-empty string, not list"),
    ("section", 3, "field 'section' must be a non-empty string, not int"),
    ("tiobe", "1", "field 'tiobe' must be an object, not str"),
    ("tiobe", [1], "field 'tiobe' must be an object, not list"),
    ("tiobe.rank", "1", "field 'tiobe.rank' must be a positive integer, not str"),
    ("tiobe.rank", True, "field 'tiobe.rank' must be a positive integer, not bool"),
    ("tiobe.rank", 0, "field 'tiobe.rank' must be a positive integer, not int"),
    ("tiobe.group", 51, "field 'tiobe.group' must be a non-empty string, not int"),
    ("tiobe.as", None, None),  # optional: removing it is fine
    ("year", "1972", "field 'year' must be an integer, not str"),
    ("notes", 1, "field 'notes' must be a string, not int"),
    ("brazilian_notes", [], "field 'brazilian_notes' must be a string, not an empty list"),
    ("tags", "brazilian", "field 'tags' must be a list of strings, not str"),
    ("tags", ["brazilian", 1], "field 'tags' must be a list of strings, not a list with int at index 1"),
]
META_CASES = [
    ("files", None, "field 'files' is required (a non-empty list of strings)"),
    ("files", "prog.txt", "field 'files' must be a non-empty list of strings, not str"),
    ("files", [], "field 'files' must be a non-empty list of strings, not an empty list"),
    ("files", ["prog.txt", 7], "not a list with int at index 1"),
    ("files", [None], "not a list with null at index 0"),
    ("test", "echo", "field 'test' must be an object, not str"),
    ("test", [], "field 'test' must be an object, not an empty list"),
    ("test.run", None, "field 'test.run' is required (a non-empty string)"),
    ("test.run", 1, "field 'test.run' must be a non-empty string, not int"),
    ("test.run", "  ", "field 'test.run' must be a non-empty string, not an empty string"),
    ("test.run", ["echo"], "field 'test.run' must be a non-empty string, not list"),
    ("test.group", None, "field 'test.group' is required"),
    ("test.group", 1, "field 'test.group' must be a non-empty string, not int"),
    ("test.image", None, "field 'test.image' is required for the docker group"),
    ("test.image", 3, "field 'test.image' must be a non-empty string, not int"),
    ("test.apt", "x", "field 'test.apt' must be a list of strings, not str"),
    ("test.needs", "sh", "field 'test.needs' must be a list of non-empty strings, not str"),
    ("test.needs", [""], "not a list with an empty string at index 0"),
    ("test.docker_args", "--rm", "field 'test.docker_args' must be a list of strings, not str"),
    ("test.timeout", "60", "field 'test.timeout' must be a positive integer (seconds), not str"),
    ("test.timeout", 0, "field 'test.timeout' must be a positive integer (seconds), not int"),
    ("test.timeout", True, "field 'test.timeout' must be a positive integer (seconds), not bool"),
    ("test.allow_nonzero", "yes", "field 'test.allow_nonzero' must be true or false, not str"),
    ("test.platform", 1, "field 'test.platform' must be a non-empty string, not int"),
    ("test.shell", None, None),
    ("test.kind", 1, "field 'test.kind' must be a non-empty string, not int"),
]


def apply(data, path, value):
    *parents, key = path.split(".")
    node = data
    for p in parents:
        node = node[p]
    if value is None:
        node.pop(key, None)
    else:
        node[key] = value


class MetadataCase(th.TreeCase):
    """Two languages, c and d, each with a hello-world; helpers to rewrite c's metadata and run commands."""

    def setUp(self):
        super().setUp()
        th.make_tree(self.tmp, None, {"c/hello-world": th.meta(run="echo Hello World"),
                                      "d/hello-world": th.meta(run="echo Hello World")})
        self.lang_file = os.path.join(self.tmp, "languages", "c", "language.json")
        self.meta_file = os.path.join(self.tmp, "languages", "c", "hello-world", "meta.json")

    def language(self):
        return {"name": "C", "section": "general", "tiobe": {"rank": 2, "as": "C"}, "year": 1972,
                "notes": "", "tags": ["x"]}

    def meta(self):
        m = th.meta(run="echo Hello World")
        m["test"].update(apt=["a"], needs=["sh"], docker_args=["--rm"], timeout=60, allow_nonzero=False,
                         platform="linux/amd64", shell="sh", kind="run")
        return m

    def run_commands(self):
        """check, readme and test, each with output captured; (name, rc, output)."""
        with open(hello.README, "w") as fh:
            fh.write("previous README")
        results = []
        for name, fn, args in (
                ("check", hello.cmd_check, argparse.Namespace()),
                ("readme", hello.cmd_readme, argparse.Namespace()),
                ("test", hello.cmd_test, argparse.Namespace(changed_since=None, group=None, lang=None,
                                                            algorithm=None, shard=None, strict=True, retries=0,
                                                            timeout=10))):
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out), \
                    mock.patch.object(hello, "run_once", return_value=(True, "ok")):
                rc = fn(args)
            results.append((name, rc, out.getvalue()))
        return results


class FieldTypes(MetadataCase):
    def test_valid_fields_load(self):
        th.write_json(self.lang_file, self.language())
        th.write_json(self.meta_file, self.meta())
        self.assertIn("c/hello-world", self.impls())
        self.assertEqual(hello.LOAD_ERRORS, [])

    def run_cases(self, cases, path, base, where):
        for field, value, words in cases:
            with self.subTest(field=field, value=value):
                data = base()
                apply(data, field, value)
                th.write_json(path, data)
                impls = self.impls()
                if words is None:
                    self.assertEqual(hello.LOAD_ERRORS, [])
                    continue
                self.assertNotIn("c/hello-world", impls)
                self.assertTrue(any(e.startswith(where + ": ") and words in e for e in hello.LOAD_ERRORS),
                                hello.LOAD_ERRORS)
                for name, rc, out in self.run_commands():
                    self.assertEqual(rc, 1, (name, out))
                    self.assertIn(words, out, name)
                    self.assertNotIn("Traceback", out, name)
                with open(hello.README) as fh:
                    self.assertEqual(fh.read(), "previous README")

    def test_language_json_wrong_types(self):
        th.write_json(self.meta_file, self.meta())
        self.run_cases(LANGUAGE_CASES, self.lang_file, self.language, "languages/c/language.json")

    def test_meta_json_wrong_types(self):
        th.write_json(self.lang_file, self.language())
        self.run_cases(META_CASES, self.meta_file, self.meta, "languages/c/hello-world/meta.json")

    def test_every_wrong_field_is_reported_not_just_the_first(self):
        data = self.meta()
        data["test"].update(run=1, timeout="x", apt="y")
        th.write_json(self.meta_file, data)
        self.impls()
        joined = "\n".join(hello.LOAD_ERRORS)
        for field in ("test.run", "test.timeout", "test.apt"):
            self.assertIn("field '%s'" % field, joined)

    def test_wrong_language_names_its_implementations_as_not_loaded(self):
        data = self.language()
        data["name"] = 1
        th.write_json(self.lang_file, data)
        self.impls()
        self.assertEqual(hello.LOAD_ERRORS, [
            "languages/c/language.json: field 'name' must be a non-empty string, not int; "
            "the language and its implementations were not loaded"])

    def test_value_rules_stay_in_check(self):
        # A well-typed but unknown group is a check error (value rule), not a load error.
        data = self.meta()
        data["test"]["group"] = "nope"
        th.write_json(self.meta_file, data)
        self.impls()
        self.assertEqual(hello.LOAD_ERRORS, [])
        check = [r for r in self.run_commands() if r[0] == "check"][0]
        self.assertIn("test.group must be one of", check[2])


class NoOverrides(MetadataCase):
    """language.json and meta.json are merged into one entry; neither may override the other (#45 review)."""

    def assert_rejected(self, path, where, extra, words):
        base = self.meta() if path == self.meta_file else self.language()
        base.update(extra)
        th.write_json(path, base)
        impls = self.impls()
        self.assertNotIn("c/hello-world", impls)
        self.assertTrue(any(e.startswith(where + ": ") and words in e for e in hello.LOAD_ERRORS),
                        hello.LOAD_ERRORS)
        for name, rc, out in self.run_commands():
            self.assertEqual(rc, 1, (name, out))
            self.assertIn(words, out, name)
            self.assertNotIn("Traceback", out, name)
        with open(hello.README) as fh:
            self.assertEqual(fh.read(), "previous README")

    def test_meta_json_cannot_override_language_fields(self):
        th.write_json(self.lang_file, self.language())
        for extra in ({"name": 5}, {"name": "Other"}, {"tiobe": "x"}, {"tiobe": {"rank": 1}}, {"section": "esoteric"},
                      {"notes": "x"}, {"tags": ["brazilian"]}):
            key = next(iter(extra))
            with self.subTest(extra=extra):
                self.assert_rejected(self.meta_file, "languages/c/hello-world/meta.json", extra,
                                     "field '%s' is not allowed here (allowed: files, test)" % key)

    def test_language_json_cannot_supply_implementation_fields(self):
        th.write_json(self.meta_file, self.meta())
        for extra in ({"files": ["prog.txt"]}, {"test": {"group": "base", "run": "true"}}, {"slug": "x"}):
            key = next(iter(extra))
            with self.subTest(extra=extra):
                self.assert_rejected(self.lang_file, "languages/c/language.json", extra,
                                     "field '%s' is not allowed here" % key)

    def test_unknown_meta_key_is_reported_with_the_allowed_keys(self):
        th.write_json(self.lang_file, self.language())
        data = self.meta()
        data["fils"] = ["typo"]
        th.write_json(self.meta_file, data)
        self.impls()
        self.assertEqual(hello.LOAD_ERRORS, [
            "languages/c/hello-world/meta.json: field 'fils' is not allowed here (allowed: files, test)"])

    def test_language_and_meta_fields_are_disjoint(self):
        self.assertFalse({f[0] for f in hello.LANGUAGE_FIELDS} & {f[0] for f in hello.META_FIELDS})


class RealCatalog(unittest.TestCase):
    def test_real_catalog_has_no_type_errors(self):
        impls = hello.load_implementations()
        self.assertEqual(hello.LOAD_ERRORS, [])
        self.assertEqual(sum(1 for i in impls if i["algorithm"] == hello.BASELINE), 452)


if __name__ == "__main__":
    unittest.main()
