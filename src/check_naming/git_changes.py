"""Finds the bad names that the current change adds to a repository."""

import math
import os
import re
import subprocess
from pathlib import Path, PurePath
from typing import NamedTuple

from check_naming.declared_names import GRAMMAR_BY_SUFFIX, find_declarations
from check_naming.naming_rules import AllowList, find_fault
from check_naming.repository import Repository, run_git

ALLOW_FILE = ".check-naming-allow"
SKIPPED_FOLDERS = frozenset({"vendor", "dist", "node_modules"})
MAX_FILE_BYTES = 300_000
MAX_LINE_BYTES = 2_000
LONG_LINE = re.compile(rb"[^\n]{%d}" % (MAX_LINE_BYTES + 1))


class TooManyFilesError(Exception):
    """The change holds more source files than the caller allows."""


class Fault(NamedTuple):
    path: str
    line: int
    kind: str
    name: str
    advice: str


class Diff(NamedTuple):
    changes: dict[str, str | None]
    has_deletions: bool


def is_checked_path(path: str) -> bool:
    parts = PurePath(path)
    return (
        parts.suffix in GRAMMAR_BY_SUFFIX
        and ".min." not in parts.name
        and SKIPPED_FOLDERS.isdisjoint(parts.parts[:-1])
    )


def is_readable_source(source: bytes) -> bool:
    return len(source) <= MAX_FILE_BYTES and not LONG_LINE.search(source)


def list_changes(repository: Repository, revision: str, staged: bool, max_files: float) -> dict[str, str | None]:
    """Maps each path that differs from the revision to its old path, or to None for a new file."""
    if staged:
        return read_diff(repository, "--cached", revision).changes
    untracked = run_git(repository.root, "ls-files", "--others", "--exclude-standard", "-z").split(b"\0")
    new_sources = [path for path in untracked if not path.endswith(b"/") and is_checked_path(os.fsdecode(path))]
    if len(new_sources) > max_files:
        raise TooManyFilesError
    tracked = read_diff(repository, revision)
    if new_sources and tracked.has_deletions:
        try:
            return find_moves_to_untracked_files(repository, revision, new_sources)
        except subprocess.CalledProcessError:
            pass  # A read-only repository cannot search for moves, so each new file counts as new.
    return {**tracked.changes, **{os.fsdecode(path): None for path in new_sources}}


def find_moves_to_untracked_files(
    repository: Repository, revision: str, new_sources: list[bytes]
) -> dict[str, str | None]:
    import shutil
    import tempfile

    with tempfile.TemporaryDirectory() as folder:
        index_copy = Path(folder) / "index"
        if repository.index.exists():
            shutil.copyfile(repository.index, index_copy)
        run_git(repository.root, "--literal-pathspecs", "add", "--intent-to-add", "--sparse", "--pathspec-from-file=-",
                "--pathspec-file-nul", index_file=str(index_copy), stdin=b"\0".join(new_sources))
        return read_diff(repository, revision, index_file=str(index_copy)).changes


def read_diff(repository: Repository, *arguments: str, index_file: str | None = None) -> Diff:
    output = run_git(repository.root, "diff", "--name-status", "-z", "-M", "--diff-filter=AMRD", "--no-ext-diff",
                     "--ignore-submodules=all", *arguments, index_file=index_file)
    fields = iter(os.fsdecode(output).split("\0")[:-1])
    changes, has_deletions = {}, False
    for status in fields:
        path = next(fields)
        if status == "D":
            has_deletions = True
        elif status.startswith("R"):
            changes[next(fields)] = path
        else:
            changes[path] = path if status == "M" else None
    return Diff(changes, has_deletions)


def read_new_source(root: Path, path: str, staged: bool) -> bytes:
    if staged:
        return run_git(root, "cat-file", "blob", f":{path}")
    return (root / path).read_bytes()


def find_added_faults(repository: Repository, staged: bool, max_files: float = math.inf) -> list[Fault]:
    root = repository.root
    allow_list = AllowList.read(root / ALLOW_FILE)
    revisions = [repository.base, *repository.read_merge_heads()]
    changes_by_revision = {revision: list_changes(repository, revision, staged, max_files) for revision in revisions}
    paths_new_to_all = set.intersection(*(set(changes) for changes in changes_by_revision.values()))
    checked_paths = [path for path in sorted(paths_new_to_all) if is_checked_path(path)]
    if len(checked_paths) > max_files:
        raise TooManyFilesError
    faults = []
    for path in checked_paths:
        if (root / path).is_symlink():
            continue
        if not staged and not (root / path).is_file():
            continue
        source = read_new_source(root, path, staged)
        if not is_readable_source(source):
            continue
        faulty = {}
        for declaration in find_declarations(path, source):
            advice = find_fault(declaration)
            if advice and not allow_list.covers(declaration.name):
                key = (declaration.kind, declaration.name)
                faulty.setdefault(key, Fault(path, declaration.line, *key, advice))
        for revision, changes in changes_by_revision.items():
            if faulty and (old_path := changes[path]):
                old_source = run_git(root, "cat-file", "blob", f"{revision}:{old_path}")
                for old in find_declarations(path, old_source):
                    faulty.pop((old.kind, old.name), None)
        faults += sorted(faulty.values(), key=lambda fault: fault.line)
    return faults
