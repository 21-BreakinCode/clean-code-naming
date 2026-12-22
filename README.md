# clean-code-naming

Flags badly named functions and variables that a change adds, for coding agents and for you.

It checks only new names, so old code stays quiet. No model judges a name: tree-sitter finds the names, and a word list checks them. When all names pass, it prints nothing and costs no tokens.

```
agent ends turn ─┐
git commit ──────┼─▶ check-naming ─┬─ all pass ─▶ no output
/check-naming ───┘                 └─ bad name ─▶ one line per name
```

## Start

You need [uv](https://docs.astral.sh/uv/). Load the plugin from a clone:

```sh
claude --plugin-dir /path/to/clean-code-naming
```

Then switch it on in each repository that you want checked:

| Command | What it does |
|---|---|
| `/clean-code-naming:check-naming on` | Installs the `check-naming` command and adds the git hook |
| `/clean-code-naming:check-naming` | Checks the current change now |
| `/clean-code-naming:check-naming off` | Removes the git hook |

After a plugin update, run `on` again. It updates the installed command.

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
