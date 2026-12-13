"""The light grid: shadows cast down a widening pyramid, and where a bud looks for light."""
import numpy as np
import pytest

from openglcontext_trees.voxels import LightGrid


def grid(**settings):
    defaults = {'depth': 6, 'decay': 1.5, 'strength': 0.3}
    defaults.update(settings)
    return LightGrid((-5.0, 0.0, -5.0), (5.0, 10.0, 5.0), 1.0, **defaults)


def lit(casters, **settings):
    """A grid shaded by ``casters``, each of which is also a bud that asks for light."""
    shaded = grid(**settings)
    shaded.update(np.asarray(casters, float).reshape(-1, 3))
    return shaded


def light(casters, query, **settings):
    return lit(casters, **settings).light(np.asarray([query], float))[0]


def test_the_grid_covers_the_box_in_whole_voxels():
    assert grid().shape == (10, 10, 10)
    assert LightGrid((0, 0, 0), (2.5, 1.0, 1.0), 1.0).shape == (3, 1, 1)


def test_a_point_is_found_in_its_voxel_and_a_point_outside_is_not_inside():
    cells, inside = grid().cell(np.array([[0.5, 0.5, 0.5], [-5.5, 0.5, 0.0], [0.0, 11.0, 0.0]]))
    assert inside.tolist() == [True, False, False]
    assert cells[0].tolist() == [5, 0, 5]


def test_a_bud_in_the_open_has_full_light_and_is_not_shaded_by_its_own_node():
    assert light([[0.5, 5.5, 0.5]], [0.5, 5.5, 0.5]) == pytest.approx(1.0)


def test_light_under_a_bud_falls_by_the_shade_it_casts_there():
    for depth in range(1, 5):
        expected = 1.0 - 0.3 * 1.5 ** -depth
        both = [[0.5, 8.5, 0.5], [0.5, 8.5 - depth, 0.5]]
        assert light(both, both[1]) == pytest.approx(expected)


def test_the_shadow_widens_one_voxel_a_side_for_each_voxel_down():
    top = [0.5, 8.5, 0.5]
    for query, shaded in (([1.5, 7.5, 0.5], True), ([2.5, 7.5, 0.5], False),
                          ([2.5, 6.5, 0.5], True), ([3.5, 6.5, 0.5], False),
                          ([0.5, 9.5, 0.5], False), ([1.5, 8.5, 0.5], False)):
        value = light([top, query], query)
        assert bool(value < 0.99) is shaded, query


def test_shadows_from_several_buds_add():
    query = [0.5, 5.5, 0.5]
    one = light([[0.5, 8.5, 0.5], query], query)
    two = light([[0.5, 8.5, 0.5], [0.5, 7.5, 0.5], query], query)
    assert two < one < 1.0


def test_light_never_goes_below_zero():
    query = [0.5, 8.5, 0.5]
    crowd = [[0.5, 9.5, 0.5]] * 50 + [query]
    assert light(crowd, query, strength=1.0) == 0.0


def test_a_point_outside_the_grid_sees_the_open_sky_unless_it_is_under_the_ground():
    shaded = lit([[0.5, 8.5, 0.5]])
    assert shaded.light(np.array([[50.0, 5.0, 0.0]]))[0] == 1.0
    assert shaded.light(np.array([[0.0, -3.0, 0.0]]))[0] == 0.0


def test_the_shade_is_not_carried_into_the_next_update():
    shaded = lit([[0.5, 8.5, 0.5], [0.5, 6.5, 0.5]])
    shaded.update(np.array([[0.5, 6.5, 0.5]]))
    assert shaded.light(np.array([[0.5, 6.5, 0.5]]))[0] == pytest.approx(1.0)


def test_a_bud_turns_away_from_a_shaded_side():
    canopy = [[x + 0.5, 6.5, 0.5] for x in range(1, 5)]
    direction = lit(canopy).best_direction(
        np.array([[0.5, 3.5, 0.5]]), np.array([[0.0, 1.0, 0.0]]), angle=120.0, radius=2)
    assert direction[0, 0] < 0.0
    assert np.linalg.norm(direction[0]) == pytest.approx(1.0)


def test_a_bud_in_the_open_keeps_looking_the_way_it_points():
    direction = lit(np.zeros((0, 3))).best_direction(
        np.array([[0.5, 3.5, 0.5]]), np.array([[0.0, 1.0, 0.0]]), angle=100.0, radius=2)
    assert direction[0] == pytest.approx([0.0, 1.0, 0.0])


def test_a_bud_never_looks_into_the_ground():
    direction = lit(np.zeros((0, 3))).best_direction(
        np.array([[0.5, 0.5, 0.5]]), np.array([[0.0, -1.0, 0.0]]), angle=100.0, radius=2)
    assert direction[0, 1] >= 0.0 or direction[0, 1] == pytest.approx(-1.0)


def test_a_narrow_cone_looks_only_inside_itself():
    canopy = [[x + 0.5, 6.5, z + 0.5] for x in range(-4, 4) for z in range(-4, 4)]
    direction = lit(canopy).best_direction(
        np.array([[0.5, 3.5, 0.5]]), np.array([[0.0, 1.0, 0.0]]), angle=30.0, radius=2)
    assert direction[0, 1] > 0.9


def test_directions_are_chosen_for_many_buds_at_once():
    rng = np.random.default_rng(1)
    points = rng.uniform([-4, 1, -4], [4, 9, 4], size=(5000, 3))
    chosen = lit(points).best_direction(
        points, np.tile([0.0, 1.0, 0.0], (5000, 1)), angle=100.0, radius=2)
    assert chosen.shape == (5000, 3)
    assert np.allclose(np.linalg.norm(chosen, axis=1), 1.0)
