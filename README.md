A one-character slip in a saved ISSN fails the modulus-11 check digit.

[![Checks](https://github.com/bde-labs/issn-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/issn-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![Zero dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen) ![MIT](https://img.shields.io/badge/license-MIT-blue)

## Quickstart

```sh
uvx --from git+https://github.com/bde-labs/issn-check issn-check saved-issn.txt
pipx install git+https://github.com/bde-labs/issn-check
python3 -B -m issn_check samples/clean.txt
```

The last command prints:

```text
issn 0317-8471
```

`python3 -B -m issn_check samples/failing.txt` prints:

```text
error bad-check
```

## What it checks

The tool reads one saved ISSN, with an optional hyphen and trailing line feed. It checks the final character using modulus-11 weights 8 through 2 and prints a canonical form on success.

## Scope and non-goals

This tool does not look up a journal, read ISSN-L, or read a barcode. It checks a single file offline.

## Contributing

Issues, fixtures, and pull requests are welcome. Run `bash check` from the project directory; it uses the standard library and no network.
