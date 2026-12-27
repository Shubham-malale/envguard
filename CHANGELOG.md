# Changelog

All notable changes to EnvGuard are documented in this file.

## [Unreleased]

## [0.4.0] - 2026-12-27

- Added an editable browser demo and downloadable CLI-tested starter pairs for Web APIs, queue workers and Vite frontends.

- Added `envguard sync` to preview configuration drift and append missing key names locally. It never imports example values and reports empty settings until they are filled.

- Accept shell-style `export KEY=value` lines across the GitHub Action, Matrix and VS Code when explicitly enabled. Strict duplicate detection still covers mixed forms.
- Add optional Matrix issue counts for schema and key comparisons. Relative fixture paths now work from outside the checkout.
- Update the setup guide and include all integration tests in the contributor test command.

## [0.3.4] - 2026-12-25

- Aligned the Python package and VS Code extension at version 0.3.4. This release includes the ASCII integer checks, schema permission fix, improved editor ranges and optional CLI support for export prefixes.
- Updated the README and GitHub Pages examples for v0.3.4 and GitHub Actions v7.

## [0.3.3] - 2026-12-25

- Added opt-in `--allow-export` flag on `validate`, `diff`, and `init` to accept shell-style `export KEY=value` lines without leaking values in error messages.
- Updated GitHub Actions workflows via Dependabot (`actions/checkout`, `setup-python`, `setup-node`, `upload-artifact` v7).

## [0.3.2] - 2026-12-25

- Added `.pre-commit-hooks.yaml` (`envguard-validate`, `envguard-diff`), `AGENTS.md`, and `.github/dependabot.yml`.
- Enforced strict ASCII decimal digits for `int` validation and preserved readable schema permissions during `init --force`.
- Improved VS Code diagnostics to highlight the full key or malformed line span (`issueRange`).
- Added `python`/`python3` fallback in `action.yml` and upgraded `.github/workflows/publish.yml` to build and verify distributions cleanly from `main`.
- Added `envguard_matrix.py` for checking multiple fixtures in one run (source add-on; see `MATRIX.md`).
- Added Contributor Covenant Code of Conduct, Changelog, and structured GitHub Issue Forms.
- Aligned README GitHub Action example commit SHA to `v0.3.1`.

## [0.3.1] - 2026-12-25

- GitHub Action release bundling the Python CLI for checkout-scoped `validate` and `diff` checks (requires Python 3.10+ on the runner; no `pip install` needed).
- Updated VS Code extension installation and testing documentation.

## [0.3.0] - 2026-12-19

- Added opt-in schema type inference (`init --infer`).
- Published VS Code extension (`Shubham-malale.envguard-local-checks`) and offline VSIX with SHA-256 checksums.
- Published Python CLI package `envguard-dotenv-check==0.3.0` on PyPI.
