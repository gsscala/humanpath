"""Record what the Python package does with a known stream of random numbers.

    python site/dev/make_fixture.py

Writes fixture.json, which port.mjs replays through the JavaScript port.
"""

import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src"))

from humanpath import generate


class Recorded(random.Random):
    """Keeps every uniform number it hands out."""

    def random(self):
        value = super().random()
        self.__dict__.setdefault("drawn", []).append(value)
        return value


def main():
    pick = random.Random(7)
    cases = []
    for number in range(200):

        def spot():
            return [round(pick.uniform(0, 1900), 1), round(pick.uniform(0, 1000), 1)]

        size = pick.choice([4, 12.5, 40, 90, [120, 30], [20, 200]])
        end = spot() if number % 3 else [spot() for _ in range(pick.randint(2, 4))]
        options = {}
        if number % 4 == 1:
            options = {
                "tempo": round(pick.gauss(0, 1), 3),
                "speed": round(pick.uniform(0.5, 2), 3),
                "variability": round(pick.uniform(0, 2), 3),
            }
        rng = Recorded(number)
        start = spot()
        path = generate(start, end, size, rng=rng, **options)
        # Every seventh point and the last one: enough to catch any deviation.
        kept = sorted({*range(0, len(path.xs), 7), len(path.xs) - 1})
        cases.append(
            {
                "start": start,
                "end": end,
                "size": size,
                "options": options,
                "uniform": rng.drawn,
                "count": len(path.xs),
                "points": [[i, path.xs[i], path.ys[i], path.times[i]] for i in kept],
            }
        )
    (HERE / "fixture.json").write_text(json.dumps(cases, separators=(",", ":")))
    print(f"{len(cases)} cases, {sum(case['count'] for case in cases)} points")


if __name__ == "__main__":
    main()
