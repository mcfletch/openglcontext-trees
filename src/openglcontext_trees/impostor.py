"""An octahedral impostor of a tree: one picture of it from each of a grid of directions.

Beyond the coarsest mesh a tree is a picture. The pictures are laid out as the engine's shader
reads them back (:mod:`OpenGLContext.scenegraph.octahedral`): the directions the hemisphere above
the ground is seen from are folded onto a square, a ``views`` by ``views`` grid of it, and a card
facing the viewer shows the tile for the direction it is seen from.

The card hangs off the tree's origin, offset up the screen by ``rise`` metres, so each tile is
taken with the camera aimed at the point ``rise`` metres up the picture from the origin, and the
card is as wide as the farthest the tree reaches from that point in any of the views. The rise
is the one that makes the card smallest.

The views are drawn by an offscreen engine context, a few times larger than a tile and averaged
down: at the size of a tile a leaf is a pixel, and the texture filter that shrinks a leaf card
removes its alpha. The alpha of a tile is the share of its samples that the tree covers, read from
the depth buffer, and the colour is the average over the covered ones.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from OpenGL.GL import GL_DEPTH_COMPONENT, GL_FLOAT, GL_RGB, GL_UNSIGNED_BYTE, glReadPixels
from OpenGLContext.context import Context
from OpenGLContext.contextdefinition import ContextDefinition
from OpenGLContext.scenegraph import octahedral
from OpenGLContext.scenegraph.basenodes import (
    Background,
    DirectionalLight,
    Shape,
    Transform,
    sceneGraph,
)
from OpenGLContext.viewer import framing

from openglcontext_trees.build import GrownTree
from openglcontext_trees.drawables import tree_meshes
from openglcontext_trees.mesh import MeshArrays

__all__ = ['Impostor', 'ImpostorError', 'bake_impostor', 'bake_card', 'bleed_picture', 'impostor_card', 'view_frames',
           'DEFAULT_VIEWS', 'DEFAULT_TILE', 'DEFAULT_SUPERSAMPLE']

#: Views along each side of the atlas.
DEFAULT_VIEWS = 8
#: Pixels along each side of a view.
DEFAULT_TILE = 64
#: Pixels along the longer side of a single card's picture.
DEFAULT_CARD = 256
#: How far above the horizon a single card's picture is taken from, radians.
CARD_ELEVATION = math.radians(8.0)
#: How many times larger than a tile a view is drawn before it is averaged down.
DEFAULT_SUPERSAMPLE = 8
#: The room left round the tree in a tile, as a share of its extent.
MARGIN = 1.04
#: The vertical field of view of a bake's camera, radians; narrow and far away, so it is nearly orthographic
#: and the perspective of one distance is not in a picture shown at every distance.
FIELD_OF_VIEW = math.radians(3.0)
#: How far a bake's depth range reaches either side of the tree, in tree radii.
DEPTH_MARGIN = 1.2
#: Depth at or above this is the background.
BACKGROUND_DEPTH = 0.9999
#: Dilation steps that carry the edge colour into the transparent texels, so a filter never mixes the
#: background in.
BLEED_STEPS = 3
#: The direction the light of each view comes from, as shares of the toward-the-viewer and up directions.
LIGHT_FROM_VIEWER = 0.6
LIGHT_FROM_ABOVE = 0.8


class ImpostorError(RuntimeError):
    """No offscreen context could be made to draw the views."""


@dataclass
class Impostor:
    """The atlas, and what the card that shows it needs."""

    #: ``(size, size, 4)`` RGBA bytes, the top row first.
    atlas: np.ndarray
    views: int
    hemi: bool
    #: Half the card's width, metres.
    radius: float
    #: How far up the picture from the tree's origin the card's middle is, metres.
    rise: float


def view_frames(directions: np.ndarray, rise: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """For each direction (toward the viewer) the camera's right and up vectors and the point aimed at."""
    directions = np.asarray(directions, float)
    right = np.cross([0.0, 1.0, 0.0], directions)
    short = np.linalg.norm(right, axis=1) < 1e-6
    right[short] = np.array([1.0, 0.0, 0.0])
    right /= np.linalg.norm(right, axis=1, keepdims=True)
    up = np.cross(directions, right)
    return right, up, up * rise


def _card_radius(points: np.ndarray, directions: np.ndarray, rise: float) -> float:
    right, up, aim = view_frames(directions, rise)
    worst = 0.0
    for index in range(len(directions)):
        relative = points - aim[index]
        worst = max(worst, float(np.abs(relative @ right[index]).max()), float(np.abs(relative @ up[index]).max()))
    return worst * MARGIN


#: How many points of the tree are measured to fit the card, and how many rises are tried.
FIT_POINTS = 20000
FIT_RISES = 24


def _fit_card(points: np.ndarray, directions: np.ndarray, top: float) -> tuple[float, float]:
    """The ``(radius, rise)`` of the smallest card, the rise tried from the origin to the middle of the tree.

    The shader moves a card up its picture and not up the world, so in a view from above the same rise
    moves it sideways; the best rise is a compromise between the views from the side and the top.
    """
    if len(points) > FIT_POINTS:
        points = points[np.random.default_rng(0).choice(len(points), FIT_POINTS, replace=False)]
    tried = [(_card_radius(points, directions, rise), rise) for rise in np.linspace(0.0, top / 2.0, FIT_RISES)]
    radius, rise = min(tried)
    return radius, float(rise)


def _bleed(colour: np.ndarray, covered: np.ndarray, steps: int = BLEED_STEPS) -> np.ndarray:
    """``colour`` with the empty texels given the colour of a covered neighbour, in ``steps`` steps."""
    colour = colour.copy()
    known = covered.copy()
    for _ in range(steps):
        if known.all():
            break
        total = np.zeros_like(colour)
        count = np.zeros(known.shape)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            moved = np.roll(known, (dy, dx), axis=(0, 1))
            total += np.roll(colour * known[..., None], (dy, dx), axis=(0, 1))
            count += moved
        fill = ~known & (count > 0)
        colour[fill] = total[fill] / count[fill][:, None]
        known |= fill
    return colour


def bleed_picture(picture: np.ndarray) -> np.ndarray:
    """``picture`` (RGBA, uint8) with the colour of every texel less than half covered taken from the nearest texel that is more.

    A texture filter averages a texel with its neighbours, so a transparent texel left black, or an edge texel
    whose colour is mostly background, darkens the edge of whatever is drawn from the picture, more at each mip
    level a distant card is drawn from. Alpha is not changed.
    """
    solid = picture[..., 3] >= 128
    if not solid.any():
        solid = picture[..., 3] > 0
        if not solid.any():
            return picture
    colour = _bleed(picture[..., :3].astype(float), solid, steps=max(picture.shape[:2]))
    out = picture.copy()
    out[..., :3] = np.clip(colour, 0, 255).astype(np.uint8)
    return out


def _tile(rgb: np.ndarray, covered: np.ndarray, tile: int, supersample: int) -> np.ndarray:
    """One view, averaged down to ``tile`` pixels: colour over the covered samples, alpha their share."""
    samples = covered.reshape(tile, supersample, tile, supersample)
    count = samples.sum(axis=(1, 3))
    summed = (rgb.astype(float) * covered[..., None]).reshape(tile, supersample, tile, supersample, 3).sum(axis=(1, 3))
    colour = summed / np.maximum(count, 1)[..., None]
    alpha = count / float(supersample * supersample)
    colour = _bleed(colour, count > 0)
    return np.concatenate([colour, alpha[..., None] * 255.0], axis=-1)


def _draw_views(tree: GrownTree, directions: np.ndarray, radius: float, rise: float, tile: int,
                supersample: int) -> list[np.ndarray]:
    """One ``(tile, tile, 4)`` RGBA picture of ``tree`` for each direction (toward the viewer)."""
    right, up, aim = view_frames(directions, rise)
    size = tile * supersample
    distance = radius / math.tan(FIELD_OF_VIEW / 2.0)
    sun = DirectionalLight(direction=(0.0, -1.0, 0.0), intensity=1.4)

    class Bake(Context):
        windowSystemName = 'egl'
        contextDefinition = ContextDefinition(
            renderer='pbr', shadows=False, orderIndependentTransparency=False)

        def OnInit(self) -> None:
            self.sg = sceneGraph(children=[
                Background(skyColor=[(0.42, 0.58, 0.80), (0.72, 0.82, 0.92)], skyAngle=[1.5],
                           groundColor=[(0.30, 0.27, 0.21), (0.30, 0.27, 0.21)], groundAngle=[1.5]),
                sun, Transform(children=[
                    Shape(geometry=mesh, appearance=mesh.appearance, castShadow=False)
                    for mesh in tree_meshes(tree)])])

        def getSceneGraph(self) -> object:
            return self.sg

        def setupAutoExit(self) -> None:
            # A bounded run of the program that bakes (OPENGLCONTEXT_AUTO_EXIT_FRAMES) is not a bound on the
            # frames a bake draws: it draws one for each view and leaves when the views are taken.
            return None

    try:
        context = Bake(size=(size, size))
    except Exception as error:  # the windowing libraries raise what they like
        raise ImpostorError('no offscreen context: %s' % (error,)) from error
    pictures = []
    try:
        for _ in range(3):
            context.OnDraw(force=1)
        platform = context.getViewPlatform()
        for index, direction in enumerate(directions):
            eye = aim[index] + direction * distance
            pose = framing.look_from(tuple(eye), tuple(aim[index]), radius, fov=FIELD_OF_VIEW)
            if pose is None:
                raise ImpostorError('a view of the tree names no direction')
            platform.setFrustum(pose.fov, None, distance - radius * DEPTH_MARGIN,
                                distance + radius * DEPTH_MARGIN)
            platform.setPosition(pose.position)
            platform.quaternion = pose.quaternion
            toward_sun = LIGHT_FROM_VIEWER * direction + LIGHT_FROM_ABOVE * np.array([0.0, 1.0, 0.0])
            sun.direction = tuple(float(v) for v in -toward_sun / np.linalg.norm(toward_sun))
            context.OnDraw(force=1)
            rgb = np.frombuffer(glReadPixels(0, 0, size, size, GL_RGB, GL_UNSIGNED_BYTE),
                                np.uint8).reshape(size, size, 3)[::-1]
            depth = np.frombuffer(glReadPixels(0, 0, size, size, GL_DEPTH_COMPONENT, GL_FLOAT),
                                  np.float32).reshape(size, size)[::-1]
            pictures.append(np.clip(_tile(rgb, depth < BACKGROUND_DEPTH, tile, supersample),
                                    0, 255).astype(np.uint8))
    finally:
        context.releaseWindow()
    return pictures


def bake_impostor(tree: GrownTree, views: int = DEFAULT_VIEWS, tile: int = DEFAULT_TILE,
                  supersample: int = DEFAULT_SUPERSAMPLE) -> Impostor:
    """The atlas of ``tree``: ``views`` by ``views`` pictures of ``tile`` pixels, of the hemisphere above it.

    Raises :class:`ImpostorError` where no offscreen context can be made.
    """
    octahedral.tile_size(views * tile, views)
    points = np.concatenate([tree.bark.positions, tree.foliage.positions]).astype(float)
    directions = np.asarray(octahedral.view_directions(views, True))
    radius, rise = _fit_card(points, directions, float(max(points[:, 1].max(), 0.0)))
    atlas = np.zeros((views * tile, views * tile, 4), np.uint8)
    for index, picture in enumerate(_draw_views(tree, directions, radius, rise, tile, supersample)):
        row, column = divmod(index, views)
        x, y = octahedral.tile_origin(row, column, views * tile, views)
        atlas[y:y + tile, x:x + tile] = picture
    return Impostor(atlas, views, True, radius, rise)


def bake_card(tree: GrownTree, size: int = DEFAULT_CARD, supersample: int = 4,
              elevation: float = CARD_ELEVATION) -> tuple[np.ndarray, float]:
    """One picture of ``tree`` from the side, cropped to the tree: the RGBA bytes and the width over the height.

    The picture is of the tree standing on the ground seen from ``elevation`` radians above the horizon, ``size``
    pixels along its longer side.
    """
    points = np.concatenate([tree.bark.positions, tree.foliage.positions]).astype(float)
    rise = float(max(points[:, 1].max(), 0.0) / 2.0)
    direction = np.array([[0.0, math.sin(elevation), math.cos(elevation)]])
    radius = _card_radius(points, direction, rise)
    picture = _draw_views(tree, direction, radius, rise, size, supersample)[0]
    rows, columns = np.nonzero(picture[..., 3] > 0)
    if not rows.size:
        raise ImpostorError('the tree does not show in its picture')
    cropped = bleed_picture(picture[rows.min():rows.max() + 1, columns.min():columns.max() + 1])
    return cropped, float(cropped.shape[1] / cropped.shape[0])


def impostor_card(impostor: Impostor) -> MeshArrays:
    """The square card that shows ``impostor``: in the plane the shader turns to the viewer, ``rise`` up."""
    reach, rise = impostor.radius, impostor.rise
    return MeshArrays(
        positions=np.array([(-reach, rise - reach, 0), (reach, rise - reach, 0),
                            (reach, rise + reach, 0), (-reach, rise + reach, 0)], np.float32),
        normals=np.tile(np.array([0, 0, 1], np.float32), (4, 1)),
        # the picture's first row is v = 0, so the card's top edge is where v is 0
        texcoords=np.array([(0, 1), (1, 1), (1, 0), (0, 0)], np.float32),
        indices=np.array([0, 1, 2, 0, 2, 3], np.uint32))
