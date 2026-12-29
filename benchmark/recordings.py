"""Load aimed movements recorded from real people.

Two datasets, both CC BY 4.0:

- pointing: Freihaut & Goeritz, https://zenodo.org/records/6559329
  (``MouseTask_dataset.json.gz``). Participants clicked targets on a 4x4 grid. Target
  positions and size are undocumented and were recovered from the click distribution;
  all scale with the width of the square task window. Source of the bundled library.
- adserp: https://zenodo.org/records/15236546 (``mouse-movement-data.zip``). Free
  browsing of search results; movements are separated by pauses. Not used by humanpath.
"""

from __future__ import annotations

import csv
import gzip
import io
import json
import zipfile
from typing import NamedTuple

import numpy as np

FRAME = 0.0167  # Browsers report movement once per 60 Hz frame.

_COLUMNS = {0: 0.405, 1: 0.571, 2: 0.739, 3: 0.238}
_ROWS = {0: 0.380, 1: 0.547, 2: 0.714, 3: 0.214}
_TARGET_DIAMETER = 0.038

_PAUSE = 0.3
_MIN_DISTANCE = 100.0
_ASSUMED_WIDTH = 40.0  # AdSERP does not record what people were aiming for.


class Recording(NamedTuple):
    user: int
    target: tuple[float, float]
    width: float
    t: np.ndarray  # Seconds from movement onset.
    x: np.ndarray
    y: np.ndarray

    @property
    def start(self) -> tuple[float, float]:
        return float(self.x[0]), float(self.y[0])

    @property
    def end(self) -> tuple[float, float]:
        return float(self.x[-1]), float(self.y[-1])


def is_held_out(user: int) -> bool:
    """A quarter of the pointing participants never contribute to the library."""
    return user % 4 == 3


def active_part(x, y, slack: float = 0.0) -> slice | None:
    """Locate the movement between dwelling at the start and at the end."""
    away = np.nonzero(np.hypot(x - x[0], y - y[0]) > slack)[0]
    moving = np.nonzero(np.hypot(np.diff(x), np.diff(y)) > 0)[0]
    if len(away) == 0 or len(moving) == 0:
        return None
    return slice(max(0, away[0] - 1), moving[-1] + 2)


def pin_gaps(t, x, y):
    """Keep the pointer in place between events instead of letting it glide."""
    gaps = np.nonzero(np.diff(t) > 2 * FRAME)[0]
    t = np.insert(t, gaps + 1, t[gaps + 1] - FRAME)
    x, y = np.insert(x, gaps + 1, x[gaps]), np.insert(y, gaps + 1, y[gaps])
    # The rest before onset belongs to reaction time, not to the movement.
    t[0] = max(t[0], t[1] - FRAME)
    keep = np.concatenate([[True], np.diff(t) > 1e-4])
    return t[keep] - t[0], x[keep], y[keep]


def _aimed(user, events, target, width) -> Recording | None:
    """Turn ``(seconds, x, y)`` events into a recording, or reject them."""
    t, x, y = np.array(events, float).T
    if np.any(np.diff(t) < 0):
        return None
    part = active_part(x, y, slack=2.0)
    if part is None or len(t[part]) < 6:
        return None
    t, x, y = pin_gaps(t[part], x[part], y[part])
    distance = np.hypot(x[-1] - x[0], y[-1] - y[0])
    path = np.hypot(np.diff(x), np.diff(y)).sum()
    miss = np.hypot(x[-1] - target[0], y[-1] - target[1])
    if not 0.12 <= t[-1] <= 3.0 or distance < 2 * width or path > 1.8 * distance:
        return None
    if miss > 0.6 * width:
        return None
    # In the pointing task the next target appeared only after the click, so some people
    # wandered while looking for it. Keep movements that were aimed from the start.
    ux, uy = (x[-1] - x[0]) / distance, (y[-1] - y[0]) / distance
    along = (x - x[0]) * ux + (y - y[0]) * uy
    lateral = (y - y[0]) * ux - (x - x[0]) * uy
    if along.min() < -0.05 * distance or np.abs(lateral).max() > 0.35 * distance:
        return None
    return Recording(user, target, width, t, x, y)


def _listify(value) -> list:
    if isinstance(value, dict):
        return [value[key] for key in sorted(value, key=int)]
    return [item for item in value if item is not None]


def _pointing_run(user: int, run: dict):
    events = [e for e in _listify(run["mTaskData"]) if "x" in e]
    order = _listify(run["taskInf"]["clickOrd"])
    window = run["disInf"]["windBounds"]["width"]
    clicks: dict[int, int] = {}
    for index, event in enumerate(events):
        if event["e"] == "Cl":
            clicks.setdefault(event["cN"], index)
    for number in range(1, 7):
        if number not in clicks or number + 1 not in clicks:
            continue
        cell = order[number]
        target = _COLUMNS[cell // 4] * window, _ROWS[cell % 4] * window
        piece = events[clicks[number] : clicks[number + 1] + 1]
        yield _aimed(
            user,
            [(e["t"] / 1000.0, e["x"], e["y"]) for e in piece],
            target,
            _TARGET_DIAMETER * window,
        )


def load_pointing(path) -> list[Recording]:
    with gzip.open(path) as source:
        users = json.load(source)
    return [
        recording
        for index, user in enumerate(users.values())
        for run in user.get("TaskData", {}).values()
        if run.get("mTaskData")
        for recording in _pointing_run(index, run)
        if recording is not None
    ]


def _split_at_pauses(rows):
    """Yield runs of movement uninterrupted by pauses, scrolling, or clicks."""
    piece: list[tuple[float, int, int]] = []
    for row in rows:
        if row["event"] == "mousemove":
            time = int(row["timestamp"]) / 1000.0
            if piece and time - piece[-1][0] > _PAUSE:
                yield piece
                piece = []
            piece.append((time, round(float(row["xpos"])), round(float(row["ypos"]))))
        elif row["event"] in ("scroll", "wheel", "mousedown", "blur", "pageshow"):
            yield piece
            piece = []
    yield piece


def load_adserp(path) -> list[Recording]:
    recordings = []
    with zipfile.ZipFile(path) as archive:
        for name in sorted(n for n in archive.namelist() if n.endswith(".csv")):
            user = int(name.rsplit("/", 1)[-1][1:4])
            with archive.open(name) as source:
                rows = csv.DictReader(io.TextIOWrapper(source, "utf-8"))
                for piece in _split_at_pauses(rows):
                    if len(piece) < 6:
                        continue
                    (_, x0, y0), (_, x1, y1) = piece[0], piece[-1]
                    if np.hypot(x1 - x0, y1 - y0) < _MIN_DISTANCE:
                        continue
                    recordings.append(
                        _aimed(user, piece, (float(x1), float(y1)), _ASSUMED_WIDTH)
                    )
    return [recording for recording in recordings if recording is not None]
