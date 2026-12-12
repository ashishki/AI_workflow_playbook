# Check a change against its base

Codex and Claude Code can run the same local command. Start in a pinned Playbook
checkout. Set the target and the actual target branch of the PR.

```bash
target=../my-project
base=origin/master
python3 tools/playbook.py maintainability --root "$target" --base "$base" \
  --json .playbook-artifacts/maintainability.json
```

The standalone check works without a Playbook task or connection. It prints
JSON. The optional file path is relative to the target unless absolute. Use
`--task T01` to include a project's task budget, design and slice constraints.
Existing `check_maintainability.py --task T01` calls retain their local-only
`HEAD` baseline. Always pass an explicit base for a branch or PR.

To run a configured project's own verification and this check together, use

```bash
python3 tools/playbook.py verify --root "$target" --base "$base"
```

This runs the project's existing verifier first and preserves a failing exit code.
Read both results in `.playbook-artifacts/`, `project_verification.json` and
`maintainability.json`. Plain `verify` still runs only the project's own commands.
New scaffolds also include `python3 tools/check_maintainability.py --base REF`.
For a retrofit use the pinned checkout. The connection preserves owner commands.

`status` and `handoff` show the last saved maintainability result and comparison
base separately from the project checks. A later plain `verify` leaves that
report intact. Treat both records as historical observations. Check local edits
even at the same HEAD and rerun `verify --base REF` for current results.

## What gets compared

The comparison starts at the merge base of the supplied ref and HEAD and ends
at the working tree. Use the PR base SHA in CI with both histories fetched, or
capture `git rev-parse HEAD` at task start and keep that SHA across commits.
`--base HEAD` only checks uncommitted work. A missing ref, missing history,
unmerged files or a non-root working directory cannot produce a clean pass.

The net change includes committed, staged, unstaged and non-ignored untracked
files. Deletions and both sides of renames count for scope. Text line cost is
additions plus deletions. Exact unstaged moves and Git-detected renames can
carry forward existing findings. Generated untracked `.playbook-artifacts/`
files stay out of the comparison. Source scanners read regular files only.
They do not follow symlinks or descend into submodules.

## Act on results

| Status | Standalone exit | Response |
|---|---|---|
| `pass` | 0 | Continue with the project's other checks. |
| `advisory` | 0 | Inspect scope, budget, empty diff or possible dead code. |
| `review_required` | 3 | Resolve the concern or route the exact change to independent review. |
| `stop_ship` | 1 | Correct the defect or restore the missing check and rerun. |
| Invalid invocation or report write error | 2 | Fix the arguments or destination. |

A blocking finding takes precedence over review. An empty diff is advisory.
Retain the full JSON in CI and treat review separately from mechanical failure.
A project requiring sign-off must enforce that with its existing review policy.
An exit code does not attest to the identity of a reviewer.

The Playbook's own [PR workflow](../.github/workflows/playbook-checks.yml)
checks the tools import root against the PR base. It fails on blockers and
reports review requests as a GitHub warning and job summary. Branch protection
and real sign-off remain repository settings. Downstream projects decide
which checks and reviews to require.

- **Block** new blanket Python suppressions, unconditional test skips, disabled
  tests such as `xfail(run=False)`, and new cycles in explicitly selected roots.
- **Review** targeted suppressions, conditional skips, expected failures, lost
  assertion counts, test discovery changes, production `Any`, `cast` and mocks,
  and explicit workaround markers. Check CI and lint configuration edits for
  equivalent coverage. A stronger check can also trigger review.
- **Keep context** for external protocols, license obligations and public API
  contracts. When a comment excuses a workaround, reproduce the underlying
  failure and fix the owning code. A corresponding regression test should fail
  before the fix. Removing the explanation alone leaves the defect in place.

Token and syntax checks ignore strings that look like comments. They use
conventional Python test paths and top-level imports. They compare occurrences
within a path or scope. Equivalent counts can hide substitutions. Tests can
also be weakened without losing an assertion. Unparseable Python revisions or
files above 1 MiB require review. Configuration coverage includes GitHub workflows,
GitLab CI, Playbook verification, common Python lint/test files and relevant
sections of `pyproject.toml` and `setup.cfg`. Use project-specific checks for
other languages, custom runners and behavior that depends on runtime data.

## Optional Python checks

```bash
python3 tools/playbook.py maintainability --root "$target" --base "$base" \
  --python-root src --tool deptry --tool vulture
```

Choose flags separately. The built-in comparison requires Python and Git.
`--python-root` is repeatable. Select import roots such as `src` or `.` to
compare complete local module graphs, including unchanged neighbors. The check
reports a concrete cycle containing a new edge per affected component. It covers
direct module-level imports, including relative imports. Dynamic, nested and
guarded imports, implicit package initialization and self-edges are outside
this model. A missing source root or a parse error blocks an enabled scan.

Use [deptry](https://github.com/osprey-oss/deptry) and
[Vulture](https://github.com/jendrikseipp/vulture) only in a trusted project
with the approved tools already on PATH. No dependency is installed by the
checker. Both revisions use the same local environment, each revision's
configuration and disposable copies of regular files. Allow temporary disk for
both snapshots. The tools can interpret project configuration and have the
caller's permissions. Each scan has a 60-second timeout. Missing tools, invalid
reports or failed scans block the requested comparison. New dependency findings
require review. Vulture findings are advisory because dynamic usage can look
unused. Confirm the actual call path before deleting anything.

## Review a slice and prevent repeats

`feature_workflow.py check` uses the commit recorded at `start`. It passes
the same paths and counts to the scope and maintainability checks. Supply
the same optional scan flags on each check. The existing slice review policy
also routes advisories to maintainability review. For a review-required finding,
use the report path from the latest `review --role auto` output. Its key binds
the maintainability verdict to the base, file contents and findings. Rerun
`check` after the review. Changing the code invalidates that keyed verdict.
The normal approval policy and independent reviewer requirements still apply.

If the same root cause returns in a second distinct change, compare the two
reproductions in the existing task history or [failure log](../templates/FAILURE_PATTERN_LOG.md).
Record both pieces of evidence and the decision. Prefer an API that rules out
the error, a regression test, or a targeted lint rule. Verify it against one
bad and one legitimate example. Record the exception if automation would
reject valid code. Two runs on the same change count as one observation.
