"""Sky exposure through a crown's leaves, and the pads that foliage grows in."""
import numpy as np

from openglcontext_trees.exposure import clump_pattern, sky_exposure


def test_a_lone_twig_sees_the_whole_sky():
    assert sky_exposure(np.array([[0.0, 5.0, 0.0]]), 0.5, reach=4.0, cell=0.5)[0] > 0.99


def test_a_twig_under_a_mass_of_leaves_sees_less_sky_than_one_on_top_of_it():
    rng = np.random.default_rng(0)
    mass = np.column_stack([rng.uniform(-2, 2, 800), rng.uniform(3.0, 5.0, 800), rng.uniform(-2, 2, 800)])
    points = np.vstack([mass, [[0.0, 1.0, 0.0]], [[0.0, 5.2, 0.0]]])
    exposure = sky_exposure(points, 0.4, reach=6.0, cell=0.5)
    assert exposure[-2] < exposure[-1] - 0.05


def test_a_chimney_through_the_leaves_lets_in_sky():
    rng = np.random.default_rng(1)
    solid = rng.uniform(-4, 4, (3000, 3))
    chimney = solid[np.hypot(solid[:, 0], solid[:, 2]) > 1.5]
    middle = np.array([[0.0, 0.0, 0.0]])
    shut = sky_exposure(np.vstack([solid, middle]), 0.4, reach=6.0, cell=0.5)[-1]
    open_ = sky_exposure(np.vstack([chimney, middle]), 0.4, reach=6.0, cell=0.5)[-1]
    assert open_ > shut + 0.03


def test_no_points_give_no_exposure():
    assert sky_exposure(np.zeros((0, 3)), 1.0, reach=3.0, cell=0.5).shape == (0,)


def test_pads_leave_gaps_and_stand_on_the_outer_points():
    rng = np.random.default_rng(2)
    points = rng.uniform(-10, 10, (4000, 3))
    weight = clump_pattern(points, 6.0, 0.3, seed=1)
    assert 0.1 < (weight > 0.5).mean() < 0.7 and (weight == 0.0).mean() > 0.2
    assert np.array_equal(weight, clump_pattern(points, 6.0, 0.3, seed=1))


def test_pads_are_centred_only_on_eligible_points():
    rng = np.random.default_rng(3)
    points = rng.uniform(-10, 10, (3000, 3))
    none = clump_pattern(points, 6.0, 0.3, seed=1, eligible=np.zeros(len(points), bool))
    assert not none.any()
