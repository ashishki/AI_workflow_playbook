"""Bind a project verification run to the actual inputs of each linked rule."""
from __future__ import annotations

import json

if __package__:
    from . import feature_design_lib, feature_workflow, git_changes
else:
    import feature_design_lib
    import feature_workflow
    import git_changes


RECORD = ".playbook-artifacts/spec_evidence.json"
VERSION = "playbook.spec_evidence.v1"


def snapshot(root, rows, ref):
    head = feature_workflow.git_commit(root) if (root / ".git").exists() else None
    base = git_changes.resolve_base(root, ref) if ref is not None else head
    files = {}
    rules = {}
    for row in rows:
        names = sorted(set(row["inputs"]))
        for name in names:
            if name in files:
                continue
            if name.startswith(".playbook-artifacts/"):
                raise ValueError(f"Generated output cannot be a spec input: {name}")
            path = git_changes.literal_path(root, name)
            files[name] = {"path": name, "state": "present", "sha256": feature_design_lib.sha256_file(path),
                           "size_bytes": path.stat().st_size}
        digest = feature_workflow.candidate_diff_sha256({"base_commit": base, "files": [files[n] for n in names]})
        rules[row["id"]] = {"input_sha256": digest, "check": row["check"], "test": row["test"]}
    return {"base_ref": ref, "base_commit": base, "head": head, "rules": rules, "files": files}


def result_stamp(path):
    if not path.exists():
        return None
    stat = path.stat()
    return stat.st_ino, stat.st_mtime_ns, stat.st_size, feature_design_lib.sha256_file(path)


def begin(root, rows, ref, result):
    inputs = snapshot(root, rows, ref)
    before = result_stamp(git_changes.literal_path(root, result))
    # Interrupted runs must not leave the previous certificate applicable.
    feature_design_lib.atomic_write_json(git_changes.literal_path(root, RECORD),
                                         {"schema_version": VERSION, "state": "pending"})
    return inputs, before, rows


def finish(root, started, result, exit_code):
    inputs, before, rows = started
    after = result_stamp(git_changes.literal_path(root, result))
    record = {"schema_version": VERSION, "state": "missing", "project_exit": exit_code}
    if after is not None and after != before:
        # A run that changed its own inputs stays invalid even after a later revert.
        if snapshot(root, rows, inputs["base_ref"]) != inputs:
            record["state"] = "changed"
        else:
            record.update(state="recorded", inputs=inputs, result_sha256=after[-1])
    feature_design_lib.atomic_write_json(git_changes.literal_path(root, RECORD), record)


def assess(root, report, result, suite_ok):
    """Recompute all digests, including uncommitted inputs. Never trust a saved verdict."""
    path = git_changes.literal_path(root, RECORD)
    if not path.exists():
        return
    if not path.is_file() or path.stat().st_size > 8_000_000:
        raise ValueError("Invalid spec evidence file")
    record = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(record, dict) or record.get("schema_version") != VERSION:
        raise ValueError("Unsupported spec evidence")
    if record.get("state") == "changed":
        report["issues"].append("Spec inputs changed during verification. Rerun on stable inputs.")
        for row in report["criteria"]:
            row["status"] = "stale"
        return
    if record.get("state") != "recorded":
        report["issues"].append("Spec verification was interrupted or produced no new project result")
        return
    saved = record.get("inputs")
    if (not isinstance(saved, dict) or not isinstance(saved.get("rules"), dict)
            or not isinstance(saved.get("files"), dict)
            or not {"base_ref", "base_commit", "head"} <= saved.keys()
            or not {"project_exit", "result_sha256"} <= record.keys()
            or (saved["base_ref"] is not None and not isinstance(saved["base_ref"], str))):
        raise ValueError("Invalid spec evidence inputs")
    rows = report["criteria"]
    try:
        current = snapshot(root, rows, saved["base_ref"])
    except (OSError, ValueError) as exc:
        report["issues"].append(str(exc))
        for row in rows:
            row["status"] = "stale"
        return
    stamp = result_stamp(git_changes.literal_path(root, result))
    stale = (stamp is None or stamp[-1] != record["result_sha256"] or current["head"] != saved["head"]
             or current["base_commit"] != saved["base_commit"] or current["rules"].keys() != saved["rules"].keys())
    for row in rows:
        key = row["id"]
        row.update(base_commit=saved["base_commit"], input_sha256=current["rules"][key]["input_sha256"],
                   changed_inputs=[n for n in row["inputs"] if saved["files"].get(n) != current["files"][n]])
        if row["observed"] == "invalid":
            continue
        if stale or row["changed_inputs"] or saved["rules"].get(key) != current["rules"][key]:
            row["status"] = "stale"
        elif row["observed"] == "passed" and row["check_passed"] and suite_ok and record["project_exit"] == 0:
            row["status"] = "verified"
    if all(row["status"] == "verified" for row in rows):
        report["status"] = "verified"
