# humanpath

[![Tests](https://github.com/gsscala/humanpath/actions/workflows/test.yml/badge.svg)](https://github.com/gsscala/humanpath/actions/workflows/test.yml)
[![PyPI](https://img.shields.io/pypi/v/humanpath)](https://pypi.org/project/humanpath/)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)](https://github.com/gsscala/humanpath/blob/main/pyproject.toml)
[![License: MIT](https://img.shields.io/badge/code-MIT-blue)](https://github.com/gsscala/humanpath/blob/main/LICENSE)

humanpath generates mouse movements and wheel scrolling that look like a person made them.
Each one starts from a real recording and is adapted to where you want to go. It is pure
Python, has no dependencies, and takes about a millisecond per movement.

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
[human-input](https://github.com/gsscala/human-input), which is built on it, or pass the
results to any automation library.

## Comparison with other generators

### Mouse movements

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
  [AdSERP](https://zenodo.org/records/15236546), whose pointer movements humanpath has
  never seen. That dataset doesn't record target sizes, so we assumed 40 pixels.
- The pointing column favors humanpath. The people tested are not in its library, but they
  did the same task as the people who are.
- The lead over MIME-mouse on web browsing is small: 0.05, with a 95% interval of 0.02 to
  0.08.
- humanpath is still easier to spot than another person (0.81 against 0.60). A detector
  that sees many movements would do better than one that sees a single movement.
- We didn't test commercial bot detection, which also looks at far more than the mouse.
- ABCurves is made for games, so we had to guess its pixel scale.

### Scrolling

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/gsscala/humanpath/main/docs/scrolling-dark.svg">
  <img alt="Ten scrolls by real people, humanpath, nativewright, CloakBrowser, humanjs, and ghost-cursor, with a mark for every wheel event. People and humanpath turn the wheel in uneven strokes. humanjs sends a dense stream of events and ghost-cursor a single one." src="https://raw.githubusercontent.com/gsscala/humanpath/main/docs/scrolling-light.svg">
</picture>

*The same ten scrolls of 7 to 10 notches, picked at random. Each mark is a wheel event.*

We tested 35 other tools in the same way. This classifier sees when each wheel event
arrives and in which direction it goes.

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

Some context for this table:

- The product search column favors humanpath. The people tested are not in its library, but
  they took part in the same study as the people who are.
- The office work column is an independent dataset, but a flawed one. Even real people from
  the first study score 0.95 on it, probably because it was recorded over a remote desktop
  connection that changed the timing.
- A neural network that reads the notches one by one agrees: 0.59 for humanpath, 0.53 for
  another person, and 0.88 for the best of the five tools we tried it on.
- Everyone tested used a mouse wheel. Tools that imitate a touchpad, such as Myuri by
  default and playwright-cursor-humanizer, look different on purpose.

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

## Limits

- The recordings were made in browsers at 60 Hz. Paths have 125 points per second, but
  nothing finer than the recordings is modeled.
- The recordings cover targets between 3 and 19 target widths away. Anything outside that
  range is extrapolated.
- Scrolling is for mouse wheels. Touchpads and touchscreens, which glide, are not covered.
- The scrolling recordings are from one kind of page. The longest scroll without a pause has
  23 notches, so longer ones repeat parts of a recording.
- Dragging and idle movement are not covered.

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
