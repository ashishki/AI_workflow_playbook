# AI Workflow Playbook

**A practical workflow and local toolkit for building software with coding agents.**

Use it to turn a request into a bounded change, run the project's checks, review
the result, and leave enough state for the next session to continue. It is for
developers working in a repository with Codex, Claude Code, or another coding
agent. You bring the project, agent and test commands; the Playbook supplies the
working method, templates and executable checks.

## Why use it?

An agent can write code while losing the original constraints, reporting checks
it never ran, or leaving the next session to reconstruct its work. The Playbook
connects **task → implementation → evidence → handoff** in files you can inspect.

- **A concrete task:** outcome, affected files and acceptance checks are recorded
  before substantial work.
- **Checks that execute:** generated verification runs your actual commands and
  records their exit codes. An unfinished scaffold is not a release verdict.
- **Review with context:** the Role Runner prepares a bounded review and records
  its result when the project requires independent review.
- **Continuity:** tasks, decisions and observed verification stay with the
  repository, so another person or agent can resume without the original chat.

The intended benefit is less lost context and more inspectable delivery.
Productivity improvement has **not** been established; see [status and evidence](docs/STATUS.md).
For a disposable one-line change, use only the parts that help.

## Start here

Read the [working guide](engineering/README.md). There is one Playbook and one
engineering workflow; you do not need to choose between product editions.

The toolkit uses Python 3.10+ and Git. Work from a pinned checkout of this
repository; no server or installation into your global agent settings is required.

```bash
# Run from this Playbook checkout. Inspect an existing target without changing it.
python3 tools/playbook.py status --root ../my-project

# See the commands and their purpose.
python3 tools/playbook.py --help
```

| Your task | Start with | Result |
|---|---|---|
| Start a project | [Initialize](engineering/README.md#start-a-project) · `playbook.py init` | Task/contract files and a verifier configured for your tests |
| Connect an existing project | [Adopt](engineering/README.md#connect-an-existing-project) · `init --retrofit` | Reviewable changes, preserved project rules and checks |
| Continue a project | [Resume](engineering/README.md#continue-a-project) · `playbook.py status` | Branch, changes, state locations and recorded verification |
| Check a change | [Verify](engineering/README.md#implement-and-verify) · `playbook.py verify` | Actual project check output and verification artifacts |
| Verify a specification | [Rule to test](docs/specifications.md) · `spec check`, `verify --spec`, `spec trace` | Per-case outcomes and stale evidence across sessions |
| Check a branch | [Maintainability](docs/maintainability.md) · `playbook.py maintainability --base REF` | New risks, review requirements and optional Python analysis |
| End a session | [Hand off](engineering/README.md#hand-off-and-resume) · `playbook.py handoff` | A factual snapshot to accompany the task state |
| Update the connection | [Update and rollback](engineering/README.md#update-and-rollback) · `update` | Owned-file changes, source pin and recoverable transactions |

For example, “fix duplicate invoice creation” becomes a task with a reproduction
and an acceptance check. The agent implements it, runs the regression and the
project verifier, handles any required review, then records what passed and what
remains. The next session reads that state and checks it against Git.

Try the [complete local example](examples/engineering/README.md): it reproduces
a real failing check, fixes the function and creates a fresh-session handoff
without a model or an external service.

To see why individual examples matter, run
`python3 examples/engineering/demo.py --spec --output /tmp/playbook-invoice`
with a new directory. A sorting implementation passes the initial examples.
A new ordering requirement catches the error. Inspect `SPEC_HANDOFF.md` to
see which cases passed after the fix.

## Practices that apply when needed

New projects receive a shared guide through `AGENTS.md` and `CLAUDE.md`. The
agent selects practices from the actual task: UI changes use browser checks,
retrieval changes use RAG evaluation, cross-component work uses design, and a
session end uses handoff. Every practice includes a condition for skipping it.
The base library contains three procedure documents; other practices load on
demand from the pinned source. A documentation fix stays a documentation fix.

Run `python3 tools/playbook.py practices` to inspect the conditions and sources.
The [integration guide](engineering/INTEGRATIONS.md) explains existing-project
adoption and optional host-installed skills. Automatic selection is instruction
behavior; [behavioral scenarios](evals/practice_selection/README.md) distinguish
correct work, missing procedures and unnecessary activation. Live host compliance
remains to be observed.

## How the parts connect

```mermaid
flowchart LR
    A[Task and acceptance] --> B[Implement a bounded change]
    B --> C[Run project checks]
    C --> D[Review when required]
    D --> E[Record result and next task]
    E --> A
```

| Part | What it owns |
|---|---|
| [Working guide](engineering/README.md) | The daily workflow for a person and an agent |
| [Tools](tools/README.md) | Commands, inputs and outputs; the front door calls existing implementations |
| [Reference manual](PLAYBOOK.md) | Detailed contracts for projects that adopt formal controls |
| [Templates](templates/) and [schemas](schemas/) | Project artifacts and their machine-readable contracts |
| [Mechanism map](shared/README.md) | Workflow → implementation → verification |
| [Documentation index](docs/README.md) | Focused references and optional integrations |

Existing projects keep their pinned contracts. `lean-core`, `standard` and
`strict` remain initializer compatibility settings for the amount of scaffolding;
they are not separate products. New starts use `lean-core` through the front door.

## Contribute and inspect

[Repository setup and checks](engineering/SETUP.md) · [Current work](docs/STATUS.md) ·
[Optional agent tools](engineering/INTEGRATIONS.md).

The former non-developer Product route, Native/Desktop onboarding and competing
delivery plans are [archived](archive/README.md). Their retained source paths
serve compatibility and historical tests, not current onboarding or releases.

## Rights

This repository has no project-level open-source license and grants no additional
copyright permission beyond the GitHub Terms, applicable law, and file-specific
licenses. See [Legal Status](docs/LEGAL_STATUS.md).
