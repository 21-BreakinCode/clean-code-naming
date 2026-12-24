"""The check-naming command: check, on, off, and the turn-end hook."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from check_naming.repository import Repository, find_repository

HOOK_COMMAND = "check-naming check --staged"
HOOK_TEXT = f"""#!/bin/sh
# Written by check-naming on. Removed by check-naming off.
PATH="$PATH:$HOME/.local/bin"
if ! command -v check-naming >/dev/null 2>&1; then
  echo "check-naming is not installed, so this commit was not checked. Run /check-naming on." >&2
  exit 0
fi
exec {HOOK_COMMAND}
"""
MAX_LISTED_NAMES = 10
MAX_TURN_END_FILES = 1_000


def find_repository_or_exit() -> Repository:
    repository = find_repository(Path.cwd())
    if repository is None:
        sys.exit("check-naming: this folder is not in a git repository.")
    return repository


def switch_on() -> None:
    repository = find_repository_or_exit()
    repository.off_marker.unlink(missing_ok=True)
    hook = repository.hooks_folder / "pre-commit"
    common_folder = subprocess.check_output(["git", "rev-parse", "--git-common-dir"], text=True).rstrip("\n")
    if hook.exists() and hook.read_text(errors="replace") != HOOK_TEXT:
        sys.exit(f"check-naming: the turn-end check is on, but {hook} already exists, so commits are not checked. "
                 f"Add this line to it: {HOOK_COMMAND}")
    if not hook.resolve().is_relative_to(Path(common_folder).resolve()):
        sys.exit("check-naming: the turn-end check is on, but commits are not checked, because the git hooks "
                 f"live outside .git, in {hook.parent}. Add this line to its pre-commit hook: {HOOK_COMMAND}")
    project_root = Path(__file__).resolve().parents[2]
    if (project_root / "pyproject.toml").is_file():
        subprocess.run(["uv", "tool", "install", "-q", "--force", "--reinstall-package", "check-naming",
                        str(project_root)], check=True)
    hook.parent.mkdir(parents=True, exist_ok=True)
    hook.write_text(HOOK_TEXT)
    hook.chmod(0o755)
    print(f"check-naming is on for this repository. Hook: {hook}")


def switch_off() -> None:
    repository = find_repository_or_exit()
    repository.off_marker.parent.mkdir(exist_ok=True)
    repository.off_marker.touch()
    hook = repository.hooks_folder / "pre-commit"
    hook_text = hook.read_text(errors="replace") if hook.exists() else ""
    if hook_text == HOOK_TEXT:
        hook.unlink()
    elif HOOK_COMMAND in hook_text:
        sys.exit(f"check-naming: the turn-end check is off, but {hook} still checks each commit. "
                 f"Remove this line from it by hand: {HOOK_COMMAND}")
    print("check-naming is off for this repository.")


def format_faults(faults) -> str:
    lines = [f"check-naming: {len(faults)} new {'name' if len(faults) == 1 else 'names'} to fix. "
             "Rename each, or add it to .check-naming-allow."]
    for fault in faults[:MAX_LISTED_NAMES]:
        path = fault.path if fault.path.isprintable() else ascii(fault.path)
        lines.append(f"{path}:{fault.line} {fault.name}: {fault.advice}")
    if len(faults) > MAX_LISTED_NAMES:
        lines.append(f"{len(faults) - MAX_LISTED_NAMES} more not shown")
    return "\n".join(lines)


def check(staged: bool) -> None:
    from check_naming.git_changes import find_added_faults

    repository = find_repository_or_exit()
    faults = find_added_faults(repository, staged)
    if faults:
        sys.exit(format_faults(faults))


def note_turn_end() -> None:
    event = json.load(sys.stdin)
    if event.get("stop_hook_active"):
        return
    folder = Path(event["cwd"])
    repository = find_repository(folder) if folder.is_dir() else None
    if repository is None or repository.off_marker.exists():
        return

    from check_naming.git_changes import TooManyFilesError, find_added_faults

    try:
        faults = find_added_faults(repository, staged=False, max_files=MAX_TURN_END_FILES)
    except TooManyFilesError:
        return
    noted_file = repository.noted_file
    noted_text = noted_file.read_text() if noted_file.exists() else ""
    unseen = [fault for fault in faults if f"{fault.kind} {fault.name}" not in noted_text.splitlines()]
    if unseen:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "Stop", "additionalContext": format_faults(unseen)}}))
    found_text = "".join(f"{fault.kind} {fault.name}\n" for fault in faults)
    if found_text != noted_text and os.access(noted_file.parent, os.W_OK):
        noted_file.write_text(found_text)


def main() -> None:
    parser = argparse.ArgumentParser(prog="check-naming", description=__doc__)
    parser.add_argument("action", nargs="?", default="check", choices=["check", "on", "off", "turn-end"])
    parser.add_argument("--staged", action="store_true", help="check the staged change only")
    arguments = parser.parse_args()
    match arguments.action:
        case "check":
            check(arguments.staged)
        case "on":
            switch_on()
        case "off":
            switch_off()
        case "turn-end":
            note_turn_end()
