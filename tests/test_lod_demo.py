"""The field of trees at every distance."""
import math
import os
import subprocess
import sys
import textwrap

import numpy as np
import pytest
from OpenGLContext.testing.glcontext import gl_available
from PIL import Image

from openglcontext_trees.build import grow
from openglcontext_trees.document import TreeDocument
from openglcontext_trees.lod import lod_levels
from openglcontext_trees.lod_demo import (
    DISTANCES,
    build_scene,
    distance_for,
    legend,
    tree_positions,
)
from openglcontext_trees.presets import preset

SMALL = preset('linden').changed(seasons=7, height_limit=7.0, crown_limit=3.0)


@pytest.fixture(scope='module')
def tree():
    return grow(TreeDocument(SMALL, seed=2))


def test_a_tree_covers_the_window_less_the_farther_away_it_stands():
    near, far = distance_for(0.6, 12.0), distance_for(0.1, 12.0)
    assert near < far
    assert math.isinf(distance_for(0.0, 12.0))
    # half the window's height at a distance whose view is 12 m tall
    assert distance_for(1.0, 12.0, field_of_view=90.0) == pytest.approx(6.0)


def test_the_copies_stand_farther_down_the_field_in_turn_and_alternate_sides():
    spots = tree_positions(10.0)
    assert len(spots) == len(DISTANCES)
    depth = [-z for _x, z in spots]
    assert depth == sorted(depth) and spots[0][0] < 0 < spots[1][0]


def test_the_legend_names_every_level_and_where_the_impostor_begins(tree):
    lines = legend(lod_levels(tree), 7.0)
    assert [line.split(':')[0] for line in lines] == ['level 0', 'level 1', 'level 2', 'impostor']
    assert 'inward' in lines[0] and 'beyond' in lines[-1]
    assert 'impostor' not in ' '.join(legend(lod_levels(tree), 7.0, impostor=False))


def test_the_field_is_a_background_a_light_a_ground_and_a_copy_for_each_distance(tree, tmp_path):
    nodes = build_scene(tree, lod_levels(tree), str(tmp_path), impostor=False)
    assert len(nodes) == 3 + len(DISTANCES)
    chains = [node.children[0] for node in nodes[3:]]
    assert len({id(chain) for chain in chains}) == len(chains), 'a chain for each copy: each chooses its own level'
    assert (tmp_path / 'tree_lod.glb').exists()


SCRIPT = textwrap.dedent('''
    import sys
    from openglcontext_trees.lod_demo import main
    sys.exit(main(['--species', 'linden', '--seasons', '7']))
''')


def test_the_field_is_drawn_in_a_real_context(tmp_path):
    if not gl_available():
        pytest.skip('no GL context here')
    environment = dict(os.environ, LIBGL_ALWAYS_SOFTWARE='1', OPENGLCONTEXT_AUTO_EXIT_FRAMES='30',
                       OPENGLCONTEXT_AUTO_EXIT_CAPTURE_DIR=str(tmp_path),
                       OPENGLCONTEXT_AUTO_EXIT_CAPTURE_NAME='field', OPENGLCONTEXT_DISABLE_FPS_DISPLAY='1',
                       OPENGLCONTEXT_NO_VSYNC='1', OPENGLCONTEXT_HIDDEN='1')
    done = subprocess.run([sys.executable, '-c', SCRIPT], env=environment, capture_output=True,
                          text=True, timeout=300, cwd=str(tmp_path))
    assert done.returncode == 0, done.stderr[-2000:]
    assert 'level 0' in done.stdout and 'impostor' in done.stdout
    pictures = sorted(tmp_path.glob('field*.png'))
    assert pictures, done.stdout[-500:]
    image = np.asarray(Image.open(pictures[0]).convert('RGB')).astype(int)
    assert (image[..., 1] > image[..., 0] + 15).mean() > 0.01, 'trees or grass are in the frame'
