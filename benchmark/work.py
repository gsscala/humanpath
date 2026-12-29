"""Files exchanged between the steps of the benchmark.

A path is an array of ``(seconds, x, y)`` rows in whole pixels.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
WORK = HERE / "work"
RIVALS = WORK / "rivals"


def load_tasks(dataset: str) -> list[dict]:
    return json.loads((WORK / dataset / "tasks.json").read_text())


def save_paths(dataset: str, name: str, paths: list) -> None:
    rows = []
    for path in paths:
        path = np.array(path, float)
        path[:, 0] -= path[0, 0]
        path[:, 1:] = np.round(path[:, 1:])
        rows.append(np.round(path, 6).tolist())
    (WORK / dataset / f"{name}.json").write_text(json.dumps(rows))


def load_paths(dataset: str, name: str) -> list[np.ndarray]:
    rows = json.loads((WORK / dataset / f"{name}.json").read_text())
    return [np.array(path, float) for path in rows]
