"""Views arranged beside a docked panel."""
from openglcontext_trees.editor.dock import docked_rects


def test_a_single_view_fills_what_the_dock_leaves():
    assert docked_rects(1, 1000, 600, 300, (0.5, 0.5)) == [(0, 0, 700, 600)]


def test_four_views_tile_the_free_area_and_the_dock_is_clear():
    rects = docked_rects(4, 1000, 600, 400, (0.5, 0.5))
    assert len(rects) == 4
    right = max(x + w for x, _, w, _ in rects)
    assert right == 600
    assert sum(w * h for _, _, w, h in rects) == 600 * 600
    assert rects[0][:2] == (0, 300) and rects[3][:2] == (300, 0)


def test_the_split_moves_the_centre_of_the_four():
    rects = docked_rects(4, 1000, 600, 0, (0.25, 0.4))
    assert rects[0] == (0, 360, 250, 240)
    assert rects[3] == (250, 0, 750, 360)


def test_a_dock_wider_than_the_window_leaves_a_sliver_not_a_negative_width():
    rects = docked_rects(1, 300, 200, 500, (0.5, 0.5))
    assert rects[0][2] >= 1


def test_two_views_sit_side_by_side():
    rects = docked_rects(2, 1000, 600, 200, (0.5, 0.5))
    assert [r[2] for r in rects] == [400, 400] and [r[0] for r in rects] == [0, 400]
