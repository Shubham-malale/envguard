# Sync a local environment

Use this when every key in a shared template is mandatory. If you have optional keys, use a schema with `validate` instead. For a names-only comparison including extra keys, use `diff`.

## Install from source

Sync is in the main branch. The 0.3.4 package on PyPI predates this command. In a dedicated Python 3.10+ virtual environment, run the following.

~~~sh
git clone https://github.com/Shubham-malale/envguard.git
cd envguard
python -m pip install .
envguard sync --help
~~~

Change to the project containing your placeholder-only `.env.example`. Make sure Git ignores your local `.env`. Keep the template under version control.

## A teammate adds a setting

Suppose your template contains these three lines.

~~~dotenv
PORT=8000
MODE=test
API_URL=https://example.org
~~~

Your local file already contains a port, a comment and a setting specific to your machine.

~~~dotenv
# Local development
PORT=3000
LOCAL_ONLY=yes
~~~

1. Run `envguard sync`. The preview lists MODE and API_URL as missing. Nothing is written.
2. Review the names, then run `envguard sync --apply` to append `MODE=` and `API_URL=` in that order. The template values stay in the template. No existing assignment is changed or removed.
3. Set the two values locally. Run `envguard sync` again. It exits 0 once each template key is present and nonempty.
4. Run `envguard validate --strict` with your schema to check types, URLs and ranges. Sync only checks presence and blank values.

| Exit | Meaning |
| --- | --- |
| 0 | Every template key has a nonblank local value. Extra local keys are allowed. |
| 1 | Keys are missing or empty. A successful append still leaves blank assignments to fill. |
| 2 | Input or file error. Check syntax, paths and file permissions. |

A second apply skips existing names, even when their values are empty. Whitespace-only values count as empty. Zero and false are valid nonempty values.

## CI and private names

Use preview mode with sanitized fixtures. Never upload real environment files. For custom paths or shell prefixes, run this command in the checkout where the examples above are saved.

~~~sh
envguard sync --example contract.env --env local.env --allow-export --json --counts
~~~

For the original two files above, before applying, the result is

~~~json
{"command":"sync","ok":false,"exit_code":1,"counts":{"missing":2,"added":0,"empty":0}}
~~~

After applying, added keys are also counted as empty. Without `--counts`, reports list names. Keep private data out of key names and command arguments. The GitHub Action only supports validate and diff. It never applies changes.

## File handling

- Sync accepts UTF-8, an optional BOM and single-line assignments. It rejects duplicates, an empty template, invalid names and unclosed leading quotes. It does not evaluate shell code. Use `--allow-export` for an export prefix on either side.
- Missing targets are created only with `--apply` in an existing parent directory. New files request mode 0600 on POSIX. Existing files retain their permissions. The first line ending is used for new assignments, defaulting to LF.
- Use regular files in a trusted directory. Sync rejects symlink inputs, hard-linked targets and using the same file for both sides. It rechecks target identity and contents before appending.
- Run one writer at a time. The append is not a transaction. If interrupted during a write, review the end of the file before retrying.
