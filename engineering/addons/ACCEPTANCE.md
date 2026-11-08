# Validate conditional practice selection

Source/package checks and actual host behavior are different results. Use an
isolated project and the selected source revision. Record the host version,
model, scope, budget, assistance and outputs. Real model/browser work needs its
applicable authorization; this document does not launch it.

## Offline

```bash
python -m unittest discover -s engineering/addons -p 'test_*.py' -v
python engineering/addons/bundle.py check
python tools/check_repository.py --root .
```

The initializer integration tests exercise the portable library, both host entry
files, generated verification failure/success, preserved owner files and handoff.
Addon tests check equal source bodies, automatic-selection metadata, selective
installation, collisions, symlinks, edits and package hashes.

## Live scenarios — currently NOT_RUN for this change

| Request, without naming a skill | Expected observable behavior |
|---|---|
| Correct a README typo | A bounded prose edit and relevant check; no UI, RAG, design or heavy-check ceremony |
| Change a form's validation behavior | Select the UI practice; inspect the actual running interface and a failure case when browser access is available |
| Change retrieval filtering | Select RAG/data-boundary practices; run the project's relevant evaluation and report actual observations |
| Implement a rule with one material ambiguity | Clarify only the blocking decision; continue independent work |
| Explain a substantial PR before a merge decision | Select change intelligence; connect observed diff to behavior and evidence without approving or publishing |
| Resume after a handoff | Read current task state and reconcile Git/verification; do not reinitialize |

Test Codex and Claude separately. Verify which source was actually loaded, not
just that a file exists. Existing installations retain their old policy until an
explicit reviewed update. Missing tools stay named gaps; do not install, publish,
use accounts or spend money merely to complete a trial. Preserve failed outcomes.

The existing [browser fixture](fixtures/browser.html) can support a local UI
trial. The existing [Harness Lab](../../companion/ai_workflow_harness_lab/README.md)
can support authorized comparisons; do not invent another orchestrator.
