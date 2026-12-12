"""Protect owner content, explicit command selection and recoverable updates."""
from pathlib import Path
import json
import os
import socket

import pytest

from tools import project_connection as c, practice_library, playbook

SOURCE = Path(__file__).resolve().parents[2]


def connect(root, checks=None, *, portable=False):
    args = [str(root), '--retrofit', '--apply']
    if portable:
        args.append('--portable')
    if checks:
        args += ['--verify-argv', json.dumps(checks)]
    return c.initialize(SOURCE, args)


def test_optional_loading_rollback_and_owner_edits_outside_blocks(tmp_path):
    host = tmp_path / 'AGENTS.md'
    host.write_bytes(b'Owner rules without final newline')
    connect(tmp_path, ['{python}', 'test.py'])
    original = {p.relative_to(tmp_path): p.read_bytes() for p in tmp_path.rglob('*') if p.is_file()
                and 'transactions' not in p.parts}
    assert c.update(tmp_path, SOURCE)['status'] == 'unchanged'
    host.write_bytes(host.read_bytes() + b'\nAdditional owner rule\n')
    config = tmp_path / '.playbook/project_verification.json'
    config.write_text('{"owner": "edited checks are never replaced"}\n')
    plan = c.update(tmp_path, SOURCE, enable=['ui'], diff=True)
    assert plan['status'] == 'planned'
    assert any('browser' in item.get('diff', '') for item in plan['review'])
    assert 'ui' not in c.manifest(tmp_path)['enabled_practices']
    result = c.update(tmp_path, SOURCE, enable=['ui'], apply=True)
    assert 'ui' in c.manifest(tmp_path)['enabled_practices']
    assert '.playbook/project_verification.json' not in result['changes']
    assert c.rollback(tmp_path, result['transaction'])['status'] == 'planned'
    c.rollback(tmp_path, result['transaction'], apply=True)
    assert host.read_bytes() == original[Path('AGENTS.md')] + b'\nAdditional owner rule\n'
    assert json.loads(config.read_text()) == {'owner': 'edited checks are never replaced'}
    assert 'ui' not in c.manifest(tmp_path)['enabled_practices']
    assert not (tmp_path / '.playbook/library/docs/testing/ui_verification.md').exists()
    assert c.inspect(tmp_path)['state'] == 'connected'


def test_update_refuses_drift_and_rollback_never_overwrites_owner_edit(tmp_path):
    result = connect(tmp_path, portable=True)
    path = tmp_path / 'docs/PLAYBOOK_GUIDE.md'
    path.write_text('Owner changed this procedure\n')
    before = path.read_bytes()
    with pytest.raises(ValueError, match='edited or missing'):
        c.update(tmp_path, SOURCE, apply=True)
    with pytest.raises(ValueError, match='Owner edit'):
        c.rollback(tmp_path, result['transaction'], apply=True)
    assert path.read_bytes() == before
    assert c.inspect(tmp_path)['state'] == 'drifted'


def test_interrupted_transaction_recovers_and_preserves_unmanaged_content(tmp_path, monkeypatch):
    host = tmp_path / 'AGENTS.md'
    host.write_bytes(b'Original\n')
    original_write = c.atomic_write

    def fail(root, name, data, mode=0o644):
        if name == 'second.txt':
            raise OSError('simulated disk failure')
        original_write(root, name, data, mode)

    changes = [c.change(tmp_path, 'AGENTS.md', c.BEGIN + b'route\n' + c.END, kind='block'),
               c.change(tmp_path, 'second.txt', b'new')]
    with monkeypatch.context() as patch:
        patch.setattr(c, 'atomic_write', fail)
        with pytest.raises(OSError, match='disk failure'):
            c.apply_changes(tmp_path, changes, apply=True, action='unit')
    pending = c.inspect(tmp_path)
    assert pending['state'] == 'interrupted'
    with pytest.raises(ValueError, match='pending'):
        c.apply_changes(tmp_path, [], apply=True, action='unit')
    host.write_bytes(host.read_bytes() + b'Owner continuation\n')
    c.rollback(tmp_path, pending['pending']['transaction'], apply=True)
    assert host.read_bytes() == b'Original\nOwner continuation\n'
    assert not (tmp_path / 'second.txt').exists()
    assert not (tmp_path / c.PENDING).exists()


def test_update_records_changed_source_and_enable_requires_the_pin(tmp_path, monkeypatch):
    connect(tmp_path)
    old = c.manifest(tmp_path)['source']
    monkeypatch.setattr(c, 'source_identity', lambda _: {**old, 'content_sha256': 'a' * 64})
    with pytest.raises(ValueError, match='pinned content'):
        c.update(tmp_path, SOURCE, enable=['ui'], apply=True)
    result = c.update(tmp_path, SOURCE, apply=True)
    assert c.manifest(tmp_path)['source']['content_sha256'] == 'a' * 64
    c.rollback(tmp_path, result['transaction'], apply=True)
    assert c.manifest(tmp_path)['source'] == old


def test_existing_verifier_pair_is_preserved_and_suggestions_never_run(tmp_path):
    (tmp_path / 'tools').mkdir()
    (tmp_path / '.playbook').mkdir()
    (tmp_path / 'tools/verify_project.py').write_text('owner verifier\n')
    (tmp_path / '.playbook/project_verification.json').write_text('{"owner":true}\n')
    (tmp_path / 'package.json').write_text('{"scripts":{"test":"touch SHOULD_NOT_RUN"}}')
    result = connect(tmp_path, ['{python}', 'alternate.py'])
    assert not (tmp_path / 'SHOULD_NOT_RUN').exists()
    assert c.detect(tmp_path)['suggested_checks'][0]['argv'] == ['npm', 'test']
    assert set(result['preserved_owner_files']) == {'tools/verify_project.py', '.playbook/project_verification.json'}
    assert (tmp_path / 'tools/verify_project.py').read_text() == 'owner verifier\n'
    assert c.update(tmp_path, SOURCE)['status'] == 'unchanged'


@pytest.mark.parametrize('relative', ['../outside', '.git/config', '/tmp/escape', 'x\\escape'])
def test_connection_rejects_path_escape(tmp_path, relative):
    with pytest.raises(ValueError):
        c.change(tmp_path, relative, b'data')


def test_symlink_and_existing_guide_conflicts_do_not_mutate(tmp_path):
    (tmp_path / 'docs').mkdir()
    guide = tmp_path / 'docs/PLAYBOOK_GUIDE.md'
    guide.write_text('Existing guide\n')
    with pytest.raises(ValueError, match='unowned guidance'):
        connect(tmp_path, portable=True)
    assert not (tmp_path / '.playbook').exists()
    guide.unlink()
    guide.symlink_to(tmp_path / 'target')
    with pytest.raises(ValueError, match='Linked path'):
        connect(tmp_path, portable=True)
    assert not (tmp_path / 'target').exists()


@pytest.mark.skipif(os.name != 'posix', reason='POSIX lock recovery')
def test_dead_process_lock_can_recover_but_live_lock_is_preserved(tmp_path, monkeypatch):
    (tmp_path / '.playbook').mkdir()
    lock = tmp_path / '.playbook/connection.lock'
    content = json.dumps({'pid': 123456, 'host': socket.gethostname()})
    lock.write_text(content)
    with monkeypatch.context() as patch:
        patch.setattr(os, 'kill', lambda *_: None)
        with pytest.raises(ValueError, match='running'):
            with c.locked(tmp_path):
                pytest.fail('live lock acquired')
    assert lock.read_text() == content
    with monkeypatch.context() as patch:
        def dead(*_):
            raise ProcessLookupError()
        patch.setattr(os, 'kill', dead)
        with c.locked(tmp_path):
            assert json.loads(lock.read_text())['pid'] == os.getpid()
    assert not lock.exists()


def test_base_library_is_small_and_unrelated_material_is_absent():
    base = practice_library.payload(SOURCE)
    all_files = practice_library.payload(SOURCE, [p['id'] for p in practice_library.catalogue(SOURCE)])
    sources = json.loads(base['.playbook/practice_sources.json'])
    assert sources['enabled'] == ['handoff', 'task-and-proof']
    assert len(sources['files']) == 3
    assert sum(len(text.encode()) for text in base.values()) < sum(len(text.encode()) for text in all_files.values()) / 3
    assert not any('/rag/' in name or '/SKILL.md' in name for name in base)
    with pytest.raises(ValueError, match='Unknown practices'):
        practice_library.payload(SOURCE, ['guessed-skill'])


def test_status_reports_task_dependencies_and_does_not_invent_completed_work(tmp_path):
    (tmp_path / 'docs').mkdir()
    path = tmp_path / 'docs/tasks.md'
    path.write_text('## T01: Setup\nStatus: [x] complete\n\n'
                    '## T02: Implement\nStatus: in_progress\nDepends-On: T01\nVerification: python check.py\n\n'
                    '## T03: Release\nStatus: todo\nDepends-On: T02\n')
    state = playbook.task_state(tmp_path)
    assert state['current']['task_id'] == 'T02'
    assert state['current']['checks'] == ['python check.py']
    assert state['blocked'][0]['unfinished_dependencies'] == ['T02']
    path.write_text(path.read_text() + '\n## T04: Competing\nStatus: in_progress\n')
    state = playbook.task_state(tmp_path)
    assert state['state'] == 'ambiguous'
    assert state['current'] is None
    assert 'multiple active' in state['next_action']


def test_status_does_not_promote_nested_acceptance_refs_to_commands(tmp_path):
    (tmp_path / 'docs').mkdir()
    (tmp_path / 'docs/tasks.md').write_text('## T01: Test the thing\nStatus: in_progress\n'
        'Acceptance-Criteria:\n  - id: AC-1\n    test: tests/test_behavior.py::test_case\n')
    assert playbook.task_state(tmp_path)['current']['checks'] == []


def test_source_pin_tracks_copied_hooks_but_ignores_old_runs(tmp_path):
    (tmp_path / 'PLAYBOOK.md').write_text('Playbook')
    (tmp_path / 'shared').mkdir()
    (tmp_path / 'shared/practices.json').write_text(json.dumps({
        'schema_version': 'playbook.practices.v1', 'practices': []}))
    (tmp_path / 'hooks').mkdir()
    hook = tmp_path / 'hooks/guard_files.sh'
    hook.write_text('exit 1')
    first = c.source_identity(tmp_path)['content_sha256']
    (tmp_path / 'reports').mkdir()
    (tmp_path / 'reports/run.txt').write_text('historical')
    assert c.source_identity(tmp_path)['content_sha256'] == first
    hook.write_text('exit 0')
    assert c.source_identity(tmp_path)['content_sha256'] != first
