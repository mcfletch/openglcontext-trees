"""How much open sky each twig of a crown sees through the leaves round it.

A crown's leaves are carried where the light reaches them: on the outside of the
crown, and along the walls of the gaps between its limbs. :func:`sky_exposure`
puts the twigs' leaf area in a grid of cubes and, from each twig, follows rays
up and out through the grid, attenuating by Beer-Lambert (``exp(-tau)``, ``tau``
the leaf area met divided by the area of a cube's face, times
:data:`PROJECTION`). A twig's exposure is the mean transmission over the rays.
"""
from __future__ import annotations

import math

import numpy as np

__all__ = ['clump_pattern', 'sky_exposure']

#: The share of a leaf's area that faces a ray, for leaves turned every way.
PROJECTION = 0.5
#: Rays per twig, spread evenly over the sky above the horizon.
RAYS = 24
#: The lowest a ray rises, degrees above the horizon; negative is below it, for the light from the open sides of a crown.
LOWEST_RAY = -20.0
#: The grid is at most this many cells.
MAXIMUM_CELLS = 4_000_000


def _sky() -> np.ndarray:
    """``RAYS`` unit vectors, evenly spread over the sky from :data:`LOWEST_RAY` degrees above the horizon (y is up)."""
    low = math.sin(math.radians(LOWEST_RAY))
    golden = math.pi * (3.0 - math.sqrt(5.0))
    height = low + (1.0 - low) * (np.arange(RAYS) + 0.5) / RAYS
    turn = golden * np.arange(RAYS)
    flat = np.sqrt(1.0 - height ** 2)
    return np.stack([flat * np.cos(turn), height, flat * np.sin(turn)], axis=1)


def sky_exposure(points: np.ndarray, areas: np.ndarray | float, *, reach: float, cell: float) -> np.ndarray:
    """The share of the sky, 0 to 1, each of ``points`` sees through the leaf area of all of them.

    ``areas`` is the leaf area at each point, square metres. Rays are followed ``reach`` metres in
    cubes of ``cell`` metres, not counting the cube a point is in.
    """
    points = np.asarray(points, float).reshape(-1, 3)
    if not len(points):
        return np.zeros(0)
    area = np.broadcast_to(np.asarray(areas, float), (len(points),))
    low = points.min(axis=0) - reach
    high = points.max(axis=0) + reach
    cell = max(cell, float(np.cbrt(np.prod(high - low) / MAXIMUM_CELLS)) * 1.05)
    shape = np.maximum(np.ceil((high - low) / cell).astype(np.int64), 1)
    cells = np.floor((points - low) / cell).astype(np.int64)
    strides = np.array([shape[1] * shape[2], shape[2], 1])
    own = cells @ strides
    depth = np.bincount(cells @ strides, weights=area, minlength=int(shape.prod()))
    depth = depth * (PROJECTION / cell ** 2)
    steps = max(1, int(math.ceil(reach / cell)))
    sky = _sky()
    thickness = np.zeros((len(points), RAYS))
    for step in range(1, steps + 1):
        along = points[:, None, :] + sky[None, :, :] * (step * cell)
        where = np.floor((along - low) / cell).astype(np.int64)
        inside = np.all((where >= 0) & (where < shape), axis=2)
        index = np.where(inside, where @ strides, 0)
        thickness += np.where(inside & (index != own[:, None]), depth[index], 0.0)
    return np.asarray(np.exp(-thickness).mean(axis=1))


def clump_pattern(points: np.ndarray, size: float, gaps: float, seed: int = 0,
                  eligible: np.ndarray | None = None) -> np.ndarray:
    """A 0 to 1 weight at each of ``points``: 1 inside pads of foliage about ``size`` metres across, 0 between them.

    Pads are spheres set on the outermost points first, each at least ``0.7 * size * (1 + gaps)`` from
    the pads already set, so the crown is a set of lobes with open space between them. A pad
    is full through its inner half and fades to nothing at its edge. Only the ``eligible`` points
    (all of them by default) are where a pad may be centred; any point within a pad has its weight.
    """
    points = np.asarray(points, float).reshape(-1, 3)
    weight = np.zeros(len(points))
    if not len(points) or size <= 0.0:
        return weight
    rng = np.random.default_rng(seed)
    middle = (points.max(axis=0) + points.min(axis=0)) / 2.0
    half = np.maximum((points.max(axis=0) - points.min(axis=0)) / 2.0, 1e-6)
    outward = np.linalg.norm((points - middle) / half, axis=1) + rng.uniform(0.0, 0.15, len(points))
    order = np.argsort(-outward)
    if eligible is not None:
        order = order[eligible[order]]
    spacing = 0.7 * size * (1.0 + gaps)
    free = np.ones(len(points), bool)
    for candidate in order:
        if not free[candidate]:
            continue
        centre = points[candidate]
        away = np.linalg.norm(points - centre, axis=1)
        free &= away >= spacing
        radius = 0.55 * size * rng.uniform(0.8, 1.2)
        inside = np.clip(2.0 * (1.0 - away / radius), 0.0, 1.0)
        weight = np.maximum(weight, inside * inside * (3.0 - 2.0 * inside))
    return weight
