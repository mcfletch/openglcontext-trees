"""The scene round the tree."""
import numpy as np
import pytest

from openglcontext_trees.build import grow
from openglcontext_trees.document import TreeDocument
from openglcontext_trees.editor.scene import EMPTY_BOX, TreeStage
from openglcontext_trees.presets import preset

SMALL = preset('sugar maple').changed(seasons=5, height_limit=8.0, crown_limit=4.0)


@pytest.fixture(scope='module')
def tree():
    return grow(TreeDocument(SMALL, seed=2))


def test_an_empty_stage_has_a_box_to_frame():
    stage = TreeStage()
    assert stage.box() == EMPTY_BOX and not stage.tree_group.children


def test_showing_a_tree_puts_its_bark_and_foliage_in_the_scene(tree):
    stage = TreeStage()
    stage.show(tree)
    assert len(stage.tree_group.children) == 2
    stage.show(None)
    assert not stage.tree_group.children


def test_the_box_holds_the_tree_and_the_scale_figures_but_not_the_whole_ground(tree):
    stage = TreeStage()
    stage.show(tree)
    low, high = stage.box()
    sk = tree.grove.skeleton
    end = sk['end'][sk['alive']]
    assert high[1] >= end[:, 1].max() and np.all(np.array(low) <= end.min(axis=0))
    reach = max(abs(end[:, 0]).max(), abs(end[:, 2]).max())
    assert high[0] > reach + 1.0
    assert high[0] < reach + 10.0


def test_the_figures_stand_beside_the_tree_and_the_ruler_is_taller_than_it(tree):
    stage = TreeStage()
    stage.show(tree)
    ruler, person = stage.figures.children
    assert ruler.translation[0] > person.translation[0] > 0.0


def test_showing_again_keeps_the_ground_and_figures_when_the_tree_is_the_same_size(tree):
    stage = TreeStage()
    stage.show(tree)
    ground, figures = stage.ground.children, stage.figures.children
    stage.show(tree)
    assert stage.ground.children is ground or stage.ground.children == ground
    assert stage.figures.children is figures


def test_the_grid_and_the_scale_figures_can_each_be_taken_away(tree):
    stage = TreeStage()
    stage.show(tree)
    assert stage.grid_shown and stage.figures_shown
    from OpenGLContext.multiview.grid import Grid

    def present(kind):
        return any(isinstance(child, kind) for child in stage.root.children)

    assert present(Grid) and stage.figures in stage.root.children
    stage.set_grid(False)
    assert not present(Grid) and stage.figures in stage.root.children
    stage.set_figures(False)
    assert stage.figures not in stage.root.children
    stage.set_grid(True)
    stage.set_figures(True)
    assert present(Grid) and stage.figures in stage.root.children


def test_leaf_cards_cast_no_shadow_but_the_bark_does_and_the_canopy_shades_the_ground(tree):
    stage = TreeStage()
    stage.show(tree)
    bark, leaves = stage.tree_group.children
    assert bark.castShadow and not leaves.castShadow
    assert len(stage.canopy.children) == 1 and not stage.canopy.children[0].castShadow
    assert not any(child.castShadow for figure in stage.figures.children for child in figure.children)


def test_a_tree_without_leaves_leaves_the_ground_unshaded():
    from openglcontext_trees.build import grow

    bare = grow(TreeDocument(SMALL.changed(leaves_per_node=0), seed=2))
    stage = TreeStage()
    stage.show(bare)
    assert not stage.canopy.children
