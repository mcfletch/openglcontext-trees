"""The command that grows a tree and saves it without a window."""
import pytest
from OpenGLContext.testing.glcontext import gl_available
from PIL import Image

from openglcontext_trees.export import read_document
from openglcontext_trees.grow_cli import build_parser, main

needs_gl = pytest.mark.skipif(not gl_available(), reason='no GL context can be made here')
SMALL = ['--species', 'linden', '--seasons', '6', '--seed', '3']


def test_the_options_are_the_editors_and_the_pictures():
    arguments = build_parser().parse_args([*SMALL, '--set', 'flush=0.5', '--out', 'x.glb', '--picture', 'x.png'])
    assert arguments.species == 'linden' and arguments.assignments == ['flush=0.5']
    assert arguments.out == 'x.glb' and arguments.picture == 'x.png'


def test_a_tree_is_written_with_the_parameters_that_were_set(tmp_path, capsys):
    out = str(tmp_path / 'tree.glb')
    assert main([*SMALL, '--set', 'apical_control=0.66', '--out', out]) == 0
    document = read_document(out)
    assert document.parameters.apical_control == 0.66 and document.seed == 3
    printed = capsys.readouterr().out
    assert '6 seasons' in printed and 'wrote %s' % out in printed


def test_without_an_out_or_a_picture_the_tree_is_written_under_its_species(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(SMALL) == 0
    assert (tmp_path / 'linden.glb').exists()


def test_a_parameter_that_does_not_exist_is_refused_with_what_was_meant(capsys):
    assert main([*SMALL, '--set', 'apical_contro=0.5']) == 1
    assert 'apical_control' in capsys.readouterr().err


def test_listing_the_parameters_writes_nothing_and_shows_the_species_values(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(['--species', 'oak', '--parameters']) == 0
    printed = capsys.readouterr().out
    assert 'trunk_height' in printed and 'GROWTH' in printed
    assert not list(tmp_path.iterdir())


@needs_gl
def test_a_picture_is_drawn_offscreen_of_the_asked_height(tmp_path, capsys):
    picture = tmp_path / 'tree.png'
    assert main([*SMALL, '--picture', str(picture), '--picture-size', '240']) == 0
    image = Image.open(picture)
    assert image.size[1] == 240 and image.size[0] >= 132
    assert not (tmp_path / 'linden.glb').exists()
