"""Compare Python source snapshots without importing or executing project code."""

from __future__ import annotations

import ast
from collections import Counter
import io
from pathlib import PurePosixPath
import re
import tokenize


_FIX = {
    "BLANKET_SUPPRESSION": "Remove the blanket suppression or target only the required rule.",
    "SCOPED_SUPPRESSION": "Fix the warning or explain why this specific suppression is needed.",
    "ANY": "Prefer a concrete type or document the dynamic boundary that needs Any.",
    "CAST": "Validate or narrow the value before relying on this cast.",
    "PRODUCTION_MOCK": "Use a real adapter here or move this mock to test support.",
    "WORKAROUND": "Resolve the workaround or record its reason and removal condition.",
    "DISABLED_TEST": "Restore the disabled test or narrow the skip to a missing prerequisite.",
    "CONDITIONAL_SKIP": "Verify this skip only excludes cases with a missing prerequisite.",
    "EXPECTED_FAILURE": "Check that xfail covers only a known failure and record when to remove it.",
    "TEST_DISCOVERY": "The rename may hide tests. Restore a test filename or verify collection.",
    "TEST_COVERAGE_REMOVED": "A test lost assertions. Restore them or identify equivalent coverage.",
    "PYTHON_UNCHECKED": "Comparison incomplete. Check both revisions for size, encoding and syntax.",
}
_BLOCKING = {"BLANKET_SUPPRESSION", "DISABLED_TEST"}
_DIRECTIVE = re.compile(
    r"(?<!\S)#\s*(?:(?:ruff|flake8)\s*:\s*)?(?:noqa\b(\s*:\s*[A-Z][\w, ]*)?|type:\s*ignore\b(\[[\w, -]+\])?|mypy:\s*ignore-errors\b)",
    re.I,
)
_WORKAROUND = re.compile(r"#\s*(?:TODO:\s*)?(?:(?:temporary\s+)?workaround\b|hack:|temporary fix\b)", re.I)
_MOCKS = {"Mock", "MagicMock", "AsyncMock", "PropertyMock", "create_autospec", "patch", "patch.object"}


class _Snapshot(ast.NodeVisitor):
    def __init__(self, code: bytes, tests: bool):
        self.tests = tests
        self.events: list[tuple[int, str, str]] = []
        self.coverage: dict[str, int] = {}
        self.definitions: dict[str, int] = {}
        self.scope = ""
        self.aliases: dict[str, str] = {}
        tree = ast.parse(code)
        self.direct_calls = {stmt.value for stmt in tree.body if isinstance(stmt, ast.Expr)}
        for node in tree.body:
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.asname:
                        self.aliases[alias.asname] = alias.name
            elif isinstance(node, ast.ImportFrom) and node.module:
                for alias in node.names:
                    self.aliases[alias.asname or alias.name] = f"{node.module}.{alias.name}"
        self._comments(code)
        self.visit(tree)

    def _comments(self, code: bytes) -> None:
        for token in tokenize.tokenize(io.BytesIO(code).readline):
            if token.type != tokenize.COMMENT:
                continue
            line, offset = token.start
            for match in _DIRECTIVE.finditer(token.string):
                rule = "SCOPED_SUPPRESSION" if match.lastindex else "BLANKET_SUPPRESSION"
                key = token.line[:offset].strip() + "".join(match[0].lower().split())
                self.events.append((line, rule, key))
            if _WORKAROUND.match(token.string):
                self.events.append((line, "WORKAROUND", token.string))

    def _name(self, node: ast.expr) -> str:
        parts = []
        while isinstance(node, ast.Attribute) and len(parts) < 4:
            parts.append(node.attr)
            node = node.value
        if not isinstance(node, ast.Name):
            return ""
        return ".".join((self.aliases.get(node.id, node.id), *reversed(parts)))

    def _skip_marker(self, marker: ast.expr) -> None:
        call = marker if isinstance(marker, ast.Call) else None
        name = self._name(call.func if call else marker)
        rule = "DISABLED_TEST"
        if name in {"pytest.mark.skipif", "unittest.skipIf", "unittest.skipUnless"} and call:
            # pytest skips if any condition holds, or if none were supplied.
            # unittest takes one condition followed by a reason.
            conditions = [kw.value for kw in call.keywords if kw.arg == "condition"]
            if not conditions:
                conditions = call.args if name == "pytest.mark.skipif" else call.args[:1]
            skip_on = name != "unittest.skipUnless"
            if conditions:
                literals = [c.value for c in conditions if isinstance(c, ast.Constant) and isinstance(c.value, bool)]
                if skip_on not in literals:
                    if len(literals) == len(conditions):
                        return
                    rule = "CONDITIONAL_SKIP"
            elif name != "pytest.mark.skipif" or any(kw.arg is None for kw in call.keywords):
                rule = "CONDITIONAL_SKIP"
        elif name == "pytest.mark.xfail":
            disabled = call and any(
                kw.arg == "run" and isinstance(kw.value, ast.Constant) and kw.value.value is False
                for kw in call.keywords
            )
            if not disabled:
                rule = "EXPECTED_FAILURE"
        elif name not in {"pytest.mark.skip", "unittest.skip"}:
            return
        self.events.append((marker.lineno, rule, self.scope))

    def visit_Assign(self, node: ast.Assign) -> None:
        if self.tests and any(isinstance(t, ast.Name) and t.id == "pytestmark" for t in node.targets):
            markers = node.value.elts if isinstance(node.value, (ast.List, ast.Tuple)) else [node.value]
            for marker in markers:
                self._skip_marker(marker)
        self.generic_visit(node)

    def _definition(self, node: ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        parent = self.scope
        self.scope = f"{parent}.{node.name}"
        if self.tests and (isinstance(node, ast.ClassDef) or node.name.startswith("test")):
            for decorator in node.decorator_list:
                self._skip_marker(decorator)
            if not isinstance(node, ast.ClassDef):
                self.definitions[self.scope] = node.lineno
                self.coverage[self.scope] = 0
                self.direct_calls.update(stmt.value for stmt in node.body if isinstance(stmt, ast.Expr))
        self.generic_visit(node)
        self.scope = parent

    visit_FunctionDef = visit_AsyncFunctionDef = visit_ClassDef = _definition

    def visit_Assert(self, node: ast.Assert) -> None:
        if self.scope in self.coverage and not isinstance(node.test, ast.Constant):
            self.coverage[self.scope] += 1
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        name = self._name(node.func)
        if self.tests:
            if self.scope in self.coverage and (name.startswith("self.assert") or name == "pytest.raises"):
                self.coverage[self.scope] += 1
            if name in {"pytest.skip", "self.skipTest"}:
                rule = "DISABLED_TEST" if node in self.direct_calls else "CONDITIONAL_SKIP"
                self.events.append((node.lineno, rule, self.scope))
            elif name == "pytest.xfail":
                self.events.append((node.lineno, "EXPECTED_FAILURE", self.scope))
        elif name in {"typing.cast", "typing_extensions.cast"}:
            self.events.append((node.lineno, "CAST", self.scope))
        elif name.startswith("unittest.mock.") and name.removeprefix("unittest.mock.") in _MOCKS:
            self.events.append((node.lineno, "PRODUCTION_MOCK", self.scope))
        self.generic_visit(node)

    def _reference(self, node: ast.Name | ast.Attribute) -> None:
        if not self.tests and self._name(node) in {"typing.Any", "typing_extensions.Any"}:
            self.events.append((node.lineno, "ANY", self.scope))
        self.generic_visit(node)

    visit_Name = visit_Attribute = _reference


def _finding(path: str, line: int, rule: str) -> dict[str, str]:
    return {
        "severity": "stop_ship" if rule in _BLOCKING else "review",
        "check_id": f"MAINTAINABILITY_{rule}",
        "message": f"{path}:{line}: {_FIX[rule]}",
    }


def is_test_file(path: str) -> bool:
    """Identify Python tests and test support by conventional repository paths."""
    file = PurePosixPath(path)
    return file.suffix in {".py", ".pyi"} and (
        any(part in {"test", "tests"} for part in file.parts[:-1])
        or file.stem in {"conftest", "tests", "test"}
        or file.stem.startswith("test_") or file.stem.endswith("_test")
    )


def _pytest_filename(path: str) -> bool:
    file = PurePosixPath(path)
    return file.suffix == ".py" and (file.stem.startswith("test_") or file.stem.endswith("_test"))


def python_findings(
    path: str, before: bytes, after: bytes, *, old_path: str | None = None,
) -> list[dict[str, str]]:
    """Allow moved debt, but catch extra occurrences in the same scope."""
    old_path = old_path or path
    if not old_path.endswith((".py", ".pyi")):
        before = b""
    if not path.endswith((".py", ".pyi")):
        after = b""
    if max(len(before), len(after)) > 1_048_576:
        return [_finding(path, 1, "PYTHON_UNCHECKED")]
    try:
        old = _Snapshot(before, is_test_file(old_path))
        new = _Snapshot(after, is_test_file(path))
    except (SyntaxError, ValueError, LookupError, RecursionError, tokenize.TokenError) as exc:
        return [_finding(path, getattr(exc, "lineno", None) or 1, "PYTHON_UNCHECKED")]

    debt = Counter((rule, key) for _, rule, key in old.events)
    added = []
    for line, rule, key in sorted(new.events):
        if debt[rule, key]:
            debt[rule, key] -= 1
        else:
            added.append((line, rule))
    if old.definitions and _pytest_filename(old_path) and not _pytest_filename(path):
        added.append((min(old.definitions.values()), "TEST_DISCOVERY"))
    else:
        for scope, count in old.coverage.items():
            if new.coverage.get(scope, 0) < count:
                added.append((new.definitions.get(scope, old.definitions[scope]), "TEST_COVERAGE_REMOVED"))
    return [_finding(path, line, rule) for line, rule in sorted(set(added))]
