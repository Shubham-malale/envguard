# Contributing to envguard

Contributions, bug reports, and feature suggestions are welcome.

## Development Setup

1. Fork and clone the repository.
2. Install in editable mode:
   ```bash
   pip install -e .
   ```
3. Run the test suite:
   ```bash
   python -m unittest discover -v
   npm test
   python -m envguard validate --env examples/demo.env --schema examples/schema.json --strict --fail-on-extra --json
   ```

## Pull Request Guidelines

- Keep changes focused and add unit tests for new behavior.
- Never log or print raw `.env` values or source lines in error messages.
- Avoid adding third-party dependencies unless strictly necessary.
- Ensure all CI checks pass before requesting a review.

## Maintainer checks

Run Python tests and npm test from the checkout. Add a small regression case using a synthetic marker for every parser fix. Verify valid and invalid inputs, exit status, stdout, stderr and generated schema. Run editor checks against the same examples when syntax changes.

CI builds the source distribution, wheel and VSIX. Review the package contents and install the wheel outside the checkout before release. Publish only from a reviewed commit after verifying PyPI ownership of envguard-dotenv-check. Never commit API tokens. Use a dedicated virtual environment to avoid collisions with other packages using the envguard import name.

## Starter kits

Each kit uses dummy data and needs no external service. Edit the preset and selector in docs/index.html and update test_starters.py. Run the following from the checkout.

~~~sh
python build_starters.py
python -m unittest test_starters -v
npm test
~~~

Commit the generated docs/envguard-*.zip files with the change. The build uses only the embedded presets, the workflow shown on the page and a fixed guide. Never include a local environment file. CI checks that each archive matches its source and exercises the Action against an extracted copy.

[Find an approachable issue](https://github.com/Shubham-malale/envguard/contribute) or [describe a setup problem](https://github.com/Shubham-malale/envguard/discussions/15) using dummy names and values.
