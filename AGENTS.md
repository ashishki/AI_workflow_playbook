# Working in this repository

At task start consult `shared/practices.json` (or `python tools/playbook.py practices`),
select relevant procedures from actual task facts, and read only those sources.
State the selection briefly. Skip unrelated practices; selection grants no new authority.

This is one engineering Playbook. Start with `README.md` and
`engineering/README.md`; read only the references relevant to the task.

- Current scope, verification and unfinished work: `docs/STATUS.md`.
- Commands and their outputs: `tools/README.md`.
- Canonical implementations and verification map: `shared/README.md` and
  `shared/workflows.json`. File ownership: `shared/ownership.json`.
- Repository setup and checks: `engineering/SETUP.md`.

Before adding a document, practice or tool to the kit, follow
`engineering/experiments/README.md`. Name its consumer and demonstrate a
measurable gain on disposable fixtures without weakening existing checks.

The owner retired the non-developer Product route on 2026-11-08. Its plans,
onboarding and historical acceptance work are under `archive/`. Old delivery,
vNext and Native pointers are not the active queue. Do not restart their pilots,
publish packages, or install the retired plugin as part of ordinary work.
Retained source paths and bundled copies are compatibility surfaces; see
`archive/README.md` before moving them.

Existing downstream contracts, pinned methods and approvals remain binding.
Read the target project's instructions before changing it. Keep the task bounded,
implement, run relevant checks, and report observed results and remaining work.
Do not import all formal controls into a small documentation task.

Preserve frozen evidence, source paths and unrelated user changes. Work on a
separate branch; no main/master writes, push, rollout, account use, paid calls
or external sends without applicable authority. Documentation work grants no
new permissions. Do not invent review, pilot or user-benefit results. No recursive
reviewers; independent model/browser work remains NOT_RUN until observed.

For navigation/entrypoint changes run `python tools/check_repository.py --root .`
and the affected tests. For core changes use `python tools/verify_playbook.py --root .`
and the relevant tests in `tests/`. Full offline checks are in `engineering/SETUP.md`.
For retained package compatibility use `distribution/native/sync_runtime.py --check`
and the explicitly documented archive checks. New primary documentation is English.
