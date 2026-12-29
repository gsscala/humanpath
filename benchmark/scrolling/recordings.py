"""Load wheel scrolling recorded from real people.

- adserp: Latifzadeh et al., https://zenodo.org/records/15236546 (CC BY 4.0),
  ``mouse-movement-data.zip``. 47 people looked for products on search result pages.
  Source of the bundled library.
- balabit: https://github.com/balabit/Mouse-Dynamics-Challenge. 10 people at work on
  remote computers. Used only to test, never redistributed.

A recording is a list of ``(seconds, step)`` with one entry per notch of the wheel, where
the step is 1 down and -1 up. Browsers and remote desktops deliver input at about 60 Hz.
"""

from __future__ import annotations

import csv
import io
import zipfile
from pathlib import Path

BREAK = 10.0  # Seconds without scrolling that end a recording.
PAUSE = 0.5  # Seconds that separate one scroll from the next.
FEWEST = 5  # Notches in a scroll.

Recording = list[tuple[float, int]]


def is_held_out(user: int) -> bool:
    """A quarter of the AdSERP participants never contribute to the library."""
    return user % 4 == 3


def split_at_breaks(events: Recording) -> list[Recording]:
    runs: list[Recording] = []
    for time, step in events:
        if not runs or time - runs[-1][-1][0] > BREAK:
            runs.append([])
        runs[-1].append((time, step))
    return runs


def load_adserp(path) -> dict[int, list[Recording]]:
    people: dict[int, list[Recording]] = {}
    with zipfile.ZipFile(path) as archive:
        for name in sorted(n for n in archive.namelist() if n.endswith(".csv")):
            with archive.open(name) as source:
                rows = list(csv.DictReader(io.TextIOWrapper(source, "utf-8")))
            user = int(name.rsplit("/", 1)[-1][1:4])
            people.setdefault(user, []).extend(split_at_breaks(_wheel_steps(rows)))
    return people


def _wheel_steps(rows: list[dict]) -> Recording:
    """Find the direction of wheel events from how the page moved afterwards."""
    events: Recording = []
    waiting: list[float] = []
    position, step = 0.0, 0
    for row in rows:
        time = int(row["timestamp"]) / 1000
        if row["event"] == "wheel":
            waiting.append(time)
        elif row["event"] == "scroll":
            moved = float(row["ypos"]) - position
            position += moved
            if moved:
                step = 1 if moved > 0 else -1
                events += [(earlier, step) for earlier in waiting]
                waiting = []
    # At the end of a page the wheel turns without moving anything.
    return events


def load_balabit(folder) -> dict[int, list[Recording]]:
    people: dict[int, list[Recording]] = {}
    for path in sorted(Path(folder).glob("*_files/user*/session_*")):
        events: Recording = []
        with open(path) as source:
            for row in csv.DictReader(source):
                if row["button"] == "Scroll":
                    step = 1 if row["state"] == "Down" else -1
                    events.append((float(row["client timestamp"]), step))
        people.setdefault(int(path.parent.name[4:]), []).extend(split_at_breaks(events))
    return people


def movements(run: Recording, pause: float, fewest: int) -> list[Recording]:
    """Cut a recording into scrolls from one place to another, separated by pauses."""
    pieces: list[Recording] = []
    for time, step in run:
        if not pieces or time - pieces[-1][-1][0] > pause:
            pieces.append([])
        pieces[-1].append((time, step))
    return [
        piece
        for piece in pieces
        if len(piece) >= fewest and sum(step for _, step in piece)
    ]
