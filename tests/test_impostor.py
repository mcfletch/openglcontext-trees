"""The octahedral impostor of a tree, baked by an offscreen engine context."""
import os
import subprocess
import sys
import textwrap

import numpy as np
import pytest
from OpenGLContext.scenegraph import octahedral
from OpenGLContext.testing.glcontext import gl_available

from openglcontext_trees.build import grow
from openglcontext_trees.document import TreeDocument
from openglcontext_trees.impostor import (
    Impostor,
    bake_card,
    bake_impostor,
    impostor_card,
    view_frames,
)
from openglcontext_trees.presets import preset

VIEWS, TILE = 3, 16
needs_gl = pytest.mark.skipif(not gl_available(), reason='no GL context can be made here')


@pytest.fixture(scope='module')
def tree():
    return grow(TreeDocument(preset('linden').changed(seasons=9, height_limit=8.0, crown_limit=4.0), seed=2))


@pytest.fixture(scope='module')
def baked(tree):
    return bake_impostor(tree, views=VIEWS, tile=TILE, supersample=16)


def test_the_camera_frames_are_perpendicular_and_up_is_toward_the_sky():
    directions = np.asarray(octahedral.view_directions(4, True))
    right, up, aim = view_frames(directions, rise=3.0)
    assert np.allclose(np.einsum('ij,ij->i', right, directions), 0.0, atol=1e-9)
    assert np.allclose(np.einsum('ij,ij->i', right, up), 0.0, atol=1e-9)
    assert np.all(up[:, 1] >= -1e-9), 'the picture is upright for a hemisphere of views'
    assert np.allclose(aim, up * 3.0)


@needs_gl
def test_the_atlas_holds_a_square_of_views_of_the_size_asked(baked):
    assert isinstance(baked, Impostor)
    assert baked.atlas.shape == (VIEWS * TILE, VIEWS * TILE, 4) and baked.atlas.dtype == np.uint8
    assert baked.views == VIEWS and baked.hemi


@needs_gl
def test_every_view_shows_the_tree_and_leaves_its_surround_empty(baked):
    for row in range(VIEWS):
        for column in range(VIEWS):
            x, y = octahedral.tile_origin(row, column, VIEWS * TILE, VIEWS)
            alpha = baked.atlas[y:y + TILE, x:x + TILE, 3]
            assert 0.03 < (alpha > 0).mean() < 0.9, (row, column)
            assert alpha[0, 0] == 0 or alpha[-1, -1] == 0


@needs_gl
def test_the_tree_is_green_where_it_has_leaves(baked):
    weight = baked.atlas[..., 3].astype(float)
    colour = (baked.atlas[..., :3] * weight[..., None]).sum(axis=(0, 1)) / weight.sum()
    assert colour[1] > colour[2] and colour[1] > 0.9 * colour[0], colour


@needs_gl
def test_the_card_is_a_square_the_size_of_the_radius_standing_rise_up(baked):
    card = impostor_card(baked)
    assert card.triangles == 2
    assert np.ptp(card.positions[:, 0]) == pytest.approx(2.0 * baked.radius)
    assert card.positions[:, 1].mean() == pytest.approx(baked.rise)
    assert np.all(card.positions[:, 2] == 0.0)


def test_an_atlas_that_does_not_divide_into_whole_views_is_refused(tree):
    with pytest.raises(ValueError, match='views'):
        bake_impostor(tree, views=8, tile=4)


def test_the_cards_top_edge_shows_the_pictures_first_row(baked):
    card = impostor_card(baked)
    top = card.positions[:, 1] > baked.rise
    assert np.all(card.texcoords[top][:, 1] == 0.0) and np.all(card.texcoords[~top][:, 1] == 1.0)


BOUNDED = textwrap.dedent('''
    from openglcontext_trees.build import grow
    from openglcontext_trees.document import TreeDocument
    from openglcontext_trees.impostor import bake_impostor
    from openglcontext_trees.presets import preset

    tree = grow(TreeDocument(preset('linden').changed(seasons=6, height_limit=6.0, crown_limit=3.0), seed=2))
    baked = bake_impostor(tree, views=2, tile=16, supersample=4)
    print('baked', baked.atlas.shape, flush=True)
''')


@needs_gl
def test_a_bake_in_a_program_run_for_a_few_frames_still_draws_every_view(tmp_path):
    environment = dict(os.environ, LIBGL_ALWAYS_SOFTWARE='1', OPENGLCONTEXT_AUTO_EXIT_FRAMES='2',
                       OPENGLCONTEXT_AUTO_EXIT_CAPTURE_DIR=str(tmp_path), OPENGLCONTEXT_HIDDEN='1')
    done = subprocess.run([sys.executable, '-c', BOUNDED], env=environment, capture_output=True, text=True,
                          timeout=240, cwd=str(tmp_path))
    assert 'baked (32, 32, 4)' in done.stdout, done.stderr[-1500:]


@needs_gl
def test_a_card_is_the_tree_alone_cropped_to_its_edges(tree):
    picture, aspect = bake_card(tree, size=32, supersample=16)
    assert picture.shape[2] == 4 and picture.dtype == np.uint8
    assert aspect == pytest.approx(picture.shape[1] / picture.shape[0])
    assert (picture[0, :, 3] > 0).any() and (picture[:, 0, 3] > 0).any(), 'touching the crop on every side'
    assert (picture[-1, :, 3] > 0).any() and (picture[:, -1, 3] > 0).any()
    assert 0.3 < aspect < 3.0


def test_bleed_fills_every_empty_texel_with_the_colour_of_a_covered_one():
    from openglcontext_trees.impostor import _bleed

    colour = np.zeros((9, 9, 3))
    covered = np.zeros((9, 9), bool)
    colour[0, 0] = (200.0, 100.0, 50.0)
    covered[0, 0] = True
    filled = _bleed(colour, covered, steps=20)
    assert (filled.sum(axis=2) > 0).all()
    assert np.allclose(filled, [200.0, 100.0, 50.0])


@needs_gl
def test_the_empty_texels_of_a_card_carry_the_colour_of_the_tree_so_a_texture_filter_does_not_darken_it(tree):
    picture, _ = bake_card(tree, size=32, supersample=16)
    empty = picture[..., 3] == 0
    assert empty.any()
    assert picture[empty][:, :3].sum(axis=1).min() > 0
