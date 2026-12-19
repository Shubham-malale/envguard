import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Tuple
from urllib.parse import urlparse

SUPPORTED_TYPES = frozenset({"string", "int", "bool", "url"})


class EnvGuardError(Exception):
    """Controlled error whose message never includes raw .env values, lines, or schema values."""


class EnvGuardFileNotFoundError(EnvGuardError, FileNotFoundError):
    """Controlled missing-file error compatible with FileNotFoundError."""


class EnvGuardValueError(EnvGuardError, ValueError):
    """Controlled syntax/validation error compatible with ValueError."""


def parse_env_file(path: Path) -> Dict[str, str]:
    """Parse a standard .env file into a key-value dictionary.

    Error messages intentionally omit raw source lines and values
    to avoid leaking sensitive data into logs.
    """
    if not path.exists():
        raise EnvGuardFileNotFoundError(f"File not found: {path}")

    try:
        content = path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
        raise EnvGuardError(f"Could not read {path} as UTF-8 text") from exc
    except OSError as exc:
        raise EnvGuardError(f"Could not read file: {path}") from exc

    values: Dict[str, str] = {}
    for line_no, raw_line in enumerate(content.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise EnvGuardValueError(
                f"Invalid syntax in {path} at line {line_no}: missing '='"
            )
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in {'"', "'"}:
            val = val[1:-1]
        if not key:
            raise EnvGuardValueError(f"Empty key in {path} at line {line_no}")
        values[key] = val
    return values


def validate_schema_structure(schema: Any) -> Dict[str, dict]:
    """Validate that a parsed JSON schema has the expected structure and supported types."""
    if not isinstance(schema, dict):
        raise EnvGuardError("Invalid schema: top-level JSON value must be an object")

    validated: Dict[str, dict] = {}
    for key, rules in schema.items():
        if not isinstance(key, str) or not key.strip():
            raise EnvGuardError("Invalid schema: all keys must be non-empty strings")
        if not isinstance(rules, dict):
            raise EnvGuardError(
                f"Invalid schema for key '{key}': rule must be a JSON object"
            )
        if set(rules) - {"required", "type"}:
            raise EnvGuardError("Invalid schema: unsupported rule field")
        if "required" in rules and not isinstance(rules["required"], bool):
            raise EnvGuardError(
                f"Invalid schema for key '{key}': 'required' must be a boolean"
            )
        if "type" in rules:
            if not isinstance(rules["type"], str):
                raise EnvGuardError(
                    f"Invalid schema for key '{key}': 'type' must be a string"
                )
            if rules["type"] not in SUPPORTED_TYPES:
                raise EnvGuardError(
                    f"Invalid schema for key '{key}': unsupported 'type' value"
                )
        validated[key] = rules

    return validated


def load_schema_file(schema_path: Path) -> Dict[str, dict]:
    """Read and validate a JSON schema file without leaking file contents."""
    if not schema_path.exists():
        raise EnvGuardFileNotFoundError(f"Schema file not found: {schema_path}")

    try:
        raw_text = schema_path.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError as exc:
        raise EnvGuardError(
            f"Could not read schema file {schema_path} as UTF-8 text"
        ) from exc
    except OSError as exc:
        raise EnvGuardError(f"Could not read schema file: {schema_path}") from exc

    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise EnvGuardError(
            f"Invalid JSON in schema file {schema_path} "
            f"at line {exc.lineno}, column {exc.colno}"
        ) from exc

    return validate_schema_structure(parsed)


def validate_type(key: str, value: str, expected_type: str) -> str | None:
    """Return an error message if value does not match expected_type.

    Raw values and unsupported schema type strings are never included in error messages.
    """
    if expected_type == "string":
        return None
    if expected_type == "int":
        try:
            int(value)
            return None
        except ValueError:
            return f"Key '{key}' must be an integer"
    if expected_type == "bool":
        if value.lower() in {"true", "false", "1", "0", "yes", "no"}:
            return None
        return f"Key '{key}' must be a boolean"
    if expected_type == "url":
        try:
            parsed = urlparse(value)
            port = parsed.port
        except ValueError:
            return f"Key '{key}' must be a valid http/https URL"
        if (
            parsed.scheme in {"http", "https"}
            and bool(parsed.hostname)
            and (port is None or 1 <= port <= 65535)
        ):
            return None
        return f"Key '{key}' must be a valid http/https URL"
    return f"Unsupported type in schema for key '{key}'"


def validate_against_schema(
    env_data: Dict[str, str], schema: Dict[str, dict]
) -> List[str]:
    """Validate parsed .env dictionary against a JSON schema."""
    validated_schema = validate_schema_structure(schema)
    errors: List[str] = []
    for key, rules in validated_schema.items():
        required = rules.get("required", False)
        expected_type = rules.get("type", "string")

        if key not in env_data or env_data[key] == "":
            if required:
                errors.append(f"Missing required key: '{key}'")
            continue

        type_error = validate_type(key, env_data[key], expected_type)
        if type_error:
            errors.append(type_error)

    return errors


def diff_env_files(
    env_data: Dict[str, str], example_data: Dict[str, str]
) -> Tuple[List[str], List[str]]:
    """Return (missing_in_env, extra_in_env) compared to .env.example."""
    env_keys = set(env_data.keys())
    example_keys = set(example_data.keys())
    return sorted(example_keys - env_keys), sorted(env_keys - example_keys)


def cmd_validate(args: argparse.Namespace) -> int:
    env_data = parse_env_file(Path(args.env))
    schema = load_schema_file(Path(args.schema))
    errors = validate_against_schema(env_data, schema)
    if errors:
        print("Validation failed:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print(f"OK: {args.env} matches {args.schema}")
    return 0


def cmd_diff(args: argparse.Namespace) -> int:
    env_data = parse_env_file(Path(args.env))
    example_data = parse_env_file(Path(args.example))
    missing, extra = diff_env_files(env_data, example_data)

    if not missing and not extra:
        print(f"OK: {args.env} and {args.example} have identical keys.")
        return 0

    if missing:
        print(f"Missing in {args.env}:")
        for key in missing:
            print(f"  - {key}")
    if extra:
        print(f"Extra in {args.env} (not in {args.example}):")
        for key in extra:
            print(f"  + {key}")

    return 1 if missing else 0


def cmd_init(args: argparse.Namespace) -> int:
    example_data = parse_env_file(Path(args.example))
    schema = {
        key: {"required": True, "type": "string"}
        for key in sorted(example_data.keys())
    }
    output_path = Path(args.output)
    try:
        output_path.write_text(json.dumps(schema, indent=2) + "\n", encoding="utf-8")
    except OSError as exc:
        raise EnvGuardError(f"Could not write schema file: {output_path}") from exc
    print(f"Generated schema at {output_path} with {len(schema)} keys.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="envguard",
        description="Validate .env files against a schema or .env.example.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    p_validate = subparsers.add_parser(
        "validate", help="Validate .env against a JSON schema"
    )
    p_validate.add_argument("--env", default=".env", help="Path to .env file")
    p_validate.add_argument(
        "--schema", default=".env.schema.json", help="Path to JSON schema"
    )
    p_validate.set_defaults(func=cmd_validate)

    p_diff = subparsers.add_parser(
        "diff", help="Compare keys between .env and .env.example"
    )
    p_diff.add_argument("--env", default=".env", help="Path to .env file")
    p_diff.add_argument(
        "--example", default=".env.example", help="Path to .env.example file"
    )
    p_diff.set_defaults(func=cmd_diff)

    p_init = subparsers.add_parser(
        "init", help="Generate a JSON schema from .env.example"
    )
    p_init.add_argument(
        "--example", default=".env.example", help="Path to .env.example file"
    )
    p_init.add_argument(
        "--output", default=".env.schema.json", help="Output schema path"
    )
    p_init.set_defaults(func=cmd_init)

    return parser


def main(argv: List[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except EnvGuardError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    except Exception:
        print("Error: Unexpected error occurred", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
