"""Files exchanged between the steps of the benchmark.

A recording is a list of ``[seconds, amount]`` rows, one per wheel event. The amount is in
notches of 100 pixels, positive when the page moves down.
"""

from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).parent
WORK = HERE / "work"
RIVALS = WORK / "rivals"


def load_tasks(dataset: str) -> list[dict]:
    return json.loads((WORK / dataset / "tasks.json").read_text())


def save_scrolls(dataset: str, name: str, recordings: list) -> None:
    rows = [[[round(time, 6), amount] for time, amount in r] for r in recordings]
    (WORK / dataset / f"{name}.json").write_text(json.dumps(rows))


def load_scrolls(dataset: str, name: str) -> list[list]:
    return json.loads((WORK / dataset / f"{name}.json").read_text())
