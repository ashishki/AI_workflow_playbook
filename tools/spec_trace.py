"""Read opted-in specifications, task bindings and recorded test observations."""
from __future__ import annotations

import ast
import json
from pathlib import Path
import re

if __package__:
    from . import git_changes, playbook_validate, spec_evidence
else:
    import git_changes
    import playbook_validate
    import spec_evidence


CONFIG = ".playbook/project_verification.json"
TASKS = "docs/tasks.md"
RESULT = ".playbook-artifacts/project_verification.json"
VERIFIER = "tools/verify_project.py"
RULE = re.compile(r" {0,3}##[ \t]+([A-Za-z][A-Za-z0-9._-]*):\s+(.+)")
CHECK_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")


def file_in(root, name):
    path = git_changes.literal_path(root, name)
    if not path.is_file():
        raise ValueError(f"Missing regular file {name}")
    return path


def read(root, name, limit=2_000_000):
    path = file_in(root, name)
    if path.stat().st_size > limit:
        raise ValueError(f"File too large for specification checks: {name}")
    return path.read_text(encoding="utf-8")


def load(root, name, version):
    data = json.loads(read(root, name))
    if not isinstance(data, dict) or data.get("schema_version") != version:
        raise ValueError(f"Unsupported record in {name}")
    return data


def checks_by_id(payload):
    checks = payload.get("checks")
    if not isinstance(checks, list):
        raise ValueError("Missing checks array")
    result = {}
    for item in checks:
        key = item.get("id") if isinstance(item, dict) else None
        if not isinstance(key, str) or not CHECK_ID.fullmatch(key) or key in result:
            raise ValueError(f"Invalid or duplicate check ID {key!r}")
        result[key] = item
    return result


def rules(root, issues):
    folder = git_changes.literal_path(root, "docs/specs")
    found = {}
    for path in sorted(folder.glob("*.spec.md")):
        name = path.relative_to(root).as_posix()
        count = 0
        fence = None
        for line_no, line in enumerate(read(root, name).splitlines(), 1):
            if delimiter := playbook_validate.FENCE_RE.match(line):
                if not fence or delimiter[1] == fence:
                    fence = None if fence else delimiter[1]
                continue
            if fence or not re.match(r"^ {0,3}##(?:[ \t]|$)", line):
                continue
            match = RULE.fullmatch(line.rstrip())
            if not match:
                issues.append(f"{name}:{line_no}: expected ## ID: requirement")
                continue
            count += 1
            key, title = match.groups()
            if key in found:
                issues.append(f"{name}:{line_no}: duplicate requirement {key}")
            found[key] = {"id": key, "title": title, "spec": name, "line": line_no}
        if not count or fence:
            issues.append(f"{name}: no requirements or unclosed code fence")
    if not found:
        issues.append("No rules under docs/specs/*.spec.md")
    return found


def test_source(root, selector):
    parts = selector.split("::")
    filename = parts[0]
    if (len(parts) not in (2, 3) or not filename.endswith(".py")
            or not all(item.isidentifier() for item in parts[1:])):
        raise ValueError(f"expected a Python test file and exact test name, got {selector!r}")
    body = ast.parse(read(root, filename), filename=filename).body
    for index, part in enumerate(parts[1:], 1):
        kind = (ast.FunctionDef, ast.AsyncFunctionDef) if index == len(parts) - 1 else (ast.ClassDef,)
        matches = [node for node in body if isinstance(node, kind) and node.name == part]
        if len(matches) != 1:
            raise ValueError(f"missing or ambiguous test {selector}")
        body = matches[0].body
    return filename


def bind(root, row, task, item, checks):
    selector, check = item.get("test", ""), item.get("verify", "")
    row.update(task=task["task_id"], slice_id=task.get("slice_id"), design_refs=task["design_refs"],
               test=selector, check=check)
    if check not in checks:
        raise ValueError(f"unknown configured check ID {check!r}")
    argv = checks[check].get("argv")
    if not isinstance(argv, list) or not argv or not all(isinstance(arg, str) and arg for arg in argv):
        raise ValueError(f"invalid argv for check {check}")
    if checks[check].get("cwd", ".") != ".":
        raise ValueError(f"check {check} must run at the project root for exact test paths")
    test_file = test_source(root, selector)
    files = [name.strip("`") for name in task["files"]]
    if not files:
        raise ValueError("declare implementation inputs under Files")
    for name in files:
        file_in(root, name)
    row["inputs"] = sorted(set(files + [test_file, row["spec"], TASKS, CONFIG, VERIFIER]))
    if task.get("slice_id"):
        registries = []
        for ref in task["design_refs"]:
            path, raw = playbook_validate.design_registry_path(root, ref)
            if path and path.name.endswith(".design.json"):
                registry = load(root, raw, "playbook.feature_design.v1")
                slices = registry.get("slices")
                if not isinstance(slices, list):
                    raise ValueError(f"invalid design slices in {raw}")
                registries.extend(raw for item in slices if isinstance(item, dict)
                                  and item.get("slice_id") == task["slice_id"])
        if len(registries) != 1:
            raise ValueError(f"missing or ambiguous design slice {task['slice_id']}")
        row["inputs"].extend(registries)


def check(root):
    issues = []
    entries = rules(root, issues)
    checks = checks_by_id(load(root, CONFIG, "playbook.project_verification.v1"))
    file_in(root, VERIFIER)
    tasks = playbook_validate.parse_task_blocks(file_in(root, TASKS))
    seen = set()
    for block in tasks:
        task = block.to_record()
        if block.task_id in seen:
            issues.append(f"{TASKS}:{block.line}: duplicate task {block.task_id}")
        seen.add(block.task_id)
        for criterion in task["acceptance_criteria"]:
            if not isinstance(criterion, dict) or criterion["id"] not in entries:
                continue
            row = entries[criterion["id"]]
            if "task" in row:
                issues.append(f"duplicate task binding for {row['id']}")
                continue
            for line, _, message in block.parse_findings:
                issues.append(f"{TASKS}:{line}: {message}")
            try:
                # Historical Evidence can fill a display field, never an executable task check.
                if sum(bool(playbook_validate.listify(block.fields.get(k))) for k in ("verify", "test")) != 1:
                    raise ValueError("declare exactly one task-level Verification or Test")
                bind(root, row, task, criterion, checks)
            except (ValueError, SyntaxError, OSError) as exc:
                issues.append(f"{row['id']} in {block.task_id}: {exc}")
    for key, row in entries.items():
        if "task" not in row:
            issues.append(f"{key}: no matching structured criterion in {TASKS} (use ### task headings)")
    return {"schema_version": "playbook.spec_links.v1", "criteria": list(entries.values()),
            "issues": issues, "status": "invalid" if issues else "valid"}


def case_outcome(selector, argv, stdout, stderr):
    """Match one exact node. An aggregate suite exit never supplies a case verdict."""
    parts = selector.split("::")
    if argv[1:3] == ["-m", "unittest"] and len(parts) == 3:
        # Python 3.10 prints the class in parentheses. Newer versions repeat the method too.
        owner = re.escape(parts[0][:-3].replace("/", ".") + "." + parts[1])
        method = re.escape(parts[2])
        pattern = rf"{method} \({owner}(?:\.{method})?\) \.\.\. (.+)"
        # A different discovery root can give two files the same dotted name.
        if not all(part.isidentifier() for part in parts[0][:-3].split("/")):
            return "unknown"
        if (len(argv) > 3 and argv[3].lower() == "discover"
                and any(arg not in {"-v", "--verbose"} for arg in argv[4:])):
            return "unknown"
        stream = stderr
    elif argv[1:3] == ["-m", "pytest"] or Path(argv[0]).name == "pytest":
        pattern = rf"{re.escape(selector)}\s+(PASSED|FAILED|SKIPPED|ERROR|XFAIL|XPASS)(?:\s+.*)?"
        stream = stdout
    else:
        return "unknown"
    hits = [m[1] for line in stream.splitlines() if (m := re.fullmatch(pattern, line.strip()))]
    if len(hits) != 1:
        return "unknown"
    value = hits[0]
    if value in ("ok", "PASSED"):
        return "passed"
    if value.startswith("skipped ") or value in ("SKIPPED", "XFAIL", "expected failure"):
        return "skipped"
    return "failed"


def observed(root, row, checks, results, logs):
    key = row["check"]
    result = results.get(key)
    if not result:
        return "not_run"
    if result.get("skipped") is True:
        return "skipped"
    configured = checks[key]
    actual = result.get("argv")
    if not isinstance(actual, list) or not actual or not all(isinstance(arg, str) for arg in actual):
        return "invalid"
    argv = [arg.replace("{python}", actual[0]).replace("{root}", str(root))
            for arg in configured["argv"]]
    if actual != argv or configured.get("cwd", ".") != result.get("cwd"):
        return "unknown"
    if key not in logs:
        streams = []
        for field in ("stdout_ref", "stderr_ref"):
            ref = result.get(field)
            if playbook_validate.artifact_ref_findings(root, ref, field):
                return "invalid"
            streams.append(read(root, ref["path"], 8_000_000))
        logs[key] = streams
    return case_outcome(row["test"], argv, *logs[key])


def check_passed(result):
    return (result.get("passed") is True and result.get("exit_code") == 0
            and not result.get("timed_out") and result.get("skipped") is False)


def required_results_ok(root, checks, results, issues):
    for key, config in checks.items():
        if not config.get("required", True):
            continue
        result = results.get(key, {})
        if (result.get("passed") is not True or result.get("skipped") is not False
                or result.get("timed_out") or result.get("exit_code") != config.get("expected_exit_code", 0)):
            return False
        for field in ("stdout_ref", "stderr_ref"):
            if playbook_validate.artifact_ref_findings(root, result.get(field), field):
                issues.append(f"Invalid {field} for required check {key}")
                return False
    return True


def trace(root):
    report = check(root)
    report["schema_version"] = "playbook.spec_trace.v1"
    if report["issues"]:
        return report
    checks = checks_by_id(load(root, CONFIG, "playbook.project_verification.v1"))
    results = {}
    suite_ok = False
    if git_changes.literal_path(root, RESULT).exists():
        verification = load(root, RESULT, "playbook.project_verification_result.v1")
        results = checks_by_id(verification)
        suite_ok = (verification.get("configuration_errors") == [] and verification.get("required_failures") == 0
                    and required_results_ok(root, checks, results, report["issues"]))
    logs = {}
    for row in report["criteria"]:
        outcome = observed(root, row, checks, results, logs)
        row["check_passed"] = check_passed(results.get(row["check"], {}))
        row["observed"] = outcome
        row["status"] = "unknown" if outcome == "passed" else outcome
    report["status"] = "incomplete"
    spec_evidence.assess(root, report, RESULT, suite_ok)
    return report


def render(report):
    lines = [f"Specification: {report['status']}"]
    for row in report["criteria"]:
        parts = [row["id"], row.get("task"), row.get("slice_id"), row.get("test"), row.get("check"),
                 row.get("status")]
        lines.append(" -> ".join(part for part in parts if part))
        if row.get("changed_inputs"):
            lines.append("  Changed inputs: " + ", ".join(row["changed_inputs"]))
    lines.extend(report["issues"])
    return "\n".join(lines)


def session_summary(root):
    """Limit handoff data to IDs and state. Projects without specs stay untouched."""
    folder = root / "docs/specs"
    if not (root / spec_evidence.RECORD).exists() and not (
            folder.resolve() == folder and any(folder.glob("*.spec.md"))):
        return None
    try:
        report = trace(root)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
        return {"status": "invalid", "criteria": {}, "issues": [str(exc)]}
    return {"status": report["status"], "issues": report["issues"],
            "criteria": {row["id"]: row.get("status", "invalid") for row in report["criteria"]}}
