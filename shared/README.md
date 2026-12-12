# How the workflow is wired

Use the [working guide](../engineering/README.md) for project tasks. For
maintenance, follow the three maps checked by the repository tooling.

- [workflows.json](workflows.json) connects each scenario to its guide,
  implementation and verification paths.
- [practices.json](practices.json) lists when to apply or skip a procedure.
  [Practice selection scenarios](../evals/practice_selection/README.md)
  cover expected behavior and unnecessary activation.
- [ownership.json](ownership.json) classifies tracked files, including
  [retained compatibility sources](../archive/README.md).

Run `python3 tools/check_repository.py --root .` to check navigation, paths
and preservation. Add `--inventory` for individual files. For retained Native
copies also run `python3 distribution/native/sync_runtime.py --check`.
The [old component map](component_map.json) is historical.
