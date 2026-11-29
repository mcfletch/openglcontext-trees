"""Branch radii from the pipe model.

A branch is as thick as the branches it carries: ``r_parent^n`` is the sum of
``r_child^n`` over its children, with every tip fixed at ``tip_radius``. At
``n = 2`` the cross-section is conserved at a branch; larger exponents give a
slimmer trunk. The radius is the one at the *end* of a node's metamer, so a
chain of single children keeps one radius and a branch point steps it up.

A branch also thickens each season whatever it carries, as a stem does: its
radius is at least ``tip_radius + rate * age ** AGE_EXPONENT``, ageing slowing
as it goes (the exponent is the tree's ``girth_age``). A twig of the model stands for many finer ones, so the pipe sum
alone gives a trunk thinner than a tree of that height has. The ageing is a
floor on each branch's own radius and is not carried up the tree, so the pipe
sums stay those of the tips.
"""
from __future__ import annotations

import numpy as np

__all__ = ['AGE_EXPONENT', 'radii', 'power_sums']

#: The power of age (in seasons) a branch's thickening follows: stems thicken ever more slowly.
AGE_EXPONENT = 0.7


def radii(parent: np.ndarray, tip_radius: float, exponent: float,
          carried: np.ndarray | None = None, age: np.ndarray | None = None,
          rate: float = 0.0, order: np.ndarray | None = None,
          limb_girth: float = 1.0, age_exponent: float = AGE_EXPONENT) -> np.ndarray:
    """The radius at the end of each node, for a structure in which parents come first.

    Every node counts, including ones shed from the tree: a branch that has
    fallen has still thickened the limb it grew from. ``carried`` is the
    ``r ** n`` of branches shed from each node and no longer in the arrays.
    ``age`` is each node's age in seasons and ``rate`` the thickening, metres
    per season to the power ``age_exponent`` (:data:`AGE_EXPONENT` unless given); without them a branch is as
    thick as the pipe model says and no more. With them it is the thicker of
    the two, which keeps a parent at least as thick as its children: it is both
    older and carries more. ``order`` is each node's order of branching, 0 for the
    trunk; a branch of order ``k`` takes ``limb_girth ** k`` of the thickening,
    so with ``limb_girth`` below 1 the trunk fattens as ever and its limbs and
    twigs stay slim.
    """
    pipe = power_sums(parent, tip_radius, exponent, carried) ** (1.0 / exponent)
    if age is None or rate <= 0.0:
        return np.asarray(pipe)
    years = np.maximum(np.asarray(age, float), 0.0)
    share = 1.0 if order is None else limb_girth ** np.asarray(order, float)
    return np.asarray(np.maximum(pipe, tip_radius + rate * share * years ** age_exponent))


def power_sums(parent: np.ndarray, tip_radius: float, exponent: float,
               carried: np.ndarray | None = None) -> np.ndarray:
    """``r ** n`` at the end of each node: what its branches carry, as :func:`radii` takes the root of."""
    up = np.asarray(parent)
    extra = np.zeros(len(up)) if carried is None else np.asarray(carried, float)
    own = extra.copy()
    children = np.bincount(up[up >= 0], minlength=len(up))
    own[(children == 0) & (extra == 0.0)] = tip_radius ** exponent
    sums = own.tolist()
    ups = up.tolist()
    for node in range(len(ups) - 1, -1, -1):
        above = ups[node]
        if above >= 0:
            sums[above] += sums[node]
    return np.asarray(sums)
