# EnvGuard

[![Tests](https://github.com/Shubham-malale/envguard/actions/workflows/tests.yml/badge.svg)](https://github.com/Shubham-malale/envguard/actions/workflows/tests.yml)
[![PyPI](https://img.shields.io/pypi/v/envguard-dotenv-check?label=PyPI)](https://pypi.org/project/envguard-dotenv-check/)
[![VS Code Marketplace](https://img.shields.io/visual-studio-marketplace/v/Shubham-malale.envguard-local-checks?label=VS%20Code)](https://marketplace.visualstudio.com/items?itemName=Shubham-malale.envguard-local-checks)
[![Release](https://img.shields.io/github/v/release/Shubham-malale/envguard?label=Action%20Release)](https://github.com/Shubham-malale/envguard/releases/latest)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](https://github.com/Shubham-malale/envguard/blob/main/LICENSE)

**Check .env files before deployment.** Detect missing keys, duplicate definitions and invalid settings locally or in CI. The Python CLI has no runtime dependencies. Reports omit values but can include key names and paths.

[**Try the interactive demo**](https://shubham-malale.github.io/envguard/#playground) · [Download starter kits](https://shubham-malale.github.io/envguard/#kits) · [Install the CLI](#install-the-cli) · [GitHub Action](#github-action) · [VS Code](#vs-code-extension)

## Start in a real project

| Your starting point | What to use |
| --- | --- |
| No example files yet | Download the [Web API](https://shubham-malale.github.io/envguard/envguard-api.zip), [queue worker](https://shubham-malale.github.io/envguard/envguard-worker.zip) or [Vite frontend](https://shubham-malale.github.io/envguard/envguard-frontend.zip) ZIP |
| A tracked .env.example | [Choose Template](https://shubham-malale.github.io/envguard/#ci) to compare key names against a sanitized ci.env |
| A JSON schema | [Choose Schema](https://shubham-malale.github.io/envguard/#ci) to check ci.env against .env.schema.json |
| Checks before every commit | [Install the pre-commit hook](#pre-commit-hook) |

Each ZIP includes two synthetic files, a pull request workflow and SETUP.md. Extract it into an empty directory first. In a fresh Python 3.10+ virtual environment, run these commands from that directory.

~~~sh
python -m pip install envguard-dotenv-check==0.3.4
envguard validate --env demo.env --schema schema.json --strict --fail-on-extra --json
~~~

The check exits 0. Add `EXTRA_SETTING=test` to demo.env for exit 1. Remove it and verify exit 0 again. Adapt the schema and dummy data to your project. Review and merge the files on a branch, including the hidden `.github/workflows/envguard.yml`. Keep private settings out of Git. The workflow checks the committed fixture on pull requests.

**Trying this with your stack?** [Tell us where setup got confusing](https://github.com/Shubham-malale/envguard/discussions/15) or [find a first contribution](https://github.com/Shubham-malale/envguard/contribute). Only share synthetic examples.

## Bring a local .env up to date

A teammate added a required setting to `.env.example`. Preview missing names, then append only blank assignments. Existing values and comments stay in place. **Available from main**, separate from the v0.3.4 PyPI release.

~~~sh
git clone https://github.com/Shubham-malale/envguard.git
cd envguard
python -m envguard sync --example examples/demo.env --env .env.sync-demo
python -m envguard sync --example examples/demo.env --env .env.sync-demo --apply
~~~

Use a new scratch filename. Both commands above exit with 1 on a fresh run. The preview writes nothing. The second command adds empty assignments for PORT, MODE, DEBUG and API_URL. Fill them with dummy values from the [sample](https://github.com/Shubham-malale/envguard/blob/main/examples/demo.env), then rerun the preview for exit 0. [See the sync guide](https://github.com/Shubham-malale/envguard/blob/main/SYNC.md) for installation, CI and safety details.

## Check several environments in one run

[EnvGuard Matrix](https://github.com/Shubham-malale/envguard/blob/main/MATRIX.md) checks multiple files against one schema. Try it from a checkout of the main branch with Python 3.10+. The first sample passes. The second has an out-of-range port and a missing URL.

~~~sh
python envguard_matrix.py --schema examples/schema.json --allow-export --counts examples/demo.env staging.env.example
~~~

~~~text
Input 1: pass (errors=0)
Input 2: mismatch (errors=2)
~~~

The expected exit code is 1. In a scratch copy of the second sample, change the port to 8080 and add `API_URL=https://example.org`. Run the command with your copy to see both checks pass. Matrix reports positions and optional counts without printing paths, key names or values. It runs from source and is separate from the PyPI package.

## Use shell-style dotenv files

If your team writes `export PORT=8080`, enable the matching option in each tool. The prefix is off by default. EnvGuard treats the file as data and never executes shell expressions.

| Tool | Setting | Availability |
| --- | --- | --- |
| Python CLI | Add `--allow-export` to validate, diff or init | v0.3.4 |
| Matrix | Add `--allow-export` to the command above | Main branch |
| GitHub Action | Set `allow-export: 'true'` under `with` | Pin a commit containing this change, or use a local checkout with `uses: ./` |
| VS Code | Set `"envguard.allowExport": true` in workspace settings | Extension built from main |

If a file defines both `export PORT=8080` and `PORT=9090`, strict checks still report a duplicate. The published v0.3.4 Action and extension predate these settings.

## Which check should I use?

| Goal | Tool | Example |
| --- | --- | --- |
| Fill gaps after a teammate changes the template | [Sync](#bring-a-local-env-up-to-date) | Preview new names and add blanks locally |
| Find a duplicate key while typing | [VS Code extension](#vs-code-extension) | Two PORT entries in one file |
| Check types and limits | [Python CLI](#install-the-cli) | Reject PORT=70000 with the sample schema |
| Catch a missing key in a pull request | [GitHub Action](#github-action) | Compare a sanitized test fixture with .env.example using diff mode |

## Try three deployment checks

From a source checkout on Python 3.10+, run the following. The demo uses temporary files and the bundled sample schema. It never opens your own .env file or contacts a service.

~~~sh
git clone https://github.com/Shubham-malale/envguard.git
cd envguard
python test_demo.py
~~~

| Configuration | CLI exit | What the demo verifies |
| --- | --- | --- |
| Valid sample | 0 | JSON reports success |
| Port 70000 and an extra key | 1 | Both problems appear without printing the sample secret |
| Duplicate PORT under strict mode | 2 | Parsing stops at line 2 |

All three tests should pass. The demo checks both expected failures as well as success. [Read the test cases](https://github.com/Shubham-malale/envguard/blob/main/test_demo.py).

## Install the CLI

Use a fresh virtual environment with Python 3.10 or later to avoid conflicts with other packages using the envguard command.

~~~sh
python -m pip install envguard-dotenv-check==0.3.4
envguard --version
envguard --help
~~~

For the sample files below, open the [source repository](https://github.com/Shubham-malale/envguard).

## Catch a missing key in a pull request

Suppose a service adds MODE but the CI fixture still defines only PORT. Reproduce the failure in a scratch directory after [installing the CLI](#install-the-cli). No repository clone or credentials are needed.

Save this as **contract.env** with placeholder values.

~~~dotenv
PORT=3000
MODE=dev
~~~

Save just **PORT=8080** in **ci.env**, then run the following command.

~~~sh
envguard diff --example contract.env --env ci.env --strict --fail-on-extra --json
~~~

The first run exits with code 1 and lists MODE as missing. Add a second line containing **MODE=test** to ci.env and rerun. The check now exits with code 0 because diff compares key names. Use validate for value constraints.

| Change to the passing fixture | Expected result |
| --- | --- |
| Add OTHER=test | Exit 1, unexpected key OTHER |
| Add another MODE line | Exit 2, duplicate key |

### Use this check in CI

After checkout and Python 3.10+ setup, add this step to your pull request workflow. Keep both files in the repository root and use only placeholder data. The [Marketplace Action](https://github.com/marketplace/actions/envguard-dotenv-validation) is available as [v0.3.4](https://github.com/Shubham-malale/envguard/releases/tag/v0.3.4).

~~~yaml
- name: Check the CI fixture against the service contract
  uses: Shubham-malale/envguard@v0.3.4
  with:
    mode: diff
    file: ci.env
    reference: contract.env
    fail-on-extra: 'true'
~~~

If you find a difference between local and CI results, [report a reproducible example](https://github.com/Shubham-malale/envguard/issues/new) with Python version, runner OS and expected exit code. Replace private key names, paths and values with dummy data.

## From a sample file to a deployment check

Use Python 3.10+ in a fresh virtual environment. From this repository run the following with dummy data. The first command creates a new schema and refuses to replace an existing one.

~~~sh
python -m envguard init --example examples/demo.env --output demo.schema.json --infer --strict
python -m envguard validate --env examples/demo.env --schema demo.schema.json --fail-on-extra --json
~~~

Inference identifies an integer port, boolean debug flag and HTTP(S) URL. It treats 0, 1, zero-padded IDs and long numbers conservatively as strings. Check inferred types and required fields before adoption. Without --infer, all generated rules use strings. Neither mode copies example values into the schema.

For a concrete deployment policy, the [example schema](https://github.com/Shubham-malale/envguard/blob/main/examples/schema.json) also limits ports to 1–65535 and MODE to dev, test or prod. Try PORT=70000 in a scratch copy and validate it against that schema. The check exits with 1 and identifies PORT without printing its value.

## VS Code extension

[Install EnvGuard Local Checks from the Marketplace](https://marketplace.visualstudio.com/items?itemName=Shubham-malale.envguard-local-checks), or open Quick Open (Ctrl+P on Windows/Linux, Cmd+P on macOS) and run:

~~~text
ext install Shubham-malale.envguard-local-checks
~~~

### Offline installation

Download [envguard-local-checks.vsix](https://github.com/Shubham-malale/envguard/releases/download/v0.3.4/envguard-local-checks.vsix) and compare its SHA-256 with [SHA256SUMS.txt](https://github.com/Shubham-malale/envguard/releases/download/v0.3.4/SHA256SUMS.txt). In VS Code choose **Extensions > Install from VSIX** and select the file.

### Verify the installation

Open examples/demo.env and add a second PORT line. The Problems panel points to the first definition. Remove the duplicate to clear the diagnostic.

The extension checks syntax and duplicate keys locally in .env, .env.* and *.env files, excluding JSON. Run **EnvGuard: Check Active Dotenv File** for a count. Use the Python CLI for schema validation. No shell commands, telemetry or network requests are needed by the extension.


## Try it in a checkout

```sh
python -m envguard validate --env examples/demo.env --schema examples/schema.json --strict --fail-on-extra --json
```

```json
{"command": "validate", "ok": true, "exit_code": 0, "errors": []}
```

Install with `python -m pip install .` for the `envguard` command.
For an offline install, use the wheel from the GitHub release in a clean virtual environment.

## Add checks to a project

1. Prepare a placeholder-only `.env.example`. Keep real credentials out of Git.
2. Run `envguard init --strict`. Each example key becomes a required string in `.env.schema.json`. Edit the rules before committing the schema.
3. Run `envguard validate --strict --fail-on-extra` before deployment.
4. Run `envguard diff --strict` to compare key names with the example, ignoring values.

| Command | Input options | Behavior |
| --- | --- | --- |
| init | --example, --output | Refuses existing files unless --force replaces the output |
| validate | --env, --schema | Checks required values, types and constraints |
| diff | --env, --example | Fails on missing keys and reports extras |

The three commands above accept `--strict` to reject duplicate dotenv keys (otherwise last wins), `--json` for one stdout report after argument parsing, and `--allow-export` to accept shell-style `export KEY=value` lines. Add `--fail-on-extra` to validate or diff to reject unexpected keys. Paths default to .env, .env.example and .env.schema.json.

## Schema reference

See [the working schema](https://github.com/Shubham-malale/envguard/blob/main/examples/schema.json) and [sample environment](https://github.com/Shubham-malale/envguard/blob/main/examples/demo.env).

```json
{
  "PORT": {"required": true, "type": "int", "min": 1, "max": 65535},
  "MODE": {"enum": ["dev", "test", "prod"]}
}
```

- Missing or empty optional settings skip validation. Required settings must be present and nonempty.
- Strings are the default. An enum is a nonempty list of nonempty strings matched exactly.
- Integers accept ASCII digits with an optional leading plus or minus sign. Bounds are inclusive.
- Booleans accept true/false, yes/no and 1/0 without case sensitivity.
- URLs require HTTP or HTTPS and a hostname. Checks are syntactic only.
- Unknown fields and duplicate JSON names are errors, even for absent settings.

## GitHub Action

After checkout and Python 3.10+ setup, add this step to a job. Replace the paths with your own sanitized example and schema. The action uses its bundled CLI, so no pip install is required.

~~~yaml
- uses: Shubham-malale/envguard@v0.3.4
  with:
    file: examples/demo.env
    reference: examples/schema.json
~~~

The action defaults to strict validation. Set mode to diff for a key-only comparison against an example file. Set fail-on-extra to 'false' to allow additional keys. Both paths must resolve to regular files within the checkout. See the [full workflow](https://shubham-malale.github.io/envguard/#ci) and [matrix results](https://github.com/Shubham-malale/envguard/actions/workflows/tests.yml).

## Pre-commit hook

With [pre-commit](https://pre-commit.com/) installed, add this entry to `.pre-commit-config.yaml`. Merge it under your existing repos list if you have one. This version checks a tracked dummy fixture, so it also works in a fresh clone.

~~~yaml
repos:
  - repo: https://github.com/Shubham-malale/envguard
    rev: 474a90ba9d81f8288c6b0a68b7c6cc25f1968c4f
    hooks:
      - id: envguard-validate
        args: [--env, demo.env, --schema, schema.json, --strict, --fail-on-extra]
~~~

~~~sh
pre-commit install
pre-commit run envguard-validate --all-files
~~~

For a names-only comparison, replace the hook entry with the following and run `pre-commit run envguard-diff --all-files`. Both files must be tracked and contain only dummy data.

~~~yaml
      - id: envguard-diff
        args: [--env, ci.env, --example, .env.example, --strict, --fail-on-extra]
~~~

## CI contract

Exit 0 means success, 1 means a failed check, 2 means invalid usage, input or execution error.
Argument parsing errors use standard argparse output. Reports can contain paths and key names.
Keep secrets out of both. Use dummy files for pull requests. See [CI](https://github.com/Shubham-malale/envguard/blob/main/.github/workflows/tests.yml).

## Format and migration from 0.1

UTF-8 with optional BOM. Use one KEY=value per line. Blank lines and full-line # comments are ignored.
Outer whitespace is trimmed and matching outer quotes are stripped. Inline # characters remain literal.
No shell expansion, escape processing or multiline values. Leading `export ` prefixes are rejected by default; pass `--allow-export` to accept `export KEY=value` lines.
Key names must now match `[A-Za-z_][A-Za-z0-9_.-]*`.
Check existing names before upgrading. Forced generation replaces the destination file, so use a dedicated schema path.

Run `python -m unittest discover -v` to test changes. See [contributing](https://github.com/Shubham-malale/envguard/blob/main/CONTRIBUTING.md).

## Project resources

[Contributing](https://github.com/Shubham-malale/envguard/blob/main/CONTRIBUTING.md) | [Security](https://github.com/Shubham-malale/envguard/blob/main/SECURITY.md) | [Changelog](https://github.com/Shubham-malale/envguard/blob/main/CHANGELOG.md) | [Code of Conduct](https://github.com/Shubham-malale/envguard/blob/main/CODE_OF_CONDUCT.md) | [AGENTS.md](https://github.com/Shubham-malale/envguard/blob/main/AGENTS.md)
