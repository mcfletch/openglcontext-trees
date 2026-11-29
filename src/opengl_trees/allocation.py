"""Sharing a growth resource down a branching structure, and summing light up it.

A structure here is an array of ``parent`` indices in which every node comes
after its parent and a root has parent -1, which is the order trees are grown
in. Both walks are then one pass over the nodes, and a node's descendants never
need to be found.
"""
from __future__ import annotations

import numpy as np

__all__ = ['borchert_honda', 'subtree_sums', 'resource_down', 'inherit']


def borchert_honda(v: np.ndarray, q_main: np.ndarray, q_lateral: np.ndarray,
                   apical_control: float | np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Split resource ``v`` between the main axis and the laterals at a branch point.

    The main axis receives ``v * lam * Q_m / (lam * Q_m + (1 - lam) * Q_l)``, with
    ``lam`` the apical control (one value, or one for each branch point), and the laterals the remainder. A branch point
    with no light on either side shares nothing.
    """
    v = np.asarray(v, float)
    weighted_main = apical_control * np.asarray(q_main, float)
    weighted_lateral = (1.0 - apical_control) * np.asarray(q_lateral, float)
    total = weighted_main + weighted_lateral
    share = np.divide(weighted_main, total, out=np.zeros_like(total), where=total > 0.0)
    main = v * share
    lateral = np.where(total > 0.0, v - main, 0.0)
    return main, lateral


def subtree_sums(parent: np.ndarray, own: np.ndarray) -> np.ndarray:
    """For each node, ``own`` summed over it and everything below it."""
    sums = np.asarray(own, float).tolist()
    up = np.asarray(parent).tolist()
    for node in range(len(up) - 1, -1, -1):
        above = up[node]
        if above >= 0:
            sums[above] += sums[node]
    return np.asarray(sums)


def resource_down(parent: np.ndarray, factor: np.ndarray, roots: dict[int, float]) -> np.ndarray:
    """The resource each node receives: ``roots`` where given, else its parent's times ``factor``."""
    up = np.asarray(parent).tolist()
    times = np.asarray(factor, float).tolist()
    received = [0.0] * len(up)
    for node, value in roots.items():
        received[node] = value
    for node in range(len(up)):
        above = up[node]
        if above >= 0:
            received[node] = received[above] * times[node]
    return np.asarray(received)


def inherit(parent: np.ndarray, flags: np.ndarray) -> np.ndarray:
    """``flags`` made true for every descendant of a node where it is true."""
    up = np.asarray(parent).tolist()
    marked = np.asarray(flags, bool).tolist()
    for node in range(len(up)):
        above = up[node]
        if above >= 0 and marked[above]:
            marked[node] = True
    return np.asarray(marked)
