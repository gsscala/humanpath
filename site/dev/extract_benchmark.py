"""Extract some movements and scrolls of the benchmarks for the comparison tables.

    python site/dev/extract_benchmark.py

Needs benchmark/work/adserp/ and benchmark/scrolling/work/adserp/, see benchmark/README.md.
Writes assets/benchmark.json with one flat [milliseconds, x, y, ...] list per generator and
movement, and assets/scrolling-benchmark.json with [milliseconds, notches, ...] lists.
"""

import json
from pathlib import Path

SITE = Path(__file__).resolve().parents[1]
WORK = SITE.parent / "benchmark" / "work" / "adserp"
COUNT = 12
NAMES = [
    "real",
    "human",
    "humanpath",
    "mime",
    "mousecrack",
    "cursory-125hz",
    "cursory",
    "abcurves",
    "human-input-0.1.0",
    "humancursor",
    "ghost-cursor",
    "pyclick",
    "windmouse",
    "humanmovemouse",
    "nothingtoseehere",
    "bumblebee",
]

WHEEL_WORK = SITE.parent / "benchmark" / "scrolling" / "work" / "adserp"
WHEEL_RANGE = range(8, 21)  # Notches. Long enough to see a rhythm.
WHEEL_NAMES = [
    "real",
    "human",
    "humanpath",
    "nativewright",
    "humaninput",
    "geefox",
    "definitely-not-a-robot",
    "invisible-playwright",
    "myuri-mouse",
    "universal-web-api",
    "human-browser-use",
    "constant",
]


def compact(path):
    """Round to milliseconds and pixels, at most one point every 8 ms."""
    origin, result, latest = path[0][0], [], None
    for index, (seconds, x, y) in enumerate(path):
        time = round(1000 * (seconds - origin))
        if latest is None or time - latest >= 8 or index == len(path) - 1:
            result += [time, round(x), round(y)]
            latest = time
    return result


def extract_scrolls():
    """The first scrolls of the benchmark with a length in WHEEL_RANGE."""

    def load(name):
        return json.loads((WHEEL_WORK / f"{name}.json").read_text())

    distances = [task["notches"] for task in load("tasks")]
    kept = [i for i, n in enumerate(distances) if abs(n) in WHEEL_RANGE][:COUNT]
    scrolls = {}
    for name in WHEEL_NAMES:
        recordings = load(name)
        scrolls[name] = [
            [
                value
                for time, amount in recordings[index]
                for value in (
                    round(1000 * (time - recordings[index][0][0])),
                    round(amount, 2),
                )
            ]
            for index in kept
        ]
    data = {
        "source": "Scrolls of real people: AdSERP, https://zenodo.org/records/15236546 (CC BY 4.0), modified",
        "notches": [distances[index] for index in kept],
        "scrolls": scrolls,
    }
    (SITE / "assets" / "scrolling-benchmark.json").write_text(
        json.dumps(data, separators=(",", ":"))
    )


def main():
    extract_scrolls()
    tasks = json.loads((WORK / "tasks.json").read_text())[:COUNT]
    paths = {
        name: [
            compact(p) for p in json.loads((WORK / f"{name}.json").read_text())[:COUNT]
        ]
        for name in NAMES
    }
    data = {
        "source": "Movements of real people: AdSERP, https://zenodo.org/records/15236546 (CC BY 4.0), modified",
        "tasks": [
            [*map(round, task["start"]), *map(round, task["end"])] for task in tasks
        ],
        "paths": paths,
    }
    (SITE / "assets" / "benchmark.json").write_text(
        json.dumps(data, separators=(",", ":"))
    )

    # Shown when scripts are off: a pointing task, whose target size is known.
    folder, number = WORK.parent / "pointing", 3
    task = json.loads((folder / "tasks.json").read_text())[number]
    left, top = task["start"][0] - 30, task["end"][1] - 60
    parts = []
    for name, color in (("real", "#2b1230"), ("humanpath", "#c0005c")):
        path = json.loads((folder / f"{name}.json").read_text())[number]
        points = [(round(x - left, 1), round(y - top, 1)) for _, x, y in path]
        line = " ".join(f"{x},{y}" for x, y in points)
        dots = "".join(f"M{x} {y}h0" for x, y in points)
        parts.append(
            f'<g fill="none" stroke="{color}" stroke-linecap="round">'
            f'<polyline points="{line}"/><path d="{dots}" stroke-width="4.4"/></g>'
        )
    x, y = task["target"][0] - left, task["target"][1] - top
    disc = (
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{task["width"] / 2:.1f}" fill="#fff"/>'
    )
    (SITE / "assets" / "still.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 520 380">'
        + disc
        + "".join(parts)
        + "</svg>\n"
    )


if __name__ == "__main__":
    main()
