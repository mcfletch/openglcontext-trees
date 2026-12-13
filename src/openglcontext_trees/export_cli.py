"""``oglc-trees-export``: a tree as a game asset, a chain of levels of detail ending in an impostor.

    oglc-trees-export --species oak --out oak.glb
    oglc-trees-export mytree.glb --out mytree_lod.glb --views 4 --tile 32

The tree is grown from the options the editor takes (or opened from a ``.glb`` it saved), cut
into levels (:mod:`openglcontext_trees.lod`), photographed into an atlas (:mod:`openglcontext_trees.impostor`)
and written as one ``MSFT_lod`` glb (:func:`openglcontext_trees.export.write_tree_lod`). ``--vegetation`` also writes the tree as a species of the engine's
vegetation field (:mod:`openglcontext_trees.species`).
"""
from __future__ import annotations

import argparse
import sys

from openglcontext_trees.build import grow
from openglcontext_trees.document import DocumentError
from openglcontext_trees.editor.app import add_document_arguments, starting_document
from openglcontext_trees.export import write_tree_lod
from openglcontext_trees.impostor import (
    DEFAULT_SUPERSAMPLE,
    DEFAULT_TILE,
    DEFAULT_VIEWS,
    ImpostorError,
)
from openglcontext_trees.lod import DEFAULT_COVERAGE, DEFAULT_SHARES, DEFAULT_SIDES, lod_levels
from openglcontext_trees.species import DEFAULT_NEAR_TRIANGLES, write_species

__all__ = ['build_parser', 'main']


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description='Save a tree as a chain of levels of detail')
    add_document_arguments(parser)
    parser.add_argument('--out', default=None, help='the .glb to write (default <species>_lod.glb)')
    parser.add_argument('--shares', nargs='+', type=float, default=list(DEFAULT_SHARES), metavar='SHARE',
                        help="each level's share of the finest level's triangles (default %s)"
                        % ' '.join('%g' % share for share in DEFAULT_SHARES))
    parser.add_argument('--coverage', nargs='+', type=float, default=list(DEFAULT_COVERAGE), metavar='SHARE',
                        help="the share of the window's height the tree covers from which each level is "
                        'drawn (default %s)' % ' '.join('%g' % share for share in DEFAULT_COVERAGE))
    parser.add_argument('--no-impostor', action='store_true', help='stop at the coarsest mesh')
    parser.add_argument('--views', type=int, default=DEFAULT_VIEWS, help='impostor views along each side of the atlas')
    parser.add_argument('--tile', type=int, default=DEFAULT_TILE, help='pixels along each side of a view')
    parser.add_argument('--supersample', type=int, default=DEFAULT_SUPERSAMPLE,
                        help='how many times larger than a tile a view is drawn')
    parser.add_argument('--vegetation', default=None, metavar='DIRECTORY',
                        help="also write the files of the engine's vegetation field species to DIRECTORY")
    parser.add_argument('--near-triangles', type=int, default=DEFAULT_NEAR_TRIANGLES,
                        help="triangles in the species' near mesh, which the field draws for every near tree "
                        '(default %d)' % DEFAULT_NEAR_TRIANGLES)
    parser.add_argument('--sidecars', action='store_true',
                        help='keep the finer levels in files beside the .glb, read when a tree is near')
    return parser


def main(argv: list[str] | None = None) -> int:
    arguments = build_parser().parse_args(argv)
    try:
        document, path = starting_document(arguments)
    except (OSError, ValueError, DocumentError) as error:
        print('%s' % error, file=sys.stderr)
        return 1
    count = len(arguments.shares)
    sides = DEFAULT_SIDES + (4,) * max(0, count - len(DEFAULT_SIDES))
    try:
        tree = grow(document)
        levels = lod_levels(tree, tuple(arguments.shares), tuple(arguments.coverage), sides[:count])
        out = arguments.out or path.replace('.glb', '_lod.glb')
        if arguments.vegetation:
            species = write_species(tree, arguments.vegetation, document.species or 'tree',
                                    near_triangles=arguments.near_triangles)
            print('species %s in %s' % (species.name, arguments.vegetation))
        written = write_tree_lod(tree, out, levels, views=arguments.views, tile=arguments.tile,
                                 supersample=arguments.supersample, impostor=not arguments.no_impostor,
                                 sidecars=arguments.sidecars)
    except (ImpostorError, ValueError, OSError) as error:
        print('not written: %s' % error, file=sys.stderr)
        return 1
    for level, name in zip(levels, ('level %d' % index for index in range(len(levels))), strict=True):
        print('%s: %d triangles, drawn from %g of the window' % (name, level.triangles, level.coverage))
    print('wrote %s' % ', '.join(written))
    return 0


if __name__ == '__main__':
    sys.exit(main())
