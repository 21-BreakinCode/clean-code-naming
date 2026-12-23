# Changelog

## 0.1.0 - 2026-12-23

- **feat:** `check-naming` flags the badly named functions and variables that a change adds, in Python, JavaScript, TypeScript, shell and Go.
- **feat:** a git hook stops a commit until each bad name is renamed or allow-listed.
- **feat:** a Claude Code hook gives one note per bad name at the end of a turn.
- **feat:** `/clean-code-naming:check-naming` runs the check by hand, and switches it on or off for a repository.
