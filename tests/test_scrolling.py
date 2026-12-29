import json
import random
from itertools import pairwise
from pathlib import Path

import pytest

from humanpath import browse, scroll
from humanpath.scrolling import Notches, choose_person

GOLDEN = Path(__file__).with_name("golden_scrolling.json")


@pytest.mark.parametrize("move", [scroll, browse])
@pytest.mark.parametrize("notches", [1, -1, 2, 5, -12, 40, 41, -150])
def test_goes_exactly_as_far_as_asked(move, notches):
    for seed in range(20):
        result = move(notches, rng=random.Random(seed))
        assert sum(notch.step for notch in result) == notches
        assert {notch.step for notch in result} <= {1, -1}


@pytest.mark.parametrize("move", [scroll, browse])
def test_time_starts_at_zero_and_advances(move):
    for seed in range(50):
        result = move(30, rng=random.Random(seed))
        assert result[0].time == 0
        assert all(b.time - a.time >= 0.0039 for a, b in pairwise(result))
        assert result.duration == result[-1].time


@pytest.mark.parametrize("move", [scroll, browse])
def test_nothing_to_scroll(move):
    assert move(0) == Notches()
    assert move(0).duration == 0


@pytest.mark.parametrize("move", [scroll, browse])
def test_refuses_parts_of_a_notch(move):
    with pytest.raises(TypeError):
        move(2.5)


def test_same_seed_gives_same_scroll():
    assert scroll(9, rng=random.Random(3)) == scroll(9, rng=random.Random(3))
    assert scroll(9, rng=random.Random(3)) != scroll(9, rng=random.Random(4))


def test_no_variability_repeats_recorded_gaps():
    person = choose_person(random.Random(1))
    recorded = {gap for one in person.scrolls for gap in one.gaps}
    result = scroll(6, person, variability=0, rng=random.Random(2))
    for before, after in pairwise(result):
        gap = after.time - before.time
        assert min(abs(gap - other) for other in recorded) < 1e-9


def test_short_scrolls_have_no_pause_and_far_ones_do():
    rng = random.Random(5)
    longest = [
        max(b.time - a.time for a, b in pairwise(scroll(distance, rng=rng)))
        for distance in [20] * 20 + [200] * 20
    ]
    assert max(longest[:20]) < 0.7
    assert min(longest[20:]) > 0.5


def test_browsing_never_goes_back_past_the_start():
    for seed in range(30):
        position = 0
        settled = [0]
        result = browse(60, rng=random.Random(seed))
        for before, after in pairwise([*result, None]):
            position += before.step
            if after is None or after.time - before.time > 0.6:
                settled.append(position)
        assert min(settled) >= 0
        assert settled[-1] == 60


def test_browsing_takes_longer_than_scrolling():
    person = choose_person(random.Random(1))
    rng = random.Random(1)
    direct = sum(scroll(40, person, rng=rng).duration for _ in range(20))
    reading = sum(browse(40, person, rng=rng).duration for _ in range(20))
    assert reading > 2 * direct


def test_output_has_not_changed():
    for case in json.loads(GOLDEN.read_text()):
        move = {"scroll": scroll, "browse": browse}[case["function"]]
        result = move(case["notches"], rng=random.Random(case["seed"]))
        assert [notch.step for notch in result] == case["steps"]
        assert [notch.time for notch in result] == pytest.approx(case["times"])
