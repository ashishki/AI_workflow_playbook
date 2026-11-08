# Existing-project trial: shishki_bot

Observed 2026-11-08. The owner supplied this repository for a bounded connection,
verification and handoff trial. No application feature was selected or implemented.

## Workspace and preserved boundaries

- Original project: `~/Documents/dev/ai-stack/projects/shishki_bot`, branch `main`.
- Trial: `~/Documents/dev/ai-stack/projects/.playbook-trials/shishki_bot`, branch
  `trial/playbook-connection`, HEAD `4c4f41f97439aaec3e3baddc8b116246d016f498`.
- Original uncommitted `docs/prompts/ORCHESTRATOR.md` was left in the main working
  directory. The trial uses committed HEAD; that unrelated edit was not copied.
- Existing Standard contract, task queue, bot code and test files were preserved.
  No Telegram session, production database, account, model or external skill ran.

The trial adds a managed instruction block, guide, three base procedures,
verification wrapper/configuration, ownership manifest and local transaction
journals. `CLAUDE.md` provides an optional instruction entry; Claude is not a
runtime requirement. Only `task-and-proof` and `handoff` are enabled. RAG and
browser procedures are unrelated to this connection task.

## Baseline and verification

The original project had no local virtual environment. A disposable `.venv` in
the trial worktree was populated from its existing `requirements-dev.txt`.
Resolved versions include Python 3.12.3, pytest 8.4.2, Ruff 0.17.4 and SQLAlchemy
2.1.8. Test subprocesses received a minimal environment without bot credentials.
Existing tests use synthetic data, fake senders and in-memory/temporary SQLite.

All five commands from the project README were retained as required checks:

| Command (through the trial Python) | Initial baseline | After connection |
|---|---|---|
| `-m ruff check app tests` | PASS | PASS |
| `-m ruff format --check app tests` | PASS, 33 files | PASS |
| `-m pytest tests -q` | Collection error: missing `greenlet` | PASS, 94 tests after the diagnostic environment repair |
| `tools/integrity_check.py --root .` | FAIL: three missing server backup paths | Same FAIL |
| `tools/skill_security_gate.py --root . --discover-agent-skills --require-scanner` | PASS, zero external skills | PASS, zero external skills |

The diagnostic repair installed the already-used SQLAlchemy asyncio extra in
the trial environment, resolving `greenlet` 3.5.6. Dependency declarations in the
bot were not changed. A clean install from those declarations therefore still
needs reconciliation; this is not a clean-baseline claim.

The three missing files were historical database backup references in
`docs/EVIDENCE_INDEX.md` on a private server, dated June 24, 28 and 30. Private
runtime paths are not published here. Their absence on this workstation was
observed before adoption.
No backup contents were read, fabricated, moved or removed. The verifier returns
exit **1** with one required failure, and the fresh snapshot retains that failure.

## Connection, rollback and continuity

The retrofit preview showed the detected stack, explicit commands, owned paths
and instruction diffs before applying. Automatic command detection suggested
pytest only; it did not replace the project's full check set.

After verification the connection transaction was rolled back. `git diff
--exit-code` then confirmed that every tracked file matched committed HEAD,
including the original AGENTS content. Reconnection succeeded. The current
connection records the Playbook commit plus actual content hash, and its update
preview is checked for idempotency. Journals are local and ignored by Git.

Separate CLI processes read the current branch and task state and create the
handoff. They identify **28 recorded completed tasks**, preserve the failed check
and report no managed drift or interrupted transaction. Existing AGENTS/README
summaries mention older task/test counts; the task ledger and current check
records take precedence. No fresh model session or independent review is claimed.

## Evidence and next work

Local source-side evidence is under
`.playbook-artifacts/adoption/shishki_bot/`: baseline command results and resolved
dependencies, connection/rollback plans and results, after-verification record,
and fresh status. The target's `.playbook-artifacts/` contains command logs and
`handoff.md`. These are local observations, not published or frozen evidence.

The trial demonstrates preserving a real project's boundaries, executing all
declared checks, reporting an existing failure, reversing the connection and
resuming from current state. It does not establish improved feature delivery or
production readiness. The next bot work is to reconcile the dependency declaration
and distinguish server-only historical evidence from portable validation under
the project's normal review policy. No application changes or production rollout
were made during the trial.

## Pre-publication reconciliation

The owner then authorized committing and pushing the prepared work. A fresh fetch
found that the bot's main history had been rewritten and advanced to `798bb0e`,
with repaired public evidence references and additional CI/privacy tests. The
connection was reapplied in a new worktree based on that head, preserving those
changes. The old trial history is not part of the published branch.

All five unchanged verification commands pass on this updated tree, including
**99 tests**, using the trial environment with its diagnostic `greenlet`
installation. The earlier backup-reference failure is resolved by upstream;
the dependency declaration remains a separate installation concern. No business
logic, dependency declarations, test expectations or private operating evidence
were changed by the connection. Source-side publication check logs are under
`.playbook-artifacts/adoption/shishki_bot/publication/`.
