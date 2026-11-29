"""Where the views go when a panel is docked down the right of the window.

The engine's named view arrangements spread over the whole window. A view
layout also takes a function from the window's size to one rectangle per view,
and :func:`docked_rects` is that function's arithmetic with the dock's width
taken off the right.
"""
from __future__ import annotations

__all__ = ['docked_rects']

Rect = tuple[int, int, int, int]


def docked_rects(count: int, width: int, height: int, dock: int,
                 split_at: tuple[float, float]) -> list[Rect]:
    """The rectangles for ``count`` views (1, 2 or 4) in the window left of a dock ``dock`` pixels wide.

    Two views sit side by side and four are read left to right, top to bottom.
    ``split_at`` is where they divide the free area, as fractions of its width
    and of its height measured from the top.
    """
    free = max(1, int(width) - max(0, int(dock)))
    height = int(height)
    across = min(max(round(free * split_at[0]), 0), free)
    below = height - min(max(round(height * split_at[1]), 0), height)
    if count == 1:
        return [(0, 0, free, height)]
    if count == 2:
        return [(0, 0, across, height), (across, 0, free - across, height)]
    if count == 4:
        return [(0, below, across, height - below), (across, below, free - across, height - below),
                (0, 0, across, below), (across, 0, free - across, below)]
    raise ValueError('a docked arrangement places 1, 2 or 4 views, not %d' % count)
