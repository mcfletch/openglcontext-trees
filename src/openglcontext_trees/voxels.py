"""The light grid buds measure their light in.

Space is divided into cubes. Every bud casts shadow on the cubes below it, in a
pyramid that widens by one cube a side for each cube down and weakens by a
factor ``decay`` each step; the shade in a cube is the sum over all buds, so the
inside of a crown darkens as it fills. A bud reads two things from the grid: how
much light reaches its own cube, and the direction of the least shaded cube
within a cone about the way it points.

The grid is arithmetic over NumPy arrays and holds no GL. The pyramids are laid
down as one box filter per level of depth over the whole grid, so the cost of an
update is the size of the grid and not the number of buds.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any

import numpy as np

__all__ = ['LightGrid']

#: Light with nothing above.
FULL_LIGHT = 1.0
#: Shade assigned to a cube under the ground: a bud never looks down into it.
GROUND_SHADE = 1.0e6
#: Buds are looked up in groups of this many, to bound the size of the arrays.
CHUNK = 2048


def _box_sums(counts: np.ndarray, reach: int, table: np.ndarray, first_row: int) -> np.ndarray:
    """The sum of ``counts`` over the square of ``reach`` cells either side of each (x, z), at each height from ``first_row``.

    ``table`` is the summed-area table of ``counts`` over x and z, one longer
    in each, which makes a square's sum four lookups however wide it is.
    """
    width, depth = counts.shape[0], counts.shape[2]
    x_high = np.minimum(np.arange(width) + reach + 1, width)
    x_low = np.maximum(np.arange(width) - reach, 0)
    z_high = np.minimum(np.arange(depth) + reach + 1, depth)
    z_low = np.maximum(np.arange(depth) - reach, 0)
    rows = table[:, first_row:, :]
    high, low = rows.take(x_high, axis=0), rows.take(x_low, axis=0)
    return np.asarray(high.take(z_high, axis=2) - high.take(z_low, axis=2)
                      - low.take(z_high, axis=2) + low.take(z_low, axis=2))


class LightGrid:
    """Shade in cubes of side ``voxel``, from ``minimum`` to ``maximum`` (x, y, z; y is up)."""

    def __init__(self, minimum: Sequence[float], maximum: Sequence[float], voxel: float, *,
                 depth: int = 8, decay: float = 1.5, strength: float = 0.3) -> None:
        if voxel <= 0 or depth < 0 or decay <= 1.0 or strength <= 0:
            raise ValueError('voxel and strength must be positive, depth not negative, decay above 1')
        self.origin = np.asarray(minimum, float)
        self.voxel = float(voxel)
        extent = np.asarray(maximum, float) - self.origin
        self.shape = tuple(int(max(1, math.ceil(side / voxel - 1e-9))) for side in extent)
        self.depth = int(depth)
        self.decay = float(decay)
        self.strength = float(strength)
        self.shade = np.zeros(self.shape, np.float32)

    # -- where things are -------------------------------------------------
    def cell(self, points: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """``(cells, inside)``: the integer cell of each point and whether it is in the grid."""
        cells = np.floor((np.asarray(points, float) - self.origin) / self.voxel).astype(np.int64)
        inside = np.all((cells >= 0) & (cells < np.asarray(self.shape)), axis=1)
        return cells, inside

    # -- shade ------------------------------------------------------------
    def update(self, casters: np.ndarray) -> None:
        """Replace the shade with what ``casters`` (N, 3 points) cast.

        Only the block of the grid the casters and their shadows can reach is
        worked on, so a small tree in a large grid costs what the tree costs.
        """
        cells, inside = self.cell(np.asarray(casters, float).reshape(-1, 3))
        self.shade = np.zeros(self.shape, np.float32)
        if not inside.any():
            return
        cells = cells[inside]
        reach = self.depth
        low = np.maximum(cells.min(axis=0) - [reach, reach, reach], 0)
        high = np.minimum(cells.max(axis=0) + [reach + 1, 1, reach + 1], self.shape)
        block = tuple(int(side) for side in high - low)
        flat = np.ravel_multi_index(tuple((cells - low).T), block)
        counts = np.bincount(flat, minlength=int(np.prod(block))).astype(np.float32).reshape(block)
        table = np.zeros((block[0] + 1, block[1], block[2] + 1), np.float32)
        table[1:, :, 1:] = counts.cumsum(axis=0).cumsum(axis=2)
        shade = np.zeros(block, np.float32)
        for level in range(min(reach, block[1] - 1) + 1):
            spread = _box_sums(counts, level, table, level)
            shade[:, :block[1] - level, :] += self.strength * self.decay ** -level * spread
        self.shade[low[0]:high[0], low[1]:high[1], low[2]:high[2]] = shade

    def light(self, points: np.ndarray) -> np.ndarray:
        """The light at each point, 0 to 1, taking each point to be a bud whose own node shades it.

        A point outside the grid sees the open sky, or no light at all below the
        ground.
        """
        points = np.asarray(points, float).reshape(-1, 3)
        cells, inside = self.cell(points)
        result = np.full(len(points), FULL_LIGHT, np.float32)
        if inside.any():
            shade = self.shade[tuple(cells[inside].T)]
            result[inside] = np.clip(FULL_LIGHT + self.strength - shade, 0.0, FULL_LIGHT)
        result[points[:, 1] < self.origin[1]] = 0.0
        return result

    # -- where the light is -----------------------------------------------
    def _neighbourhood(self, radius: int) -> tuple[np.ndarray, np.ndarray]:
        """Every cell offset within ``radius`` (Chebyshev) bar the origin, and its unit direction."""
        span = np.arange(-radius, radius + 1)
        offsets = np.array(np.meshgrid(span, span, span, indexing='ij')).reshape(3, -1).T
        offsets = offsets[np.any(offsets != 0, axis=1)]
        return offsets, offsets / np.linalg.norm(offsets, axis=1, keepdims=True)

    def best_direction(self, points: np.ndarray, directions: np.ndarray, angle: float,
                       radius: int) -> np.ndarray:
        """The unit direction from each point to the least shaded cube in its perception cone.

        The cone is ``angle`` degrees wide about ``directions`` and reaches
        ``radius`` cubes. A point with nothing better than the way it already
        points, or with no cube in its cone, keeps its direction.
        """
        points = np.asarray(points, float).reshape(-1, 3)
        directions = np.asarray(directions, float).reshape(-1, 3)
        offsets, units = self._neighbourhood(int(radius))
        cosine = math.cos(math.radians(angle) / 2.0)
        chosen = directions.copy()
        shape = np.asarray(self.shape)
        for start in range(0, len(points), CHUNK):
            block = slice(start, start + CHUNK)
            cells, _inside = self.cell(points[block])
            heading = directions[block]
            alignment = heading @ units.T
            wanted = alignment >= cosine - 1e-9
            target = cells[:, None, :] + offsets[None, :, :]
            within = np.all((target >= 0) & (target < shape), axis=2)
            shade = np.zeros(wanted.shape, np.float32)
            if within.any():
                shade[within] = self.shade[tuple(target[within].T)]
            shade[target[:, :, 1] < 0] = GROUND_SHADE
            score = np.where(wanted, shade - 1e-3 * alignment, np.inf)
            best = np.argmin(score, axis=1)
            usable = np.isfinite(score[np.arange(len(best)), best])
            picked = units[best]
            # An open cone is not a reason to turn: the nearest to the heading wins.
            chosen[block][usable] = picked[usable]
        return self._unit(chosen, directions)

    @staticmethod
    def _unit(chosen: np.ndarray, fallback: np.ndarray) -> np.ndarray:
        length = np.linalg.norm(chosen, axis=1, keepdims=True)
        out: Any = np.where(length > 1e-12, chosen / np.maximum(length, 1e-12), fallback)
        return np.asarray(out)
