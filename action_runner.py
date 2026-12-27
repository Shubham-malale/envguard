"""GitHub Actions adapter. Only accept regular files inside the caller checkout."""
import os
from pathlib import Path
import sys


def run(env):
    from envguard.cli import main

    mode = env.get("EG_MODE", "validate")
    extra = env.get("EG_EXTRA", "true").lower()
    allow_export = env.get("EG_ALLOW_EXPORT", "false").lower()
    if mode not in ("validate", "diff") or any(
        option not in ("true", "false") for option in (extra, allow_export)
    ):
        print("Invalid mode, fail-on-extra or allow-export setting", file=sys.stderr)
        return 2
    flag, default = ("schema", ".env.schema.json") if mode == "validate" else ("example", ".env.example")
    try:
        root = Path(env["GITHUB_WORKSPACE"]).resolve(strict=True)

        def checked(name):
            path = Path(name)
            if path.anchor or not name.isprintable():
                raise ValueError
            resolved = (root / path).resolve(strict=True)
            if not resolved.is_relative_to(root) or not resolved.is_file():
                raise ValueError
            return str(resolved)

        source = checked(env.get("EG_FILE", ".env"))
        reference = checked(env.get("EG_REFERENCE") or default)
    except (KeyError, OSError, ValueError, RuntimeError):
        print("Check the dotenv and reference paths. Both must be files in the checkout.", file=sys.stderr)
        return 2
    args = [mode, "--strict", "--json", "--env=" + source, "--" + flag + "=" + reference]
    if extra == "true":
        args.append("--fail-on-extra")
    if allow_export == "true":
        args.append("--allow-export")
    return main(args)


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    raise SystemExit(run(os.environ))
