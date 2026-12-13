"""The structure of a tree as columns of numbers.

A tree is thousands of metamers (an internode with the node at its end) and
the buds that may grow from them. Each property is one NumPy array, so light,
resource and shedding are read and written for every metamer at once, and a
metamer is a row index. Rows are only ever appended, and a metamer is appended
after its parent, which is what lets the walks over the tree in
:mod:`openglcontext_trees.allocation` be single passes.
"""
from __future__ import annotations

import copy
from collections.abc import Mapping
from typing import Any

import numpy as np

__all__ = ['Columns', 'Skeleton', 'Buds', 'AXILLARY', 'TERMINAL']

#: Bud kinds: a bud beside a node, which may start a side branch, and the one
#: at the end of a shoot, which continues it.
AXILLARY, TERMINAL = 0, 1


class Columns:
    """Rows of named, typed columns that grow by appending.

    ``layout`` maps a column's name to ``(dtype, shape, default)``; ``shape``
    is what each row holds, ``()`` for a number and ``(3,)`` for a vector.
    ``columns['name']`` is the column's first :attr:`n` rows, a view, so a write
    through it changes the store.
    """

    def __init__(self, layout: Mapping[str, tuple[Any, tuple[int, ...], Any]],
                 capacity: int = 256) -> None:
        self._layout = dict(layout)
        self._capacity = max(1, int(capacity))
        self.n = 0
        self._data = {name: np.zeros((self._capacity,) + shape, dtype)
                      for name, (dtype, shape, _default) in self._layout.items()}

    def __getitem__(self, name: str) -> np.ndarray:
        return self._data[name][:self.n]

    def append(self, count: int, **values: Any) -> int:
        """Add ``count`` rows, from ``values`` and the defaults; the index of the first.

        A value is one row, repeated, or one for each of the ``count`` rows.
        """
        unknown = set(values) - set(self._layout)
        if unknown:
            raise KeyError('no column %s' % ', '.join(sorted(unknown)))
        start = self.n
        end = start + count
        if end > self._capacity:
            self._grow(end)
        for name, (_dtype, shape, default) in self._layout.items():
            target = self._data[name][start:end]
            if name not in values:
                target[...] = default
                continue
            given = np.asarray(values[name])
            if given.shape in (shape, (count,) + shape) or given.ndim == 0:
                target[...] = given
            else:
                raise ValueError('column %s: %d rows of %s given for %d rows'
                                 % (name, len(given), shape, count))
        self.n = end
        return start

    def select(self, rows: np.ndarray) -> None:
        """Keep only ``rows`` (indices, in the order wanted); the rest are dropped."""
        rows = np.asarray(rows)
        for name, array in self._data.items():
            kept = array[:self.n][rows]
            replaced = np.zeros((self._capacity,) + array.shape[1:], array.dtype)
            replaced[:len(kept)] = kept
            self._data[name] = replaced
        self.n = len(rows)

    def _grow(self, needed: int) -> None:
        capacity = self._capacity
        while capacity < needed:
            capacity *= 2
        for name, array in self._data.items():
            larger = np.zeros((capacity,) + array.shape[1:], array.dtype)
            larger[:self._capacity] = array
            self._data[name] = larger
        self._capacity = capacity


class Skeleton(Columns):
    """The metamers of every tree in a grove.

    ``parent`` is the metamer this one grows from (-1 for the base of a tree)
    and ``lateral`` says it is the first metamer of a side branch rather than a
    continuation. ``base`` and ``end`` are the ends of its internode,
    ``direction`` runs from one to the other and ``frame`` is a unit vector
    across it, carried along the branch so buds stay arranged round the stem as
    it bends. ``order`` counts branchings from the trunk, ``born`` is the season
    it grew in, ``phyllo`` counts metamers along its axis, and ``alive`` is
    false once the branch it was on has been shed. ``carried`` is the
    ``r ** n`` of branches shed from this metamer and since removed from the
    arrays, which keeps its radius what it was with them on. ``wander`` is the
    direction the branch's random bend was last drawn toward, carried along it so
    the bends are long curves. ``limb`` is the factor on the resource of every bud on the
    primary limb this metamer is part of: 1 where limbs do not differ.
    """

    def masked(self, alive: np.ndarray) -> Skeleton:
        """A copy of the skeleton, sharing its columns, with ``alive`` as its alive column."""
        mask = np.asarray(alive, bool)
        if mask.shape != (self.n,):
            raise ValueError('%d rows asked of a skeleton of %d' % (len(mask), self.n))
        view = copy.copy(self)
        view._data = dict(self._data)  # noqa: SLF001 a copy of this class, sharing its columns
        column = np.zeros_like(self._data['alive'])
        column[:self.n] = mask
        view._data['alive'] = column  # noqa: SLF001 a copy of this class, sharing its columns
        return view

    def __init__(self, capacity: int = 1024) -> None:
        super().__init__({
            'parent': (np.int32, (), -1),
            'tree': (np.int16, (), 0),
            'base': (np.float32, (3,), 0.0),
            'end': (np.float32, (3,), 0.0),
            'direction': (np.float32, (3,), 0.0),
            'frame': (np.float32, (3,), 0.0),
            'length': (np.float32, (), 0.0),
            'born': (np.int16, (), 0),
            'order': (np.int16, (), 0),
            'lateral': (np.bool_, (), False),
            'alive': (np.bool_, (), True),
            'phyllo': (np.int32, (), 0),
            'carried': (np.float64, (), 0.0),
            'wander': (np.float32, (3,), 0.0),
            'limb': (np.float32, (), 1.0),
        }, capacity)


class Buds(Columns):
    """The buds of every tree: where each sits, which way it points and how long it has waited.

    ``node`` is the metamer it is on, ``kind`` is :data:`AXILLARY` or
    :data:`TERMINAL`, ``direction`` is the way a shoot from it would start, and
    ``age`` counts the seasons it has waited without growing.
    """

    def __init__(self, capacity: int = 1024) -> None:
        super().__init__({
            'node': (np.int32, (), 0),
            'kind': (np.int8, (), AXILLARY),
            'direction': (np.float32, (3,), 0.0),
            'age': (np.int16, (), 0),
            'alive': (np.bool_, (), True),
        }, capacity)
