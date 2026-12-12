#!/usr/bin/env python3
"""Check active navigation, workflow wiring, ownership and preserved source bytes.

No models, browsers, project commands or network access. Historical documents
are hash-checked, not treated as current installation/workflow instructions.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import unquote, urlsplit

import vnext_check as contracts
import practice_library

NAVIGATION = ('README.md', 'AGENTS.md', 'engineering/README.md', 'engineering/SETUP.md',
              'engineering/INTEGRATIONS.md', 'engineering/addons/ACCEPTANCE.md',
              'engineering/experiments/README.md',
              'evals/practice_selection/README.md', 'examples/engineering/README.md',
              'tools/README.md', 'docs/maintainability.md', 'docs/specifications.md', 'shared/README.md', 'docs/README.md', 'docs/STATUS.md',
              'docs/governed/README.md', 'docs/usage_guide.md', 'docs/PROJECT_PLAN.md',
              'docs/CODEX_PROMPT.md', 'archive/README.md',
              'archive/2026-11-08-consolidation/README.md')
MANIFEST = 'archive/2026-11-08-consolidation/manifest.json'


def contained(root: Path, relative: str) -> Path:
    path = (root / relative).resolve()
    if not path.is_relative_to(root):
        raise ValueError(f'Path escapes repository: {relative}')
    return path


def headings(text: str) -> set[str]:
    found: dict[str, int] = {}
    result = set()
    for title in re.findall(r'^#{1,6}\s+(.+?)\s*#*$', text, re.M):
        slug = re.sub(r'[^\w\- ]', '', title.lower()).replace(' ', '-')
        count = found.get(slug, 0)
        result.add(f'{slug}-{count}' if count else slug)
        found[slug] = count + 1
    return result


def check_links(root: Path, relative: str) -> list[str]:
    path = contained(root, relative)
    if not path.is_file():
        return [f'Missing navigation page: {relative}']
    # Inline links in the maintained navigation, not code samples or snapshots.
    text = re.sub(r'^```.*?^```[^\n]*$', '', path.read_text(encoding='utf-8'), flags=re.M | re.S)
    errors = []
    for target in re.findall(r'\[[^\]\n]*\]\(([^)\n]+)\)', text):
        url = urlsplit(target.strip('<>'))
        if url.scheme or url.netloc:
            continue
        resolved = (path.parent / unquote(url.path)).resolve() if url.path else path
        if not resolved.is_relative_to(root) or not resolved.exists():
            errors.append(f'{relative}: broken local link {target}')
        elif url.fragment and resolved.suffix == '.md':
            if unquote(url.fragment) not in headings(resolved.read_text(encoding='utf-8')):
                errors.append(f'{relative}: missing heading {target}')
    return errors


def check_workflows(root: Path, data: dict) -> list[str]:
    if not isinstance(data, dict) or data.get('schema_version') != 'playbook.workflows.v1':
        return ['Unsupported workflow map']
    entries = data.get('workflows')
    if not isinstance(entries, list) or any(not isinstance(e, dict) for e in entries):
        return ['Invalid workflow entries']
    ids = [e.get('id') for e in entries]
    if any(not isinstance(i, str) for i in ids) or len(set(ids)) != len(ids):
        return ['Missing or duplicate workflow identity']
    errors = []
    for required in ('init', 'status', 'verify', 'spec', 'maintainability', 'handoff',
                     'connect', 'update', 'rollback', 'practice_selection'):
        if required not in ids:
            errors.append(f'Missing supported scenario: {required}')
    for entry in entries:
        for field in ('guides', 'implementation', 'verification'):
            refs = entry.get(field)
            if not isinstance(refs, list) or not refs:
                errors.append(f'{entry["id"]}: no {field} connection')
                continue
            for ref in refs:
                if not isinstance(ref, str) or not contained(root, ref).is_file():
                    errors.append(f'{entry["id"]}: missing {field} {ref}')
    return errors


def check(root: Path) -> tuple[list[str], list[dict]]:
    root = root.resolve()
    errors = []
    rules = contracts.validate_rules(json.loads((root / 'shared/ownership.json').read_text(encoding='utf-8')))
    result = subprocess.run(['git', 'ls-files', '-z'], cwd=root, capture_output=True, check=True)
    paths = sorted(set(result.stdout.decode('utf-8').rstrip('\0').split('\0')))
    inventory = []
    for path in paths:
        try:
            inventory.append({'path': path, 'zone': contracts.classify(path, rules)})
        except ValueError as exc:
            errors.append(str(exc))
    for relative in NAVIGATION:
        errors.extend(check_links(root, relative))
    errors.extend(check_workflows(root, json.loads((root / 'shared/workflows.json').read_text(encoding='utf-8'))))
    practice_library.catalogue(root)
    for relative, expected in contracts.LOCKS.items():
        path = contained(root, relative)
        if not path.is_file() or contracts.blob_sha(path.read_bytes()) != expected:
            errors.append(f'Preserved source changed/missing: {relative}')
    manifest = json.loads((root / MANIFEST).read_text(encoding='utf-8'))
    for entry in manifest['files']:
        path = contained(root, entry['snapshot'])
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != entry['sha256']:
            errors.append(f'Historical snapshot changed/missing: {entry["snapshot"]}')
    body = (root / 'PLAYBOOK.md').read_bytes().split(b'\n## 1. Philosophy', 1)
    if len(body) != 2 or hashlib.sha256(body[1]).hexdigest() != manifest['manual_contract_body_sha256']:
        errors.append('Formal manual contract body changed without an explicit migration')
    return errors, inventory


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path('.'))
    parser.add_argument('--inventory', action='store_true')
    args = parser.parse_args(argv)
    try:
        errors, inventory = check(args.root)
        result = {'status': 'fail' if errors else 'contracts_valid', 'errors': errors,
                  'tracked_files': len(inventory),
                  'meaning': 'Source wiring and preservation only; no live-use or productivity verdict.'}
        if args.inventory:
            result['inventory'] = inventory
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return int(bool(errors))
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as exc:
        print(f'check_repository: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
