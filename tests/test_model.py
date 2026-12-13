"""The editor's state: what changes the document, and how a change is grown."""
import numpy as np
import pytest

from openglcontext_trees.document import TreeDocument
from openglcontext_trees.editor.model import EditorModel
from openglcontext_trees.environment import Environment
from openglcontext_trees.parameters import ParameterError
from openglcontext_trees.presets import preset

SMALL = preset('sugar maple').changed(seasons=5, height_limit=8.0, crown_limit=4.0)


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


def model(**kwargs):
    clock = Clock()
    return EditorModel(TreeDocument(SMALL, species='sugar maple'), clock=clock, **kwargs), clock


def settle(editor, clock, budget=100.0):
    editor.tick(budget)
    return editor.tree


def test_a_new_model_has_nothing_grown_until_it_is_ticked():
    editor, clock = model()
    assert editor.tree is None and editor.growing
    assert settle(editor, clock) is not None
    assert not editor.growing and editor.tree.grove.season == 5


def test_changing_a_parameter_changes_the_document_and_grows_again():
    editor, clock = model()
    settle(editor, clock)
    first = editor.tree.bark.positions.copy()
    editor.set_parameter('branching_angle', 80.0)
    assert editor.document.parameters.branching_angle == 80.0 and editor.growing
    settle(editor, clock)
    assert not np.array_equal(first, editor.tree.bark.positions)


def test_an_out_of_range_value_is_refused_and_leaves_the_document_alone():
    editor, _ = model()
    with pytest.raises(ParameterError):
        editor.set_parameter('alpha', 99.0)
    assert editor.document.parameters == SMALL


def test_raising_the_seasons_carries_on_growing_the_same_tree():
    editor, clock = model()
    settle(editor, clock)
    grove = editor.tree.grove
    editor.set_parameter('seasons', 8)
    settle(editor, clock)
    assert editor.tree.grove is grove and grove.season == 8


def test_lowering_the_seasons_grows_the_tree_again_from_seed():
    editor, clock = model()
    settle(editor, clock)
    grove = editor.tree.grove
    editor.set_parameter('seasons', 3)
    settle(editor, clock)
    assert editor.tree.grove is not grove and editor.tree.grove.season == 3


def test_a_species_replaces_the_parameters_and_keeps_the_site_and_seed():
    editor, clock = model()
    editor.set_environment(nutrients=0.2)
    editor.set_seed(7)
    editor.set_species('pine')
    assert editor.document.species == 'pine'
    assert editor.document.parameters == preset('pine')
    assert editor.document.environment.nutrients == 0.2 and editor.document.seed == 7


def test_the_site_trees_and_seed_each_regrow_the_tree():
    editor, clock = model()
    for change in (lambda: editor.set_environment(region='Japan'), lambda: editor.set_trees(2),
                   lambda: editor.set_seed(11), lambda: editor.set_spacing(6.0)):
        settle(editor, clock)
        change()
        assert editor.growing


def test_a_tick_stops_at_its_budget_and_the_next_carries_on():
    editor, clock = model()

    class Slow(Clock):
        def __call__(self):
            self.now += 1.0
            return self.now

    editor = EditorModel(TreeDocument(SMALL), clock=Slow())
    editor.tick(2.5)
    assert editor.growing and 0 < editor.tree.grove.season < 5
    for _ in range(10):
        editor.tick(2.5)
    assert not editor.growing


def test_animation_adds_one_season_each_interval():
    editor, clock = model(season_interval=0.5)
    editor.set_animate(True)
    editor.tick(10.0)
    assert editor.tree.grove.season == 1
    clock.now += 0.2
    editor.tick(10.0)
    assert editor.tree.grove.season == 1
    clock.now += 0.4
    editor.tick(10.0)
    assert editor.tree.grove.season == 2


def test_listeners_hear_what_changed():
    editor, clock = model()
    heard = []
    editor.listen(heard.append)
    editor.set_parameter('alpha', 3.0)
    editor.set_species('oak')
    editor.set_seed(2)
    assert heard == ['parameters', 'species', 'seed']
    settle(editor, clock)
    assert heard[-1] == 'tree'


def test_a_document_can_be_loaded_whole():
    editor, clock = model()
    document = TreeDocument(preset('oak').changed(seasons=4, height_limit=8.0, crown_limit=4.0),
                            Environment(region='Japan'), seed=3, trees=2, species='oak')
    editor.load(document)
    assert editor.document == document and editor.growing
    settle(editor, clock)
    assert len(editor.tree.grove.roots) == 2


def test_a_whole_number_parameter_takes_a_slider_value_as_the_nearest_integer():
    editor, _ = model()
    editor.set_parameter('max_shoot', 4.0000001)
    assert editor.document.parameters.max_shoot == 4
    assert isinstance(editor.document.parameters.max_shoot, int)
    editor.set_parameter('phyllotaxis', 'whorl')
    assert editor.document.parameters.phyllotaxis == 'whorl'


def test_changing_the_time_of_year_meshes_the_leaves_again_without_regrowing_the_tree():
    editor, clock = model()
    settle(editor, clock)
    grove = editor.tree.grove
    summer = editor.tree.foliage.triangles
    editor.set_time_of_year(0.0)
    assert editor.growing
    settle(editor, clock)
    assert editor.tree.grove is grove and editor.tree.foliage.triangles == 0
    editor.set_time_of_year(0.42)
    settle(editor, clock)
    assert editor.tree.grove is grove and editor.tree.foliage.triangles == summer


def test_changing_the_health_meshes_the_leaves_again_without_regrowing_the_tree():
    editor, clock = model()
    settle(editor, clock)
    grove = editor.tree.grove
    leaves = editor.tree.foliage.triangles
    editor.set_health(0.3)
    settle(editor, clock)
    assert editor.tree.grove is grove and editor.tree.foliage.triangles < leaves


def test_the_model_shows_the_tree_at_the_level_of_detail_chosen():
    editor, clock = model()
    full = settle(editor, clock)
    assert editor.shown() is full and editor.lod_level == 0
    editor.set_lod_level(2)
    coarse = editor.shown()
    assert coarse is not full
    assert coarse.bark.triangles + coarse.foliage.triangles < 0.2 * (full.bark.triangles + full.foliage.triangles)
    assert coarse.grove is full.grove, 'the same tree, in fewer triangles'


def test_choosing_a_level_tells_the_listeners_and_does_not_regrow_the_tree():
    editor, clock = model()
    full = settle(editor, clock)
    heard = []
    editor.listen(heard.append)
    editor.set_lod_level(1)
    assert heard == ['lod'] and not editor.growing and editor.tree is full


def test_a_level_beyond_the_last_is_the_last_and_the_levels_are_described():
    editor, clock = model()
    settle(editor, clock)
    editor.set_lod_level(99)
    assert editor.lod_level == len(editor.levels()) - 1
    summary = editor.lod_summary()
    assert 'level 0' in summary and 'triangles' in summary


def test_the_levels_are_made_again_for_a_tree_grown_again():
    editor, clock = model()
    first = settle(editor, clock)
    before = editor.levels()
    editor.set_seed(7)
    second = settle(editor, clock)
    assert second is not first and editor.levels() is not before
