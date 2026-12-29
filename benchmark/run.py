"""Run a generator on the prepared tasks.

    python benchmark/run.py humanpath adserp

Third-party generators run arbitrary code; ``sandbox.sh`` keeps them off the network and
your files. Use ``--limit`` for slow ones.
"""

from __future__ import annotations

import argparse
import random
from time import perf_counter

import numpy as np
from generators import GENERATORS
from work import load_tasks, save_paths


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("generator", choices=GENERATORS)
    parser.add_argument("dataset")
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()

    random.seed(1)
    np.random.seed(1)
    tasks = load_tasks(args.dataset)[: args.limit]
    generate = GENERATORS[args.generator]()
    generate(tasks[0])  # Exclude loading from the timing.
    start = perf_counter()
    paths = [generate(task) for task in tasks]
    elapsed = (perf_counter() - start) / len(tasks)
    save_paths(args.dataset, args.generator, paths)
    print(f"{args.generator} {args.dataset}: {elapsed * 1000:.1f} ms per movement")


if __name__ == "__main__":
    main()
