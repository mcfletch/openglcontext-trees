"""Things to judge a tree's size against: a person and a ruler.

Both are small meshes of flat-shaded boxes and prisms, in metres with the
ground at ``y = 0``. The person is a silhouette of 1.8 m extruded a few
centimetres, in two crossed planes so it reads from the front and the side; the
ruler is a post in bands of one metre, in two colours, with a tick across it
at every metre and longer ones at five and ten.
"""
from __future__ import annotations

import math

import numpy as np

from openglcontext_trees.mesh import MeshArrays

__all__ = ['HUMAN_HEIGHT', 'human_mesh', 'ruler_meshes', 'merge']

#: The height of the person drawn at scale 1, metres.
HUMAN_HEIGHT = 1.8

_Polygon = list[tuple[float, float]]


def merge(parts: list[MeshArrays]) -> MeshArrays:
    """The meshes joined into one."""
    parts = [part for part in parts if len(part.positions)]
    if not parts:
        return MeshArrays()
    offsets = np.cumsum([0] + [len(part.positions) for part in parts[:-1]])
    return MeshArrays(
        positions=np.concatenate([p.positions for p in parts]),
        normals=np.concatenate([p.normals for p in parts]),
        texcoords=np.concatenate([p.texcoords for p in parts]),
        indices=np.concatenate([p.indices + np.uint32(o) for p, o in zip(parts, offsets, strict=True)]))


def _prism(outline: _Polygon, thickness: float) -> MeshArrays:
    """A convex outline in x and y, extruded ``thickness`` in z, flat shaded."""
    half = thickness / 2.0
    ring = np.array(outline, float)
    area = float(np.sum(ring[:, 0] * np.roll(ring[:, 1], -1) - np.roll(ring[:, 0], -1) * ring[:, 1]))
    if area < 0.0:
        ring = ring[::-1]
    count = len(ring)
    positions: list[np.ndarray] = []
    normals: list[np.ndarray] = []
    indices: list[int] = []

    def add(points: list[np.ndarray], normal: tuple[float, float, float], order: list[int]) -> None:
        base = len(positions)
        positions.extend(points)
        normals.extend([np.array(normal)] * len(points))
        indices.extend(base + i for i in order)

    front = [np.array([x, y, half]) for x, y in ring]
    back = [np.array([x, y, -half]) for x, y in ring]
    fan = [i for k in range(1, count - 1) for i in (0, k, k + 1)]
    add(front, (0.0, 0.0, 1.0), fan)
    add(back, (0.0, 0.0, -1.0), [i for k in range(1, count - 1) for i in (0, k + 1, k)])
    for k in range(count):
        p, q = ring[k], ring[(k + 1) % count]
        edge = q - p
        outward = np.array([edge[1], -edge[0], 0.0])
        outward /= np.linalg.norm(outward)
        a, b = np.array([p[0], p[1], half]), np.array([q[0], q[1], half])
        c, d = np.array([q[0], q[1], -half]), np.array([p[0], p[1], -half])
        add([a, b, c, d], (outward[0], outward[1], 0.0), [0, 3, 2, 0, 2, 1])
    count_vertices = len(positions)
    return MeshArrays(
        positions=np.array(positions, np.float32), normals=np.array(normals, np.float32),
        texcoords=np.zeros((count_vertices, 2), np.float32), indices=np.array(indices, np.uint32))


def _circle(centre: tuple[float, float], radius: float, sides: int = 20) -> _Polygon:
    return [(centre[0] + radius * math.cos(2.0 * math.pi * k / sides),
             centre[1] + radius * math.sin(2.0 * math.pi * k / sides)) for k in range(sides)]


def _silhouette() -> list[_Polygon]:
    """The convex pieces of a standing person 1.8 m tall, centred on x = 0."""
    arm = [(-0.27, 1.48), (-0.20, 1.45), (-0.25, 0.78), (-0.32, 0.80)]
    leg = [(-0.17, 0.95), (-0.02, 0.95), (-0.04, 0.0), (-0.16, 0.0)]

    def mirrored(piece: _Polygon) -> _Polygon:
        return [(-x, y) for x, y in reversed(piece)]

    return [
        _circle((0.0, 1.69), 0.11),
        [(-0.045, 1.50), (0.045, 1.50), (0.045, 1.60), (-0.045, 1.60)],
        [(-0.23, 1.50), (0.23, 1.50), (0.17, 0.92), (-0.17, 0.92)],
        arm, mirrored(arm), leg, mirrored(leg),
    ]


def human_mesh(height: float = HUMAN_HEIGHT, thickness: float = 0.05, crossed: bool = True) -> MeshArrays:
    """A silhouette of a person ``height`` metres tall, its feet at the origin, facing +z.

    ``crossed`` adds a second silhouette turned a quarter round about the
    vertical, so the figure shows in an elevation looking along either axis.
    """
    scale = height / HUMAN_HEIGHT
    pieces = [_prism([(x * scale, y * scale) for x, y in piece], thickness) for piece in _silhouette()]
    front = merge(pieces)
    if not crossed:
        return front
    turned = MeshArrays(
        positions=front.positions[:, [2, 1, 0]] * np.array([1.0, 1.0, -1.0], np.float32),
        normals=front.normals[:, [2, 1, 0]] * np.array([1.0, 1.0, -1.0], np.float32),
        texcoords=front.texcoords, indices=front.indices)
    return merge([front, turned])


_CORNERS = np.array([(x, y, z) for z in (0, 1) for y in (0, 1) for x in (0, 1)], float)
#: Each face of a box: the corner indices counter-clockwise from outside, and the outward normal.
_FACES = [
    ((4, 5, 7, 6), (0, 0, 1)), ((1, 0, 2, 3), (0, 0, -1)), ((0, 4, 6, 2), (-1, 0, 0)),
    ((5, 1, 3, 7), (1, 0, 0)), ((2, 6, 7, 3), (0, 1, 0)), ((0, 1, 5, 4), (0, -1, 0)),
]


def _box(low: tuple[float, float, float], high: tuple[float, float, float]) -> MeshArrays:
    low_a, high_a = np.array(low), np.array(high)
    positions: list[np.ndarray] = []
    normals: list[tuple[int, int, int]] = []
    indices: list[int] = []
    for corners, normal in _FACES:
        base = len(positions)
        positions.extend(low_a + _CORNERS[i] * (high_a - low_a) for i in corners)
        normals.extend([normal] * 4)
        indices.extend(base + i for i in (0, 1, 2, 0, 2, 3))
    return MeshArrays(
        positions=np.array(positions, np.float32), normals=np.array(normals, np.float32),
        texcoords=np.zeros((len(positions), 2), np.float32), indices=np.array(indices, np.uint32))


def ruler_meshes(height: float, thickness: float = 0.08) -> tuple[MeshArrays, MeshArrays, MeshArrays]:
    """A ruler ``height`` metres tall at the origin: its two band colours, and its ticks.

    The post stands on the ground; bands of one metre alternate between the
    first mesh and the second, from the ground up. A tick crosses the post at
    each metre in both horizontal directions: 0.4 m long, 0.7 m at multiples of
    five and 1.0 m at multiples of ten.
    """
    if not height > 0.0:
        raise ValueError('a ruler needs a height above zero, not %r' % (height,))
    half = thickness / 2.0
    bands: tuple[list[MeshArrays], list[MeshArrays]] = ([], [])
    for index in range(math.ceil(height)):
        low, high = float(index), min(float(index + 1), height)
        bands[index % 2].append(_box((-half, low, -half), (half, high, half)))
    ticks: list[MeshArrays] = []
    for metre in range(int(math.floor(height)) + 1):
        reach = 1.0 if metre and metre % 10 == 0 else 0.7 if metre and metre % 5 == 0 else 0.4
        bar = 0.025
        ticks.append(_box((-reach, metre - bar, -bar), (reach, metre + bar, bar)))
        ticks.append(_box((-bar, metre - bar, -reach), (bar, metre + bar, reach)))
    return merge(bands[0]), merge(bands[1]), merge(ticks)
