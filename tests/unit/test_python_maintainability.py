"""Behavioral cases for comparing two versions of one Python file."""

import unittest

from tools.python_maintainability import is_test_file, python_findings


APP = "src/example.py"
TEST = "tests/test_example.py"


class PythonMaintainabilityTests(unittest.TestCase):
    def test_python_test_file_classification_for_renames(self):
        for path in (TEST, "src/tests.py", "unit_test.py", "test/check.pyi"):
            self.assertTrue(is_test_file(path), path)
        for path in (APP, "tests/README.md", "src/testimony.py", "test_example.txt"):
            self.assertFalse(is_test_file(path), path)

    def check(self, path, before, after, expected, *, old_path=None):
        findings = python_findings(path, before.encode(), after.encode(), old_path=old_path)
        actual = []
        for finding in findings:
            self.assertEqual(set(finding), {"check_id", "severity", "message"})
            self.assertNotIn("PRIVATE", finding["message"])
            self.assertTrue(finding["message"].startswith(path + ":"))
            line = int(finding["message"][len(path) + 1:].split(":")[0])
            actual.append((line, finding["severity"], finding["check_id"]))
        self.assertEqual(actual, [(line, kind, "MAINTAINABILITY_" + rule) for line, kind, rule in expected])

    def test_directives_are_comments_not_strings_or_explanations(self):
        self.check("src/model.pyi", "", '''"""# noqa
@pytest.mark.skip
# type: ignore
"""
# Explain why this API accepts arbitrary plugin values.
# The label is "# noqa" in the editor.
value: str  # NoQa
other: str  # type: ignore  # PRIVATE
# ruff: noqa: F401
f: str  # type: ignore[attr-defined]
''', [
            (7, "stop_ship", "BLANKET_SUPPRESSION"),
            (8, "stop_ship", "BLANKET_SUPPRESSION"),
            (9, "review", "SCOPED_SUPPRESSION"),
            (10, "review", "SCOPED_SUPPRESSION"),
        ])

    def test_file_wide_mypy_and_inline_linter_suppressions(self):
        self.check(APP, "", "# mypy: ignore-errors\nx = f()  # note  # noqa\n", [
            (1, "stop_ship", "BLANKET_SUPPRESSION"), (2, "stop_ship", "BLANKET_SUPPRESSION"),
        ])

    def test_scoped_directive_does_not_hide_a_second_blanket_suppression(self):
        old = "value = f()  # type: ignore[assignment]"
        self.check(APP, old, old + "  # noqa", [(1, "stop_ship", "BLANKET_SUPPRESSION")])

    def test_moved_and_duplicated_debt(self):
        old = "from typing import Any\nx: Any = 1  # noqa\n"
        for offset in range(8):
            with self.subTest(offset=offset):
                self.check(APP, old, "\n" * offset + old + "y = 2\n", [])
        self.check(APP, old, old + "x: Any = 1  # noqa\n", [
            (3, "review", "ANY"),
            (3, "stop_ship", "BLANKET_SUPPRESSION"),
        ])
        self.check(APP, old, "y = 2  # noqa\n", [(1, "stop_ship", "BLANKET_SUPPRESSION")])

    def test_new_scoped_directive_and_temporary_workaround_need_review(self):
        self.check(APP, "import x  # noqa\n", """import x  # noqa: F401
# TODO: document the retry behavior.
# Temporary workaround until PRIVATE upgrades the database.
# HACK: retry forever.
""", [
            (1, "review", "SCOPED_SUPPRESSION"),
            (3, "review", "WORKAROUND"),
            (4, "review", "WORKAROUND"),
        ])
        self.check(APP, "", "# flake8: noqa\nimport x  # noqa: F\n", [
            (1, "stop_ship", "BLANKET_SUPPRESSION"), (2, "review", "SCOPED_SUPPRESSION"),
        ])
        self.check(APP, "x = 1 # noqa: F404", "x = 1  # NOQA:F404  # PRIVATE", [])

    def test_typing_and_mocks_use_standard_imports_not_unrelated_methods(self):
        source = """import typing as t
from typing import cast as trust
from unittest.mock import MagicMock as Stub
from sqlalchemy import cast
x: t.Any = trust(str, PRIVATE)
client = Stub()
z = cast(table.col, Text)
obj.cast(value)
"""
        self.check(APP, "", source, [
            (5, "review", "ANY"), (5, "review", "CAST"), (6, "review", "PRODUCTION_MOCK"),
        ])
        for path in (TEST, "tests/helpers.py", "conftest.py", "example_test.py"):
            self.check(path, "", source, [])

    def test_renames_reassess_production_exemptions(self):
        source = "from unittest.mock import Mock\nfrom typing import Any\nclient: Any = Mock()\n"
        self.check(APP, source, source, [
            (3, "review", "ANY"), (3, "review", "PRODUCTION_MOCK"),
        ], old_path="tests/helpers.py")
        self.check("tests/helpers.py", source, source, [], old_path=APP)
        self.check(APP, source, source, [], old_path="src/other.py")

    def test_rename_can_hide_tests_even_in_test_directory(self):
        source = "def test_one():\n    assert check()\n"
        self.check("tests/api.py", source, source, [(1, "review", "TEST_DISCOVERY")],
                   old_path="tests/test_api.py")
        self.check("docs/x.txt", source, source, [(1, "review", "TEST_DISCOVERY")], old_path="test_one.py")
        self.check("tests/api_test.py", source, source, [], old_path="tests/test_api.py")
        self.check("tests/api.py", "def test_one(): verify()", "def test_one(): verify()",
                   [(1, "review", "TEST_DISCOVERY")], old_path="tests/test_api.py")

    def test_skip_decorators_are_bound_to_the_target_test(self):
        case = "def test_two():\n    assert value\n"
        old = "@pytest.mark.skip\ndef test_one(): pass\n" + case
        self.check(TEST, old, old.replace("@pytest.mark.skip\n", "").replace(case, "@pytest.mark.skip\n" + case),
                   [(2, "stop_ship", "DISABLED_TEST")])
        for decorator, severity, rule in (
            ("pytest.mark.skip(reason='PRIVATE')", "stop_ship", "DISABLED_TEST"),
            ("pytest.mark.skipif(True, reason='PRIVATE')", "stop_ship", "DISABLED_TEST"),
            ("unittest.skip('PRIVATE')", "stop_ship", "DISABLED_TEST"),
            ("unittest.skipUnless(False, 'PRIVATE')", "stop_ship", "DISABLED_TEST"),
            ("pytest.mark.skipif(os.name != 'nt', reason='PRIVATE')", "review", "CONDITIONAL_SKIP"),
        ):
            with self.subTest(decorator=decorator):
                self.check(TEST, case, f"@{decorator}\n" + case, [(1, severity, rule)])

    def test_test_body_skip_and_conditional_skip_have_different_impact(self):
        self.check(TEST, "", """import pytest as pt
def test_one():
    pt.skip('PRIVATE')
async def test_two():
    if not has_service:
        pt.skip('PRIVATE')
def test_three():
    result.skip()
""", [(3, "stop_ship", "DISABLED_TEST"), (6, "review", "CONDITIONAL_SKIP")])

    def test_skip_keyword_and_multiple_conditions(self):
        case = "def test_api(): assert ready()\n"
        for marker in (
            "pytest.mark.skipif(condition=True, reason='offline')",
            "pytest.mark.skipif(False, True, reason='offline')",
            "pytest.mark.skipif(reason='offline')",
            "unittest.skipUnless(condition=False, reason='offline')",
        ):
            with self.subTest(marker=marker):
                self.check(TEST, case, f"@{marker}\n" + case, [(1, "stop_ship", "DISABLED_TEST")])
        self.check(TEST, case, "@pytest.mark.skipif(False, offline, reason='offline')\n" + case,
                   [(1, "review", "CONDITIONAL_SKIP")])
        self.check(TEST, case, "@pytest.mark.skipif(condition=False, reason='offline')\n" + case, [])

    def test_module_level_and_aliased_skip(self):
        self.check(TEST, "", "import pytest\npytest.skip('PRIVATE', allow_module_level=True)\n",
                   [(2, "stop_ship", "DISABLED_TEST")])
        self.check(TEST, "", "import pytest as p\npytestmark = [p.mark.skip(reason='PRIVATE')]\n",
                   [(2, "stop_ship", "DISABLED_TEST")])
        self.check(TEST, "", """from unittest import skipIf as omit
@omit(False, 'PRIVATE')
def test_one(): pass
@omit(True, 'PRIVATE')
def test_two(): pass
""", [(4, "stop_ship", "DISABLED_TEST")])

    def test_expected_failure_review_and_disabled_execution(self):
        case = "def test_api():\n    assert check()\n"
        marked = "@pytest.mark.xfail\n" + case
        self.check(TEST, case, marked, [(1, "review", "EXPECTED_FAILURE")])
        self.check(TEST, marked, "\n" + marked, [])
        self.check(TEST, marked, "@pytest.mark.xfail(run=False)\n" + case,
                   [(1, "stop_ship", "DISABLED_TEST")])
        self.check(TEST, case, "@pytest.mark.xfail(run=True, reason='PRIVATE')\n" + case,
                   [(1, "review", "EXPECTED_FAILURE")])
        self.check(TEST, "", "from pytest import xfail\ndef test_one(): xfail('PRIVATE')\n",
                   [(2, "review", "EXPECTED_FAILURE")])

    def test_coverage_review_uses_test_identity_including_class(self):
        old = """class First:
    def test_count(self):
        self.assertEqual(total(), 3)
class Second:
    def test_count(self):
        assert not failed()
"""
        self.check(TEST, old, old.replace("self.assertEqual(total(), 3)", "assert True"),
                   [(2, "review", "TEST_COVERAGE_REMOVED")])
        self.check(TEST, old, "", [
            (2, "review", "TEST_COVERAGE_REMOVED"), (5, "review", "TEST_COVERAGE_REMOVED"),
        ])
        self.check(TEST, old, old.replace("assert not failed()", "assert success()"), [])

    def test_unreadable_code_is_visible_and_does_not_masquerade_as_test_loss(self):
        for invalid in (b"def PRIVATE(:", b"\xff", b"# coding: nope\n", b"\x00", b"#" * 1_048_577):
            with self.subTest(size=len(invalid)):
                findings = python_findings(TEST, b"def test_ok(): assert ready()", invalid)
                self.assertEqual([x["check_id"] for x in findings], ["MAINTAINABILITY_PYTHON_UNCHECKED"])
                self.assertEqual(findings[0]["severity"], "review")
                self.assertNotIn("PRIVATE", findings[0]["message"])
