"""The document the editor edits and a glTF file carries."""
import numpy as np
import pytest

from openglcontext_trees import __version__
from openglcontext_trees.build import GrownTree, build_meshes, grow, new_grove
from openglcontext_trees.document import FORMAT, DocumentError, TreeDocument, planting
from openglcontext_trees.environment import Environment
from openglcontext_trees.presets import preset

SMALL = preset('sugar maple').changed(seasons=6, height_limit=8.0, crown_limit=4.0)


def test_a_document_round_trips_through_its_dictionary_form():
    document = TreeDocument(SMALL, Environment(region='Japan', nutrients=0.3), seed=9, trees=3,
                            spacing=4.0, species='sugar maple')
    data = document.to_dict()
    assert data['format'] == FORMAT and data['generator'] == __version__
    assert TreeDocument.from_dict(data) == document


def test_a_dictionary_of_something_else_is_refused():
    with pytest.raises(DocumentError, match='openglcontext_trees'):
        TreeDocument.from_dict({'format': 'other'})
    with pytest.raises(DocumentError, match='version'):
        TreeDocument.from_dict({'format': FORMAT, 'version': 99})


def test_a_later_versions_unknown_parameters_are_dropped_and_listed():
    data = TreeDocument(SMALL).to_dict()
    data['parameters']['from_later'] = 1
    dropped: list[str] = []
    document = TreeDocument.from_dict(data, dropped=dropped)
    assert dropped == ['parameters.from_later'] and document.parameters == SMALL


def test_the_site_is_applied_to_the_parameters_that_grow_the_tree():
    poor = TreeDocument(SMALL, Environment(nutrients=0.1))
    assert poor.resolved().alpha < SMALL.alpha
    assert TreeDocument(SMALL).resolved() == SMALL


def test_a_stand_is_planted_apart_with_the_first_tree_at_the_origin():
    spots = planting(7, 4.0)
    assert spots[0] == (0.0, 0.0) and len(spots) == 7
    points = np.array(spots)
    gaps = np.linalg.norm(points[:, None] - points[None], axis=2) + np.eye(7) * 1e9
    assert gaps.min() > 2.5
    assert planting(1, 4.0) == [(0.0, 0.0)]


def test_the_trees_of_a_document_are_planted_where_it_says():
    grove = new_grove(TreeDocument(SMALL, trees=3, spacing=5.0))
    assert len(grove.roots) == 3
    assert grove.skeleton['base'][1].tolist()[1] == 0.0


def test_growing_a_document_gives_its_meshes():
    tree = grow(TreeDocument(SMALL, seed=3))
    assert isinstance(tree, GrownTree)
    assert tree.grove.season == SMALL.seasons
    assert tree.bark.triangles > 0 and tree.foliage.triangles > 0
    assert len(tree.radii) == tree.grove.skeleton.n


def test_the_same_document_grows_the_same_tree():
    a, b = grow(TreeDocument(SMALL, seed=3)), grow(TreeDocument(SMALL, seed=3))
    assert np.array_equal(a.bark.positions, b.bark.positions)
    assert np.array_equal(a.foliage.positions, b.foliage.positions)


def test_meshes_can_be_rebuilt_part_way_through_the_growing():
    document = TreeDocument(SMALL, seed=3)
    grove = new_grove(document)
    grove.grow(2)
    early = build_meshes(document, grove)
    grove.grow(3)
    later = build_meshes(document, grove)
    assert later.bark.triangles > early.bark.triangles


def test_seasons_given_override_those_in_the_parameters():
    tree = grow(TreeDocument(SMALL, seed=3), seasons=2)
    assert tree.grove.season == 2


def test_the_time_of_year_travels_with_the_document_and_defaults_to_summer():
    from openglcontext_trees.seasons import SEASON_TIMES

    document = TreeDocument(SMALL, time_of_year=0.8)
    assert TreeDocument.from_dict(document.to_dict()).time_of_year == 0.8
    older = document.to_dict()
    del older['time_of_year']
    assert TreeDocument.from_dict(older).time_of_year == SEASON_TIMES['summer']
    with pytest.raises(DocumentError, match='time_of_year'):
        TreeDocument(SMALL, time_of_year=float('nan'))


def test_a_deciduous_tree_has_no_leaves_in_winter_and_an_evergreen_keeps_them():
    bare = grow(TreeDocument(SMALL, seed=3, time_of_year=0.0))
    leaved = grow(TreeDocument(SMALL, seed=3, time_of_year=0.42))
    assert bare.foliage.triangles == 0 and leaved.foliage.triangles > 0
    assert np.array_equal(bare.bark.positions, leaved.bark.positions)
    pine = preset('pine').changed(seasons=4)
    assert grow(TreeDocument(pine, seed=3, time_of_year=0.0)).foliage.triangles > 0


def test_the_health_of_a_tree_travels_with_the_document_and_defaults_to_well():
    document = TreeDocument(SMALL, health=0.4)
    assert TreeDocument.from_dict(document.to_dict()).health == 0.4
    older = document.to_dict()
    del older['health']
    assert TreeDocument.from_dict(older).health == 1.0
    with pytest.raises(DocumentError, match='health'):
        TreeDocument(SMALL, health=1.5)


def test_a_sick_tree_has_sparser_foliage_and_the_same_wood():
    well = grow(TreeDocument(SMALL, seed=3))
    sick = grow(TreeDocument(SMALL, seed=3, health=0.3))
    assert sick.foliage.triangles < well.foliage.triangles
    assert np.array_equal(sick.bark.positions, well.bark.positions)
