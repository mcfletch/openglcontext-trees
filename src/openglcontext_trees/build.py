"""From a document to a grown tree and its meshes."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from openglcontext_trees.document import TreeDocument, planting
from openglcontext_trees.foliage import leaf_bearing, leaf_cards, twig_shares
from openglcontext_trees.growth import Grove
from openglcontext_trees.mesh import MeshArrays, bark_mesh, tapered_ends
from openglcontext_trees.seasons import foliage_state, with_health

__all__ = ['GrownTree', 'new_grove', 'build_meshes', 'grow']


@dataclass
class GrownTree:
    """A grove as it stands, with its branch radii and the meshes made from it."""

    document: TreeDocument
    grove: Grove
    radii: np.ndarray
    bark: MeshArrays
    foliage: MeshArrays
    #: The live metamers drawn as bark, as a mask: all of them, or those that lead to leaves.
    wood: np.ndarray | None = None


def new_grove(document: TreeDocument) -> Grove:
    """The seedlings a document plants, before any season has passed."""
    return Grove(document.resolved(), positions=planting(document.trees, document.spacing),
                 seed=document.seed)


def build_meshes(document: TreeDocument, grove: Grove) -> GrownTree:
    """Bark and leaf cards for the grove as it now is."""
    parameters = grove.parameters
    radii = grove.radii()
    shares = twig_shares(grove.skeleton, grove.pipe_radii(), parameters, document.seed)
    wood = leaf_bearing(grove.skeleton, shares, parameters.branch_support) if parameters.dead_wood == 0 else grove.skeleton['alive'].copy()
    bark = bark_mesh(grove.skeleton.masked(wood), tapered_ends(grove.skeleton, radii, parameters.tip_radius, wood),
                     parameters.bark_sides, parameters.bark_tile,
                     parameters.twig_darkening, parameters.trunk_flare)
    state = with_health(foliage_state(document.time_of_year, parameters.leaf_habit), document.health)
    foliage = leaf_cards(grove.skeleton, grove.pipe_radii(), parameters, seed=document.seed, state=state,
                         shares=shares)
    return GrownTree(document, grove, radii, bark, foliage, wood)


def grow(document: TreeDocument, seasons: int | None = None) -> GrownTree:
    """Grow a document's trees for ``seasons`` seasons (the parameters' own by default) and mesh them."""
    grove = new_grove(document)
    grove.grow(grove.parameters.seasons if seasons is None else seasons)
    return build_meshes(document, grove)
