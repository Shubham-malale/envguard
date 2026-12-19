import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List, Tuple
from urllib.parse import urlparse


def parse_env_file(path: Path) -> Dict[str, str]:
    """Parse a standard .env file into a key-value dictionary.

    Error messages intentionally omit raw source lines and values
    to avoid leaking sensitive data into logs.
    """
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    values: Dict[str, str] = {}
    for line_no, raw_line in enumerate(
        path.read_text(encoding="utf-8").splitlines(), start=1
    ):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise ValueError(f"Invalid syntax in {path} at line {line_no}: missing '='")
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if not key:
            raise ValueError(f"Empty key in {path} at line {line_no}")
        values[key] = val
    return values


def validate_type(key: str, value: str, expected_type: str) -> str | None:
    """Return an error message if value does not match expected_type.

    Raw values are never included in error messages to prevent secret leakage.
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
        except ValueError:
            return f"Key '{key}' must be a valid http/https URL"
        if parsed.scheme in {"http", "https"} and parsed.netloc:
            return None
        return f"Key '{key}' must be a valid http/https URL"
    return f"Unknown type '{expected_type}' in schema for key '{key}'"


def validate_against_schema(
    env_data: Dict[str, str], schema: Dict[str, dict]
) -> List[str]:
    """Validate parsed .env dictionary against a JSON schema."""
    errors: List[str] = []
    for key, rules in schema.items():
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
    schema_path = Path(args.schema)
    if not schema_path.exists():
        print(f"Error: Schema file not found: {schema_path}", file=sys.stderr)
        return 2

    schema = json.loads(schema_path.read_text(encoding="utf-8"))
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
    output_path.write_text(json.dumps(schema, indent=2) + "\n", encoding="utf-8")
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
    except (FileNotFoundError, ValueError, json.JSONDecodeError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
