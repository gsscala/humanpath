# Scrolling benchmark

Measures how easily a classifier tells generated scrolling from real scrolling. Everything
is written to `benchmark/scrolling/work/`. Run the commands from the repository root.

1. Download the recordings. The second dataset has no explicit license, so nothing from it
   is part of this repository:

   ```console
   mkdir -p benchmark/scrolling/work
   curl -Lo benchmark/scrolling/work/adserp.zip "https://zenodo.org/records/15236546/files/mouse-movement-data.zip?download=1"
   git clone --depth 1 https://github.com/balabit/Mouse-Dynamics-Challenge benchmark/scrolling/work/balabit-data
   ```

2. Choose the scrolls to imitate:

   ```console
   uv run benchmark/scrolling/prepare.py adserp benchmark/scrolling/work/adserp.zip
   uv run benchmark/scrolling/prepare.py balabit benchmark/scrolling/work/balabit-data --elsewhere benchmark/scrolling/work/adserp.zip
   ```

3. Download the other generators at pinned versions (needs git and npm) and their
   dependencies:

   ```console
   python benchmark/scrolling/fetch_rivals.py
   uv venv benchmark/scrolling/work/env
   uv pip install -p benchmark/scrolling/work/env -r benchmark/scrolling/requirements.txt
   ```

4. Run generators, listed in [`generators.py`](generators.py). The sandbox needs Linux and
   [bubblewrap](https://github.com/containers/bubblewrap). It keeps third-party code off
   the network and away from your files.

   ```console
   benchmark/scrolling/sandbox.sh humanpath adserp
   benchmark/scrolling/sandbox.sh nativewright adserp
   ```

5. Score them. `human` stands for other real people and is the score to aim for:

   ```console
   uv run benchmark/scrolling/score.py adserp human humanpath nativewright
   uv run --with torch benchmark/scrolling/score.py adserp human humanpath --neural
   ```

   `--match-speed` first stretches every scroll to its real duration, so that only the
   rhythm counts.

## What is compared

A scroll is a run of at least five notches with less than half a second between them. A
generator is told how far each one went, up or down, and nothing else. There are 572
scrolls by 10 people from AdSERP and 1,080 by 9 people from Balabit.

The classifier sees when each wheel event arrived, rounded to 60 frames per second, and its
direction. It does not see how many pixels an event moved the page, because that depends on
the mouse and the system. This favors tools that send odd amounts.

Some tools can only scroll to an element and do nothing if it is already in view. Those
tasks are left out for them, which leaves at least 526 on AdSERP and 1,024 on Balabit.

## The two datasets

- **AdSERP** recorded 47 people who looked for products on search result pages. humanpath's
  library comes from the same study. The people tested are a quarter of the participants
  and are not in the library.
- **Balabit** recorded 10 people at work on remote computers. Seven of the nine we use
  rarely have two notches closer than about 0.1 s apart unless they arrive at the same
  moment. We think that is the remote connection and not their fingers. Real people from
  AdSERP score 0.95 against Balabit's (`elsewhere`), so a generator that imitates AdSERP
  perfectly would score the same. We left out user 20, whose events look like a touchpad's.

We looked for a third dataset and found none that records single notches with their
direction.

## Adding a generator

Write a function in `generators.py` decorated with `@generator("name")`. It returns a
callable that maps a task (`user`, `notches`) to rows of `[seconds, amount]`, one for each
wheel event, with the amount in notches of 100 pixels. Pin the source in `rivals.json`.

## Rebuilding the library

```console
uv run benchmark/scrolling/build_library.py benchmark/scrolling/work/adserp.zip
```

This reproduces `scrolling.bin` exactly.

## Notes on the comparison

Everyone recorded used a mouse wheel. Myuri by default and playwright-cursor-humanizer imitate
a touchpad, so they look different on purpose.
