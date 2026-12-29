# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy"]
# ///
"""Choose the scrolls that every generator has to imitate.

    uv run benchmark/scrolling/prepare.py adserp mouse-movement-data.zip
    uv run benchmark/scrolling/prepare.py balabit Mouse-Dynamics-Challenge

Writes ``work/<dataset>/tasks.json``, the real scrolls as ``real.json``, and
``human.json``, in which every person is replaced by another one scrolling about as far.
It estimates the best score a generator can hope for. ``elsewhere.json`` does the same with
people from AdSERP, on whose recordings the generator is built.
"""

from __future__ import annotations

import argparse
import json

import numpy as np
from recordings import (
    FEWEST,
    PAUSE,
    is_held_out,
    load_adserp,
    load_balabit,
    movements,
)
from work import WORK, save_scrolls

LOADERS = {"adserp": load_adserp, "balabit": load_balabit}
FARTHEST = 40  # Notches. Beyond that there are few recordings.
TOUCHPADS = {("balabit", 20)}  # Sends many tiny steps at once, unlike a wheel.
PER_PERSON = 120


def net(recording) -> int:
    return sum(step for _, step in recording)


def scrolls_by_person(dataset: str, path: str) -> dict[int, list]:
    people = {}
    for user, runs in LOADERS[dataset](path).items():
        found = [piece for run in runs for piece in movements(run, PAUSE, FEWEST)]
        found = [piece for piece in found if abs(net(piece)) <= FARTHEST]
        if len(found) >= 10 and (dataset, user) not in TOUCHPADS:
            people[user] = found
    return people


def stand_ins(real: list[tuple[int, list]], others: dict[int, list], rng) -> list:
    """Let somebody else make the same scrolls, without using a recording twice.

    If that person did not scroll enough in the same direction, further people help.
    """
    replaced: list = [None] * len(real)
    for user in sorted({user for user, _ in real}):
        for way in (1, -1):
            rows = [
                row
                for row, (owner, piece) in enumerate(real)
                if owner == user and net(piece) * way > 0
            ]
            free: list = []
            for other in rng.permutation(sorted(others)):
                if len(free) >= 2 * len(rows):
                    break
                if other != user:
                    free += [piece for piece in others[other] if net(piece) * way > 0]
            for row in rows:
                goal = net(real[row][1])
                best = min(range(len(free)), key=lambda i: abs(net(free[i]) - goal))
                replaced[row] = free.pop(best)
    return replaced


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", choices=LOADERS)
    parser.add_argument("path")
    parser.add_argument(
        "--elsewhere", help="AdSERP archive, to add its people as another baseline"
    )
    args = parser.parse_args()

    rng = np.random.default_rng(5)
    people = scrolls_by_person(args.dataset, args.path)
    tested = {
        user: pieces
        for user, pieces in sorted(people.items())
        if args.dataset != "adserp" or is_held_out(user)
    }
    real, spare = [], {user: v for user, v in people.items() if user not in tested}
    for user, pieces in tested.items():
        order = rng.permutation(len(pieces))
        real += [(user, pieces[index]) for index in order[:PER_PERSON]]
        if args.dataset != "adserp":
            spare[user] = [pieces[index] for index in order[PER_PERSON:]]

    folder = WORK / args.dataset
    folder.mkdir(parents=True, exist_ok=True)
    tasks = [{"user": user, "notches": net(piece)} for user, piece in real]
    (folder / "tasks.json").write_text(json.dumps(tasks))
    save_scrolls(args.dataset, "real", [piece for _, piece in real])
    save_scrolls(args.dataset, "human", stand_ins(real, spare, rng))
    if args.elsewhere:
        visitors = scrolls_by_person("adserp", args.elsewhere)
        # Their numbers must not coincide with those of the people under test.
        visitors = {-1 - user: pieces for user, pieces in visitors.items()}
        save_scrolls(args.dataset, "elsewhere", stand_ins(real, visitors, rng))
    print(f"{len(tasks)} scrolls by {len(tested)} people")


if __name__ == "__main__":
    main()
