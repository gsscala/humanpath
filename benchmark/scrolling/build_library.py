# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy"]
# ///
"""Rebuild the library of recorded scrolling bundled with humanpath.

uv run benchmark/scrolling/build_library.py mouse-movement-data.zip
"""

from __future__ import annotations

import argparse
import json
import zlib
from itertools import pairwise
from pathlib import Path

import numpy as np
from recordings import Recording, is_held_out, load_adserp

OUTPUT = Path(__file__).parents[2] / "src/humanpath/data/scrolling.bin"
MINIMUM = 200  # Notches per person.


def encode(people: list[list[Recording]]) -> bytes:
    """Write what ``humanpath.scrolling.library.read_library`` reads.

    Each notch has the milliseconds since the previous one, zero at the start of a run,
    with the direction in the lowest bit.
    """
    values = []
    for runs in people:
        for run in runs:
            gaps = [0.0, *(after[0] - before[0] for before, after in pairwise(run))]
            # Notches in the same frame arrive together, but only a run starts with zero.
            times = np.maximum(1, np.round(np.array(gaps) * 1000)).astype(int)
            times[0] = 0
            values += [2 * time + (step > 0) for time, (_, step) in zip(times, run)]
    header = {
        "notches": [sum(map(len, runs)) for runs in people],
        "source": "https://zenodo.org/records/15236546 (CC BY 4.0), modified",
    }
    body = zlib.compress(np.array(values, "<u2").tobytes(), 9)
    return json.dumps(header).encode() + b"\n" + body


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    people = [
        runs
        for user, runs in load_adserp(args.dataset).items()
        if not is_held_out(user) and sum(map(len, runs)) >= MINIMUM
    ]
    args.output.write_bytes(encode(people))
    print(f"{args.output}: {len(people)} people, {args.output.stat().st_size} bytes")


if __name__ == "__main__":
    main()
