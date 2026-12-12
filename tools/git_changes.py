"""Compare a Git base to the net working tree, including non-ignored new files."""
from __future__ import annotations

import hashlib
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterator


def _git(root: Path, *args: str, data: bytes | None = None) -> bytes:
    result = subprocess.run(
        ["git", "--no-optional-locks", "-c", "core.fsmonitor=false", *args],
        cwd=root, capture_output=True, input=data, check=False,
    )
    if result.returncode:
        raise ValueError(f"git {args[0]} failed. Check the repository and fetch the base commit and history.")
    return result.stdout


def resolve_base(root: Path, ref: str, *, exact: bool = False) -> str:
    if not ref or _git(root, "rev-parse", "--show-prefix").strip():
        raise ValueError("Use a nonempty base and the Git worktree root.")
    commit = _git(root, "rev-parse", "--verify", "--end-of-options", ref + "^{commit}").decode().strip()
    base = _git(root, "merge-base", commit, "HEAD").decode().strip()
    if exact and (base != commit or ref != commit):
        raise ValueError("Slice base must be the recorded commit on the current branch.")
    if _git(root, "ls-files", "--unmerged", "-z"):
        raise ValueError("Resolve unmerged files before checking maintainability.")
    return base


def _path(name: str) -> Path:
    path = Path(name)
    if not path.parts or path.anchor or ".." in path.parts or ".git" in path.parts or path.as_posix() != name:
        raise ValueError(f"Unsafe Git path: {name!r}")
    return path


def literal_path(root: Path, name: str) -> Path:
    """Git filenames are literal, including any '#' and '::' characters."""
    path = root / _path(name)
    if path.resolve() != path:
        raise ValueError(f"Cannot attest a linked path: {name!r}")
    return path


def working_file(root: Path, name: str) -> Path | None:
    path = root / _path(name)
    if path.is_symlink() or path.resolve() != path or not path.is_file():
        return None
    return path


def _untracked_lines(root: Path, name: str) -> int:
    path = working_file(root, name)
    if path is None:
        return 0
    with path.open("rb") as stream:
        chunk = stream.read(65536)
        if b"\0" in chunk[:8000]:
            return 0
        count = 0
        tail = False
        while chunk:
            count += chunk.count(b"\n")
            tail = not chunk.endswith(b"\n")
            chunk = stream.read(65536)
        return count + int(tail)


@dataclass
class Changes:
    base: str
    lines: dict[str, int]
    renamed_from: dict[str, str]

    @property
    def files(self) -> list[str]:
        return sorted(set(self.lines) | set(self.renamed_from.values()))

    def excluding(self, excluded: Callable[[str], bool]) -> Changes:
        return Changes(
            self.base,
            {name: n for name, n in self.lines.items() if not excluded(name)},
            {name: old for name, old in self.renamed_from.items() if not excluded(old)},
        )


def changes_since(root: Path, base: str) -> Changes:
    raw = _git(root, "diff", "--no-ext-diff", "--no-textconv", "--numstat", "-z",
               "--find-renames", "--ignore-submodules=none", base, "--")
    records = iter(raw.rstrip(b"\0").split(b"\0") if raw else [])
    lines = {}
    renamed = {}
    for entry in records:
        added, removed, path = entry.split(b"\t", 2)
        if not path:
            old, path = next(records), next(records)
            renamed[os.fsdecode(path)] = os.fsdecode(old)
        lines[os.fsdecode(path)] = sum(int(v) for v in (added, removed) if v.isdigit())
    others = _git(root, "ls-files", "--others", "--exclude-standard", "-z")
    untracked = sorted(set(map(os.fsdecode, others.split(b"\0"))) - {""} - lines.keys())
    deleted = {name for name in lines if untracked and not (root / name).exists()}
    moved = {}
    if deleted:
        for old, content in baseline_files(root, base, deleted.__contains__):
            moved.setdefault(hashlib.sha256(content).digest(), []).append(old)
    for name in untracked:
        if name.startswith(".playbook-artifacts/"):
            continue
        path = working_file(root, name)
        candidates = moved.get(hashlib.sha256(path.read_bytes()).digest()) if moved and path else None
        if candidates:
            old = candidates.pop(0)
            renamed[name] = old
            del lines[old]
            lines[name] = 0
        else:
            lines[name] = _untracked_lines(root, name)
    return Changes(base, lines, renamed)


def baseline_files(root: Path, base: str, include: Callable[[str], bool]) -> Iterator[tuple[str, bytes]]:
    entries = []
    for entry in _git(root, "ls-tree", "-rz", base).split(b"\0"):
        if entry.startswith(b"100"):
            header, path = entry.split(b"\t", 1)
            name = os.fsdecode(path)
            if include(name):
                entries.append((name, header.split()[-1]))
    for start in range(0, len(entries), 64):
        batch = entries[start:start + 64]
        data = _git(root, "cat-file", "--batch", data=b"".join(oid + b"\n" for _, oid in batch))
        offset = 0
        for name, oid in batch:
            end = data.index(b"\n", offset)
            actual, kind, size = data[offset:end].split()
            if actual != oid or kind != b"blob":
                raise ValueError(f"Cannot read base blob for {name!r}.")
            offset = end + 1 + int(size)
            yield name, data[end + 1:offset]
            offset += 1


def working_files(root: Path, include: Callable[[str], bool]) -> Iterator[tuple[str, bytes]]:
    names = _git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
    for name in sorted(set(map(os.fsdecode, names.split(b"\0")))):
        if name and not name.startswith(".playbook-artifacts/") and include(name):
            path = working_file(root, name)
            if path:
                yield name, path.read_bytes()


def export_snapshots(root: Path, base_commit: str, before: Path, after: Path) -> None:
    """Write regular files only to two empty temporary directories."""
    for directory, entries in (
        (before, baseline_files(root, base_commit, lambda _: True)),
        (after, working_files(root, lambda _: True)),
    ):
        for name, content in entries:
            target = directory / _path(name)
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as output:
                output.write(content)
