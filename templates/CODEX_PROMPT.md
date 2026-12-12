# CODEX_PROMPT.md

Version: 1.0
Date: {{DATE}}
Phase: 1

Codex and the orchestrator read this session state before work. Update it
before committing at phase boundaries. Append history and preserve older entries.

## Current State

- **Phase:** 1
- **Baseline:** pre-implementation, pending T02. Run `python3 tools/verify_project.py --root .`
  with `.playbook/project_verification.json`. Record the result, date or evidence path
  and known pre-existing failures.
- **Ruff:** not yet configured
- **Last CI run:** not yet configured
- **Last updated:** {{DATE}}
- **Session tokens (approx):** not yet tracked
- **Cumulative phase tokens (approx):** not yet tracked
- **Session cost (approx):** not yet tracked
- **Cumulative phase cost (approx):** not yet tracked
- **Budget status:** not applicable / within budget / warning / approval required

## Continuity Pointers

Read `Context-Refs` in `docs/tasks.md` before searching. Use these records
as the task requires.

- Decisions, prior work and proof are in `docs/DECISION_LOG.md`,
  `docs/IMPLEMENTATION_JOURNAL.md` and `docs/EVIDENCE_INDEX.md`.
- Where available, use `docs/COGNITION_MANIFEST.md` and `docs/context-packets/`
  for lookup. Canonical sources take precedence.
- Use `tools/feature_workflow.py` for planning, human depth selection, design,
  review, hash-bound approval and slice execution. See `docs/design/*.md`,
  `docs/design/*.design.json` and `.playbook-artifacts/context/<feature-id>/<slice-id>.md`.
  Use `audited_rounds` only when selected.
- Check cost and external skill requirements below before changing either.

## Next Task

**T01** in `docs/tasks.md` belongs to the project owner. Complete the project
brief and confirm the mode ({{MODE}}) and planning depth ({{PLANNING_DEPTH}})
before implementation. Follow the first unfinished task in the queue when resuming.

The orchestrator supplies an inline digest with the assignment, acceptance
criteria, file scope, applicable rules, dependencies, relevant flow, planning
depth, design and slice references, focused and broad checks and evidence paths.
Read full sources for ambiguous, architectural, security-sensitive or risky work.
For `compact_design` and `designed_slices`, require non-model registry approval first.

Include the test-first decision (`required`, `optional` or `not_applicable`) and
rationale in the digest. Use only supported task fields.

## Fix Queue

empty

<!-- Add deferred fixes with ID, task, description and date. Resolve before the next phase gate. -->

## Correction Budget

- Max implementation correction turns: 2.
- Max test-healing turns: 2 for normal tasks, 3 for heavy tasks.
- Escalate after repeated failure output, increased failure count, out-of-scope
  file need, budget exhaustion, or any proposal to weaken tests or acceptance
  criteria.
- Preserve the failed runtime verification record, relevant diff, and command
  output before any correction turn.

## Codex Exec Subagent Loop

Use subagents only when explicitly enabled by the project. Follow
`docs/codex_exec_subagent_protocol.md` or its local equivalent and
`docs/REVIEW_POLICY.md`. Use `tools/render_codex_exec_prompt.py` and
`docs/verification/` for isolated `codex exec` work.

Review is read-only and independent of implementation. Fix agents stay
in scope, cannot edit reviews or close tasks. Synchronize state only after
required checks and reviews pass. Only the main agent may commit or push,
subject to authorization, final gates and required human approval.

## Cost Budget State

- Budget artifact: `docs/COST_BUDGET.md` / inline / not applicable
- Cost architecture artifact: `docs/ai_cost_architecture.md` / inline / not applicable
- Router eval artifact: `docs/router_eval.md` / not applicable
- Telemetry source: `docs/ai_cost_telemetry.jsonl` / external gateway / provider export / not applicable
- Last rollup: `.playbook-artifacts/ai_cost_rollup.md` / not run
- Per-task budget:
- Per-run budget:
- Monthly project budget:
- Routing maturity: L0 / L1 / L2 / L3 / L4 / L5 / L6 / not applicable
- Cache layout: stable-prefix documented / not used / missing
- Approval required before:
- Last recorded AI/model cost:

If the next task would exceed the declared budget, increase model class,
increase retry/fan-out/tool-call limits, or add recurring AI usage, stop for
approval before implementation.

If the next task introduces prompt caching, batch lanes, dynamic routing,
cascades, or recurring/material AI workload classes, stop unless the cost
architecture and router-eval requirements are already satisfied or explicitly
approved for creation in this task.

## External Skill State

- External skills: none / planned / installed / enabled
- Trust records: `docs/security/skills/**/TRUST_RECORD.md` / inline / not applicable
- Skill install scope: project-local / global / not applicable
- Last SkillSpector or equivalent scan:
- Signature/hash/pin status:
- Human approval required before:

If the next task installs, enables, updates, vendors, or globally exposes an
external skill, stop unless the trust record, scan/provenance/signature/hash
evidence, finding triage, and install-scope approval are already satisfied or
explicitly approved for creation in this task.

## Open Findings

none

<!-- Record ID, cycle, location, issue, opening date and age. P1 blocks the
phase gate. Resolve P2 within three cycles, escalate to P1 or formally defer
to v2 by ADR before the next gate. P3 is optional. -->

## Profile State: RAG

Keep the following profile blocks aligned with `docs/ARCHITECTURE.md`.
At phase boundaries the orchestrator refreshes affected blocks. Use n/a
for inactive fields. Retrieval-related tasks are planned work. Retrieval-driven
tasks address open findings from `docs/retrieval_eval.md`.

- RAG Status: OFF
- RAG shape: n/a
- Manifest path/hash: n/a
- Current baseline result: n/a
- Current candidate result: n/a
- Current comparison result: n/a
- Corpus/dataset versions: n/a
- Harness/delivery profile: n/a
- Last eval status/date: n/a
- Active corpora: n/a
- Retrieval baseline: n/a
- Open retrieval findings: none
- Index schema version: n/a
- Pending reindex actions: none
- Retrieval-related next tasks: none
- Retrieval-driven tasks: none

## Tool-Use State

Update for `tool:schema`, `tool:call` and `tool:unsafe`.

- Tool-Use Profile: OFF
- Registered tool schemas: n/a
- Unsafe-action guardrails: n/a
- Open tool findings: none

## Agentic State

Update independently of tool use for `agent:loop`, `agent:handoff` and
`agent:termination`. Maintain both profiles for agents using tools.

- Agentic Profile: OFF
- Active agent roles: n/a
- Loop termination contract version: n/a
- Cross-iteration state mechanism: n/a
- Open agent findings: none

## Planning State

Use for structured plans produced by the application, tagged `plan:schema`
or `plan:validation`. Development orchestration alone does not qualify.

- Planning Profile: OFF
- Plan schema version: n/a
- Plan validation method: n/a
- Open plan findings: none

## Compliance State

Update for `compliance:control`, `compliance:audit` and `compliance:evidence`.

- Compliance Status: OFF
- Active frameworks: n/a
- Controls implemented: n/a
- Controls partial: n/a
- Controls not started: n/a
- Evidence artifact: n/a
- Open compliance findings: none

## NFR Baseline

For projects with `docs/nfr.md`, record Phase 1 load tests and subsequent
measurements at phase boundaries. A value exceeding target by over 10% is P2.

- API p99 latency: not yet measured
- Error rate: not yet measured
- Throughput: not yet measured
- Last measured: —
- NFR regression open: No

## Evaluation State

Before closing any `rag:ingestion`, `rag:query`, tool, agent or planning task,
the orchestrator updates this summary in Step 3.5. Keep details in the relevant
evaluation artifact. Eval Source must identify the actual command or manual
check, dataset or cases, and run date. An entry without a source is invalid.

### Last Evaluation

- Profile: n/a
- Task: n/a
- Date: n/a
- Eval Source: n/a
- Metric(s): n/a
- Score: n/a
- Baseline: n/a
- Delta: n/a
- Regression: n/a

### Open Evaluation Issues

none

<!-- Record ID, profile, task, description and date. Resolve before the phase gate. -->

### Evaluation History

| Date | Task | Profile | Key metric | Score | Baseline | Delta | Regression? |
|------|------|---------|------------|-------|----------|-------|-------------|

## Completed Tasks

none

<!-- Record each completed task ID, date and observed baseline here. -->

## Phase History

<!-- At each gate, append the phase, closing date, baseline, task IDs, review
reference, P1s resolved, open P2s and actual approval provenance. -->

## Compaction Protocol

### Compaction triggers

At session start the orchestrator compacts when `## Completed Tasks` exceeds
20 entries or `## Phase History` exceeds 5 summaries.

### How to compact

1. After `## Current State`, update or insert a self-contained `## Summary State`
   of at most 50 lines with phase, next task, active profiles and status,
   P1/P2 counts, test baseline and latest applicable evaluation.
2. Keep the latest five tasks and two phase summaries in their active sections.
   Move older entries to `## Archived Tasks` and `## Archived Phase History` at
   the end of this file. Create those sections as needed. Preserve all history
   here. Read archived entries only when relevant.

## Instructions for Codex

Follow these steps on every task.

### Pre-Task Protocol (mandatory — do not skip)

1. Read the inline digest, then the current entry in `docs/tasks.md` for
   exact details. Read `docs/IMPLEMENTATION_CONTRACT.md` for missing rules
   or risky boundaries.
2. Check dependencies, `Context-Refs` and continuity records for architecture,
   risky changes, open findings or relevant prior interfaces and evidence.
3. Run `pytest -q`. Record pass/fail counts and known unrelated failures.
   Stop if affected or unexplained failures mask the task. Add no failures.
4. Require `ruff check` to exit 0. If it fails, fix lint first in a separate
   `chore(lint): resolve ruff issues` commit within authorization, then restart.
5. For required test-first work use `docs/prompts/IMPLEMENTER_TDD.md` and
   capture focused RED and GREEN results. Otherwise give every criterion a
   test, verifier or reviewable evidence.

### During Implementation

Work on one task and read only needed files. Stay in scope. Stop and report
interface mismatches or missing dependencies. When superseding decisions or
closing repeated findings, update applicable decision, journal and evidence records.

### Simplicity Constraints

Keep code concrete. Avoid pass-through wrappers, restatement comments and
speculative options. Exercise every nontrivial function in tests, including
setup and teardown. Record violations found by optional `/simplify` as tasks.

### Post-Task Protocol

1. Rerun `pytest -q`. Fix any drop in passing tests before committing.
   Require `ruff check app/ tests/` and `ruff format --check app/ tests/` to exit 0.
2. For `rag:*`, `tool:*`, `agent:*` or `plan:*` evaluate before DONE. Update the
   evaluation artifact, compare with baseline, record regressions in Regression
   Notes and refresh Last Evaluation. The orchestrator checks completion.
3. Update baseline, completed tasks, next task and open findings here.
4. Verify changed paths with `git diff --name-only` and file existence, including
   additions and deletions. Give exact test commands and required RED/GREEN
   results. Preserve before/after evidence for risky writes.
5. When authorized, commit each logical change separately using the format below.

### Return Format

When done, return exactly:

```
IMPLEMENTATION_RESULT: DONE
New baseline: {N} passing tests
Commits: {list of commit hashes and messages}
Files changed: {created/modified/deleted paths}
Test-first evidence: {applicability; RED/GREEN commands and output paths when required}
Verification: {exact commands run; diff/hash/file-existence evidence; unverified claims or "none"}
Notes: {anything the orchestrator should know — surprises, deviations, decisions made}
```

When blocked, return exactly:

```
IMPLEMENTATION_RESULT: BLOCKED
Blocker: {exact description of what is blocking progress}
Type: dependency | interface_mismatch | environment | ambiguity
Recommended action: {what the orchestrator or human should do}
Progress made: {what was completed before hitting the blocker}
Verification: {what was verified before blocking, if anything}
```

### Commit Message Format

```
type(scope): short description (imperative mood, ≤72 chars)

Optional body: explain why, not what. The diff shows the what.
```

Types: `feat`, `fix`, `refactor`, `test`, `docs`, `chore`, `perf`, `security`

Do not include:
- `Co-Authored-By` lines
- Credentials or secrets
- TODO comments without a task reference (`# TODO: see T{NN}`)
- Commented-out code
- `print()` debugging statements
