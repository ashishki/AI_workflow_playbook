# How the workflow is wired

Canonical implementations stay in their existing source paths. The front door
calls them; it does not implement a second initializer or verifier.

| Workflow point | Canonical implementation | Output / check |
|---|---|---|
| Start | `tools/init_playbook_project.py`, `templates/`, `schemas/` | Target scaffold and declared checks; initializer integration tests |
| Connect / update / rollback | `tools/project_connection.py` through `tools/playbook.py` | Managed blocks, source hash, previews and recovery journals; conflict/interruption regressions |
| Resume | `tools/playbook.py status` plus target task/state files | Git identity and observed metadata; CLI regressions |
| Design a substantial change | `tools/feature_workflow.py` | Design, slice registry and bounded context; workflow/design tests |
| Implement and verify | Generated `tools/verify_project.py`, `tools/playbook_validate.py` | Actual project checks and verification result; failing-command regression |
| Verify rules | `tools/spec_trace.py`, `tools/spec_evidence.py` | Rule, task, test and observed result for both new and existing projects |
| Independent review | `tools/run_codex_role.py`, `tools/codex_role_run_lib.py` | Review artifacts; runner isolation/publication tests |
| Hand off | `tools/playbook.py handoff` and target task state | Non-overwriting snapshot; resume and stale-record tests |
| UI / decision support | `engineering/addons/skills/`, `engineering/addons/bundle.py` | Same skill body packaged for either host; addon tests |
| RAG, receipts and cost | `tools/rag_eval_*.py`, `tools/receipt_run.py`, `tools/cost_rollup.py` | Task-specific evidence; portable fixtures and unit tests |

[practices.json](practices.json) maps task conditions and skip conditions to
existing documentation and skills. `tools/practice_library.py` generates a portable
guide and a base instruction library; AGENTS/CLAUDE connect it to the task loop.
Optional practices load on demand from the pinned source. New addon packages
allow conditional host selection. The [selection suite](../evals/practice_selection/README.md)
uses Harness Lab to check observable outcomes and unnecessary activation.

[workflows.json](workflows.json) records the supported scenarios, their guide,
implementation and verification paths. `python tools/check_repository.py --root .`
checks those connections and active navigation. It checks wiring, not user benefit.

[ownership.json](ownership.json) classifies the full tracked source inventory.
Use `--inventory` with the checker to inspect it. Archive ownership is explicit;
new unknown top-level paths are errors. The old [50-component map](component_map.json)
is historical provenance, not a current catalogue or claim of inspection.

Shared helpers also have retained Native package copies. The existing
`distribution/native/sync_runtime.py --check` enforces byte equality; those
copies are not separate engines or part of the active engineering distribution.
See [retained compatibility](../archive/README.md).

An instruction describes behavior. A test checks a specific condition. A
recorded snapshot describes observed state. None alone proves a working live
integration or a productivity gain.
