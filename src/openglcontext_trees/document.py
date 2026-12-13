"""What the editor edits and what a glTF file carries: a :class:`TreeDocument`.

A document is the parameters, the site, the seed and the number of trees. It
holds no geometry: growing is deterministic, so the same document grows the same
tree, and the glTF file the editor writes carries the document in its ``extras``
beside the meshes. Opening that file restores the document and grows the tree
again, which is what makes the file editable.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from openglcontext_trees import __version__
from openglcontext_trees.environment import Environment, resolve
from openglcontext_trees.parameters import TreeParameters
from openglcontext_trees.seasons import SEASON_TIMES

__all__ = ['FORMAT', 'EARLIER_FORMAT', 'VERSION', 'DocumentError', 'TreeDocument', 'planting']

#: The ``format`` a document names itself by, so a reader can tell it from other ``extras``.
FORMAT = 'openglcontext_trees'
#: The ``format`` of documents written under the name this package had before ``openglcontext_trees``; they are read as well.
EARLIER_FORMAT = 'opengl_trees'
#: The layout of the dictionary: raised when a field changes meaning.
VERSION = 1

_GOLDEN_ANGLE = math.pi * (3.0 - math.sqrt(5.0))


class DocumentError(ValueError):
    """A dictionary that is not a tree document this version reads."""


def planting(trees: int, spacing: float) -> list[tuple[float, float]]:
    """Where to plant ``trees`` trees, ``spacing`` metres apart: the first at the origin, the rest in a spiral."""
    return [(0.0, 0.0)] + [
        (spacing * math.sqrt(k) * math.cos(k * _GOLDEN_ANGLE),
         spacing * math.sqrt(k) * math.sin(k * _GOLDEN_ANGLE)) for k in range(1, trees)]


@dataclass(frozen=True)
class TreeDocument:
    """The parameters of a species, the site it grows on, the seed, and how many trees.

    ``species`` names the preset the parameters began as; it is a label and
    changes nothing. ``trees`` trees grow together, ``spacing`` metres apart on
    average, sharing light. ``time_of_year`` (0 to 1, wrapping; see
    :mod:`openglcontext_trees.seasons`) is when the tree is seen: it changes the
    foliage and not the growth, and so is ``health`` (0 to 1: sick trees keep
    fewer, smaller, yellower leaves).
    """

    parameters: TreeParameters = field(default_factory=TreeParameters)
    environment: Environment = field(default_factory=Environment)
    seed: int = 1
    trees: int = 1
    spacing: float = 4.0
    species: str = ''
    time_of_year: float = SEASON_TIMES['summer']
    health: float = 1.0

    def __post_init__(self) -> None:
        if not 1 <= self.trees <= 64:
            raise DocumentError('trees is %r, outside 1 to 64' % (self.trees,))
        if not self.spacing > 0.0:
            raise DocumentError('spacing must be positive, not %r' % (self.spacing,))
        if not 0.0 <= self.health <= 1.0:
            raise DocumentError('health is %r, outside 0 to 1' % (self.health,))
        if not math.isfinite(self.time_of_year):
            raise DocumentError('time_of_year must be a number, not %r' % (self.time_of_year,))

    def resolved(self) -> TreeParameters:
        """The parameters as they grow on this site."""
        return resolve(self.parameters, self.environment)

    def to_dict(self) -> dict[str, Any]:
        """The document as JSON-ready values."""
        return {
            'format': FORMAT, 'version': VERSION, 'generator': __version__,
            'species': self.species, 'seed': self.seed, 'trees': self.trees,
            'spacing': self.spacing, 'time_of_year': self.time_of_year, 'health': self.health, 'environment': self.environment.to_dict(),
            'parameters': self.parameters.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any], dropped: list[str] | None = None) -> TreeDocument:
        """The document a dictionary describes.

        Parameters this version does not have are left out and listed in
        ``dropped`` as ``parameters.<name>``.
        """
        if data.get('format') not in (FORMAT, EARLIER_FORMAT):
            raise DocumentError('not an openglcontext_trees document (format %r)' % (data.get('format'),))
        if data.get('version', 0) > VERSION:
            raise DocumentError('document version %r is newer than this reads (%d)'
                                % (data.get('version'), VERSION))
        unknown: list[str] = []
        parameters = TreeParameters.from_dict(data.get('parameters', {}), dropped=unknown)
        if dropped is not None:
            dropped.extend('parameters.' + name for name in unknown)
        return cls(parameters=parameters,
                   environment=Environment.from_dict(data.get('environment', {})),
                   seed=int(data.get('seed', 1)), trees=int(data.get('trees', 1)),
                   spacing=float(data.get('spacing', 4.0)), species=str(data.get('species', '')),
                   time_of_year=float(data.get('time_of_year', SEASON_TIMES['summer'])),
                   health=float(data.get('health', 1.0)))
