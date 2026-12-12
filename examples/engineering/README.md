# Run the complete local loop

Run from the Playbook checkout using Python 3.10+ and a fresh directory for each example.

## Start from an empty directory

```bash
python3 examples/engineering/demo.py --new --output /tmp/invoice-new
python3 tools/playbook.py spec trace --root /tmp/invoice-new
python3 tools/playbook.py handoff --root /tmp/invoice-new
```

This path calls `init` with the problem, workaround, proof metric and test
command. It adds invoice rules and tests before the first fix. Inspect
`.playbook-artifacts/first-failure.json` for the duplicate invoice failure.
The example then exercises the [ordering change](#change-a-rule-and-verify-each-case).
The original owner task remains open. Passing tests do not record human consent.

## Connect an existing project

```bash
python3 examples/engineering/demo.py --output /tmp/playbook-invoice-demo
```

The example creates a tiny existing project, connects the Playbook without
replacing its instructions, reproduces duplicate invoices with real unittest
checks, fixes the function, runs the same checks and hands off through a new CLI
process. No model, browser, account, network or external service is used.

Inspect the generated `HANDOFF.md`, `docs/tasks.md`, and
`.playbook-artifacts/demo.json`. The baseline report is saved separately.
The verifier replaces its command logs on each run. Re-running
with an existing output directory fails rather than replacing your work.

This proves the local workflow mechanism. It does not measure an agent's
judgment, host discovery, productivity or independent acceptance. For real
project adoption use the [working guide](../../engineering/README.md).

## Change a rule and verify each case

Use a fresh directory. This version connects an existing example and continues through a second change.

```bash
python3 examples/engineering/demo.py --spec --output /tmp/playbook-spec-example
python3 tools/playbook.py spec trace --root /tmp/playbook-spec-example
```

The example first accepts sorting under the two existing cases. It then
adds INV-03 to `docs/specs/invoice-retry.spec.md`, links it to a task and adds
a test for B, A, B. The old evidence becomes stale. Sorting produces A, B
and fails the new case. Restoring first-seen ordering passes all three cases.
A fresh CLI process reads the evidence and writes `SPEC_HANDOFF.md`.

Compare `two-cases.json`, `order-failure.json` and `order-fixed.json` in
`.playbook-artifacts/`. These are snapshots of the trace at each step.
Current verification logs belong to the latest run. To try another change,
edit the example, run `spec check`, then `verify --spec` and `spec trace`
through `tools/playbook.py` with the same `--root`. See the
[specification guide](../../docs/specifications.md).
