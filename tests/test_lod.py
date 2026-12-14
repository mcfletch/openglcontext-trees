"""Levels of detail made from a grown tree: fewer branches, fewer and larger leaf cards."""
import numpy as np
import pytest

from openglcontext_trees.build import grow
from openglcontext_trees.document import TreeDocument
from openglcontext_trees.lod import LodLevel, lod_levels
from openglcontext_trees.presets import preset


@pytest.fixture(scope='module')
def oak():
    return grow(TreeDocument(preset('oak'), seed=2))


@pytest.fixture(scope='module')
def levels(oak):
    return lod_levels(oak)


def triangles(level):
    return level.bark.triangles + level.foliage.triangles


def card_area(foliage):
    corners = foliage.positions.reshape(-1, 4, 3).astype(float)
    return float(np.linalg.norm(np.cross(corners[:, 1] - corners[:, 0], corners[:, 3] - corners[:, 0]), axis=1).sum())


def test_level_zero_is_the_tree_as_grown(oak, levels):
    first = levels[0]
    assert isinstance(first, LodLevel)
    assert first.bark.triangles == oak.bark.triangles
    assert first.foliage.triangles == oak.foliage.triangles


def test_each_level_has_fewer_triangles_than_the_last(levels):
    counts = [triangles(level) for level in levels]
    assert counts == sorted(counts, reverse=True) and len(set(counts)) == len(counts)


def test_a_level_costs_about_its_share_of_the_triangles(levels):
    total = triangles(levels[0])
    for level in levels[1:]:
        assert 0.4 * level.share * total < triangles(level) < 2.0 * level.share * total, (
            level.share, triangles(level) / total)


def test_a_coarser_level_keeps_the_trees_height_and_spread(oak, levels):
    def extent(level, axis):
        points = np.concatenate([level.bark.positions, level.foliage.positions])
        return float(np.ptp(points[:, axis])), float(points[:, axis].max())

    height, top = extent(levels[0], 1)
    width, _ = extent(levels[0], 0)
    for level in levels[1:]:
        assert extent(level, 1)[1] > 0.9 * top
        assert extent(level, 0)[0] > 0.7 * width
    assert oak.bark.triangles == levels[0].bark.triangles and height > 0


def test_a_coarser_level_keeps_the_crowns_leaf_area(levels):
    area = card_area(levels[0].foliage)
    for level in levels[1:]:
        assert 0.4 * area < card_area(level.foliage) < 2.0 * area, level.share


def test_a_coarser_level_draws_its_wood_in_fewer_sides(levels):
    sides = [level.bark_sides for level in levels]
    assert sides == sorted(sides, reverse=True) and sides[-1] < sides[0]


def test_every_level_names_what_it_is_drawn_from(levels):
    coverage = [level.coverage for level in levels]
    assert coverage == sorted(coverage, reverse=True)
    assert coverage[0] >= 0.5, 'the finest level is for a viewer next to the tree'


def test_a_tree_without_leaves_still_has_every_level(oak):
    winter = grow(TreeDocument(preset('oak'), seed=2, time_of_year=0.0))
    for level in lod_levels(winter):
        assert level.foliage.triangles == 0 and level.bark.triangles > 0


def test_a_level_can_be_asked_for_by_its_triangle_budget(oak):
    from openglcontext_trees.lod import level_within

    total = oak.bark.triangles + oak.foliage.triangles
    level = level_within(oak, 8000)
    assert 0.5 * 8000 < level.triangles < 1.5 * 8000
    assert level.share == pytest.approx(8000 / total)
    assert level_within(oak, 10 * total).triangles == total, 'a tree already within budget is its own level'


def test_a_budgeted_level_spends_most_of_it_on_leaves(oak):
    from openglcontext_trees.lod import level_within

    level = level_within(oak, 8000)
    assert level.foliage.triangles > 1.2 * level.bark.triangles
    assert level.bark.triangles > 0


def test_fewer_outline_sectors_lower_the_floor_under_a_small_levels_wood(oak):
    from openglcontext_trees.lod import level_within

    wide = level_within(oak, 1200, 4)
    narrow = level_within(oak, 1200, 4, outline_sectors=2)
    assert narrow.bark.triangles < 0.75 * wide.bark.triangles
    top = max(oak.bark.positions[:, 1].max(), oak.foliage.positions[:, 1].max())
    assert narrow.bark.positions[:, 1].max() > 0.5 * top, 'the highest branch is kept whatever the number of sectors'
