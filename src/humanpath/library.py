"""The library of recorded movements and how one is chosen from it."""

from __future__ import annotations

import json
import random
import sys
import zlib
from array import array
from bisect import bisect_left, bisect_right
from functools import cache
from itertools import accumulate
from math import cos, exp
from pathlib import Path
from typing import NamedTuple

_LIBRARY_PATH = Path(__file__).with_name("data") / "movements.bin"

# Matching kernels: how similar the conditions of a recorded movement have to be.
_DIFFICULTY_WIDTH = 0.15  # Bits.
_TEMPO_WIDTH = 0.4  # Standard deviations between people.
_DIRECTION_FOCUS = 4.0  # Von Mises concentration.


class Recording(NamedTuple):
    """A movement normalized to run from (0, 0) to (1, 0) in one unit of time."""

    along_error: float  # Landing error, in target radii.
    lateral_error: float
    duration: float
    along: list[float]
    lateral: list[float]


class Library(NamedTuple):
    fitts: tuple[float, float]
    bins: int
    position_scale: float
    difficulty: list[float]
    tempo: list[float]
    angle: list[float]
    along_error: list[float]
    lateral_error: list[float]
    duration: list[float]
    steps: array[int]

    def nearest_difficulty(self, difficulty: float) -> float:
        return min(self.difficulty[-1], max(self.difficulty[0], difficulty))

    def typical_duration(self, difficulty: float) -> float:
        """Fitts's law, which also holds beyond the recorded range of difficulty."""
        intercept, slope = self.fitts
        return intercept + slope * difficulty

    def match(
        self, difficulty: float, tempo: float, angle: float, rng: random.Random
    ) -> Recording:
        """Pick a recorded movement, favoring similar conditions."""
        reach = 3.0 * _DIFFICULTY_WIDTH
        first = bisect_left(self.difficulty, difficulty - reach)
        last = bisect_right(self.difficulty, difficulty + reach)
        log_weights = []
        for index in range(first, last):
            a = (self.difficulty[index] - difficulty) / _DIFFICULTY_WIDTH
            b = (self.tempo[index] - tempo) / _TEMPO_WIDTH
            log_weights.append(
                _DIRECTION_FOCUS * cos(self.angle[index] - angle)
                - 0.5 * (a * a + b * b)
            )
        peak = max(log_weights)
        weights = [exp(value - peak) for value in log_weights]
        return self._recording(rng.choices(range(first, last), weights=weights)[0])

    def _recording(self, index: int) -> Recording:
        offset = 2 * self.bins * index
        middle, end = offset + self.bins, offset + 2 * self.bins
        return Recording(
            self.along_error[index],
            self.lateral_error[index],
            self.duration[index],
            self._positions(offset, middle),
            self._positions(middle, end),
        )

    def _positions(self, first: int, last: int) -> list[float]:
        steps = accumulate(self.steps[first:last], initial=0)
        return [step / self.position_scale for step in steps]


@cache
def load_library() -> Library:
    header_line, _, body = _LIBRARY_PATH.read_bytes().partition(b"\n")
    header = json.loads(header_line)
    values = array("h")
    values.frombytes(zlib.decompress(body))
    if sys.byteorder == "big":
        values.byteswap()
    count, scale = header["count"], header["trait_scale"]
    traits = [
        [value / scale for value in values[row * count : (row + 1) * count]]
        for row in range(6)
    ]
    return Library(
        tuple(header["fitts"]),
        header["bins"],
        header["position_scale"],
        *traits,
        steps=values[6 * count :],
    )
