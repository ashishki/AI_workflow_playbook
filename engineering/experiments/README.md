# Before adding to the kit

Start on a separate branch with disposable fixtures here. Keep new documents,
practices and tools experimental until the comparison supports their intended
use. This applies to new projects and connections to existing repositories.

1. Name the consumer and the decision or action that would improve. Check
   whether an existing source can serve it. Before running, state the baseline,
   change, cases, metric, minimum gain, failure conditions and budget in the PR
   or experiment code.
2. Run both versions on the same inputs. Include a case that should fail.
   Keep the run log, including failures, versions and limitations. Missing
   measurements, no gain or a broken safeguard keep the proposal here.
3. Review the evidence and maintenance cost in the PR. Record the decision
   there and update [current work](../../docs/STATUS.md) for accepted changes.
   A successful check grants no approval or permission to change a project.

## Reproduce the PR check

From the checkout root, replace TARGET with the target branch or commit.

```bash
python -m engineering.experiments.check_kit --base TARGET
```

[The check](check_kit.py) compares the working tree with its Git merge base.
New active files, practice and workflow entries or source links, and new
outputs in the sampled setups need a matching executable comparison. Register
the exact additions and run the study in `run_studies`. Keep tests and trials
outside the active kit. Review behavior added inside existing files under the
same rule. The inventory cannot identify every change in meaning.

[Lean start](lean_start.py) requires fewer Markdown files and bytes for lean
setup, design and retrofit. It checks owner decisions, a referenced brief,
draft rejection and a failing then passing command. Standard, Strict and
portable retain their Markdown paths. These measurements describe the
generated files and checks. They say nothing about time saved or model quality.

For claims about agent behavior, use matched real trials in
[Harness Lab](../../companion/ai_workflow_harness_lab/README.md) with
`compare --require-empirical --fail-on-invalid-run --fail-on-hard-gate`, explicit
authority and a budget. Keep unknown costs unknown. Preserve frozen evidence.
The [delegation trials](../../reports/delegation/README.md) did not establish
a benefit on their tasks. One implementation agent remains the default.
