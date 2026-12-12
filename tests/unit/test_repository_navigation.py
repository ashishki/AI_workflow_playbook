from __future__ import annotations

import copy
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
import check_repository as checker
import practice_library
sys.path.pop(0)


def test_links_check_files_fragments_and_escape(tmp_path: Path) -> None:
    (tmp_path / 'guide.md').write_text('# Guide\n\n## Run checks\n')
    (tmp_path / 'README.md').write_text('[guide](guide.md#run-checks)\n[site](https://example.com)\n')
    assert checker.check_links(tmp_path, 'README.md') == []
    for link in ('missing.md', 'guide.md#missing', '../outside.md'):
        (tmp_path / 'README.md').write_text(f'[broken]({link})\n')
        assert checker.check_links(tmp_path, 'README.md')


def test_workflow_map_cannot_drop_core_scenario_or_reference_missing_implementation() -> None:
    data = json.loads((ROOT / 'shared/workflows.json').read_text())
    assert checker.check_workflows(ROOT, data) == []
    for scenario in ('verify', 'spec', 'maintainability'):
        bad = copy.deepcopy(data)
        bad['workflows'] = [entry for entry in bad['workflows'] if entry['id'] != scenario]
        assert checker.check_workflows(ROOT, bad)
    bad = copy.deepcopy(data)
    bad['workflows'][0]['implementation'] = ['tools/missing.py']
    assert checker.check_workflows(ROOT, bad)


def test_practice_export_rejects_retired_or_escaping_sources(tmp_path: Path) -> None:
    (tmp_path / 'shared').mkdir()
    retired = tmp_path / 'product/README.md'
    retired.parent.mkdir()
    retired.write_text('Retired route')
    for source in ('product/README.md', '../outside.md'):
        data = {'schema_version': 'playbook.practices.v1', 'practices': [
            {'id': 'bad', 'when': 'condition', 'skip_when': 'exception',
             'action': 'action', 'sources': [source]}]}
        (tmp_path / 'shared/practices.json').write_text(json.dumps(data))
        try:
            practice_library.payload(tmp_path)
        except ValueError:
            pass
        else:
            raise AssertionError('Unsafe or retired practice source accepted')
