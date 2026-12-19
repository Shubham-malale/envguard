# envguard

A lightweight, zero-dependency Python CLI tool to validate `.env` files against a JSON schema or compare them with `.env.example` in local development and CI pipelines.

**Status:** Early Gemini-generated project. The initial upload has not been independently tested. Review the code and use dummy data before using real secrets. The current suite passed 18 tests locally on Windows with Python 3.15.2; other environments have not been verified.

## Features

- **Schema Validation:** Check required keys and types (`string`, `int`, `bool`, `url`). Schema rules accept only `required` and `type`; unknown fields are rejected.
- **Safe Logging:** Normal validation errors avoid printing raw `.env` values or source lines, helping prevent accidental secret leaks in CI logs.
- **Diff Check:** Compare `.env` against `.env.example` to spot missing or extra keys.
- **Schema Generator:** Bootstrap `.env.schema.json` directly from `.env.example`.
- **Zero Dependencies:** Uses only the Python standard library (Python 3.10+).

## Installation

```bash
git clone https://github.com/Shubham-malale/envguard.git
cd envguard
pip install -e .
```

## Usage

### 1. Generate a schema from `.env.example`
```bash
envguard init --example .env.example --output .env.schema.json
```

### 2. Validate `.env` against the schema
```bash
envguard validate --env .env --schema .env.schema.json
```

Example `.env.schema.json` (dummy keys only):
```json
{
  "PORT": { "required": true, "type": "int" },
  "DEBUG": { "required": false, "type": "bool" },
  "API_URL": { "required": true, "type": "url" }
}
```

### 3. Compare `.env` with `.env.example`
```bash
envguard diff --env .env --example .env.example
```

## Running Tests

```bash
python -m unittest discover -s tests -t . -v
```

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines on reporting issues and submitting pull requests.

## License

MIT License — see [LICENSE](LICENSE).

## Status and limitations

Early project generated with Gemini. Review before using with sensitive data. The parser handles simple KEY=VALUE lines, not the full syntax of every dotenv implementation. It does not expand variables or handle multiline values, export prefixes, or inline comments. Duplicate keys overwrite earlier ones.

The schema is a project-specific JSON mapping, not the JSON Schema standard. The init command overwrites its output file. Output can include key names and paths; unexpected errors may expose information. Use dummy data first and do not treat this as a secret scanner.
