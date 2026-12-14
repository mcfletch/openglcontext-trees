"""A tree as the files the engine's vegetation field draws a species from."""
import json
import os

import numpy as np
import pytest
from OpenGLContext.scenegraph.vegetation.field import FOLIAGE_KEYS, SOLID_KEYS, TreeSpecies
from OpenGLContext.testing.glcontext import gl_available
from PIL import Image

from openglcontext_trees.build import grow
from openglcontext_trees.document import TreeDocument
from openglcontext_trees.presets import preset
from openglcontext_trees.species import write_species

needs_gl = pytest.mark.skipif(not gl_available(), reason='no GL context can be made here')


@pytest.fixture(scope='module')
def tree():
    return grow(TreeDocument(preset('linden').changed(seasons=8, height_limit=7.0, crown_limit=3.0), seed=2))


@pytest.fixture(scope='module')
def written(tree, tmp_path_factory):
    directory = tmp_path_factory.mktemp('species')
    return write_species(tree, str(directory), 'linden', card=32, near_triangles=10**9), directory


@needs_gl
def test_the_species_names_files_that_exist_beside_it(written):
    species, directory = written
    assert isinstance(species, TreeSpecies) and species.name == 'linden'
    for name in (species.mesh, species.solidTexture, species.foliageTexture, species.impostor):
        assert os.path.exists(os.path.join(directory, name)), name


@needs_gl
def test_the_mesh_holds_the_bark_and_the_foliage_under_the_keys_the_field_reads(written, tree):
    species, directory = written
    with np.load(os.path.join(directory, species.mesh)) as arrays:
        for keys, expected in ((SOLID_KEYS, tree.bark), (FOLIAGE_KEYS, tree.foliage)):
            positions, normals, uvs, indices = (arrays[key] for key in keys)
            assert len(positions) == len(normals) == len(uvs) == len(expected.positions)
            assert positions[:, 1].max() <= 1.0 + 1e-6, 'one unit tall: the field scales it by the tree height'
            assert len(indices) == len(expected.indices)
            assert positions.dtype == np.float32 and indices.max() < len(positions)


@needs_gl
@needs_gl
def test_the_wood_or_the_leaves_reach_one_unit_up(written):
    species, directory = written
    with np.load(os.path.join(directory, species.mesh)) as arrays:
        top = max(arrays[SOLID_KEYS[0]][:, 1].max(), arrays[FOLIAGE_KEYS[0]][:, 1].max())
    assert top == pytest.approx(1.0)


@needs_gl
def test_the_foliage_texture_carries_the_leaf_colour_the_cards_had_as_vertex_colours(written):
    species, directory = written
    leaf = np.asarray(Image.open(os.path.join(directory, species.foliageTexture)).convert('RGBA')).astype(float)
    weight = leaf[..., 3]
    colour = (leaf[..., :3] * weight[..., None]).sum(axis=(0, 1)) / weight.sum()
    assert colour[1] > colour[0] and colour[1] > colour[2], colour


@needs_gl
def test_the_card_is_as_wide_as_the_picture_is_and_the_species_reads_back_from_its_json(written):
    species, directory = written
    with Image.open(os.path.join(directory, species.impostor)) as card:
        assert species.cardWidth == pytest.approx(card.width / card.height, rel=1e-3)
    with open(os.path.join(directory, 'linden.json')) as handle:
        again = TreeSpecies.from_json(json.load(handle)).beside(str(directory))
    assert again.name == 'linden' and again.mesh == os.path.join(str(directory), species.mesh)


@needs_gl
def test_the_near_mesh_is_within_the_triangle_budget_asked(tree, tmp_path):
    species = write_species(tree, str(tmp_path), 'linden', card=16, near_triangles=3000)
    with np.load(tmp_path / species.mesh) as arrays:
        triangles = (len(arrays[SOLID_KEYS[3]]) + len(arrays[FOLIAGE_KEYS[3]])) // 3
        top = max(arrays[SOLID_KEYS[0]][:, 1].max(), arrays[FOLIAGE_KEYS[0]][:, 1].max())
    assert 1500 < triangles < 4500, triangles
    assert top == pytest.approx(1.0, abs=0.05), 'the coarser mesh stands as tall as the tree'


def test_write_level_writes_one_unit_tall_arrays_of_the_level_it_is_given(tree, tmp_path):
    from openglcontext_trees.lod import level_within
    from openglcontext_trees.species import tree_height, write_level

    level = level_within(tree, 400, 3)
    path = str(tmp_path / 'level.npz')
    write_level(tree, level, path)
    with np.load(path) as arrays:
        assert len(arrays[SOLID_KEYS[3]]) == len(level.bark.indices)
        assert len(arrays[FOLIAGE_KEYS[3]]) == len(level.foliage.indices)
        assert arrays[SOLID_KEYS[0]][:, 1].max() == pytest.approx(level.bark.positions[:, 1].max() / tree_height(tree), rel=1e-5)


@needs_gl
def test_the_empty_texels_of_the_leaf_picture_carry_the_leaf_colour(written):
    species, directory = written
    picture = np.asarray(Image.open(os.path.join(directory, species.foliageTexture)).convert('RGBA'))
    empty = picture[..., 3] == 0
    assert empty.any()
    assert picture[empty][:, :3].sum(axis=1).min() > 0, 'a texture filter would mix black into every leaf'
