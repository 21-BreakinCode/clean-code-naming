# clean-code-naming

Flags badly named functions and variables that a change adds, for coding agents and for you.

It checks only new names, so old code stays quiet. No model judges a name: tree-sitter finds the names, and a word list checks them. When all names pass, it prints nothing and costs no tokens.

```
agent ends turn ─┐
git commit ──────┼─▶ check-naming ─┬─ all pass ─▶ no output
/check-naming ───┘                 └─ bad name ─▶ one line per name
```

## Install

You need [Claude Code](https://code.claude.com/docs), git, [uv](https://docs.astral.sh/uv/), and read access to this private repository.

**1. Get the plugin.** Clone it, and load it when you start Claude Code:

```sh
git clone https://github.com/21-BreakinCode/clean-code-naming.git ~/clean-code-naming
claude --plugin-dir ~/clean-code-naming
```

`--plugin-dir` loads the plugin for one session. Pass it each time you start Claude Code.

The plugin is not in the `21-cc-plugins` marketplace yet. After it is listed there, these commands install it for every session:

```sh
claude plugin marketplace add 21-BreakinCode/cc-plugins
claude plugin install clean-code-naming@21-cc-plugins
```

**2. Switch it on.** Nothing is checked until you do this. In Claude Code, inside each repository that you want checked, type:

```
/clean-code-naming:check-naming on
```

This installs the `check-naming` command on your computer and adds a git hook to the repository. If the repository already has a `pre-commit` hook, `on` changes nothing and prints the line to add to it.

## Update

| Installed from | Get the new version |
|---|---|
| A clone | `git -C ~/clean-code-naming pull` |
| The marketplace | `claude plugin marketplace update 21-cc-plugins`, then `claude plugin update clean-code-naming@21-cc-plugins` |

Then restart Claude Code, and type `/clean-code-naming:check-naming on` in one repository that is switched on. The git hooks and the turn-end check use the installed command, and only `on` updates it. All your repositories share that command, so once is enough.

## Uninstall

1. In each repository that is switched on, type `/clean-code-naming:check-naming off`.
2. Remove the command: `uv tool uninstall check-naming`.
3. Delete the clone, or run `claude plugin uninstall clean-code-naming@21-cc-plugins`.

## Use

| Command | What it does |
|---|---|
| `/clean-code-naming:check-naming` | Checks the current change now |
| `/clean-code-naming:check-naming on` | Switches the check on for this repository |
| `/clean-code-naming:check-naming off` | Removes the git hook, which also stops the turn-end check |

The git hook works without an agent. If `check-naming` is not installed, the hook prints one line and lets the commit pass.

## Rules

| Rule | Bad | Good |
|---|---|---|
| A function starts with a verb | `user_total` | `count_users` |
| A variable is not vague | `tmp`, `data`, `obj`, `val` | `unsaved_cart` |
| A variable does not end in a counter | `plan2` | `approved_plan` |

These names pass:

- Functions that start with `is`, `has`, `can`, `should`, `will`, `did`, `was`, `are`, `to`, `from`, `on`, `with`, `as`, `by`, `new`, `main`, `test`, `before` or `after`.
- Constructors, properties, Python dunder methods, and JavaScript or TypeScript functions that start with a capital, such as React components.
- Technical words such as `sha256` and `utf8`, and the coordinates `x`, `y` and `z` with a number from 0 to 3.
- Names that came in from the other branch of a merge.

The check does not read parameters, loop variables or destructuring. It skips minified files, `vendor`, `dist` and `node_modules` folders, files over 300 KB, and files with a line over 2,000 characters.

The verb rule is strict. In 7 real repositories it flags about 30% of the existing functions, and many of them are noun names such as `repo_roots`.

## Allow a name

Add it to `.check-naming-allow` in the root of the repository, one name or wildcard per line:

```
# shell functions of this project share a prefix
ar_*
repo_roots
```

## Develop

```sh
uv run pytest
uv run python tests/measure_budget.py
uv run python tests/measure_noise.py <repository>...
bash tests/live_claude.sh   # real Claude sessions, costs tokens
```

The verb list comes from WordNet 3.0. Its license is in `src/check_naming/words/LICENSE-wordnet`.
