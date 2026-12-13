"""A grown tree as a glTF file that carries the document it was grown from.

The file is an ordinary ``.glb``: one node, a mesh of two primitives (bark and
foliage cards) and their materials, which any glTF reader draws. The document
(parameters, site, seed) is in the file's ``extras["openglcontext_trees"]``,
which is where glTF puts what an application knows. :func:`read_document` reads
it back, and growing it again gives the same tree, so a saved tree can be edited
by changing its parameters.
"""
from __future__ import annotations

import json
import os
import struct
from typing import Any

from OpenGLContext.loaders.gltf.writer import GLTFWriter, SceneNode
from OpenGLContext.scenegraph.appearance import Appearance
from OpenGLContext.scenegraph.imagedata import ImageDataTexture
from OpenGLContext.scenegraph.pbrmesh import PBRMesh
from OpenGLContext.scenegraph.unlitmaterial import UnlitMaterial
from PIL import Image

from openglcontext_trees.build import GrownTree
from openglcontext_trees.document import FORMAT, DocumentError, TreeDocument
from openglcontext_trees.drawables import LEAF_CUTOFF, level_meshes, mesh_of, tree_meshes
from openglcontext_trees.impostor import (
    DEFAULT_SUPERSAMPLE,
    DEFAULT_TILE,
    DEFAULT_VIEWS,
    Impostor,
    bake_impostor,
    impostor_card,
)
from openglcontext_trees.lod import LodLevel, lod_levels

__all__ = ['tree_meshes', 'write_tree', 'tree_bytes', 'read_document', 'EXTRAS_KEY', 'EARLIER_EXTRAS_KEY', 'LOD_KEY',
           'tree_lod_bytes', 'write_tree_lod']

#: The key in a glTF document's ``extras`` that holds the tree document.
EXTRAS_KEY = 'openglcontext_trees'
#: The key under which files written before ``openglcontext_trees`` was the package's name hold the tree document.
EARLIER_EXTRAS_KEY = 'opengl_trees'
#: The key in a node's ``extras`` that holds what a level of detail is made of.
LOD_KEY = 'openglcontext_trees_lod'
_GLB_MAGIC = 0x46546C67
_JSON_CHUNK = 0x4E4F534A


def _writer(tree: GrownTree) -> GLTFWriter:
    writer = GLTFWriter(generator='openglcontext_trees')
    writer.extras[EXTRAS_KEY] = tree.document.to_dict()
    writer.add_node(SceneNode(mesh=tree_meshes(tree), name='tree'))
    return writer


def tree_bytes(tree: GrownTree) -> bytes:
    """The tree as ``.glb`` bytes."""
    return _writer(tree).to_glb()


def write_tree(tree: GrownTree, path: str) -> bytes:
    """Write the tree as a ``.glb`` at ``path``; the bytes written."""
    return _writer(tree).write(path)


def _impostor_mesh(impostor: Impostor) -> PBRMesh:
    """The card of an impostor, unlit and cut out, wearing its atlas."""
    material = UnlitMaterial(
        emissiveColor=(1.0, 1.0, 1.0), octahedralViews=impostor.views, octahedralHemi=impostor.hemi,
        emissiveTexture=ImageDataTexture(image=Image.fromarray(impostor.atlas, 'RGBA')))
    return mesh_of(impostor_card(impostor), Appearance(material=material, alphaMode='MASK', alphaCutoff=LEAF_CUTOFF))


def _lod_writer(tree: GrownTree, levels: list[LodLevel], impostor: Impostor | None,
                sidecar_stem: str | None) -> GLTFWriter:
    nodes = [SceneNode(mesh=level_meshes(level.bark, level.foliage, tree), name='lod%d' % index,
                       extras={LOD_KEY: {'triangles': level.triangles, 'share': level.share,
                                         'bark_sides': level.bark_sides}})
             for index, level in enumerate(levels)]
    coverage = [level.coverage for level in levels]
    if impostor is not None:
        nodes.append(SceneNode(mesh=_impostor_mesh(impostor), name='impostor',
                               extras={LOD_KEY: {'views': impostor.views, 'radius': impostor.radius}}))
        coverage.append(0.0)
    if sidecar_stem is not None:
        # The two coarsest levels are the ones always wanted, so they stay in the glb; the others are read
        # only when the tree is near enough to want them.
        for index, node in enumerate(nodes[:-2]):
            node.buffer = '%s.lod%d.bin' % (sidecar_stem, index)
    writer = GLTFWriter(generator='openglcontext_trees')
    writer.extras[EXTRAS_KEY] = tree.document.to_dict()
    writer.add_lod(nodes, coverage)
    return writer


def tree_lod_bytes(tree: GrownTree, levels: list[LodLevel] | None = None, impostor: Impostor | None = None) -> bytes:
    """The tree and its coarser levels as one ``.glb`` with every level inside it."""
    return _lod_writer(tree, levels if levels is not None else lod_levels(tree), impostor, None).to_glb()


def write_tree_lod(tree: GrownTree, path: str, levels: list[LodLevel] | None = None,
                   views: int = DEFAULT_VIEWS, tile: int = DEFAULT_TILE,
                   supersample: int = DEFAULT_SUPERSAMPLE, impostor: bool = True,
                   sidecars: bool = False) -> list[str]:
    """Write the tree as a chain of levels of detail ending in an octahedral impostor; the paths written.

    ``levels`` default to :func:`~openglcontext_trees.lod.lod_levels`. The impostor is baked with ``views`` by
    ``views`` pictures of ``tile`` pixels, or left out with ``impostor=False``. The file is read by
    readers that know ``MSFT_lod`` as the chain and by the others as its finest level, and it carries
    the tree's document as :func:`write_tree`'s does. With ``sidecars`` the levels but the two coarsest
    go in files beside the ``.glb`` that a reader opens when it needs them.
    """
    levels = levels if levels is not None else lod_levels(tree)
    baked = bake_impostor(tree, views=views, tile=tile, supersample=supersample) if impostor else None
    stem = os.path.splitext(os.path.basename(path))[0] if sidecars else None
    writer = _lod_writer(tree, levels, baked, stem)
    writer.write(path)
    directory = os.path.dirname(path) or '.'
    return [path] + [os.path.join(directory, name) for name in writer.external_buffers()]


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

    Raises :class:`~openglcontext_trees.document.DocumentError` for a file that does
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
    key = next((name for name in (EXTRAS_KEY, EARLIER_EXTRAS_KEY) if isinstance(extras, dict) and name in extras), None)
    if key is None:
        raise DocumentError('the file carries no %s document (%s)' % (FORMAT, EXTRAS_KEY))
    return TreeDocument.from_dict(extras[key], dropped=dropped)
