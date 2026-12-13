"""The scene the editor draws: the tree, and the sky, ground, grid and scale figures round it."""
from __future__ import annotations

import math
from typing import Any

import numpy as np
from OpenGLContext.multiview.grid import Grid
from OpenGLContext.scenegraph import surfaces
from OpenGLContext.scenegraph.basenodes import (
    Appearance,
    Background,
    DirectionalLight,
    Shape,
    Transform,
    sceneGraph,
)
from OpenGLContext.scenegraph.imagedata import ImageDataTexture
from OpenGLContext.scenegraph.pbrmesh import PBRMesh
from OpenGLContext.scenegraph.physicalmaterial import PhysicalMaterial
from PIL import Image

from openglcontext_trees.build import GrownTree
from openglcontext_trees.canopy import canopy_shadow, card_footprints
from openglcontext_trees.export import tree_meshes
from openglcontext_trees.figures import human_mesh, ruler_meshes
from openglcontext_trees.mesh import MeshArrays

__all__ = ['TreeStage']

#: The ruler stands this far past the widest branch, metres.
FIGURE_MARGIN = 1.5
#: How far past the tree the ground runs, metres.
GROUND_MARGIN = 30.0
#: The direction the sun's light travels.
SUN_DIRECTION = (-0.45, -0.8, -0.4)
#: The canopy's shadow lies this far above the ground, so the two do not fight over a pixel.
SHADOW_HEIGHT = 0.02
#: The scene's extent when there is no tree.
EMPTY_BOX = ((-2.0, 0.0, -2.0), (2.0, 4.0, 2.0))


def _shape(arrays: MeshArrays, colour: tuple[float, float, float], roughness: float = 0.6) -> Any:
    look = Appearance(material=PhysicalMaterial(baseColor=colour, metallic=0.0, roughness=roughness))
    mesh = PBRMesh(positions=arrays.positions, normals=arrays.normals, texcoords=arrays.texcoords,
                   indices=arrays.indices, appearance=look)
    # Scale figures measure the tree and are not part of the scene: no shadow of their own.
    return Shape(geometry=mesh, appearance=look, castShadow=False)


class TreeStage:
    """The scene graph the views draw, and what puts a grown tree in it.

    ``root`` is the scene graph. :meth:`show` replaces the tree and refits the
    ground and the scale figures to it; ``box`` is the box round everything
    that is the subject, which the views are framed on, and leaves out the
    ground that stretches past it. :meth:`set_grid` and :meth:`set_figures`
    take away the grid the views are ruled on and the scale figures, for
    looking at the tree alone.

    Leaf cards cast no shadow of their own: the engine's shadow maps draw a
    cut-out card as the whole of its quad, which is far darker than leaves are.
    The ground under the crown is shaded instead by a picture worked out from
    where the leaves are (:func:`~openglcontext_trees.canopy.canopy_shadow`), while
    the bark casts real shadows.
    """

    def __init__(self) -> None:
        self.tree_group = Transform(children=[])
        self.figures = Transform(children=[])
        self.ground = Transform(children=[])
        self.canopy = Transform(children=[])
        self._grid = Grid()
        self._show_grid = True
        self._show_figures = True
        self._background = Background(
            skyColor=[(0.42, 0.58, 0.80), (0.72, 0.82, 0.92)], skyAngle=[1.5],
            groundColor=[(0.22, 0.20, 0.16), (0.30, 0.27, 0.21)], groundAngle=[1.5])
        self._sun = DirectionalLight(direction=SUN_DIRECTION, intensity=1.4)
        self.root = sceneGraph(children=[])
        self._arrange()
        self._box = EMPTY_BOX
        self._soil = surfaces.pbr_material(surfaces.sandstone(128, colour=(0.20, 0.15, 0.09), seed=3))
        self._ground_radius = 0.0
        self._figure_key: tuple[float, float] | None = None

    def _arrange(self) -> None:
        self.root.children = [
            self._background, self._sun, *([self._grid] if self._show_grid else []),
            self.ground, self.canopy, self.tree_group, *([self.figures] if self._show_figures else [])]

    @property
    def grid_shown(self) -> bool:
        """Whether the views are ruled with a grid."""
        return self._show_grid

    @property
    def figures_shown(self) -> bool:
        """Whether the ruler and the person stand beside the tree."""
        return self._show_figures

    def set_grid(self, show: bool) -> None:
        """Rule the views with a grid, or leave them bare."""
        self._show_grid = bool(show)
        self._arrange()

    def set_figures(self, show: bool) -> None:
        """Stand the ruler and the person beside the tree, or take them away."""
        self._show_figures = bool(show)
        self._arrange()

    def box(self) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
        """The corners of the box round the tree and its scale figures."""
        return self._box

    def show(self, tree: GrownTree | None) -> None:
        """Put ``tree`` in the scene, or empty the scene of trees."""
        if tree is None:
            self.tree_group.children = []
            self.canopy.children = []
            self._box = EMPTY_BOX
            return
        meshes = tree_meshes(tree)
        # the first mesh is the bark; every other is a card of leaves
        self.tree_group.children = [
            Shape(geometry=mesh, appearance=mesh.appearance, castShadow=index == 0)
            for index, mesh in enumerate(meshes)]
        self._shade_ground(tree)
        sk = tree.grove.skeleton
        end = sk['end'][sk['alive']]
        low = end.min(axis=0)
        high = end.max(axis=0)
        reach = float(max(abs(low[0]), abs(high[0]), abs(low[2]), abs(high[2]), 1.0))
        top = float(max(high[1], 2.0))
        self._fit_figures(reach, top)
        stand = reach + FIGURE_MARGIN
        self._box = ((float(min(low[0], -0.5)), 0.0, float(min(low[2], -0.5))),
                     (float(max(high[0], stand + 1.0)), top, float(max(high[2], 0.5))))
        self._fit_ground(reach + GROUND_MARGIN)

    def _shade_ground(self, tree: GrownTree) -> None:
        centres, areas = card_footprints(tree.foliage) if tree.foliage.triangles else (
            np.zeros((0, 3)), np.zeros(0))
        shadow = canopy_shadow(centres, areas, SUN_DIRECTION)
        if shadow is None:
            self.canopy.children = []
            return
        (x0, z0), (width, depth) = shadow.minimum, shadow.size
        corners = np.array([[x0, SHADOW_HEIGHT, z0], [x0 + width, SHADOW_HEIGHT, z0],
                            [x0 + width, SHADOW_HEIGHT, z0 + depth], [x0, SHADOW_HEIGHT, z0 + depth]],
                           np.float32)
        # Black with the shadow's opacity as alpha, rough so it takes no highlight.
        look = Appearance(
            material=PhysicalMaterial(
                baseColor=(1.0, 1.0, 1.0), metallic=0.0, roughness=1.0,
                baseTexture=ImageDataTexture(image=Image.fromarray(shadow.image, 'RGBA'))),
            alphaMode='BLEND')
        mesh = PBRMesh(
            positions=corners, normals=np.tile(np.array([0.0, 1.0, 0.0], np.float32), (4, 1)),
            texcoords=np.array([[0, 0], [1, 0], [1, 1], [0, 1]], np.float32),
            indices=np.array([0, 2, 1, 0, 3, 2], np.uint32), appearance=look, solid=False)
        self.canopy.children = [Shape(geometry=mesh, appearance=look, castShadow=False)]

    def _fit_ground(self, radius: float) -> None:
        if abs(radius - self._ground_radius) < 0.5 and self.ground.children:
            return
        self._ground_radius = radius
        flat = surfaces.shape(surfaces.polygon(radius, 64, repeat=2.0), self._soil,
                              rotation=(1.0, 0.0, 0.0, -math.pi / 2.0))
        self.ground.children = [flat]

    def _fit_figures(self, reach: float, top: float) -> None:
        ruler_height = float(max(3, math.ceil(top + 1.0)))
        key = (round(reach, 1), ruler_height)
        if key == self._figure_key:
            return
        self._figure_key = key
        red, white, ticks = ruler_meshes(ruler_height)
        stand = reach + FIGURE_MARGIN
        ruler = Transform(translation=(stand, 0.0, 0.0), children=[
            _shape(red, (0.75, 0.08, 0.06)), _shape(white, (0.92, 0.92, 0.88)),
            _shape(ticks, (0.05, 0.05, 0.05))])
        person = Transform(translation=(stand - 1.1, 0.0, 0.0), children=[
            _shape(human_mesh(), (0.95, 0.50, 0.08), roughness=0.5)])
        self.figures.children = [ruler, person]
