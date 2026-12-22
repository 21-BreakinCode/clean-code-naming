"""The check-naming command: check, on, off, and the turn-end hook."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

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


def find_git_path(name: str) -> Path | None:
    found = subprocess.run(["git", "rev-parse", "--git-path", name], capture_output=True, text=True)
    return Path(found.stdout.rstrip("\n")).absolute() if found.returncode == 0 else None


def find_commit_hook() -> Path:
    hooks_folder = find_git_path("hooks")
    if hooks_folder is None:
        sys.exit("check-naming: this folder is not in a git repository.")
    return hooks_folder / "pre-commit"


def switch_on() -> None:
    hook = find_commit_hook()
    common_folder = subprocess.check_output(["git", "rev-parse", "--git-common-dir"], text=True).rstrip("\n")
    if hook.exists() and hook.read_text(errors="replace") != HOOK_TEXT:
        sys.exit(f"check-naming: {hook} already exists. Add this line to it: {HOOK_COMMAND}")
    if not hook.resolve().is_relative_to(Path(common_folder).resolve()):
        sys.exit(f"check-naming: git hooks live outside .git, in {hook.parent}. "
                 f"Add this line to its pre-commit hook: {HOOK_COMMAND}")
    project_root = Path(__file__).resolve().parents[2]
    if (project_root / "pyproject.toml").is_file():
        subprocess.run(["uv", "tool", "install", "-q", "--force", "--reinstall-package", "check-naming",
                        str(project_root)], check=True)
    hook.parent.mkdir(parents=True, exist_ok=True)
    hook.write_text(HOOK_TEXT)
    hook.chmod(0o755)
    print(f"check-naming is on for this repository. Hook: {hook}")


def switch_off() -> None:
    hook = find_commit_hook()
    if not hook.exists():
        print("check-naming is already off for this repository.")
        return
    if hook.read_text(errors="replace") != HOOK_TEXT:
        sys.exit(f"check-naming: {hook} is not the hook that check-naming wrote. Remove this line by hand: {HOOK_COMMAND}")
    hook.unlink()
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

    merge_head = find_git_path("MERGE_HEAD")
    if merge_head is None:
        sys.exit("check-naming: this folder is not in a git repository.")
    if staged and merge_head.exists():
        return
    faults = find_added_faults(Path.cwd(), staged)
    if faults:
        sys.exit(format_faults(faults))


def note_turn_end() -> None:
    event = json.load(sys.stdin)
    if event.get("stop_hook_active"):
        return
    os.chdir(event["cwd"])
    hooks_folder = find_git_path("hooks")
    if hooks_folder is None:
        return
    hook = hooks_folder / "pre-commit"
    if not hook.is_file() or HOOK_COMMAND not in hook.read_text(errors="replace"):
        return

    from check_naming.git_changes import find_added_faults

    faults = find_added_faults(Path.cwd(), staged=False)
    noted_file = find_git_path("check-naming-noted")
    noted = set(noted_file.read_text().splitlines()) if noted_file.exists() else set()
    noted_file.write_text("".join(f"{fault.kind} {fault.name}\n" for fault in faults))
    unseen = [fault for fault in faults if f"{fault.kind} {fault.name}" not in noted]
    if unseen:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "Stop", "additionalContext": format_faults(unseen)}}))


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
