"""A forest of hundreds of thousands of grown trees, chosen from and drawn by the engine's vegetation field."""
import json
import os
import time

import numpy as np
import pytest
from OpenGLContext.scenegraph.vegetation import VegetationField
from OpenGLContext.testing.glcontext import gl_available

from openglcontext_trees.build import grow
from openglcontext_trees.document import TreeDocument
from openglcontext_trees.forest import Measure, build_forest, load_forest, stand, tree_height
from openglcontext_trees.forest import main as forest_main
from openglcontext_trees.presets import preset
from openglcontext_trees.species import write_species

needs_gl = pytest.mark.skipif(not gl_available(), reason='no GL context can be made here')
SMALL = preset('sugar maple').changed(seasons=6, height_limit=8.0, crown_limit=4.0)
#: Trees in the forest the selection test chooses from: the order of the forest demo's.
HUNDREDS_OF_THOUSANDS = 300_000


def test_a_stand_keeps_every_tree_clear_of_the_others_by_a_fifth_of_the_spacing():
    ground = stand(1500, kinds=3, spacing=10.0, seed=1)
    assert ground.positions.shape == (1500, 3) and not ground.positions[:, 1].any()
    flat = ground.positions[:, [0, 2]]
    apart = np.linalg.norm(flat[:, None, :] - flat[None, :, :], axis=-1) + np.eye(len(flat)) * 1e9
    assert apart.min() >= 0.19 * 10.0, apart.min()
    assert set(np.unique(ground.kinds)) == {0, 1, 2}
    assert ground.extent == pytest.approx(10.0 * np.ceil(np.sqrt(1500)))


def test_a_stand_is_the_same_for_the_same_seed_and_differs_for_another():
    first, again, other = stand(100, 2, seed=4), stand(100, 2, seed=4), stand(100, 2, seed=5)
    assert np.array_equal(first.positions, again.positions) and np.array_equal(first.yaws, again.yaws)
    assert not np.array_equal(first.positions, other.positions)


def test_a_forest_needs_a_tree_and_a_kind_of_tree():
    with pytest.raises(ValueError, match='forest needs'):
        stand(0, 1)
    with pytest.raises(ValueError, match='forest needs'):
        stand(10, 0)


def test_a_stand_of_a_million_trees_is_made_in_a_fraction_of_a_second():
    started = time.perf_counter()
    ground = stand(1_000_000, 8)
    assert time.perf_counter() - started < 2.0
    assert len(ground.positions) == 1_000_000


def test_the_measure_reports_each_cost_and_what_was_drawn():
    measure = Measure(4, np.array([0.1, 0.2, 0.1, 3.0]), np.array([5.0, 6.0, 5.5, 9.0]), 2, 80, 2000, 410.0)
    lines = measure.summary()
    assert 'selection' in lines[0] and 'worst 3.0 ms' in lines[0]
    assert 'frame' in lines[1] and '80 near trees and 2000 cards' in lines[2] and '410 MB' in lines[3]


@pytest.fixture(scope='module')
def species_files(tmp_path_factory):
    """Three kinds of the same tree, written without an offscreen context."""
    directory = tmp_path_factory.mktemp('species')
    card = (np.full((8, 4, 4), 255, np.uint8), 0.5)
    kinds = []
    for seed in range(3):
        tree = grow(TreeDocument(SMALL, seed=seed))
        kinds.append(write_species(tree, str(directory), 'tree%d' % seed, card_picture=card).beside(str(directory)))
    return kinds, tree_height(tree)


def test_a_world_of_hundreds_of_thousands_of_trees_is_baked_mounted_and_chosen_from_in_milliseconds(
        species_files, tmp_path):
    from OpenGLContext_editor.bake.driver import bake_world
    from OpenGLContext_editor.bake.vegetation import VegetationLayer

    kinds, height = species_files
    ground = stand(HUNDREDS_OF_THOUSANDS, len(kinds), spacing=7.0)
    layer = VegetationLayer(ground.positions, np.full(len(ground.yaws), height, np.float32), kinds,
                            yaws=ground.yaws, species_id=ground.kinds)
    started = time.perf_counter()
    bake_world([layer], str(tmp_path))
    field = load_forest(str(tmp_path / 'tileset.json'))
    assert time.perf_counter() - started < 20.0
    assert field.tree_count == HUNDREDS_OF_THOUSANDS
    timings = []
    for step in range(30):
        at = (0.0, 1.7, -50.0 - 4.0 * step)
        begun = time.perf_counter()
        field.update(at)
        timings.append((time.perf_counter() - begun) * 1000.0)
    assert field.selections > 5, 'the camera moved far enough to choose again'
    assert np.median(timings) < 5.0, np.median(timings)
    assert max(timings) < 250.0, max(timings)


@needs_gl
def test_a_small_forest_is_walked_and_drawn_in_an_offscreen_context(tmp_path, capsys):
    status = forest_main(['--species', 'sugar maple', '--seasons', '6', '--count', '600', '--variants', '2',
                          '--spacing', '9', '--benchmark', '8', '--picture', str(tmp_path / 'walk.png')])
    printed = capsys.readouterr().out
    assert status == 0, printed
    assert '600 trees of 2 kinds' in printed and 'selection:' in printed and 'frame:' in printed
    from PIL import Image
    picture = np.asarray(Image.open(tmp_path / 'walk.png').convert('RGB')).astype(int)
    assert (picture[..., 1] > picture[..., 0] + 15).mean() > 0.02, 'ground and leaves are in the frame'


@needs_gl
def test_the_forest_is_baked_as_a_world_and_mounted_as_the_engine_mounts_one(tmp_path):
    document = TreeDocument(SMALL, seed=3, species='sugar maple')
    forest = build_forest(document, 200, 2, str(tmp_path), near_triangles=3000)
    assert os.path.exists(forest.tileset) and len(forest.heights) == 2 and forest.ground.kinds.max() == 1
    assert os.path.exists(tmp_path / 'world' / 'trees.npz') and os.path.isdir(tmp_path / 'world' / 'trees')
    field = load_forest(forest.tileset)
    assert isinstance(field, VegetationField) and field.tree_count == 200
    assert len(field.species) == 2 and field.species[0].name != field.species[1].name
    assert all(os.path.exists(entry.mesh) for entry in field.species), 'the species are copied into the world'


def test_a_world_with_no_forest_is_refused(tmp_path):
    tileset = tmp_path / 'tileset.json'
    tileset.write_text(json.dumps({
        'asset': {'version': '1.1'}, 'geometricError': 10.0,
        'root': {'boundingVolume': {'box': [0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 1]}, 'geometricError': 0.0}}))
    with pytest.raises(ValueError, match='carries no forest'):
        load_forest(str(tileset))
