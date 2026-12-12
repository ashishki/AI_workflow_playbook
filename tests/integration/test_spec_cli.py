"""Public contract for spec links, observed cases and fresh-session state."""
import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "tools/playbook.py"
CASE = "test_keys.py::Keys::test_order"


def cli(root, *args, expected=0):
    proc = subprocess.run([sys.executable, CLI, *args, "--root", root], capture_output=True, text=True)
    assert proc.returncode == expected, (proc.stdout, proc.stderr)
    return proc.stdout


def git(root, *args):
    return subprocess.check_output(["git", "-c", "user.name=Test", "-c", "user.email=t@example.invalid",
                                    *args], cwd=root, text=True).strip()


@pytest.fixture(scope="module")
def template(tmp_path_factory):
    root = tmp_path_factory.mktemp("example") / "existing"
    (root / "docs/specs").mkdir(parents=True)
    (root / "docs/specs/keys.spec.md").write_text("# Keys\n\n## INV-1: Keep order\nB A B gives B A.\n")
    (root / "docs/tasks.md").write_text(f"""### T01: Keys
Owner: codex
Type: test
Phase: 1
Objective: Keep the first key.
Acceptance-Criteria:
  - id: INV-1
    description: Keep order.
    test: {CASE}
    verify: project_verification
Files:
  - keys.py
Verification: python -m unittest -v
""")
    (root / "keys.py").write_text("def unique(xs): return list(dict.fromkeys(xs))\n")
    (root / "test_keys.py").write_text("""import unittest
from keys import unique
class Keys(unittest.TestCase):
    def test_order(self):
        self.assertEqual(unique('BAB'), ['B', 'A'])
    def test_order_extra(self):
        self.assertEqual(unique(''), [])
""")
    (root / ".gitignore").write_text(".playbook-artifacts/\n__pycache__/\n")
    init = subprocess.run([sys.executable, CLI, "init", root, "--retrofit", "--apply", "--verify-argv",
                           json.dumps(["{python}", "-m", "unittest", "-v"])], capture_output=True, text=True)
    assert init.returncode == 0, init.stderr
    git(root, "init", "-q")
    git(root, "add", ".")
    git(root, "commit", "-qm", "base")
    return root


@pytest.fixture
def project(template, tmp_path):
    return shutil.copytree(template, tmp_path / "existing")


def trace(root, expected=1):
    return json.loads(cli(root, "spec", "trace", "--json", expected=expected))["criteria"][0]


def test_static_check_and_trace_do_not_run_the_project(project):
    verifier = project / "tools/verify_project.py"
    verifier.write_text("open('ran', 'w').close()\n")
    artifacts = project / ".playbook-artifacts"
    before = {p: p.read_bytes() for p in artifacts.rglob("*") if p.is_file()}
    report = json.loads(cli(project, "spec", "check", "--json"))
    assert report["status"] == "valid"
    row = trace(project)
    assert (row["id"], row["task"], row["test"], row["check"]) == ("INV-1", "T01", CASE, "project_verification")
    assert row["status"] == "not_run"
    assert not (project / "ran").exists()
    assert {p: p.read_bytes() for p in artifacts.rglob("*") if p.is_file()} == before


@pytest.mark.parametrize("old,new,issue", [
    ("INV-1", "INV-2", "INV-1"),
    ("project_verification", "python -c bad", "check"),
    ("test_keys.py", "../other.py", "path"),
    ("test_keys.py", "absent.py", "absent.py"),
    ("test_order", "test_missing", "test_missing"),
])
def test_bad_links_block_check(project, old, new, issue):
    task = project / "docs/tasks.md"
    task.write_text(task.read_text().replace(old, new))
    assert issue in cli(project, "spec", "check", expected=1)


def test_duplicate_or_unlinked_rules_are_visible(project):
    other = project / "docs/specs/other.spec.md"
    other.write_text("## INV-1: Repeated\n## INV-2: No coverage\n")
    text = cli(project, "spec", "check", expected=1)
    assert "duplicate" in text and "INV-2" in text


def test_markdown_indented_rules_are_not_silently_ignored(project):
    spec = project / "docs/specs/keys.spec.md"
    spec.write_text(spec.read_text() + "   ## INV-2: Missing\n##\tINV-3: Also missing\n")
    output = cli(project, "spec", "check", expected=1)
    assert "INV-2" in output and "INV-3" in output


def test_repeated_design_slice_is_ambiguous(project):
    task = project / "docs/tasks.md"
    task.write_text(task.read_text() + "Slice-ID: F01-S1\nDesign-Refs: docs/design/F01.design.json\n")
    registry = project / "docs/design/F01.design.json"
    registry.parent.mkdir()
    registry.write_text(json.dumps({"schema_version": "playbook.feature_design.v1",
                                    "slices": [{"slice_id": "F01-S1"}] * 2}))
    assert "ambiguous design slice" in cli(project, "spec", "check", expected=1)


@pytest.mark.parametrize("discovery", ["discover", "DISCOVER"])
def test_discovery_cannot_substitute_a_different_test_file(project, discovery):
    other = project / "other"
    other.mkdir()
    tests = project / "test_keys.py"
    (other / tests.name).write_bytes(tests.read_bytes())
    tests.write_text(tests.read_text().replace("self.assertEqual(unique('BAB'), ['B', 'A'])", "self.fail()"))
    config = project / ".playbook/project_verification.json"
    data = json.loads(config.read_text())
    data["checks"][0]["argv"] = ["{python}", "-m", "unittest", discovery, "-s", "other", "-v"]
    config.write_text(json.dumps(data))
    cli(project, "verify")
    assert trace(project)["observed"] == "unknown"


def test_unittest_dotted_filename_cannot_match_a_package():
    from tools.spec_trace import case_outcome
    outcome = "test_order (other.test_keys.Keys.test_order) ... ok\n"
    argv = ["python", "-m", "unittest", "-v"]
    assert case_outcome("other." + CASE, argv, "", outcome) == "unknown"
    assert case_outcome("other/" + CASE, argv, "", outcome) == "passed"


def test_old_success_without_snapshot_is_unknown(project):
    cli(project, "verify")
    row = trace(project)
    assert row["observed"] == "passed" and row["status"] == "unknown"


def test_skipped_test_is_not_covered_by_a_green_suite(project):
    path = project / "test_keys.py"
    path.write_text(path.read_text().replace("    def test_order(", "    @unittest.skip('later')\n    def test_order("))
    cli(project, "verify")
    assert trace(project)["observed"] == "skipped"


def test_design_slice_link_is_resolved_without_approval(project):
    task = project / "docs/tasks.md"
    task.write_text(task.read_text() + "Slice-ID: F01-S1\nDesign-Refs: docs/design/F01.design.json\n")
    registry = project / "docs/design/F01.design.json"
    registry.parent.mkdir()
    registry.write_text(json.dumps({"schema_version": "playbook.feature_design.v1", "slices": []}))
    assert "F01-S1" in cli(project, "spec", "check", expected=1)
    registry.write_text(json.dumps({"schema_version": "playbook.feature_design.v1",
                                    "slices": [{"slice_id": "F01-S1", "status": "planned"}]}))
    assert trace(project)["slice_id"] == "F01-S1"


def test_unittest_method_is_exact_with_both_verbose_formats():
    from tools.spec_trace import case_outcome
    argv = ["python", "-m", "unittest", "-v"]
    older = "test_order (test_keys.Keys) ... ok\n"
    newer = "test_order (test_keys.Keys.test_order) ... ok\n"
    for line in (older, newer):
        assert case_outcome(CASE, argv, "", line) == "passed"
        assert case_outcome(CASE, argv, "", line.replace("Keys", "Other")) == "unknown"
        assert case_outcome(CASE, argv, "", line.replace("test_order ", "test_order_extra ")) == "unknown"
    assert case_outcome(CASE, argv, "", older + newer) == "unknown"
    assert case_outcome(CASE, argv, "", newer.replace(".test_order)", ".test_other)")) == "unknown"


def test_verbose_pytest_requires_one_exact_case():
    from tools.spec_trace import case_outcome
    argv = ["python", "-m", "pytest", "-v"]
    line = CASE + " PASSED [100%]\n"
    assert case_outcome(CASE, argv, line, "") == "passed"
    assert case_outcome(CASE, argv, line + line, "") == "unknown"
    assert case_outcome(CASE, argv, line.replace("order", "order_extra"), "") == "unknown"
    assert case_outcome(CASE, argv, line.replace("PASSED", "XFAIL"), "") == "skipped"
    assert case_outcome(CASE, argv, "1 passed", "") == "unknown"


def test_real_pytest_function_is_bound_to_its_outcome(project):
    task = project / "docs/tasks.md"
    task.write_text(task.read_text().replace(CASE, "test_keys.py::test_order")
                    .replace("unittest -v", "pytest -v --color=no"))
    (project / "test_keys.py").write_text(
        "from keys import unique\ndef test_order():\n    assert unique('BAB') == ['B', 'A']\n")
    config = project / ".playbook/project_verification.json"
    data = json.loads(config.read_text())
    data["checks"][0]["argv"] = ["{python}", "-m", "pytest", "-v", "--color=no"]
    config.write_text(json.dumps(data))
    cli(project, "verify", "--spec")
    assert trace(project, 0)["status"] == "verified"
    (project / "keys.py").write_text("def unique(xs): return sorted(set(xs))\n")
    assert trace(project)["status"] == "stale"
    cli(project, "verify", "--spec", expected=1)
    assert trace(project)["observed"] == "failed"


def test_verify_and_fresh_session_report_a_specific_criterion(project):
    cli(project, "verify", "--spec", "--base", "HEAD")
    row = trace(project, 0)
    assert row["status"] == "verified" and row["observed"] == "passed"
    assert row["base_commit"] == git(project, "rev-parse", "HEAD")
    assert len(row["input_sha256"]) == 64
    snapshot = json.loads(cli(project, "status", "--json"))
    assert snapshot["specification"]["status"] == "verified"
    assert "INV-1" in cli(project, "handoff")
    (project / ".playbook-artifacts/unrelated.log").write_text("noise")
    assert trace(project, 0)["status"] == "verified"
    (project / "keys.py").write_text("def unique(xs): return sorted(set(xs))\n")
    assert trace(project)["status"] == "stale"
    assert "stale" in cli(project, "handoff")
    cli(project, "verify", "--spec", expected=1)
    assert trace(project)["status"] == "failed"


@pytest.mark.parametrize("filename", ["test_keys.py", "docs/specs/keys.spec.md", "docs/tasks.md",
                                      "tools/verify_project.py", ".playbook/project_verification.json"])
def test_changed_input_invalidates_evidence_without_commit(project, filename):
    cli(project, "verify", "--spec")
    path = project / filename
    path.write_text(path.read_text() + "\n")
    row = trace(project)
    assert row["status"] == "stale" and filename in row["changed_inputs"]


def test_tampered_logs_and_replaced_result_cannot_pass(project):
    cli(project, "verify", "--spec")
    result = project / ".playbook-artifacts/project_verification.json"
    payload = json.loads(result.read_text())
    log = project / payload["checks"][0]["stderr_ref"]["path"]
    original = log.read_bytes()
    log.write_text("fabricated")
    assert trace(project)["status"] == "invalid"
    log.write_bytes(original)
    result.write_text(result.read_text() + " ")
    assert trace(project)["status"] == "stale"


def test_skip_and_unselected_case_never_verify_a_rule(project):
    tests = project / "test_keys.py"
    tests.write_text(tests.read_text().replace("    def test_order(", "    @unittest.skip('later')\n    def test_order("))
    cli(project, "verify", "--spec", expected=1)
    assert trace(project)["status"] == "skipped"
    config = project / ".playbook/project_verification.json"
    data = json.loads(config.read_text())
    data["checks"][0]["argv"].append("test_keys.Keys.test_order_extra")
    config.write_text(json.dumps(data))
    cli(project, "verify", "--spec", expected=1)
    assert trace(project)["status"] == "unknown"


def test_touching_an_old_result_cannot_certify_changed_code(project):
    cli(project, "verify", "--spec")
    (project / "keys.py").write_text("def unique(xs): return []\n")
    (project / "tools/verify_project.py").write_text(
        "from pathlib import Path\nPath('.playbook-artifacts/project_verification.json').touch()\n")
    cli(project, "verify", "--spec", expected=1)
    assert trace(project)["status"] != "verified"


def test_required_check_without_a_rule_still_needs_intact_logs(project):
    config = project / ".playbook/project_verification.json"
    data = json.loads(config.read_text())
    data["checks"].append({"id": "other", "argv": ["{python}", "-c", "print(123)"], "required": True})
    config.write_text(json.dumps(data))
    cli(project, "verify", "--spec")
    assert trace(project, 0)["status"] == "verified"
    report = json.loads((project / ".playbook-artifacts/project_verification.json").read_text())
    other = next(check for check in report["checks"] if check["id"] == "other")
    (project / other["stdout_ref"]["path"]).write_text("different")
    assert trace(project)["status"] != "verified"


def test_nested_project_tracks_repository_head(project):
    nested = project / "package"
    shutil.copytree(project, nested, ignore=shutil.ignore_patterns(".git", "package"))
    cli(nested, "verify", "--spec")
    assert trace(nested, 0)["base_commit"] == git(project, "rev-parse", "HEAD")
    git(project, "commit", "--allow-empty", "-qm", "new head")
    assert trace(nested)["status"] == "stale"


def test_historical_evidence_does_not_replace_a_task_check(project):
    task = project / "docs/tasks.md"
    task.write_text(task.read_text().split("Verification:")[0] + "Status: done\nEvidence: already tested\n")
    assert "Verification" in cli(project, "spec", "check", expected=1)


def test_old_report_cannot_be_rebound_by_noop_verifier(project):
    cli(project, "verify", "--spec")
    (project / "tools/verify_project.py").write_text("raise SystemExit(0)\n")
    cli(project, "verify", "--spec", expected=1)
    assert trace(project)["status"] != "verified"


def test_mutation_during_verification_is_never_certified(project):
    old = (project / "keys.py").read_bytes()
    path = project / "test_keys.py"
    path.write_text("from pathlib import Path\nPath('keys.py').write_text('def unique(xs): return list(dict.fromkeys(xs))  # edit\\n')\n"
                    + path.read_text())
    cli(project, "verify", "--spec", expected=1)
    assert trace(project)["status"] == "stale"
    (project / "keys.py").write_bytes(old)
    assert trace(project)["status"] == "stale"


def test_move_of_base_and_deletion_of_test_block_current_proof(project):
    git(project, "branch", "comparison")
    cli(project, "verify", "--spec", "--base", "comparison")
    git(project, "branch", "-D", "comparison")
    assert trace(project)["status"] == "stale"
    (project / "test_keys.py").unlink()
    assert "test_keys.py" in cli(project, "spec", "trace", expected=1)


def test_invalid_task_cannot_supply_a_spec_without_a_task_check(project):
    path = project / "docs/tasks.md"
    path.write_text(path.read_text().split("Verification:")[0])
    assert "Verification" in cli(project, "spec", "check", expected=1)


def test_interrupted_or_malformed_record_never_reuses_previous_success(project):
    cli(project, "verify", "--spec")
    path = project / ".playbook-artifacts/spec_evidence.json"
    version = json.loads(path.read_text())["schema_version"]
    path.write_text(json.dumps({"schema_version": version, "state": "pending"}))
    assert trace(project)["status"] == "unknown"
    path.write_text(json.dumps({"schema_version": version, "state": "recorded", "inputs": {"rules": []}}))
    assert json.loads(cli(project, "status", "--json"))["specification"]["status"] == "invalid"


def test_other_failure_does_not_relabel_a_passing_case_or_certify_the_suite(project):
    tests = project / "test_keys.py"
    tests.write_text(tests.read_text().replace("self.assertEqual(unique(''), [])", "self.fail('different case')"))
    cli(project, "verify", "--spec", expected=1)
    row = trace(project)
    assert row["observed"] == "passed"
    assert row["status"] != "verified"


def test_invoice_example_takes_a_changed_rule_through_red_and_green(tmp_path):
    target = tmp_path / "invoice"
    cmd = [sys.executable, ROOT / "examples/engineering/demo.py", "--spec", "--output", target]
    run = subprocess.run(cmd, capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    result = json.loads(run.stdout)["spec"]
    assert result["two_case_exit"] == 0 and result["changed_state"] == "stale"
    assert result["order_failure"] == "failed"
    assert result["final"] == {"INV-01": "verified", "INV-02": "verified", "INV-03": "verified"}
    assert "INV-03: verified" in (target / "SPEC_HANDOFF.md").read_text()
    assert "verify --spec" in (target / "AGENTS.md").read_text()
    assert not (target / "CLAUDE.md").exists()
    assert subprocess.run(cmd, capture_output=True).returncode != 0
    assert trace(target, 0)["status"] == "verified"


def test_new_project_demonstrates_spec_before_fix_without_closing_owner_tasks(tmp_path):
    target = tmp_path / "new"
    cmd = [sys.executable, ROOT / "examples/engineering/demo.py", "--new", "--output", target]
    run = subprocess.run(cmd, capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    baseline = json.loads((target / ".playbook-artifacts/first-failure.json").read_text())
    assert [(r["id"], r["observed"]) for r in baseline["criteria"]] == [("INV-01", "failed"), ("INV-02", "passed")]
    result = json.loads(run.stdout)["spec"]
    assert result["order_failure"] == "failed"
    assert result["final"] == {"INV-01": "verified", "INV-02": "verified", "INV-03": "verified"}
    state = json.loads(cli(target, "status", "--json"))
    assert state["tasks"]["current"]["task_id"] == "T01"
    assert state["tasks"]["current"]["status"] == "planned"
    assert state["specification"]["status"] == "verified"
    assert "Contract Lite" in (target / "docs/tasks.md").read_text()
    assert not (target / "docs/CONTRACT_LITE.md").exists()
    assert subprocess.run(cmd, capture_output=True).returncode != 0
