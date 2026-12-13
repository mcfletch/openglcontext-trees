"""The shadow a canopy casts on the ground, from where its leaves are.

The engine's shadow maps draw a leaf card as the whole of its quad, so a crown
of cut-out leaves would throw a nearly solid shadow. Leaves also let some light
through. :func:`canopy_shadow` works the shadow out as the light does: each
card's area is spread over the ground cell the sun carries it to, the cover in
a cell is turned into opacity by Beer-Lambert (``1 - exp(-k * cover)``), and the
picture is blurred for the penumbra. The result is a soft, translucent patch
that is lighter where the leaves are sparse and never black.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from openglcontext_trees.mesh import MeshArrays

__all__ = ['CanopyShadow', 'canopy_shadow', 'card_footprints']

#: The darkest the shadow gets, as an opacity of black over the ground.
MAXIMUM_OPACITY = 0.55
#: How strongly leaf cover extinguishes light: the opacity is ``1 - exp(-k * cover)``.
EXTINCTION = 0.7
#: The edge of the shadow is blurred over this many metres.
PENUMBRA = 0.25
#: The picture is at most this many cells along a side.
LARGEST = 512
#: And its cells are at least this many metres.
SMALLEST_CELL = 0.06


@dataclass(frozen=True)
class CanopyShadow:
    """A shadow picture: RGBA (black, with alpha as the shadow's opacity), its low corner on the
    ground (x, z) and its size (x, z), metres. Row 0 is the low-z edge."""

    image: np.ndarray
    minimum: tuple[float, float]
    size: tuple[float, float]


def card_footprints(cards: MeshArrays) -> tuple[np.ndarray, np.ndarray]:
    """The centre and the area of each quad in a mesh of cards, four vertices to a card."""
    quads = cards.positions.reshape(-1, 4, 3).astype(float)
    centres = quads.mean(axis=1)
    areas = 0.5 * np.linalg.norm(np.cross(quads[:, 2] - quads[:, 0], quads[:, 3] - quads[:, 1]), axis=1)
    return centres, areas


def _blur(values: np.ndarray, sigma: float) -> np.ndarray:
    """``values`` smoothed along both axes by a Gaussian of ``sigma`` cells."""
    if sigma < 0.3:
        return values
    reach = max(1, int(math.ceil(3.0 * sigma)))
    kernel = np.exp(-0.5 * (np.arange(-reach, reach + 1) / sigma) ** 2)
    kernel /= kernel.sum()
    for axis in (0, 1):
        padded = np.pad(values, [(reach, reach) if a == axis else (0, 0) for a in (0, 1)])
        values = np.sum([kernel[i] * np.take(padded, range(i, i + values.shape[axis]), axis=axis)
                         for i in range(len(kernel))], axis=0)
    return np.asarray(values)


def canopy_shadow(points: np.ndarray, areas: np.ndarray, sun: Sequence[float]) -> CanopyShadow | None:
    """The shadow of leaves at ``points`` (N, 3) with ``areas`` (N) square metres, on the plane ``y = 0``.

    ``sun`` is the direction the light travels. None when there are no leaves
    or the light does not travel downward.
    """
    direction = np.asarray(sun, float)
    points = np.asarray(points, float).reshape(-1, 3)
    if not len(points) or direction[1] >= -1e-6:
        return None
    reach = -points[:, 1] / direction[1]
    ground = np.stack([points[:, 0] + reach * direction[0], points[:, 2] + reach * direction[2]], axis=1)
    margin = 4.0 * PENUMBRA
    low = ground.min(axis=0) - margin
    high = ground.max(axis=0) + margin
    cell = max(SMALLEST_CELL, float((high - low).max()) / (LARGEST - 2))
    shape = tuple(int(math.ceil(side / cell)) + 1 for side in (high[1] - low[1], high[0] - low[0]))
    index = np.floor((ground - low) / cell).astype(int)
    cover = np.zeros(shape)
    np.add.at(cover, (index[:, 1], index[:, 0]), np.asarray(areas, float) / (cell * cell))
    cover = _blur(cover, PENUMBRA / cell)
    opacity = MAXIMUM_OPACITY * (1.0 - np.exp(-EXTINCTION * cover))
    image = np.zeros(shape + (4,), np.uint8)
    image[..., 3] = np.round(np.clip(opacity, 0.0, MAXIMUM_OPACITY) * 255).astype(np.uint8)
    return CanopyShadow(image, (float(low[0]), float(low[1])),
                        (shape[1] * cell, shape[0] * cell))
