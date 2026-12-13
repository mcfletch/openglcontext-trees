"""A grown tree's meshes with the materials they are drawn in.

The materials are made once for each look (bark tone, leaf kind, seed) and shared by every mesh that
wears it, so regrowing a tree does not redraw its textures.
"""
from __future__ import annotations

import functools

from OpenGLContext.scenegraph.appearance import Appearance
from OpenGLContext.scenegraph.imagedata import ImageDataTexture
from OpenGLContext.scenegraph.pbrmesh import PBRMesh
from OpenGLContext.scenegraph.physicalmaterial import PhysicalMaterial
from OpenGLContext.scenegraph.surfaces import pbr_material

from openglcontext_trees.build import GrownTree
from openglcontext_trees.foliage import leaf_atlas
from openglcontext_trees.mesh import MeshArrays
from openglcontext_trees.textures import bark_maps

__all__ = ['LEAF_CUTOFF', 'mesh_of', 'tree_meshes', 'level_meshes']

#: Alpha below this is cut out of a leaf card.
LEAF_CUTOFF = 0.5


def mesh_of(arrays: MeshArrays, appearance: Appearance) -> PBRMesh:
    """The engine's mesh of ``arrays``, drawn in ``appearance``."""
    return PBRMesh(positions=arrays.positions, normals=arrays.normals, texcoords=arrays.texcoords,
                   tangents=arrays.tangents, colors=arrays.colors, indices=arrays.indices,
                   appearance=appearance)


@functools.lru_cache(maxsize=8)
def _bark_appearance(tone: float, seed: int) -> Appearance:
    return Appearance(material=pbr_material(bark_maps(tone, seed=seed), relief=3.0))


@functools.lru_cache(maxsize=16)
def _leaf_appearance(kind: str, seed: int, spray: int) -> Appearance:
    # The picture is neutral; each card's colour is its vertex colour.
    atlas = leaf_atlas(kind, seed=seed, spray=spray)
    leaf = PhysicalMaterial(baseTexture=ImageDataTexture(image=atlas), baseColor=(1.0, 1.0, 1.0),
                            metallic=0.0, roughness=0.75)
    return Appearance(material=leaf, alphaMode='MASK', alphaCutoff=LEAF_CUTOFF)


def level_meshes(bark: MeshArrays, foliage: MeshArrays, tree: GrownTree) -> list[PBRMesh]:
    """The primitives of ``tree`` drawn with ``bark`` and ``foliage``: bark, then foliage where it has any."""
    parameters = tree.grove.parameters
    seed = tree.document.seed
    meshes = [mesh_of(bark, _bark_appearance(parameters.bark_tone, seed))]
    if foliage.triangles:
        meshes.append(mesh_of(foliage, _leaf_appearance(parameters.leaf_type, seed, parameters.leaf_spray)))
    return meshes


def tree_meshes(tree: GrownTree) -> list[PBRMesh]:
    """The tree's primitives with their materials: bark, then foliage where it has any."""
    return level_meshes(tree.bark, tree.foliage, tree)
