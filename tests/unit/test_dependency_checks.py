from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from tools import dependency_checks


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, str]:
    root = tmp_path / "project"
    root.mkdir()
    monkeypatch.setenv("PATH", str(tmp_path), prepend=os.pathsep)

    def git(*args: str) -> str:
        return subprocess.check_output(["git", *args], cwd=root, text=True).strip()

    git("init", "-q")
    (root / "app.py").write_text("import previous\n", encoding="utf-8")
    (root / "requirements.txt").write_text("", encoding="utf-8")
    git("add", ".")
    git("-c", "user.email=test@example.invalid", "-c", "user.name=test", "commit", "-qm", "base")
    return root, git("rev-parse", "HEAD")


def stub(directory: Path, name: str, body: str) -> None:
    path = directory / name
    path.write_text(f"#!{sys.executable}\nimport json, sys\nfrom pathlib import Path\n" + body, encoding="utf-8")
    path.chmod(0o755)


def test_new_findings_ignore_line_drift_and_do_not_echo_logs(project: tuple[Path, str]) -> None:
    root, base = project
    (root / "app.py").write_text("\nimport previous\nimport added\n", encoding="utf-8")
    (root / "requirements.txt").write_text("orphan\n", encoding="utf-8")
    (root / "new.py").write_text("def extra(): pass\n", encoding="utf-8")
    index = (root / ".git/index").read_bytes()
    stub(root.parent, "deptry", """
assert sys.argv[1:3] == [".", "--json-output"]
assert not Path(".git").exists()
issues = []
for n, line in enumerate(Path("app.py").read_text().splitlines(), 1):
    if line:
        issues.append({"module": line.split()[1], "error": {"code": "DEP001", "message": "PRIVATE"},
                       "location": {"file": "app.py", "line": n}})
if Path("requirements.txt").read_text():
    issues.append({"module": "orphan", "error": {"code": "DEP002"},
                   "location": {"file": "requirements.txt", "line": None}})
Path(sys.argv[3]).write_text(json.dumps(issues))
sys.stderr.buffer.write(b"PRIVATE\\xff")
sys.exit(1)
""")
    stub(root.parent, "vulture", """
assert sys.argv[1:] == ["."]
assert not Path(".git").exists()
line = 2 if Path("new.py").exists() else 1
print(f"app.py:{line}: unused import 'previous' (90% confidence)")
if Path("new.py").exists():
    print("new.py:1: unused function 'extra' (60% confidence)")
sys.exit(3)
""")
    results = dependency_checks.dependency_findings(root, base, ["deptry", "vulture"])
    assert [item["severity"] for item in results] == ["review", "review", "advisory"]
    assert all(set(item) == {"severity", "check_id", "message"} for item in results)
    assert "PRIVATE" not in str(results) and "previous" not in str(results)
    assert "app.py:3" in str(results) and "DEP001" in str(results) and "added" in str(results)
    assert "requirements.txt" in str(results) and "DEP002" in str(results) and "orphan" in str(results)
    assert "new.py:1" in str(results) and "extra" in str(results)
    assert index == (root / ".git/index").read_bytes()
    assert not list(root.glob("*.json"))


def test_only_requested_tools_run(project: tuple[Path, str]) -> None:
    root, base = project
    stub(root.parent, "deptry", 'Path(sys.argv[3]).write_text("[]")\n')
    marker = root.parent / "ran"
    stub(root.parent, "vulture", f"Path({str(marker)!r}).touch()\n")
    assert dependency_checks.dependency_findings(root, base, []) == []
    assert dependency_checks.dependency_findings(root, base, ["deptry"]) == []
    assert not marker.exists()


def test_repeated_findings_are_counted(project: tuple[Path, str]) -> None:
    root, base = project
    (root / "app.py").write_text("import previous\nimport previous\n", encoding="utf-8")
    stub(root.parent, "vulture", """
for line in range(1, len(Path("app.py").read_text().splitlines()) + 1):
    print(f"app.py:{line}: unused import 'previous' (90% confidence, 1 line)")
sys.exit(3)
""")
    result, = dependency_checks.dependency_findings(root, base, ["vulture", "vulture"])
    assert result["severity"] == "advisory"
    assert result["message"] == "app.py:2 unused import 'previous' (90% confidence)"


def test_renamed_file_keeps_existing_debt(project: tuple[Path, str]) -> None:
    root, base = project
    (root / "app.py").rename(root / "moved.py")
    stub(root.parent, "vulture", """
path, = Path(".").glob("*.py")
print(f"{path}:1: unused import 'previous' (90% confidence)")
sys.exit(3)
""")
    assert dependency_checks.dependency_findings(
        root, base, ["vulture"], renamed_from={"moved.py": "app.py"}
    ) == []


def test_failure_identifies_snapshot_and_preserves_other_tool_results(project: tuple[Path, str]) -> None:
    root, base = project
    (root / "new.py").write_text("def extra(): pass\n", encoding="utf-8")
    stub(root.parent, "deptry", """
if Path("new.py").exists():
    sys.exit(2)
Path(sys.argv[3]).write_text("[]")
""")
    stub(root.parent, "vulture", """
if Path("new.py").exists():
    print("new.py:1: unused function 'extra' (60% confidence)")
    sys.exit(3)
""")
    failed, finding = dependency_checks.dependency_findings(root, base, ["deptry", "vulture"])
    assert failed["severity"] == "stop_ship" and "current" in failed["message"]
    assert finding["severity"] == "advisory" and "extra" in finding["message"]


@pytest.mark.parametrize("warning", [
    b'Warning: Skipping processing of PRIVATE.py because of the following error: "SyntaxError".',
    b"Could not parse dependency name from url https://example.invalid/PRIVATE.zip",
])
def test_deptry_skipped_input_blocks_even_with_clean_json(project: tuple[Path, str], warning: bytes) -> None:
    root, base = project
    (root / "broken.py").write_text("if invalid\n", encoding="utf-8")
    stub(root.parent, "deptry", f"""
Path(sys.argv[3]).write_text("[]")
sys.stderr.write("Scanning files...\\n")
if Path("broken.py").exists():
    sys.stderr.buffer.write({warning!r})
sys.stderr.write("\\nSuccess! No dependency issues found.\\n")
""")
    result, = dependency_checks.dependency_findings(root, base, ["deptry"])
    assert result["severity"] == "stop_ship"
    assert "current" in result["message"] and "skipped" in result["message"]
    assert "PRIVATE" not in str(result)


@pytest.mark.parametrize(("tool", "body"), [
    ("deptry", 'Path(sys.argv[3]).write_text("{}")'),
    ("deptry", 'Path(sys.argv[3]).write_text("[{}]"); sys.exit(1)'),
    ("deptry", 'sys.stderr.write("PRIVATE"); sys.exit(1)'),
    ("vulture", 'print("PRIVATE"); sys.exit(3)'),
    ("vulture", """sys.stderr.write("PRIVATE")
print("app.py:1: unused import 'previous' (90% confidence)")
sys.exit(3)"""),
    ("vulture", 'sys.stdout.buffer.write(b"PRIVATE\\xff"); sys.exit(1)'),
    ("vulture", 'sys.exit(3)'),
])
def test_bad_scan_is_not_clean(project: tuple[Path, str], tool: str, body: str) -> None:
    root, base = project
    stub(root.parent, tool, body)
    result, = dependency_checks.dependency_findings(root, base, [tool])
    assert result["severity"] == "stop_ship"
    assert result["check_id"] == f"MAINTAINABILITY_{tool.upper()}_FAILED"
    assert "PRIVATE" not in result["message"]


def test_missing_and_timeout(project: tuple[Path, str], monkeypatch: pytest.MonkeyPatch) -> None:
    root, base = project
    stub(root.parent, "vulture", "import time\ntime.sleep(10)")
    monkeypatch.setattr(dependency_checks, "TIMEOUT_SECONDS", 0.1)
    monkeypatch.setattr(dependency_checks.shutil, "which", lambda name: None if name == "deptry" else str(root.parent / name))
    results = dependency_checks.dependency_findings(root, base, ["deptry", "vulture"])
    assert [item["severity"] for item in results] == ["stop_ship", "stop_ship"]
    assert "PATH" in results[0]["message"]
    assert "timed out" in results[1]["message"]
