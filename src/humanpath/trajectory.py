"""Timed trajectories through one or more targets."""

from __future__ import annotations

import random
from collections.abc import Iterator, Sequence
from math import ceil, hypot
from typing import NamedTuple

from .geometry import Point, as_targets
from .movement import Movement, sample_movement

# Reports per second, matching a standard USB mouse.
REPORT_RATE = 125.0

_shared_rng = random.Random()


class Trajectory(NamedTuple):
    """Pointer positions over time, as parallel lists. Times are in seconds."""

    xs: list[float]
    ys: list[float]
    times: list[float]

    @property
    def duration(self) -> float:
        return self.times[-1]

    def points(self) -> Iterator[tuple[float, float, float]]:
        """Iterate over ``(x, y, time)``."""
        return zip(self.xs, self.ys, self.times)

    def speeds(self) -> list[float]:
        """Speed at each point in pixels per second, by central differences."""
        last = len(self.times) - 1
        speeds = []
        for index in range(last + 1):
            a, b = max(0, index - 1), min(last, index + 1)
            elapsed = self.times[b] - self.times[a]
            step = hypot(self.xs[b] - self.xs[a], self.ys[b] - self.ys[a])
            speeds.append(step / elapsed if elapsed > 0 else 0.0)
        return speeds


class _Scheduled(NamedTuple):
    begin: float
    movement: Movement

    @property
    def end(self) -> float:
        return self.begin + self.movement.duration


def _next_departure(current: _Scheduled, settled: float, earlier_end: float) -> float:
    """When to leave a target so that at least one report falls inside it.

    That needs the current movement to have settled, all earlier ones to have ended, and
    the departure to coincide with a report.
    """
    ready = max(current.begin + settled, earlier_end)
    return ceil(ready * REPORT_RATE) / REPORT_RATE


def _render(start: Point, end: Point, schedule: list[_Scheduled]) -> Trajectory:
    """Add up overlapping movements at every report."""
    total = max(item.end for item in schedule)
    times = [index / REPORT_RATE for index in range(ceil(total * REPORT_RATE))]
    times.append(total)
    xs = [float(start[0])] * len(times)
    ys = [float(start[1])] * len(times)
    for begin, movement in schedule:
        for index, time in enumerate(times):
            if time > begin:
                dx, dy = movement.at(time - begin)
                xs[index] += dx
                ys[index] += dy
    xs[-1], ys[-1] = end
    return Trajectory(xs, ys, times)


def generate(
    start: Point,
    end: Point | Sequence[Point],
    size: float | tuple[float, float],
    *,
    tempo: float = 0.0,
    speed: float = 1.0,
    variability: float = 1.0,
    duration_limits: tuple[float, float] = (0.01, 5.0),
    rng: random.Random | None = None,
) -> Trajectory:
    """Generate a human-like trajectory to a target, or through a series of targets.

    With several targets, each movement begins once the previous one has settled inside
    its target. The tail of one movement and the onset of the next add up, which rounds
    the corner while still passing through every target region.

    Args:
        start: Current pointer position.
        end: Center of the target, or centers of the targets to visit in order.
        size: Diameter of the targets, or ``(width, height)``. The trajectory lands
            somewhere inside rather than exactly on the center.
        tempo: How slow the simulated person typically is, in standard deviations
            between people. Zero is average, negative is faster.
        speed: Divides all durations, whoever performs the movement.
        variability: How far movements stray from the recordings they are based on.
        duration_limits: Shortest and longest movement in seconds, before ``speed``.
        rng: Source of randomness. Pass a seeded one for repeatable results.
    """
    if speed <= 0:
        raise ValueError("Speed must be positive.")
    rng = rng or _shared_rng
    shortest, longest = duration_limits
    schedule: list[_Scheduled] = []
    position = start
    begin = earlier_end = 0.0
    for target in as_targets(end, size):
        movement = sample_movement(
            position, target, tempo=tempo, variability=variability, rng=rng
        )
        duration = min(longest, max(shortest, movement.duration)) / speed
        current = _Scheduled(begin, movement._replace(duration=duration))
        schedule.append(current)

        settled = current.movement.settling_time(position, target)
        begin = _next_departure(current, settled, earlier_end)
        earlier_end = max(earlier_end, current.end)
        position = position[0] + movement.xs[-1], position[1] + movement.ys[-1]
    return _render(start, position, schedule)
