"""Triangle meshes for a grown tree.

:class:`MeshArrays` is the arrays a glTF primitive and the engine's
``PBRMesh`` take. :func:`bark_mesh` sweeps a tube along every live branch.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from openglcontext_trees.skeleton import Skeleton

__all__ = ['MeshArrays', 'bark_mesh', 'tapered_ends', 'ROOT_FLARE', 'TWIG_RADIUS', 'WOOD_RADIUS', 'TWIG_COLOUR']

#: The ring at the foot of a trunk is this many times its radius, so a trunk meets the ground
#: widening rather than going in like a post.
ROOT_FLARE = 1.3
#: A branch this thin, metres of radius, or thinner takes the full twig darkening.
TWIG_RADIUS = 0.012
#: A branch this thick or thicker keeps its bark texture untinted.
WOOD_RADIUS = 0.05
#: The colour thin branches are shaded toward: dark brown.
TWIG_COLOUR = (0.30, 0.22, 0.18)


@dataclass
class MeshArrays:
    """One mesh: positions and normals (N, 3), texture coordinates (N, 2), optional
    tangents (N, 4), optional vertex ``colors`` (N, 4, RGBA) and triangle ``indices`` (3 per triangle)."""

    positions: np.ndarray = field(default_factory=lambda: np.zeros((0, 3), np.float32))
    normals: np.ndarray = field(default_factory=lambda: np.zeros((0, 3), np.float32))
    texcoords: np.ndarray = field(default_factory=lambda: np.zeros((0, 2), np.float32))
    tangents: np.ndarray | None = None
    colors: np.ndarray | None = None
    indices: np.ndarray = field(default_factory=lambda: np.zeros(0, np.uint32))

    @property
    def triangles(self) -> int:
        """How many triangles the mesh has."""
        return len(self.indices) // 3


def _arc_lengths(parent: np.ndarray, length: np.ndarray) -> np.ndarray:
    """Distance along the branches from the base of the tree to the end of each metamer."""
    up = parent.tolist()
    along = length.astype(float).tolist()
    for node in range(len(up)):
        if up[node] >= 0:
            along[node] += along[up[node]]
    return np.asarray(along)


#: A branch end thicker than this many tip radii is tapered where nothing is drawn beyond it.
BLUNT_END = 4.0
#: The share of its radius such an end is drawn with.
END_TAPER = 0.3


def tapered_ends(skeleton: Skeleton, radii: np.ndarray, tip_radius: float, wood: np.ndarray | None = None) -> np.ndarray:
    """``radii`` with each thick branch end that has nothing drawn beyond it narrowed, so it does not end in a flat cut.

    ``wood`` is the mask of metamers that are drawn (the live ones by default). A drawn metamer thicker than
    :data:`BLUNT_END` tip radii with no drawn child, as the trunk is where its leader has gone, ends at
    :data:`END_TAPER` of its radius.
    """
    drawn = skeleton['alive'] if wood is None else np.asarray(wood, bool)
    parent = skeleton['parent']
    children = np.bincount(parent[drawn & (parent >= 0)], minlength=skeleton.n)
    blunt = drawn & (children == 0) & (radii > BLUNT_END * tip_radius)
    return np.asarray(np.where(blunt, np.maximum(radii * END_TAPER, tip_radius), radii))


def bark_mesh(skeleton: Skeleton, radii: np.ndarray, sides: int, tile: float,
              twig_darkening: float = 0.0, flare: float = 0.0) -> MeshArrays:
    """A tube of ``sides`` sides along each live metamer, its radius the one in ``radii``.

    A metamer's tube runs from the ring at the end of its parent, where it
    continues one, or from a ring of its own at its base, where it starts a side
    branch or a tree. So a branch is one tube from end to end with a ring at each
    node, and the rings of a metamer's tube are those its neighbours share. The
    texture runs ``tile`` metres of branch to one repeat, along the branch and
    (in whole repeats, so it closes) round it. With ``twig_darkening`` above
    zero, branches thinner than :data:`TWIG_RADIUS` take vertex colours that
    shade them toward :data:`TWIG_COLOUR` by that share, the thinnest most, and
    wood thicker than :data:`WOOD_RADIUS` keeps the texture as it is. With ``flare`` above zero the
    trunk swells toward the ground: its radius is multiplied by ``1 + flare * exp(-height / (2 r))``.
    """
    parent = skeleton['parent']
    alive = np.flatnonzero(skeleton['alive'])
    if not alive.size:
        return MeshArrays()
    arc = _arc_lengths(parent, skeleton['length'])
    ring_of_end = np.full(skeleton.n, -1)
    ring_of_end[alive] = np.arange(len(alive))
    own_base = (skeleton['lateral'][alive] | (parent[alive] < 0))
    owners = alive[own_base]
    base_ring = np.where(own_base, 0, ring_of_end[np.maximum(parent[alive], 0)])
    base_ring[own_base] = len(alive) + np.arange(len(owners))

    nodes = np.concatenate([alive, owners])
    centre = np.concatenate([skeleton['end'][alive], skeleton['base'][owners]]).astype(float)
    radius = radii[nodes].copy()
    radius[len(alive):] *= np.where(parent[owners] < 0, ROOT_FLARE, 1.0)
    if flare > 0.0:
        trunk = skeleton['order'][nodes] == 0
        radius = np.where(trunk, radius * (1.0 + flare * np.exp(-centre[:, 1] / (2.0 * radius))), radius)
    direction = skeleton['direction'][nodes].astype(float)
    across = skeleton['frame'][nodes].astype(float)
    around = np.cross(direction, across)
    distance = np.concatenate([arc[alive], arc[owners] - skeleton['length'][owners]])
    repeats = np.maximum(1, np.round(2.0 * math.pi * radius / tile))

    around_count = sides + 1
    angle = np.linspace(0.0, 2.0 * math.pi, around_count)
    cos, sin = np.cos(angle)[None, :, None], np.sin(angle)[None, :, None]
    outward = cos * across[:, None, :] + sin * around[:, None, :]
    positions = centre[:, None, :] + radius[:, None, None] * outward
    tangents = -sin * across[:, None, :] + cos * around[:, None, :]
    texcoords = np.stack([
        np.broadcast_to((np.linspace(0.0, 1.0, around_count))[None, :] * repeats[:, None],
                        (len(nodes), around_count)),
        np.broadcast_to((-distance / tile)[:, None], (len(nodes), around_count))], axis=-1)

    bottom = base_ring[:, None] * around_count + np.arange(sides)[None, :]
    top = ring_of_end[alive][:, None] * around_count + np.arange(sides)[None, :]
    first = np.stack([bottom, bottom + 1, top + 1], axis=-1)
    second = np.stack([bottom, top + 1, top], axis=-1)
    indices = np.concatenate([first, second], axis=1).reshape(-1)

    count = len(nodes) * around_count
    handedness = np.ones((count, 1))
    colors = None
    if twig_darkening > 0.0:
        thin = np.clip((WOOD_RADIUS - radius) / (WOOD_RADIUS - TWIG_RADIUS), 0.0, 1.0)
        share = twig_darkening * thin * thin * (3.0 - 2.0 * thin)
        tint = 1.0 + (np.asarray(TWIG_COLOUR) - 1.0) * share[:, None]
        colors = np.ones((count, 4), np.float32)
        colors[:, :3] = np.repeat(tint, around_count, axis=0)
    return MeshArrays(
        positions=positions.reshape(count, 3).astype(np.float32),
        normals=outward.reshape(count, 3).astype(np.float32),
        texcoords=texcoords.reshape(count, 2).astype(np.float32),
        tangents=np.concatenate([tangents.reshape(count, 3), handedness], axis=1).astype(np.float32),
        colors=colors, indices=indices.astype(np.uint32))
