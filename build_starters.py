"""Build reviewable, deterministic starter ZIPs from the published page's fixed samples."""
from io import BytesIO
import json
from pathlib import Path
import re
from zipfile import ZipFile, ZipInfo

DOCS = Path(__file__).resolve().parent / "docs"
WORKFLOW = ".github/workflows/envguard.yml"
GUIDE = """# EnvGuard starter

## Check the example

Extract this ZIP into an empty folder. The .github directory may be hidden.
In a Python 3.10+ virtual environment, run the following from the extracted folder.

~~~sh
python -m pip install envguard-dotenv-check==0.4.0
python -m envguard validate --env demo.env --schema schema.json --strict --fail-on-extra --json
~~~

The module form also works in Windows virtual environments with #! in the path.
Expect exit 0. Add a new line EXTRA_SETTING=test to demo.env. The command
should exit 1 for the unexpected name. Remove that line to get back to green.
Exit 2 signals an input error such as duplicate names or invalid JSON.

## Use the check with your app

1. On a new branch, adapt schema.json to your app and update demo.env with
   matching synthetic settings. Never add real credentials, URLs or private paths.
2. Review the workflow before enabling it. Copy demo.env, schema.json and
   .github/workflows/envguard.yml to the same paths in your repository.
   Check for existing files and merge changes by hand instead of overwriting.
3. Confirm all three paths are tracked. Open a pull request. The EnvGuard job
   checks the committed fixture on pull requests and can run manually once
   on the default branch. It does not read your deployed environment.
4. Keep sample keys and rules in the same PR when settings change.
   For a private local check, substitute --env .env in the command above.
   Keep that file ignored. Key names and file paths can appear in diagnostics.

## Optional pre-commit check

If your team uses pre-commit, add the following repository entry under repos
in .pre-commit-config.yaml. Keep existing entries. Run pre-commit install once,
then pre-commit run envguard-validate --all-files to verify.

~~~yaml
repos:
  - repo: https://github.com/Shubham-malale/envguard
    rev: 92082afb04507309b9bf4e8a93bc7cb038767abd
    hooks:
      - id: envguard-validate
        args: [--env, demo.env, --schema, schema.json, --strict, --fail-on-extra]
~~~

[Other setups](https://shubham-malale.github.io/envguard/#ci) · [Share feedback](https://github.com/Shubham-malale/envguard/discussions/15)
"""


def bundles():
    html = (DOCS / "index.html").read_text(encoding="utf-8")
    presets = json.loads(re.search(
        r'<script id="presets" type="application/json">(.*?)</script>', html, re.S
    ).group(1))
    workflow = re.search(r'<pre id="workflow">(.*?)</pre>', html, re.S).group(1) + "\n"
    for name, kit in presets.items():
        if not re.fullmatch("[a-z0-9-]+", name):
            raise ValueError("Use a simple kit identifier")
        files = {
            "demo.env": kit["sample"] + "\n",
            "schema.json": json.dumps(kit["schema"], indent=2) + "\n",
            WORKFLOW: workflow,
            "SETUP.md": GUIDE,
        }
        buf = BytesIO()
        with ZipFile(buf, "w") as archive:
            for filename, text in files.items():
                entry = ZipInfo(filename)
                entry.create_system = 3
                entry.external_attr = 0o100644 << 16
                archive.writestr(entry, text.encode("utf-8"))
        yield DOCS / f"envguard-{name}.zip", buf.getvalue()


if __name__ == "__main__":
    for path, data in bundles():
        path.write_bytes(data)
        print(f"Built {path.name}")
