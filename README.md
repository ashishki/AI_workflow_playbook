# AI Workflow Playbook

Turn a behavior into a task and a test. When the rule or code changes, the
Playbook shows which results need a fresh run. The next person or coding
agent can resume from the repository.

| Where are you starting? | First step |
|---|---|
| [New project](engineering/README.md#start-a-project) | Define the first useful result and a test command. Preview `init`. |
| [Existing repository](engineering/README.md#connect-an-existing-project) | Keep its rules and tests. Preview `init --retrofit --diff`. |
| [Work in progress](engineering/README.md#continue-a-project) | Run `status` to find the current task and recorded checks. |

The default start has two Markdown files. `AGENTS.md` guides the agent and
`docs/tasks.md` records the problem, scope and checks. Add the first
[specification](docs/specifications.md) when you have a rule to test.

## Try it offline

An invoice retry should keep the first occurrence of each key. For
`B, A, B` the expected result is `B, A`. Sorting would break the rule.

From a pinned checkout with Python 3.10+ and Git, run either
[example](examples/engineering/README.md) with a fresh output directory.

```bash
python3 examples/engineering/demo.py --new --output ../invoice-new
python3 examples/engineering/demo.py --spec --output ../invoice-existing
```

Both show the failed test, the fix and the handoff.

[Commands](tools/README.md) · [Project references](docs/README.md) ·
[Repository setup](engineering/SETUP.md) · [Current work and limitations](docs/STATUS.md)

## Rights

This repository has no project-level open-source license and grants no additional
copyright permission beyond the GitHub Terms, applicable law, and file-specific
licenses. See [Legal Status](docs/LEGAL_STATUS.md).
