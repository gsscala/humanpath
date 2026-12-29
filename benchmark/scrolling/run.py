"""Run a scroll generator on the prepared tasks.

    python benchmark/scrolling/run.py ghost-cursor adserp

Third-party generators run arbitrary code; ``sandbox.sh`` keeps them off the network and
your files. Use ``--limit`` for slow ones.
"""

from __future__ import annotations

import argparse
import random
from time import perf_counter

import numpy as np
from generators import GENERATORS
from work import load_tasks, save_scrolls


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("generator", choices=GENERATORS)
    parser.add_argument("dataset")
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()

    random.seed(1)
    np.random.seed(1)
    tasks = load_tasks(args.dataset)[: args.limit]
    generate = GENERATORS[args.generator](args.dataset)
    generate(tasks[0])  # Exclude loading from the timing.
    start = perf_counter()
    recordings = [generate(task) for task in tasks]
    elapsed = perf_counter() - start
    save_scrolls(args.dataset, args.generator, recordings)
    each = elapsed * 1000 / sum(map(len, recordings))
    print(f"{args.generator} {args.dataset}: {each:.3f} ms per event")


if __name__ == "__main__":
    main()
