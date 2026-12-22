"""Asks git about the repository in one call, because each git start costs time."""

import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

PATHS_IN_GIT_FOLDER = ("index", "MERGE_HEAD", "hooks", "check-naming-noted")


def run_git(root: Path, *arguments: str, index_file: str | None = None, stdin: bytes = b"") -> bytes:
    environment = {**os.environ, "GIT_OPTIONAL_LOCKS": "0"}
    if index_file:
        environment["GIT_INDEX_FILE"] = index_file
    return subprocess.run(
        ["git", *arguments], cwd=root, env=environment, input=stdin, stdout=subprocess.PIPE, check=True
    ).stdout


def read_blob(root: Path, revision: str, path: str) -> bytes | None:
    found = subprocess.run(["git", "cat-file", "blob", f"{revision}:{path}"], cwd=root, capture_output=True)
    return found.stdout if found.returncode == 0 else None


@dataclass(frozen=True)
class Repository:
    root: Path
    index: Path
    merge_head_file: Path
    hooks_folder: Path
    noted_file: Path
    base: str

    def read_merge_heads(self) -> list[str]:
        return self.merge_head_file.read_text().split() if self.merge_head_file.exists() else []


def find_repository(folder: Path) -> Repository | None:
    path_options = [option for name in PATHS_IN_GIT_FOLDER for option in ("--git-path", name)]
    answer = subprocess.run(
        ["git", "rev-parse", "--show-toplevel", *path_options, "HEAD"], cwd=folder, capture_output=True
    )
    lines = os.fsdecode(answer.stdout).splitlines()
    if len(lines) != len(PATHS_IN_GIT_FOLDER) + 2:
        return None
    root, *paths, head = lines
    has_commit = answer.returncode == 0
    base = head if has_commit else run_git(folder, "hash-object", "-t", "tree", os.devnull).decode().strip()
    return Repository(Path(root), *(folder.absolute() / path for path in paths), base)
