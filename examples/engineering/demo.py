#!/usr/bin/env python3
"""A local request → failing check → fix → verification → fresh-session handoff."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

SOURCE = Path(__file__).resolve().parents[2]


def run(target: Path) -> dict:
    target.mkdir(parents=True, exist_ok=False)
    (target / 'docs').mkdir()
    (target / 'AGENTS.md').write_text('# Invoice example\nUse the current task and unittest checks.\n')
    task = ('## T01: Deduplicate retried invoice requests\nStatus: in_progress\n'
            'Verification: python -m unittest -v\n')
    (target / 'docs/tasks.md').write_text(task)
    (target / 'invoices.py').write_text('def unique_requests(values):\n    return list(values)\n')
    (target / 'test_invoices.py').write_text(
        'import unittest\nfrom invoices import unique_requests\n\n'
        'class RetryTests(unittest.TestCase):\n'
        '    def test_retry_is_one_invoice(self):\n'
        '        self.assertEqual(unique_requests(["one", "two", "one"]), ["one", "two"])\n'
        '    def test_empty_input(self):\n'
        '        self.assertEqual(unique_requests([]), [])\n')

    def cli(*args):
        return subprocess.run([sys.executable, str(SOURCE / 'tools/playbook.py'), *map(str, args)],
                              capture_output=True, text=True, check=False)

    init = cli('init', target, '--retrofit', '--apply', '--verify-argv',
               json.dumps(['{python}', '-m', 'unittest', '-v']))
    if init.returncode:
        raise RuntimeError(init.stderr)
    before = cli('verify', '--root', target)
    if before.returncode != 1:
        raise RuntimeError('Expected a real failing baseline: ' + before.stdout + before.stderr)
    evidence = target / '.playbook-artifacts/project_verification.json'
    baseline = evidence.read_text()
    (target / 'invoices.py').write_text('def unique_requests(values):\n    return list(dict.fromkeys(values))\n')
    after = cli('verify', '--root', target)
    if after.returncode:
        raise RuntimeError('Fix did not pass: ' + after.stdout + after.stderr)
    (target / 'docs/tasks.md').write_text(task.replace('in_progress', 'complete')
        + 'Evidence: baseline failed; fix passed the same two tests.\n')
    # Separate CLI processes stand in for a fresh local session, not a new model.
    status = cli('status', '--root', target, '--json')
    handoff = cli('handoff', '--root', target, '--output', target / 'HANDOFF.md')
    if status.returncode or handoff.returncode:
        raise RuntimeError(status.stderr + handoff.stderr)
    snapshot = json.loads(status.stdout)
    if snapshot['tasks']['state'] != 'complete' or snapshot['verification']['failed_checks']:
        raise RuntimeError('Fresh snapshot lost task or verification state')
    (target / '.playbook-artifacts/baseline.json').write_text(baseline)
    summary = {'kind': 'local_mechanism_demo', 'model_execution': 'NOT_RUN',
               'baseline_exit_code': before.returncode, 'fixed_exit_code': after.returncode,
               'fresh_session_task_state': snapshot['tasks']['state'],
               'handoff': str(target / 'HANDOFF.md')}
    (target / '.playbook-artifacts/demo.json').write_text(json.dumps(summary, indent=2) + '\n')
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path, help='New directory; existing paths are refused.')
    args = parser.parse_args()
    print(json.dumps(run(args.output.expanduser().resolve()), indent=2))
