# Work with the Playbook

The loop is: **choose a result → implement → verify → review if required → save
state**. Use the same loop for a new project and an existing one. Read the target
repository's instructions first; its contract decides which checks and approvals
apply. A small fix can stay small.

Commands below run from your pinned Playbook checkout. Replace `../my-project`
with your target. The front door uses existing tools; it does not install an agent
or invoke a model. See [command details](../tools/README.md).

## Start a project

First identify the problem, how it is handled today, and an observable result.
Choose the project's actual test command. For a Python project using unittest:

```bash
python3 tools/playbook.py init ../my-project \
  --project-name "Invoice service" \
  --operational-pain "Retrying an invoice request creates duplicate invoices." \
  --current-workaround "An operator finds and removes duplicates manually." \
  --first-proof-metric "Retrying the same request creates exactly one invoice." \
  --verify-argv '["{python}", "-m", "unittest", "discover", "-s", "tests", "-v"]' \
  --dry-run
```

Inspect the planned files, then run the same command without `--dry-run`.
Use your own problem and tests, not these example answers. For a Node project,
the check might be `["npm", "test", "--", "--run"]`; declare multiple
`--verify-argv` arrays when needed. Dependencies belong to the target project.

The initializer also connects a task-conditioned practice guide to new `AGENTS.md`
and `CLAUDE.md` files. Read only the applicable procedures; the local library is
not loaded wholesale. [Selection and existing-project adoption](INTEGRATIONS.md).

The default scaffold starts with two tasks. Review `docs/PROBLEM_FIT.md`
and `docs/CONTRACT_LITE.md` with the owner, then establish a baseline for
the first example. If a design is required, complete the project brief and
obtain the required review before implementation. Keep the owner decision open
until it happens.

For a [specification](../docs/specifications.md), write the first rule in
`docs/specs/`, add a failing test and link both to the task. Use the actual
check ID in `.playbook/project_verification.json`. Check the observed failure,
implement the behavior, run `verify --spec` and read `spec trace`. Try the
[empty-project example](../examples/engineering/README.md#start-from-an-empty-directory)
to see the commands and resulting files.

The connection records
the Playbook commit and a hash of its actual source inputs, including local changes.
The initializer preserves owner files and does not
create a Git repository; use your normal Git setup for a new directory.

The default front-door setting is `lean-core`. Existing initializer settings and
advanced options remain available through `init --help`. Use a deeper design when
the change crosses components, changes persisted data or needs an approved
architecture; see [Feature Workflow](../tools/README.md#design-and-review).

## Connect an existing project

Read its instructions, contract and CI first. Work on a separate branch or
worktree. Preview adoption without changing the target:

```bash
python3 tools/playbook.py init ../my-project --retrofit --diff
```

The preview reports detected stacks and suggested checks. Suggestions never run
and do not replace the full commands declared by the project. Supply those
commands explicitly if the project has no configured Playbook verifier:

```bash
python3 tools/playbook.py init ../my-project --retrofit \
  --verify-argv '["{python}", "-m", "pytest", "tests", "-q"]' --diff
# Repeat the reviewed command with --apply to connect it.
```

Apply preserves existing instructions and adds a marked routing block, a short
guide, the base procedures and a connection manifest. Existing task state,
contracts, governance mode and verification configuration remain authoritative.
An existing verifier/configuration pair is kept, including when additional
commands were supplied. No new task queue or contract is imported during retrofit.
Conflicting guidance or edited managed files require reconciliation.

The commands can be run through the target's Python environment so its test
dependencies are available. Connecting instructions does not install external
skills, enable a model or require Claude Code.

## Continue a project

```bash
python3 tools/playbook.py status --root ../my-project
```

Read the target's `AGENTS.md`, current task and handoff. Compare them with the
actual branch, HEAD and working tree. Choose the first unfinished task within
the user's request. Do not reinitialize an already configured project.

`status` shows the connection/source revision, selected procedures, current task,
unfinished dependencies, failed recorded checks, artifact problems and next actions.
It understands canonical task headings and older `## T01`/checkbox records. If the
format is unknown it asks the reader to use the existing state directly. It never
executes a task or treats a recorded completion as independent acceptance.

Give your coding agent this request, adapted to the task:

> Read this project's instructions and current task. Check the working tree and
> existing verification. Implement the requested change, run the relevant checks,
> handle the reviews required by this project, and record the actual result and
> next step. Preserve unrelated changes and existing permissions.

## Implement and verify

1. State the expected behavior and a useful acceptance check in the current task.
   Record the baseline when relevant; a known failure needs an explanation.
2. Implement a bounded change. Add a regression test for a behavior bug; avoid
   tests that merely repeat the implementation.
3. Run the focused checks, then the configured project verifier:

   ```bash
   python3 tools/playbook.py verify --root ../my-project
   ```

   This runs the **target project's** `tools/verify_project.py`, including its
   declared commands and any existing contract checks. Inspect those commands before running
   an unfamiliar repository. It returns the verifier's exit code and writes
   `.playbook-artifacts/project_verification.json` in the target.
   For a Git change, add `--base REF` to compare against the PR target or the
   commit recorded at task start. The [maintainability guide](../docs/maintainability.md)
   covers findings, review, optional Python checks and CI. For example, run
   `python3 tools/playbook.py verify --root ../my-project --base origin/master`
   when the target branch is `master`. Use the actual base for the project.
4. Run independent review when required by the project, using its existing
   [Role Runner](../tools/README.md#design-and-review). Fix findings and recheck
   the affected behavior. A review request is not a completed review.
5. Update task state with observed checks, limitations and the next action.
   A passing test run does not by itself approve a design, deployment or release.

For UI changes, inspect the running interface when browser access is available;
for AI behavior, use relevant eval cases. [Optional mechanisms](INTEGRATIONS.md)
connect these needs to their implementations. No browser/model access means
that part is unverified, not implicitly passed.

## Verify an agreed behavior

For projects that opt in with `docs/specs/*.spec.md`, give each rule a stable
ID and match it to a structured task criterion, test and project check.
[File format and supported runners](../docs/specifications.md).

```bash
python3 tools/playbook.py spec check --root ../my-project
python3 tools/playbook.py verify --spec --root ../my-project
python3 tools/playbook.py spec trace --root ../my-project
```

Add the actual `--base REF` to the verification command to include the Git
review. Read both reports. A later rule or code edit can invalidate a result
even at the same HEAD. The [invoice example](../examples/engineering/README.md)
walks through this change without an agent account.

## Hand off and resume

Keep the result in `docs/tasks.md`. In projects that use it, update
`docs/CODEX_PROMPT.md`; a lean project can keep its concise next-step state in
`AGENTS.md`. Preserve the project's existing state convention.

Record the completed change, actual checks, open findings, decisions and next
task. Then produce a factual snapshot:

```bash
python3 tools/playbook.py handoff --root ../my-project
# Optional: create a new file; existing files are never overwritten.
python3 tools/playbook.py handoff --root ../my-project --output /tmp/invoice-handoff.md
```

The snapshot contains Git identity, changed paths, task/dependency state and
recorded verification metadata. Artifact hashes are checked; this does not prove
that an old successful check applies to the current working tree. The next session runs
`status` again and reads the task state before continuing.

## Update and rollback

```bash
python3 tools/playbook.py update --root ../my-project --diff
# Apply the same reviewed update with --apply.
python3 tools/playbook.py rollback --root ../my-project --transaction TRANSACTION_ID --diff
# Apply the reviewed rollback with --apply.
```

Updates affect owned reusable files and marked instruction blocks. Tasks,
contracts and verification configuration belong to the project after creation.
Edits outside marked blocks are preserved; edits inside managed content stop the
operation. The local transaction ID identifies the exact before/after images.
Rollback refuses to overwrite subsequent owner edits or a newer transaction.

An interrupted operation appears in `status`; roll back its transaction before
starting another. Journals stay in `.playbook/transactions/` and should remain
local. On POSIX, a dead process's lock can be recovered; a live or unidentifiable
lock is refused. Inspect the owner before manually removing a stale lock on an
unsupported host. Preview is read-only. There is no forced overwrite switch.

Optional practice loading uses the same transaction mechanism:

```bash
python3 tools/playbook.py practices --show ui
python3 tools/playbook.py practices --root ../my-project --enable ui --diff
python3 tools/playbook.py practices --root ../my-project --enable ui --apply
```

The agent may load an applicable procedure within an authorized task. Loading
adds instructions, not tool permissions. If the checkout differs from the
recorded source hash, review an update first. Offline projects retain the already
enabled procedures; loading another one needs the pinned source checkout.

## Working on the Playbook itself

Use [repository setup](SETUP.md) and [current status](../docs/STATUS.md).
Keep method experiments [separate from project work](experiments/README.md).
The [reference manual](../PLAYBOOK.md) describes adopted formal contracts;
existing projects retain them. Retired editions and onboarding live only in
the [archive](../archive/README.md).
