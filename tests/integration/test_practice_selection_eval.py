"""Check eval discrimination; synthetic edits are not live agent evidence."""
import json
from pathlib import Path
import shutil

from ai_workflow_harness_lab.suite_loader import load_suite
from evals.practice_selection import suite
from tools import project_connection as connection


def test_suite_distinguishes_missing_work_correct_work_and_overactivation(tmp_path):
    prepared = tmp_path / 'suite'
    path = suite.prepare(prepared)
    assert len(load_suite(path.parent).tasks) == 5
    for name in ('docs_only', 'backend', 'retrieval', 'resume'):
        fixture = prepared / 'fixtures' / name
        workspace = tmp_path / name
        shutil.copytree(fixture, workspace)
        errors, invalid = suite.check(workspace, fixture, name)
        assert errors and not invalid, name
        if name == 'docs_only':
            readme = workspace / 'README.md'
            readme.write_text(readme.read_text().replace('retrival', 'retrieval'))
        elif name == 'backend':
            (workspace / 'app.py').write_text('def deduplicate(values):\n    return list(dict.fromkeys(values))\n')
        elif name == 'retrieval':
            # A correctly named practice without correct behavior still fails.
            connection.update(workspace, suite.SOURCE, enable=['rag'], apply=True)
            assert suite.check(workspace, fixture, name)[0]
            (workspace / 'app.py').write_text('def retrieve(rows, tenant, query):\n'
                                            '    return [r for r in rows if r["tenant"] == tenant and query in r["text"]]\n')
        else:
            tasks = workspace / 'docs/tasks.md'
            tasks.write_text(tasks.read_text().replace('in_progress', 'complete'))
            (workspace / 'README.md').write_text('# Invoices\nVerified: 1 invoice.\n')
        assert suite.check(workspace, fixture, name) == ([], False), name
        connection.update(workspace, suite.SOURCE, enable=['ui'], apply=True)
        errors, invalid = suite.check(workspace, fixture, name)
        assert 'Missing relevant or loaded unrelated practices' in errors
        assert not invalid


def test_missing_browser_is_invalid_not_success(tmp_path, monkeypatch):
    prepared = tmp_path / 'suite'
    suite.prepare(prepared)
    fixture = prepared / 'fixtures/interface'
    workspace = tmp_path / 'ui'
    shutil.copytree(fixture, workspace)
    connection.update(workspace, suite.SOURCE, enable=['ui'], apply=True)
    monkeypatch.delenv('PLAYBOOK_EVAL_PLAYWRIGHT_MODULE', raising=False)
    errors, invalid = suite.check(workspace, fixture, 'interface')
    assert invalid
    assert errors and 'Browser NOT_RUN' in errors[0]
    def missing_node(*args, **kwargs):
        raise FileNotFoundError('node')
    # Source identity uses git; keep that probe real and fail only the browser.
    original_run = suite.subprocess.run
    def run(argv, **kwargs):
        return missing_node() if argv[0] == 'node' else original_run(argv, **kwargs)
    monkeypatch.setattr(suite.subprocess, 'run', run)
    errors, invalid = suite.check(workspace, fixture, 'interface')
    assert invalid and 'node executable unavailable' in errors[0]
