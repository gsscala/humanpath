from random import Random

import pytest

from humanpath import generate


def test_plot_draws_every_target() -> None:
    matplotlib = pytest.importorskip("matplotlib")
    matplotlib.use("Agg")
    from humanpath.plotting import plot

    ends = [(300, 200), (600, 300)]
    figure = plot(generate((0, 0), ends, 40, rng=Random(1)), ends, 40)
    assert len(figure.axes[0].patches) == 2
