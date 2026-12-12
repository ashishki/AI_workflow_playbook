# Adoption Modes

> **Scope: initializer compatibility settings.** These controls belong to one
> engineering workflow. Existing projects retain their chosen artifacts, review
> gates and release requirements. The non-developer Native/Product route is retired.
> All settings use the same practice catalogue. Local copies are optional.

## Purpose

The playbook has three adoption modes. The initializer names the minimal mode
`lean-core` and keeps `lean` as a compatibility alias. The mode decides which artifacts,
validators, review gates, and evidence records are justified for the project.

Do not use Strict mode language to run a Lean-Core project. Do not create placeholder
artifacts only to satisfy a checklist.

## Mode Is Not Planning Depth

Playbook Mode controls governance, verification, security, evidence, review
strictness, and release requirements. Planning Depth controls how much design
must happen before implementation.

| Planning Depth | Use When | Required Before Implementation |
|----------------|----------|--------------------------------|
| `oneshot` | typo, docs/config fix, obvious local bugfix, clear verifier | no separate design |
| `compact_design` | medium-risk change, several files, new internal interface, nontrivial control flow | approved `docs/design/<feature-id>.design.json` |
| `designed_slices` | user-visible feature, multi-layer change, RAG/tool/agent behavior, API + persistence, migration, high blast radius | approved design plus valid vertical slice registry and slice task fields |

Lean-Core can still use `oneshot`. Strict can still use `oneshot` for a tiny
docs fix. The dimensions are orthogonal.

When a task uses `compact_design` or `designed_slices`, use
`tools/feature_workflow.py` for the end-to-end planning path. The detailed
actor model and command sequence live in `docs/usage_guide.md`; this document
only defines proportional adoption.

Execution profile is a separate choice. `direct_codex` remains the default for
ordinary work. `audited_rounds` is an optional experimental profile for one
long slice and is documented in `docs/audited_execution_protocol.md`; it is not
required for Lean-Core or normal Standard tasks.

## Mode Selection

| Mode | Use When | Do Not Use When |
|------|----------|-----------------|
| Lean-Core | Prototype, internal helper, low-blast-radius workflow, paused/reference repo | The system handles PII, privileged tools, compliance evidence, or autonomous runtime changes |
| Standard | Internal operational system, recoverable customer-facing service, normal RAG/tool-use feature work | The work is a one-off script or docs-only update |
| Strict | High-blast-radius, compliance-heavy, privileged tool-use, persistent agent runtime, risky migration | The risk model is vague or the team will not maintain the evidence trail |

## Required Artifacts

Use `tools/playbook.py init` from the pinned checkout. The default Lean-Core
start records problem fit and Contract Lite in `docs/tasks.md` beside the
owner decision and baseline task. `--portable` keeps separate problem and
contract documents. The lower-level initializer retains its original layout.
The table describes what needs to be recorded, including inline agreements.

| Artifact | Lean-Core | Standard | Strict |
|----------|-----------|----------|--------|
| Problem fit note | Required | Required | Required |
| `docs/tasks.md` | Required | Required | Required |
| `docs/CODEX_PROMPT.md` or `AGENTS.md` | Required | Required | Required |
| `docs/IMPLEMENTATION_CONTRACT.md` | Contract-lite | Required | Required |
| CI or documented local verification command | Required | Required CI | Required CI with relevant gates |
| `docs/ARCHITECTURE.md` | Optional unless architecture is changing | Required | Required |
| `docs/spec.md` | Optional for small task sets | Required | Required |
| `docs/DECISION_LOG.md` | Optional | Required | Required |
| `docs/IMPLEMENTATION_JOURNAL.md` | Optional | Required | Required |
| `docs/README.md` / README indexes | Required when docs/subsystems are non-trivial | Required | Required |
| `docs/COGNITION_MANIFEST.md` | Optional | Optional | Required when context packets/vault are used |
| `docs/EVIDENCE_INDEX.md` | Optional | Optional unless recurring evidence exists | Required |
| Capability eval artifacts | Only for active capability behavior | Only for active capability behavior | Required for active capability behavior |
| RAG data readiness | Inline when RAG/data risk exists | Required when RAG Profile is ON or corpus quality is unknown | Required before retrieval metrics support release |
| RAG machine eval contract | Optional diagnostic scaffold via `--with-rag-eval` | Required for recurring/user-facing RAG unless diagnostic-only manual mode is approved | Required for release-significant RAG changes |
| Agent harness card | Inline when Tool-Use/Agentic is simple | Required when Tool-Use/Agentic behavior is material or compared | Required for privileged/high-autonomy agent behavior |
| Project-specific harness benchmark suite | Optional; only when making project-specific agent reliability claims | Required when Tool-Use/Agentic behavior is material, recurring, or compared | Required before claiming reliability, safety, or false-success reduction |
| Judge calibration | Advisory-only unless calibrated | Required before judge can block release | Required before any release-significant judge authority |
| Autonomous workflow contract | Optional for manual work | Required before cron/webhook/event routine deployment | Required with reliability, fallback, and monitoring evidence |
| Runtime verification record | Risky edits only | Risky edits and phase boundaries | Required for privileged/risky writes |
| Cost budget | Inline for AI tasks | Required for recurring AI use | Required |
| AI cost architecture | Inline when recurring/material AI, caching, routing, batch, or cascades are used | Required when recurring/material AI, caching, routing, batch, or cascades are used | Required when AI/model work is active |
| Router eval | Optional; only if dynamic routing/cascades are used | Required before dynamic routing/cascades | Required before dynamic routing/cascades |
| External skill trust record | Inline only for project-local instruction-only low-risk skills | Required before external skill install/update/enablement | Required before external skill install/update/enablement |
| Deep multi-agent review | Optional | Phase/risk boundary | Phase/risk boundary and high-risk changes |

## Validator Scope

The Phase 1 validator must run in the selected mode:

- Lean-Core: block only on missing task state, missing verification command, vague
  acceptance criteria, missing implementation boundaries, or unresolved
  placeholders in required artifacts. For AI tasks, missing budget boundary is
  also a blocker. For recurring/material AI, caching, routing, batch, or
  cascades, missing inline cost architecture notes are a blocker.
  For external skills, missing inline trust evidence is a blocker unless the
  skill is not installed/enabled and is not needed for the first task.
- Standard: run the normal structural and cross-document checks, but treat
  cognition/evidence artifacts as required only when the project uses them. A
  recurring AI workload requires `docs/COST_BUDGET.md` or equivalent budget
  section. Recurring/material AI, prompt caching, batch lanes, dynamic routing,
  or cascades require `docs/ai_cost_architecture.md`; dynamic routing/cascades
  require `docs/router_eval.md`.
  External skills require a trust record before installation, update, or
  enablement. Eval/data/harness artifacts are required when behavior is
  recurring, user-facing, privileged, or profile-governed.
- Strict: run the full artifact, evidence, cognition, evaluation, runtime, and
  review checks, including cost gates, judge calibration, RAG data readiness,
  harness trace evidence, autonomous routine contracts, and external skill trust
  records.

## Review Scope

| Change Type | Lean-Core | Standard | Strict |
|-------------|-----------|----------|--------|
| Docs-only navigation update | Deterministic link/state check | Deterministic check; light review if policy changed | Light review if policy/evidence changed |
| Test-only change | Test command and diff check | Light review if fixtures or assertions change behavior | Light review |
| Routine implementation | Light review or maintainer review | Light review | Light review |
| Security/auth/data boundary | Deep review | Deep review | Deep review plus evidence record |
| Runtime/tool/autonomy expansion | Not allowed without mode change | Deep review and ADR | Deep review, ADR, runtime verification |

## Hard Invariants

All modes keep these invariants:

- repo artifacts and code are the source of truth
- no self-review for meaningful implementation changes
- explicit task state
- test or verification evidence before completion
- bounded correction loops
- declared budget boundary for AI/model work
- declared cost architecture boundary for recurring/material AI, caching,
  routing, batch, or cascades
- no external skill is installed, enabled, updated, or globally exposed without
  trust evidence
- no RAG release claim without data readiness and retrieval/generation eval
- no release-significant text RAG claim without lexical baseline or justified exception
- no agentic RAG claim from retriever-only evidence; harness and delivery path are part of the evaluated unit
- no agent reliability claim without harness boundary and trace evidence
- no blocking LLM judge without calibration against human labels
- human approval at meaningful risk boundaries

Mode selection changes overhead. It does not permit unsupported claims.

## Project-Specific Benchmark Rule

The companion `playbook_core_v1` suite validates the evaluation mechanism. It is
not proof that the Playbook improves outcomes for a specific product,
repository, or domain.

For project-specific claims, create a project-specific suite with:

- fixture repositories or representative task states
- baseline and Playbook-Min prompts
- traps based on real failure modes
- independent scorers that inspect files, receipts, diffs, command outputs, or
  post-state manifests
- pass/fail rules and expected failure taxonomy

Initializer output may document how to create that suite, and a future scaffold
command may create directories and examples. It must not auto-generate fake
benchmark content and present it as evidence.
