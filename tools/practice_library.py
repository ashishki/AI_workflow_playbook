"""Render task-conditioned guidance and a portable, instruction-only library.

The agent evaluates applicability. This module packages existing references; it
does not run skills, install host integrations or infer permissions from keywords.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path, PurePosixPath
import re
from urllib.parse import unquote, urlsplit


def catalogue(root: Path) -> list[dict]:
    data = json.loads((root / 'shared/practices.json').read_text(encoding='utf-8'))
    if data.get('schema_version') != 'playbook.practices.v1':
        raise ValueError('Unsupported practice catalogue')
    entries = data['practices']
    seen = set()
    for entry in entries:
        if entry['id'] in seen:
            raise ValueError('Duplicate practice identity')
        seen.add(entry['id'])
        for field in ('when', 'skip_when', 'action', 'sources'):
            if not entry.get(field):
                raise ValueError(f'{entry["id"]}: missing {field}')
        for relative in entry['sources']:
            path = root / relative
            if (PurePosixPath(relative).is_absolute() or '..' in PurePosixPath(relative).parts
                    or not path.resolve().is_relative_to(root.resolve()) or not path.is_file()):
                raise ValueError(f'Invalid practice source: {relative}')
            if relative.startswith(('archive/', 'product/', 'plugins/playbook-native/', 'docs/native/')):
                raise ValueError(f'Retired source in active practices: {relative}')
    return entries


BASE_PRACTICES = ('task-and-proof', 'handoff')


def routing(root: Path, *, compact: bool, enabled) -> str:
    """Keep the everyday actions available offline even without a library copy."""
    selection = []
    if compact:
        selection.append(
            "Choose practices by task and state the selection briefly. For cross-component,\n"
            "interface or retrieval changes, check design, UI or RAG guidance as applicable.\n"
            "From the pinned checkout in `.playbook/connection.json`, inspect a procedure\n"
            "with `python3 tools/playbook.py practices --show ID`. To keep its sources\n"
            "offline use `python3 tools/playbook.py practices --root TARGET --enable ID --apply`.\n"
        )
        for entry in catalogue(root):
            if entry['id'] in BASE_PRACTICES:
                selection.append(f"- **{entry['id']}** — {entry['action']}")
        selection.append('')
        if enabled:
            selection.append("Read the relevant local procedures listed in `docs/PLAYBOOK_GUIDE.md`.")
    else:
        selection.append(
            "Read `docs/PLAYBOOK_GUIDE.md` at task start. Select practices from the task's\n"
            "actual behavior and project rules, state the selection briefly, and read only\n"
            "those procedures. Load optional practices from the pinned source when needed."
        )
    template = (root / 'templates/PLAYBOOK_CONNECTION.md').read_text(encoding='utf-8')
    return template.replace('{{PRACTICE_SELECTION}}', '\n'.join(selection)).rstrip()


def guide(root: Path, *, portable: bool = False, enabled=None) -> str:
    enabled = set(BASE_PRACTICES if enabled is None else enabled)
    entries = catalogue(root)
    lines = ['# Choose practices for the current task', '',
             'Read the task and project contract first. Choose from actual behavior and scope,',
             'not keywords or the repository name. State your selection briefly. A prose-only',
             'change uses its relevant checks; it does not activate UI or RAG practices.', '',
             'Only enabled procedures are copied locally. For another relevant practice, use the',
             'pinned source checkout recorded in `.playbook/connection.json`:', '',
             '```text', 'python /path/to/playbook/tools/playbook.py practices --show ui',
             'python /path/to/playbook/tools/playbook.py practices --root . --enable ui --apply',
             '```', '',
             'Loading instructions grants no new access, installation, spend or deployment authority.',
             'Keep existing approvals; record unavailable live checks as NOT_RUN. Never load the',
             'entire library for a small task. Optional procedures are not prerequisites by name.', '',
             '| Practice | Apply when | Skip when | Local |', '|---|---|---|---|']
    for e in entries:
        local = 'enabled' if e['id'] in enabled else 'on demand'
        lines.append(f"| {e['id']} | {e['when']} | {e['skip_when']} | {local} |")
    for e in entries:
        if e['id'] not in enabled:
            continue
        lines += ['', f"## {e['id']}", '', e['action'], '']
        for src in e['sources']:
            dest = '../.playbook/library/' + src if portable else str((root / src).resolve())
            lines.append(f'- [{src}]({dest})')
    return '\n'.join(lines) + '\n'


def details(root: Path, name: str) -> str:
    entries = {e['id']: e for e in catalogue(root)}
    if name not in entries:
        raise ValueError(f'Unknown practice: {name}')
    e = entries[name]
    return (f"# {name}\n\nApply when: {e['when']}\nSkip when: {e['skip_when']}\n\n"
            + e['action'] + '\n\n' + '\n'.join(str(root / p) for p in e['sources']) + '\n')


def payload(root: Path, enabled=None) -> dict[str, str]:
    selected = set(BASE_PRACTICES if enabled is None else enabled)
    if not selected:
        return {}
    entries = catalogue(root)
    unknown = selected - {e['id'] for e in entries}
    if unknown:
        raise ValueError('Unknown practices: ' + ', '.join(sorted(unknown)))
    entries = [e for e in entries if e['id'] in selected]
    sources = {source for entry in entries for source in entry['sources']}
    files = {'docs/PLAYBOOK_GUIDE.md': guide(root, portable=True, enabled=selected)}
    hashes = {}
    for relative in sorted(sources):
        path = root / relative
        original = path.read_text(encoding='utf-8')

        def link(match: re.Match) -> str:
            label, href = match[1], match[2]
            url = urlsplit(href)
            if url.scheme or url.netloc or not url.path:
                return match[0]
            dest = (path.parent / unquote(url.path)).resolve()
            if dest.is_relative_to(root.resolve()):
                source = dest.relative_to(root.resolve()).as_posix()
                if source in sources:
                    return match[0]
                # Preserve discoverability without a broken link in the portable
                # subset or an implicit dependency on the author's workstation.
                return f'{label} (upstream source: `{source}`)'
            return f'{label} (upstream reference: `{href}`)'

        rendered = re.sub(r'\[([^\]\n]+)\]\(([^)\n]+)\)', link, original)
        destination = '.playbook/library/' + relative
        files[destination] = rendered
        hashes[destination] = {
            'source': relative, 'source_sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
            'sha256': hashlib.sha256(rendered.encode('utf-8')).hexdigest(),
        }
    files['.playbook/practice_sources.json'] = json.dumps({
        'schema_version': 'playbook.practice_sources.v1',
        'enabled': sorted(selected),
        'meaning': 'Instruction-only source copies; unavailable local links labeled as upstream references.',
        'files': hashes,
    }, indent=2) + '\n'
    return files
