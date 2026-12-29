# /// script
# requires-python = ">=3.10"
# dependencies = ["matplotlib", "numpy"]
# ///
"""Draw the README figure: the same movements by a person and by several generators.

uv run benchmark/figure.py
"""

from __future__ import annotations

import matplotlib

matplotlib.use("svg")

import matplotlib.pyplot as plt
import numpy as np
from recordings import FRAME
from work import HERE, load_paths, load_tasks

PANELS = {
    "real": "Real people",
    "humanpath": "humanpath",
    "mime": "MIME-mouse",
    "cursory": "cursory",
    "ghost-cursor": "ghost-cursor",
    "pyclick": "pyclick",
}
THEMES = {
    "light": {"ink": "#0b0b0b", "muted": "#898781", "line": "#257de0"},
    "dark": {"ink": "#ffffff", "muted": "#898781", "line": "#338ced"},
}
DATASET = "adserp"
COUNT = 10


def chosen_tasks() -> np.ndarray:
    """Pick movements of similar length at random, so the panels are comparable."""
    tasks = load_tasks(DATASET)[:1000]
    length = np.array([np.hypot(*np.subtract(t["end"], t["start"])) for t in tasks])
    similar = np.nonzero((length > 350) & (length < 650))[0]
    return np.random.default_rng(0).choice(similar, COUNT, replace=False)


def aligned(path: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Rotate and scale the path so that it runs from (0, 0) to (1, 0)."""
    points = path[:, 1] + 1j * path[:, 2]
    points = (points - points[0]) / (points[-1] - points[0])
    return points.real, points.imag


def speed(path: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Speed per 60 Hz frame, as a share of the distance per second."""
    x, y = aligned(path)
    clock = np.arange(0, path[-1, 0] + FRAME, FRAME)
    x, y = np.interp(clock, path[:, 0], x), np.interp(clock, path[:, 0], y)
    return clock[1:], np.hypot(np.diff(x), np.diff(y)) / FRAME


def draw(theme: dict[str, str], indices: np.ndarray, output) -> None:
    plt.rcParams.update(
        {
            "font.family": "sans-serif",
            "font.size": 10,
            "svg.hashsalt": "humanpath",
            "text.color": theme["ink"],
            "axes.edgecolor": theme["muted"],
            "axes.labelcolor": theme["muted"],
            "xtick.color": theme["muted"],
            "ytick.color": theme["muted"],
        }
    )
    figure, axes = plt.subplots(
        2, len(PANELS), figsize=(12, 4.2), sharey="row", layout="constrained"
    )
    for (name, title), (shape, profile) in zip(PANELS.items(), axes.T, strict=True):
        paths = load_paths(DATASET, name)
        for index in indices:
            style = {"color": theme["line"], "lw": 1.1, "alpha": 0.65}
            shape.plot(*aligned(paths[index]), **style)
            profile.plot(*speed(paths[index]), **style)
        shape.set_title(title, fontsize=11)
        shape.set(xlim=(-0.1, 1.2), ylim=(-0.5, 0.5), xticks=[], yticks=[])
        profile.set(xlim=(0, 1.5), ylim=(0, 13), xticks=[0, 0.5, 1, 1.5], yticks=[])
        profile.set_xlabel("seconds")
        shape.spines[:].set_visible(False)
        profile.spines[["top", "right", "left"]].set_visible(False)
    axes[0, 0].set_ylabel("path")
    axes[1, 0].set_ylabel("speed")
    figure.savefig(output, transparent=True, metadata={"Date": None})
    plt.close(figure)


def main() -> None:
    indices = chosen_tasks()
    for name, theme in THEMES.items():
        draw(theme, indices, HERE.parent / f"docs/paths-{name}.svg")


if __name__ == "__main__":
    main()
