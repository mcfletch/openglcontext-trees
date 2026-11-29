"""A grown tree as a glTF file that carries the document it was grown from.

The file is an ordinary ``.glb``: one node, a mesh of two primitives (bark and
foliage cards) and their materials, which any glTF reader draws. The document
(parameters, site, seed) is in the file's ``extras["opengl_trees"]``,
which is where glTF puts what an application knows. :func:`read_document` reads
it back, and growing it again gives the same tree, so a saved tree can be edited
by changing its parameters.
"""
from __future__ import annotations

import functools
import json
import os
import struct
from typing import Any

from OpenGLContext.loaders.gltf.writer import GLTFWriter, SceneNode
from OpenGLContext.scenegraph.appearance import Appearance
from OpenGLContext.scenegraph.imagedata import ImageDataTexture
from OpenGLContext.scenegraph.pbrmesh import PBRMesh
from OpenGLContext.scenegraph.physicalmaterial import PhysicalMaterial
from OpenGLContext.scenegraph.surfaces import pbr_material

from opengl_trees.build import GrownTree
from opengl_trees.document import FORMAT, DocumentError, TreeDocument
from opengl_trees.foliage import leaf_atlas
from opengl_trees.mesh import MeshArrays
from opengl_trees.textures import bark_maps

__all__ = ['tree_meshes', 'write_tree', 'tree_bytes', 'read_document', 'EXTRAS_KEY']

#: The key in a glTF document's ``extras`` that holds the tree document.
EXTRAS_KEY = 'opengl_trees'
#: Alpha below this is cut out of a leaf card.
LEAF_CUTOFF = 0.5
_GLB_MAGIC = 0x46546C67
_JSON_CHUNK = 0x4E4F534A


def _mesh(arrays: MeshArrays, appearance: Appearance) -> PBRMesh:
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


def tree_meshes(tree: GrownTree) -> list[PBRMesh]:
    """The tree's primitives with their materials: bark, then foliage where it has any.

    The materials are made once for each look (bark tone, leaf kind, seed) and shared by every mesh that wears it, so regrowing a tree does not
    redraw its textures.
    """
    parameters = tree.grove.parameters
    seed = tree.document.seed
    meshes = [_mesh(tree.bark, _bark_appearance(parameters.bark_tone, seed))]
    if tree.foliage.triangles:
        meshes.append(_mesh(tree.foliage,
                            _leaf_appearance(parameters.leaf_type, seed, parameters.leaf_spray)))
    return meshes


def _writer(tree: GrownTree) -> GLTFWriter:
    writer = GLTFWriter(generator='opengl_trees')
    writer.extras[EXTRAS_KEY] = tree.document.to_dict()
    writer.add_node(SceneNode(mesh=tree_meshes(tree), name='tree'))
    return writer


def tree_bytes(tree: GrownTree) -> bytes:
    """The tree as ``.glb`` bytes."""
    return _writer(tree).to_glb()


def write_tree(tree: GrownTree, path: str) -> bytes:
    """Write the tree as a ``.glb`` at ``path``; the bytes written."""
    return _writer(tree).write(path)


def _json_of(source: bytes) -> dict[str, Any]:
    if source[:4] == struct.pack('<I', _GLB_MAGIC):
        offset = 12
        while offset + 8 <= len(source):
            length, kind = struct.unpack_from('<II', source, offset)
            if kind == _JSON_CHUNK:
                return dict(json.loads(source[offset + 8:offset + 8 + length].decode('utf-8')))
            offset += 8 + length
        raise DocumentError('the glb has no JSON chunk')
    return dict(json.loads(source.decode('utf-8')))


def read_document(source: bytes | str | os.PathLike[str], dropped: list[str] | None = None
                  ) -> TreeDocument:
    """The tree document in a glTF file's ``extras``, from its bytes or its path.

    Raises :class:`~opengl_trees.document.DocumentError` for a file that does
    not carry one.
    """
    if not isinstance(source, bytes):
        with open(source, 'rb') as handle:
            source = handle.read()
    try:
        document = _json_of(source)
    except (ValueError, UnicodeDecodeError) as error:
        raise DocumentError('not a glTF file: %s' % error) from error
    extras = document.get('extras')
    if not isinstance(extras, dict) or EXTRAS_KEY not in extras:
        raise DocumentError('the file carries no %s document (%s)' % (FORMAT, EXTRAS_KEY))
    return TreeDocument.from_dict(extras[EXTRAS_KEY], dropped=dropped)
