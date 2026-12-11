"""Opt-in, local deptry and Vulture comparisons on disposable Git snapshots."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
from collections import Counter
from pathlib import Path

if __package__:
    from .git_changes import export_snapshots
else:
    from git_changes import export_snapshots


TIMEOUT_SECONDS = 60
SEVERITY = {"deptry": "review", "vulture": "advisory"}
RULES = {
    "DEP001": "missing dependency",
    "DEP002": "possibly unused dependency",
    "DEP003": "transitive dependency used directly",
    "DEP004": "development dependency used at runtime",
    "DEP005": "standard library module declared as a dependency",
}
VULTURE_LINE = re.compile(
    r"(.+\.py):([1-9]\d*): "
    r"(unused (?:attribute|class|function|import|method|property|variable) '\w+'"
    r"|unreachable code after '\w+'|unreachable 'else' (?:block|expression)"
    r"|unsatisfiable '(?:if|while|ternary)' condition|redundant if-condition)"
    r" \((100|\d{1,2})% confidence(?:, \d+ lines?)?\)"
)
Issue = tuple[str, str, int | None]


class ScanError(Exception):
    """A diagnostic suitable for public reports, without any command logs."""


def _deptry(report: Path) -> list[Issue]:
    records = json.loads(report.read_text(encoding="utf-8"))
    if not isinstance(records, list):
        raise ValueError
    issues = []
    for record in records:
        code, module = record["error"]["code"], record["module"]
        location = record["location"]
        if not re.fullmatch(r"[\w.-]+", module):
            raise ValueError
        issues.append((location["file"], f"{code} {RULES[code]} '{module}'", location["line"]))
    return issues


def _vulture(output: bytes) -> list[Issue]:
    issues = []
    for record in output.decode("utf-8").splitlines():
        match = VULTURE_LINE.fullmatch(record)
        if not match:
            raise ValueError
        path, line, message, confidence = match.groups()
        issues.append((path, f"{message} ({confidence}% confidence)", int(line)))
    return issues


def _scan(tool: str, executable: Path, snapshot: Path) -> list[Issue]:
    report = snapshot.with_suffix(".json")
    argv = [str(executable), "."]
    if tool == "deptry":
        argv.extend(["--json-output", str(report)])
    result = subprocess.run(argv, cwd=snapshot, stdin=subprocess.DEVNULL, capture_output=True, timeout=TIMEOUT_SECONDS)
    finding_code = 1 if tool == "deptry" else 3
    if result.returncode not in (0, finding_code):
        raise ScanError(f"exited with code {result.returncode}. Check inputs and configuration")
    if tool == "deptry" and not report.is_file():
        raise ScanError("produced no JSON report. Check configuration and dependency declarations")
    # deptry can produce valid, empty JSON after skipping unparseable inputs.
    if tool == "deptry" and re.search(rb"skipping processing of|could not parse dependency name", result.stderr, re.I):
        raise ScanError("skipped input. Check source syntax, notebooks and dependency declarations")
    # Vulture can exit 3 despite unreadable files or syntax errors on stderr.
    if tool == "vulture" and result.stderr:
        raise ScanError("reported diagnostics on stderr. Check Python files and configuration")
    try:
        issues = _deptry(report) if tool == "deptry" else _vulture(result.stdout)
        if bool(issues) != bool(result.returncode):
            raise ValueError
        for name, _, line in issues:
            path = Path(name)
            if path.anchor or ".." in path.parts or not name.isprintable() or not (snapshot / path).is_file():
                raise ValueError
            if line is not None and (type(line) is not int or line < 1):
                raise ValueError
    except (KeyError, TypeError, ValueError, RecursionError):
        raise ScanError("returned unexpected output. Check tool version and output settings") from None
    return issues


def _failed(tool: str, reason: str) -> dict[str, str]:
    return {"check_id": f"MAINTAINABILITY_{tool.upper()}_FAILED", "severity": "stop_ship", "message": f"{tool} {reason}"}


def _compare(tool: str, before: Path, after: Path, renamed_from: dict[str, str]) -> list[dict[str, str]]:
    binary = shutil.which(tool)
    if not binary:
        return [_failed(tool, "is missing from PATH. Activate the project environment")]
    executable = Path(binary).absolute()
    stage = "base scan"
    try:
        # Count repeated diagnostics, but tolerate line shifts in unchanged code.
        old = Counter((path, issue) for path, issue, _ in _scan(tool, executable, before))
        stage = "current scan"
        current = _scan(tool, executable, after)
    except subprocess.TimeoutExpired:
        return [_failed(tool, f"{stage} timed out after {TIMEOUT_SECONDS}s. Check scan scope")]
    except ScanError as error:
        return [_failed(tool, f"{stage} {error}")]
    except OSError:
        return [_failed(tool, f"{stage} failed. Check executable and file permissions")]

    findings = []
    for path, issue, line in current:
        identity = (renamed_from.get(path, path), issue)
        if old[identity]:
            old[identity] -= 1
            continue
        where = f"{path}:{line}" if line else path
        findings.append({
            "check_id": f"MAINTAINABILITY_{tool.upper()}",
            "severity": SEVERITY[tool],
            "message": f"{where} {issue}",
        })
    return findings


def dependency_findings(
    root: Path, base_commit: str, checks: list[str], *, renamed_from: dict[str, str] | None = None
) -> list[dict[str, str]]:
    if not checks:
        return []
    if set(checks) - SEVERITY.keys():
        raise ValueError("Only deptry and vulture are supported")
    tools = list(dict.fromkeys(checks))
    try:
        with tempfile.TemporaryDirectory() as directory:
            before, after = Path(directory) / "base", Path(directory) / "current"
            before.mkdir()
            after.mkdir()
            export_snapshots(root, base_commit, before, after)
            return [item for tool in tools for item in _compare(tool, before, after, renamed_from or {})]
    except (OSError, ValueError):
        return [_failed(tool, "cannot compare snapshots. Check the Git base and working tree") for tool in tools]
