# bacon

Command line client for the [Bacon Ipsum](https://baconipsum.com/json-api/) public API: meaty placeholder text on demand.

## Install

Requires Python 3.15 or newer.

```shell
uv tool install .
# or run without installing
uv run bacon --help
```

## Usage

```shell
# One paragraph of bacon-flavored filler text (the default)
bacon

# Three paragraphs of meat only, not starting with "Bacon ipsum dolor sit amet"
bacon -p 3 -t all-meat --no-lorem

# Exactly five sentences, as JSON
bacon -s 5 -f json

# Show debug logs (on stderr)
bacon -v
```

| Option | Description |
| --- | --- |
| `-t`, `--type` | `all-meat` or `meat-and-filler` (default) |
| `-p`, `--paras` | Number of paragraphs (default 1) |
| `-s`, `--sentences` | Number of sentences; overrides `--paras` |
| `-l`, `-n`, `--lorem`, `--no-lorem` | Start with "Bacon ipsum dolor sit amet" (default on) |
| `-f`, `--format` | `json`, `text` (default), or `html` |
| `-v`, `--verbose` | Debug logs on stderr |
| `--version` | Show the version |
| `-h`, `--help` | Show help |

Generated text goes to stdout and logs go to stderr.
A network failure or non-2xx response from the API logs an error and exits with status 1.
The whole request should finish within a 30 s overall deadline, checked on each response hop (redirects are capped at 5) and between body chunks, so a single stalled read can overrun it by up to the 10 s per-phase timeout (about 30 s is a soft bound).
The response body may not exceed 1 MiB (the request asks for uncompressed text); breaching either limit logs an error and exits with status 1.
Terminal control characters (escape sequences and other control codes, except newlines and tabs) are stripped from the output.

### Environment variables

- Each option can be set with a `BACON_`-prefixed variable: `BACON_TYPE`, `BACON_PARAS`, `BACON_SENTENCES`, `BACON_LOREM`, `BACON_FORMAT`, `BACON_VERBOSE`.
- `BACON_DEBUG=1` forces debug logging.
- `BACON_DEV=1` formats logs with the `rich` handler.

## Development

Uses [uv](https://docs.astral.sh/uv/). Dependency groups (`dev`, `test`, `lint`) are installed by default.

```shell
uv sync                                  # create/update .venv with all default groups
uv run bacon -p 2                        # run the CLI from the working tree
uv format                                # format code (ruff format); add --check to verify only
uv run ruff check                        # lint (add --fix to apply safe fixes)
uv check                                 # type check (ty)
uv run pytest --cov --cov-report=term-missing   # tests with coverage
uv run pyproject-fmt pyproject.toml      # format pyproject.toml (add --check to verify only)
uv build                                 # build sdist and wheel into dist/
uv lock --upgrade                        # refresh uv.lock
git clean -fdXn                          # preview removal of ignored files (build output, caches); drop -n to delete
```
