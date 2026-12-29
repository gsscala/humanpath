"""Draw the still figures with the output of the Python package.

python site/dev/make_figures.py
"""

import random
import sys
from cmath import rect
from math import atan2, hypot, log2
from pathlib import Path

SITE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SITE.parent / "src"))

from humanpath import generate, scroll
from humanpath.library import load_library
from humanpath.scrolling import wheel

# The page sets these for its theme. The colors after the comma are for other viewers.
INK, PINK = "var(--ink,#2b1230)", "var(--pink,#b80058)"
GREEN, FAINT = "var(--disc,#c3deb4)", "var(--faint,#b9adbd)"


def line(points, color, width=1.5, opacity=1.0):
    data = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    return (
        f'<polyline points="{data}" fill="none" style="stroke:{color}" stroke-width="{width}" '
        f'stroke-linejoin="round" stroke-linecap="round" opacity="{opacity}"/>'
    )


def dots(points, color, radius=2.2):
    data = "".join(f"M{x:.1f} {y:.1f}h0" for x, y in points)
    return (
        f'<path d="{data}" style="stroke:{color}" stroke-width="{2 * radius}" '
        f'stroke-linecap="round"/>'
    )


def circle(center, diameter):
    x, y = center
    return f'<circle cx="{x}" cy="{y}" r="{diameter / 2}" style="fill:{GREEN}"/>'


def spot(point, color=INK):
    return (
        f'<circle cx="{point[0]:.1f}" cy="{point[1]:.1f}" r="5" style="fill:{color}"/>'
    )


def trail(path, color=PINK, radius=2.2):
    points = list(zip(path.xs, path.ys))
    return line(points, color, 1.2) + dots(points, color, radius)


def speed(path, origin, scale, color=PINK):
    """Speed over time as an area; ``scale`` is pixels per second and per (px/s)."""
    x0, y0 = origin
    speeds = path.speeds()
    speeds[0] = speeds[-1] = 0.0
    points = [
        (x0 + t * scale[0], y0 - v * scale[1]) for t, v in zip(path.times, speeds)
    ]
    area = "L".join(f"{x:.1f} {y:.1f}" for x, y in points)
    return f'<path d="M{area}Z" style="fill:{color}" opacity=".16"/>' + line(
        points, color, 1.8
    )


def baseline(x0, x1, y):
    return f'<path d="M{x0} {y}H{x1}" style="stroke:{INK}" stroke-width="1"/>'


def save(name, width, height, *parts):
    (SITE / "assets" / f"{name}.svg").write_text(
        f'<svg id="drawing" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}">' + "".join(parts) + "</svg>\n"
    )


def size_figure(seed):
    parts = []
    for row, size in enumerate((110, 14)):
        y = 65 + row * 130
        start, end = (20, y + 20), (370, y - 5)
        path = generate(start, end, size, rng=random.Random(seed))
        parts += [circle(end, size), trail(path), spot(start)]
        parts += [baseline(450, 640, y + 40), speed(path, (450, y + 40), (150, 0.021))]
    save("size", 640, 260, *parts)


def series_figure(seed):
    start, ends = (24, 210), [(170, 50), (330, 190), (480, 60), (606, 170)]
    path = generate(start, ends, 52, rng=random.Random(seed))
    save(
        "series", 640, 240, *(circle(end, 52) for end in ends), trail(path), spot(start)
    )


def tempo_figure(seed):
    """The same six movements by a quick and a slow person, one after the other."""
    parts = []
    for row, tempo in enumerate((-1.5, 1.5)):
        y, clock, rng = 90 + row * 110, 0.0, random.Random(seed)
        parts.append(baseline(0, 640, y))
        for _ in range(6):
            path = generate((0, 0), (420, 80), 40, tempo=tempo, rng=rng)
            parts.append(speed(path, (clock * 92, y), (92, 0.0155)))
            clock += path.duration + 0.12
        print(f"tempo {tempo}: {clock:.2f} s")
    save("tempo", 640, 210, *parts)


def method_figures(seed):
    """One recording: as it is, fitted to a new target, and varied."""
    library = load_library()
    start, end, size = (24, 200), (340, 62), 44
    dx, dy = end[0] - start[0], end[1] - start[1]
    difficulty = log2(1 + hypot(dx, dy) / size)
    chosen, others = None, []

    class Spy(random.Random):
        """Learn which recording was matched."""

        def choices(self, population, **kwargs):
            nonlocal chosen, others
            picked = super().choices(population, **kwargs)
            chosen, others = picked[0], super().choices(population, k=24, **kwargs)
            return picked

    generate(start, end, size, rng=Spy(seed))

    def drawn(index, origin, turn):
        recording = library._recording(index)
        for a, b in zip(recording.along, recording.lateral):
            point = complex(a, b) * turn
            yield origin[0] + point.real, origin[1] + point.imag

    # The recordings as they were made, but all from one point and equally long.
    middle = (110, 172)
    fan = {
        i: list(drawn(i, middle, rect(158, library.angle[i])))
        for i in [*others, chosen]
    }
    parts = [line(fan[i], FAINT, 1.5) for i in others]
    save("method-pick", 380, 250, *parts, line(fan[chosen], INK, 2.5), spot(middle))

    fitted = list(drawn(chosen, start, complex(dx, dy)))
    save(
        "method-fit",
        380,
        250,
        circle(end, size),
        line(fitted, INK, 1.2),
        dots(fitted, INK),
        spot(start),
    )

    varied = []
    for number in range(14):
        rng = random.Random(number)
        rng.choices = lambda *_, rng=rng, **__: (rng.random(), [chosen])[1]
        path = generate(start, end, size, rng=rng)
        varied.append(line(zip(path.xs, path.ys), PINK, 1.3, 0.75))
    save("method-vary", 380, 250, circle(end, size), *varied, spot(start))
    print("angle between recording and request:", library.angle[chosen] - atan2(dy, dx))
    print("difficulty:", library.difficulty[chosen], difficulty)


def stairs(notches, origin, scale, color, added=()):
    """Every notch as a stroke from where the page was to where it went, over time.

    ``scale`` is pixels per second and per notch.
    """
    (x0, y0), position = origin, 0
    treads, marks, new = [], [], []
    for number, (time, step) in enumerate(notches):
        x, y = x0 + time * scale[0], y0 + position * scale[1]
        if number:
            treads.append(f"H{x:.1f}")
        treads.append(f"{'V' if number else f'M{x:.1f} '}{y + step * scale[1]:.1f}")
        stroke = f"M{x:.1f} {y:.1f}v{step * scale[1]:.1f}"
        (new if number in added else marks).append(stroke)
        position += step

    def path(parts, stroke, more):
        data = "".join(parts)
        return f'<path d="{data}" fill="none" style="stroke:{stroke}" {more}/>'

    return (
        path(treads, color, 'opacity=".45"')
        + path(marks, color, 'stroke-width="3"')
        + (path(new, PINK, 'stroke-width="3"') if new else "")
    )


def resize_figure(seed):
    """One recorded scroll, and the same with notches added in the middle."""

    class Recorded(int):
        """Tells the notches of a recording from added ones."""

    rng = random.Random(seed)
    recorded = wheel._choose(wheel.shared_shelf(), 9, True, rng)
    marked = recorded._replace(steps=[Recorded(step) for step in recorded.steps])
    steps, gaps = wheel._resize(marked, 14, rng)
    seen, added = set(), set()
    for number, step in enumerate(steps):
        if id(step) in seen or not isinstance(step, Recorded):
            added.add(number)
        seen.add(id(step))

    def timed(steps, gaps):
        times = [sum(gaps[:i]) for i in range(len(steps))]
        return list(zip(times, steps))

    before, after = timed(recorded.steps, recorded.gaps), timed(steps, gaps)
    scale = (560 / after[-1][0], 13)
    middle = set(range(3, len(steps) - 3))
    assert len(added) == 5 and added <= middle and set(steps) == {1}, (
        "pick another seed"
    )
    print(f"resized: {len(added)} notches added, {after[-1][0]:.2f} s")
    parts = [
        stairs(before, (6, 8), scale, INK),
        stairs(after, (6, 172), scale, INK, added),
    ]
    save("scroll-resize", 600, 362, *parts)


def scroll_still_figure(seed):
    """Shown when scripts are off: a person, humanpath and a constant delay."""
    rng = random.Random(seed)
    one = rng.choice(wheel.shared_shelf()[12, True])
    real = [(sum(one.gaps[:i]), step) for i, step in enumerate(one.steps)]
    rows = (
        (INK, real),
        (PINK, list(scroll(12, rng=rng))),
        (INK, [(i / 10, 1) for i in range(12)]),
    )
    longest = max(notches[-1][0] for _, notches in rows)
    parts = [
        stairs(notches, (4 + row * 220, 8), (190 / longest, 14), color)
        for row, (color, notches) in enumerate(rows)
    ]
    print(f"still: longest {longest:.2f} s")
    save("scroll-still", 660, 184, *parts)


if __name__ == "__main__":
    size_figure(4)
    series_figure(3)
    tempo_figure(5)
    method_figures(11)
    resize_figure(46)
    scroll_still_figure(5)
