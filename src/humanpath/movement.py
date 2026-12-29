"""Single aimed movements, made by adapting recorded ones.

Velocity asymmetry, curvature, overshoot, corrective submovements, and brief stops are
strongly interdependent in real pointing. Instead of approximating them with formulas,
each movement starts from one a person made under similar conditions. It is retargeted to
the requested endpoint and smoothly perturbed, so no two movements are alike.
"""

from __future__ import annotations

import random
from math import atan2, exp, hypot, log2, pi, sin
from typing import NamedTuple

from .geometry import Point, Target
from .library import load_library

# Standard deviations of the perturbations applied to a matched movement.
_DURATION_NOISE = 0.07
_TIMING_NOISE = 0.02
_CURVATURE_NOISE = 0.15
_LANDING_NOISE = 0.2

_MAX_LANDING_ERROR = 0.95  # In target radii.


class Movement(NamedTuple):
    """Displacement from the starting point, sampled uniformly over ``duration``."""

    duration: float
    xs: list[float]
    ys: list[float]

    def at(self, elapsed: float) -> Point:
        """Displacement after ``elapsed`` seconds."""
        last = len(self.xs) - 1
        position = last * min(1.0, elapsed / self.duration)
        return _interpolate(self.xs, position), _interpolate(self.ys, position)

    def settling_time(self, start: Point, target: Target) -> float:
        """When the movement enters the target region for the last time."""
        last = len(self.xs) - 1
        settled = last
        while settled >= 0:
            point = start[0] + self.xs[settled], start[1] + self.ys[settled]
            if target.offset(point) > 0.9:
                break
            settled -= 1
        return self.duration * min(settled + 1, last) / last


def _interpolate(values: list[float], position: float) -> float:
    """Read between samples linearly, which never leaves their convex hull."""
    index = min(int(position), len(values) - 2)
    fraction = position - index
    return values[index] * (1.0 - fraction) + values[index + 1] * fraction


class _Noise(NamedTuple):
    rng: random.Random
    variability: float

    def __call__(self, scale: float) -> float:
        deviation = max(-2.5, min(2.5, self.rng.gauss(0.0, 1.0)))
        return deviation * scale * self.variability


def _landing_error(along: float, lateral: float, noise: _Noise) -> Point:
    """Vary where the movement lands while keeping it inside the target."""
    along += noise(_LANDING_NOISE)
    lateral += noise(_LANDING_NOISE)
    miss = hypot(along, lateral)
    if miss > _MAX_LANDING_ERROR:
        along *= _MAX_LANDING_ERROR / miss
        lateral *= _MAX_LANDING_ERROR / miss
    return along, lateral


def _shift_effort(xs: list[float], ys: list[float], warp: float):
    """Redistribute time slightly toward the beginning or the end.

    The warp is monotonic because its slope stays above 1 - pi * |warp|.
    """
    warp = max(-0.3, min(0.3, warp))
    bins = len(xs) - 1
    warped_x, warped_y = [], []
    for step in range(bins + 1):
        progress = step / bins
        position = bins * (progress + warp * sin(pi * progress))
        position = min(float(bins), max(0.0, position))
        warped_x.append(_interpolate(xs, position))
        warped_y.append(_interpolate(ys, position))
    return warped_x, warped_y


def sample_movement(
    start: Point,
    target: Target,
    *,
    tempo: float,
    variability: float,
    rng: random.Random,
) -> Movement:
    """Sample one movement from ``start`` into ``target``."""
    tx, ty = target.center[0] - start[0], target.center[1] - start[1]
    distance = hypot(tx, ty)
    if distance < 1e-9:
        return Movement(0.0, [0.0, 0.0], [0.0, 0.0])
    ux, uy = tx / distance, ty / distance

    library = load_library()
    difficulty = log2(1.0 + distance / target.width_along(ux, uy))
    known = library.nearest_difficulty(difficulty)
    recording = library.match(known, tempo, atan2(ty, tx), rng)
    noise = _Noise(rng, variability)

    along_error, lateral_error = _landing_error(
        recording.along_error, recording.lateral_error, noise
    )
    ex = tx + (along_error * ux - lateral_error * uy) * target.size[0] / 2.0
    ey = ty + (along_error * uy + lateral_error * ux) * target.size[1] / 2.0

    duration = recording.duration * exp(noise(_DURATION_NOISE))
    duration *= library.typical_duration(difficulty) / library.typical_duration(known)

    # Corrections scale with the target rather than with the distance. For targets
    # harder than any in the data, shrink deviations progressively near the endpoint.
    precision = min(1.0, (2.0**known - 1.0) / max(1e-9, 2.0**difficulty - 1.0))
    curvature = exp(noise(_CURVATURE_NOISE))
    xs, ys = [], []
    for along, lateral in zip(recording.along, recording.lateral):
        remaining, lateral = along - 1.0, lateral * curvature
        shrink = precision + (1.0 - precision) * min(1.0, hypot(remaining, lateral))
        a, b = 1.0 + remaining * shrink, lateral * shrink
        xs.append(a * ex - b * ey)
        ys.append(a * ey + b * ex)

    xs, ys = _shift_effort(xs, ys, noise(_TIMING_NOISE))
    xs[-1], ys[-1] = ex, ey
    return Movement(duration, xs, ys)
