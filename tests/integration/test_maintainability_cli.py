from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]


def git(root, *args):
    return subprocess.check_output(["git", *args], cwd=root, text=True).strip()


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.email", "test@example.invalid")
    git(tmp_path, "config", "user.name", "Test")
    (tmp_path / "reader.py").write_text("result = 1  # noqa\n", encoding="utf-8")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-qm", "baseline")
    git(tmp_path, "tag", "base")
    return tmp_path


def check(root, *args, expected=0, base="base", script=None):
    command = [sys.executable, str(script)] if script else [
        sys.executable, str(ROOT / "tools/playbook.py"), "maintainability",
    ]
    result = subprocess.run([*command, "--root", str(root), f"--base={base}", *args],
                            capture_output=True, text=True, check=False)
    assert result.returncode == expected, (result.stdout, result.stderr)
    return json.loads(result.stdout)


def test_same_new_suppression_before_and_after_commit(repo):
    source = repo / "reader.py"
    source.write_text("result = 1  # noqa\nx = 2  # type: ignore\n", encoding="utf-8")
    before = check(repo, expected=1)
    git(repo, "add", ".")
    assert check(repo, expected=1) == before
    git(repo, "commit", "-qm", "change")
    assert check(repo, expected=1) == before
    assert before["base_commit"] == git(repo, "rev-parse", "base")
    assert before["status"] == "stop_ship"
    assert before["line_delta"] == 1
    assert len(before["signals"]) == 1
    assert "reader.py:2" in before["signals"][0]["message"]


def test_merge_base_excludes_changes_from_advanced_target_branch(repo):
    git(repo, "switch", "-qc", "target")
    (repo / "target.txt").write_text("unrelated")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "target moved")
    git(repo, "switch", "-qc", "topic", "base")
    (repo / "reader.py").write_text("result = 1  # noqa\nadded = True\n")
    git(repo, "commit", "-qam", "topic")
    report = check(repo, base="target")
    assert report["base_commit"] == git(repo, "rev-parse", "base")
    assert report["changed_files"] == ["reader.py"]
    assert report["status"] == "pass"


def test_new_files_are_counted_once_while_ignored_files_and_binary_data_are_skipped(repo):
    (repo / ".git/info/exclude").write_text("ignored.py\n")
    (repo / "ignored.py").write_text("x = 1  # noqa")
    (repo / "данные 1.py").write_text("a = 1\nb = 2  # noqa")
    (repo / "x.bin").write_bytes(b"\0\n")
    report = check(repo, expected=1)
    assert report["changed_files"] == ["x.bin", "данные 1.py"]
    assert report["line_delta"] == 2
    git(repo, "add", ".")
    assert check(repo, expected=1) == report


def test_rename_keeps_both_scope_paths_and_does_not_reintroduce_old_debt(repo):
    git(repo, "mv", "reader.py", "renamed.py")
    report = check(repo)
    assert report["changed_files"] == ["reader.py", "renamed.py"]
    assert report["line_delta"] == 0
    assert not report["signals"]


def test_no_comparison_is_never_a_clean_pass(repo):
    assert check(repo)["status"] == "advisory"
    for base in ("bad-base", "--all", ""):
        report = check(repo, expected=1, base=base)
        assert report["status"] == "stop_ship"
        assert report["signals"][0]["check_id"] == "MAINTAINABILITY_DIFF_UNAVAILABLE"


def test_changed_verification_needs_an_independent_review(repo):
    path = repo / ".github/workflows/ci.yml"
    path.parent.mkdir(parents=True)
    path.write_text("jobs:\n  test:\n    steps:\n      - run: pytest\n")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "required check")
    path.write_text("jobs:\n  test:\n    steps:\n      - run: pytest || true\n")
    report = check(repo, base="HEAD", expected=3)
    assert report["status"] == "review_required"
    assert report["signals"][0]["severity"] == "review"


def test_configured_cycle_includes_unchanged_module(repo):
    (repo / "src").mkdir()
    (repo / "src/a.py").write_text("import b\n")
    (repo / "src/b.py").write_text("x = 1\n")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "acyclic")
    (repo / "src/b.py").write_text("import a\n")
    assert check(repo, base="HEAD")["status"] == "pass"
    report = check(repo, "--python-root", "src", base="HEAD", expected=1)
    assert "MAINTAINABILITY_IMPORT_CYCLE" in {s["check_id"] for s in report["signals"]}
    assert check(repo, "--python-root", "../", expected=1)["status"] == "stop_ship"


def test_no_read_through_symlink(repo, tmp_path_factory):
    outside = tmp_path_factory.mktemp("outside") / "secret.py"
    outside.write_text("private = 1  # noqa\n")
    (repo / "link.py").symlink_to(outside)
    report = check(repo)
    assert report["changed_files"] == ["link.py"]
    assert not report["signals"]


def test_unstaged_rename_does_not_make_an_existing_suppression_new(repo):
    (repo / "reader.py").rename(repo / "moved.py")
    before = check(repo)
    git(repo, "add", "-A")
    assert check(repo) == before


@pytest.mark.parametrize("section", ["tool:pytest", "coverage:run", "mypy"])
def test_verification_settings_in_setup_cfg_require_review(repo, section):
    (repo / "setup.cfg").write_text(f"[{section}]\nexclude = tests/api\n")
    assert check(repo, expected=3)["signals"][0]["check_id"] == "MAINTAINABILITY_VERIFICATION_CHANGED"


def test_normal_project_metadata_does_not_trigger_lint_review(repo):
    (repo / "pyproject.toml").write_text('[project]\nname = "sample"\n')
    assert check(repo)["status"] == "pass"


@pytest.mark.parametrize("mode", ["lean-core", "standard", "strict"])
def test_scaffold_ships_an_independently_executable_checker(tmp_path, mode):
    target = tmp_path / "project"
    result = subprocess.run([
        sys.executable, str(ROOT / "tools/playbook.py"), "init", str(target), "--mode", mode,
        "--operational-pain", "Repeated requests create duplicate invoices.",
        "--current-workaround", "An operator removes duplicates manually.",
        "--first-proof-metric", "Repeated requests produce one invoice.",
        "--verify-argv", json.dumps(["{python}", "-c", "raise SystemExit(0)"]),
    ], text=True, capture_output=True)
    assert result.returncode == 0, result.stderr
    git(target, "init", "-q")
    git(target, "add", ".")
    git(target, "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "base")
    (target / "app.py").write_text("x = 1 # noqa\n")
    report = check(target, script=target / "tools/check_maintainability.py", base="HEAD", expected=1)
    assert report["signals"][0]["check_id"] == "MAINTAINABILITY_BLANKET_SUPPRESSION"


def test_verify_with_base_keeps_project_verification_and_independent_report(repo):
    (repo / "tools").mkdir()
    (repo / ".playbook").mkdir()
    (repo / ".playbook/project_verification.json").write_text("{}")
    verifier = repo / "tools/verify_project.py"
    verifier.write_text("print('PROJECT RAN')\n")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "configure project checks")
    (repo / "app.py").write_text("i = 0  # noqa\n")

    def verify(*args):
        return subprocess.run([sys.executable, str(ROOT / "tools/playbook.py"), "verify",
                               "--root", str(repo), *args], capture_output=True, text=True)

    assert verify().returncode == 0
    result = verify("--base", "HEAD")
    assert "PROJECT RAN" in result.stdout
    assert result.returncode == 1
    report = json.loads((repo / ".playbook-artifacts/maintainability.json").read_text())
    assert report["status"] == "stop_ship"
    verifier.write_text("raise SystemExit(17)\n")
    assert verify("--base", "HEAD").returncode == 17


@pytest.mark.parametrize("line, expected, verdict", [
    ("x = 0  # noqa", 1, "stop_ship"),
    ("x = 0  # noqa: F401", 3, "review_required"),
])
def test_fresh_session_keeps_the_separate_branch_verdict(repo, line, expected, verdict):
    def cli(command, *args):
        return subprocess.run([sys.executable, str(ROOT / "tools/playbook.py"), command,
                               "--root", str(repo), *args], capture_output=True, text=True)

    (repo / "tools").mkdir()
    (repo / ".playbook").mkdir()
    (repo / ".playbook/project_verification.json").write_text("{}")
    (repo / "tools/verify_project.py").write_text("raise SystemExit(0)\n")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "configure project verifier before the change")
    app = repo / "app.py"
    app.write_text(line + "\n")
    assert cli("verify", "--base", "HEAD").returncode == expected
    assert cli("verify").returncode == 0
    snapshot = json.loads(cli("status", "--json").stdout)
    report = snapshot["maintainability"]
    assert report["state"] == "RECORDED_UNVALIDATED"
    assert report["status"] == verdict
    assert report["base_commit"] == git(repo, "rev-parse", "HEAD")
    assert any(verdict in item for item in snapshot["next_actions"])
    handoff = cli("handoff").stdout
    assert verdict in handoff and report["base_commit"] in handoff
    app.write_text("x = 0\n")
    assert cli("verify", "--base", "HEAD").returncode == 0
    updated = json.loads(cli("status", "--json").stdout)
    assert updated["maintainability"]["status"] == "pass"
    assert not any(verdict in item for item in updated["next_actions"])


def test_invalid_maintainability_record_does_not_read_as_success(repo):
    report = repo / ".playbook-artifacts/maintainability.json"
    report.parent.mkdir()
    report.write_text('{"status":"pass"}')
    result = subprocess.run([sys.executable, str(ROOT / "tools/playbook.py"), "status",
                             "--root", str(repo), "--json"], capture_output=True, text=True)
    assert result.returncode == 2
    assert "maintainability" in result.stderr
