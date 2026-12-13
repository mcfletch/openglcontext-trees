"""The command that reports each preset against its reference."""
import json

from openglcontext_trees import validate_cli
from openglcontext_trees.validation import load_references


def write_references(tmp_path):
    path = tmp_path / 'refs.json'
    path.write_text(json.dumps({
        'sugar maple': {'status': 'validated', 'represents': 'a test maple', 'height': 5.0,
                  'bands': {'width_over_height': [0.1, 5.0], 'branch_angle': [10, 150]},
                  'sources': ['https://example.org/a'],
                  'photos': [{'file_page': 'https://commons.wikimedia.org/wiki/File:A.jpg',
                              'licence': 'CC BY 4.0', 'author': 'A. Person', 'shows': 'whole tree'}]},
        'oak': {'status': 'unvalidated', 'reason': 'no source found yet'},
    }))
    return str(path)


def test_a_validated_species_is_reported_with_its_bands_and_photographs(tmp_path, capsys):
    status = validate_cli.main(['--references', write_references(tmp_path), 'sugar maple'])
    out = capsys.readouterr().out
    assert status == 0
    assert 'width_over_height' in out and 'ok' in out
    assert 'File:A.jpg' in out and 'CC BY 4.0' in out and 'A. Person' in out


def test_an_unvalidated_species_says_why_and_is_not_a_failure(tmp_path, capsys):
    status = validate_cli.main(['--references', write_references(tmp_path), 'oak'])
    assert status == 0 and 'no source found yet' in capsys.readouterr().out


def test_a_species_out_of_its_bands_makes_the_command_fail(tmp_path, capsys):
    path = tmp_path / 'refs.json'
    path.write_text(json.dumps({'sugar maple': {'status': 'validated', 'height': 5.0,
                                          'bands': {'width_over_height': [9.0, 10.0]},
                                          'sources': ['https://example.org/a']}}))
    assert validate_cli.main(['--references', str(path), 'sugar maple']) == 1
    assert 'OUT' in capsys.readouterr().out


def test_every_species_is_checked_when_none_is_named(tmp_path, capsys):
    status = validate_cli.main(['--references', write_references(tmp_path)])
    out = capsys.readouterr().out
    assert status == 0 and 'sugar maple' in out and 'oak' in out
    assert set(load_references(write_references(tmp_path))) == {'sugar maple', 'oak'}


def test_an_unknown_species_is_an_error(tmp_path, capsys):
    assert validate_cli.main(['--references', write_references(tmp_path), 'baobab']) == 2
    assert 'baobab' in capsys.readouterr().err


def test_the_evidence_for_each_band_and_each_unchecked_measure_is_printed(tmp_path, capsys):
    path = tmp_path / 'refs.json'
    path.write_text(json.dumps({'sugar maple': {
        'status': 'validated', 'height': 5.0, 'bands': {'width_over_height': [0.1, 5.0]},
        'sources': ['https://example.org/a'],
        'evidence': {'width_over_height': 'spread over height (https://example.org/a)'},
        'unchecked': {'branch_angle': 'no source states a branch angle'}}}))
    validate_cli.main(['--references', str(path), 'sugar maple'])
    out = capsys.readouterr().out
    assert 'spread over height' in out and 'not checked, branch_angle: no source states' in out
