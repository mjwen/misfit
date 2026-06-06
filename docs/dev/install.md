# Dev installation

## Installation

Optionally create and activate a dedicated environment, then clone and install the
project in editable mode:

```shell
git clone <misfit-repository-url>
cd misfit
pip install -e ".[test]"
```

## Build the docs

The documentation is built with [Jupyter Book 2.0](https://jupyterbook.org). Install
the documentation requirements from the project root:

```shell
pip install -e ".[doc]"
```

Then start a local documentation server:

```shell
cd docs
jupyter-book start
```

Alternatively, build static HTML or PDF output:

```shell
jupyter-book build --html
jupyter-book build --pdf
```
