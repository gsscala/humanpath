"""Rewrite ``golden.json`` after deliberately changing the generated movements.

uv run tests/update_golden.py
"""

import json
from pathlib import Path
from random import Random

from humanpath import Trajectory, generate

GOLDEN_PATH = Path(__file__).with_name("golden.json")
SAMPLES = 12


def _as_tuples(value):
    return tuple(map(_as_tuples, value)) if isinstance(value, list) else value


def generate_case(case: dict) -> Trajectory:
    options = {k: case[k] for k in ("tempo", "speed", "variability") if k in case}
    return generate(
        _as_tuples(case["start"]),
        _as_tuples(case["end"]),
        _as_tuples(case["size"]),
        rng=Random(case["seed"]),
        **options,
    )


def main() -> None:
    cases = json.loads(GOLDEN_PATH.read_text())
    for case in cases:
        points = list(generate_case(case).points())
        last = len(points) - 1
        indices = sorted({*range(0, last + 1, max(1, len(points) // SAMPLES)), last})
        case["count"] = len(points)
        case["samples"] = [[i, *(round(v, 6) for v in points[i])] for i in indices]
    GOLDEN_PATH.write_text(json.dumps(cases))


if __name__ == "__main__":
    main()
