"""Compare the active kit with the PR base, including files produced by init."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from tools.vnext_check import classify, validate_rules
from . import lean_start

ROOT = Path(__file__).resolve().parents[2]


def inventory(root, files):
    """Include promotions of old sources as well as physically new files."""
    def read(name):
        return json.loads((root / 'shared' / f'{name}.json').read_text(encoding='utf-8'))

    rules = validate_rules(read('ownership'))
    items = {f'file:{path}' for path in files
             if path not in {'.gitattributes', '.gitignore', '.rgignore'}
             and classify(path, rules) in {'engineering', 'shared'}}
    for kind, fields in [('practices', ('sources',)), ('workflows', ('guides', 'implementation'))]:
        for entry in read(kind)[kind]:
            key = f"{kind}:{entry['id']}"
            items.add(key)
            for field in fields:
                items.update(f'{key}:{field}:{path}' for path in entry[field])
    return items


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)


def run_studies(additions, baseline, candidate):
    remaining = set(additions)
    for study in (lean_start,):
        if additions & study.SUBJECTS:
            study.compare(baseline, candidate, ROOT)
            remaining -= study.SUBJECTS
    if remaining:
        raise ValueError('Missing paired experiment for ' + ', '.join(sorted(remaining)))


def check(base, temp):
    before = temp / 'before'
    with ZipFile(BytesIO(git('archive', '--format=zip', base))) as snapshot:
        snapshot.extractall(before)
        old = inventory(before, (name for name in snapshot.namelist() if not name.endswith('/')))
    paths = git('ls-files', '-co', '--exclude-standard', '-z').decode().split('\0')
    new = inventory(ROOT, (p for p in paths if p and (ROOT / p).is_file()))

    baseline = lean_start.generate(before, temp / 'baseline', legacy=True)
    candidate = lean_start.generate(ROOT, temp / 'candidate')
    additions = (new - old) | (lean_start.outputs(candidate) - lean_start.outputs(baseline))
    print(json.dumps({'base': base, 'candidate_head': git('rev-parse', 'HEAD').decode().strip(),
                      'python': sys.version.split()[0], 'additions': sorted(additions)}), flush=True)

    run_studies(additions, baseline, candidate)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', required=True, help='Target branch or commit')
    args = parser.parse_args()
    try:
        base = git('merge-base', 'HEAD', '--', args.base).decode().strip()
        with TemporaryDirectory(prefix='playbook-kit-') as temp:
            check(base, Path(temp))
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        sys.exit(f'Kit check failed. {error}')


if __name__ == '__main__':
    main()
