from __future__ import annotations

import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/playbook-checks.yml"


def test_ci_actions_are_immutable_and_least_privilege() -> None:
    workflow = WORKFLOW.read_text(encoding="utf-8")
    action_refs = re.findall(r"uses:\s*([^@\s]+)@([^\s#]+)", workflow)

    assert action_refs
    assert all(re.fullmatch(r"[0-9a-f]{40}", revision) for _, revision in action_refs)
    assert "\npermissions:\n  contents: read\n" in workflow
    assert workflow.count("persist-credentials: false") == 1


def test_engineering_ci_covers_optional_tools_without_an_os_matrix() -> None:
    workflow = WORKFLOW.read_text(encoding="utf-8")
    for path in WORKFLOW.parent.iterdir():
        if path.suffix in {".yml", ".yaml"}:
            assert "matrix.os" not in path.read_text(encoding="utf-8"), path
    for command in (
        "python tools/verify_playbook.py --root .",
        'python -m engineering.experiments.check_kit --base "$PR_BASE"',
        "python engineering/addons/bundle.py check",
        "python -m unittest discover -s engineering/addons",
        "python -m unittest discover -s engineering/conversation-index",
        "python tools/skill_security_gate.py --root . --discover-agent-skills",
    ):
        assert command in workflow
