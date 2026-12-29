# humanpath

[![Tests](https://github.com/gsscala/humanpath/actions/workflows/test.yml/badge.svg)](https://github.com/gsscala/humanpath/actions/workflows/test.yml)
[![PyPI](https://img.shields.io/pypi/v/humanpath)](https://pypi.org/project/humanpath/)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)](https://github.com/gsscala/humanpath/blob/main/pyproject.toml)
[![License: MIT](https://img.shields.io/badge/code-MIT-blue)](https://github.com/gsscala/humanpath/blob/main/LICENSE)

humanpath generates mouse movements that look like a person made them. Each one starts
from a real recording and is adapted to your start point and target. It is pure Python,
has no dependencies, and takes about a millisecond per movement.

[Website and live demo](https://humanpath.gsscala.com) |
[Benchmark](https://github.com/gsscala/humanpath/tree/main/benchmark) |
[Changelog](https://github.com/gsscala/humanpath/blob/main/CHANGELOG.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/gsscala/humanpath/main/docs/paths-dark.svg">
  <img alt="Paths and speed profiles of ten movements by real people, humanpath, MIME-mouse, cursory, ghost-cursor, and pyclick. People speed up sharply, then slow down and correct. ghost-cursor moves at a constant speed and pyclick starts at full speed." src="https://raw.githubusercontent.com/gsscala/humanpath/main/docs/paths-light.svg">
</picture>

*The same ten movements by real people and five generators, rotated so that they all run
from left to right. They were picked at random.*

## Quick start

```console
pip install humanpath
```

```python
from humanpath import generate

path = generate((100, 100), (800, 450), size=40)
for x, y, seconds in path.points():
    ...
```

humanpath only computes paths. To move a real pointer, use
[human-input](https://github.com/gsscala/human-input), which is built on it, or pass the
points to any automation library.

## Comparison with other generators

We trained a classifier to tell generated movements from real ones and tested it on people
it had not seen. The score is ROC AUC, so lower is better: at 0.50 the classifier is
guessing, and at 1.00 it is always right.

| Generator | Approach | Web browsing | Pointing task | Time per movement |
| --- | --- | ---: | ---: | ---: |
| *Another real person* | | *0.60* | *0.53* | |
| **humanpath** | Recorded movements | **0.81** | **0.58** | 1 ms |
| [MIME-mouse](https://github.com/4LAU/MIME-mouse) | Neural network | 0.86 | 0.89 | 0.7 s |
| [mousecrack](https://github.com/puffinsoft/mousecrack) | Neural network | 0.93 | 0.94 | 0.5 s |
| [cursory](https://github.com/Vinyzu/cursory) at 125 Hz | Recorded movements | 0.94 | 0.90 | 2 ms |
| cursory at 60 Hz, its default | Recorded movements | 0.94 | 0.91 | 2 ms |
| [ABCurves](https://github.com/optima-manent/ABCurves) | Neural network | 0.99 | 0.99 | 60 ms |
| [human-input](https://github.com/Purgso/human-input) 0.1.0 | Splines | 1.00 | 1.00 | 1 ms |
| [HumanCursor](https://github.com/riflosnake/HumanCursor) | Bézier curves | 1.00 | 1.00 | 5 ms |
| [ghost-cursor](https://github.com/Xetera/ghost-cursor) | Bézier curves | 1.00 | 1.00 | not measured |
| [pyclick](https://github.com/patrikoss/pyclick) | Bézier curves | 1.00 | 1.00 | 6 ms |
| [WindMouse](https://github.com/AsfhtgkDavid/windmouse) | Simulated wind and gravity | 1.00 | 1.00 | 1 ms |
| [HumanMoveMouse](https://github.com/TomokotoKiyoshi/HumanMoveMouse) | Statistical mixture model | 1.00 | 1.00 | 4 ms |
| [nothingtoseehere](https://github.com/Super-44/nothingtoseehere) | Minimum jerk | 1.00 | 1.00 | 5 ms |
| [bumblebee](https://github.com/arpan404/bumblebee) | Curves with jitter | 1.00 | 1.00 | 2 ms |

Each generator imitated the same 1,000 movements per dataset, at the versions pinned in
[`rivals.json`](https://github.com/gsscala/humanpath/blob/main/benchmark/rivals.json) and
with default settings unless noted. Times are rough. They were measured on two CPU threads
while other runs were going.

Some context for reading the table:

- The web browsing column is the neutral test. It uses
  [AdSERP](https://zenodo.org/records/15236546), which humanpath has never seen. That
  dataset doesn't record target sizes, so we assumed 40 pixels.
- The pointing column favors humanpath. The people tested are not in its library, but they
  did the same task as the people who are.
- The lead over MIME-mouse on web browsing is small: 0.05, with a 95% interval of 0.02 to
  0.08.
- humanpath is still easier to spot than another person (0.81 against 0.60). A detector
  that sees many movements would do better than one that sees a single movement.
- We didn't test commercial bot detection, which also looks at far more than the mouse.
- ABCurves is made for games, so we had to guess its pixel scale.

You can [rerun all of this or add a generator](https://github.com/gsscala/humanpath/tree/main/benchmark).

## Usage

### Target size

`size` is the diameter of the target in pixels, or `(width, height)`. People slow down and
correct more for small targets, so pass the real size of what you are clicking. The path
ends somewhere inside the target, rarely at its exact center.

### Several targets

Pass a list to visit several targets in one continuous motion. At least one point falls
inside each of them.

```python
path = generate((0, 0), [(300, 200), (600, 300), (800, 450)], size=(80, 40))
```

### The same person every time

Some people are consistently slower than others. Pick one `tempo` and keep it for the whole
session. It is measured in standard deviations between people: 0 is average, positive is
slower.

```python
import random

rng = random.Random(42)
tempo = rng.gauss(0, 1)
path = generate((100, 100), (800, 450), 40, tempo=tempo, rng=rng)
```

Passing a seeded `rng` also makes the results repeatable.

### Parameters

| Parameter | Default | Meaning |
| --- | --- | --- |
| `start` | | Where the pointer is, as `(x, y)` |
| `end` | | Center of the target, or a list of centers |
| `size` | | Diameter of the targets, or `(width, height)` |
| `tempo` | `0.0` | How slow this person usually is, in standard deviations |
| `speed` | `1.0` | Divides every duration, so 2 is twice as fast |
| `variability` | `1.0` | How far to stray from the chosen recording; 0 is not at all |
| `duration_limits` | `(0.01, 5.0)` | Shortest and longest movement in seconds, before `speed` |
| `rng` | shared | A `random.Random` to draw from |

### The result

`generate` returns a `Trajectory` with three lists, `xs`, `ys`, and `times`, at 125 points
per second like a standard USB mouse. It also has `duration`, `points()`, and `speeds()`.

To look at one, run `pip install "humanpath[plot]"`:

```python
from humanpath.plotting import plot

plot(path, (800, 450), 40).savefig("path.png")
```

## How it works

The package contains 3,000 movements that 131 people made in a point-and-click task. For
each request it picks a recording made under similar conditions: a target about as hard to
hit (by [Fitts's law](https://en.wikipedia.org/wiki/Fitts%27s_law)), in a similar
direction, by someone of similar tempo.

It then fits that recording to your start and target and slightly varies the duration,
timing, curvature, and landing point, so paths don't repeat. The hesitation, overshoot, and
corrections come from the person who was recorded. For targets harder than any in the data,
Fitts's law extends the duration and the corrections shrink with the target.

## Limits

- The recordings were made in browsers at 60 Hz. Paths have 125 points per second, but
  nothing finer than the recordings is modeled.
- The recordings cover targets between 3 and 19 target widths away. Anything outside that
  range is extrapolated.
- Dragging, scrolling, and idle movement are not covered.

## Contributing

Bug reports and new generators for the benchmark are welcome. See
[CONTRIBUTING.md](https://github.com/gsscala/humanpath/blob/main/CONTRIBUTING.md).

## License

The code is under the [MIT license](https://github.com/gsscala/humanpath/blob/main/LICENSE).
The recordings in `movements.bin` are adapted from Freihaut and Göritz,
[Longitudinal Study about the relationship between computer mouse usage and emotional
states](https://zenodo.org/records/6559329), under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See
[NOTICE](https://github.com/gsscala/humanpath/blob/main/NOTICE).
