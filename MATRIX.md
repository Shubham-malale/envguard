# EnvGuard Matrix

Run one contract against several sanitized fixtures with Python 3.10+. Matrix loads the CLI from its own checkout, so you can invoke the script by absolute path from a different directory. Relative file arguments use your current directory.

## Read a failing check

From the repository root, compare the example keys in two fixtures.

~~~sh
python envguard_matrix.py --example examples/demo.env --allow-export --counts --jobs 2 examples/demo.env staging.env.example
~~~

The second fixture omits DEBUG and API_URL. Example mode checks every key, including keys that a schema might mark optional. It ignores the port value. The command exits with 1.

~~~text
Input 1: pass (missing=0, extra=0)
Input 2: mismatch (missing=2, extra=0)
~~~

Use `--schema examples/schema.json` in place of `--example examples/demo.env` to check the port range and required URL instead. Add `--json` for a machine-readable array. With `--counts`, a failed schema check produces a row like this one.

~~~json
{"input": 2, "exit": 1, "result": "mismatch", "counts": {"errors": 2}}
~~~

Counts measure rule violations, so one key can contribute several errors. Input failures and timeouts have exit code 2 and omit counts. Without `--counts` the original row format is unchanged. Use `--allow-export` to accept export prefixes in both the example and fixtures. No shell evaluation takes place.

## Parallel checks

With --jobs 1 through 8 you can run fixtures concurrently (default 1). Results stay in input order. The per-file timeout defaults to 30 seconds and accepts 1 to 300. A timeout yields exit 2 for that file and the remaining checks continue.

~~~sh
python envguard_matrix.py --schema examples/schema.json --jobs 2 --timeout 15 --json examples/demo.env
python envguard_matrix.py --schema examples/schema.json examples/demo.env
python envguard_matrix.py --example examples/demo.env --json examples/demo.env
python -m unittest test_envguard_matrix -v
~~~

For a deployment matrix, append as many paths as needed in order, for example fixtures/dev.env fixtures/stage.env fixtures/prod.env. Use synthetic values. The output lists input positions and outcomes without printing key names, paths or values. Only run this code from a trusted checkout. It invokes python -m envguard once per input.

Example mode compares key names. Schema mode checks types and rules. Both enforce strict duplicate checks and reject extras. Exit 0 when all pass, 1 on mismatches and 2 on bad input, missing CLI or parsing errors. Exit 2 takes precedence. This script is available in the source repository and is separate from the published wheel.
