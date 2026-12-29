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

from humanpath import browse, generate, scroll
from humanpath.scrolling.library import load_library


class Recorded(random.Random):
    """Keeps every uniform number it hands out.

    Because it replaces ``random``, Python also derives whole numbers from it, and no longer
    from ``getrandbits``.
    """

    def random(self):
        value = super().random()
        self.__dict__.setdefault("drawn", []).append(value)
        return value


def movement_cases():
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
    return cases


def scrolling_cases():
    pick = random.Random(8)
    people = load_library()
    edges = [0, 1, -1, 2, -2, 5, 40, -40, 41, -41, 150, -150]
    cases = []
    for name, move, count, farthest in (
        ("scroll", scroll, 240, 200),
        ("browse", browse, 80, 80),
    ):
        for number in range(count):
            notches = pick.choice([-1, 1]) * pick.choice(
                [pick.randint(1, 15), pick.randint(1, farthest)]
            )
            if number < len(edges):
                notches = edges[number]
            person = pick.randrange(len(people)) if number % 3 == 1 else None
            variability = round(pick.uniform(0, 2), 3) if number % 4 == 1 else 1
            rng = Recorded(number)
            result = move(
                notches,
                None if person is None else people[person],
                variability=variability,
                rng=rng,
            )
            assert sum(notch.step for notch in result) == notches
            cases.append(
                {
                    "move": name,
                    "notches": notches,
                    "person": person,
                    "variability": variability,
                    "uniform": rng.__dict__.get("drawn", []),
                    "times": [notch.time for notch in result],
                    "steps": [notch.step for notch in result],
                }
            )
    return cases


def main():
    assert Recorded._randbelow is random.Random._randbelow_without_getrandbits
    fixture = {"movements": movement_cases(), "scrolling": scrolling_cases()}
    (HERE / "fixture.json").write_text(json.dumps(fixture, separators=(",", ":")))
    for name, cases in fixture.items():
        print(f"{name}: {len(cases)} cases")


if __name__ == "__main__":
    main()
