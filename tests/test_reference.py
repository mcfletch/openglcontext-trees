"""The parameter reference: made from the panel's own records, and the committed docs/parameters.md is its output."""
import dataclasses
import pathlib

from openglcontext_trees.parameters import GROUPS, TreeParameters
from openglcontext_trees.presets import PRESETS
from openglcontext_trees.reference import parameter_rows, parameters_markdown, parameters_text

DOCUMENT = pathlib.Path(__file__).resolve().parents[1] / 'docs' / 'parameters.md'


def test_every_parameter_is_listed_once_in_a_group_the_panel_shows():
    rows = parameter_rows()
    names = [row.name for row in rows]
    assert sorted(names) == sorted(field.name for field in dataclasses.fields(TreeParameters))
    assert len(set(names)) == len(names)
    assert {row.group for row in rows} <= set(GROUPS)
    assert all(row.help for row in rows)


def test_the_listing_shows_the_values_of_the_tree_it_is_given():
    oak = {row.name: row.value for row in parameter_rows(PRESETS['oak'])}
    assert oak['trunk_height'] == PRESETS['oak'].trunk_height != TreeParameters().trunk_height
    text = parameters_text(PRESETS['oak'])
    assert 'trunk_height' in text and 'GROWTH' in text


def test_the_markdown_names_every_parameter_and_every_species():
    markdown = parameters_markdown()
    for field in dataclasses.fields(TreeParameters):
        assert '`%s`' % field.name in markdown
    for species in PRESETS:
        assert '### %s\n' % species in markdown


def test_docs_parameters_md_is_what_the_reference_makes():
    assert DOCUMENT.read_text(encoding='utf-8') == parameters_markdown(), (
        'regenerate it: oglc-trees-grow --parameters --markdown > docs/parameters.md')
