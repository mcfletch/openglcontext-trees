"""Trees at the ends of their ranges: a seedling, a two-hundred-year-old oak, every parameter at its limits."""
import time

import numpy as np
import pytest

from openglcontext_trees.build import grow
from openglcontext_trees.canopy import canopy_shadow, card_footprints
from openglcontext_trees.document import TreeDocument
from openglcontext_trees.editor.scene import TreeStage
from openglcontext_trees.environment import BIOMES, REGIONS, Environment, resolve
from openglcontext_trees.export import read_document, tree_bytes
from openglcontext_trees.growth import MAXIMUM_CELLS, Grove
from openglcontext_trees.parameters import LEAF_TYPES, PHYLLOTAXIS, controls
from openglcontext_trees.presets import PRESETS, preset

SUN = (-0.45, -0.8, -0.4)


def whole_pipeline(document, seasons=None):
    """Grow, mesh, shadow, put on the stage and save: every stage a tree goes through."""
    tree = grow(document, seasons)
    assert np.isfinite(tree.bark.positions).all() and np.isfinite(tree.foliage.positions).all()
    assert tree.bark.triangles > 0
    assert tree.bark.indices.max() < len(tree.bark.positions)
    if tree.foliage.triangles:
        assert tree.foliage.indices.max() < len(tree.foliage.positions)
        centres, areas = card_footprints(tree.foliage)
        canopy_shadow(centres, areas, SUN)
    TreeStage().show(tree)
    assert read_document(tree_bytes(tree)) == document
    return tree


@pytest.mark.parametrize('species', list(PRESETS))
@pytest.mark.parametrize('seasons', [1, 2])
def test_a_seedling_of_every_species_goes_through_the_whole_pipeline(species, seasons):
    tree = whole_pipeline(TreeDocument(preset(species)), seasons)
    assert tree.grove.skeleton.n >= 3


def test_a_seedling_is_a_stub_one_season_old():
    tree = grow(TreeDocument(preset('oak')), 1)
    sk = tree.grove.skeleton
    assert sk.n < 12 and sk['end'][:, 1].max() < 3.0


def test_a_tree_of_no_seasons_is_its_seedling_and_is_still_drawn():
    grove = Grove(preset('oak'), seed=1)
    assert grove.skeleton.n == 1
    from openglcontext_trees.build import build_meshes
    tree = build_meshes(TreeDocument(preset('oak')), grove)
    assert tree.bark.triangles > 0
    TreeStage().show(tree)


def test_a_two_hundred_year_old_oak_stays_within_bounds_of_time_and_memory():
    document = TreeDocument(preset('oak').changed(seasons=200), seed=1)
    started = time.perf_counter()
    tree = whole_pipeline(document)
    elapsed = time.perf_counter() - started
    sk = tree.grove.skeleton
    # shed wood is dropped from the arrays, so the rows kept are not the history of the tree
    assert sk.n < 100_000 and sk['alive'].sum() > 1000
    assert tree.bark.triangles < 800_000 and tree.foliage.triangles < 4_000_000
    assert elapsed < 90.0
    assert tree.grove.season == 200


def test_the_radii_of_an_old_tree_still_obey_the_pipe_model():
    grove = Grove(preset('oak').changed(seasons=100), seed=1)
    grove.grow(100)
    radii = grove.radii()
    parent = grove.skeleton['parent']
    attached = parent >= 0
    assert np.all(radii[parent[attached]] >= radii[attached] - 1e-9)
    assert radii.min() >= grove.parameters.tip_radius - 1e-9
    assert radii[0] > 0.2


CONTROLS = [(name, label, value) for name, c in controls().items() if name != 'seasons'
            for label, value in (('minimum', c.minimum), ('maximum', c.maximum))]


@pytest.mark.parametrize('name,label,value', CONTROLS, ids=['%s-%s' % (n, lb) for n, lb, _ in CONTROLS])
def test_every_parameter_at_either_end_of_its_range_grows_a_tree(name, label, value):
    base = preset('oak').changed(seasons=4)
    current = getattr(base, name)
    parameters = base.changed(**{name: int(value) if isinstance(current, int) else float(value)})
    tree = whole_pipeline(TreeDocument(parameters))
    assert int(np.prod(tree.grove.grid.shape)) <= MAXIMUM_CELLS * 1.1


@pytest.mark.parametrize('mode', PHYLLOTAXIS)
@pytest.mark.parametrize('leaf', LEAF_TYPES)
def test_every_arrangement_and_every_leaf_kind_goes_through_the_pipeline(mode, leaf):
    whole_pipeline(TreeDocument(preset('sugar maple').changed(seasons=4, phyllotaxis=mode, leaf_type=leaf)))


def test_every_parameter_at_its_minimum_at_once_and_at_its_maximum_at_once():
    for pick in (lambda c: c.minimum, lambda c: c.maximum):
        values = {name: (int(pick(c)) if isinstance(getattr(preset('oak'), name), int) else float(pick(c)))
                  for name, c in controls().items()}
        values['seasons'] = 3
        whole_pipeline(TreeDocument(preset('oak').changed(**values)))


def test_the_smallest_internode_in_the_largest_space_makes_a_coarser_grid_not_a_huge_one():
    parameters = preset('redwood').changed(internode_length=0.05, voxel_scale=0.5, height_limit=150.0,
                                           crown_limit=40.0, seasons=2)
    grove = Grove(parameters, seed=1)
    assert int(np.prod(grove.grid.shape)) <= MAXIMUM_CELLS * 1.1
    assert grove.grid.voxel > parameters.internode_length * parameters.voxel_scale


def test_every_site_extreme_for_every_species_resolves_and_grows():
    for site in (Environment(nutrients=0.0), Environment(nutrients=1.0),
                 Environment(region='Alpine', nutrients=0.0, wind=1.0),
                 Environment(region='Pacific Northwest', nutrients=1.0, wind=0.0)):
        for name in PRESETS:
            parameters = resolve(preset(name), site)
            reports = Grove(parameters, seed=1).grow(3)
            assert [report.season for report in reports] == [1, 2, 3]


def test_barren_rock_and_a_gale_grow_a_stunted_tree():
    pine = preset('pine').changed(seasons=14)
    rich = grow(TreeDocument(pine, Environment(nutrients=1.0)))
    bare = grow(TreeDocument(pine, Environment(region='Alpine', nutrients=0.0, wind=1.0)))

    def top(tree):
        sk = tree.grove.skeleton
        return sk['end'][sk['alive']][:, 1].max()

    assert top(bare) < top(rich) * 0.6
    assert bare.grove.skeleton.n < rich.grove.skeleton.n


@pytest.mark.parametrize('trees,spacing', [(2, 1.0), (9, 1.0), (9, 12.0), (30, 3.0)])
def test_stands_of_many_trees_packed_tight_or_far_apart_grow(trees, spacing):
    parameters = preset('sugar maple').changed(seasons=5, height_limit=10.0, crown_limit=4.0)
    tree = whole_pipeline(TreeDocument(parameters, trees=trees, spacing=spacing))
    assert len(tree.grove.roots) == trees


def test_every_region_and_biome_combination_grows():
    for region in REGIONS:
        for biome in ('', *BIOMES):
            parameters = resolve(preset('oak').changed(seasons=3), Environment(region=region, biome=biome))
            grove = Grove(parameters, seed=2)
            grove.grow(3)
            assert grove.season == 3 and np.isfinite(grove.skeleton['end']).all()
