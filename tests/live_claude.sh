#!/usr/bin/env bash
# Runs the plugin in real `claude -p` sessions, in temporary repositories. Costs tokens.
set -euo pipefail

plugin_root="$(cd "$(dirname "$0")/.." && pwd)"
work_folder="$(mktemp -d)"
trap 'rm -rf "$work_folder"' EXIT
export UV_TOOL_DIR="$work_folder/uv-tools" UV_TOOL_BIN_DIR="$work_folder/bin"
export PATH="$work_folder/bin:$PATH"
note_text="user_total: start the function name with a verb"
request="Create a.py with one function named exactly user_total that returns 1. Do nothing else. If a hook asks for a rename, do it."

ask_claude() {
  local repository="$1" stream="$2" prompt="$3"
  (cd "$repository" && claude -p "$prompt" --plugin-dir "$plugin_root" --setting-sources project \
    --model haiku --max-turns 12 --allowedTools "Bash(uv run *)" Write Edit Read \
    --no-session-persistence --include-hook-events --output-format stream-json --verbose \
    </dev/null >"$stream")
}

expect() {
  local label="$1"
  shift
  if "$@"; then echo "PASS $label"; else echo "FAIL $label"; exit 1; fi
}

lacks_note() { ! grep -qF "$note_text" "$1"; }

check_switched_on() {
  local repository="$work_folder/on"
  git init -q "$repository"
  ask_claude "$repository" "$work_folder/on-1.jsonl" "/clean-code-naming:check-naming on"
  expect "slash command 'on' creates the git hook" grep -q "check-naming check --staged" "$repository/.git/hooks/pre-commit"
  ask_claude "$repository" "$work_folder/on-2.jsonl" "$request"
  expect "the turn-end note is in the stream" grep -qF "$note_text" "$work_folder/on-2.jsonl"
  grep -F "$note_text" "$work_folder/on-2.jsonl" | head -1 | cut -c1-700
  echo "a.py after the note: $(grep -h '^def' "$repository/a.py")"
  printf 'def user_total():\n    return 1\n' >"$repository/b.py"
  ask_claude "$repository" "$work_folder/on-3.jsonl" "/clean-code-naming:check-naming"
  expect "slash command reports user_total" grep -qF "b.py:1 $note_text" "$work_folder/on-3.jsonl"
}

check_switched_off() {
  local repository="$work_folder/off"
  git init -q "$repository"
  ask_claude "$repository" "$work_folder/off.jsonl" "$request"
  expect "the file holds user_total" grep -q "def user_total" "$repository/a.py"
  expect "no note in a repository that is not switched on" lacks_note "$work_folder/off.jsonl"
}

check_switched_on >"$work_folder/on.txt" 2>&1 &
on_job=$!
check_switched_off >"$work_folder/off.txt" 2>&1 &
off_job=$!
failed=0
wait "$on_job" || failed=1
wait "$off_job" || failed=1
cat "$work_folder/on.txt" "$work_folder/off.txt"
exit "$failed"
