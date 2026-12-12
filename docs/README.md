# Documentation map

Start with the [Playbook README](../README.md) and [working guide](../engineering/README.md).
Use this index when a task needs more detail; there is no requirement to read
the whole library.

| Need | Reference | Implementation |
|---|---|---|
| Initialize, resume, verify, hand off | [Working guide](../engineering/README.md) | [CLI](../tools/playbook.py) |
| Verify requirements for a new or existing project | [Specification guide](specifications.md) | [CLI example](../examples/engineering/README.md) |
| Select practices automatically | [Conditions and integration](../engineering/INTEGRATIONS.md) | [Canonical practice map](../shared/practices.json) |
| Understand commands and outputs | [Tools](../tools/README.md) | [Mechanism map](../shared/README.md) |
| Plan a change across components | [Planning and review](../tools/README.md#design-and-review) | [Feature Workflow](../tools/feature_workflow.py) |
| Run independent review | [Role execution](codex_role_execution_harness.md) | [Role Runner](../tools/run_codex_role.py) |
| Apply an existing formal contract | [Manual](../PLAYBOOK.md), [control settings](adoption_modes.md) | [Validator](../tools/playbook_validate.py) |
| Verify AI/RAG behavior | [RAG fixture walkthrough](../examples/rag_eval/minimal/README.md) | [RAG tools](../tools/README.md#specialized-tools) |
| Track command evidence and cost | [Receipts](entropy_core_proof_layer_protocol.md), [cost](cost_telemetry_protocol.md) | [Specialized tools](../tools/README.md#specialized-tools) |
| Bound context and check references | [Cognition](cognition/README.md) | [Integrity checker](../tools/integrity_check.py) |
| Use optional agent integrations | [Integration guide](../engineering/INTEGRATIONS.md) | [Addon builder](../engineering/addons/bundle.py) |
| Maintain or test this repository | [Setup](../engineering/SETUP.md), [status](STATUS.md) | [Repository checker](../tools/check_repository.py) |
| Research a method | [Experiment protocol](../engineering/experiments/README.md) | [Harness Lab](../companion/ai_workflow_harness_lab/README.md) |

[Legal Status](LEGAL_STATUS.md) · [Retired routes and historical evidence](../archive/README.md).
Old plan/handoff filenames are compatibility links or historical records, not
additional active queues.

## Library by purpose

| Material | Read it when |
|---|---|
| [Prompts](../prompts/) and [audit prompts](../prompts/audit/AUDIT_INDEX.md) | A chosen implementation/review role needs its contract |
| [Templates](../templates/) and [schemas](../schemas/) | Creating or validating a project artifact; the initializer selects the default set |
| [Testing](testing/) and [evaluation](evaluation/) | Designing stronger acceptance or a measured method experiment |
| [RAG](rag/) and [examples](../examples/rag_eval/minimal/README.md) | Changing retrieval or answer quality |
| [Cost references](cost/) | Choosing model budgets, latency and routing controls |
| [Cognition](cognition/README.md) | Preparing bounded context or checking continuity |
| [Agent harness](agent_harness/) and [autonomous workflows](autonomous_workflows/) | Adding tool permissions, triggers, monitoring or recovery |
| [Domain packs](../domain_packs/) | The project's domain actually requires those additional controls |
| [Research and tool references](../reference/) | A concrete decision needs outside context; check freshness before relying on it |
| [Historical task ledger](tasks.md), [reports](../reports/README.md), [archive](../archive/README.md) | Investigating provenance, not selecting today's task |

The automatic selection map is bounded: relevant high-use practices have local
procedures in new projects. The rest is a reference library, not a mandatory
reading list or a promise to activate every mechanism.
