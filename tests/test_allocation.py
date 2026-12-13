"""Sharing a resource down a tree, and summing light up it."""
import numpy as np
import pytest

from openglcontext_trees.allocation import borchert_honda, inherit, resource_down, subtree_sums


def test_the_split_shares_all_of_the_resource():
    v = np.array([4.0, 4.0, 4.0])
    main, lateral = borchert_honda(v, np.array([3.0, 1.0, 0.2]), np.array([1.0, 1.0, 5.0]), 0.5)
    assert main + lateral == pytest.approx(v)


def test_an_even_bias_follows_the_light():
    main, lateral = borchert_honda(np.array([8.0]), np.array([3.0]), np.array([1.0]), 0.5)
    assert main[0] == pytest.approx(6.0) and lateral[0] == pytest.approx(2.0)


def test_a_higher_bias_favours_the_leader_and_a_lower_one_the_laterals():
    args = (np.array([8.0]), np.array([2.0]), np.array([2.0]))
    leader = borchert_honda(*args, 0.56)[0][0]
    spreading = borchert_honda(*args, 0.46)[0][0]
    assert leader > 4.0 > spreading


def test_with_nothing_on_one_side_the_other_takes_it_all():
    main, lateral = borchert_honda(np.array([5.0, 5.0]), np.array([2.0, 0.0]),
                                   np.array([0.0, 3.0]), 0.5)
    assert main.tolist() == [5.0, 0.0] and lateral.tolist() == [0.0, 5.0]


def test_with_no_light_at_all_nothing_is_shared():
    main, lateral = borchert_honda(np.array([5.0]), np.array([0.0]), np.array([0.0]), 0.5)
    assert main[0] == 0.0 and lateral[0] == 0.0


def test_subtree_sums_add_every_descendant():
    #        0
    #       / \
    #      1   2
    #      |
    #      3
    parent = np.array([-1, 0, 0, 1])
    own = np.array([1.0, 2.0, 4.0, 8.0])
    assert subtree_sums(parent, own).tolist() == [15.0, 10.0, 4.0, 8.0]


def test_subtree_sums_run_over_several_roots():
    parent = np.array([-1, 0, -1, 2])
    assert subtree_sums(parent, np.array([1.0, 1.0, 1.0, 1.0])).tolist() == [2.0, 1.0, 2.0, 1.0]


def test_resource_flows_down_by_the_factor_at_each_step():
    parent = np.array([-1, 0, 0, 1])
    factor = np.array([0.0, 0.5, 0.25, 0.1])
    v = resource_down(parent, factor, {0: 8.0})
    assert v.tolist() == pytest.approx([8.0, 4.0, 2.0, 0.4])


def test_a_flag_is_inherited_by_everything_below():
    parent = np.array([-1, 0, 0, 1, 3, 2])
    flags = np.array([False, False, False, True, False, False])
    assert inherit(parent, flags).tolist() == [False, False, False, True, True, False]
