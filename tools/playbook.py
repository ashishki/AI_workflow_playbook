#!/usr/bin/env python3
"""One front door for initializing, inspecting, verifying and handing off a project."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import sys

try:
    from . import check_maintainability, practice_library, project_connection, playbook_validate, spec_trace, spec_evidence
except ImportError:
    import check_maintainability
    import practice_library
    import project_connection
    import playbook_validate
    import spec_trace
    import spec_evidence

SOURCE = Path(__file__).resolve().parents[1]
STATE_FILES = ('AGENTS.md', 'docs/tasks.md', 'docs/CODEX_PROMPT.md',
               'CLAUDE.md', 'docs/PLAYBOOK_GUIDE.md',
               'docs/CONTRACT_LITE.md', 'docs/IMPLEMENTATION_CONTRACT.md',
               '.playbook/readiness_state.json', '.playbook/project_verification.json')
RESULT = spec_trace.RESULT
SOURCE_RESULT = '.playbook-artifacts/playbook_verification.json'
SOURCE_FILES = ('AGENTS.md', 'docs/STATUS.md', 'engineering/SETUP.md')
MAINTAINABILITY_RESULT = '.playbook-artifacts/maintainability.json'


def task_state(root: Path) -> dict:
    path = project_file(root, 'docs/tasks.md')
    if not path.is_file():
        return {'state': 'external_or_missing', 'current': None, 'blocked': [],
                'next_action': 'Use the project\'s existing issue/task convention; docs/tasks.md is absent.'}
    # Existing repositories also use level-two task headings and checkbox
    # statuses. Interpret these for display without weakening contract validation.
    pattern = re.compile(r'^(?:###\s+|##\s+(?=T[0-9]))([A-Za-z][A-Za-z0-9._-]*):\s*(.+?)\s*$')
    blocks = playbook_validate.parse_task_blocks(path, heading_pattern=pattern)
    lines = path.read_text(encoding='utf-8', errors='replace').splitlines()
    records = []
    for task in blocks:
        record = task.to_record()
        for key in ('verify', 'test'):
            # Older nested AC test fields are references, not a task-level command.
            line = lines[task.field_lines[key] - 1] if key in task.field_lines else ''
            if line[:1].isspace():
                record.pop(key, None)
        records.append(record)
    def normalized(task):
        status = re.sub(r'^\[[ xX]\]\s*', '', task['status'])
        return {**task, 'status': 'completed' if status.lower() == 'complete' else status}
    completed = {t['task_id'] for t in records if playbook_validate.is_completed_status(normalized(t))}
    remaining = [t for t in records if t['task_id'] not in completed]
    blocked, available = [], []
    for task in remaining:
        missing = [dep for dep in task['dependencies'] if dep not in completed]
        if missing or 'blocked' in task['status'].lower():
            blocked.append({'task_id': task['task_id'], 'status': task['status'], 'unfinished_dependencies': missing})
        else:
            available.append(task)
    active = [t for t in available if re.sub(r'^\[[ xX]\]\s*', '', t['status']).lower().replace('-', '_').replace(' ', '_')
              in ('in_progress', 'doing', 'active', 'started')]
    choices = active or available[:1]
    current = choices[0] if len(choices) == 1 else None
    if len(active) > 1:
        action = 'Resolve multiple active tasks: ' + ', '.join(t['task_id'] for t in active)
    elif current:
        action = f"Continue {current['task_id']}: {current['title']}; use its declared acceptance and checks."
    elif blocked:
        action = 'Resolve the recorded blocked tasks/dependencies; do not bootstrap again.'
    elif records:
        action = 'All parsed tasks are complete; take the next task from the owner\'s request.'
    else:
        action = 'Task format is not recognized; read docs/tasks.md directly. No task was inferred.'
    return {'state': 'ambiguous' if len(active) > 1 else 'active' if current else 'blocked' if blocked else 'complete' if records else 'unparsed',
            'source': 'docs/tasks.md', 'completed': len(completed), 'total': len(records),
            'current': ({k: current[k] for k in ('task_id', 'title', 'status', 'dependencies', 'planning_depth', 'acceptance_criteria')}
                        | {'checks': current.get('verify') or current.get('test') or []}) if current else None,
            'blocked': blocked, 'next_action': action}


def project_file(root: Path, relative: str) -> Path:
    path = root / relative
    if not path.resolve().is_relative_to(root):
        raise ValueError(f'Project path escapes the selected root: {relative}')
    return path


def git(root: Path, *args: str) -> str | None:
    try:
        result = subprocess.run(
            ['git', '--no-optional-locks', '-c', 'core.fsmonitor=false', '-C', str(root), *args],
            text=True, capture_output=True, timeout=15, check=False)
    except FileNotFoundError:
        return None
    return result.stdout.rstrip('\n') if result.returncode == 0 else None


def recorded_maintainability(root: Path) -> dict:
    path = project_file(root, MAINTAINABILITY_RESULT)
    if not path.exists():
        return {'state': 'NOT_RUN', 'path': MAINTAINABILITY_RESULT}
    if not path.is_file() or path.stat().st_size > 2_000_000:
        raise ValueError('Expected a bounded maintainability record')
    record = json.loads(path.read_text(encoding='utf-8'))
    if (not isinstance(record, dict) or record.get('schema_version') != 'playbook.maintainability_check.v1'
            or record.get('status') not in ('pass', 'advisory', 'review_required', 'stop_ship')):
        raise ValueError('Unsupported maintainability record')
    base = record.get('base_commit')  # Legacy reports have no base. Diff errors can also leave it unset.
    if base is not None and not re.fullmatch(r'[0-9a-f]{40}(?:[0-9a-f]{24})?', str(base)):
        raise ValueError('Invalid maintainability base commit')
    return {'state': 'RECORDED_UNVALIDATED', 'path': MAINTAINABILITY_RESULT,
            'status': record['status'], 'base_commit': base}


def recorded_verification(root: Path, head: str | None, *, toolkit: bool) -> dict:
    name = SOURCE_RESULT if toolkit else RESULT
    result_file = project_file(root, name)
    if not result_file.exists():
        return {'state': 'NOT_RUN', 'path': name}
    if not result_file.is_file() or result_file.stat().st_size > 2_000_000:
        raise ValueError(f'Expected a bounded verification record: {name}')
    recorded = json.loads(result_file.read_text(encoding='utf-8'))
    schema = 'playbook.verify.v1' if toolkit else 'playbook.project_verification_result.v1'
    if not isinstance(recorded, dict) or recorded.get('schema_version') != schema:
        raise ValueError(f'Unsupported verification record: {name}')
    commit = recorded.get('valid_for_commit' if toolkit else 'project_commit')
    verification = {
        'state': 'RECORDED_UNVALIDATED', 'path': name, 'project_commit': commit,
        'finished_at': recorded.get('generated_at' if toolkit else 'finished_at'),
        'head_relation': ('same' if head == commit else 'different') if head else 'unknown',
    }
    if toolkit:
        return {**verification, 'required_failures': recorded['summary']['required_failures'],
                'failed_checks': [c['check_id'] for c in recorded['checks'] if c['required'] and not c['passed']],
                'meaning': 'Local Playbook verification summary only. Logs and current source state were not revalidated.'}
    verification.update({
        'required_failures': recorded.get('required_failures'),
        'meaning': 'Recorded metadata and artifact-hash checks only; current working-tree correctness and release readiness are not validated.',
        'failed_checks': [c.get('id') for c in recorded.get('checks', [])
                          if isinstance(c, dict) and c.get('required') and not c.get('passed')],
        'configuration_errors': recorded.get('configuration_errors', []),
        'artifact_findings': [f.message for c in recorded.get('checks', []) if isinstance(c, dict)
                              for key in ('stdout_ref', 'stderr_ref')
                              for f in playbook_validate.artifact_ref_findings(root, c.get(key), key)],
    })
    return verification


def inspect_project(root: Path) -> dict:
    if not root.is_dir():
        raise ValueError(f'Project directory does not exist: {root}')
    head = git(root, 'rev-parse', '--verify', 'HEAD')
    changes = git(root, 'status', '--porcelain=v1', '--untracked-files=normal')
    toolkit = root == SOURCE
    verification = recorded_verification(root, head, toolkit=toolkit)
    maintainability = recorded_maintainability(root)
    state_files = [name for name in (SOURCE_FILES if toolkit else STATE_FILES) if project_file(root, name).is_file()]
    if toolkit:
        connection = {'state': 'playbook_source'}
        tasks = {'state': 'source', 'current': None, 'blocked': [], 'source': 'docs/STATUS.md',
                 'next_action': 'Use the owner request and docs/STATUS.md. Run python tools/verify_playbook.py --root . for core changes.'}
    else:
        connection = project_connection.inspect(root)
        tasks = task_state(root)
    actions = []
    if connection['state'] in ('interrupted', 'drifted'):
        actions.append('Resolve the connection transaction/drift before updating or loading practices.')
    elif connection['state'] == 'not_connected':
        actions.append('Preview init --retrofit to connect practices while preserving this project.')
    if verification['state'] == 'NOT_RUN' and not toolkit:
        actions.append('Run the configured project checks; no verification result is recorded.')
    elif verification.get('required_failures') or verification.get('failed_checks') or verification.get('configuration_errors'):
        actions.append('Fix or explain the recorded failed/configuration checks before claiming completion.')
    elif verification.get('head_relation') == 'different' or verification.get('artifact_findings'):
        actions.append('Recorded verification is stale or its artifacts are invalid; re-run relevant checks.')
    elif verification['state'] != 'NOT_RUN' and changes and changes.splitlines() != ['?? .playbook-artifacts/']:
        actions.append('Check changes in the working tree and rerun affected checks before relying on recorded results.')
    if maintainability.get('status') in ('stop_ship', 'review_required', 'advisory'):
        actions.append(f"Recorded maintainability: {maintainability['status']}. Inspect the report, address findings "
                       "and recheck against the intended base. Complete any required review.")
    specification = spec_trace.session_summary(root)
    if specification and specification['status'] != 'verified':
        actions.append('Inspect spec trace and rerun verify --spec for incomplete or stale requirements.')
    actions.append(tasks['next_action'])
    return {
        'schema_version': 'playbook.session_snapshot.v1',
        'observed_at': datetime.now(timezone.utc).isoformat(),
        'root': str(root), 'git_root': git(root, 'rev-parse', '--show-toplevel'),
        'branch': git(root, 'symbolic-ref', '--short', '-q', 'HEAD'),
        'head': head, 'changes': changes.splitlines() if changes is not None else None,
        'configured': ('.playbook/project_verification.json' in state_files
                       and project_file(root, 'tools/verify_project.py').is_file()),
        'state_files': state_files, 'verification': verification, 'maintainability': maintainability,
        'connection': connection, 'tasks': tasks, 'next_actions': actions,
        **({'specification': specification} if specification else {}),
    }


def render_handoff(snapshot: dict) -> str:
    verification = snapshot['verification']
    lines = ['# Playbook session snapshot', '',
             f"Observed: {snapshot['observed_at']}", f"Project: {snapshot['root']}",
             f"Git root: {snapshot['git_root'] or 'unavailable'}",
             f"Branch: {snapshot['branch'] or 'detached or unavailable'}",
             f"HEAD: {snapshot['head'] or 'unavailable (possibly no commits yet)'}", '',
             '## Working tree', '']
    changes = snapshot['changes']
    lines.extend([f'- {line}' for line in changes] if changes else
                 ['Git status unavailable.' if changes is None else 'Clean at observation time.'])
    lines += ['', '## Read before continuing', '']
    lines.extend(f'- `{name}`' for name in snapshot['state_files'])
    if not snapshot['state_files']:
        lines.append('No standard Playbook state files found. Use the project\'s existing instructions and task state.')
    connection, tasks = snapshot['connection'], snapshot['tasks']
    lines += ['', '## Connection and task', '', f"Connection: {connection['state']}"]
    if connection.get('source'):
        lines.append(f"Pinned source: {connection['source']['commit']} / {connection['source']['content_sha256']}")
        local = ', '.join(connection['enabled_practices'])
        lines.append('Local practice sources: ' + (local or 'on demand. See AGENTS.md for the basic workflow.'))
    if connection.get('drift'):
        lines.append('Managed drift: ' + ', '.join(connection['drift']))
    if connection.get('pending'):
        lines.append('Pending transaction: ' + connection['pending']['transaction'])
    lines.append(f"Task state: {tasks['state']}")
    if tasks.get('current'):
        lines.append(f"Current task: {tasks['current']['task_id']} — {tasks['current']['title']}")
    for item in tasks['blocked']:
        lines.append(f"Blocked: {item['task_id']} ({item['status']}); dependencies: {item['unfinished_dependencies']}")
    lines += ['', '## Verification', '', f"{verification['state']}: `{verification['path']}`"]
    if verification['state'] != 'NOT_RUN':
        lines += [f"Recorded commit: {verification.get('project_commit')}",
                  f"Recorded finish: {verification.get('finished_at')}",
                  f"Recorded required failures: {verification.get('required_failures')}",
                  f"Relation to current HEAD: {verification['head_relation']}.",
                  verification['meaning']]
        for issue in verification.get('artifact_findings', []) + verification.get('configuration_errors', []):
            lines.append('- ' + str(issue))
        if verification.get('failed_checks'):
            lines.append('Recorded failed checks: ' + ', '.join(map(str, verification['failed_checks'])))
    report = snapshot['maintainability']
    if report['state'] != 'NOT_RUN':
        lines += ['', '## Last maintainability check', '', f"{report['state']}: `{report['path']}`",
                  f"Recorded status: {report['status']}. Comparison base: {report['base_commit'] or 'unknown'}.",
                  'This separate report may predate the current work or the latest project verification.']
    if specification := snapshot.get('specification'):
        lines += ['', '## Specification', '', f"Evidence: {specification['status']}"]
        lines.extend(f"- {key}: {value}" for key, value in specification['criteria'].items())
        lines.extend(f"- {item}" for item in specification['issues'])
    lines += ['', '## Next session', '',
              *[f'- {a}' for a in snapshot['next_actions']], '',
              'Task statuses are read from existing records, not independently accepted here.',
              'Record decisions and open findings in the project\'s existing task/state files.', '']
    return '\n'.join(lines)


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == 'maintainability':
        return check_maintainability.main(argv[1:])
    if argv and argv[0] == 'init':
        try:
            print(json.dumps(project_connection.initialize(SOURCE, argv[1:]), indent=2))
            return 0
        except (OSError, ValueError, KeyError) as exc:
            print(f'playbook: {exc}', file=sys.stderr)
            return 2
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('maintainability', help='Compare a Git change to --base REF. See maintainability --help.')
    sub.add_parser('init', help='Create a scaffold (default lean-core); init --help lists existing options.')
    spec = sub.add_parser('spec', help='Check requirement links or trace them to observed cases.')
    spec.add_argument('action', choices=('check', 'trace'))
    spec.add_argument('--root', type=Path, default=Path('.'))
    spec.add_argument('--json', action='store_true')
    practices = sub.add_parser('practices', help='Show conditions or load selected procedures from the pinned source.')
    practices.add_argument('--show', help='Show one practice and its canonical source paths.')
    practices.add_argument('--root', type=Path, default=Path('.'))
    practices.add_argument('--enable', action='append', help='Load this practice into a connected project; repeatable.')
    practices.add_argument('--apply', action='store_true')
    practices.add_argument('--diff', action='store_true')
    for command in ('update', 'rollback'):
        child = sub.add_parser(command, help='Preview managed changes; --apply performs them.')
        child.add_argument('--root', type=Path, default=Path('.'))
        child.add_argument('--apply', action='store_true')
        child.add_argument('--diff', action='store_true')
        if command == 'rollback':
            child.add_argument('--transaction', required=True)
    for command, help_text in (
        ('status', 'Inspect Git, state locations and recorded verification; read-only.'),
        ('verify', 'Execute the selected project\'s configured verifier and preserve its exit code.'),
        ('handoff', 'Print a factual session snapshot; optionally save to a new file.'),
    ):
        child = sub.add_parser(command, help=help_text, description=help_text)
        child.add_argument('--root', type=Path, default=Path('.'), help='Target project directory.')
        if command == 'verify':
            check_maintainability.add_options(child)
            child.add_argument('--spec', action='store_true', help='Require current evidence per linked test case.')
        if command == 'status':
            child.add_argument('--json', action='store_true', help='Emit structured snapshot metadata.')
        if command == 'handoff':
            child.add_argument('--output', type=Path, help='Create this file exclusively; never overwrite.')
    args = parser.parse_args(argv)
    try:
        if args.command == 'practices':
            if args.show and args.enable:
                raise ValueError('Choose --show or --enable')
            if args.enable:
                result = project_connection.update(args.root.expanduser().resolve(strict=True), SOURCE,
                                                   apply=args.apply, enable=args.enable, diff=args.diff)
                print(json.dumps(result, indent=2))
            else:
                print(practice_library.details(SOURCE, args.show) if args.show else practice_library.guide(SOURCE), end='')
            return 0
        root = args.root.expanduser().resolve(strict=True)
        if not root.is_dir():
            raise ValueError('Project root must be a directory')
        if args.command == 'spec':
            report = spec_trace.check(root) if args.action == 'check' else spec_trace.trace(root)
            print(json.dumps(report, indent=2, ensure_ascii=False) if args.json else spec_trace.render(report))
            return 0 if report['status'] in ('valid', 'verified') else 1
        if args.command in ('update', 'rollback'):
            result = (project_connection.update(root, SOURCE, apply=args.apply, diff=args.diff) if args.command == 'update'
                      else project_connection.rollback(root, args.transaction, apply=args.apply, diff=args.diff))
            print(json.dumps(result, indent=2))
            return 0
        if args.command == 'verify':
            verifier = project_file(root, 'tools/verify_project.py')
            config = project_file(root, '.playbook/project_verification.json')
            if not verifier.is_file() or not config.is_file():
                raise ValueError('No configured project verifier. Use the project\'s existing checks; '
                                 'for Playbook source use tools/verify_playbook.py.')
            if args.base is None and (args.tool or args.python_root or args.task):
                parser.error('verify requires --base REF when requesting maintainability checks.')
            if args.spec:
                links = spec_trace.check(root)
                if links["issues"]:
                    print(spec_trace.render(links))
                    return 1
                started = spec_evidence.begin(root, links["criteria"], args.base, RESULT)
            project_exit = subprocess.run([sys.executable, str(verifier), '--root', str(root)],
                                          cwd=root, check=False).returncode
            spec_exit = review_exit = 0
            if args.spec:
                spec_evidence.finish(root, started, RESULT, project_exit)
                traced = spec_trace.trace(root)
                print(spec_trace.render(traced))
                spec_exit = int(traced["status"] != "verified")
            if args.base is not None:
                report = project_file(root, MAINTAINABILITY_RESULT)
                review_exit = check_maintainability.run_check(args, str(report))
            return project_exit or spec_exit or review_exit
        snapshot = inspect_project(root)
        content = (json.dumps(snapshot, indent=2, ensure_ascii=False) + '\n'
                   if args.command == 'status' and args.json else render_handoff(snapshot))
        if args.command == 'handoff' and args.output:
            with args.output.expanduser().open('x', encoding='utf-8') as stream:
                stream.write(content)
            print(f'Snapshot written: {args.output}')
        else:
            print(content, end='')
        return 0
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as exc:
        print(f'playbook: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
