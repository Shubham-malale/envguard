# Reporting a security issue

Use the repository Security tab to report privately if available. Otherwise open a minimal issue asking for private contact without posting exploit details. Never attach real dotenv files, tokens, environment dumps or screenshots of credentials. Use synthetic values to reproduce a problem. Rotate exposed credentials at their provider before sharing a redacted report.

Maintainers should reproduce reports on the latest main branch, test stdout and stderr for accidental disclosure, and add a synthetic regression case before releasing a fix. The CLI checks configuration structure. It cannot determine whether credentials are valid or already exposed.
