"""Finds the bad names that the current change adds to a repository."""

import os
import re
import shutil
import tempfile
from dataclasses import dataclass
from pathlib import Path, PurePath

from check_naming.declared_names import GRAMMAR_BY_SUFFIX, find_declarations
from check_naming.naming_rules import AllowList, find_fault
from check_naming.repository import Repository, run_git

ALLOW_FILE = ".check-naming-allow"
SKIPPED_FOLDERS = frozenset({"vendor", "dist", "node_modules"})
MAX_FILE_BYTES = 300_000
MAX_LINE_BYTES = 2_000
LONG_LINE = re.compile(rb"[^\n]{%d}" % (MAX_LINE_BYTES + 1))


@dataclass(frozen=True)
class Fault:
    path: str
    line: int
    kind: str
    name: str
    advice: str


@dataclass(frozen=True)
class ChangedFile:
    path: str
    old_path: str | None


def is_checked_path(path: str) -> bool:
    parts = PurePath(path)
    return (
        parts.suffix in GRAMMAR_BY_SUFFIX
        and ".min." not in parts.name
        and SKIPPED_FOLDERS.isdisjoint(parts.parts[:-1])
    )


def is_readable_source(source: bytes) -> bool:
    return len(source) <= MAX_FILE_BYTES and not LONG_LINE.search(source)


def list_changed_files(repository: Repository, staged: bool) -> list[ChangedFile]:
    diff = ("diff", "--name-status", "-z", "-M", "--diff-filter=AMR", "--no-ext-diff",
            "--ignore-submodules=all")
    if staged:
        return parse_name_status(run_git(repository.root, *diff, "--cached", repository.base))
    with tempfile.TemporaryDirectory() as folder:
        index_copy = Path(folder) / "index"
        if repository.index.exists():
            shutil.copyfile(repository.index, index_copy)
        run_git(repository.root, "add", "--intent-to-add", "--all", index_file=str(index_copy))
        return parse_name_status(run_git(repository.root, *diff, repository.base, index_file=str(index_copy)))


def parse_name_status(output: bytes) -> list[ChangedFile]:
    fields = iter(os.fsdecode(output).split("\0")[:-1])
    changed_files = []
    for status in fields:
        path = next(fields)
        if status.startswith("R"):
            changed_files.append(ChangedFile(next(fields), path))
        else:
            changed_files.append(ChangedFile(path, path if status == "M" else None))
    return changed_files


def read_new_source(root: Path, path: str, staged: bool) -> bytes:
    if staged:
        return run_git(root, "cat-file", "blob", f":{path}")
    return (root / path).read_bytes()


def find_added_faults(repository: Repository, staged: bool) -> list[Fault]:
    root = repository.root
    allow_list = AllowList.read(root / ALLOW_FILE)
    faults = []
    for changed in list_changed_files(repository, staged):
        if not is_checked_path(changed.path) or (root / changed.path).is_symlink():
            continue
        source = read_new_source(root, changed.path, staged)
        if not is_readable_source(source):
            continue
        faulty = {}
        for declaration in find_declarations(changed.path, source):
            advice = find_fault(declaration)
            if advice and not allow_list.covers(declaration.name):
                faulty.setdefault((declaration.kind, declaration.name), (declaration.line, advice))
        if faulty and changed.old_path:
            old_source = run_git(root, "cat-file", "blob", f"{repository.base}:{changed.old_path}")
            old_names = {(old.kind, old.name) for old in find_declarations(changed.old_path, old_source)}
            faulty = {key: found for key, found in faulty.items() if key not in old_names}
        faults += [Fault(changed.path, line, kind, name, advice) for (kind, name), (line, advice) in faulty.items()]
    return sorted(faults, key=lambda fault: (fault.path, fault.line))
