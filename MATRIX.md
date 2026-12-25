# EnvGuard Matrix

Run one configuration contract against multiple sanitized fixtures. The add-on uses the current checkout of EnvGuard from the repository root. No separate installation is required there. Use Python 3.10+.

With --jobs 1 through 8 you can run fixtures concurrently (default 1). Results stay in input order. The per-file timeout defaults to 30 seconds and accepts 1 to 300. A timeout yields exit 2 for that file and the remaining checks continue.

~~~sh
python envguard_matrix.py --schema examples/schema.json --jobs 2 --timeout 15 --json examples/demo.env
python envguard_matrix.py --schema examples/schema.json examples/demo.env
python envguard_matrix.py --example examples/demo.env --json examples/demo.env
python -m unittest test_envguard_matrix -v
~~~

For a deployment matrix, append as many paths as needed in order, for example fixtures/dev.env fixtures/stage.env fixtures/prod.env. Use synthetic values. The output lists input positions and outcomes without printing key names, paths or values. Only run this code from a trusted checkout. It invokes python -m envguard once per input.

Example mode compares key names. Schema mode checks types and rules. Both enforce strict duplicate checks and reject extras. Exit 0 when all pass, 1 on mismatches and 2 on bad input, missing CLI or parsing errors. Exit 2 takes precedence. This script is available in the source repository and is separate from the published wheel.
