"""The growing store of metamers and buds."""
import numpy as np
import pytest

from openglcontext_trees.skeleton import Buds, Skeleton


def test_columns_grow_past_their_first_capacity_and_keep_their_rows():
    skeleton = Skeleton(capacity=2)
    first = skeleton.append(3, parent=[-1, 0, 1], born=[0, 1, 2])
    second = skeleton.append(4, parent=[2, 3, 3, 3], born=5)
    assert (first, second) == (0, 3) and skeleton.n == 7
    assert skeleton['parent'].tolist() == [-1, 0, 1, 2, 3, 3, 3]
    assert skeleton['born'].tolist() == [0, 1, 2, 5, 5, 5, 5]


def test_a_vector_column_takes_one_row_for_all_or_one_for_each():
    skeleton = Skeleton()
    skeleton.append(2, end=[1.0, 2.0, 3.0])
    skeleton.append(2, end=[[0, 0, 0], [4, 5, 6]])
    assert skeleton['end'].tolist() == [[1, 2, 3], [1, 2, 3], [0, 0, 0], [4, 5, 6]]


def test_a_column_the_caller_does_not_give_starts_at_its_default():
    skeleton = Skeleton()
    skeleton.append(2, parent=[-1, 0])
    assert skeleton['alive'].tolist() == [True, True]
    assert skeleton['order'].tolist() == [0, 0]


def test_a_view_writes_through():
    buds = Buds()
    buds.append(3, node=[0, 0, 1])
    buds['alive'][1] = False
    assert buds['alive'].tolist() == [True, False, True]


def test_an_unknown_column_is_refused():
    with pytest.raises(KeyError, match='girth'):
        Skeleton().append(1, girth=3)


def test_a_row_count_that_does_not_fit_is_refused():
    with pytest.raises(ValueError, match='parent'):
        Skeleton().append(3, parent=[1, 2])


def test_a_view_is_as_long_as_the_rows_not_the_capacity():
    skeleton = Skeleton(capacity=64)
    skeleton.append(5)
    assert len(skeleton['end']) == 5 and np.shape(skeleton['end']) == (5, 3)


def test_selecting_rows_keeps_them_in_order_and_drops_the_rest():
    skeleton = Skeleton(capacity=4)
    skeleton.append(5, parent=[-1, 0, 1, 2, 3], born=[0, 1, 2, 3, 4])
    skeleton.select(np.array([0, 2, 4]))
    assert skeleton.n == 3 and skeleton['born'].tolist() == [0, 2, 4]
    skeleton.append(2, born=9)
    assert skeleton['born'].tolist() == [0, 2, 4, 9, 9]


def test_a_masked_skeleton_has_another_alive_column_and_leaves_the_original_alone():
    skeleton = Skeleton()
    skeleton.append(4, parent=[-1, 0, 1, 2])
    mask = np.array([True, True, False, False])
    masked = skeleton.masked(mask)
    assert masked['alive'].tolist() == mask.tolist()
    assert skeleton['alive'].tolist() == [True] * 4
    assert masked['parent'].tolist() == skeleton['parent'].tolist() and masked.n == 4
