# /// script
# requires-python = ">=3.10"
# dependencies = ["matplotlib", "numpy"]
# ///
"""Draw the README figure: the same scrolls by people and by several generators.

uv run benchmark/scrolling/figure.py
"""

from __future__ import annotations

import matplotlib

matplotlib.use("svg")

import matplotlib.pyplot as plt
import numpy as np
from work import HERE, load_scrolls, load_tasks

PANELS = {
    "real": "Real people",
    "humanpath": "humanpath",
    "nativewright": "nativewright",
    "CloakBrowser": "CloakBrowser",
    "humanjs": "humanjs",
    "ghost-cursor": "ghost-cursor",
}
THEMES = {
    "light": {"ink": "#0b0b0b", "muted": "#898781", "line": "#257de0"},
    "dark": {"ink": "#ffffff", "muted": "#898781", "line": "#338ced"},
}
DATASET = "adserp"
COUNT = 10


def chosen_tasks() -> np.ndarray:
    """Pick scrolls of similar length at random, so the panels are comparable."""
    notches = np.array([abs(task["notches"]) for task in load_tasks(DATASET)])
    similar = np.nonzero((notches >= 7) & (notches <= 10))[0]
    return np.random.default_rng(0).choice(similar, COUNT, replace=False)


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
        }
    )
    figure, axes = plt.subplots(
        1, len(PANELS), figsize=(12, 2.6), sharey=True, layout="constrained"
    )
    for (name, title), panel in zip(PANELS.items(), axes, strict=True):
        recordings = load_scrolls(DATASET, name)
        for row, index in enumerate(indices):
            start = recordings[index][0][0]
            times = [time - start for time, _ in recordings[index]]
            style = {"color": theme["line"], "lw": 1.3}
            panel.vlines(times, row - 0.36, row + 0.36, **style)
        panel.set_title(title, fontsize=11)
        panel.set(xlim=(-0.05, 2), ylim=(COUNT - 0.4, -0.6), yticks=[])
        panel.set(xticks=[0, 0.5, 1, 1.5, 2], xlabel="seconds")
        panel.spines[["top", "right", "left"]].set_visible(False)
    axes[0].set_ylabel("ten scrolls")
    figure.savefig(output, transparent=True, metadata={"Date": None})
    plt.close(figure)


def main() -> None:
    indices = chosen_tasks()
    for name, theme in THEMES.items():
        draw(theme, indices, HERE.parents[1] / f"docs/scrolling-{name}.svg")


if __name__ == "__main__":
    main()
