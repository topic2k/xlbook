# AI Commit Message Instructions

Commit messages for this project follow the **Conventional Commits** specification.

## Format

```
<type>(<scope>): <short summary>

[optional body]

[optional footer]
```

- **Subject line**: max 72 characters, imperative mood, no trailing period, lowercase after the colon.
- **Body** (optional): wrap at 72 characters, explain *what* and *why*, not *how*.
- **Footer** (optional): reference issues (`Closes #123`) or breaking changes (`BREAKING CHANGE: ...`).

Changes should be visible separated into two sections:
- User-visible changes (features, bug fixes, performance improvements)
- Internal changes (refactoring, tests, documentation, build scripts, tooling, CI, dependency bumps)

## Types

| Type       | When to use                                                  |
|------------|--------------------------------------------------------------|
| `feat`     | New feature or user-visible enhancement                      |
| `fix`      | Bug fix                                                      |
| `refactor` | Code restructuring without behaviour change                  |
| `perf`     | Performance improvement                                      |
| `test`     | Adding or updating tests                                     |
| `docs`     | Documentation only                                           |
| `style`    | Formatting, whitespace, missing semicolons — no logic change |
| `chore`    | Build scripts, tooling, CI, dependency bumps                 |
| `chore(deps)` | Dependency updates (used by Dependabot)                 |
| `chore(deps-dev)` | Dev-dependency updates (used by Dependabot)         |
| `security` | Security-related fixes or dependency updates                 |
| `revert`   | Reverts a previous commit                                    |

## Scopes (common)

Use the module or subsystem name as scope, e.g.:

- `parser`, `serial`, `gui`, `config`, `db`, `tuf`, `tray`
- Device names: `nf3000`, `iq8`, `morley`, `telenot`, `abi`, `hekatron`
- `deps`, `deps-dev` (Dependabot)

Scope is optional but encouraged for non-trivial changes.

## Examples

```
feat(parser): add support for Hekatron Integral event codes
fix(gui): correct column index mapping in _visible_to_model
refactor(db): replace eval() with ast.literal_eval in config loader
chore(deps): bump pyinstaller from 6.3 to 6.4
docs: update CHANGELOG for v0.18.0
test(iq8): add smoke test for all-events log file
```

## Language

Write commit messages in **German**.
