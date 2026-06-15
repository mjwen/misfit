# Code style

## General style

Misfit uses [Ruff](https://docs.astral.sh/ruff/) to lint, sort imports, and format
Python source code, and uses [Prettier](https://prettier.io) to format YAML files.

## Docstring style

In-code docstrings follow the
[Google style](https://google.github.io/styleguide/pyguide.html#38-comments-and-docstrings).

## MyST Markdown

Misfit uses [MyST Markdown](https://mystmd.org) for project documentation.

## Check your code

Run Ruff manually to format and check Python code:

```shell
ruff check . --fix
ruff format .
```

Run Prettier manually to format YAML files:

```shell
prettier --write "**/*.yaml" "**/*.yml"
```

Alternatively, install [pre-commit](https://pre-commit.com) and run all configured
checks at once:

```shell
pip install pre-commit
pre-commit run --all-files --show-diff-on-failure
```

Install the checks as a Git hook with `pre-commit install`, and remove the hook with
`pre-commit uninstall`.
