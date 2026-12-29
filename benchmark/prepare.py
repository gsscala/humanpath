# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy"]
# ///
"""Choose the movements every generator has to imitate.

    uv run benchmark/prepare.py pointing MouseTask_dataset.json.gz
    uv run benchmark/prepare.py adserp mouse-movement-data.zip

Writes ``work/<dataset>/tasks.json``, the real movements as ``real.json``, and
``human.json``: movements by other real people fitted to the same endpoints. The latter
estimates the best score a generator can hope for.
"""

from __future__ import annotations

import argparse
import json

import numpy as np
from recordings import Recording, is_held_out, load_adserp, load_pointing
from work import WORK, save_paths


def split(dataset: str, path: str, count: int, rng):
    """Return the movements to imitate and a disjoint pool of other real ones."""
    if dataset == "pointing":
        recordings = load_pointing(path)
        test = [r for r in recordings if is_held_out(r.user)]
        order = rng.permutation(len(test))
        pool = [r for r in recordings if not is_held_out(r.user)]
        return [test[i] for i in order[:count]], pool
    recordings = load_adserp(path)
    order = rng.permutation(len(recordings))
    return (
        [recordings[i] for i in order[:count]],
        [recordings[i] for i in order[count:]],
    )


def transplant(chosen: list[Recording], pool: list[Recording], rng):
    """Fit somebody else's most similar movement to the endpoints of each one."""
    shift = np.array([complex(*r.end) - complex(*r.start) for r in pool])
    users = np.array([r.user for r in pool])
    for r in chosen:
        wanted = complex(*r.end) - complex(*r.start)
        ratio = np.log(shift / wanted)
        mismatch = np.abs(ratio.real) + np.abs(ratio.imag) + 99.0 * (users == r.user)
        donor = pool[rng.choice(np.argsort(mismatch)[:5])]
        relative = (donor.x - donor.x[0]) + 1j * (donor.y - donor.y[0])
        fitted = relative * wanted / relative[-1] + complex(*r.start)
        yield np.column_stack([donor.t, fitted.real, fitted.imag])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", choices=["pointing", "adserp"])
    parser.add_argument("path")
    parser.add_argument("--count", type=int, default=2000)
    args = parser.parse_args()

    rng = np.random.default_rng(5)
    chosen, pool = split(args.dataset, args.path, args.count, rng)
    folder = WORK / args.dataset
    folder.mkdir(parents=True, exist_ok=True)
    tasks = [
        {
            "user": r.user,
            "start": r.start,
            "end": r.end,
            "target": r.target,
            "width": r.width,
        }
        for r in chosen
    ]
    (folder / "tasks.json").write_text(json.dumps(tasks))
    save_paths(args.dataset, "real", [np.column_stack([r.t, r.x, r.y]) for r in chosen])
    save_paths(args.dataset, "human", list(transplant(chosen, pool, rng)))
    print(f"{len(chosen)} movements by {len({r.user for r in chosen})} people")


if __name__ == "__main__":
    main()
