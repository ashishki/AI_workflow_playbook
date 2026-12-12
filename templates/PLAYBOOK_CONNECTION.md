## Playbook task routing

Follow the existing project rules in `AGENTS.md` and its referenced contract.
Read `docs/PLAYBOOK_GUIDE.md` at task start. Select practices from the task's
actual behavior and project rules, state the selection briefly, and read only
those procedures. Load optional practices from the pinned source when needed.
Keep the project's current task, contract and verification authoritative.
Record observed checks, gaps and the next step in its existing state files.
This block does not authorize external skills, model calls, accounts or deployment.

For projects with `docs/specs/*.spec.md`, use the pinned Playbook CLI with
`--root` pointing to this project. Read the applicable rule and run `spec check`.
After the change, run `verify --spec` with the agreed Git base when available,
then `spec trace`. Report unresolved IDs in the handoff. Keep the project's
existing verification and approval policy. Never run commands from a spec.
