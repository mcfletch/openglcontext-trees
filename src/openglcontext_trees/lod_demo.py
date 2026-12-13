"""``oglc-trees-lod``: one tree, saved as a chain of levels of detail, standing at every distance.

    oglc-trees-lod --species oak

The tree is grown, written as a level-of-detail ``.glb`` (:func:`openglcontext_trees.export.write_tree_lod`)
and read back through the engine's glTF loader, which switches the levels itself. Copies stand down
a field, nearer ones first, so walking along it with the arrow keys shows where each level takes
over: the finest only within the first tree's reach, then the cheaper meshes, then the impostor.
The levels, their triangle counts and the distance each is drawn from are printed at the start.
"""
from __future__ import annotations

import argparse
import math
import os
import sys
import tempfile
from collections.abc import Sequence
from typing import Any

from OpenGLContext.context import Context
from OpenGLContext.contextdefinition import ContextDefinition
from OpenGLContext.loaders.gltf import load_gltf, parse_gltf
from OpenGLContext.scenegraph import basenodes, surfaces

from openglcontext_trees.build import GrownTree, grow
from openglcontext_trees.document import DocumentError
from openglcontext_trees.editor.app import add_document_arguments, starting_document
from openglcontext_trees.export import write_tree_lod
from openglcontext_trees.lod import LodLevel, lod_levels

__all__ = ['distance_for', 'tree_positions', 'legend', 'build_scene', 'main']

#: The vertical field of view the legend's distances are worked out for, degrees: the engine's default camera.
FIELD_OF_VIEW = 60.0
#: How far each copy stands down the field from the viewer, as multiples of the tree's height.
DISTANCES = (1.5, 3.0, 6.0, 12.0, 24.0, 48.0)
#: How far to either side of the line the copies alternate, as a multiple of the tree's height.
SIDEWAYS = 0.6


def distance_for(coverage: float, height: float, field_of_view: float = FIELD_OF_VIEW) -> float:
    """How far from the viewer a tree of ``height`` metres covers ``coverage`` of the window's height."""
    if coverage <= 0.0:
        return math.inf
    return height / (2.0 * math.tan(math.radians(field_of_view) / 2.0) * coverage)


def tree_positions(height: float) -> list[tuple[float, float]]:
    """The ``(x, z)`` of each copy of a tree of ``height`` metres, nearest first, alternating sides."""
    return [((1.0 if index % 2 else -1.0) * SIDEWAYS * height, -distance * height)
            for index, distance in enumerate(DISTANCES)]


def legend(levels: Sequence[LodLevel], height: float, impostor: bool = True) -> list[str]:
    """One line for each level: its triangles and the distance inside which it is drawn."""
    lines = []
    reaches = [distance_for(level.coverage, height) for level in levels]
    for index, level in enumerate(levels):
        outer = reaches[index - 1] if index else None
        lines.append('level %d: %d triangles, %s' % (
            index, level.triangles,
            'from %.0f m inward' % reaches[index] if outer is None else
            'from %.0f to %.0f m' % (reaches[index], outer)))
    if impostor:
        lines.append('impostor: two triangles, beyond %.0f m' % reaches[-1])
    return lines


def build_scene(tree: GrownTree, levels: list[LodLevel], directory: str,
                **options: Any) -> list[Any]:
    """The nodes of the field: the chain written into ``directory`` and read back, a copy of it at each place down the field.

    ``options`` go to :func:`~openglcontext_trees.export.write_tree_lod`.
    """
    sk = tree.grove.skeleton
    height = float(sk['end'][sk['alive']][:, 1].max())
    path = os.path.join(directory, 'tree_lod.glb')
    write_tree_lod(tree, path, levels, **options)
    # One decode, a scene for each copy: a chain chooses its level for where it stands, so copies cannot share one.
    document = parse_gltf(path)
    length = max(DISTANCES) * height * 1.1
    ground = surfaces.pbr_material(surfaces.sandstone(256, colour=(0.18, 0.26, 0.10), seed=5))
    nodes: list[Any] = [
        basenodes.SimpleBackground(color=(0.55, 0.68, 0.84)),
        basenodes.DirectionalLight(direction=(-0.45, -0.8, -0.4), intensity=1.6),
        surfaces.shape(surfaces.block((length, 0.2, length + 40.0), repeat=8.0), ground,
                       translation=(0.0, -0.1, -length / 2.0 + 20.0))]
    nodes.extend(basenodes.Transform(translation=(x, 0.0, z), children=[load_gltf(document=document).group])
                 for x, z in tree_positions(height))
    return nodes


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description='Walk a field of trees that change level of detail')
    add_document_arguments(parser)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    arguments = build_parser().parse_args(argv)
    try:
        document, _path = starting_document(arguments)
    except (OSError, ValueError, DocumentError) as error:
        print('%s' % error, file=sys.stderr)
        return 1
    tree = grow(document)
    levels = lod_levels(tree)
    sk = tree.grove.skeleton
    height = float(sk['end'][sk['alive']][:, 1].max())
    directory = tempfile.TemporaryDirectory(prefix='oglc-trees-lod')
    nodes = build_scene(tree, levels, directory.name)
    print('\n'.join(legend(levels, height)), flush=True)

    class TreeFieldContext(Context):  # pragma: no cover - needs a window
        renderer = 'pbr'
        initialPosition = (0.0, 1.7, 8.0)

        def OnInit(self) -> None:
            self.sg = basenodes.sceneGraph(children=nodes)

    TreeFieldContext.ContextMainLoop(definition=ContextDefinition(
        title='Trees at every distance', size=(1280, 720)))
    directory.cleanup()
    return 0


if __name__ == '__main__':
    sys.exit(main())
