"""Finds the bad names that the current change adds to a repository."""

import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path, PurePath

from check_naming.declared_names import GRAMMAR_BY_SUFFIX, find_declarations
from check_naming.naming_rules import AllowList, find_fault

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


def run_git(root: Path, *arguments: str, index_file: str | None = None) -> bytes:
    environment = {**os.environ, "GIT_OPTIONAL_LOCKS": "0"}
    if index_file:
        environment["GIT_INDEX_FILE"] = index_file
    return subprocess.run(
        ["git", *arguments], cwd=root, env=environment, stdout=subprocess.PIPE, check=True
    ).stdout


def find_base_tree(root: Path) -> str:
    head = subprocess.run(["git", "rev-parse", "-q", "--verify", "HEAD"], cwd=root, capture_output=True, text=True)
    return head.stdout.strip() or run_git(root, "hash-object", "-t", "tree", os.devnull).decode().strip()


def is_checked_path(path: str) -> bool:
    parts = PurePath(path)
    return (
        parts.suffix in GRAMMAR_BY_SUFFIX
        and ".min." not in parts.name
        and SKIPPED_FOLDERS.isdisjoint(parts.parts[:-1])
    )


def is_readable_source(source: bytes) -> bool:
    return len(source) <= MAX_FILE_BYTES and not LONG_LINE.search(source)


def list_changed_files(root: Path, base: str, staged: bool) -> list[ChangedFile]:
    diff = ("diff", "--name-status", "-z", "-M", "--diff-filter=AMR", "--no-ext-diff",
            "--ignore-submodules=all")
    if staged:
        return parse_name_status(run_git(root, *diff, "--cached", base))
    with tempfile.TemporaryDirectory() as folder:
        index_copy = Path(folder) / "index"
        index = Path(root, run_git(root, "rev-parse", "--git-path", "index").decode().strip())
        if index.exists():
            shutil.copyfile(index, index_copy)
        run_git(root, "add", "--intent-to-add", "--all", index_file=str(index_copy))
        return parse_name_status(run_git(root, *diff, base, index_file=str(index_copy)))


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


def find_added_faults(folder: Path, staged: bool) -> list[Fault]:
    root = Path(os.fsdecode(run_git(folder, "rev-parse", "--show-toplevel")).rstrip("\n"))
    base = find_base_tree(root)
    allow_list = AllowList.read(root / ALLOW_FILE)
    faults = []
    for changed in list_changed_files(root, base, staged):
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
            old_source = run_git(root, "cat-file", "blob", f"{base}:{changed.old_path}")
            old_names = {(old.kind, old.name) for old in find_declarations(changed.old_path, old_source)}
            faulty = {key: found for key, found in faulty.items() if key not in old_names}
        faults += [Fault(changed.path, line, kind, name, advice) for (kind, name), (line, advice) in faulty.items()]
    return sorted(faults, key=lambda fault: (fault.path, fault.line))
