"""The command that saves a tree as a chain of levels of detail."""
import pytest

from openglcontext_trees.export import read_document
from openglcontext_trees.export_cli import build_parser, main


def test_the_options_are_the_editors_and_the_exporters():
    arguments = build_parser().parse_args(['--species', 'oak', '--out', 'x.glb', '--no-impostor', '--views', '4'])
    assert arguments.species == 'oak' and arguments.out == 'x.glb'
    assert arguments.no_impostor and arguments.views == 4
    assert arguments.shares == [1.0, 0.3, 0.1]


def test_a_tree_is_written_as_a_chain_that_reads_back_as_its_document(tmp_path, capsys):
    out = str(tmp_path / 'tree.glb')
    status = main(['--species', 'linden', '--seasons', '7', '--seed', '3', '--out', out, '--no-impostor'])
    assert status == 0
    assert read_document(out).seed == 3
    printed = capsys.readouterr().out
    assert 'level 0:' in printed and 'level 2:' in printed and 'wrote' in printed


def test_levels_and_coverage_that_do_not_pair_up_are_refused(tmp_path, capsys):
    status = main(['--species', 'linden', '--seasons', '5', '--out', str(tmp_path / 't.glb'),
                   '--no-impostor', '--shares', '1', '0.5', '--coverage', '0.5'])
    assert status == 1 and 'not written' in capsys.readouterr().err


def test_a_file_that_is_no_tree_is_refused(tmp_path, capsys):
    bad = tmp_path / 'bad.glb'
    bad.write_bytes(b'not gltf')
    assert main([str(bad), '--out', str(tmp_path / 'o.glb')]) == 1
    assert capsys.readouterr().err
    with pytest.raises(SystemExit):
        build_parser().parse_args(['--species', 'no such tree'])


def test_the_vegetation_files_are_written_beside_the_chain_on_request(tmp_path, capsys):
    from OpenGLContext.testing.glcontext import gl_available

    if not gl_available():
        pytest.skip('no GL context here')
    status = main(['--species', 'linden', '--seasons', '7', '--out', str(tmp_path / 't.glb'),
                   '--no-impostor', '--vegetation', str(tmp_path / 'forest')])
    assert status == 0
    assert sorted(path.name for path in (tmp_path / 'forest').iterdir()) == [
        'linden.json', 'linden.npz', 'linden_bark.png', 'linden_card.png', 'linden_leaf.png']
    assert 'species linden' in capsys.readouterr().out
