# Playbook tools

Use the [working guide](../engineering/README.md) for the daily loop. Run source
commands from the Playbook checkout, pointing `--root` at the target project.
The common entrypoint requires only Python's standard library. Project tests
and optional tools have their own prerequisites.

## Everyday commands

| Command | Behavior | Output |
|---|---|---|
| `python3 tools/playbook.py init TARGET ...` | Calls the existing initializer; default `lean-core`; add `--dry-run --diff` to inspect | Scaffold, verifier, source pin and managed-file manifest |
| `python3 tools/playbook.py init TARGET --retrofit` | Inspects an existing project; add `--apply` to connect | Preserved owner files, marked routing blocks and base procedures |
| `python3 tools/playbook.py practices` | Shows task conditions and canonical procedures | Agent selects applicable practices; no commands executed |
| `python3 tools/playbook.py practices --root TARGET --enable ID` | Plans an optional procedure load; `--apply` loads from the pinned source | Updated guide/library, hashes and transaction ID |
| `python3 tools/playbook.py update --root TARGET` | Plans an update of owned reusable files; add `--apply` | Conflicts stop; surrounding owner instructions and project state survive |
| `python3 tools/playbook.py rollback --root TARGET --transaction ID` | Plans restoration of recorded before/after images; add `--apply` | Recoverable reversal, refusing subsequent edits |
| `python3 tools/playbook.py status --root TARGET` | Reads Git, connection, tasks, dependencies and check records | Next actions; `--json` emits structured metadata |
| `python3 tools/playbook.py verify --root TARGET` | Executes TARGET's existing verifier and declared checks | Original exit code and `.playbook-artifacts/project_verification.json` |
| `python3 tools/playbook.py spec check --root TARGET` | [Check requirement links](../docs/specifications.md) without execution | Invalid or missing task, check, file and test references |
| `python3 tools/playbook.py spec trace --root TARGET --json` | Inspect individual test observations | Requirement, task, slice, test and evidence state |
| `python3 tools/playbook.py maintainability --root TARGET --base REF` | Check new issues across commits and working changes | JSON findings and review status |
| `python3 tools/playbook.py handoff --root TARGET` | Prints the same factual snapshot for the next session | Markdown to stdout; `--output FILE` creates a new file exclusively |

Use the [initialization example](../engineering/README.md#start-a-project) with
real project requirements. `init --help` forwards all existing initializer options.
New scaffolds require real problem/metric/checks. Retrofit reads the project's
existing conventions; it never creates a substitute task queue or contract.
Missing checks remain unconfigured. Detected commands are suggestions only.
The managed entrypoint rejects `--force`. Preview/apply return structured JSON;
`--diff` includes unified diffs, otherwise review entries contain content hashes.
See [connection and rollback](../engineering/README.md#update-and-rollback).

`status` and `handoff` report verification as `NOT_RUN` or
`RECORDED_UNVALIDATED`. They check recorded artifact hashes, report failures and
flag a different HEAD. A matching commit/hash does not establish current
working-tree correctness or release readiness. Task completion is read from
existing records, not independently accepted. Update that state before handing off.
A missing verifier fails explicitly; it never falls back to a success stub.

In the Playbook checkout itself, `status` and `handoff` point to
`docs/STATUS.md` and the local `.playbook-artifacts/playbook_verification.json`.
The historical task ledger cannot supply a next task here. For a target,
pass `--root TARGET` to read its own queue and verification.

The underlying `init_playbook_project.py` retains its old default and options
for existing automation. Use the managed front door for new connections and
updates; raw initializer output has no update-ownership manifest. Its settings
are compatibility controls, not editions.
`--install-claude-hooks` explicitly merges hooks and runs their smoke check;
without it, hooks are not claimed as active enforcement. `--external-skill NAME`
creates a trust-record stub, not approval or installation.

## Design and review

For changes that need a design, declare `--planning-depth` during initialization
or use the existing Feature Workflow in the target project. `oneshot`,
`compact_design` and `designed_slices` express task depth. The project's contract
decides when a design or independent review is required.

### Plan a feature

```bash
python3 tools/feature_workflow.py --root . plan --task T14
python3 tools/feature_workflow.py --root . select-plan --task T14
python3 tools/feature_workflow.py --root . draft --task T14 --feature-id F01
python3 tools/feature_workflow.py --root . review --task T14 --feature-id F01 --role auto
python3 tools/feature_workflow.py --root . approve --feature-id F01
```

For the four Feature Workflow reviewer roles (`product_design_review`,
`program_design_review`, `slice_review`, `maintainability_review`), execute the
`suggested_command` written by `feature_workflow review`: it uses
`tools/run_codex_role.py run` as the governed default. Supply the model and
reasoning effort required by the target repository's review policy; do not
silently fall back to a hand-written direct `codex exec` when the runner fails.

Feature Design uses paired artifacts: `docs/design/F01.md` for human design and
`docs/design/F01.design.json` for deterministic metadata, approval provenance,
and slice registry. Approval is hash-bound and interactive; the tools never
self-approve a design.

### Work through a slice

```bash
python3 tools/feature_workflow.py --root . next --feature-id F01
python3 tools/feature_workflow.py --root . start --task T14 --feature-id F01 --slice-id F01-S1
python3 tools/feature_workflow.py --root . context --task T14 --feature-id F01 --slice-id F01-S1
python3 tools/feature_workflow.py --root . check --task T14 --feature-id F01 --slice-id F01-S1
python3 tools/feature_workflow.py --root . accept-slice --task T14 --feature-id F01 --slice-id F01-S1
```

The slice packet is written under `.playbook-artifacts/context/` and includes
only the approved feature design, current slice, relevant brief/architecture
refs, allowed/forbidden files, verification commands, and manifest-selected
contract excerpts.

Use `--execution-profile audited_rounds` only for a long slice that needs
bounded Manage -> Execute -> Audit rounds. The default remains `direct_codex`;
the protocol is in `docs/audited_execution_protocol.md`.

## Specialized tools

Use only the mechanisms relevant to the task. Commands in this section operate
on the selected working directory; supply paths for the target project.

### Maintainability signals

```bash
python3 tools/check_maintainability.py --root . --task T01
```

The task-only form checks local edits against HEAD. Pass `--base REF` for a
branch. [Maintainability checks](../docs/maintainability.md) cover scope,
budgets, suppressions, lost test coverage signals, verification changes and optional
Python import cycles, deptry and Vulture. Use `playbook.py verify --base REF`
to keep the project checks and write a separate maintainability report.

### Build a Manifest

```bash
python3 tools/cognition_index.py --root . --output generated/cognition/index.json
```

The manifest scans canonical markdown-oriented project surfaces, classifies artifact kinds, extracts headings and links, and records content hashes.

### Build a Context Packet

```bash
python3 tools/context_packet_builder.py \
  --manifest generated/cognition/index.json \
  --role reviewer \
  --scope "retrieval eval regression" \
  --output docs/context-packets/reviewer-retrieval-regression.md
```

Packets are generated markdown. They cite canonical source files and should stay bounded to the role and scope.

### Check Reference Integrity

```bash
python3 tools/integrity_check.py --root .
```

The checker is read-only. It verifies common playbook references such as
`Context-Refs`, `docs/EVIDENCE_INDEX.md` artifact paths, cognition manifest
paths, and generated context packet citations. Use `--strict-generated` when a
project intentionally commits generated packets and wants missing packet
references to fail CI.

### Roll Up AI Cost Telemetry

```bash
python3 tools/cost_rollup.py \
  --input docs/ai_cost_telemetry.jsonl \
  --output .playbook-artifacts/ai_cost_rollup.md \
  --strict
```

The rollup reads provider-agnostic JSONL entries matching
`schemas/cost_telemetry_entry.schema.json`, then summarizes cost by run, task,
model, and agent role. Use `--max-total-cost`, `--max-run-cost`, and
`--require-file` when `docs/COST_BUDGET.md` declares enforceable thresholds.

### Check External Skill Security

```bash
python3 tools/skill_security_gate.py \
  --root . \
  --discover-agent-skills \
  --require-scanner \
  --sarif
```

The gate discovers skills under `.agents/skills`, `.codex/skills`, `.claude/skills`
and `skills`. It requires `docs/security/skills/{skill-name}/TRUST_RECORD.md`, and
runs `skillspector scan` when skills are present. Repositories with no external
skills pass without requiring SkillSpector.

### Render Codex Exec Subagent Prompts

```bash
python3 tools/render_codex_exec_prompt.py \
  --root . \
  --task T03 \
  --role test_critic \
  --output-path docs/verification/T03_test_critic.md
```

The renderer builds task-scoped prompts for the optional Codex exec subagent
profile. It reads `docs/tasks.md`, `docs/REVIEW_POLICY.md`,
`.playbook/delivery_execution_model.json`, project verification config, review
reports, and copied role prompts. Use it when a main agent dispatches isolated
`codex exec` children for deep review, Test Critic, privacy review, scoped
fixes, or documentation sync. Review roles are read-only; write roles remain
task-scoped and never commit, push, or grant human approval.

### RAG evaluation

Use the [minimal fixture](../examples/rag_eval/minimal/README.md) to validate,
score and compare observations. The implementations are `rag_eval_validate.py`,
`rag_eval_score.py` and `rag_eval_compare.py`; `init --with-rag-eval` copies the
portable tools into a project that needs them. Synthetic fixtures exercise the
mechanism, not production answer quality.

## Repository maintenance

`python3 tools/check_repository.py --root .` checks active links, workflow wiring,
ownership, archive provenance and preserved source contracts. Add `--inventory`
for file ownership. `tools/vnext_check.py` remains a compatible alias;
`--archive` explicitly checks the retired lifecycle/package contracts.

The broader [repository checks](../engineering/SETUP.md) use
`tools/verify_playbook.py`, not the target project's `verify_project.py`.
