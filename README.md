# clean-code-naming

Flags badly named functions and variables that a change adds, for coding agents and for you.

It checks only new names, so old code stays quiet. No model judges a name: tree-sitter finds the names, and a word list checks them. When all names pass, it prints nothing and costs no tokens.

```
agent ends turn ─┐
/check-naming ───┼─▶ check-naming ─┬─ all pass ─▶ no output
git commit ──────┘                 └─ bad name ─▶ one line per name
(only after "on")
```

## Install

You need [Claude Code](https://code.claude.com/docs), git and [uv](https://docs.astral.sh/uv/).

Install the plugin from the `21-cc-plugins` marketplace:

```sh
claude plugin marketplace add 21-BreakinCode/cc-plugins
claude plugin install clean-code-naming@21-cc-plugins
```

Then start a new Claude Code session. The end-of-turn check is now on in every git repository, and you type no command. The first check after an install or an update takes a few seconds, because uv prepares the checker.

To silence one repository, type this in it:

```
/clean-code-naming:check-naming off
```

## Stop commits too

The plugin does not touch your commits by itself. To also stop each commit that adds a bad name, type this in the repository:

```
/clean-code-naming:check-naming on
```

This installs the `check-naming` command on your computer and adds a git hook to the repository. If the repository already has a `pre-commit` hook, `on` leaves it as it is and prints the line to add to it.

## Update

```sh
claude plugin marketplace update 21-cc-plugins
claude plugin update clean-code-naming@21-cc-plugins
```

Then restart Claude Code. If you use the git hook, also type `/clean-code-naming:check-naming on` in one repository that has it. The git hooks use the installed command, and only `on` updates it. All your repositories share that command, so once is enough.

## Uninstall

If you never typed `on`, only step 3 applies.

1. In each repository where you typed `on`, type `/clean-code-naming:check-naming off`.
2. Remove the command: `uv tool uninstall check-naming`.
3. Remove the plugin: `claude plugin uninstall clean-code-naming@21-cc-plugins`.

## Use

| Command | What it does |
|---|---|
| `/clean-code-naming:check-naming` | Checks the current change now |
| `/clean-code-naming:check-naming off` | Silences the end-of-turn check in this repository and its worktrees, and removes the git hook |
| `/clean-code-naming:check-naming on` | Adds the git hook, and ends an earlier `off` |

`off` creates the file `.git/info/check-naming-off`. To end `off` without the git hook, delete that file.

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

The check does not read parameters, loop variables or destructuring. It skips minified files, `vendor`, `dist` and `node_modules` folders, files over 300 KB, and files with a line over 2,000 characters. The end-of-turn check also skips a change of more than 1,000 source files, so a turn does not wait for it.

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
claude --plugin-dir .        # load the plugin from a clone, for one session
uv run pytest
uv run python tests/measure_budget.py
uv run python tests/measure_noise.py <repository>...
bash tests/live_claude.sh   # real Claude sessions, costs tokens
```

The verb list comes from WordNet 3.0. Its license is in `src/check_naming/words/LICENSE-wordnet`.
