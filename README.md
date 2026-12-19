# errata

a local knowledge base over your documents and notes. answers cite their
sources, and outdated claims get corrected instead of overwritten.

early development. install uv and run the workspace checks from the repository root:

```sh
UV_CACHE_DIR=.nightshift/uv-cache uv run ruff check
UV_CACHE_DIR=.nightshift/uv-cache uv run ruff format --check
UV_CACHE_DIR=.nightshift/uv-cache uv run pyright
UV_CACHE_DIR=.nightshift/uv-cache uv run pytest
```
