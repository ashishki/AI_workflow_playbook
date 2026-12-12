# Verify a behavior in an existing project

Start from a pinned Playbook checkout. Keep the project's verifier and current
task file. This optional convention adds stable requirement IDs and individual
test observations. No host extension, service or model is required.

## Write the rule once

Use a regular UTF-8 file such as `docs/specs/invoices.spec.md`. Only direct
`*.spec.md` children participate. Each level-two heading outside code fences
declares one project-wide ID and a title. Use lower headings for details.

```markdown
# Invoice retries

## INV-1: Keep the first occurrence of every key
Given B, A, B, the output is B, A. Sorting the result would change the order.
```

Link that ID to exactly one structured criterion in `docs/tasks.md`. Existing
free-text bullets and unrelated tasks can stay. Use the existing formal
design and slice fields where required. Resolving a slice does not approve it.

```markdown
### T01: Preserve retry order
Owner: codex
Type: test
Phase: 1
Objective: Deduplicate retries without sorting.
Acceptance-Criteria:
  - id: INV-1
    description: Exercise the first-seen ordering example.
    test: test_keys.py::Keys::test_order
    verify: project_verification
Files:
  - keys.py
Verification: python -m unittest -v
```

For these criteria, `verify` names a check ID from
`.playbook/project_verification.json`. The top-level Verification still
belongs to the task. List the implementation and other behavior inputs as
literal project-relative file paths under Files. Keep configuration, tasks,
test code and specifications in the same project. Linked paths and paths
outside the project are rejected.

## Inspect without running code

```bash
python3 tools/playbook.py spec check --root ../my-project
python3 tools/playbook.py spec trace --root ../my-project --json
```

`check` checks links and Python definitions statically. It returns 0 for
valid links. `trace` reads the saved project report and hash-checked logs.
Read `observed` for the individual outcome and `status` for whether the
evidence establishes the current rule. Missing runs, skipped cases and old
successes with unknown freshness cannot establish it. Exit 1 indicates an
invalid link or incomplete trace. Invalid arguments or unreadable inputs
return 2. Neither command executes the contents of a spec or runs the verifier.

Use a project-root check with verbose output, such as
`["{python}", "-m", "unittest", "-v"]` or
`["{python}", "-m", "pytest", "-v", "--color=no"]`.
The first adapter matches a fully qualified unittest method on stderr.
The second matches a Python function or class method node ID on stdout.
Use a repository-relative `file.py::test_function` or
`file.py::Class::test_method`. Multiple matches, aggregate summaries and
unsupported output cannot establish a passing case. Dynamic, parameterized
and custom test runners need dedicated adapters. Only use trusted project
verifiers. Matching logged outcomes cannot detect a dishonest test runner
or judge whether an assertion expresses the right behavior.
