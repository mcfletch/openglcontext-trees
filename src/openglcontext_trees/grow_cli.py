"""``oglc-trees-grow``: grow a tree and save it, with no window.

    oglc-trees-grow --species oak --seasons 70 --out oak.glb
    oglc-trees-grow --species "sugar maple" --season autumn --set apical_control=0.6 --picture maple.png
    oglc-trees-grow --species pine --parameters

The tree starts from the options the editor takes, including ``--set NAME=VALUE`` for any parameter. It
is grown, summarised on the terminal and written as the ``.glb`` the editor saves (``--out``) and, where
asked, as a picture (``--picture``). ``--parameters`` lists every parameter with the starting tree's value
and writes nothing. Where no ``--out`` and no ``--picture`` is given the tree is written to
``<species>.glb``.
"""
from __future__ import annotations

import argparse
import math
import sys

import numpy as np

from openglcontext_trees.build import GrownTree, grow
from openglcontext_trees.document import DocumentError
from openglcontext_trees.editor.app import add_document_arguments, starting_document
from openglcontext_trees.export import write_tree
from openglcontext_trees.impostor import CARD_ELEVATION, ImpostorError
from openglcontext_trees.picture import tree_picture
from openglcontext_trees.reference import parameters_markdown, parameters_text

__all__ = ['build_parser', 'main', 'summary']

DEFAULT_PICTURE_SIZE = 640


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description='Grow a tree and save it as glTF or a picture, without a window')
    add_document_arguments(parser)
    parser.add_argument('--out', default=None, metavar='FILE.glb',
                        help='the .glb to write: the tree and its parameters, as the editor saves it')
    parser.add_argument('--picture', default=None, metavar='FILE',
                        help='also draw the tree, offscreen, to this .png or .jpg')
    parser.add_argument('--picture-size', type=int, default=DEFAULT_PICTURE_SIZE, metavar='PIXELS',
                        help='the height of the picture (default %d)' % DEFAULT_PICTURE_SIZE)
    parser.add_argument('--elevation', type=float, default=math.degrees(CARD_ELEVATION), metavar='DEGREES',
                        help='how far above the horizon the picture looks from (default %g)'
                        % round(math.degrees(CARD_ELEVATION), 1))
    parser.add_argument('--no-scale', action='store_true', help='leave the scale bar out of the picture')
    parser.add_argument('--parameters', action='store_true',
                        help='list every parameter with the starting tree\'s values and stop')
    parser.add_argument('--markdown', action='store_true',
                        help='with --parameters, write docs/parameters.md: the defaults, ranges and meanings as markdown')
    return parser


def summary(tree: GrownTree) -> str:
    """What was grown, in a few lines: seasons, height, crown and trunk, and the size of the meshes."""
    sk = tree.grove.skeleton
    alive = sk['alive']
    ends = sk['end'][alive]
    height = float(ends[:, 1].max())
    width = float(max(np.ptp(ends[:, 0]), np.ptp(ends[:, 2])))
    trunk = 2.0 * float(tree.radii[tree.grove.roots[0]])
    drawn = int(tree.wood.sum()) if tree.wood is not None else int(alive.sum())
    return ('%d seasons: %.1f m tall, crown %.1f m across, trunk %.2f m across at the base\n'
            '%d live branches (%d drawn), %d bark and %d leaf triangles'
            % (tree.grove.season, height, width, trunk, int(alive.sum()), drawn,
               tree.bark.triangles, tree.foliage.triangles))


def main(argv: list[str] | None = None) -> int:
    arguments = build_parser().parse_args(argv)
    try:
        document, path = starting_document(arguments)
    except (OSError, ValueError, DocumentError) as error:
        print('%s' % error, file=sys.stderr)
        return 1
    if arguments.parameters:
        print(parameters_markdown() if arguments.markdown else parameters_text(document.parameters), end='')
        return 0
    tree = grow(document)
    print(summary(tree))
    try:
        if arguments.out or not arguments.picture:
            out = arguments.out or path
            write_tree(tree, out)
            print('wrote %s' % out)
        if arguments.picture:
            tree_picture(tree, arguments.picture_size, math.radians(arguments.elevation),
                         scale_bar=not arguments.no_scale).save(arguments.picture)
            print('wrote %s' % arguments.picture)
    except (ImpostorError, OSError, ValueError) as error:
        print('not written: %s' % error, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
