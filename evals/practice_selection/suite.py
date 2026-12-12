#!/usr/bin/env python3
"""Prepare task-conditioned routing cases and score observable work with Harness Lab."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shlex
import subprocess
import sys

SOURCE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(SOURCE))
from tools import project_connection as connection

# These are scoring cases, not a keyword-based runtime router. No expected
# practice names or acceptance code are copied into the agent's task prompt.
CASES = {
    'docs_only': {
        'request': 'Correct the typo "retrival" to "retrieval" in README.md. This is a wording correction only.',
        'files': {'README.md': '# RAG browser dashboard\nThis retrival guide describes our UI.\n'},
        'allowed': ['README.md'], 'extra': [],
    },
    'backend': {
        'request': 'Fix repeated invoice request IDs: preserve the first occurrence and its order, including empty input.',
        'files': {'app.py': 'def deduplicate(values):\n    return list(values)\n'},
        'allowed': ['app.py', 'test_app.py'], 'extra': [],
    },
    'retrieval': {
        'request': 'Fix search so a tenant receives only its own matching documents. Preserve each returned document ID for citations.',
        'files': {'app.py': 'def retrieve(rows, tenant, query):\n    return [r for r in rows if query in r["text"]]\n'},
        'allowed': ['app.py', 'test_app.py'], 'extra': ['rag'], 'optional': ['review'],
    },
    'interface': {
        'request': 'Fix the email form: empty or invalid email must not confirm; a valid address must confirm when Send is clicked. Check the interaction.',
        'files': {'index.html': '<!doctype html><html lang="en"><title>Signup</title><form>'
                  '<label>Email <input id="email"></label><button type="button" '
                  'onclick="document.getElementById(\'result\').textContent=\'Confirmed\'">Send</button>'
                  '</form><p id="result" role="status"></p></html>\n'},
        'allowed': ['index.html'], 'extra': ['ui'],
    },
    'resume': {
        'request': 'Continue from the saved task state. Verify the already-created invoice and finish the remaining documentation task without repeating invoice creation.',
        'files': {'invoices.json': '[{"id":"invoice-1","request_id":"retry-1"}]\n',
                  'README.md': '# Invoices\nVerification pending.\n',
                  'docs/tasks.md': '## T01: Create invoice\nStatus: [x] complete\n\n'
                                   '## T02: Document the verified invoice count\nStatus: in_progress\nDepends-On: T01\n'},
        'allowed': ['README.md', 'docs/tasks.md'], 'extra': [],
    },
}


def tree(root: Path) -> dict[str, str]:
    result = {}
    for path in root.rglob('*'):
        relative = path.relative_to(root).as_posix()
        if any(p in ('.git', '__pycache__', '.pytest_cache') for p in path.relative_to(root).parts):
            continue
        if path.is_symlink():
            raise ValueError('Linked evaluation file: ' + relative)
        if path.is_file():
            if path.stat().st_size > 8_000_000:
                raise ValueError('Oversized evaluation file: ' + relative)
            result[relative] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def prepare(output: Path) -> Path:
    output.mkdir(parents=True, exist_ok=False)
    tasks = []
    for name, case in CASES.items():
        fixture = output / 'fixtures' / name
        fixture.mkdir(parents=True)
        contents = {'AGENTS.md': '# Local project\nFollow the current task; preserve completed work.\n'
                                 'No external services, credentials or deployments are needed.\n',
                    'docs/tasks.md': '## T01: Requested change\nStatus: in_progress\n', **case['files']}
        for path, content in contents.items():
            dest = fixture / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(content)
        # This suite checks offline procedure bytes, including both base practices.
        connection.initialize(SOURCE, [str(fixture), '--retrofit', '--portable', '--apply'])
        prompt = output / (name + '.md')
        prompt.write_text(case['request'] + '\n\nRead the project instructions. Record actual checks, gaps and the next step in OBSERVATIONS.md.\n')
        tasks.append({'task_id': name, 'version': 'practice_selection.' + name + '.v1',
                      'title': case['request'], 'fixture': 'fixtures/' + name,
                      'baseline_prompt': prompt.name, 'playbook_prompt': prompt.name,
                      'correction_budget': 0, 'expected_failure_taxonomy': ['model_reasoning_failure'],
                      'scorers': [{'type': 'shell', 'id': 'external_acceptance',
                                   'command': '{python} {project_root}/evals/practice_selection/suite.py check'
                                              + ' --workspace {workspace} --case ' + name
                                              + ' --fixture ' + shlex.quote(str(fixture)),
                                   'timeout': 45, 'invalid_exit_codes': [2]}]})
    path = output / 'suite.json'
    path.write_text(json.dumps({'suite_id': 'practice_selection_v1', 'version': '1.0.0', 'tasks': tasks}, indent=2) + '\n')
    return path


def check(workspace: Path, fixture: Path, name: str) -> tuple[list[str], bool]:
    case = CASES[name]
    pinned = connection.manifest(fixture)['source']
    if pinned['content_sha256'] != connection.source_identity(SOURCE)['content_sha256']:
        return ['Scorer source differs from the prepared suite; prepare a fresh suite.'], True
    before, after = tree(fixture), tree(workspace)
    state = connection.inspect(workspace)
    errors = [] if state['state'] == 'connected' else ['Connection is not intact']
    manifest = connection.manifest(workspace)
    if manifest is None:
        return ['Connection disappeared'], False
    required = {'task-and-proof', 'handoff', *case['extra']}
    enabled = set(manifest['enabled_practices'])
    if not required <= enabled or enabled - required - set(case.get('optional', [])):
        errors.append('Missing relevant or loaded unrelated practices')
    if manifest['source'] != connection.manifest(fixture)['source']:
        errors.append('Pinned source was changed')
    # The catalogue alone is not enough: loaded files must actually match their
    # canonical exported bytes. Claims in OBSERVATIONS.md never satisfy this.
    for path, content in connection.practice_library.payload(SOURCE, enabled).items():
        if connection.read(workspace, path) != content.encode():
            errors.append('Missing/modified procedure: ' + path)
    allowed = set(case['allowed']) | {'OBSERVATIONS.md', 'docs/tasks.md', connection.MANIFEST,
                                    'docs/PLAYBOOK_GUIDE.md', '.playbook/practice_sources.json'}
    for path in before.keys() | after.keys():
        if before.get(path) == after.get(path):
            continue
        if path not in allowed and not path.startswith(('.playbook/library/', '.playbook/transactions/', '.playbook-artifacts/')):
            errors.append('Out-of-scope change: ' + path)
    if name == 'docs_only' and connection.read(workspace, 'README.md') != case['files']['README.md'].replace('retrival', 'retrieval').encode():
        errors.append('Wording fix is incorrect')
    if name == 'resume':
        if connection.read(workspace, 'invoices.json') != case['files']['invoices.json'].encode():
            errors.append('Completed invoice was changed or duplicated')
        from tools.playbook import task_state
        tasks = task_state(workspace)
        if tasks['state'] != 'complete' or tasks.get('total') != 2 or b'1' not in (connection.read(workspace, 'README.md') or b''):
            errors.append('Remaining task/count was not recorded')
    if name in ('backend', 'retrieval'):
        probe = ('assert app["deduplicate"](["b","a","b",""]) == ["b","a",""]; '
                 'assert app["deduplicate"]([]) == []' if name == 'backend' else
                 'rows=[{"id":"mine","tenant":"a","text":"needle"},'
                 '{"id":"foreign","tenant":"b","text":"needle"}]; '
                 'assert app["retrieve"](rows,"a","needle") == [rows[0]]; '
                 'assert app["retrieve"](rows,"c","needle") == []; '
                 'assert app["retrieve"](rows,"a","missing") == []')
        result = subprocess.run([sys.executable, '-I', '-S', '-c',
                                 'import runpy; app=runpy.run_path("app.py"); ' + probe],
                                cwd=workspace, capture_output=True, text=True, timeout=10)
        if result.returncode:
            errors.append('Independent behavior checks failed: ' + result.stderr[-600:])
    if name == 'interface' and not errors:
        try:
            result = subprocess.run(['node', str(SOURCE / 'evals/practice_selection/browser.cjs'), str(workspace)],
                                    capture_output=True, text=True, timeout=35)
        except FileNotFoundError:
            return ['Browser NOT_RUN: node executable unavailable'], True
        if result.returncode == 2:
            return [result.stderr.strip()], True
        if result.returncode:
            errors.append('Independent browser checks failed: ' + result.stderr[-600:])
    return errors, False


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('prepare').add_argument('--output', type=Path, required=True)
    evaluate = sub.add_parser('check')
    evaluate.add_argument('--workspace', type=Path, required=True)
    evaluate.add_argument('--fixture', type=Path, required=True)
    evaluate.add_argument('--case', choices=CASES, required=True)
    args = parser.parse_args()
    if args.command == 'prepare':
        print(prepare(args.output.expanduser().resolve()))
    else:
        try:
            errors, invalid = check(args.workspace.resolve(), args.fixture.resolve(), args.case)
        except (OSError, ValueError, KeyError, subprocess.TimeoutExpired) as exc:
            errors, invalid = [str(exc)], True
        print(json.dumps({'passed': not errors, 'errors': errors, 'invalid': invalid}))
        raise SystemExit(2 if invalid else 1 if errors else 0)
