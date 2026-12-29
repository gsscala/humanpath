"""Targets: elliptical regions given by a center and a size."""

from __future__ import annotations

from collections.abc import Sequence
from math import hypot
from typing import NamedTuple

Point = tuple[float, float]


class Target(NamedTuple):
    center: Point
    size: tuple[float, float]

    def offset(self, point: Point) -> float:
        """Distance from the center, where 1 is the edge of the region."""
        return hypot(
            2.0 * (point[0] - self.center[0]) / self.size[0],
            2.0 * (point[1] - self.center[1]) / self.size[1],
        )

    def width_along(self, ux: float, uy: float) -> float:
        """Width of the region as seen when approaching along a unit vector."""
        return 1.0 / hypot(ux / self.size[0], uy / self.size[1])


def as_targets(
    points: Point | Sequence[Point], size: float | tuple[float, float]
) -> list[Target]:
    """Normalize one point or a series of points sharing a size."""
    if not isinstance(points, Sequence) or isinstance(points, (str, bytes)):
        raise TypeError("Targets must be a point or a non-empty series of points.")
    if len(points) == 0:
        raise ValueError("Targets must contain at least one point.")
    width, height = (size, size) if isinstance(size, (int, float)) else size
    if width <= 0 or height <= 0:
        raise ValueError("Target size must be positive.")
    series = [points] if isinstance(points[0], (int, float)) else points
    return [Target((x, y), (width, height)) for x, y in series]
