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
   python -m unittest discover -s tests -t . -v
   ```

## Pull Request Guidelines

- Keep changes focused and add unit tests for new behavior.
- Never log or print raw `.env` values or source lines in error messages.
- Avoid adding third-party dependencies unless strictly necessary.
- Ensure all CI checks pass before requesting a review.
