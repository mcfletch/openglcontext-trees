"""The pipe model: a branch is as thick as the branches it carries."""
import numpy as np
import pytest

from openglcontext_trees.girth import AGE_EXPONENT, radii


def test_a_lone_branch_has_the_tip_radius():
    assert radii(np.array([-1]), 0.01, 2.0).tolist() == [0.01]


def test_a_parent_carries_the_sum_of_its_children_to_the_exponent():
    parent = np.array([-1, 0, 0])
    r = radii(parent, 0.01, 2.0)
    assert r[1] == r[2] == pytest.approx(0.01)
    assert r[0] ** 2 == pytest.approx(0.01 ** 2 * 2)


def test_the_exponent_changes_how_fast_a_trunk_thickens():
    parent = np.array([-1, 0, 0, 0, 0])
    fat = radii(parent, 0.01, 2.0)[0]
    slim = radii(parent, 0.01, 3.0)[0]
    assert fat == pytest.approx(0.02) and slim == pytest.approx(0.01 * 4 ** (1 / 3))
    assert slim < fat


def test_an_unbranched_shoot_keeps_one_radius_and_a_branch_thickens_it():
    parent = np.array([-1, 0, 1, 2, 3, 2])
    r = radii(parent, 0.01, 2.0)
    assert r[3] == r[4] == r[5] == pytest.approx(0.01)
    assert r[0] == r[1] == r[2] > r[3]


def test_a_radius_is_never_less_than_a_child_has():
    rng = np.random.default_rng(3)
    parent = np.array([-1] + [int(rng.integers(0, i)) for i in range(1, 300)])
    r = radii(parent, 0.004, 2.2)
    assert np.all(r[parent[1:]] >= r[1:] - 1e-12)
    assert r.min() == pytest.approx(0.004)


def test_what_a_removed_branch_carried_still_thickens_the_branch_it_grew_from():
    parent = np.array([-1, 0, 0])
    whole = radii(parent, 0.01, 2.0)
    carried = np.array([0.0, 0.0, 0.0])
    kept = radii(np.array([-1, 0]), 0.01, 2.0, carried=np.array([0.0, 0.0]))
    assert kept[0] < whole[0]
    carried_after = np.array([0.0, 0.0])
    carried_after[0] = whole[2] ** 2
    assert radii(np.array([-1, 0]), 0.01, 2.0, carried=carried_after)[0] == pytest.approx(whole[0])
    assert carried.sum() == 0


def test_a_node_whose_only_children_were_removed_is_as_thick_as_they_were():
    r = radii(np.array([-1]), 0.01, 2.0, carried=np.array([0.0004]))
    assert r[0] == pytest.approx(0.02)


def test_a_branch_thickens_with_its_age_even_where_it_carries_nothing_more():
    parent = np.array([-1, 0, 1, 2])
    ages = np.array([20, 20, 20, 20])
    old = radii(parent, 0.004, 2.0, age=ages, rate=0.012)
    young = radii(parent, 0.004, 2.0, age=np.zeros(4), rate=0.012)
    assert old[0] == pytest.approx(0.004 + 0.012 * 20 ** AGE_EXPONENT)
    assert young[0] == pytest.approx(0.004)


def test_thickening_slows_with_age():
    one = radii(np.array([-1]), 0.004, 2.0, age=np.array([10]), rate=0.012)[0]
    two = radii(np.array([-1]), 0.004, 2.0, age=np.array([20]), rate=0.012)[0]
    assert one < two < 2 * one


def test_ageing_is_not_carried_up_into_the_pipe_sums():
    parent = np.array([-1, 0, 0])
    plain = radii(parent, 0.01, 2.0)[0]
    aged_children = radii(parent, 0.01, 2.0, age=np.array([0, 50, 50]), rate=0.012)[0]
    assert aged_children == pytest.approx(plain)


def test_a_limb_is_at_least_as_thick_as_the_pipe_model_and_the_ageing_each_ask():
    parent = np.array([-1, 0, 0, 0, 0, 0, 0])
    pipe = radii(parent, 0.01, 2.0)[0]
    aged = radii(parent, 0.01, 2.0, age=np.array([100, 0, 0, 0, 0, 0, 0]), rate=0.012)[0]
    assert pipe == pytest.approx(0.01 * 6 ** 0.5)
    assert aged == pytest.approx(0.01 + 0.012 * 100 ** AGE_EXPONENT) and aged > pipe


def test_no_branch_is_thinner_than_what_it_carries_when_ageing_is_added():
    rng = np.random.default_rng(5)
    parent = np.array([-1] + [int(rng.integers(0, i)) for i in range(1, 200)])
    born = np.cumsum(rng.integers(0, 2, 200))
    r = radii(parent, 0.004, 2.0, age=born.max() - born, rate=0.012)
    assert np.all(r[parent[1:]] >= r[1:] - 1e-12)


def test_limb_girth_thins_the_age_thickening_of_each_order_of_branch():
    parent = np.array([-1, 0, 1, 2])
    order = np.array([0, 1, 2, 3])
    age = np.full(4, 20)
    full = radii(parent, 0.004, 2.0, age=age, rate=0.012, order=order, limb_girth=1.0)
    thin = radii(parent, 0.004, 2.0, age=age, rate=0.012, order=order, limb_girth=0.5)
    assert thin[0] == pytest.approx(full[0]), 'the trunk keeps its thickening'
    assert thin[3] < thin[2] < thin[1] < thin[0]
    assert thin[2] == pytest.approx(0.004 + 0.012 * 20 ** AGE_EXPONENT * 0.25)
