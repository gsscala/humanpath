# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy"]
# ///
"""Rebuild the library of recorded movements bundled with humanpath.

    uv run benchmark/build_library.py MouseTask_dataset.json.gz

Movements are normalized to start at (0, 0), end at (1, 0), and last one unit of time.
The library is stratified by difficulty so easy and hard targets are equally covered.
"""

from __future__ import annotations

import argparse
import json
import zlib
from pathlib import Path

import numpy as np
from recordings import Recording, is_held_out, load_pointing

OUTPUT = Path(__file__).parents[1] / "src/humanpath/data/movements.bin"
STRATA = 8
POSITION_SCALE = 8192
TRAIT_SCALE = 4096


def describe(recordings: list[Recording]):
    """Return difficulty, direction, landing error, duration, and participant."""
    rows = []
    for r in recordings:
        tx, ty = r.target[0] - r.start[0], r.target[1] - r.start[1]
        ex, ey = r.end[0] - r.target[0], r.end[1] - r.target[1]
        distance = np.hypot(tx, ty)
        reach = distance * r.width / 2.0
        rows.append(
            (
                np.log2(1.0 + distance / r.width),
                np.arctan2(ty, tx),
                (ex * tx + ey * ty) / reach,
                (ey * tx - ex * ty) / reach,
                r.t[-1],
                r.user,
            )
        )
    return np.array(rows).T


def participant_tempo(users, difficulty, duration) -> dict[float, float]:
    """Tempo per participant, in standard deviations between participants.

    Mean residuals of log duration are shrunk according to how many movements they
    are based on.
    """
    trend = np.polyfit(difficulty, np.log(duration), 1)
    residual = np.log(duration) - np.polyval(trend, difficulty)
    means = {user: residual[users == user].mean() for user in np.unique(users)}
    spread = float(np.std(list(means.values())))
    tempo = {}
    for user, mean in means.items():
        noise = residual.var() / np.sum(users == user)
        tempo[user] = mean * spread / (spread**2 + noise)
    return tempo


def normalized_positions(recording: Recording, bins: int) -> np.ndarray:
    x, y = recording.x - recording.x[0], recording.y - recording.y[0]
    squared = x[-1] ** 2 + y[-1] ** 2
    grid = np.linspace(0, recording.t[-1], bins + 1)
    along = np.interp(grid, recording.t, (x * x[-1] + y * y[-1]) / squared)
    lateral = np.interp(grid, recording.t, (y * x[-1] - x * y[-1]) / squared)
    return np.stack([along, lateral])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--count", type=int, default=3000)
    parser.add_argument("--bins", type=int, default=64)
    args = parser.parse_args()

    recordings = [r for r in load_pointing(args.dataset) if not is_held_out(r.user)]
    difficulty, angle, along, lateral, duration, users = describe(recordings)
    fitts_b, fitts_a = np.polyfit(difficulty, duration, 1)
    tempo = participant_tempo(users, difficulty, duration)

    rng = np.random.default_rng(0)
    edges = np.quantile(difficulty, np.linspace(0, 1, STRATA + 1)[1:-1])
    stratum = np.digitize(difficulty, edges)
    chosen = np.concatenate(
        [
            rng.permutation(np.nonzero(stratum == s)[0])[: args.count // STRATA]
            for s in range(STRATA)
        ]
    )
    chosen = chosen[np.argsort(difficulty[chosen])]

    traits = np.stack(
        [
            difficulty[chosen],
            np.array([tempo[users[i]] for i in chosen]),
            angle[chosen],
            along[chosen],
            lateral[chosen],
            duration[chosen],
        ]
    )
    positions = np.stack(
        [normalized_positions(recordings[i], args.bins) for i in chosen]
    )
    # Whole-number steps compress well and still add up to the exact endpoint.
    steps = np.diff(np.round(positions * POSITION_SCALE), axis=2)
    payload = np.concatenate(
        [np.round(traits * TRAIT_SCALE).ravel(), steps.ravel()]
    ).astype("<i2")
    header = {
        "count": len(chosen),
        "bins": args.bins,
        "position_scale": POSITION_SCALE,
        "trait_scale": TRAIT_SCALE,
        "fitts": [round(fitts_a, 5), round(fitts_b, 5)],
        "source": "https://zenodo.org/records/6559329 (CC BY 4.0), modified",
    }
    args.output.write_bytes(
        json.dumps(header).encode() + b"\n" + zlib.compress(payload.tobytes(), 9)
    )
    print(f"{len(chosen)} of {len(recordings)} movements by {len(tempo)} participants")


if __name__ == "__main__":
    main()
