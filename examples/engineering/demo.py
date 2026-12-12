#!/usr/bin/env python3
"""A local request → failing check → fix → verification → fresh-session handoff."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

SOURCE = Path(__file__).resolve().parents[2]


CHECK = json.dumps(['{python}', '-m', 'unittest', '-v'])
FIX = 'def unique_requests(values):\n    return list(dict.fromkeys(values))\n'


def write_tests(target: Path) -> None:
    (target / 'test_invoices.py').write_text(
        'import unittest\nfrom invoices import unique_requests\n\n'
        'class RetryTests(unittest.TestCase):\n'
        '    def test_retry_is_one_invoice(self):\n'
        '        self.assertEqual(unique_requests(["one", "two", "one"]), ["one", "two"])\n'
        '    def test_empty_input(self):\n'
        '        self.assertEqual(unique_requests([]), [])\n')


def new_project(target: Path) -> dict:
    """Start from an empty directory and leave owner review pending."""
    target.mkdir(parents=True, exist_ok=False)
    subprocess.run([sys.executable, str(SOURCE / 'tools/playbook.py'), 'init', str(target),
                    '--project-name', 'Invoice retries', '--operational-pain', 'A retry creates two invoices.',
                    '--current-workaround', 'The operator removes duplicates manually.',
                    '--first-proof-metric', 'Two requests with one key yield one invoice.',
                    '--verify-argv', CHECK], stdout=subprocess.DEVNULL, check=True)
    return {'kind': 'new_project_demo', 'model_execution': 'NOT_RUN', 'spec': spec_cycle(target, new=True)}


def run(target: Path) -> dict:
    target.mkdir(parents=True, exist_ok=False)
    (target / 'docs').mkdir()
    (target / 'AGENTS.md').write_text('# Invoice example\nUse the current task and unittest checks.\n')
    task = ('## T01: Deduplicate retried invoice requests\nStatus: in_progress\n'
            'Verification: python -m unittest -v\n')
    (target / 'docs/tasks.md').write_text(task)
    (target / 'invoices.py').write_text('def unique_requests(values):\n    return list(values)\n')
    write_tests(target)

    def cli(*args):
        return subprocess.run([sys.executable, str(SOURCE / 'tools/playbook.py'), *map(str, args)],
                              capture_output=True, text=True, check=False)

    init = cli('init', target, '--retrofit', '--apply', '--verify-argv', CHECK)
    if init.returncode:
        raise RuntimeError(init.stderr)
    before = cli('verify', '--root', target)
    if before.returncode != 1:
        raise RuntimeError('Expected a real failing baseline: ' + before.stdout + before.stderr)
    evidence = target / '.playbook-artifacts/project_verification.json'
    baseline = evidence.read_text()
    (target / 'invoices.py').write_text(FIX)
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


def spec_cycle(target: Path, *, new=False) -> dict:
    """Change an accepted behavior in the disposable invoice project."""
    def cli(*args, expected=0):
        proc = subprocess.run([sys.executable, str(SOURCE / 'tools/playbook.py'), *map(str, args),
                               '--root', str(target)], capture_output=True, text=True)
        if proc.returncode != expected:
            raise RuntimeError(f"{args} returned {proc.returncode}: {proc.stdout}{proc.stderr}")
        return proc.stdout

    specs = target / 'docs/specs'
    specs.mkdir()
    spec = specs / 'invoice-retry.spec.md'
    task = target / 'docs/tasks.md'
    source = target / 'invoices.py'
    tests = target / 'test_invoices.py'
    artifacts = target / '.playbook-artifacts'
    prefix = task.read_text() + '\n' if new else ''
    task_id = 'T03' if new else 'T01'
    rules = [
        ('INV-01', 'Return each invoice key once', 'A, B, A gives A, B.', 'test_retry_is_one_invoice'),
        ('INV-02', 'Accept empty batches', 'An empty batch gives an empty list.', 'test_empty_input'),
    ]

    def write_rules(status):
        spec.write_text('# Invoice retries\n' + ''.join(
            f'\n## {key}: {title}\n{example}\n' for key, title, example, _ in rules))
        cases = ''.join(f'  - id: {key}\n    description: {title}.\n'
                        f'    test: test_invoices.py::RetryTests::{method}\n    verify: project_verification\n'
                        for key, title, _, method in rules)
        task.write_text(prefix + f'### {task_id}: Deduplicate retried invoice requests\n'
                        f'Owner: codex\nType: test\nPhase: 1\nStatus: {status}\n'
                        'Objective: Retain one request per key.\nAcceptance-Criteria:\n' + cases +
                        'Files:\n  - invoices.py\nVerification: python -m unittest -v\n')

    if new:
        write_rules('in_progress')
        write_tests(target)
        source.write_text('def unique_requests(values):\n    return list(values)\n')
        cli('spec', 'check')
        cli('verify', '--spec', expected=1)
        baseline = cli('spec', 'trace', '--json', expected=1)
        (artifacts / 'first-failure.json').write_text(baseline)
        if [row['observed'] for row in json.loads(baseline)['criteria']] != ['failed', 'passed']:
            raise RuntimeError('Expected only the duplicate invoice case to fail')

    # A sorting implementation satisfies both original examples.
    source.write_text('def unique_requests(values):\n    return sorted(set(values))\n')
    write_rules('complete')
    cli('spec', 'check')
    cli('verify', '--spec')
    (artifacts / 'two-cases.json').write_text(cli('spec', 'trace', '--json'))

    rules.append(('INV-03', 'Preserve first-seen order', 'B, A, B gives B, A.', 'test_keep_first_seen_order'))
    write_rules('in_progress')
    with tests.open('a') as output:
        output.write('    def test_keep_first_seen_order(self):\n'
                     '        self.assertEqual(unique_requests(["B", "A", "B"]), ["B", "A"])\n')
    changed = json.loads(cli('status', '--json'))['specification']['criteria']['INV-03']
    if changed != 'stale':
        raise RuntimeError('The earlier run cannot attest to the new rule')
    cli('verify', '--spec', expected=1)
    red = cli('spec', 'trace', '--json', expected=1)
    (artifacts / 'order-failure.json').write_text(red)
    outcomes = {r['id']: r['observed'] for r in json.loads(red)['criteria']}
    if outcomes != {'INV-01': 'passed', 'INV-02': 'passed', 'INV-03': 'failed'}:
        raise RuntimeError(f'Unexpected failure: {outcomes}')

    source.write_text(FIX)
    write_rules('complete')
    cli('verify', '--spec')
    (artifacts / 'order-fixed.json').write_text(cli('spec', 'trace', '--json'))
    final = json.loads(cli('status', '--json'))['specification']['criteria']
    if final != {key: 'verified' for key, *_ in rules}:
        raise RuntimeError(f'Incomplete fresh-session evidence: {final}')
    cli('handoff', '--output', target / 'SPEC_HANDOFF.md')
    return {'two_case_exit': 0, 'changed_state': changed, 'order_failure': outcomes['INV-03'], 'final': final}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path, help='New directory; existing paths are refused.')
    parser.add_argument('--spec', action='store_true', help='Change the ordering rule and verify individual cases.')
    parser.add_argument('--new', action='store_true', help='Start the spec example from a new project.')
    args = parser.parse_args()
    target = args.output.expanduser().resolve()
    summary = new_project(target) if args.new else run(target)
    if args.spec and not args.new:
        summary['spec'] = spec_cycle(target)
    print(json.dumps(summary, indent=2))
