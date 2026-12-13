"""The time of year a tree is seen at: bare in winter, leafing out, green, turning, dropping its leaves."""
import pytest

from openglcontext_trees.seasons import (
    AUTUMN,
    SEASON_TIMES,
    SPRING,
    SUMMER,
    WINTER,
    FoliageState,
    foliage_state,
    season_name,
)


def state(time, habit='deciduous'):
    return foliage_state(time, habit)


def test_a_deciduous_tree_is_bare_in_winter_and_leaved_in_summer():
    assert state(SEASON_TIMES['winter']).cover == 0.0
    summer = state(SEASON_TIMES['summer'])
    assert summer == FoliageState(cover=1.0, size=1.0, spring=0.0, autumn=0.0)


def test_leaves_come_out_small_and_pale_and_grow_through_spring():
    early, late = state(0.12), state(0.20)
    assert 0.0 < early.size < late.size <= 1.0
    assert early.cover == 1.0 and early.spring > late.spring > 0.0


def test_leaves_turn_before_they_fall_and_then_fall_until_the_tree_is_bare():
    turning, falling, bare = state(0.68), state(0.80), state(0.94)
    assert turning.autumn > 0.0 and turning.cover == 1.0
    assert falling.autumn > turning.autumn and 0.0 < falling.cover < 1.0
    assert bare.cover == 0.0


def test_the_cover_rises_once_through_the_year_and_falls_once():
    covers = [state(t / 200).cover for t in range(200)]
    peak = covers.index(1.0)
    assert min(covers) == 0.0
    assert all(a <= b + 1e-12 for a, b in zip(covers[:peak], covers[1:peak + 1], strict=False))
    last = len(covers) - 1 - covers[::-1].index(1.0)
    assert all(a >= b - 1e-12 for a, b in zip(covers[last:], covers[last + 1:], strict=False))


def test_the_colour_turns_once_and_does_not_turn_back():
    autumn = [state(t / 200).autumn for t in range(200)]
    peak = autumn.index(max(autumn))
    assert max(autumn) == 1.0 and autumn[0] == 0.0
    assert all(a <= b + 1e-12 for a, b in zip(autumn[:peak], autumn[1:peak + 1], strict=False))


def test_an_evergreen_is_the_same_all_year():
    for time in (0.0, 0.1, 0.4, 0.7, 0.85, 0.97):
        assert state(time, 'evergreen') == foliage_state(0.4, 'evergreen')
    assert foliage_state(0.4, 'evergreen').cover == 1.0


def test_the_time_wraps_round_the_year():
    assert state(1.25) == state(0.25) and state(-0.75) == state(0.25)


def test_every_named_season_is_a_time_and_is_named_back():
    for name, time in SEASON_TIMES.items():
        assert season_name(time) == name
    assert season_name(0.45) == 'summer' and season_name(0.99) == 'winter'
    assert {WINTER, SPRING, SUMMER, AUTUMN} <= set(SEASON_TIMES)


def test_an_unknown_habit_is_refused():
    with pytest.raises(ValueError, match='habit'):
        foliage_state(0.4, 'semi')


def test_a_sick_tree_keeps_fewer_leaves_that_are_smaller_and_yellower():
    from openglcontext_trees.seasons import with_health

    summer = foliage_state(0.42, 'deciduous')
    well = with_health(summer, 1.0)
    sick = with_health(summer, 0.3)
    assert well == summer and summer.chlorosis == 0.0
    assert sick.cover < 0.6 and sick.size < summer.size and sick.chlorosis == pytest.approx(0.7)
    assert with_health(summer, 0.0).cover > 0.0


def test_health_leaves_a_bare_tree_bare_and_an_evergreen_ailing_the_same_way():
    from openglcontext_trees.seasons import with_health

    assert with_health(foliage_state(0.0, 'deciduous'), 0.2).cover == 0.0
    assert with_health(foliage_state(0.4, 'evergreen'), 0.2).cover < 1.0


def test_health_outside_its_range_is_refused():
    from openglcontext_trees.seasons import with_health

    with pytest.raises(ValueError, match='health'):
        with_health(foliage_state(0.4, 'deciduous'), 1.5)
