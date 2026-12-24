---
name: check-naming
description: Check the names that the current change adds, silence the end-of-turn check in this repository (off), or also check each git commit here (on).
argument-hint: "[on | off]"
disable-model-invocation: true
allowed-tools: Bash(env -u UV_PROJECT_ENVIRONMENT -u UV_LOCKED -u UV_PYTHON uv run *)
---

Run this command in the user's repository:

```sh
env -u UV_PROJECT_ENVIRONMENT -u UV_LOCKED -u UV_PYTHON uv run -q --frozen --no-dev --project "${CLAUDE_PLUGIN_ROOT}" check-naming $ARGUMENTS
```

- **No output:** all new names pass. Say so in one line.
- **A list of names:** rename each one and its uses, then run the command again. If a name is right as it is, ask the user before you add it to `.check-naming-allow`.
- **After `on` or `off`:** report the line it printed.
