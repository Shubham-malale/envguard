"""Check several dotenv fixtures against one contract using EnvGuard."""
import argparse
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def _counts(payload, mode):
    """Return only aggregate sizes, never subprocess strings."""
    fields = ("errors",) if mode == "validate" else ("missing", "extra")
    if any(not isinstance(payload.get(field), list) for field in fields):
        raise ValueError("Invalid CLI report")
    return {field: len(payload[field]) for field in fields}


def check(contract, files, schema=False, jobs=1, timeout=30, *, allow_export=False, counts=False):
    """Keep results in input order and isolate process failures per fixture."""
    if jobs not in range(1, 9) or not 0 < timeout <= 300:
        raise ValueError("Choose 1–8 jobs and a timeout up to 300 seconds")
    mode, ref = ("validate", "--schema=") if schema else ("diff", "--example=")
    base = [sys.executable, "-E", "-m", "envguard", mode, ref + str(Path(contract).absolute()),
            "--strict", "--fail-on-extra", "--json"]
    if allow_export:
        base.append("--allow-export")

    def one(item):
        index, path = item
        error = {"input": index, "exit": 2, "result": "input or CLI error"}
        try:
            # Resolve relative inputs from the caller, but load EnvGuard from this checkout.
            args = [*base, "--env=" + str(Path(path).absolute())]
            proc = subprocess.run(args, cwd=Path(__file__).resolve().parent,
                                  capture_output=True, text=True, timeout=timeout)
            payload = json.loads(proc.stdout)
            code = proc.returncode
            if (not isinstance(payload, dict) or payload.get("command") != mode
                    or type(payload.get("exit_code")) is not int
                    or payload["exit_code"] != code or code not in (0, 1)
                    or payload.get("ok") is not (code == 0)):
                return error
            row = {"input": index, "exit": code, "result": ("pass", "mismatch")[code]}
            if counts:
                row["counts"] = _counts(payload, mode)
                if bool(sum(row["counts"].values())) != bool(code):
                    return error
            return row
        except subprocess.TimeoutExpired:
            return {**error, "result": "timeout"}
        except (OSError, ValueError, RecursionError):
            return error

    with ThreadPoolExecutor(max_workers=jobs) as pool:
        return list(pool.map(one, enumerate(files, 1)))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--example", type=Path)
    source.add_argument("--schema", type=Path)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--allow-export", action="store_true", help="Accept export KEY=value lines")
    parser.add_argument("--counts", action="store_true", help="Show issue counts without names")
    parser.add_argument("--jobs", type=int, choices=range(1, 9), default=1)
    parser.add_argument("--timeout", type=int, default=30, help="Seconds per fixture (1–300)")
    parser.add_argument("files", nargs="+", type=Path)
    options = parser.parse_args(argv)
    try:
        rows = check(options.example or options.schema, options.files, bool(options.schema),
                     options.jobs, options.timeout, allow_export=options.allow_export,
                     counts=options.counts)
    except ValueError as error:
        parser.error(str(error))
    except OSError:
        parser.error("Could not run EnvGuard. Check the installation and file encoding.")
    if options.json:
        print(json.dumps(rows))
    else:
        for row in rows:
            totals = ", ".join(f"{k}={v}" for k, v in row.get("counts", {}).items())
            suffix = f" ({totals})" if totals else ""
            print(f"Input {row['input']}: {row['result']}{suffix}")
    return max(row["exit"] for row in rows)


if __name__ == "__main__":
    sys.exit(main())
