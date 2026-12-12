# Current scope and evidence

Updated: 2026-12-12. One engineering Playbook for starting or connecting a
project, implementing a change, checking it and handing state to the next session.

## Implemented

The root README, working guide, command reference and mechanism map form one
route. `tools/playbook.py` reuses the initializer, project verifier and task
parser. It now supports:

- New scaffolds and existing-project retrofit, with read-only previews and diffs.
- A default lean start with `AGENTS.md` and `docs/tasks.md`. Design work adds
  the brief and approval artifacts. Existing project rules and checks stay in place.
- Current task, dependency blockers, failed recorded checks, artifact problems
  and concrete next actions in status/handoff.
- Eighteen practice conditions. Basic task and handoff actions are inline.
  Load selected sources on demand or use `init --portable` for both host
  files and the three offline base procedure documents.
- Commit/content provenance, owned-file updates, conflict detection and rollback
  of completed or interrupted local transactions.
- [Maintainability checks](maintainability.md) for Git changes from a known
  base, integrated with slice reviews and available through `verify --base`.
  Optional Python checks compare imports, dependency usage and dead code.
- [Specification tracing](specifications.md) for opted-in projects. Structured
  criteria link rules to exact Python cases. The CLI records declared inputs
  and reports stale or incomplete evidence in a new session. The
  [invoice example](../examples/engineering/README.md) exercises the change
  in behavior with temporary files and real local verification.
- One [engineering CI job](../.github/workflows/playbook-checks.yml) with the
  project verifier, addon tests and offline conversation-index checks. Pull
  requests must [measure additions](../engineering/experiments/README.md)
  against their target. OS matrices and desktop packaging are outside the delivery scope.
- Conversation Index host references ship as templates pending a
  [trust decision](security/skills/playbook-conversation-index/TRUST_RECORD.md).
  The opt-in CLI remains available. Skill discovery checks both host directories.
- A [complete runnable example](../examples/engineering/README.md) and five
  [selection scenarios](../evals/practice_selection/README.md) using Harness Lab.

The non-developer Product route, Native/Desktop onboarding and competing delivery
queues are [retired](../archive/README.md). Forty-four original snapshots are
preserved by hash. Existing downstream contracts remain binding. Retained source
paths and frozen reports are compatibility/evidence surfaces, not active queues.

## Observed source checks

Linux / Python 3.12.3, implementation checked before publication on
`refactor/unified-playbook`, base HEAD
`aac3117ad65b3425e7b3cd39ab70641b9b360703`:

| Check | Observation |
|---|---|
| Canonical `verify_playbook.py` | 26 checks passed, including generated projects, actual failed-command handling, hooks and RAG mechanism checks |
| Its current pytest track | 351 passed, 2 historical probes explicitly deselected; 17 subtests passed |
| Final affected regressions after instruction/permission refinements | 78 passed: CLI/demo, connection/update/recovery, selection scorers, initializer, task parser and test-track policy |
| Current repository checker; archive contracts; whitespace | PASS |
| Native runtime-copy check | PASS: bundled helper bytes match |
| Earlier consolidation checks | Addons: 22 passed and four skill validations; vNext/shared helpers: 50 passed; Native package/review: 24 passed |

Canonical logs are under `.playbook-artifacts/verification/20261108T124127Z/`;
the summary is `.playbook-artifacts/playbook_verification.json`. Local generated
artifacts are not committed or independent acceptance evidence.

The [test tracks](../engineering/SETUP.md#offline-checks) separate current
regressions from two exact historical host/account probes. Portable negative and
sandbox tests remain in the current track. Historical locks and probe assertions
were not changed. The historical track was not rerun in the second pass; the
earlier combined run observed **333 passed, 1 failed, 1 skipped**: frozen-host
identity drift and unavailable pinned Codex identity. Earlier retired Desktop
checks observed **19 passed, 1 error** because `tkinter` is absent. These remain
open historical environment conditions, not a green all-environments verdict.

## Real existing-project trial

The owner supplied `shishki_bot`. The [trial report](../engineering/trials/shishki_bot.md)
records adoption in a separate worktree, the complete existing check set,
rollback/reconnection and a fresh CLI handoff. Main and its uncommitted owner
change were preserved. Application code and contracts were unchanged.

At the original trial revision, four of five configured checks passed; integrity
reported three private server backup paths unavailable locally. Before publication,
the fetched bot main had already repaired those references and added CI/privacy
regressions. The connection was reapplied on that current head, preserving the
upstream work: all five checks pass, including 99 tests. The environment still
contains the diagnostic `greenlet` installation required by the resolved
SQLAlchemy version; this does not prove a fresh install from unchanged dependency
declarations. No check was removed or weakened.

## Paired agent trials

Eight fresh Codex agents ran two [mini-project tasks](../companion/ai_workflow_harness_lab/README.md#real-mini-project-benchmark)
in disposable copies, once per workflow and task in each version. The parent
relayed assignments and completions through a local command adapter.
Independent tests passed on every submitted implementation.

- At `f50a1e1` both workflows scored 0/2. Pytest generated out-of-scope
  bytecode. Both locale solutions also missed an undisclosed exact README line.
- Version 1.1 makes the line explicit and disables bytecode during the run.
  With unchanged scorers both workflows scored 2/2 on fresh trials.
  All four bundles verified. No policy violations or false successes were detected.

Keep the versions separate. This pilot compared ordinary instructions with
test-first instructions. It established no improvement in task success.
Agent time, cost and the effect of the full kit remain unmeasured.

## Evidence limits and remaining work

Automatic practice selection in fresh host sessions, browser evaluations
and independent acceptance of the earlier existing-project trial remain
**NOT_RUN**. That trial covered connection and verification only.

The next empirical work is an authorized concrete engineering change with actual
host traces, independent acceptance where required, and measured defects/time/cost.
For the bot, reconcile the dependency declaration before claiming a clean
installation baseline. Upstream has classified its private backup references;
no missing backups were fabricated.

The owner subsequently authorized commits and publication to the repositories'
primary branches (`master` for Playbook, `main` for the bot). Git history records
the published revisions. This authorization does not change the NOT_RUN evidence
above or authorize production bot execution. The owner-provided untracked
`CLEANUP_PROMPT.md` remains unchanged and is excluded from publication.
