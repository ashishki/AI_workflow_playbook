"""Can owners start with less Markdown while keeping decisions and checks intact?"""
import json
import subprocess
import sys

from tools.playbook_validate import parse_task_blocks

SUBJECTS = {
    'file:templates/TASKS_LEAN.md',
    'file:templates/verify_project.py',
    'workflows:init:implementation:templates/TASKS_LEAN.md',
    'workflows:init:implementation:templates/verify_project.py',
    'workflows:verify:implementation:templates/verify_project.py',
    'output:design:docs/PROJECT_BRIEF.md',
}
SCENARIOS = {
    'lean': [],
    'design': ['--planning-depth', 'designed_slices', '--risk-level', 'high'],
    'retrofit': ['--retrofit', '--apply'],
    'standard': ['--mode', 'standard'],
    'strict': ['--mode', 'strict'],
    'portable': ['--portable'],
}
METRIC = 'Find all three missing items'
OWNER = '# Inventory\nKeep the original item order.\n'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def run(root, *argv, expected=0):
    result = subprocess.run([sys.executable, *argv], cwd=root, capture_output=True,
                            text=True, timeout=60)
    require(result.returncode == expected, f'{argv} returned {result.returncode}\n'
            f'{result.stdout}\n{result.stderr}')
    return result.stdout + result.stderr


def generate(source, destination, *, legacy=False):
    projects = {}
    old_default = legacy and '--portable' not in run(source, 'tools/playbook.py', 'init', '--help')
    for mode, flags in SCENARIOS.items():
        if old_default and mode == 'portable':
            # The original default included the full offline library.
            projects[mode] = projects['lean']
            continue
        path = destination / mode
        if mode == 'retrofit':
            path.mkdir(parents=True)
            (path / 'AGENTS.md').write_text(OWNER)
        run(source, 'tools/playbook.py', 'init', str(path), *flags,
            '--project-name', 'Inventory', '--operational-pain', 'Items go missing',
            '--current-workaround', 'Manual count', '--first-proof-metric', METRIC,
            '--verify-argv', '["{python}", "check.py"]')
        projects[mode] = path
    return projects


def outputs(projects):
    return {f'output:{mode}:{path.relative_to(root).as_posix()}'
            for mode, root in projects.items() for path in root.rglob('*')
            if path.is_file() and not path.is_relative_to(root / '.playbook/transactions')
            and '__pycache__' not in path.relative_to(root).parts}


def verify(root):
    observed = []
    for code in (7, 0):
        (root / 'check.py').write_text(f'raise SystemExit({code})\n')
        run(root, 'tools/verify_project.py', '--root', '.', expected=int(code != 0))
        record = json.loads((root / '.playbook-artifacts/project_verification.json').read_text())
        checks = [c for c in record['checks'] if c['id'] == 'project_verification']
        require(len(checks) == 1 and checks[0]['required'] and checks[0]['exit_code'] == code
                and checks[0]['passed'] is (code == 0) and record['required_failures'] == int(code != 0),
                f'{root.name} did not propagate the required check exit {code}')
        observed.append(checks[0]['exit_code'])
    return observed


def measure(projects):
    metrics = {}
    for mode, path in projects.items():
        files = list(path.rglob('*.md'))
        metrics[mode] = {'markdown': len(files), 'bytes': sum(f.stat().st_size for f in files)}
    design = projects['design']
    registry = json.loads((design / 'docs/design/F01.design.json').read_text())
    metrics['brief_present'] = (registry['brief_ref'] == 'docs/PROJECT_BRIEF.md'
                                and (design / registry['brief_ref']).is_file())
    state = design / '.playbook/readiness_state.json'
    data = json.loads(state.read_text())
    require(registry['status'] == 'draft' and data['state'] == 'design_required'
            and data['design_approval_required'] == 'human_required', 'Lost design approval')
    state.write_text(json.dumps({**data, 'state': 'implementation_ready'}))
    result = run(design, 'tools/playbook_validate.py', '--root', '.', '--check', 'readiness', expected=1)
    require('READINESS_DESIGN_APPROVAL_REQUIRED' in result, 'Draft bypassed approval')
    require(('DESIGN_REF_MISSING' in result) != metrics['brief_present'], 'Inconsistent design references')
    require((projects['retrofit'] / 'AGENTS.md').read_text().startswith(OWNER), 'Lost owner rules')
    for mode in ('lean', 'retrofit'):
        metrics[mode]['check_exits'] = verify(projects[mode])
    task = projects['lean'] / 'docs/tasks.md'
    records = {block.task_id: block.to_record() for block in parse_task_blocks(task)}
    metrics['owner_first'] = (records['T01']['owner'] == 'human' and records['T01']['status'] == 'planned'
                              and 'T01' in records['T02']['dependencies'])
    return metrics


def compare(baseline, candidate, source):
    before, after = measure(baseline), measure(candidate)
    print(json.dumps({'study': 'lean_start', 'baseline': before, 'candidate': after}), flush=True)
    for mode in ('lean', 'design', 'retrofit'):
        for metric in ('markdown', 'bytes'):
            require(after[mode][metric] < before[mode][metric], f'No reduction in {mode} {metric}')
    for mode in ('standard', 'strict', 'portable'):
        require({p.relative_to(baseline[mode]) for p in baseline[mode].rglob('*.md')} ==
                {p.relative_to(candidate[mode]) for p in candidate[mode].rglob('*.md')},
                f'Changed {mode} Markdown inventory')
    require(after['brief_present'], 'Missing referenced design brief')
    template = (source / 'templates/verify_project.py').read_bytes()
    for mode in ('lean', 'retrofit'):
        for projects in (baseline, candidate):
            require((projects[mode] / 'tools/verify_project.py').read_bytes() == template,
                    f'Changed generated verifier in {mode}')
    task = (candidate['lean'] / 'docs/tasks.md').read_text()
    require(after['owner_first'] and METRIC in task and '## Contract Lite' in task
            and 'docs/tasks.md' in (candidate['lean'] / 'AGENTS.md').read_text(),
            'Missing owner decision, proof metric or task dependency')
