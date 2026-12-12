# Repository setup and verification

These commands develop the Playbook itself. Target applications need their own
dependencies, not this repository's Harness Lab. Use Python 3.11+ (CI uses 3.12)
and a separate working branch.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pip check
```

The local requirements include pytest, jsonschema and the companion Harness Lab.
Do not use global pip or sudo.

## Offline checks

Run from the repository root with the virtual environment activated:

```bash
python tools/check_repository.py --root .
python -m pytest -q -ra --test-track current
python tools/verify_playbook.py --root .
python tools/integrity_check.py --root .
python engineering/addons/bundle.py check
python -m unittest discover -s engineering/addons -p 'test_*.py' -v
python -m unittest discover -s engineering/conversation-index -p 'test_*.py' -v
python tools/skill_security_gate.py --root . --discover-agent-skills
git diff --check
```

The [engineering CI job](../.github/workflows/playbook-checks.yml) runs the
core, addon and conversation-index checks together on one runner. The index
tests use temporary data and simulated providers. No installer is built.

For pull requests, run `python -m engineering.experiments.check_kit --base TARGET`
with the actual target branch or commit. The [experiment guide](experiments/README.md)
describes the paired measurements required for additions to the kit.

For shared changes the canonical verifier already runs the current pytest track;
there is no need to run the same full suite twice. The separate pytest command
is useful while developing or selecting focused tests.

`check_repository.py` validates active links, workflow wiring, ownership and
preserved source contracts. `verify_playbook.py` exercises the generated-project
matrix and canonical validators. Focused tests are sufficient for a narrow change;
run broader checks when shared behavior or packaging changes.

Pytest defaults to `--test-track current`: portable code/contract regressions
remain selected, including sandbox and historical-tool negative tests. Exactly
two frozen-host identity/account probes are reported as deselected, not passed.
They remain available separately:

```bash
python -m pytest -q -ra --test-track historical --strict-environment-pilots
# Explicit combined run, when all historical prerequisites are available:
python -m pytest -q -ra --test-track all --strict-environment-pilots
```

Strict mode rejects missing prerequisites. With prerequisites present, actual
assertions still run and host drift still fails. Neither track rewrites historical
locks. A green current track makes no claim about the frozen host or live models.

## Retained compatibility

Product/Native/Desktop are retired. Their shared-helper and archive regressions
remain executable without promoting them to active products:

```bash
python tools/vnext_check.py --root . --archive
python -m unittest discover -s tests/vnext -v
python distribution/native/sync_runtime.py --check
python -m unittest discover -s distribution/native -p 'test_*.py' -v
python -m unittest discover -s distribution/desktop -p 'test_*.py' -v
```

The old builders require explicit `--archived-preview`. Archive checks run
locally on explicit request. [Archive boundaries](../archive/README.md) explain
why the code paths remain.

## Working files and historical evidence

Use `python tools/playbook.py status` in this checkout to find the current
instructions and the last local source verification. Ordinary checks write
to `.playbook-artifacts/`. Cost rollups and skill scans use that directory
by default. Explicit `--output` and `--reports-dir` paths still work.
With external `--artifact-dir` logs, RAG comparison inputs and results stay
in the project's local artifacts so their hash references remain resolvable.

[Historical reports](../reports/README.md) preserve earlier decisions and
runs. Root ripgrep searches skip large runs, old Markdown snapshots and
the historical task ledger via `.rgignore`. To include them, run
`rg --no-ignore 'pattern' reports/ archive/ docs/vnext/history/ docs/tasks.md`.
Git, verification tools and evidence paths are unaffected.

## Evidence

Record command, environment, result and relevant source identity. Local checks
establish only the behavior exercised. Real model/browser integration, clean
machines, external users and paid experiments need actual observation and
applicable authorization. Keep them NOT_RUN until then. Current results belong
in [status](../docs/STATUS.md); frozen reports remain unchanged.
