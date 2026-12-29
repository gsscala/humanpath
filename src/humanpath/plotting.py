"""Plot trajectories. Requires matplotlib: ``pip install humanpath[plot]``."""

from __future__ import annotations

from collections.abc import Sequence

from .geometry import Point, as_targets
from .trajectory import Trajectory

_INK = "#257de0"
_TARGET = "#898781"


def plot(
    trajectory: Trajectory,
    targets: Point | Sequence[Point],
    size: float | tuple[float, float],
):
    """Draw the path above its speed over time and return the matplotlib figure.

    Dots are the reported positions, so they crowd together where the pointer is slow.
    """
    from matplotlib import pyplot
    from matplotlib.patches import Ellipse

    figure = pyplot.figure(figsize=(8, 7), layout="constrained")
    screen, profile = figure.subplots(2, height_ratios=(3, 1))

    for target in as_targets(targets, size):
        screen.add_patch(Ellipse(target.center, *target.size, fc="none", ec=_TARGET))
    screen.plot(trajectory.xs, trajectory.ys, ".-", color=_INK, lw=1, ms=4)
    screen.annotate(
        "start",
        (trajectory.xs[0], trajectory.ys[0]),
        xytext=(6, 6),
        textcoords="offset points",
    )
    # Pixels count from the top of the screen.
    screen.set(aspect="equal", xlabel="x (pixels)", ylabel="y (pixels)")
    screen.yaxis.set_inverted(True)

    milliseconds = [1000.0 * time for time in trajectory.times]
    profile.plot(milliseconds, trajectory.speeds(), color=_INK)
    profile.set(xlabel="time (ms)", ylabel="speed (pixels/s)")
    profile.margins(x=0)
    profile.set_ylim(bottom=0)

    for axes in (screen, profile):
        axes.spines[["top", "right"]].set_visible(False)
    return figure
