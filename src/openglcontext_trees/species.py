"""A grown tree as a species of the engine's vegetation field.

``VegetationField`` draws a forest from :class:`~OpenGLContext.scenegraph.vegetation.field.TreeSpecies`:
the near tree as a ``.npz`` of named arrays (the wood, and the cards the leaves are on), a texture
for each, and the card the tree becomes at a distance. :func:`write_species` writes those files for a
grown tree and the species that names them.

The field scales each tree by its height in metres, so the near mesh is written one unit tall and the
caller says how tall each tree stands. The field's meshes carry no vertex colours, so the leaf texture is the leaf picture painted in the
tree's own leaf colour.
"""
from __future__ import annotations

import json
import os
from typing import Any

import numpy as np
from OpenGLContext.atomicfiles import staged_file
from OpenGLContext.scenegraph.vegetation.field import FOLIAGE_KEYS, SOLID_KEYS, TreeSpecies
from PIL import Image

from openglcontext_trees.build import GrownTree
from openglcontext_trees.foliage import bluish, leaf_atlas, tone_colours
from openglcontext_trees.impostor import DEFAULT_CARD, bake_card, bleed_picture
from openglcontext_trees.lod import LodLevel, level_within
from openglcontext_trees.mesh import MeshArrays
from openglcontext_trees.textures import bark_maps

__all__ = ['write_species', 'write_level', 'tree_height', 'DEFAULT_NEAR_TRIANGLES']

#: The triangles of a species' near mesh, which the field draws once for every tree within its near radius.
DEFAULT_NEAR_TRIANGLES = 8000
#: The brightness the leaf picture is painted at, matching the mid-crown card of the tree's own meshes.
LEAF_BRIGHTNESS = 1.15


def _arrays(keys: tuple[str, ...], mesh: MeshArrays, height: float) -> dict[str, np.ndarray]:
    positions, normals, texcoords, indices = keys
    return {positions: (mesh.positions / height).astype(np.float32), normals: mesh.normals.astype(np.float32),
            texcoords: mesh.texcoords.astype(np.float32), indices: mesh.indices.astype(np.uint32)}


def _leaf_picture(tree: GrownTree) -> Image.Image:
    parameters = tree.grove.parameters
    atlas = np.asarray(leaf_atlas(parameters.leaf_type, seed=tree.document.seed, spray=parameters.leaf_spray)
                       .convert('RGBA')).astype(float)
    tint = np.clip(bluish(tone_colours(np.array([parameters.leaf_tone])), parameters.leaf_blue)[0] * LEAF_BRIGHTNESS,
                   0.0, 1.0)
    painted = atlas.copy()
    painted[..., :3] = np.clip(atlas[..., :3] * tint[None, None, :], 0.0, 255.0)
    return Image.fromarray(bleed_picture(painted.astype(np.uint8)), 'RGBA')


def tree_height(tree: GrownTree) -> float:
    """The height in metres of the highest wood or leaf of ``tree``, which a species file's arrays are divided by."""
    return float(max(tree.bark.positions[:, 1].max(), tree.foliage.positions[:, 1].max(initial=0.0), 1e-3))


def write_level(tree: GrownTree, level: LodLevel, path: str) -> None:
    """Write ``level`` of ``tree`` to the ``.npz`` file ``path`` as a species' mesh: the wood and the leaf cards, one unit tall.

    The arrays are named as :class:`~OpenGLContext.scenegraph.vegetation.field.TreeSpecies` reads them. The height is the
    whole tree's (:func:`tree_height`), so every level of a tree is the same size.
    """
    height = tree_height(tree)
    arrays: dict[str, Any] = {**_arrays(SOLID_KEYS, level.bark, height), **_arrays(FOLIAGE_KEYS, level.foliage, height)}
    with staged_file(path) as handle:
        np.savez_compressed(handle, **arrays)


def write_species(tree: GrownTree, directory: str, name: str, card: int = DEFAULT_CARD,
                  near_triangles: int = DEFAULT_NEAR_TRIANGLES,
                  card_picture: tuple[np.ndarray, float] | None = None) -> TreeSpecies:
    """Write ``tree`` into ``directory`` as the files of a species called ``name``; the species, files beside it.

    Writes ``<name>.npz`` (the near tree), ``<name>_bark.png``, ``<name>_leaf.png``, ``<name>_card.png`` (the
    tree seen from the side, ``card`` pixels along its longer side) and ``<name>.json``, the species as a
    baked world carries one. The species names the files as given here, relative to ``directory``.

    The near mesh is the level of the tree with about ``near_triangles`` triangles
    (:func:`~openglcontext_trees.lod.level_within`): the field draws it for every tree within its near radius,
    so a forest of hundreds of thousands of trees has some hundreds of them on screen at a time.
    ``card_picture`` is a card already made, as :func:`~openglcontext_trees.impostor.bake_card` returns it, which
    spares a species the offscreen context.
    """
    os.makedirs(directory, exist_ok=True)
    mesh = '%s.npz' % name
    write_level(tree, level_within(tree, near_triangles), os.path.join(directory, mesh))
    parameters = tree.grove.parameters
    bark = np.clip(bark_maps(parameters.bark_tone, seed=tree.document.seed).base * 255.0, 0, 255).astype(np.uint8)
    Image.fromarray(bark, 'RGB').save(os.path.join(directory, '%s_bark.png' % name))
    _leaf_picture(tree).save(os.path.join(directory, '%s_leaf.png' % name))
    picture, width = card_picture if card_picture is not None else bake_card(tree, size=card)
    Image.fromarray(picture, 'RGBA').save(os.path.join(directory, '%s_card.png' % name))
    species = TreeSpecies(name=name, mesh=mesh, solidTexture='%s_bark.png' % name,
                          foliageTexture='%s_leaf.png' % name, impostor='%s_card.png' % name, cardWidth=width)
    with staged_file(os.path.join(directory, '%s.json' % name), 'w', encoding='utf-8') as handle:
        json.dump(species.to_json(), handle, indent=2)
    return species
