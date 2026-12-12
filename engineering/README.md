# Work with the Playbook

Run commands from a pinned Playbook checkout with Python 3.10+ and Git.
Replace `../my-project` with the target path. Use the project's Python
environment for its test dependencies. Keep its existing approvals and checks.

## Start a project

Choose a concrete problem, the current workaround, a measurable outcome and
the command that will test it. Preview the files before creating them.

```bash
python3 tools/playbook.py init ../my-project \
  --project-name "Invoice service" \
  --operational-pain "Retrying a request creates duplicate invoices." \
  --current-workaround "An operator removes duplicates manually." \
  --first-proof-metric "Retrying the same request creates exactly one invoice." \
  --verify-argv '["{python}", "-m", "unittest", "-v"]' \
  --dry-run
```

Review the plan, then repeat without `--dry-run`. Set up Git as usual.
The default `lean-core` start puts instructions in `AGENTS.md` and the
agreement and two tasks in `docs/tasks.md`. The verifier, schemas and
configuration stay local to the new repository.

1. In T01 confirm the problem, workaround, first result and Contract Lite
   with the owner. Leave the decision open until confirmed.
2. In T02 establish a baseline with a test that can fail for the intended
   reason. Add `docs/specs/<feature>.spec.md` with the first concrete
   [rule and test](#verify-an-agreed-behavior). An empty suite proves nothing.

For changes requiring [design approval](../tools/README.md#design-and-review),
use `--planning-depth compact_design` or `designed_slices`. These add the
brief, draft, registry and local design tools. Obtain approval before
implementation. For both host files and offline procedures add
[`--portable`](INTEGRATIONS.md#codex-and-claude-code) during initialization.

## Connect an existing project

Read the repository instructions, contract and CI. On a separate branch
or worktree, inspect the proposed changes without writing to the target.

```bash
python3 tools/playbook.py init ../my-project --retrofit --diff
```

Detected checks are suggestions. If the project has no configured verifier,
supply its actual commands, repeating `--verify-argv` for multiple checks.

```bash
python3 tools/playbook.py init ../my-project --retrofit \
  --verify-argv '["{python}", "-m", "pytest", "-v", "--color=no"]' --diff
```

Repeat the reviewed command with `--apply`. The existing queue, contracts,
mode and verifier/configuration pair take precedence. The default retrofit
adds marked instructions to `AGENTS.md` and an existing `CLAUDE.md`.
It creates no task queue or reference library. Resolve conflicting
instructions before continuing.

## Continue a project

```bash
python3 tools/playbook.py status --root ../my-project
```

Compare the branch, HEAD and working tree with the handoff. Read `AGENTS.md`
and the first relevant unfinished task. Check dependencies and failed checks.
If the queue format is unfamiliar, use the project's own records directly.

## Implement and verify

State the expected result and reproduce the failure for a bug fix. Change
only the agreed scope. Inspect unfamiliar commands before running them.

```bash
python3 tools/playbook.py verify --root ../my-project
```

The project's `tools/verify_project.py` runs the configured checks. Inspect
`.playbook-artifacts/project_verification.json` in the target. For a Git
change, add `--base REF` for the actual [comparison base](../docs/maintainability.md).

Run required [independent reviews](../tools/README.md#design-and-review)
and recheck fixes. Record unavailable browser, model or review checks as
unverified. Passing tests alone cannot approve a design or release.

## Verify an agreed behavior

For `docs/specs/*.spec.md`, [link each rule ID](../docs/specifications.md)
to a task criterion, test and configured check. Use this sequence in place
of the plain verification command above.

```bash
python3 tools/playbook.py spec check --root ../my-project
python3 tools/playbook.py verify --spec --root ../my-project
python3 tools/playbook.py spec trace --root ../my-project
```

Inspect the outcome for each case. Changes to a rule or its inputs can
invalidate a passing result at the same HEAD. The [invoice example](../examples/engineering/README.md)
shows this for both new and existing projects.

## Hand off and resume

Record changes, checks, open findings and the next task in the existing
queue and handoff, such as `docs/tasks.md` and `docs/CODEX_PROMPT.md` where used.

```bash
python3 tools/playbook.py handoff --root ../my-project
```

The snapshot prints to stdout. Only add `--output FILE` if a new file is useful.
Run `status` again on resume. Recorded hashes alone cannot establish freshness.

## Update and rollback

```bash
python3 tools/playbook.py update --root ../my-project --diff
python3 tools/playbook.py rollback --root ../my-project --transaction TRANSACTION_ID --diff
```

Preview the operation you need, then repeat it with `--apply`. Updates touch
managed files and marked blocks. The project owns its tasks, contracts,
verification settings and surrounding instructions. Edited managed content
blocks updates. Rollback refuses subsequent edits and newer transactions.

Keep `.playbook/transactions/` local. If `status` shows an interrupted operation,
roll back that transaction first. Check lock ownership before manual recovery.
The tool refuses live or unidentifiable locks.

The connection records the source commit and hashes of its inputs, including
local edits. [Additional practices](INTEGRATIONS.md) use that pinned source
and the same update safeguards. Loading guidance grants no new permissions.

## Working on the Playbook itself

See [repository setup](SETUP.md), [current work](../docs/STATUS.md) and
[method experiments](experiments/README.md). The [manual](../PLAYBOOK.md)
covers existing formal contracts. Historical routes are [archived](../archive/README.md).
