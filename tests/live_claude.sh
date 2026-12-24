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

check_fresh_repository() {
  local repository="$work_folder/fresh"
  git init -q "$repository"
  ask_claude "$repository" "$work_folder/fresh-1.jsonl" "$request"
  expect "a fresh repository gets the turn-end note" grep -qF "$note_text" "$work_folder/fresh-1.jsonl"
  grep -F "$note_text" "$work_folder/fresh-1.jsonl" | head -1 | cut -c1-700
  echo "a.py after the note: $(grep -h '^def' "$repository/a.py")"
  expect "no git hook in a fresh repository" test ! -e "$repository/.git/hooks/pre-commit"
  printf 'def user_total():\n    return 1\n' >"$repository/b.py"
  ask_claude "$repository" "$work_folder/fresh-2.jsonl" "/clean-code-naming:check-naming"
  expect "slash command reports user_total" grep -qF "b.py:1 $note_text" "$work_folder/fresh-2.jsonl"
}

check_off() {
  local repository="$work_folder/off"
  git init -q "$repository"
  ask_claude "$repository" "$work_folder/off-1.jsonl" "/clean-code-naming:check-naming off"
  ask_claude "$repository" "$work_folder/off-2.jsonl" "$request"
  expect "the file holds user_total" grep -q "def user_total" "$repository/a.py"
  expect "no note after 'off'" lacks_note "$work_folder/off-2.jsonl"
}

check_on() {
  local repository="$work_folder/on"
  git init -q "$repository"
  ask_claude "$repository" "$work_folder/on.jsonl" "/clean-code-naming:check-naming on"
  expect "slash command 'on' creates the git hook" grep -q "check-naming check --staged" "$repository/.git/hooks/pre-commit"
}

jobs=()
for check in fresh_repository off on; do
  "check_$check" >"$work_folder/$check.txt" 2>&1 &
  jobs+=("$!")
done
failed=0
for job in "${jobs[@]}"; do wait "$job" || failed=1; done
cat "$work_folder"/{fresh_repository,off,on}.txt
exit "$failed"
