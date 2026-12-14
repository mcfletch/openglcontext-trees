"""Levels of detail of a grown tree: the same tree in fewer triangles.

A leaf card is a cut-out, and decimating one removes the shape of the leaf without
removing the card, so the levels are made from the skeleton instead. A coarser
level drops the thinnest branches, draws what is left in fewer sides, and merges
the leaf cards into fewer, larger ones spread as the crown's leaves were.

:func:`lod_levels` returns the levels finest first, each with the share of the
window's height it is drawn from, which is what ``MSFT_screencoverage`` carries.
"""
from __future__ import annotations

import dataclasses
import math
from dataclasses import dataclass

import numpy as np

from openglcontext_trees.allocation import subtree_sums
from openglcontext_trees.build import GrownTree
from openglcontext_trees.mesh import MeshArrays, bark_mesh, tapered_ends

__all__ = ['LodLevel', 'lod_levels', 'level_within', 'merge_cards', 'DEFAULT_SHARES', 'DEFAULT_COVERAGE', 'DEFAULT_SIDES']

#: The share of level 0's triangles each level has.
DEFAULT_SHARES = (1.0, 0.3, 0.1)
#: The share of the window's height a tree covers from which each level is drawn: level 0 only
#: with the viewer next to the tree.
DEFAULT_COVERAGE = (0.6, 0.25, 0.1)
#: Sides of the tube each level draws its branches with; level 0 uses the tree's own.
DEFAULT_SIDES = (None, 5, 4)
#: The power of the number of cards merged that a merged card's width and height grow by: 1 keeps
#: their combined area and less allows for the overlap among them.
COVERAGE_KEPT = 0.9
#: The share of a budgeted level's triangles spent on wood: the leaves are what a forest's near trees are seen by.
WOOD_BUDGET = 0.3


@dataclass
class LodLevel:
    """One level of detail: its meshes, and when it is drawn."""

    bark: MeshArrays
    foliage: MeshArrays
    #: The share of level 0's triangles this level was made to have.
    share: float
    #: Sides of the tube each branch is drawn with.
    bark_sides: int
    #: The share of the window's height the tree covers from which this level is drawn.
    coverage: float

    @property
    def triangles(self) -> int:
        """Triangles in the bark and the foliage."""
        return self.bark.triangles + self.foliage.triangles


#: How many compass sectors each contribute their farthest metamer to a level's outline.
OUTLINE_SECTORS = 12


def _outline(tree: GrownTree, sectors: int = OUTLINE_SECTORS) -> np.ndarray:
    """The live metamers that reach farthest: the highest, and the widest in each of ``sectors`` compass sectors.

    A coarse level keeps them however thin they are, so its outline stays the tree's.
    """
    skeleton = tree.grove.skeleton
    alive = np.flatnonzero(skeleton['alive'] if tree.wood is None else tree.wood)
    ends = skeleton['end'][alive].astype(float)
    centre = np.median(ends[:, [0, 2]], axis=0)
    beside = ends[:, [0, 2]] - centre
    sector = (np.arctan2(beside[:, 1], beside[:, 0]) + np.pi) / (2.0 * np.pi) * sectors
    sector = np.minimum(sector.astype(int), sectors - 1)
    reach = np.hypot(beside[:, 0], beside[:, 1])
    picked = [int(alive[np.argmax(ends[:, 1])])]
    for index in range(sectors):
        mine = np.flatnonzero(sector == index)
        if mine.size:
            picked.append(int(alive[mine[np.argmax(reach[mine])]]))
    return np.asarray(picked)


def _kept_wood(tree: GrownTree, count: int, sectors: int = OUTLINE_SECTORS) -> np.ndarray:
    """The ``count`` thickest live metamers, the tree's outline and the wood that joins them to the root, as a mask."""
    skeleton = tree.grove.skeleton
    alive = skeleton['alive'] if tree.wood is None else tree.wood
    radii = np.where(alive, tree.radii, -1.0)
    order = np.argsort(-radii, kind='stable')
    kept = np.zeros(skeleton.n, bool)
    kept[order[:max(1, min(count, int(alive.sum())))]] = True
    kept[_outline(tree, sectors)] = True
    kept &= alive
    joined = np.asarray(subtree_sums(skeleton['parent'], kept.astype(float)) > 0.0)
    return np.asarray(joined & alive)


def merge_cards(foliage: MeshArrays, target: int) -> MeshArrays:
    """``foliage`` with its cards merged into about ``target`` larger ones, spread as the crown's are.

    Cards that fall in one cell of a grid are replaced by one at their mean position, leaning as their
    mean does, as large as their combined area asks for (less the overlap among them), in their mean
    colour. The grid is the coarsest whose cells number at least ``target``.
    """
    cards = foliage.triangles // 4
    if cards <= max(target, 1):
        return foliage
    corners = foliage.positions.reshape(cards, 4, 3).astype(float)
    centre = corners.mean(axis=1)
    width_vector = corners[:, 1] - corners[:, 0]
    height_vector = corners[:, 3] - corners[:, 0]
    low, high = centre.min(axis=0), centre.max(axis=0)
    span = np.maximum(high - low, 1e-6)

    def cells_for(size: float) -> np.ndarray:
        index = np.minimum(((centre - low) / size).astype(np.int64), 1 << 20)
        return np.asarray(index[:, 0] * (1 << 42) + index[:, 1] * (1 << 21) + index[:, 2])

    near, far = float(span.max()) / 4096.0, float(span.max())
    for _ in range(24):
        size = math.sqrt(near * far)
        if len(np.unique(cells_for(size))) > target:
            near = size
        else:
            far = size
    _, group, counts = np.unique(cells_for(near), return_inverse=True, return_counts=True)
    groups = len(counts)
    share = counts.astype(float)

    def mean_of(values: np.ndarray) -> np.ndarray:
        total = np.zeros((groups,) + values.shape[1:])
        np.add.at(total, group, values)
        return np.asarray(total / share.reshape((-1,) + (1,) * (values.ndim - 1)))

    def mean_vector(vectors: np.ndarray) -> np.ndarray:
        # The mean direction at the mean length: cards leaning different ways would cancel to nothing.
        direction = mean_of(vectors)
        direction /= np.maximum(np.linalg.norm(direction, axis=1, keepdims=True), 1e-9)
        return np.asarray(direction * mean_of(np.linalg.norm(vectors, axis=1))[:, None])

    first = np.zeros(groups, np.int64)
    first[group[::-1]] = np.arange(cards)[::-1]
    middle = mean_of(centre)
    tall = mean_vector(height_vector)
    anchor = np.sign(np.einsum('ij,ij->i', width_vector, width_vector[first][group]))
    wide = mean_vector(width_vector * np.where(anchor == 0, 1.0, anchor)[:, None])
    grow_by = share ** (0.5 * COVERAGE_KEPT)
    tall, wide = tall * grow_by[:, None], wide * grow_by[:, None]
    root = middle - 0.5 * tall
    merged = np.stack([root - 0.5 * wide, root + 0.5 * wide, root + tall + 0.5 * wide,
                       root + tall - 0.5 * wide], axis=1)
    normals = mean_of(foliage.normals.reshape(cards, 4, 3).mean(axis=1).astype(float))
    normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-9)
    painted = foliage.colors if foliage.colors is not None else np.ones((cards * 4, 4), np.float32)
    colours = mean_of(painted.reshape(cards, 4, 4)[:, 0].astype(float))
    texcoords = foliage.texcoords.reshape(cards, 4, 2)[first]
    base = np.arange(groups)[:, None] * 4
    return MeshArrays(
        positions=merged.reshape(-1, 3).astype(np.float32),
        normals=np.repeat(normals, 4, axis=0).astype(np.float32),
        texcoords=texcoords.reshape(-1, 2).astype(np.float32),
        colors=np.repeat(colours, 4, axis=0).astype(np.float32),
        indices=np.concatenate([base + np.array([0, 1, 2, 0, 2, 3]),
                                base + np.array([0, 2, 1, 0, 3, 2])], axis=1).reshape(-1).astype(np.uint32))


def _level(tree: GrownTree, share: float, sides: int, coverage: float,
           card_share: float | None = None, sectors: int = OUTLINE_SECTORS) -> LodLevel:
    parameters = tree.grove.parameters
    skeleton = tree.grove.skeleton
    live = int((skeleton['alive'] if tree.wood is None else tree.wood).sum())
    target = share * tree.bark.triangles / (2.0 * sides)
    wood = _kept_wood(tree, int(max(1, min(live, round(target)))), sectors)
    bark = bark_mesh(skeleton.masked(wood), tapered_ends(skeleton, tree.radii, parameters.tip_radius, wood), sides, parameters.bark_tile, parameters.twig_darkening,
                     parameters.trunk_flare)
    cards = share if card_share is None else card_share
    foliage = merge_cards(tree.foliage, int(round(cards * tree.foliage.triangles / 4)))
    return LodLevel(bark, foliage, share, sides, coverage)


def lod_levels(tree: GrownTree, shares: tuple[float, ...] = DEFAULT_SHARES,
               coverage: tuple[float, ...] = DEFAULT_COVERAGE,
               sides: tuple[int | None, ...] = DEFAULT_SIDES) -> list[LodLevel]:
    """The levels of ``tree``, finest first; level 0 is the tree as grown.

    ``shares`` are each level's share of level 0's triangles, ``coverage`` the share of the window's
    height from which it is drawn (the finest only with the viewer next to the tree) and ``sides`` the
    sides of its branches' tubes, None for the tree's own.
    """
    if not len(shares) == len(coverage) == len(sides):
        raise ValueError('%d shares, %d coverage figures and %d side counts' % (
            len(shares), len(coverage), len(sides)))
    parameters = tree.grove.parameters
    levels = [LodLevel(tree.bark, tree.foliage, shares[0], parameters.bark_sides, coverage[0])]
    for share, cover, count in zip(shares[1:], coverage[1:], sides[1:], strict=True):
        levels.append(_level(tree, share, count if count is not None else parameters.bark_sides, cover))
    return levels


def level_within(tree: GrownTree, triangles: int, sides: int = 5, outline_sectors: int = OUTLINE_SECTORS) -> LodLevel:
    """The level of ``tree`` with about ``triangles`` triangles, its branches drawn in ``sides`` sides.

    The budget is spent 30% on wood and 70% on leaf cards. The wood always includes the highest branch tip and the widest
    in each of ``outline_sectors`` compass sectors, with the branches that join them to the trunk, which sets a floor under
    the wood's triangles; a level of a few hundred triangles takes few sectors. A tree already within ``triangles`` is its own level. This is the level for a draw that cannot
    choose among levels, such as a forest's near trees, which are one mesh instanced hundreds of times.
    """
    total = tree.bark.triangles + tree.foliage.triangles
    parameters = tree.grove.parameters
    if total <= triangles:
        return LodLevel(tree.bark, tree.foliage, 1.0, parameters.bark_sides, 1.0)
    if not tree.foliage.triangles:
        return _level(tree, triangles / total, sides, 0.0, sectors=outline_sectors)
    wood = WOOD_BUDGET * triangles / max(tree.bark.triangles, 1)
    leaves = (1.0 - WOOD_BUDGET) * triangles / tree.foliage.triangles
    level = _level(tree, min(wood, 1.0), sides, 0.0, card_share=min(leaves, 1.0), sectors=outline_sectors)
    return dataclasses.replace(level, share=triangles / total)
