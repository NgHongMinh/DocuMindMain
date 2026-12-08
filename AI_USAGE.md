# AI usage

This project uses AI coding assistants (currently [Claude Code](https://claude.com/claude-code)).
This document explains how they are used and, more importantly, how their output is checked.
AI output is treated like a pull request from a new contributor: useful, but never trusted
without review.

## Principles

1. **The human owns the design.** Architecture, data model and API decisions are made by the
   maintainer. The assistant may propose options; it does not decide.
2. **Every generated change is reviewed line by line** before it is committed.
3. **Every generated change is verified by tools**, not by reading alone: lint, strict type
   checking and tests must pass.
4. **Core logic must be explainable.** If the maintainer cannot explain why a piece of code is
   correct, it is rewritten or removed.
5. **Mistakes are recorded.** When the assistant gets something wrong, the log below says what
   it was and how it was caught.

## Typical uses

| Use | Example |
|---|---|
| Scaffolding | Project layout, configuration files, boilerplate modules |
| Tests | Proposing test cases, including edge cases |
| Refactoring | Simplifying code while keeping behaviour (checked by tests) |
| Review | A second pair of eyes on a diff before committing |

## Verification checklist

Applied to every AI-assisted change:

- [ ] `uv run ruff check` and `uv run ruff format --check` pass
- [ ] `uv run mypy` passes (strict mode)
- [ ] `uv run pytest` passes; new behaviour has tests
- [ ] Dependencies added by the assistant are justified and exist on PyPI under the expected name
- [ ] No secrets, credentials or personal data in the change

## Log

| Date | Change | AI contribution | How it was verified | Issues found |
|---|---|---|---|---|
| 2026-12-07 | Project scaffold: `pyproject.toml`, tool configuration, repository hygiene files, README, package skeleton, smoke test | Generated the files from the maintainer's specification | `ruff`, `mypy --strict` and `pytest --cov` run clean; maintainer review pending | `uv init` put the author's e-mail address into `pyproject.toml`; removed (name only) to avoid publishing it in package metadata |
