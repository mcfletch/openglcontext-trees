"""``oglc-trees-forest``: a forest of hundreds of thousands of grown trees, drawn by the engine's vegetation field.

    oglc-trees-forest --species oak --count 230000            # walk it
    oglc-trees-forest --species oak --count 230000 --benchmark 120

A handful of variants of the tree (the seed changes from one to the next) are grown and written as
species (:func:`openglcontext_trees.species.write_species`), the trees are scattered over a square of ground,
and the whole is baked as a world by the editor's baker: a tileset with a table of the trees beside it,
which the engine mounts as ``TilesTerrain`` does for the forest demo. ``VegetationField`` then draws
them: near trees as one instanced mesh each, the rest as cards chosen against the view. ``--benchmark`` walks a camera across
the forest in an offscreen context without a window and prints what the field and the frame cost.
"""
from __future__ import annotations

import argparse
import math
import os
import resource
import sys
import tempfile
import time
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
from OpenGL.GL import GL_RGB, GL_UNSIGNED_BYTE, glFinish, glReadPixels
from OpenGLContext.context import Context
from OpenGLContext.contextdefinition import ContextDefinition
from OpenGLContext.scenegraph import basenodes, surfaces
from OpenGLContext.scenegraph.tilesterrain import TilesTerrain
from OpenGLContext.scenegraph.vegetation import VegetationField
from OpenGLContext.viewer import framing
from OpenGLContext_editor.bake.driver import bake_world
from OpenGLContext_editor.bake.vegetation import VegetationLayer
from PIL import Image

from openglcontext_trees.build import GrownTree, grow
from openglcontext_trees.document import DocumentError, TreeDocument
from openglcontext_trees.editor.app import add_document_arguments, starting_document
from openglcontext_trees.impostor import ImpostorError
from openglcontext_trees.species import DEFAULT_NEAR_TRIANGLES, write_species

__all__ = ['Stand', 'stand', 'tree_height', 'Forest', 'build_forest', 'load_forest', 'Measure', 'benchmark',
           'main']

#: Metres of ground each tree has when the forest is as dense as a wood: about 14 m by 14 m.
DEFAULT_SPACING = 14.0
#: How far a tree's height may differ from the grown tree's, as a share of it.
HEIGHT_SPREAD = 0.2
#: The camera's height and speed in a benchmark walk, metres and metres a second.
EYE_HEIGHT = 1.7
WALK_SPEED = 6.0
#: Frames not timed while the field makes what it draws.
WARMUP_FRAMES = 6


@dataclass(frozen=True)
class Stand:
    """Where every tree stands: ``(N, 3)`` positions, their yaws and their kinds."""

    positions: np.ndarray
    yaws: np.ndarray
    kinds: np.ndarray
    extent: float


def stand(count: int, kinds: int, spacing: float = DEFAULT_SPACING, seed: int = 0) -> Stand:
    """``count`` trees on a jittered grid ``spacing`` metres apart, of ``kinds`` kinds dealt at random.

    A grid with each tree moved within its cell is even without being regular, and costs a few
    milliseconds for a million trees where rejecting trees that stand too close costs far more.
    """
    if count < 1 or kinds < 1:
        raise ValueError('a forest needs a tree and a kind of tree, not %d and %d' % (count, kinds))
    rng = np.random.default_rng(seed)
    side = int(math.ceil(math.sqrt(count)))
    cells = rng.permutation(side * side)[:count]
    column, row = cells % side, cells // side
    jitter = rng.uniform(-0.4, 0.4, (count, 2))
    positions = np.zeros((count, 3), np.float32)
    positions[:, 0] = (column + 0.5 + jitter[:, 0] - side / 2.0) * spacing
    positions[:, 2] = -(row + 0.5 + jitter[:, 1]) * spacing
    return Stand(positions, rng.uniform(0.0, 2.0 * math.pi, count).astype(np.float32),
                 rng.integers(0, kinds, count), side * spacing)


def tree_height(tree: GrownTree) -> float:
    """The height of a grown tree, metres."""
    skeleton = tree.grove.skeleton
    return float(skeleton['end'][skeleton['alive']][:, 1].max())


@dataclass(frozen=True)
class Forest:
    """A forest baked as a world: its tileset, where its trees stand and the height of each kind."""

    tileset: str
    ground: Stand
    heights: list[float]
    baked: str


def build_forest(document: TreeDocument, count: int, variants: int, directory: str,
                 near_triangles: int = DEFAULT_NEAR_TRIANGLES, spacing: float = DEFAULT_SPACING) -> Forest:
    """Bake ``count`` trees grown from ``document`` into a world under ``directory``.

    The kinds are the document's tree grown from ``variants`` seeds, written as species into
    ``directory/species``. The world is what the engine's forest demo is: a tileset with a table
    of the trees beside it and the species copied in, which :func:`load_forest` mounts.
    """
    species_directory = os.path.join(directory, 'species')
    kinds, heights = [], []
    for index in range(variants):
        tree = grow(TreeDocument(document.parameters, document.environment, document.seed + index,
                                 document.trees, document.spacing, document.species, document.time_of_year,
                                 document.health))
        name = '%s%d' % ((document.species or 'tree').replace(' ', '_'), index)
        kinds.append(write_species(tree, species_directory, name, near_triangles=near_triangles)
                     .beside(species_directory))
        heights.append(tree_height(tree))
    ground = stand(count, variants, spacing, seed=document.seed)
    rng = np.random.default_rng(document.seed + 1)
    scale = np.asarray(heights, np.float32)[ground.kinds] * rng.uniform(
        1.0 - HEIGHT_SPREAD, 1.0 + HEIGHT_SPREAD, count).astype(np.float32)
    layer = VegetationLayer(ground.positions, scale, kinds, yaws=ground.yaws, species_id=ground.kinds)
    world = os.path.join(directory, 'world')
    result = bake_world([layer], world)
    return Forest(os.path.join(world, 'tileset.json'), ground, heights, result.summary())


def load_forest(tileset: str) -> VegetationField:
    """The forest a baked world carries, as the engine mounts it: ``TilesTerrain``'s vegetation field."""
    mounted = TilesTerrain(tileset)
    field = mounted.vegetation
    if not isinstance(field, VegetationField):
        raise ValueError('%s carries no forest' % (tileset,))
    return field


def _ground(extent: float) -> Any:
    soil = surfaces.pbr_material(surfaces.sandstone(256, colour=(0.18, 0.26, 0.10), seed=5))
    return surfaces.shape(surfaces.block((extent * 2.0, 0.2, extent * 2.0), repeat=extent / 4.0), soil,
                          translation=(0.0, -0.1, -extent / 2.0))


def _scene(field: VegetationField, extent: float) -> Any:
    return basenodes.sceneGraph(children=[
        basenodes.SimpleBackground(color=(0.55, 0.68, 0.84)),
        basenodes.DirectionalLight(direction=(-0.45, -0.8, -0.4), intensity=1.6),
        _ground(extent), field])


@dataclass
class Measure:
    """What walking the forest cost: milliseconds of each frame's selection and draw, and the trees drawn."""

    frames: int
    select_ms: np.ndarray
    frame_ms: np.ndarray
    selections: int
    near: int
    cards: int
    resident_mb: float

    def summary(self) -> list[str]:
        def line(name: str, values: np.ndarray) -> str:
            return '%s: median %.1f ms, p95 %.1f ms, worst %.1f ms' % (
                name, np.median(values), np.percentile(values, 95), values.max())
        return [line('selection', self.select_ms), line('frame', self.frame_ms),
                'selections: %d of %d frames; last frame drew %d near trees and %d cards'
                % (self.selections, self.frames, self.near, self.cards),
                'resident memory: %.0f MB' % self.resident_mb]


def _counts(field: VegetationField) -> tuple[int, int]:
    near = sum(int(held['buf'].count) for held in field.near._sp)  # noqa: SLF001 the field exposes no count of the trees it chose
    cards = sum(len(node.pos) for node in field.impostors)
    return near, cards


def benchmark(field: VegetationField, ground: Stand, frames: int, size: tuple[int, int] = (960, 540),
              speed: float = WALK_SPEED, picture: str | None = None) -> Measure:
    """Walk a camera down the middle of the forest for ``frames`` frames in an offscreen context.

    Each frame the field chooses what to draw for the camera (:meth:`VegetationField.update`) and the
    frame is drawn and finished; the first few frames are not timed. ``picture`` names a PNG the last
    frame is written to.
    """
    class Walk(Context):
        windowSystemName = 'egl'
        contextDefinition = ContextDefinition(renderer='pbr', shadows=False, orderIndependentTransparency=False)

        def OnInit(self) -> None:
            self.sg = _scene(field, ground.extent)

        def getSceneGraph(self) -> Any:
            return self.sg

        def setupAutoExit(self) -> None:
            # A benchmark draws the frames it was asked for.
            return None

    try:
        context = Walk(size=size)
    except Exception as error:  # the windowing libraries raise what they like
        raise ImpostorError('no offscreen context: %s' % (error,)) from error
    select, drawn = [], []
    try:
        platform = context.getViewPlatform()
        for frame in range(frames + WARMUP_FRAMES):
            z = -frame * speed / 30.0 - 20.0
            eye = (0.0, EYE_HEIGHT, z)
            pose = framing.look_from(eye, (0.0, EYE_HEIGHT * 2.0, z - 100.0), 100.0, fov=math.radians(60))
            if pose is None:
                continue
            platform.setFrustum(pose.fov, None, 0.3, 4000.0)
            platform.setPosition(pose.position)
            platform.quaternion = pose.quaternion
            started = time.perf_counter()
            field.update(eye, view=platform.matrix())
            chosen = time.perf_counter()
            context.OnDraw(force=1)
            glFinish()
            finished = time.perf_counter()
            if frame >= WARMUP_FRAMES:
                select.append((chosen - started) * 1000.0)
                drawn.append((finished - chosen) * 1000.0)
        if picture:
            width, height = size
            pixels = np.frombuffer(glReadPixels(0, 0, width, height, GL_RGB, GL_UNSIGNED_BYTE),
                                   np.uint8).reshape(height, width, 3)[::-1]
            Image.fromarray(pixels, 'RGB').save(picture)
        near, cards = _counts(field)
    finally:
        context.releaseWindow()
    megabytes = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0
    return Measure(len(drawn), np.asarray(select), np.asarray(drawn), field.selections, near, cards, megabytes)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description='Walk a forest of hundreds of thousands of grown trees')
    add_document_arguments(parser)
    parser.add_argument('--count', type=int, default=230000, help='trees in the forest (default 230000)')
    parser.add_argument('--variants', type=int, default=6,
                        help='kinds of tree: the tree grown from this many seeds (default 6)')
    parser.add_argument('--near-triangles', type=int, default=DEFAULT_NEAR_TRIANGLES,
                        help='triangles in the near mesh of each kind (default %d)' % DEFAULT_NEAR_TRIANGLES)
    parser.add_argument('--spacing', type=float, default=DEFAULT_SPACING,
                        help='metres of ground for each tree, along a side (default %g)' % DEFAULT_SPACING)
    parser.add_argument('--world', default=None, metavar='DIRECTORY',
                        help='bake the world here and keep it (default: a temporary directory)')
    parser.add_argument('--bake-only', action='store_true', help='bake the world and leave')
    parser.add_argument('--picture', default=None, metavar='PNG', help='with --benchmark, save the last frame')
    parser.add_argument('--benchmark', type=int, default=0, metavar='FRAMES',
                        help='walk this many frames offscreen, print what they cost and leave')
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    arguments = build_parser().parse_args(argv)
    try:
        document, _path = starting_document(arguments)
    except (OSError, ValueError, DocumentError) as error:
        print('%s' % error, file=sys.stderr)
        return 1
    directory = tempfile.TemporaryDirectory(prefix='oglc-trees-forest')
    started = time.perf_counter()
    world = arguments.world or directory.name
    try:
        forest = build_forest(document, arguments.count, arguments.variants, world,
                              arguments.near_triangles, arguments.spacing)
    except (ImpostorError, ValueError) as error:
        print('no forest: %s' % error, file=sys.stderr)
        return 1
    ground = forest.ground
    print('%d trees of %d kinds (%s m tall) on %.0f m of ground, baked in %.1f s: %s'
          % (arguments.count, arguments.variants, ' '.join('%.0f' % h for h in forest.heights), ground.extent,
             time.perf_counter() - started, forest.baked), flush=True)
    if arguments.bake_only:
        print('world: %s' % forest.tileset)
        return 0
    started = time.perf_counter()
    field = load_forest(forest.tileset)
    print('mounted %d trees in %.2f s' % (field.tree_count, time.perf_counter() - started), flush=True)
    if arguments.benchmark:
        try:
            measure = benchmark(field, ground, arguments.benchmark, picture=arguments.picture)
        except ImpostorError as error:
            print('no benchmark: %s' % error, file=sys.stderr)
            return 1
        print('\n'.join(measure.summary()), flush=True)
        directory.cleanup()
        return 0

    class ForestContext(Context):  # pragma: no cover - needs a window
        renderer = 'pbr'
        initialPosition = (0.0, EYE_HEIGHT, -20.0)

        def OnInit(self) -> None:
            self.sg = _scene(field, ground.extent)

        def OnIdle(self, *arguments: Any) -> int:  # noqa: ARG002 the Context.OnIdle signature
            platform = self.getViewPlatform()
            field.update(platform.position[:3], view=platform.matrix())
            return 1

    ForestContext.ContextMainLoop(definition=ContextDefinition(title='A forest', size=(1280, 720)))
    directory.cleanup()
    return 0


if __name__ == '__main__':
    sys.exit(main())
