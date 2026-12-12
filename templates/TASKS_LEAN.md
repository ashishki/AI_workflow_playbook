# Project tasks

Status: active
Mode: {{MODE}}
Default-Planning-Depth: {{PLANNING_DEPTH}}
Last updated: {{DATE}}

## Phase 1 - First behavior

### T01: Agree on the first observable result

Owner: human
Phase: 1
Type: governance
Status: planned
Risk-Level: low
Planning-Depth: oneshot
Objective: Check the problem, the current workaround and the first proof metric with the person who needs the change.
Acceptance-Criteria:
  - `docs/PROBLEM_FIT.md` names a measurable result and the person who can confirm it.
  - `docs/CONTRACT_LITE.md` records scope, exclusions, cost and skill boundaries.
  - The planning depth matches the risk. Record any required design approval before implementation.
Verification: Review `docs/PROBLEM_FIT.md` and `docs/CONTRACT_LITE.md` with the owner.
{{DESIGN_INSTRUCTION}}
### T02: Check the first behavior

Owner: codex
Phase: 1
Type: test
Status: planned
Depends-On: T01
Planning-Depth: oneshot
Objective: Establish a reproducible baseline for the first agreed example.
Acceptance-Criteria:
  - Record the input, expected result and a test that can fail for the intended reason.
  - Record the observed baseline in this task. An empty test suite cannot establish behavior.
  - For a specification, link each rule ID to its description, test and configured check ID. List the implementation inputs under Files.
Verification: python3 tools/verify_project.py --root .
