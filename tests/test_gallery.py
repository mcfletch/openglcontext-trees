"""The gallery: the list of command lines, the page made from it and the pictures beside the page."""
import pathlib

import pytest
from OpenGLContext.testing.glcontext import gl_available
from PIL import Image

from openglcontext_trees.editor.app import starting_document
from openglcontext_trees.gallery import (
    command_line,
    gallery_page,
    load_sections,
    main,
    picture_name,
)
from openglcontext_trees.grow_cli import build_parser

DOCS = pathlib.Path(__file__).resolve().parents[1] / 'docs'
SPEC = DOCS / 'gallery.json'
needs_gl = pytest.mark.skipif(not gl_available(), reason='no GL context can be made here')


def entries():
    return [entry for section in load_sections(str(SPEC)) for entry in section.entries]


def test_there_are_a_few_dozen_pictures_and_each_names_a_tree_that_can_be_grown():
    found = entries()
    assert len(found) >= 36
    for entry in found:
        document, _ = starting_document(build_parser().parse_args(list(entry.args)))
        assert document.parameters.seasons >= 1, entry.id


def test_every_picture_of_the_gallery_is_in_the_docs_beside_its_page():
    for entry in entries():
        assert (DOCS / 'gallery' / picture_name(entry)).is_file(), entry.id


def test_docs_gallery_md_is_the_page_the_list_makes():
    assert (DOCS / 'gallery.md').read_text(encoding='utf-8') == gallery_page(load_sections(str(SPEC)))


def test_the_command_printed_is_the_one_that_makes_the_tree_and_quotes_what_needs_it():
    found = {entry.id: entry for entry in entries()}
    line = command_line(found['species-sugar-maple'], 'x.jpg')
    assert line == "oglc-trees-grow --species 'sugar maple' --seed 2 --picture x.jpg"


def test_a_repeated_id_is_refused(tmp_path):
    path = tmp_path / 'g.json'
    path.write_text('[{"title": "a", "entries": [{"id": "x", "title": "x", "args": []},'
                    ' {"id": "x", "title": "y", "args": []}]}]')
    with pytest.raises(ValueError, match='twice'):
        load_sections(str(path))
    assert main([str(path), '--page-only']) == 1


@needs_gl
def test_an_entry_is_drawn_into_the_directory_named(tmp_path):
    spec = tmp_path / 'g.json'
    spec.write_text('[{"title": "t", "entries": [{"id": "small", "title": "Small", '
                    '"args": ["--species", "linden", "--seasons", "5", "--seed", "1"]}]}]')
    page = tmp_path / 'g.md'
    assert main([str(spec), '--pictures', str(tmp_path / 'pics'), '--page', str(page), '--size', '200']) == 0
    assert Image.open(tmp_path / 'pics' / 'small.jpg').size[1] == 200
    assert '![Small](pics/small.jpg)' in page.read_text(encoding='utf-8')
