import json
import subprocess
import sys
from math import hypot
from random import Random
from statistics import median

import pytest
from update_golden import GOLDEN_PATH, generate_case

from humanpath import Trajectory, generate
from humanpath.geometry import as_targets

GOLDEN = json.loads(GOLDEN_PATH.read_text())


@pytest.mark.parametrize("case", GOLDEN, ids=lambda case: str(case["seed"]))
def test_seeded_output_is_stable(case) -> None:
    """Locks exact output, so changes to the generated movements are deliberate."""
    path = generate_case(case)
    assert len(path.xs) == case["count"]
    for index, x, y, time in case["samples"]:
        actual = path.xs[index], path.ys[index], path.times[index]
        assert actual == pytest.approx((x, y, time), abs=1e-5)


@pytest.mark.parametrize(
    ("end", "size"),
    [
        ((800.0, 450.0), 40.0),
        ((-900.0, 30.0), (120.0, 10.0)),
        ((5000.0, 3000.0), 4.0),
        ((103.0, 202.0), 50.0),
    ],
)
def test_movement_joins_start_and_target(end, size) -> None:
    rng = Random(7)
    start = (100.0, 200.0)
    (target,) = as_targets(end, size)
    for _ in range(100):
        path = generate(start, end, size, rng=rng)
        assert (path.xs[0], path.ys[0]) == start
        assert target.offset((path.xs[-1], path.ys[-1])) <= 1
        assert len(path.xs) == len(path.ys) == len(path.times)
        assert path.times[0] == 0.0
        assert path.times == sorted(set(path.times))


@pytest.mark.parametrize("speed", [0.25, 1.0, 5.0])
def test_every_waypoint_is_visited(speed) -> None:
    rng = Random(11)
    ends = [(300.0, 200.0), (600.0, 300.0), (580.0, 320.0), (580.0, 320.0), (100, 700)]
    size = (40.0, 24.0)
    for _ in range(200):
        path = generate((100.0, 100.0), ends, size, speed=speed, rng=rng)
        for target in as_targets(ends, size):
            assert any(target.offset(p) <= 1 for p in zip(path.xs, path.ys))


def test_corrections_shrink_with_hard_targets() -> None:
    """A long move to a tiny target must not wander by a share of its distance."""
    rng = Random(7)
    wander = []
    for _ in range(200):
        xs, ys, _ = generate((0.0, 0.0), (4000.0, 0.0), 8.0, rng=rng)
        tail = range(len(xs) * 9 // 10, len(xs))
        wander.append(max(hypot(xs[i] - xs[-1], ys[i] - ys[-1]) for i in tail))
    assert median(wander) < 40


def test_starting_on_the_target_is_a_no_op() -> None:
    path = generate((5.0, 5.0), (5.0, 5.0), 10.0)
    assert set(path.xs) == {5.0} and set(path.ys) == {5.0}


def typical_duration(distance: float, size: float, **options) -> float:
    rng = Random(7)
    return median(
        generate((0, 0), (distance, 0), size, rng=rng, **options).duration
        for _ in range(300)
    )


def test_harder_targets_take_longer() -> None:
    durations = [typical_duration(*c) for c in ((200, 40), (800, 40), (3000, 10))]
    assert durations == sorted(durations)


def test_tempo_is_slower_when_positive() -> None:
    durations = [typical_duration(500, 40, tempo=t) for t in (-1.5, 0.0, 1.5)]
    assert durations == sorted(durations)


def test_speed_divides_duration() -> None:
    assert typical_duration(500, 40, speed=2.0) == pytest.approx(
        typical_duration(500, 40) / 2
    )
    with pytest.raises(ValueError, match="positive"):
        generate((0, 0), (10, 10), 5, speed=0)


def test_duration_limits() -> None:
    assert typical_duration(500, 40, duration_limits=(0.01, 0.2)) == 0.2
    assert typical_duration(500, 40, duration_limits=(4.0, 5.0)) == 4.0


def test_speeds_of_uniform_motion() -> None:
    path = Trajectory([0, 3, 6], [0, 4, 8], [0, 1, 2])
    assert path.speeds() == [5, 5, 5]
    assert path.duration == 2
    assert list(path.points())[1] == (3, 4, 1)


def test_import_needs_only_the_standard_library() -> None:
    code = (
        "import sys, humanpath; humanpath.generate((0, 0), (9, 9), 3);"
        "print({'numpy', 'matplotlib'} & set(sys.modules))"
    )
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    assert result.stdout.strip() == "set()"
