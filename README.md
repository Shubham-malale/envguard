# EnvGuard

Catch missing settings, invalid ports and configuration drift before deployment.
Python 3.10+ · MIT · No runtime dependencies

## Try it in a checkout

```sh
python -m envguard validate --env examples/demo.env --schema examples/schema.json --strict --fail-on-extra --json
```

```json
{"command": "validate", "ok": true, "exit_code": 0, "errors": []}
```

Install with `python -m pip install .` for the `envguard` command.
The standalone archive also works with `python envguard.pyz --help`.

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

All commands accept `--strict` to reject duplicate dotenv keys (otherwise last wins) and `--json` for one stdout report after argument parsing. Add `--fail-on-extra` to validate or diff to reject unexpected keys. Paths default to .env, .env.example and .env.schema.json.

## Schema reference

See [the working schema](examples/schema.json) and [sample environment](examples/demo.env).

```json
{
  "PORT": {"required": true, "type": "int", "min": 1, "max": 65535},
  "MODE": {"enum": ["dev", "test", "prod"]}
}
```

- Missing or empty optional settings skip validation. Required settings must be present and nonempty.
- Strings are the default. An enum is a nonempty list of nonempty strings matched exactly.
- Integers use Python int conversion. Bounds are inclusive.
- Booleans accept true/false, yes/no and 1/0 without case sensitivity.
- URLs require HTTP or HTTPS and a hostname. Checks are syntactic only.
- Unknown fields and duplicate JSON names are errors, even for absent settings.

## CI contract

Exit 0 means success, 1 means a failed check, 2 means invalid usage, input or execution error.
Argument parsing errors use standard argparse output. Reports can contain paths and key names.
Keep secrets out of both. Use dummy files for pull requests. See [CI](.github/workflows/tests.yml).

## Format and migration from 0.1

UTF-8 with optional BOM. Use one KEY=value per line. Blank lines and full-line # comments are ignored.
Outer whitespace is trimmed and matching outer quotes are stripped. Inline # characters remain literal.
No shell expansion, export prefixes, escape processing or multiline values.
Key names must now match `[A-Za-z_][A-Za-z0-9_.-]*`.
Check existing names before upgrading. Forced generation replaces the destination file, so use a dedicated schema path.

Run `python -m unittest discover -v` to test changes. See [contributing](CONTRIBUTING.md).
