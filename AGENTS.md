# AGENTS.md — EnvGuard

Instructions for automated coding agents (including OpenAI Codex) and contributors working on this repository.

## Project Goal
Zero-runtime-dependency Python 3.10+ CLI, checkout-scoped GitHub Action, pre-commit hook, and local VS Code extension for validating `.env` files without leaking secret values.

## Verification Commands
Run all applicable checks before opening or approving a PR:
- Python tests: `python -m unittest discover -v`
- VS Code extension tests: `npm test`
- CLI smoke check: `python -m envguard validate --env examples/demo.env --schema examples/schema.json --strict --fail-on-extra --json`

## Hard Invariants
- Never print, log, or include raw `.env` values, source lines, or schema values in error messages or JSON reports.
- Keep the Python runtime standard-library-only (zero third-party runtime dependencies).
- Keep `action_runner.py` strictly checkout-scoped (`resolved.is_relative_to(root)` and regular files only).
- Use synthetic placeholder fixtures in all tests, issues, and PR descriptions; never commit real `.env` files or tokens.
- Preserve exit codes: `0` success, `1` validation/diff failure, `2` usage/input/execution error.
- For integer validation, accept only ASCII decimal digits (`[+-]?[0-9]+`).

## Release Notes
- Do not modify PyPI version (`pyproject.toml`) or VS Code extension version (`package.json`) without an explicit release task.
- Publish PyPI releases only through `.github/workflows/publish.yml` via Trusted Publishing.
