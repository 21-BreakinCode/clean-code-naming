"""Measures the output size and the run time of a clean run and of a run with 50 bad names."""

import json
import os
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

COMMAND = str(Path(sys.executable).parent / "check-naming")
PLUGIN_ROOT = Path(__file__).parents[1]
TURN_END_HOOK = json.loads((PLUGIN_ROOT / "hooks/hooks.json").read_text())["hooks"]["Stop"][0]["hooks"][0]["command"]
BAD_NAMES = [f"user_total_{letter}{other}" for letter in "abcde" for other in "abcdefghij"]
WARM_RUNS = 10
MAX_LINES = 12
MAX_MEDIAN_SECONDS = 1


def run(folder, *command, stdin=None):
    environment = {**os.environ, "CLAUDE_PLUGIN_ROOT": str(PLUGIN_ROOT)}
    return subprocess.run(command, cwd=folder, env=environment, input=stdin, capture_output=True, text=True)


def check(folder):
    return run(folder, COMMAND, "check")


def end_turn(folder):
    return run(folder, "sh", "-c", TURN_END_HOOK, stdin=json.dumps({"cwd": str(folder), "stop_hook_active": False}))


def check_name_lines(label, text):
    header, *name_lines, last_line = text.splitlines()
    print(f"{label}: {len(text.splitlines())} lines, {len(text.encode())} bytes")
    print(text)
    assert len(text.splitlines()) <= MAX_LINES
    for line, name in zip(name_lines, BAD_NAMES, strict=False):
        assert line.startswith(f"bad.py:{BAD_NAMES.index(name) + 1} {name}: "), line
    assert last_line == f"{len(BAD_NAMES) - len(name_lines)} more not shown"


def main():
    with tempfile.TemporaryDirectory() as temporary:
        folder = Path(temporary).resolve()
        subprocess.run(["git", "init", "-q", str(folder)], check=True)
        for number in range(20):
            suffix = (".py", ".js", ".ts", ".sh", ".go")[number % 5]
            source = {
                ".py": "def count_users():\n    total = 1\n", ".js": "function countUsers() { const total = 1; }\n",
                ".ts": "function countUsers(): void { const total = 1; }\n", ".sh": "count_users() {\n  total=1\n}\n",
                ".go": "package a\n\nfunc countUsers() {\n\ttotal := 1\n}\n",
            }[suffix]
            (folder / f"good{number}{suffix}").write_text(source * (1 if suffix == ".go" else 50))

        for label, clean in (("check, clean", check(folder)), ("turn end, clean", end_turn(folder))):
            print(f"{label}: exit {clean.returncode}, {len(clean.stdout + clean.stderr)} bytes")
            assert clean.returncode == 0 and clean.stdout + clean.stderr == "", f"{label} is not silent"

        for label, action in (("check", lambda: check(folder)), ("turn end", lambda: end_turn(folder))):
            seconds = []
            for _ in range(WARM_RUNS):
                started = time.perf_counter()
                action()
                seconds.append(time.perf_counter() - started)
            median = statistics.median(seconds)
            print(f"{label}, 20 changed files: median {median:.3f} s, slowest {max(seconds):.3f} s, load {os.getloadavg()[0]:.1f}")
            assert median < MAX_MEDIAN_SECONDS, f"{label} is too slow"

        (folder / "bad.py").write_text("".join(f"def {name}(): pass\n" for name in BAD_NAMES))
        check_name_lines("check, 50 bad names", check(folder).stderr)
        note = json.loads(end_turn(folder).stdout)["hookSpecificOutput"]["additionalContext"]
        check_name_lines("turn end, 50 bad names", note)


main()
