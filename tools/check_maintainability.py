#!/usr/bin/env python3
"""Check new maintainability issues against a Git base with optional task constraints."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
from typing import Any

if __package__:
    from . import feature_design_lib, git_changes, playbook_validate
    from .dependency_checks import dependency_findings
    from .import_cycles import cycle_findings
    from .python_maintainability import is_test_file, python_findings
else:
    import feature_design_lib
    import git_changes
    import playbook_validate
    from dependency_checks import dependency_findings
    from import_cycles import cycle_findings
    from python_maintainability import is_test_file, python_findings


_VERIFICATION_FILES = {
    ".playbook/project_verification.json", "tools/verify_project.py", ".gitlab-ci.yml",
    ".pre-commit-config.yaml", "pytest.ini", "tox.ini", "mypy.ini", ".mypy.ini",
    "ruff.toml", ".ruff.toml", ".flake8", "pyrightconfig.json", ".coveragerc",
}
_TOOL_SECTION = re.compile(r"^\[(?:tool[.:])?(?:pytest|mypy|ruff|flake8|coverage|pyright|deptry|vulture)(?:[.:\]\-]|$)")


def verification_lines(name: str, source: bytes) -> list[str]:
    lines = []
    shared = Path(name).name in {"pyproject.toml", "setup.cfg"}
    selected = not shared
    for line in source.decode("utf-8", errors="replace").splitlines():
        stripped = line.strip()
        if shared and stripped.startswith("["):
            selected = bool(_TOOL_SECTION.match(stripped))
        if selected and stripped and not stripped.startswith("#"):
            lines.append(line)
    return lines


def is_control(name: str) -> bool:
    return (name in _VERIFICATION_FILES or Path(name).name in {"pyproject.toml", "setup.cfg"}
            or name.startswith(".github/workflows/") or Path(name).name in _VERIFICATION_FILES)


def source_findings(root: Path, diff: git_changes.Changes) -> list[dict[str, str]]:
    signals = []
    selected = {p for p in diff.files if p.endswith((".py", ".pyi")) or is_control(p)}
    originals = dict(git_changes.baseline_files(root, diff.base, selected.__contains__)) if selected else {}
    for name in sorted(selected):
        old_name = diff.renamed_from.get(name, name)
        path = git_changes.working_file(root, name)
        before = originals.get(old_name, b"")
        after = path.read_bytes() if path else b""
        if is_control(name) and verification_lines(name, before) != verification_lines(name, after):
            signals.append({
                "severity": "review",
                "check_id": "MAINTAINABILITY_VERIFICATION_CHANGED",
                "message": f"{name}: compare required commands, exclusions and failure handling "
                           "with the base. Have an independent reviewer verify equivalent coverage.",
            })
        if name.endswith((".py", ".pyi")) and name in diff.lines:
            signals.extend(python_findings(name, before, after, old_path=old_name))
    for new, old in diff.renamed_from.items():
        if is_test_file(old) and not new.endswith((".py", ".pyi")):
            signals.extend(python_findings(new, originals.get(old, b""), b"", old_path=old))
    return signals


def import_findings(root: Path, base: str, roots: list[str]) -> list[dict[str, str]]:
    for item in roots:
        path = Path(item)
        if not item or path.anchor or ".." in path.parts or (root / path).resolve() != root / path:
            raise ValueError("Use repository-relative, unlinked Python import roots.")
    normalized = [Path(item).as_posix() for item in roots]

    def include(name: str) -> bool:
        return name.endswith(".py") and any(p == "." or name.startswith(p + "/") for p in normalized)

    before = dict(git_changes.baseline_files(root, base, include))
    after = dict(git_changes.working_files(root, include))
    for prefix in normalized:
        if not any(prefix == "." or name.startswith(prefix + "/") for name in after.keys() | before.keys()):
            raise ValueError(f"No Python sources under import root {prefix!r}. Check --python-root.")
    return cycle_findings(before, after, normalized)


def load_task(root: Path, task_id: str) -> dict[str, Any]:
    for block in playbook_validate.parse_task_blocks(root / "docs/tasks.md"):
        if block.task_id == task_id:
            return block.to_record()
    raise ValueError(f"task {task_id} not found")


def load_design_and_slice(root: Path, task: dict[str, Any]) -> tuple[dict[str, Any] | None, dict[str, Any] | None, list[dict[str, str]]]:
    signals: list[dict[str, str]] = []
    for ref in task.get("design_refs", []):
        path, _raw = playbook_validate.design_registry_path(root, ref)
        if path is None or not path.exists():
            continue
        findings, design = feature_design_lib.validate_design_file(root, path)
        if any(finding.severity == "error" for finding in findings):
            signals.append({"severity": "stop_ship", "check_id": "MAINTAINABILITY_DESIGN_INVALID", "message": "required design has validation errors"})
        if design is None:
            continue
        slice_item = feature_design_lib.find_slice(design, str(task.get("slice_id", ""))) if task.get("slice_id") else None
        return design, slice_item, signals
    return None, None, signals


def evaluate(
    root: Path, task_id: str = "", base: str = "HEAD", *,
    changes: git_changes.Changes | None = None, python_roots: list[str] | None = None,
    tools: list[str] | None = None,
) -> dict[str, Any]:
    root = root.resolve()
    task = load_task(root, task_id) if task_id else {}
    design, slice_item, signals = load_design_and_slice(root, task)
    if changes is None:
        changes = git_changes.changes_since(root, git_changes.resolve_base(root, base))
    files = changes.files
    line_delta = sum(changes.lines.values())
    if not files:
        signals.append({"severity": "advisory", "check_id": "MAINTAINABILITY_NO_DIFF",
                        "message": "No changes observed. Check the comparison base before accepting."})
    signals.extend(source_findings(root, changes))
    if python_roots:
        signals.extend(import_findings(root, changes.base, python_roots))
    if tools:
        signals.extend(dependency_findings(root, changes.base, tools, renamed_from=changes.renamed_from))
    budget = feature_design_lib.parse_change_budget(task.get("change_budget") or (slice_item or {}).get("change_budget"))
    if "files" in budget and len(files) > budget["files"]:
        signals.append(
            {
                "severity": "advisory",
                "check_id": "MAINTAINABILITY_CHANGE_BUDGET_FILES",
                "message": f"changed files {len(files)} exceed budget {budget['files']}",
            }
        )
    if "lines" in budget and line_delta > budget["lines"]:
        signals.append(
            {
                "severity": "advisory",
                "check_id": "MAINTAINABILITY_CHANGE_BUDGET_LINES",
                "message": f"line delta {line_delta} exceeds budget {budget['lines']}",
            }
        )
    if slice_item is not None:
        outside, forbidden = feature_design_lib.task_files_within_slice(files, slice_item)
        for path in forbidden:
            signals.append(
                {
                    "severity": "stop_ship",
                    "check_id": "MAINTAINABILITY_FORBIDDEN_FILE",
                    "message": f"changed forbidden file {path}",
                }
            )
        for path in outside:
            signals.append(
                {
                    "severity": "advisory",
                    "check_id": "MAINTAINABILITY_OUTSIDE_ALLOWED_FILES",
                    "message": f"changed file outside approved slice tree {path}",
                }
            )
    if design is None and task.get("planning_depth") in {"compact_design", "designed_slices"}:
        signals.append({"severity": "stop_ship", "check_id": "MAINTAINABILITY_DESIGN_MISSING", "message": "task requires design but no design registry was loaded"})
    levels = {item["severity"] for item in signals}
    status = "advisory" if signals else "pass"
    if "review" in levels:
        status = "review_required"
    if "stop_ship" in levels:
        status = "stop_ship"
    return {
        "schema_version": "playbook.maintainability_check.v1",
        "task_id": task_id,
        "base_commit": changes.base,
        "python_roots": python_roots or [],
        "tools": tools or [],
        "changed_files": files,
        "changed_file_count": len(files),
        "line_delta": line_delta,
        "signals": signals,
        "status": status,
    }


def add_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--base", help="Compare the worktree to the merge base of REF and HEAD.")
    parser.add_argument("--task", help="Apply this task's design, scope and change budget as well.")
    add_scans(parser)


def add_scans(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--python-root", action="append", default=[], metavar="DIR",
                        help="Reject new import cycles under this local import root. Repeat for more roots.")
    parser.add_argument("--tool", action="append", default=[], choices=["deptry", "vulture"],
                        help="Run the installed tool on both snapshots of a trusted project. Repeatable.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".")
    add_options(parser)
    parser.add_argument("--json", dest="json_path", help="Also write the report to this path.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.task and args.base is None:
        parser.error("Supply --base REF for a branch, --base HEAD for local edits, or --task ID.")
    return run_check(args, args.json_path)


def run_check(args: argparse.Namespace, json_path: str | None) -> int:
    root = Path(args.root).expanduser().resolve()
    try:
        report = evaluate(root, args.task or "", "HEAD" if args.base is None else args.base,
                          python_roots=args.python_root, tools=list(dict.fromkeys(args.tool)))
    except (ValueError, OSError, RuntimeError) as exc:
        report = {
            "schema_version": "playbook.maintainability_check.v1",
            "task_id": args.task or "", "base_commit": None, "status": "stop_ship",
            "changed_files": [], "changed_file_count": 0, "line_delta": 0,
            "signals": [{"severity": "stop_ship", "check_id": "MAINTAINABILITY_DIFF_UNAVAILABLE",
                         "message": str(exc)}],
        }
    rendered = json.dumps(report, indent=2, sort_keys=True)
    print(rendered)
    if json_path:
        output = root / json_path
        try:
            feature_design_lib.atomic_write_json(output, report)
        except OSError as exc:
            print(f"Cannot write report: {exc}", file=sys.stderr)
            return 2
    return {"stop_ship": 1, "review_required": 3}.get(report["status"], 0)


if __name__ == "__main__":
    raise SystemExit(main())
