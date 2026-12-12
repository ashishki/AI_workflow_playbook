"""Local project connection, managed updates and guarded rollback.

Only named files and marked instruction blocks are managed. Application files,
project tasks and contracts become owner files after bootstrap. No downloads or
agent execution. Transactions are recoverable; concurrent owner editing is not
supported and observed conflicts stop the operation.
"""
from __future__ import annotations

import base64
import contextlib
import difflib
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import socket
import subprocess
import tempfile
import uuid

try:
    from . import practice_library
except ImportError:
    import practice_library

MANIFEST = '.playbook/connection.json'
PENDING = '.playbook/pending.json'
BEGIN = b'\n<!-- playbook:begin -->\n'
END = b'<!-- playbook:end -->\n'
HOSTS = ('AGENTS.md', 'CLAUDE.md')
LOCAL_IGNORES = {'.playbook/.gitignore': b'connection.lock\npending.json\ntransactions/\n',
                 '.playbook-artifacts/.gitignore': b'*\n!.gitignore\n'}


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def encoded(data) -> bytes:
    return (json.dumps(data, indent=2, ensure_ascii=False) + '\n').encode()


def safe(root: Path, relative: str) -> Path:
    parts = PurePosixPath(relative).parts
    if (not parts or PurePosixPath(relative).is_absolute() or '..' in parts
            or '\\' in relative or ':' in relative or parts[0] == '.git'):
        raise ValueError(f'Invalid managed path: {relative}')
    path = root
    for part in parts:
        path /= part
        if path.is_symlink():
            raise ValueError(f'Linked path is not managed: {relative}')
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError(f'Path escapes project: {relative}')
    return path


def read(root: Path, relative: str) -> bytes | None:
    path = safe(root, relative)
    if not path.exists():
        return None
    if not path.is_file() or path.stat().st_size > 8_000_000:
        raise ValueError(f'Expected a bounded regular file: {relative}')
    return path.read_bytes()


def read_json(root: Path, relative: str):
    value = read(root, relative)
    return json.loads(value) if value is not None else None


def block(data: bytes | None) -> bytes | None:
    data = data or b''
    if not any(marker in data for marker in (b'<!-- playbook:begin -->', b'<!-- playbook:end -->')):
        return None
    if data.count(BEGIN) != 1 or data.count(END) != 1:
        raise ValueError('Malformed or duplicate Playbook instruction block')
    start, end = data.index(BEGIN), data.index(END) + len(END)
    if end <= start:
        raise ValueError('Reversed Playbook instruction block')
    return data[start:end]


def with_block(data: bytes | None, value: bytes | None) -> bytes:
    old = block(data)
    if old is not None:
        return (data or b'').replace(old, value or b'', 1)
    return (data or b'') + (value or b'')


def connection_block(source: Path, *, compact: bool, enabled) -> bytes:
    return BEGIN + practice_library.routing(source, compact=compact, enabled=enabled).encode() + b'\n' + END


def source_identity(source: Path) -> dict:
    # Includes dirty/new source inputs; a commit alone cannot identify this build.
    paths = {source / 'PLAYBOOK.md', source / 'shared/practices.json'}
    for folder in ('tools', 'templates', 'schemas', 'prompts', 'ci', 'docs', 'hooks'):
        paths.update(p for p in (source / folder).rglob('*')
                     if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc')
    for entry in practice_library.catalogue(source):
        paths.update(source / name for name in entry['sources'])
    names = sorted(p.relative_to(source).as_posix() for p in paths)
    hashes = {name: digest(read(source, name)) for name in names}
    try:
        result = subprocess.run(['git', '-C', str(source), 'rev-parse', 'HEAD'],
                                capture_output=True, text=True, check=False, timeout=10)
        commit = result.stdout.strip() if result.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        commit = None
    return {'checkout': str(source), 'commit': commit,
            'content_sha256': digest(encoded(hashes))}


def manifest(root: Path) -> dict | None:
    data = read_json(root, MANIFEST)
    if data is not None:
        if not isinstance(data, dict) or data.get('schema_version') != 'playbook.connection.v1':
            raise ValueError('Unsupported connection manifest')
        if not isinstance(data.get('managed'), dict) or not isinstance(data.get('recipe'), dict):
            raise ValueError('Incomplete connection manifest')
        for name, entry in data['managed'].items():
            safe(root, name)
            if entry.get('kind') not in ('file', 'block') or not re.fullmatch('[0-9a-f]{64}', entry.get('sha256', '')):
                raise ValueError('Invalid managed file record')
            if entry['kind'] == 'block' and name not in HOSTS:
                raise ValueError('Only host instruction blocks may be merged')
    return data


def detect(root: Path) -> dict:
    """Suggest checks from local declarations; never execute or install anything."""
    stacks, checks = [], []
    package = read_json(root, 'package.json')
    if isinstance(package, dict):
        stacks.append('node')
        if isinstance(package.get('scripts'), dict) and 'test' in package['scripts']:
            manager = ('pnpm' if safe(root, 'pnpm-lock.yaml').is_file() else
                       'yarn' if safe(root, 'yarn.lock').is_file() else 'npm')
            checks.append({'argv': [manager, 'test'], 'reason': 'package.json scripts.test'})
    pyproject = read(root, 'pyproject.toml') or b''
    if pyproject or safe(root, 'requirements.txt').is_file() or safe(root, 'tests').is_dir():
        stacks.append('python')
        if b'[tool.pytest.' in pyproject or safe(root, 'pytest.ini').is_file():
            checks.append({'argv': ['{python}', '-m', 'pytest', '-q'], 'reason': 'declared pytest configuration'})
        elif safe(root, 'tests').is_dir():
            checks.append({'argv': ['{python}', '-m', 'unittest', 'discover', '-s', 'tests', '-v'],
                           'reason': 'tests directory; review whether unittest is the project runner'})
    return {'stacks': stacks, 'suggested_checks': checks,
            'existing_verifier': safe(root, 'tools/verify_project.py').is_file(),
            'existing_verification_config': safe(root, '.playbook/project_verification.json').is_file()}


def atomic_write(root: Path, relative: str, data: bytes | None, mode: int = 0o644) -> None:
    path = safe(root, relative)
    if data is None:
        path.unlink(missing_ok=True)
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    safe(root, relative)
    fd, temporary = tempfile.mkstemp(prefix='.playbook-write-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, mode)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def image(data: bytes | None) -> str | None:
    return base64.b64encode(data).decode() if data is not None else None


def unimage(data: str | None) -> bytes | None:
    return base64.b64decode(data, validate=True) if data is not None else None


def change(root: Path, name: str, after: bytes | None, *, kind='file') -> dict | None:
    before = read(root, name)
    previous = block(before) if kind == 'block' else before
    if previous == after:
        return None
    mode = stat.S_IMODE(safe(root, name).stat().st_mode) if before is not None else 0o644
    return {'path': name, 'kind': kind, 'before': image(previous), 'after': image(after),
            'file_existed': before is not None, 'mode': mode}


@contextlib.contextmanager
def locked(root: Path):
    lock = safe(root, '.playbook/connection.lock')
    lock.parent.mkdir(parents=True, exist_ok=True)
    try:
        stream = lock.open('x')
    except FileExistsError:
        previous = read(root, '.playbook/connection.lock')
        identity = lock.stat()
        try:
            owner = json.loads(previous)
            if os.name != 'posix' or owner['host'] != socket.gethostname() or owner['pid'] <= 0:
                raise ValueError('Lock owner cannot be checked on this host')
            os.kill(owner['pid'], 0)
        except ProcessLookupError:
            if lock.stat() != identity or read(root, '.playbook/connection.lock') != previous:
                raise ValueError('Connection lock changed; retry after the other operation finishes')
            lock.unlink()
            stream = lock.open('x')
        except (ValueError, KeyError, TypeError, PermissionError):
            raise ValueError('Connection lock exists; inspect its owner before removing a stale lock') from None
        else:
            raise ValueError('Another connection operation is running')
    with stream:
        json.dump({'pid': os.getpid(), 'host': socket.gethostname()}, stream)
    try:
        yield
    finally:
        lock.unlink()


def review(changes: list[dict], include_diff: bool) -> list[dict]:
    result = []
    for c in changes:
        before, after = unimage(c['before']), unimage(c['after'])
        item = {'path': c['path'], 'scope': c['kind'],
                'before_sha256': digest(before) if before is not None else None,
                'after_sha256': digest(after) if after is not None else None}
        if include_diff:
            item['diff'] = ''.join(difflib.unified_diff(
                (before or b'').decode('utf-8', errors='replace').splitlines(keepends=True),
                (after or b'').decode('utf-8', errors='replace').splitlines(keepends=True),
                fromfile='before/' + c['path'], tofile='after/' + c['path']))
        result.append(item)
    return result


def apply_changes(root: Path, changes: list[dict], *, apply: bool, action: str, diff=False) -> dict:
    changes = [c for c in changes if c is not None]
    if read(root, PENDING) is not None:
        raise ValueError('An interrupted transaction is pending; inspect status and roll it back first')
    preview = {'action': action, 'status': 'planned', 'changes': [c['path'] for c in changes],
               'review': review(changes, diff)}
    if not apply or not changes:
        return preview if changes else {**preview, 'status': 'unchanged'}
    root.mkdir(parents=True, exist_ok=True)
    with locked(root):
        if read(root, PENDING) is not None:
            raise ValueError('A pending transaction appeared; refusing to start another')
        for c in changes:
            value = read(root, c['path'])
            if (block(value) if c['kind'] == 'block' else value) != unimage(c['before']):
                raise ValueError(f'File changed since planning: {c["path"]}')
        transaction = uuid.uuid4().hex
        journal_path = f'.playbook/transactions/{transaction}.json'
        journal = {'schema_version': 'playbook.transaction.v1', 'state': 'pending', 'changes': changes}
        atomic_write(root, journal_path, encoded(journal), 0o600)
        atomic_write(root, PENDING, encoded({'transaction': transaction}))
        # Leave the complete journal on failure. A subsequent rollback accepts
        # before/after images but never overwrites a third, owner-edited value.
        for c in changes:
            current = read(root, c['path'])
            value = block(current) if c['kind'] == 'block' else current
            if value != unimage(c['before']):
                raise ValueError(f'Concurrent edit: {c["path"]}; rollback {transaction}')
            after = unimage(c['after'])
            atomic_write(root, c['path'], with_block(current, after) if c['kind'] == 'block' else after, c['mode'])
        journal['state'] = 'complete'
        atomic_write(root, journal_path, encoded(journal), 0o600)
        atomic_write(root, PENDING, None)
    return {**preview, 'status': 'applied', 'transaction': transaction}


def rollback(root: Path, transaction: str, *, apply=False, diff=False) -> dict:
    if not re.fullmatch('[a-f0-9]{32}', transaction):
        raise ValueError('Invalid transaction identity')
    path = f'.playbook/transactions/{transaction}.json'
    journal = read_json(root, path)
    if not isinstance(journal, dict) or journal.get('schema_version') != 'playbook.transaction.v1':
        raise ValueError('Missing or unsupported transaction')
    if journal['state'] == 'rolled_back':
        return {'status': 'unchanged', 'transaction': transaction}
    pending = read_json(root, PENDING)
    if pending and pending.get('transaction') != transaction:
        raise ValueError('A different transaction is pending')
    proposed = []
    for c in reversed(journal['changes']):
        if c['kind'] not in ('file', 'block') or (c['kind'] == 'block' and c['path'] not in HOSTS):
            raise ValueError('Invalid transaction entry')
        current = read(root, c['path'])
        value = block(current) if c['kind'] == 'block' else current
        before, after = unimage(c['before']), unimage(c['after'])
        if value not in (before, after):
            raise ValueError(f'Owner edit prevents rollback: {c["path"]}')
        restore = with_block(current, before) if c['kind'] == 'block' else before
        if c['kind'] == 'block' and not c['file_existed'] and restore == b'':
            restore = None
        proposed.append((c['path'], current, restore, c['mode']))
    report = {'status': 'planned', 'action': 'rollback', 'transaction': transaction,
              'changes': [name for name, current, restore, mode in proposed if current != restore],
              'review': review([{'path': name, 'kind': 'file', 'before': image(current), 'after': image(restore)}
                                for name, current, restore, mode in proposed if current != restore], diff)}
    if not apply:
        return report
    with locked(root):
        if read_json(root, PENDING) != pending:
            raise ValueError('Pending transaction changed during rollback planning')
        for name, current, restore, mode in proposed:
            if read(root, name) != current:
                raise ValueError(f'Concurrent edit prevents rollback: {name}')
        # Keep a recovery pointer while reverting, including a formerly complete
        # transaction. Repeating rollback safely recognizes already-restored files.
        atomic_write(root, PENDING, encoded({'transaction': transaction}))
        for name, current, restore, mode in proposed:
            if read(root, name) != current:
                raise ValueError(f'Concurrent edit during rollback: {name}')
            atomic_write(root, name, restore, mode)
        journal['state'] = 'rolled_back'
        atomic_write(root, path, encoded(journal), 0o600)
        atomic_write(root, PENDING, None)
    return {**report, 'status': 'rolled_back'}


def reusable(name: str) -> bool:
    return name.startswith(('tools/', 'schemas/', 'templates/', '.playbook/library/')) or name in {
        'docs/PLAYBOOK_GUIDE.md', '.playbook/practice_sources.json'}


def install(root: Path, source: Path, files: dict[str, bytes], recipe: dict, *, apply=False,
            enabled=None, updating=False, diff=False) -> dict:
    files = {**LOCAL_IGNORES, **files}
    old = manifest(root)
    if old and not updating:
        raise ValueError('Project already connected; use update or practices --enable')
    if updating and not old:
        raise ValueError('Project is not connected; use init --retrofit first')
    managed, changes, preserved = {}, [], []
    for name, entry in (old or {}).get('managed', {}).items():
        current = read(root, name)
        current = block(current) if entry['kind'] == 'block' else current
        if current is None or digest(current) != entry['sha256']:
            raise ValueError(f'Managed content edited or missing: {name}; preserve/reconcile it before update')
    for name, value in files.items():
        if name in HOSTS:
            continue
        current = read(root, name)
        if updating and not reusable(name) and name not in LOCAL_IGNORES:
            continue  # task state/configuration belongs to the project after bootstrap
        if current is not None and name not in (old or {}).get('managed', {}):
            if name.startswith('.playbook/library/') or name in ('docs/PLAYBOOK_GUIDE.md', '.playbook/practice_sources.json'):
                raise ValueError(f'Existing unowned guidance at {name}; reconcile it before connecting')
            preserved.append(name)
            continue
        planned = change(root, name, value)
        if planned and current is None and safe(source, name).is_file():
            # Staging preserves contents; retain source executability for copied
            # hook/helper scripts when publishing them to the real project.
            planned['mode'] |= safe(source, name).stat().st_mode & 0o111
        if (planned and current is None and name.startswith('hooks/') and name.endswith('.sh')
                and recipe.get('arguments', {}).get('install_claude_hooks')):
            planned['mode'] |= 0o111  # the existing installer explicitly makes hooks executable
        changes.append(planned)
        if reusable(name):
            managed[name] = {'kind': 'file', 'sha256': digest(value)}
    compact = recipe.get('compact', False)
    desired = connection_block(source, compact=compact, enabled=enabled)
    for name in HOSTS:
        current = read(root, name)
        if compact and name == 'CLAUDE.md' and (current is None or (updating and name not in old['managed'])):
            continue
        if current is None and name in files:
            # Fresh scaffold body is user-owned after creation; only its marked
            # block participates in later updates.
            changes.append(change(root, name, with_block(files[name], desired)))
        else:
            if block(current) is not None and not old:
                raise ValueError(f'Unowned connection block in {name}; reconcile it explicitly')
            changes.append(change(root, name, desired, kind='block'))
        managed[name] = {'kind': 'block', 'sha256': digest(desired)}
    for name, entry in (old or {}).get('managed', {}).items():
        if name not in managed:
            changes.append(change(root, name, None, kind=entry['kind']))
    state = {'schema_version': 'playbook.connection.v1', 'source': source_identity(source),
             'enabled_practices': sorted(practice_library.BASE_PRACTICES if enabled is None else enabled),
             'recipe': recipe, 'managed': managed}
    changes.append(change(root, MANIFEST, encoded(state)))
    result = apply_changes(root, changes, apply=apply, action='update' if updating else 'connect', diff=diff)
    return {**result, 'preserved_owner_files': preserved, 'source': state['source']}


def initializer_module():
    try:
        from . import init_playbook_project
    except ImportError:
        import init_playbook_project
    return init_playbook_project


def render_scaffold(recipe: dict, enabled, *, compact: bool) -> dict[str, bytes]:
    """Use the existing generator in a disposable directory, then plan real writes."""
    module = initializer_module()
    import argparse
    with tempfile.TemporaryDirectory(prefix='playbook-plan-') as temporary:
        args = argparse.Namespace(**recipe)
        args.target, args.dry_run, args.force, args.retrofit = temporary, False, False, False
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            result = module.initialize(args, enabled=enabled, compact=compact)
        if result:
            raise ValueError('Initializer rejected the requested scaffold: ' + output.getvalue())
        root = Path(temporary)
        return {p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob('*')
                if p.is_file() and '__pycache__' not in p.parts and p.suffix != '.pyc'}


def retrofit_files(source: Path, checks: list[list[str]], enabled) -> dict[str, bytes]:
    files = {name: text.encode() for name, text in practice_library.payload(source, enabled).items()}
    if checks:
        module = initializer_module()
        config = json.loads(module.project_verification_config(checks))
        # Preserve the existing project's contracts. Retrofit executes its checks,
        # not a new scaffold's contract validator.
        config['checks'] = [c for c in config['checks'] if c['id'] != 'playbook_contract']
        files['.playbook/project_verification.json'] = encoded(config)
        files['tools/verify_project.py'] = read(source, 'templates/verify_project.py')
    return files


def initialize(source: Path, argv: list[str]) -> dict:
    module = initializer_module()
    parser = module.build_parser()
    parser.add_argument('--apply', action='store_true', help='Apply a reviewed retrofit plan.')
    parser.add_argument('--diff', action='store_true', help='Include unified diffs in the plan.')
    parser.add_argument('--portable', action='store_true',
                        help='Include both host files, the offline practice library and full local tools for new projects.')
    parser.set_defaults(mode='lean-core')
    parser.description = 'Start with AGENTS.md and docs/tasks.md or connect existing instructions with --retrofit.'
    parser._option_string_actions['--force'].help = 'Unsupported here: reconcile owner files or use a managed update.'
    parser._option_string_actions['--retrofit'].help = 'Preview a connection that preserves existing project files.'
    args = parser.parse_args(argv)
    root = Path(args.target).expanduser().resolve()
    if args.force:
        raise ValueError('The managed entrypoint preserves owner files; use update or reconcile a conflict, not --force')
    if root == source.resolve():
        raise ValueError('Use a separate project/worktree for an adoption trial, not the source toolkit itself')
    if args.retrofit and not root.is_dir():
        raise ValueError('Retrofit requires an existing project directory')
    if args.apply and args.dry_run:
        raise ValueError('Choose --apply or --dry-run, not both')
    recipe = vars(args).copy()
    recipe.pop('apply')
    recipe.pop('diff')
    recipe.pop('target')
    portable = recipe.pop('portable')
    recipe['project_name'] = args.project_name or root.name
    # Persist this choice. Earlier connections without the marker keep their full local kit.
    compact = not portable and args.mode == 'lean-core' and not args.install_claude_hooks
    enabled = [] if compact else list(practice_library.BASE_PRACTICES)
    if args.retrofit:
        if args.install_claude_hooks:
            raise ValueError('Retrofit preserves host setup; hook installation is a separate explicit action')
        observed = detect(root)
        checks, errors = module.parse_verify_argv(args.verify_argv)
        if errors:
            raise ValueError('; '.join(errors))
        # Detection is advisory. Existing project docs/CI may require additional
        # commands. Never silently replace them with an inferred short test run.
        files = retrofit_files(source, checks, enabled)
        if observed['existing_verifier'] != observed['existing_verification_config'] and checks:
            raise ValueError('Partial existing verification setup; reconcile it before provisioning a verifier')
        result = install(root, source, files, {'kind': 'retrofit', 'verify_argvs': checks, 'compact': compact},
                         apply=args.apply, enabled=enabled, diff=args.diff)
        result['inspection'] = observed
        if not checks and not observed['existing_verification_config']:
            result['next_step'] = 'Declare the full project checks with --verify-argv; suggestions are not a configured verifier.'
        return result
    files = render_scaffold(recipe, enabled, compact=compact)
    return install(root, source, files, {'kind': 'scaffold', 'arguments': recipe, 'compact': compact},
                   apply=not args.dry_run, enabled=enabled, diff=args.diff)


def update(root: Path, source: Path, *, apply=False, enable=None, diff=False) -> dict:
    old = manifest(root)
    if old is None:
        raise ValueError('Project has no managed connection; use init --retrofit')
    if enable is not None and source_identity(source)['content_sha256'] != old['source']['content_sha256']:
        raise ValueError('Source differs from the pinned content; review and apply update before enabling practices')
    enabled = sorted(set(old['enabled_practices']) | set(enable or []))
    recipe = old['recipe']
    if recipe['kind'] == 'scaffold':
        files = render_scaffold(recipe['arguments'], enabled, compact=recipe.get('compact', False))
    elif recipe['kind'] == 'retrofit':
        files = retrofit_files(source, recipe['verify_argvs'], enabled)
    else:
        raise ValueError('Unsupported connection recipe')
    return install(root, source, files, recipe, apply=apply, enabled=enabled, updating=True, diff=diff)


def inspect(root: Path) -> dict:
    state = manifest(root)
    if state is None:
        pending = read_json(root, PENDING)
        return {'state': 'interrupted' if pending else 'not_connected', 'pending': pending}
    drift = []
    for name, entry in state['managed'].items():
        content = read(root, name)
        content = block(content) if entry['kind'] == 'block' else content
        if content is None or digest(content) != entry['sha256']:
            drift.append(name)
    pending = read_json(root, PENDING)
    return {'state': 'interrupted' if pending else 'drifted' if drift else 'connected',
            'source': state['source'], 'enabled_practices': state['enabled_practices'],
            'drift': drift, 'pending': pending, 'host_execution': 'NOT_RUN',
            'meaning': 'File/block integrity only, not proof that a host loaded or followed instructions.'}
