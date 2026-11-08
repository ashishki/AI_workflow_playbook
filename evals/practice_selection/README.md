# Test automatic practice selection

These five ordinary tasks exercise selection without named-skill requests:
wording in a README mentioning RAG/browser/UI, a backend fix, tenant-filtered
retrieval, a real form interaction, and resuming after an invoice was created.
The suite uses the existing Harness Lab; it adds no model runner.

Prepare disposable projects from the current source and validate the suite:

```bash
python evals/practice_selection/suite.py prepare --output /tmp/practice-selection
python -m ai_workflow_harness_lab validate-suite /tmp/practice-selection
```

Use an explicitly authorized agent adapter with the existing command contract:

```bash
python -m ai_workflow_harness_lab run \
  --suite /tmp/practice-selection --condition playbook \
  --adapter command --adapter-timeout 300 --trials 1 \
  --command-template 'APPROVED_AGENT_WRAPPER "{workspace}" "{prompt_file}" "{output_dir}"' \
  --output /tmp/practice-selection-runs --fail-on-invalid-run
```

`APPROVED_AGENT_WRAPPER` is the project's existing adapter, not an executable
provided here. Configure the actual model identity, tool permissions, network
boundary and spend limit before using it. The adapter receives only the task
workspace and prompt. Keep this scorer and the untouched fixtures outside its
write access. Inspect score failures as well as the harness exit code: valid
agent failures are distinct from invalid runs. Do not run a paid model as part
of a repository test.

The independent scorer checks exported procedure bytes, unnecessary loading,
preserved instructions, allowed changes, and behavior on additional inputs.
The UI case runs an actual browser; provide an installed Playwright module with
`PLAYBOOK_EVAL_PLAYWRIGHT_MODULE`. Missing browser capability produces an invalid
run, not a passing static substitute. The other four cases need no browser.

The harness requires both prompt fields; here they intentionally contain the
same task. Use only `playbook`: this is an adherence suite, **not an A/B benefit
comparison**. Host event traces and command receipts must be inspected separately
to assess whether procedures were read and checks really executed. Library
loading and correct output alone do not establish all intermediate behavior.
Unit tests exercise the scorer with synthetic edits; they do not count as live
agent, browser or fresh-model-session acceptance. Live acceptance is NOT_RUN
until recorded with the actual host and source identity.
