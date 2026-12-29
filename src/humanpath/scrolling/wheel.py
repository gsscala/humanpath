"""Scroll by adapting recordings of real people."""

from __future__ import annotations

import random
from math import exp, log
from operator import index
from typing import NamedTuple

from .library import Person, Scroll, Shelf, load_library, shared_shelf

_CLOSE = 0.12  # How similar in length a recording has to be, in log units.
_OPPOSITE = 1.0  # Penalty for recordings in the other direction.
_BLUR = 0.25 / 60  # Seconds. Recorded times are rounded to frames of the screen.
_SHORTEST = 0.004  # Seconds between two notches.
_FARTHEST = 40  # Notches. Nobody goes much further without a pause.
_PACE_SPREAD = 0.06  # How much the pace of a recording is changed, in log units.


class Notch(NamedTuple):
    """The wheel turning by one notch, ``time`` seconds after the first one."""

    time: float
    step: int  # 1 down, -1 up.


class Notches(list[Notch]):
    """A scroll, ready to be sent notch by notch."""

    @property
    def duration(self) -> float:
        return self[-1].time if self else 0.0


def scroll(
    notches: int,
    person: Person | None = None,
    *,
    variability: float = 1.0,
    rng: random.Random | None = None,
) -> Notches:
    """Scroll down by ``notches``, or up if negative, to a place known in advance.

    Far distances take several scrolls with short pauses in between.
    """
    rng = rng or random.Random()
    result = Notches()
    left = abs(index(notches))  # Half a notch does not exist.
    way = 1 if notches > 0 else -1
    while left:
        part = left
        if left > _FARTHEST:
            someone = person or rng.choice(load_library())
            part = rng.choice(someone.long_scrolls).distance
            person = someone  # Nobody else takes over halfway.
        pause = rng.choice(person.short_pauses) if result and person else 0.0
        _append(result, part * way, pause, person, variability, rng)
        left -= part
    return result


def browse(
    notches: int,
    person: Person | None = None,
    *,
    variability: float = 1.0,
    rng: random.Random | None = None,
) -> Notches:
    """Read through a page: scroll, pause to look, and sometimes go back a little.

    Ends ``notches`` further down, or up if negative, without going back past the start.
    """
    rng = rng or random.Random()
    person = person or rng.choice(load_library())
    result = Notches()
    goal, position = abs(index(notches)), 0
    way = 1 if notches > 0 else -1
    while position < goal:
        run = rng.choice(person.habits)
        for number, (pause, distance) in enumerate(run):
            distance = min(distance, goal - position)
            if position + distance < 0:
                continue
            if number == 0:
                pause = rng.choice(person.pauses)
            pause *= exp(rng.gauss(0, _PACE_SPREAD * variability))
            _append(
                result, distance * way, pause if result else 0, person, variability, rng
            )
            position += distance
            if position == goal:
                break
    return result


def _append(
    result: Notches,
    notches: int,
    pause: float,
    person: Person | None,
    variability: float,
    rng: random.Random,
) -> None:
    """Add one scroll without pauses, starting ``pause`` seconds after the last notch."""
    shelf = person.shelf if person else shared_shelf()
    recorded = _choose(shelf, abs(notches), notches > 0, rng)
    steps, gaps = _resize(recorded, abs(notches), rng)
    pace = exp(rng.gauss(0, _PACE_SPREAD * variability))
    way = 1 if notches > 0 else -1
    time = result.duration + pause
    result.append(Notch(time, steps[0] * way))
    for gap, step in zip(gaps, steps[1:]):
        # Undo the rounding to whole frames, which would give the recording away.
        blur = variability * rng.uniform(-_BLUR, _BLUR)
        time += max(_SHORTEST, gap * pace + blur)
        result.append(Notch(time, step * way))


def _choose(shelf: Shelf, distance: int, down: bool, rng: random.Random) -> Scroll:
    """Pick a recording, preferring about the same distance and the same direction."""
    misfits = [
        abs(log(length / distance)) / _CLOSE + (_OPPOSITE if way != down else 0)
        for length, way in shelf
    ]
    best = min(misfits)
    weights = [
        len(scrolls) * exp(-0.5 * (misfit**2 - best**2))
        for misfit, scrolls in zip(misfits, shelf.values())
    ]
    return rng.choice(rng.choices(list(shelf.values()), weights)[0])


def _resize(
    recorded: Scroll, distance: int, rng: random.Random
) -> tuple[list[int], list[float]]:
    """Add or remove notches in the middle, keeping how a scroll starts and ends."""
    steps, gaps = list(recorded.steps), list(recorded.gaps)
    while (missing := distance - sum(steps)) != 0:
        # Notches forward that are neither first nor last, or any if there are too few.
        forward = [i for i, step in enumerate(steps) if step > 0]
        inner = [i for i in forward if 1 <= i < len(steps) - 1] or forward
        if missing < 0:
            at = rng.choice(inner)
            del steps[at]
            if gaps:
                del gaps[min(at, len(gaps) - 1)]
        elif len(inner) >= 4 and missing > 2:
            # Repeat a stretch, so that the rhythm of several strokes carries on.
            length = min(missing, len(steps) - 2)
            start = rng.randint(1, len(steps) - 1 - length)
            piece = steps[start : start + length]
            if 0 < sum(piece) <= missing:
                end = start + length
                steps[end:end] = piece
                gaps[end:end] = gaps[start:end]
            else:
                steps.insert(start, 1)
                gaps.insert(start, gaps[start])
        else:
            at = rng.choice(inner)
            steps.insert(at, 1)
            gaps.insert(at, rng.choice(gaps) if gaps else 0.05)
    return steps, gaps
