# Benchmark

Measures how easily a classifier tells generated movements from real ones. Scrolling has
[its own benchmark](scrolling/README.md). Everything is
written to `benchmark/work/`. Run the commands from the repository root.

1. Download the recordings (62 MB):

   ```console
   mkdir -p benchmark/work
   curl -Lo benchmark/work/pointing.json.gz "https://zenodo.org/records/6559329/files/MouseTask_dataset.json.gz?download=1"
   curl -Lo benchmark/work/adserp.zip "https://zenodo.org/records/15236546/files/mouse-movement-data.zip?download=1"
   ```

2. Choose the movements to imitate:

   ```console
   uv run benchmark/prepare.py pointing benchmark/work/pointing.json.gz
   uv run benchmark/prepare.py adserp benchmark/work/adserp.zip
   ```

3. Download the other generators at pinned versions (needs git) and their dependencies:

   ```console
   python benchmark/fetch_rivals.py
   uv venv benchmark/work/env
   uv pip install -p benchmark/work/env -r benchmark/requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu
   ```

4. Run generators, listed in [`generators.py`](generators.py). The sandbox needs Linux and
   [bubblewrap](https://github.com/containers/bubblewrap). It keeps third-party code off
   the network and away from your files. `mime` and `mousecrack` take several minutes per
   dataset.

   ```console
   benchmark/sandbox.sh humanpath adserp --limit 1000
   benchmark/sandbox.sh cursory adserp --limit 1000
   ```

   ghost-cursor is JavaScript and does not run in the sandbox; see
   [`ghost_cursor.mjs`](ghost_cursor.mjs).

5. Score them. `human` stands for other real people and is the score to aim for:

   ```console
   uv run benchmark/score.py adserp human humanpath cursory --limit 1000
   ```

Use the same `--limit` for everything you compare: with fewer movements the classifier
learns less, and every generator looks better.

## Adding a generator

Write a function in `generators.py` decorated with `@generator("name")`. It returns a
callable that maps a task (`start`, `end`, `target`, `width`, `user`) to rows of
`(seconds, x, y)`. Libraries built on `pyautogui` can be recorded with `VirtualDesktop`.
Pin the source in `rivals.json`.

## Rebuilding the library

```console
uv run benchmark/build_library.py benchmark/work/pointing.json.gz
```

This reproduces `movements.bin` exactly. A quarter of the participants are left out of it
and used only for the benchmark.

## Notes on the comparison

ABCurves is made for games, so we had to guess its pixel scale.
