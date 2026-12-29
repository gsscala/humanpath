"""Record the current output for ``test_output_has_not_changed``.

Run this only after a deliberate change to how scrolling is generated.
"""

import json
import random
from pathlib import Path

import humanpath

CASES = [
    ("scroll", 7, 1),
    ("scroll", -18, 2),
    ("scroll", 90, 3),
    ("browse", 40, 4),
]

rows = []
for function, notches, seed in CASES:
    result = getattr(humanpath, function)(notches, rng=random.Random(seed))
    rows.append(
        {
            "function": function,
            "notches": notches,
            "seed": seed,
            "steps": [notch.step for notch in result],
            "times": [round(notch.time, 9) for notch in result],
        }
    )
Path(__file__).with_name("golden_scrolling.json").write_text(json.dumps(rows) + "\n")
