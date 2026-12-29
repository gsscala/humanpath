import pytest

from humanpath.geometry import Target, as_targets


def test_one_point_and_a_series_are_both_accepted() -> None:
    assert as_targets((1, 2), 10) == [Target((1, 2), (10, 10))]
    assert as_targets([(1, 2), (3, 4)], (10, 20)) == [
        Target((1, 2), (10, 20)),
        Target((3, 4), (10, 20)),
    ]


@pytest.mark.parametrize(
    ("points", "size", "error"),
    [
        ([], 10, ValueError),
        ("ab", 10, TypeError),
        (5, 10, TypeError),
        ((1, 2), 0, ValueError),
        ((1, 2), (10, -1), ValueError),
    ],
)
def test_invalid_targets_are_rejected(points, size, error) -> None:
    with pytest.raises(error):
        as_targets(points, size)


def test_offset_is_one_on_the_edge() -> None:
    target = Target((10, 10), (40, 20))
    assert target.offset((30, 10)) == target.offset((10, 0)) == 1
    assert target.width_along(1, 0) == 40
    assert target.width_along(0, 1) == 20
