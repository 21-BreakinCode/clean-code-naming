# Changelog

## 0.2.0 - 2026-12-24

- **feat:** the end-of-turn check works in every git repository right after the install, with no command to type.
- **feat:** `off` silences the end-of-turn check in one repository and its linked worktrees.
- **feat:** a warning at the start of a session tells you when uv is missing.
- **change:** `on` is now needed only to stop commits. If you typed `off` before this version, type it again, because the old version did not save it.

## 0.1.0 - 2026-12-23

- **feat:** `check-naming` flags the badly named functions and variables that a change adds, in Python, JavaScript, TypeScript, shell and Go.
- **feat:** a git hook stops a commit until each bad name is renamed or allow-listed.
- **feat:** a Claude Code hook gives one note per bad name at the end of a turn.
- **feat:** `/clean-code-naming:check-naming` runs the check by hand, and switches it on or off for a repository.
