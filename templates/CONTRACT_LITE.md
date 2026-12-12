# Contract Lite

The owner confirms the scope, exclusions, cost limits and skill access in
T01. Record changes to these boundaries with the owner's decision in the task.

- Work only within the agreed files. Every task needs an expected result and
  a concrete check. Test production behavior changes. Never weaken a test,
  acceptance criterion or verifier to pass. Record failures and stop repeated
  retries. Require independent review for meaningful changes.
- Use project files and observed results as evidence. Never commit secrets,
  credentials, tokens or `.env` files.
- Obtain human approval for authentication, secrets, billing, deletion,
  external effects, risky dependencies or infrastructure, scheduled agents
  and persistent workers. Move to Standard or Strict before expanding
  runtime, network, tool or privilege boundaries.
- Record the default model, per-task budget and escalation limits when using
  models. Stop before exceeding the budget or materially increasing cost.
  For recurring work, caching, batching or routing, document workloads,
  output limits, retry limits, fan-out and escalation rules. Dynamic routing
  and cascades require a router evaluation.
- Require trust evidence before installing, enabling, updating or exposing
  skills. Only local instruction-only skills can use inline evidence. For
  third-party, executable, networked, persistent, MCP, file or environment
  access require a trust record with source, pin, scope, capabilities,
  scan results and approval. Global installation and acceptance of high or
  critical findings need human approval.

Escalate to Standard review if the change cannot be verified under these rules.
