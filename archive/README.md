# Archive — retired routes and retained evidence

On 2026-11-08 the owner chose one engineering Playbook and retired the separate
non-developer Product direction. Start current work at the [root README](../README.md).
Nothing in this archive is an active work queue, installation recommendation or
release commitment.

## Retired documentation

The [consolidation snapshot](2026-11-08-consolidation/README.md) contains the former
Product route, Native/Desktop onboarding, vNext/Delivery plans, old introductions
and overlapping usage guides. Original bytes and provenance are recorded in its
[manifest](2026-11-08-consolidation/manifest.json). Short pointers remain at old
URLs for existing links. They do not keep those routes supported.

## Why some source paths remain

| Retained path | Concrete consumer / reason | Current treatment |
|---|---|---|
| `plugins/playbook-native/` | Historical package builders, eval fixtures and byte-equality checks | Retired compatibility source; not an active installation |
| `distribution/native/`, `distribution/desktop/` | Existing package/setup regression suites and historical reproduction | No active CI builds/uploads; builders require `--archived-preview` |
| `docs/native/start.html` | Native package and launcher probe fixture | Retained source fixture; not linked from current onboarding |
| `evals/native/`, `tests/vnext/` | Historical lifecycle/evidence and shared state-helper regressions | Explicit compatibility checks, not active Product acceptance |
| `tools/solution_record.py`, `tools/playbook_environment.py` | Shared tools and copied compatibility helpers | Canonical code retained; not silently rebranded as the new workflow |
| `PLAYBOOK.md`, initializer settings and formal tools | Existing generated projects and contracts | Active engineering references; old edition advertising removed |

Moving these files would break imports, fixture identities or downstream paths.
The code is retained in place instead of being copied into another implementation.
The active initializer selects engineering templates/tools explicitly and does
not copy the Product plugin, Desktop installer or archive.

## Frozen evidence

[Reports](../reports/README.md), [Native results](../reports/native/README.md),
[delegation results](../reports/delegation/README.md) and
[earlier migration history](../docs/vnext/history/README.md) retain their paths and
bytes. Failed or inconclusive trials remain part of the record. The archive
move does not close their unfinished acceptance conditions.

[Compatibility check commands](../engineering/SETUP.md#retained-compatibility).
