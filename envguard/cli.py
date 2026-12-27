import argparse
import json
import os
import re
import stat
import sys
from tempfile import NamedTemporaryFile

if __package__:
    from . import __version__
else:
    from __init__ import __version__
from pathlib import Path
from typing import Any, Dict, List, Tuple
from urllib.parse import urlparse

SUPPORTED_TYPES = frozenset({"string", "int", "bool", "url"})


KEY = re.compile(r"[a-zA-Z_][a-zA-Z0-9_.-]*")
EXPORT_PREFIX = re.compile(r"export[ \t]+")


class EnvGuardError(Exception):
    """Controlled error whose message never includes raw .env values, lines, or schema values."""


class EnvGuardFileNotFoundError(EnvGuardError, FileNotFoundError):
    """Controlled missing-file error compatible with FileNotFoundError."""


class EnvGuardValueError(EnvGuardError, ValueError):
    """Controlled syntax/validation error compatible with ValueError."""


def parse_env_file(
    path: Path, *, strict: bool = False, allow_export: bool = False
) -> Dict[str, str]:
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

    return _parse_text(content, str(path), strict=strict, allow_export=allow_export)


def _parse_text(content: str, path: str, *, strict: bool, allow_export: bool,
                single_line: bool = False) -> Dict[str, str]:
    values: Dict[str, str] = {}
    for line_no, raw_line in enumerate(content.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if allow_export:
            match = EXPORT_PREFIX.match(line)
            if match:
                line = line[match.end():]
        if "=" not in line:
            raise EnvGuardValueError(
                f"Invalid syntax in {path} at line {line_no}: missing '='"
            )
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in {'"', "'"}:
            val = val[1:-1]
        elif single_line and val.startswith(("'", '"')):
            raise EnvGuardValueError(f"Unclosed quoted value in {path} at line {line_no}")
        if not key:
            raise EnvGuardValueError(f"Empty key in {path} at line {line_no}")
        if not KEY.fullmatch(key):
            raise EnvGuardValueError(f"Invalid key in {path} at line {line_no}")
        if strict and key in values:
            raise EnvGuardValueError(f"Duplicate key in {path} at line {line_no}")
        values[key] = val
    return values


def validate_schema_structure(schema: Any) -> Dict[str, dict]:
    """Validate that a parsed JSON schema has the expected structure and supported types."""
    if not isinstance(schema, dict):
        raise EnvGuardError("Invalid schema: top-level JSON value must be an object")

    validated: Dict[str, dict] = {}
    for key, rules in schema.items():
        if not isinstance(key, str) or not KEY.fullmatch(key):
            raise EnvGuardError("Invalid schema: invalid key name")
        if not isinstance(rules, dict):
            raise EnvGuardError(
                f"Invalid schema for key '{key}': rule must be a JSON object"
            )
        if set(rules) - {"required", "type", "min", "max", "enum"}:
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
        for bound in ("min", "max"):
            if bound in rules and (rules.get("type") != "int" or type(rules[bound]) is not int):
                raise EnvGuardError(f"Invalid integer bound for key '{key}'")
        if "min" in rules and "max" in rules and rules["min"] > rules["max"]:
            raise EnvGuardError(f"Invalid range for key '{key}'")
        if "enum" in rules:
            choices = rules["enum"]
            if (not isinstance(choices, list) or not choices
                    or any(not isinstance(v, str) or not v for v in choices)
                    or rules.get("type", "string") != "string"):
                raise EnvGuardError(f"Invalid string enum for key '{key}'")
        validated[key] = rules

    return validated


def _unique_fields(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise EnvGuardError("Invalid schema: duplicate JSON field")
        result[name] = value
    return result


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
        parsed = json.loads(raw_text, object_pairs_hook=_unique_fields)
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
        if re.fullmatch(r"[+-]?[0-9]+", value):
            try:
                int(value)
                return None
            except ValueError:
                pass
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
            and not parsed.netloc.endswith(":")
            and not any(c.isspace() or ord(c) < 32 or c == chr(92) for c in value)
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
            continue
        if expected_type == "int":
            number = int(env_data[key])
            if not rules.get("min", number) <= number <= rules.get("max", number):
                errors.append(f"Key '{key}' is outside the permitted range")
        if "enum" in rules and env_data[key] not in rules["enum"]:
            errors.append(f"Key '{key}' is not an allowed choice")

    return errors


def diff_env_files(
    env_data: Dict[str, str], example_data: Dict[str, str]
) -> Tuple[List[str], List[str]]:
    """Return (missing_in_env, extra_in_env) compared to .env.example."""
    env_keys = set(env_data.keys())
    example_keys = set(example_data.keys())
    return sorted(example_keys - env_keys), sorted(env_keys - example_keys)


def report(args, code, **details):
    print(json.dumps({"command": args.command, "ok": code == 0, "exit_code": code, **details}))
    return code


def cmd_validate(args: argparse.Namespace) -> int:
    env_data = parse_env_file(
        Path(args.env), strict=args.strict, allow_export=args.allow_export
    )
    schema = load_schema_file(Path(args.schema))
    errors = validate_against_schema(env_data, schema)
    if args.fail_on_extra:
        errors.extend(f"Unexpected key: '{k}'" for k in sorted(env_data.keys() - schema.keys()))
    if args.json:
        return report(args, int(bool(errors)), errors=errors)
    if errors:
        print("Validation failed:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print(f"OK: {args.env} matches {args.schema}")
    return 0


def cmd_diff(args: argparse.Namespace) -> int:
    env_data = parse_env_file(
        Path(args.env), strict=args.strict, allow_export=args.allow_export
    )
    example_data = parse_env_file(
        Path(args.example), strict=args.strict, allow_export=args.allow_export
    )
    missing, extra = diff_env_files(env_data, example_data)

    code = int(bool(missing or (args.fail_on_extra and extra)))
    if args.json:
        return report(args, code, missing=missing, extra=extra)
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

    return code


def _sync_read(path: Path, label: str, allow_export: bool, *, optional=False):
    """Read a regular file and retain its exact bytes for the pre-write check."""
    try:
        info = path.lstat()
    except FileNotFoundError:
        if optional:
            return {}, b"", None
        raise EnvGuardError("Example file not found") from None
    if not stat.S_ISREG(info.st_mode) or path.is_symlink():
        raise EnvGuardError(f"Expected a regular, non-symlink {label} file")
    if optional and info.st_nlink != 1:
        raise EnvGuardError("Refusing a hard-linked target")
    raw = path.read_bytes()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise EnvGuardError(f"Invalid UTF-8 in {label}") from None
    if re.search(r"[\x00\x0b\x0c\x1c-\x1e\x85\u2028\u2029]", text):
        raise EnvGuardError(f"Unsupported control character in {label}")
    data = _parse_text(text, label, strict=True, allow_export=allow_export, single_line=True)
    return data, raw, info


def _append_placeholders(path: Path, raw: bytes, info, keys: List[str]) -> None:
    """Append only new ASCII assignments. Never rewrite existing bytes."""
    first = re.search(rb"\r\n?|\n", raw)
    newline = first.group() if first else b"\n"
    prefix = b"" if raw in (b"", b"\xef\xbb\xbf") or raw.endswith((b"\n", b"\r")) else newline
    block = prefix + b"".join(key.encode("ascii") + b"=" + newline for key in keys)
    flags = os.O_RDWR | os.O_APPEND | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
    if info is None:
        flags |= os.O_CREAT | os.O_EXCL
    with os.fdopen(os.open(path, flags, 0o600), "a+b") as stream:
        current = os.fstat(stream.fileno())
        stream.seek(0)
        if (not stat.S_ISREG(current.st_mode) or current.st_nlink != 1
                or not os.path.samestat(current, path.lstat())
                or (info is not None and not os.path.samestat(current, info))
                or stream.read() != raw):
            raise EnvGuardError("Target changed during sync. Preview again.")
        stream.seek(0, os.SEEK_END)
        stream.write(block)


def cmd_sync(args: argparse.Namespace) -> int:
    """Preview missing keys, optionally append blanks, and report unfilled keys."""
    example, target = Path(args.example), Path(args.env)
    try:
        expected, _, source_info = _sync_read(example, "example", args.allow_export)
        if not expected:
            raise EnvGuardError("The example must contain at least one key")
        actual, raw, info = _sync_read(target, "target", args.allow_export, optional=True)
        if info is not None and os.path.samestat(info, source_info):
            raise EnvGuardError("Example and target must be different files")
        missing = [key for key in expected if key not in actual]
        added = []
        if args.apply and missing:
            _append_placeholders(target, raw, info, missing)
            added, missing = missing, []
            actual.update(dict.fromkeys(added, ""))
    except OSError:
        raise EnvGuardError("Cannot sync files. Check paths, permissions and target contents.") from None

    empty = [key for key in expected if key in actual and not actual[key].strip()]
    code = int(bool(missing or empty))
    groups = {"missing": missing, "added": added, "empty": empty}
    if args.json:
        if args.counts:
            return report(args, code, counts={k: len(v) for k, v in groups.items()})
        return report(args, code, **groups)
    for label, keys in groups.items():
        if keys:
            print(f"{label.capitalize()}: " + (str(len(keys)) if args.counts else ", ".join(keys)))
    if missing:
        print("Preview only. Run sync with --apply to append empty assignments.")
    if empty:
        print("Fill empty values locally before deployment.")
    if not code:
        print("OK: all example keys have nonempty values.")
    return code


def infer_type(value: str) -> str:
    """Infer only unambiguous syntax. Never store the example value."""
    if value.lower() in {"yes", "no", "true", "false"}:
        return "bool"
    if re.fullmatch(r"-?[1-9][0-9]*", value) and value != "1" and len(value) <= 18:
        return "int"
    if value.lower().startswith(("http://", "https://")) and not validate_type("URL", value, "url"):
        return "url"
    return "string"


def cmd_init(args: argparse.Namespace) -> int:
    example_data = parse_env_file(
        Path(args.example), strict=args.strict, allow_export=args.allow_export
    )
    schema = {
        key: {"required": True, "type": infer_type(example_data[key]) if args.infer else "string"}
        for key in sorted(example_data.keys())
    }
    output_path = Path(args.output)
    try:
        data = json.dumps(schema, indent=2) + "\n"
        if args.force:
            if output_path.is_symlink() or (
                output_path.exists() and output_path.samefile(args.example)
            ):
                raise EnvGuardError("Refusing to replace input file or symlink")
            with NamedTemporaryFile(dir=output_path.parent, mode="w", encoding="utf-8",
                                    delete=False) as output:
                temporary = Path(output.name)
            try:
                mode = output_path.stat().st_mode & 0o777 if output_path.exists() else 0o644
                temporary.write_text(data, encoding="utf-8")
                if os.name != "nt":
                    os.chmod(temporary, mode)
                temporary.replace(output_path)
            finally:
                temporary.unlink(missing_ok=True)
        else:
            with output_path.open("x", encoding="utf-8") as output:
                output.write(data)
    except FileExistsError as exc:
        raise EnvGuardError(f"Output file already exists: {output_path}; use --force to overwrite") from exc
    except OSError as exc:
        raise EnvGuardError(f"Could not write schema file: {output_path}") from exc
    if args.json:
        return report(args, 0, key_count=len(schema))
    print(f"Generated schema at {output_path} with {len(schema)} keys.")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="envguard",
        description="Validate .env files against a schema or .env.example.",
    )
    parser.add_argument("--version", action="version", version=f"envguard {__version__}")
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

    p_sync = subparsers.add_parser(
        "sync", allow_abbrev=False,
        help="Preview missing keys or append blank assignments to a local file",
        description="Every example key must be nonempty. Exit 1 until filled. Duplicates fail.",
    )
    p_sync.add_argument("--env", default=".env", help="Local target (default .env)")
    p_sync.add_argument("--example", default=".env.example", help="Read key names from this file")
    p_sync.add_argument("--apply", action="store_true", help="Create or append blank keys only")
    p_sync.add_argument("--counts", action="store_true", help="Omit key names from the report")
    p_sync.add_argument("--allow-export", action="store_true", help="Allow export KEY=value lines")
    p_sync.add_argument("--json", action="store_true", help="Emit one JSON report")
    p_sync.set_defaults(func=cmd_sync)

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

    p_init.add_argument("--infer", action="store_true",
                        help="Infer types from sample values without copying them")
    p_init.add_argument("--force", action="store_true", help="Overwrite an existing output file")
    for subparser in (p_validate, p_diff):
        subparser.add_argument("--fail-on-extra", action="store_true",
                               help="Fail on unexpected keys")
    for subparser in (p_validate, p_diff, p_init):
        subparser.add_argument("--json", action="store_true", help="Emit one JSON report")
        subparser.add_argument("--strict", action="store_true", help="Reject duplicate keys")
        subparser.add_argument(
            "--allow-export",
            action="store_true",
            help="Allow leading 'export ' prefix on dotenv lines",
        )
    return parser


def main(argv: List[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except EnvGuardError as exc:
        if args.json:
            return report(args, 2, errors=[str(exc)])
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    except Exception:
        if args.json:
            return report(args, 2, errors=["Unexpected error occurred"])
        print("Error: Unexpected error occurred", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
