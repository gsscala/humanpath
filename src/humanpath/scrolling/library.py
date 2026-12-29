"""Recorded scrolling, grouped by the person who turned the wheel."""

from __future__ import annotations

import json
import random
import sys
import zlib
from array import array
from collections.abc import Iterable
from functools import cache, cached_property
from pathlib import Path
from typing import NamedTuple

_PATH = Path(__file__).parents[1] / "data" / "scrolling.bin"
PAUSE = 0.5  # Seconds without a notch that separate one scroll from the next.


class Scroll(NamedTuple):
    """One recorded scroll from one place on a page to another.

    ``steps`` has 1 for every notch in the direction of the scroll and -1 for every notch
    back. ``gaps`` has the seconds between them, one fewer.
    """

    steps: list[int]
    gaps: list[float]
    down: bool

    @property
    def distance(self) -> int:
        return sum(self.steps)


Shelf = dict[tuple[int, bool], list[Scroll]]  # By distance and whether it went down.


def sort_scrolls(scrolls: Iterable[Scroll]) -> Shelf:
    """Group scrolls, so that similar ones are found without looking at all of them."""
    shelf: Shelf = {}
    for scroll in scrolls:
        shelf.setdefault((scroll.distance, scroll.down), []).append(scroll)
    return shelf


class Person:
    """Everything one person scrolled. Each run is a list of ``(gap, step)``."""

    def __init__(self, runs: list[list[tuple[float, int]]]) -> None:
        self.runs = runs

    @cached_property
    def _pieces(self) -> list[list[list[tuple[float, int]]]]:
        """Each run cut at its pauses. A piece starts with the pause before it."""
        found = []
        for run in self.runs:
            pieces: list[list[tuple[float, int]]] = []
            for gap, step in run:
                if not pieces or gap > PAUSE:
                    pieces.append([])
                pieces[-1].append((gap, step))
            found.append(pieces)
        return found

    @cached_property
    def scrolls(self) -> list[Scroll]:
        """Every scroll that got somewhere."""
        found = []
        for piece in (piece for pieces in self._pieces for piece in pieces):
            total = sum(step for _, step in piece)
            if total:
                sign = 1 if total > 0 else -1
                steps = [step * sign for _, step in piece]
                found.append(Scroll(steps, [gap for gap, _ in piece[1:]], total > 0))
        return found

    @cached_property
    def shelf(self) -> Shelf:
        return sort_scrolls(self.scrolls)

    @cached_property
    def pauses(self) -> list[float]:
        """Seconds between one scroll and the next."""
        return [gap for run in self.runs for gap, _ in run[1:] if gap > PAUSE]

    @cached_property
    def short_pauses(self) -> list[float]:
        """The shorter half of the pauses, when somebody is on the way somewhere."""
        return sorted(self.pauses)[: len(self.pauses) // 2 + 1]

    @cached_property
    def long_scrolls(self) -> list[Scroll]:
        """The longest tenth of the scrolls."""
        ranked = sorted(self.scrolls, key=lambda scroll: scroll.distance)
        return ranked[-(len(ranked) // 10 + 1) :]

    @cached_property
    def habits(self) -> list[list[tuple[float, int]]]:
        """For each run, the pause before every scroll and how far it went.

        Runs are turned around if needed, so that all of them make progress.
        """
        found = []
        for pieces in self._pieces:
            moves = [(piece[0][0], sum(step for _, step in piece)) for piece in pieces]
            total = sum(distance for _, distance in moves)
            if total:
                sign = 1 if total > 0 else -1
                found.append([(pause, far * sign) for pause, far in moves if far])
        return found


@cache
def load_library() -> list[Person]:
    """Everybody in the library that comes with the package."""
    return read_library(_PATH.read_bytes())


@cache
def shared_shelf() -> Shelf:
    """The scrolls of everybody in the library."""
    return sort_scrolls(
        scroll for person in load_library() for scroll in person.scrolls
    )


def read_library(content: bytes) -> list[Person]:
    """Decode a library written by ``benchmark/scrolling/build_library.py``."""
    header, _, body = content.partition(b"\n")
    values = array("H")
    values.frombytes(zlib.decompress(body))
    if sys.byteorder == "big":
        values.byteswap()
    people, start = [], 0
    for count in json.loads(header)["notches"]:
        runs: list[list[tuple[float, int]]] = []
        for value in values[start : start + count]:
            if value < 2:  # No time since the previous notch, so there was none.
                runs.append([])
            runs[-1].append(((value >> 1) / 1000, 1 if value & 1 else -1))
        people.append(Person(runs))
        start += count
    return people


def choose_person(rng: random.Random | None = None) -> Person:
    """Pick somebody from the library. Pass them to ``scroll`` to stay in character."""
    return (rng or random).choice(load_library())
