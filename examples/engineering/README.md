# Run the complete local loop

From the Playbook checkout, using Python 3.10+ and a new output directory:

```bash
python3 examples/engineering/demo.py --output /tmp/playbook-invoice-demo
```

The example creates a tiny existing project, connects the Playbook without
replacing its instructions, reproduces duplicate invoices with real unittest
checks, fixes the function, runs the same checks and hands off through a new CLI
process. No model, browser, account, network or external service is used.

Inspect the generated `HANDOFF.md`, `docs/tasks.md`, and
`.playbook-artifacts/demo.json`. The failing baseline and passing result both
remain under `.playbook-artifacts/`, alongside their command logs. Re-running
with an existing output directory fails rather than replacing your work.

This proves the local workflow mechanism. It does not measure an agent's
judgment, host discovery, productivity or independent acceptance. For real
project adoption use the [working guide](../../engineering/README.md).
