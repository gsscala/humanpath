# Contributing

You need [uv](https://docs.astral.sh/uv/). Before opening a pull request, run:

```console
uv run --extra plot pytest
uv run ruff check
uv run ruff format
```

`tests/golden.json` and `tests/golden_scrolling.json` hold the exact output for fixed
seeds. If you change how paths or scrolls are generated on purpose, run
`uv run tests/update_golden.py` or `uv run tests/update_golden_scrolling.py` and include
benchmark scores from before and after. [benchmark/README.md](benchmark/README.md) and
[benchmark/scrolling/README.md](benchmark/scrolling/README.md) explain how to get them.

To add a generator to the comparison, see
[Adding a generator](benchmark/README.md#adding-a-generator).

## Releasing

1. Update the version with `uv version --bump minor` (or `patch`) and describe the changes
   in `CHANGELOG.md`.
2. Merge to `main`.
3. Publish a GitHub release tagged `v` plus the version, such as `v0.2.0`. The publish
   workflow tests, builds, and uploads it to PyPI.
