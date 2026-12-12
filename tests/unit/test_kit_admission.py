import json
import shutil

import pytest

from engineering.experiments import check_kit, lean_start


def test_experiment_can_run_before_its_readme_is_promoted():
    files = ['engineering/experiments/example/README.md', 'tests/unit/test_example.py',
             'archive/example.md']
    baseline = check_kit.inventory(check_kit.ROOT, [])
    assert check_kit.inventory(check_kit.ROOT, files) == baseline
    files.append('docs/example/README.md')
    with pytest.raises(ValueError, match='Missing paired experiment for file:docs/example/README.md'):
        check_kit.run_studies(check_kit.inventory(check_kit.ROOT, files) - baseline, {}, {})


def test_reusing_existing_files_still_requires_a_study(tmp_path):
    shutil.copytree(check_kit.ROOT / 'shared', tmp_path / 'shared')
    before = check_kit.inventory(tmp_path, [])
    path = tmp_path / 'shared/practices.json'
    data = json.loads(path.read_text())
    data['practices'].append({**data['practices'][0], 'id': 'trial'})
    path.write_text(json.dumps(data))
    path = tmp_path / 'shared/workflows.json'
    data = json.loads(path.read_text())
    data['workflows'][0]['guides'].append('docs/STATUS.md')
    path.write_text(json.dumps(data))
    additions = check_kit.inventory(tmp_path, []) - before
    assert 'practices:trial' in additions
    assert 'workflows:init:guides:docs/STATUS.md' in additions
    with pytest.raises(ValueError, match='practices:trial'):
        check_kit.run_studies(additions, {}, {})


def test_new_generated_output_is_detected_even_without_a_new_template(tmp_path):
    (tmp_path / 'EXTRA.md').touch()
    (tmp_path / '.playbook/transactions').mkdir(parents=True)
    (tmp_path / '.playbook/transactions/random-id.json').touch()
    additions = lean_start.outputs({'lean': tmp_path})
    assert additions == {'output:lean:EXTRA.md'}
    with pytest.raises(ValueError, match='output:lean:EXTRA.md'):
        check_kit.run_studies(additions, {}, {})


@pytest.mark.parametrize('metric', ['markdown', 'bytes'])
def test_named_study_cannot_pass_without_an_improvement(monkeypatch, metric):
    before = {'lean': {'markdown': 10, 'bytes': 100}}
    after = {'lean': {'markdown': 2, 'bytes': 80}}
    after['lean'][metric] = before['lean'][metric]
    monkeypatch.setattr(lean_start, 'measure', lambda projects: projects)
    with pytest.raises(ValueError, match=f'No reduction in lean {metric}'):
        check_kit.run_studies({'file:templates/TASKS_LEAN.md'}, before, after)


def test_verifier_must_fail_for_the_declared_check(tmp_path, monkeypatch):
    result = tmp_path / '.playbook-artifacts/project_verification.json'
    result.parent.mkdir()
    result.write_text(json.dumps({'required_failures': 1, 'checks': [
        {'id': 'playbook_contract', 'exit_code': 1, 'passed': False, 'required': True}
    ]}))
    monkeypatch.setattr(lean_start, 'run', lambda *args, **kwargs: '')
    with pytest.raises(ValueError, match='required check exit 7'):
        lean_start.verify(tmp_path)
