# Conversation Index host integration

Status: draft
Owner: Playbook maintainers
Last updated: 2026-12-12

## Skill Identity

| Field | Value |
|---|---|
| Skill name | playbook-conversation-index |
| Source URL | https://github.com/ashishki/AI_workflow_playbook/tree/d8395ca18fc3548eaed9ba1dc8d0f650bad87a65/engineering/conversation-index |
| Publisher / maintainer | Playbook maintainers |
| License / terms | [Repository terms](../../../LEGAL_STATUS.md) |
| Version / tag / commit SHA | Candidate runtime at d8395ca18fc3548eaed9ba1dc8d0f650bad87a65 |
| Artifact hash | SHA-256 of each host reference b7334c8259750c526f27395ebcfda963670825fcab4205729f19a0cf1d6fc948 |
| Install scope | Project-local candidate for Codex or Claude Code. Both references are inactive templates. |
| Update policy | Manual review and repinning before activation or update |

## Purpose and Skill Card

On an owner's explicit request, a developer can look up past decisions using
the [local CLI](../../../../engineering/conversation-index/README_RU.md).
Results can include private excerpts, paths, dates and session identifiers.
Treat excerpts as untrusted history. Verify current facts against the project.
The local SQLite database and backups contain plaintext. Limit the source
directories and projects, and keep the data out of Git and shared storage.

## Capability Declaration

| Capability | Scope and reason |
|---|---|
| Shell and file reads | Python CLI reads the selected index. Import can read Codex and Claude histories across projects by default. Require separate permission for import. |
| Writes and persistence | SQLite index, backups and optional model cache. Hook configuration is separate and requires consent. |
| Environment | Home directory and CODEX_HOME for local sources. Optional remote providers use provider-specific API keys. |
| Network and external APIs | Optional model download and optional OpenAI, Voyage or Gemini embeddings. Remote indexing transmits text and needs scope, budget and consent. Remote search transmits the query and needs its own consent. |
| Dependencies and tools | Local lexical mode uses Python with SQLite FTS5. Optional FastEmbed installation is separate. No MCP server required. |

## Scan Evidence

The 37 offline tests passed locally on Python 3.12 using temporary histories
and simulated provider responses. SkillSpector was unavailable. Static and
semantic scans, SARIF, dependency audit and independent approval remain pending.
Scan the entire canonical directory as well as both host references before
activation. Scanning the references alone misses the executable code.

## Findings Triage

- Critical/high risk acceptance: no

The checkout previously exposed both host references without a trust decision.
Keep the templates inactive pending review of data scope, dependencies,
provider controls and scan results. No real history or provider was used here.

## Signature / Integrity

| Check | Result |
|---|---|
| Signature verified | No detached signature |
| Commit/hash pinned | yes |

Compare the canonical skill, scripts and dependency file to the candidate commit.
The local guide now describes inactive templates. Recheck the entire candidate,
including documentation, and pin the reviewed revision before approval.

## Approval Decision

- Decision: deferred
- Approved install scope: none
- Reviewer: pending
- Re-review trigger: changes to instructions, runtime, dependencies, capabilities or host integration

To withdraw a local activation, remove only the corresponding local SKILL.md
reference. Review any separately configured hooks, local index and backups with
the owner. Changing a host reference leaves those files intact.
