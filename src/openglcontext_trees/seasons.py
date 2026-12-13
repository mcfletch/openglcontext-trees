"""The time of year a tree is seen at, as what its foliage is doing.

``time_of_year`` runs from 0 to 1 and wraps: it is mid-winter at 0, the leaves
come out through spring, the tree is in full leaf in summer, the leaves turn
through autumn and fall in late autumn, and it is bare again by 0.95. An
evergreen does none of it.

:func:`foliage_state` says, for a time, what share of the leaves are on the
tree, how large they are, how far they are from their spring colour and how far
they have turned. The cards (:mod:`openglcontext_trees.foliage`) stagger each leaf
within those numbers, so a tree turns and drops its leaves a few at a time and
not all at once.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

__all__ = ['FoliageState', 'foliage_state', 'with_health', 'season_name', 'SEASON_TIMES', 'WINTER', 'SPRING',
           'SUMMER', 'AUTUMN', 'HABITS']

#: Whether a tree keeps its leaves through the winter.
HABITS = ('deciduous', 'evergreen')

WINTER, SPRING, SUMMER, AUTUMN = 'winter', 'spring', 'summer', 'autumn'

#: A time of year for each named stage, in the order the year runs.
SEASON_TIMES: dict[str, float] = {
    'winter': 0.0, 'spring': 0.14, 'summer': 0.42, 'early autumn': 0.66, 'autumn': 0.76,
    'late autumn': 0.86,
}

# Where each stage of the year begins and ends.
_LEAF_OUT = (0.06, 0.22)
_TURNING = (0.60, 0.84)
_FALLING = (0.74, 0.92)


@dataclass(frozen=True)
class FoliageState:
    """What the leaves are doing: ``cover`` the share on the tree, ``size`` their size as a share
    of full, ``spring`` how far they are from the pale green they open in (1 at the start), and
    ``autumn`` how far they have turned (1 is their full autumn colour).
    ``chlorosis`` is how far they have yellowed from ill health."""

    cover: float
    size: float
    spring: float
    autumn: float
    chlorosis: float = 0.0


def _ramp(time: float, span: tuple[float, float]) -> float:
    """0 before the span, 1 after it, and a smooth rise between."""
    low, high = span
    x = min(max((time - low) / (high - low), 0.0), 1.0)
    return x * x * (3.0 - 2.0 * x)


def foliage_state(time_of_year: float, habit: str) -> FoliageState:
    """The foliage of a tree of ``habit`` at ``time_of_year`` (wrapped into 0 to 1)."""
    if habit not in HABITS:
        raise ValueError('habit %r is not one of %s' % (habit, HABITS))
    if habit == 'evergreen':
        return FoliageState(1.0, 1.0, 0.0, 0.0)
    time = time_of_year - math.floor(time_of_year)
    out = _ramp(time, _LEAF_OUT)
    if time < _TURNING[0] and out == 0.0:
        return FoliageState(0.0, 0.0, 1.0, 0.0)
    cover = 1.0 - _ramp(time, _FALLING)
    if time < _LEAF_OUT[1]:
        return FoliageState(1.0 if out > 0.0 else 0.0, 0.2 + 0.8 * out, 1.0 - out, 0.0)
    return FoliageState(cover, 1.0, 0.0, _ramp(time, _TURNING))


def with_health(state: FoliageState, health: float) -> FoliageState:
    """``state`` for a tree of ``health`` from 0 (dying) to 1 (well).

    A sick tree keeps fewer leaves, smaller and yellower, a share of what a
    well one has: at health 0 it keeps 35 percent of the leaves at 70 percent of
    their size. A bare tree stays bare.
    """
    if not 0.0 <= health <= 1.0:
        raise ValueError('health is %r, outside 0 to 1' % (health,))
    return FoliageState(
        cover=state.cover * (0.35 + 0.65 * health), size=state.size * (0.7 + 0.3 * health),
        spring=state.spring, autumn=state.autumn, chlorosis=1.0 - health)


def season_name(time_of_year: float) -> str:
    """The name in :data:`SEASON_TIMES` whose time is nearest ``time_of_year``, going round the year."""
    time = time_of_year - math.floor(time_of_year)
    return min(SEASON_TIMES, key=lambda name: min(abs(time - SEASON_TIMES[name]),
                                                   1.0 - abs(time - SEASON_TIMES[name])))
