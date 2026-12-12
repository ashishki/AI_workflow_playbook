"""Compare direct local imports in two Python source snapshots.

Only module-body import statements count. This excludes TYPE_CHECKING,
other conditional imports, nested scopes and dynamic imports. Resolve explicit
module references only, without running project code or adding implicit parent
package edges.
"""

from __future__ import annotations

import ast
from collections import deque
from collections.abc import Iterator
from importlib.util import resolve_name


Graph = dict[str, dict[str, int]]  # importing module -> dependency -> first line


def _modules(files: dict[str, bytes], roots: list[str]) -> dict[str, str]:
    paths = {}
    sources = sorted(path for path in files if path.endswith(".py"))
    for root in reversed(roots):  # Earlier import roots take precedence.
        prefix = "" if root == "." else root + "/"
        for path in sources:
            if not path.startswith(prefix):
                continue
            parts = path[len(prefix):-3].split("/")
            if parts[-1] == "__init__":
                parts.pop()
            if parts and all(part.isidentifier() for part in parts):
                paths[".".join(parts)] = path
    return paths


def _imports(tree: ast.Module, package: str, paths: dict[str, str]) -> Iterator[tuple[str, int]]:
    for node in tree.body:
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name, node.lineno
        elif isinstance(node, ast.ImportFrom):
            try:
                module = resolve_name("." * node.level + (node.module or ""), package)
            except ImportError:  # Relative import outside this package.
                continue
            for alias in node.names:
                child = f"{module}.{alias.name}"
                yield child if child in paths else module, node.lineno


def _graph(
    files: dict[str, bytes], paths: dict[str, str], snapshot: str, errors: list[dict[str, str]]
) -> Graph:
    graph: Graph = {name: {} for name in paths}
    for name, path in paths.items():
        try:
            tree = ast.parse(files[path], filename=path)
        except (SyntaxError, ValueError, RecursionError) as error:
            line = getattr(error, "lineno", None) or 1
            errors.append({
                "check_id": "MAINTAINABILITY_IMPORT_PARSE_ERROR",
                "severity": "stop_ship",
                "message": (
                    f"{path}:{line}: Cannot parse {snapshot} source for import cycles. "
                    "Check Python syntax, encoding and interpreter version."
                ),
            })
            continue
        package = name if path.endswith("/__init__.py") else name.rpartition(".")[0]
        for target, line in _imports(tree, package, paths):
            if target in paths and name != target:
                graph[name].setdefault(target, line)
    return graph


def _components(graph: Graph) -> Iterator[set[str]]:
    """Kosaraju's algorithm, iterative even for deep import chains."""
    reverse: dict[str, list[str]] = {name: [] for name in graph}
    for source, targets in graph.items():
        for target in targets:
            reverse[target].append(source)

    seen = set()
    order = []
    for start in graph:
        stack = [(start, False)]
        while stack:
            name, finished = stack.pop()
            if finished:
                order.append(name)
            elif name not in seen:
                seen.add(name)
                stack.append((name, True))
                stack.extend((target, False) for target in graph[name])

    seen.clear()
    for start in reversed(order):
        if start in seen:
            continue
        component = set()
        pending = [start]
        while pending:
            name = pending.pop()
            if name not in seen:
                seen.add(name)
                component.add(name)
                pending.extend(reverse[name])
        if len(component) > 1:
            yield component


def _cycle(graph: Graph, component: set[str], source: str, target: str) -> str:
    """Show the new edge and a shortest path back inside the component."""
    queue = deque([target])
    previous = {target: ""}
    while source not in previous:
        name = queue.popleft()
        for child in graph[name]:
            if child in component and child not in previous:
                previous[child] = name
                queue.append(child)
    path = [source]
    while path[-1] != target:
        path.append(previous[path[-1]])
    return " -> ".join([source, *reversed(path)])


def cycle_findings(
    before: dict[str, bytes], after: dict[str, bytes], roots: list[str]
) -> list[dict[str, str]]:
    """Report one new internal import per cyclic component, ignoring old edges."""
    if not roots:
        return []
    findings: list[dict[str, str]] = []
    paths = _modules(after, roots)
    baseline = _graph(before, _modules(before, roots), "base", findings)
    graph = _graph(after, paths, "working", findings)
    if findings:
        return findings  # An incomplete baseline cannot establish a new cycle.
    for component in _components(graph):
        # Adding a module may also resolve an unchanged import. Prefer the edit.
        changed = {name for name in component if before.get(paths[name]) != after[paths[name]]}
        added = (
            (name not in changed, name, target)
            for name in component
            for target in graph[name]
            if target in component and target not in baseline.get(name, {})
        )
        edge = min(added, default=None)
        if edge is None:
            continue
        _, name, target = edge
        cycle = _cycle(graph, component, name, target)
        findings.append({
            "check_id": "MAINTAINABILITY_IMPORT_CYCLE",
            "severity": "stop_ship",
            "message": (
                f"{paths[name]}:{graph[name][target]}: New import cycle {cycle}. "
                "Remove this dependency or extract shared code into a separate module."
            ),
        })
    return findings
