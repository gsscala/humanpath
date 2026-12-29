# humanpath

[![Tests](https://github.com/gsscala/humanpath/actions/workflows/test.yml/badge.svg)](https://github.com/gsscala/humanpath/actions/workflows/test.yml)
[![PyPI](https://img.shields.io/pypi/v/humanpath)](https://pypi.org/project/humanpath/)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)](https://github.com/gsscala/humanpath/blob/main/pyproject.toml)
[![License: MIT](https://img.shields.io/badge/code-MIT-blue)](https://github.com/gsscala/humanpath/blob/main/LICENSE)

humanpath is the state of the art in human-like mouse movement and scrolling. In our
benchmark, it comes closer to real people than all 12 other mouse movement tools and all 35
other scrolling tools. Each movement starts from a real recording and is adapted to where
you want to go. It is pure Python, has no dependencies, and takes about a millisecond per
movement.

**Want to give your AI agent human hands?** Use
[humanhands](https://humanhands.gsscala.com), an MCP server and Python library that moves,
clicks, scrolls, and types with humanpath and [humankeys](https://humankeys.gsscala.com).

**It gets through reCAPTCHA.** AI agents have used humanhands, which moves the mouse and scrolls with
humanpath, to fill in and send forms on three live sites protected by Google's reCAPTCHA. All
three were accepted, and none showed a challenge.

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

To scroll, say how many notches the wheel should turn:

```python
from humanpath import scroll

for time, step in scroll(12):  # Negative numbers scroll up.
    ...  # Turn the wheel one notch: down if step is 1, up if it is -1.
```

humanpath only computes when and where. To move a real pointer, use
[humanhands](https://humanhands.gsscala.com), which is built on it, or pass the
results to any automation library.

## Comparison with other generators

### Mouse movements

We trained a classifier to tell generated movements from real ones and tested it on people
it had not seen. It sees only the movement, so the score measures exactly that. The score
is ROC AUC, so lower is better: at 0.50 the classifier is guessing, and at 1.00 it is always
right. humanpath beats every other tool on both datasets, neural networks included.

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

Web browsing movements are from [AdSERP](https://zenodo.org/records/15236546), an unrelated
study, with targets taken to be 40 pixels wide. The pointing task is the one in humanpath's
library, done by other people.

### Scrolling

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/gsscala/humanpath/main/docs/scrolling-dark.svg">
  <img alt="Ten scrolls by real people, humanpath, nativewright, CloakBrowser, humanjs, and ghost-cursor, with a mark for every wheel event. People and humanpath turn the wheel in uneven strokes. humanjs sends a dense stream of events and ghost-cursor a single one." src="https://raw.githubusercontent.com/gsscala/humanpath/main/docs/scrolling-light.svg">
</picture>

*The same ten scrolls of 7 to 10 notches, picked at random. Each mark is a wheel event.*

We tested 35 other tools in the same way. This classifier sees when each wheel event
arrives and in which direction it goes. On product search, humanpath is on par with a real
person: the difference is within the margin of error.

| Generator | Approach | Product search | Office work |
| --- | --- | ---: | ---: |
| *Another real person* | | *0.63* | *0.47* |
| **humanpath** | Recorded scrolls | **0.66** | **0.95** |
| [nativewright](https://github.com/lipski-lite/nativewright) | Flicks with recorded statistics | 0.95 | 0.98 |
| [humaninput](https://github.com/towa0/humaninput) | Random delays, faster midway | 0.96 | 0.99 |
| [geefox](https://github.com/gee-fox/geefox) | Steps that speed up and slow down | 0.96 | 0.99 |
| [definitely-not-a-robot](https://github.com/dougwithseismic/definitely-not-a-robot) | Bursts and pauses | 0.97 | 0.99 |
| [invisible-playwright](https://github.com/oss-invisible/core) | Notches at 55 to 115 ms | 0.98 | 0.99 |
| [Myuri](https://github.com/JWriter20/myuri), mouse wheel mode | Fitted wheel model | 0.99 | 1.00 |
| [universal-web-api](https://github.com/lumingya/universal-web-api) | Steps at random delays | 0.99 | 0.99 |
| [human-browser-use](https://github.com/andyless/human-browser-use) | Flick with inertia | 0.99 | 1.00 |
| 28 others, listed below | | 1.00 | 0.98 to 1.00 |

The others are [Chromix](https://github.com/xiaozhou26/Chromix),
[CloakBrowser](https://github.com/CloakHQ/CloakBrowser),
[cloakbrowser-human](https://github.com/evelaa123/cloakbrowser-human),
[emunium](https://github.com/DedInc/emunium),
[ghost-cursor](https://github.com/Xetera/ghost-cursor),
[ghost-scroll](https://github.com/Alverrt/ghost-scroll),
[hero](https://github.com/ulixee/hero),
[human-behavior-playwright](https://github.com/waxei/human_behavior_playwright),
[human-behavior-simulation-kit](https://github.com/DSAXXx54/human-behavior-simulation-kit),
[human-control.js](https://github.com/seonggukchoi/human-control.js),
[human-cursor](https://github.com/iamashishk/human-cursor),
[HumanCursor](https://github.com/riflosnake/HumanCursor),
[HumaniPy](https://github.com/ShreenidhiHD/HumaniPy),
[humanjs](https://github.com/totigm/humanjs),
[HumanScroll](https://github.com/KrAsH-CoD3/HumanScroll),
[Imposter](https://github.com/TheGP/Imposter),
[Moltskin-Browser](https://github.com/yushui2022/Moltskin-Browser),
Myuri in its default touchpad mode,
[nothingtoseehere](https://github.com/Super-44/nothingtoseehere),
[openchrome](https://github.com/shaun0927/openchrome),
[phantomwright](https://www.npmjs.com/package/phantomwright),
[playwright-cursor-humanizer](https://github.com/orangetiger6/playwright-cursor-humanizer),
[pydoll](https://github.com/autoscrape-labs/pydoll),
[Scroller](https://github.com/hayj/Scroller),
[shy-mouse](https://github.com/AB6162/shy-mouse-playwright),
[vibatchium](https://github.com/trueoriginlabs/vibatchium),
[wayfern-humanize](https://github.com/zhom/wayfern-humanize),
[webcmd](https://github.com/agentrhq/webcmd).

Product search has new people from the study behind humanpath's library. Office work is an
unrelated dataset recorded over remote desktop, where real people from the first study also
score 0.95. A neural network that reads the notches one by one agrees: on product search it
scores 0.59 for humanpath, 0.53 for another person, and 0.88 for the best of the five tools
we tried it on.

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

### The path

`generate` returns a `Trajectory` with three lists, `xs`, `ys`, and `times`, at 125 points
per second like a standard USB mouse. It also has `duration`, `points()`, and `speeds()`.

To look at one, run `pip install "humanpath[plot]"`:

```python
from humanpath.plotting import plot

plot(path, (800, 450), 40).savefig("path.png")
```

### Scrolling

`scroll(notches)` goes to a place known in advance. Farther than 40 notches it takes several
scrolls with short pauses in between. `browse(notches)` reads its way there: it stops to
look and sometimes goes back a little.

Both return a list of notches, each with a `time` in seconds since the first and a `step` of
1 or -1. The list also has a `duration`. Going back is part of how people scroll, so there
can be more notches than you asked for, but they always add up. With Playwright:

```python
import time
from humanpath import browse

start = time.perf_counter()
for due, step in browse(30):
    time.sleep(max(0, start + due - time.perf_counter()))
    page.mouse.wheel(0, 100 * step)
```

One notch usually moves a page by 100 or 120 pixels. Both functions take these options:

| Parameter | Default | Meaning |
| --- | --- | --- |
| `person` | anybody | Whose recordings to use, from `humanpath.scrolling.choose_person()` |
| `variability` | `1.0` | How far to stray from the recorded times; 0 is not at all |
| `rng` | new | A `random.Random` to draw from |

Keep one `person` for a whole session, since some people turn the wheel several times as
fast as others.

## How it works

The package contains 3,000 movements that 131 people made in a point-and-click task. For
each request it picks a recording made under similar conditions: a target about as hard to
hit (by [Fitts's law](https://en.wikipedia.org/wiki/Fitts%27s_law)), in a similar
direction, by someone of similar tempo.

It then fits that recording to your start and target and slightly varies the duration,
timing, curvature, and landing point, so paths don't repeat. The hesitation, overshoot, and
corrections come from the person who was recorded. For targets harder than any in the data,
Fitts's law extends the duration and the corrections shrink with the target.

For scrolling, the package has 10,433 scrolls by 34 people who looked for products on search
result pages. It picks one of about the right length, preferably in the same direction, and
adds or removes notches in the middle. That keeps how the person started and slowed down.
`browse` also follows their pauses and the order in which they went up and down.

## Contributing

Bug reports and new generators for the benchmark are welcome. See
[CONTRIBUTING.md](https://github.com/gsscala/humanpath/blob/main/CONTRIBUTING.md).

## License

The code is under the [MIT license](https://github.com/gsscala/humanpath/blob/main/LICENSE).
The recordings in `movements.bin` are adapted from Freihaut and Göritz,
[Longitudinal Study about the relationship between computer mouse usage and emotional
states](https://zenodo.org/records/6559329), and those in `scrolling.bin` from Latifzadeh,
Gwizdka, and Leiva, [AdSERP](https://zenodo.org/records/15236546). Both are under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See
[NOTICE](https://github.com/gsscala/humanpath/blob/main/NOTICE).
