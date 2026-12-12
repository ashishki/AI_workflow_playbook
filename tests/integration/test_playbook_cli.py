"""Exercise the public workflow with disposable projects and real local commands."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]


def test_published_example_preserves_failure_and_survives_fresh_process(tmp_path):
    target = tmp_path / 'demo'
    result = subprocess.run([sys.executable, str(ROOT / 'examples/engineering/demo.py'),
                             '--output', str(target)], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    summary = json.loads(result.stdout)
    assert (summary['baseline_exit_code'], summary['fixed_exit_code']) == (1, 0)
    assert summary['fresh_session_task_state'] == 'complete'
    assert (target / 'HANDOFF.md').is_file()
    before = (target / 'invoices.py').read_bytes()
    repeated = subprocess.run([sys.executable, str(ROOT / 'examples/engineering/demo.py'),
                               '--output', str(target)], capture_output=True, text=True)
    assert repeated.returncode != 0
    assert (target / 'invoices.py').read_bytes() == before


def cli(*args: str | Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(ROOT / 'tools/playbook.py'), *map(str, args)],
                          cwd=ROOT, capture_output=True, text=True, check=False)


def initialize(target: Path, *args: str) -> subprocess.CompletedProcess:
    return cli('init', target, '--operational-pain', 'Repeated requests create duplicate invoices.',
               '--current-workaround', 'An operator removes duplicates manually.',
               '--first-proof-metric', 'Repeated requests produce one invoice.',
               '--verify-argv', json.dumps(['{python}', 'check.py']), *args)


def test_init_verify_failure_fix_and_fresh_session_handoff(tmp_path: Path) -> None:
    target = tmp_path / 'Проект with spaces'
    result = initialize(target, '--dry-run')
    assert result.returncode == 0, result.stderr
    assert not target.exists()
    result = initialize(target)
    assert result.returncode == 0, result.stderr
    readiness = json.loads((target / '.playbook/readiness_state.json').read_text())
    assert readiness['mode'] == 'lean-core'
    assert not (target / 'PLAYBOOK.md').exists()
    for retired in ('product', 'plugins', 'distribution', 'archive'):
        assert not (target / retired).exists()
    status = json.loads(cli('status', '--root', target, '--json').stdout)
    assert status['verification']['state'] == 'NOT_RUN'
    assert status['maintainability']['state'] == 'NOT_RUN'
    # An actual project command fails, then passes after the fixture is fixed.
    (target / 'invoices.json').write_text('["same-request", "same-request"]')
    (target / 'check.py').write_text(
        'import json\nfrom pathlib import Path\n'
        'rows = json.loads(Path("invoices.json").read_text())\n'
        'assert len(rows) == len(set(rows)), "duplicate invoice"\n')
    result = cli('verify', '--root', target)
    assert result.returncode != 0
    recorded = json.loads((target / '.playbook-artifacts/project_verification.json').read_text())
    assert recorded['required_failures'] > 0
    (target / 'invoices.json').write_text('["same-request"]')
    for command in (('init', '-q'), ('add', '.'),
                    ('-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '-qm', 'init')):
        subprocess.run(['git', *command], cwd=target, check=True)
    result = cli('verify', '--root', target)
    assert result.returncode == 0, result.stdout + result.stderr
    # A later edit is not promoted to PASS by the snapshot, even with old success.
    (target / 'invoices.json').write_text('["same-request", "same-request"]')
    status = json.loads(cli('status', '--root', target, '--json').stdout)
    assert status['verification']['state'] == 'RECORDED_UNVALIDATED'
    assert status['verification']['head_relation'] == 'same'
    assert any('working tree' in action for action in status['next_actions'])
    handoff = tmp_path / 'handoff.md'
    result = cli('handoff', '--root', target, '--output', handoff)
    assert result.returncode == 0, result.stderr
    before = handoff.read_bytes()
    assert b'RECORDED_UNVALIDATED' in before
    assert b'docs/tasks.md' in before
    assert cli('handoff', '--root', target, '--output', handoff).returncode != 0
    assert handoff.read_bytes() == before


def test_retrofit_preserves_owner_instructions_and_contract_mode(tmp_path: Path) -> None:
    index = tmp_path / 'docs/README.md'
    index.parent.mkdir()
    index.write_text('# Owner navigation\n')
    for name in ('AGENTS.md', 'CLAUDE.md'):
        (tmp_path / name).write_text('Existing owner instruction\n')
    result = initialize(tmp_path, '--mode', 'standard', '--retrofit')
    assert result.returncode == 0, result.stderr
    for name in ('AGENTS.md', 'CLAUDE.md'):
        assert (tmp_path / name).read_text() == 'Existing owner instruction\n'
    assert not (tmp_path / '.playbook').exists()  # preview is read-only
    result = initialize(tmp_path, '--mode', 'standard', '--retrofit', '--apply')
    assert result.returncode == 0, result.stderr
    for name in ('AGENTS.md', 'CLAUDE.md'):
        content = (tmp_path / name).read_text()
        assert content.startswith('Existing owner instruction\n')
        assert content.count('<!-- playbook:begin -->') == 1
        assert 'docs/PLAYBOOK_GUIDE.md' in content
    assert not (tmp_path / 'PLAYBOOK.md').exists()
    assert not (tmp_path / 'docs/CONTRACT_LITE.md').exists()
    assert index.read_text() == '# Owner navigation\n'
    assert not (tmp_path / 'docs/CODEX_PROMPT.md').exists()


@pytest.mark.skipif(sys.platform == 'win32', reason='POSIX hook execution')
def test_explicit_hooks_remain_executable_after_staged_initialization(tmp_path):
    result = initialize(tmp_path, '--mode', 'strict', '--install-claude-hooks')
    assert result.returncode == 0, result.stderr
    hook = tmp_path / 'hooks/guard_files.sh'
    assert hook.stat().st_mode & 0o111
    smoke = subprocess.run([str(hook)], cwd=tmp_path,
                            input=json.dumps({'tool_input': {'file_path': 'docs/README.md'}}),
                            capture_output=True, text=True)
    assert smoke.returncode == 0, smoke.stderr
    settings = json.loads((tmp_path / '.claude/settings.json').read_text())
    assert settings['hooks']


@pytest.mark.parametrize('payload', ['{invalid', '[]', '{"schema_version":"unknown"}'])
def test_unreadable_verification_is_an_error_not_success(tmp_path: Path, payload: str) -> None:
    artifacts = tmp_path / '.playbook-artifacts'
    artifacts.mkdir()
    (artifacts / 'project_verification.json').write_text(payload)
    assert cli('status', '--root', tmp_path, '--json').returncode == 2


def test_verify_requires_local_config_and_preserves_exit_code(tmp_path: Path) -> None:
    assert cli('verify', '--root', tmp_path).returncode == 2
    (tmp_path / '.playbook').mkdir()
    (tmp_path / '.playbook/project_verification.json').write_text('{}')
    (tmp_path / 'tools').mkdir()
    (tmp_path / 'tools/verify_project.py').write_text('raise SystemExit(23)\n')
    assert cli('verify', '--root', tmp_path).returncode == 23


def test_project_cannot_redirect_state_reads_outside_its_root(tmp_path: Path) -> None:
    target = tmp_path / 'project'
    target.mkdir()
    outside = tmp_path / 'private'
    outside.mkdir()
    try:
        (target / '.playbook-artifacts').symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip('symlinks unavailable on this host')
    assert cli('status', '--root', target).returncode == 2


@pytest.mark.parametrize('builder', ['native', 'desktop'])
def test_retired_builders_require_explicit_archive_selection(tmp_path: Path, builder: str) -> None:
    output = tmp_path / 'kit'
    result = subprocess.run([sys.executable, str(ROOT / f'distribution/{builder}/build.py'),
                             '--output', str(output)], capture_output=True, text=True)
    assert result.returncode != 0
    assert '--archived-preview' in result.stderr
    assert not output.exists()


def test_practice_library_is_portable_and_wired_to_both_hosts(tmp_path: Path) -> None:
    assert initialize(tmp_path).returncode == 0
    for instructions in ('AGENTS.md', 'CLAUDE.md'):
        assert 'docs/PLAYBOOK_GUIDE.md' in (tmp_path / instructions).read_text()
    guide = (tmp_path / 'docs/PLAYBOOK_GUIDE.md').read_text()
    assert str(ROOT) not in guide  # no dependency on the author's workstation
    manifest = json.loads((tmp_path / '.playbook/practice_sources.json').read_text())
    for relative, entry in manifest['files'].items():
        content = (tmp_path / relative).read_bytes()
        assert hashlib.sha256(content).hexdigest() == entry['sha256']
        assert hashlib.sha256((ROOT / entry['source']).read_bytes()).hexdigest() == entry['source_sha256']
        assert not entry['source'].startswith(('archive/', 'product/', 'plugins/'))
    # No background activation, model runtime or implicit global host installation.
    assert not (tmp_path / '.agents').exists()
    assert not (tmp_path / '.claude').exists()
    sys.path.insert(0, str(ROOT / 'tools'))
    try:
        import check_repository
        for relative in ['docs/PLAYBOOK_GUIDE.md', *manifest['files']]:
            assert check_repository.check_links(tmp_path, relative) == []
    finally:
        sys.path.pop(0)


def test_status_preserves_criteria_and_never_promotes_test_refs(tmp_path):
    (tmp_path / 'docs').mkdir()
    task = tmp_path / 'docs/tasks.md'
    for heading in ('##', '###'):
        task.write_text(f"""{heading} T01: Retry
Acceptance-Criteria:
  - id: INV-01
    description: Keep one.
    test: test_invoice.py::Retry::test_key
  - id: INV-02
    description: Keep order.
    test: test_invoice.py::Retry::test_order
Verification: python -m unittest -v
""")
        current = json.loads(cli('status', '--root', tmp_path, '--json').stdout)['tasks']['current']
        assert current['checks'] == ['python -m unittest -v']
        assert [item['id'] for item in current['acceptance_criteria']] == ['INV-01', 'INV-02']


def test_toolkit_snapshot_uses_current_work_instead_of_the_archived_queue():
    result = cli('status', '--root', ROOT, '--json')
    assert result.returncode == 0, result.stderr
    state = json.loads(result.stdout)
    assert state['tasks']['current'] is None
    assert 'docs/STATUS.md' in state['state_files']
    assert 'docs/tasks.md' not in state['state_files']
    assert state['verification']['path'] == '.playbook-artifacts/playbook_verification.json'
    handoff = cli('handoff', '--root', ROOT)
    assert handoff.returncode == 0
    assert 'init --retrofit' not in handoff.stdout
    assert 'tools/verify_playbook.py' in handoff.stdout


@pytest.mark.parametrize('depth', ['oneshot', 'compact_design'])
def test_fresh_project_has_actionable_tasks_and_real_instruction_paths(tmp_path, depth):
    target = tmp_path / 'fresh'
    result = initialize(target, '--planning-depth', depth)
    assert result.returncode == 0, result.stderr
    manifest = json.loads((target / '.playbook/instruction_manifest.json').read_text())
    for item in manifest['artifacts']:
        assert (target / item['path']).is_file(), item
    tasks = (target / 'docs/tasks.md').read_text()
    assert f'Default-Planning-Depth: {depth}' in tasks
    assert 'tools/skill_security_gate.py' not in tasks
    assert 'docs/PROBLEM_FIT.md' in tasks
    assert 'docs/CONTRACT_LITE.md' in tasks
    assert 'docs/CODEX_PROMPT.md' not in tasks
    if depth != 'oneshot':
        registry = json.loads((target / 'docs/design/F01.design.json').read_text())
        assert (target / registry['brief_ref']).is_file()
        assert registry['status'] == 'draft'
    else:
        assert 'docs/PROJECT_BRIEF.md' not in tasks
    assert cli('update', '--root', target).returncode == 0
