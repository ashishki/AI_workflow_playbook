# Optional mechanisms and agent integrations

Start with the [working guide](README.md). Add a mechanism when a task needs it;
new projects select relevant practices automatically through `docs/PLAYBOOK_GUIDE.md`.
The source map is [practices.json](../shared/practices.json); inspect it with
`python3 tools/playbook.py practices`. Selection is based on the task and project
facts, with an explicit skip condition for every practice.

| Need during the workflow | Mechanism | Implementation / verification |
|---|---|---|
| Review a substantial design or implementation | Role Runner and Feature Workflow | [Commands](../tools/README.md#design-and-review), `tests/unit/test_feature_workflow.py`, `tests/unit/test_codex_role_run.py` |
| Understand a diff or a blocking decision | Change intelligence / decision clarification addons | [Addon sources](addons/skills/), `engineering/addons/test_bundle.py` |
| Inspect a running UI | Browser-check addon | [Instruction](addons/skills/playbook-browser-check/SKILL.md), package checks; actual browser observation is separate |
| Queue expensive local checks | Heavy-checks addon | [Instruction](addons/skills/playbook-heavy-checks/SKILL.md), requires the chosen heavy CLI |
| Design LLM/RAG data boundaries | Privacy design skill | [Instruction](skills/design-llm-privacy/SKILL.md), [trust record](../docs/security/skills/design-llm-privacy/TRUST_RECORD.md); experimental guidance |
| Compare retrieval/answer behavior | RAG eval tools | [Runnable fixture](../examples/rag_eval/minimal/README.md) |
| Search past agent sessions on explicit request | Conversation Index | [Canonical skill](conversation-index/SKILL.md), [local guide](conversation-index/README_RU.md); experimental, optional import |

## Codex and Claude Code

The initializer writes `AGENTS.md` and a `CLAUDE.md` entry, plus a portable
`docs/PLAYBOOK_GUIDE.md` and selected source procedures under `.playbook/library/`.
The agent reads the short applicability guide, announces relevant practices, and
loads only those procedures. This works without registering skills in the host.
The library is generated from canonical sources, records source/export hashes,
and contains instructions only. The base is `task-and-proof` plus `handoff`
(three procedure documents, about 37 KB including the guide and manifest).
Load another practice with `practices --root TARGET --enable ID --apply` after
selection; the source content must match the connection's pin. Tools stay in the
project's existing `tools/`.

Existing projects keep their instructions. [Retrofit](README.md#connect-an-existing-project)
adds a managed block to AGENTS/CLAUDE after a preview. Updates and rollback preserve
the surrounding owner text. Existing host-installed addons keep their old settings.
[Acceptance scenarios](addons/ACCEPTANCE.md) include ordinary requests without
named skills and negative cases where no specialized practice should run.
The [runnable selection suite](../evals/practice_selection/README.md) also checks
actual file changes and behavior outside the agent workspace. Scorer tests are
mechanism checks; real agent/browser execution remains a separate observation.

For the four addons, one source tree in `engineering/addons/skills/` feeds both
host packages. The existing builder uses `.agents/skills/` for Codex and
`.claude/skills/` for Claude Code, with automatic task-conditioned selection enabled for new packages.
Inspect the generated package and confirm discovery in your actual host before
claiming the integration works.

```bash
python engineering/addons/bundle.py check
python engineering/addons/bundle.py doctor
python engineering/addons/bundle.py build --host codex --output /tmp/playbook-addon \
  --skill playbook-change-intelligence
```

`doctor` checks executable presence only. Before installation, apply the target
project's [skill trust policy](../docs/external_skill_security_policy.md) to the
exact selected source and generated package. Pin the source commit. Use
`python tools/skill_security_gate.py --root /path/to/project --discover-agent-skills`
to check both installed host directories. Use `--skill` to check a candidate
bundle before installation.

```bash
# Plan only, after reviewing the selected package and project trust requirements.
python engineering/addons/bundle.py install --host codex --project /path/to/project \
  --skill playbook-change-intelligence
# Apply the same selected installation when authorized; existing files are protected.
python engineering/addons/bundle.py install --host codex --project /path/to/project \
  --skill playbook-change-intelligence --apply
python engineering/addons/bundle.py verify --host codex --project /path/to/project \
  --skill playbook-change-intelligence
```

Use `--host claude` for Claude Code. Select skills explicitly; omission selects
all four. `verify` compares packaged bytes, not host behavior or trust approval.
The previous [addon reference](addons/README_RU.md) is archived.

Conversation Index remains available as a local CLI. Both host references ship
as inactive `SKILL.md.example` templates while the [trust decision](../docs/security/skills/playbook-conversation-index/TRUST_RECORD.md)
is pending. Review the referenced code as well as the template before enabling
either host. No history import, hook or remote provider is authorized by setup.

The old `playbook-native` plugin is [retired](../archive/README.md). It is not the
installation path for these engineering integrations.
