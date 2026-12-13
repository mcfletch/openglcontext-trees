"""``oglc-trees-gallery``: the pictures and the page of ``docs/gallery.md``, made from a list of command lines.

    oglc-trees-gallery docs/gallery.json --pictures docs/gallery --page docs/gallery.md

The list is a JSON file of sections, each with entries that are the arguments of
``oglc-trees-grow``. Each entry is grown from exactly those arguments (so the command line printed
beside a picture is the one that made it) and drawn offscreen by :func:`~openglcontext_trees.picture.tree_picture`.
``--only ID`` redraws one entry and ``--page-only`` writes the page without drawing.
"""
from __future__ import annotations

import argparse
import json
import os
import shlex
import sys
from dataclasses import dataclass, field

from OpenGLContext.atomicfiles import staged_file

from openglcontext_trees.build import grow
from openglcontext_trees.editor.app import starting_document
from openglcontext_trees.grow_cli import build_parser, summary
from openglcontext_trees.impostor import CARD_ELEVATION, ImpostorError
from openglcontext_trees.picture import tree_picture

__all__ = ['Entry', 'Section', 'load_sections', 'command_line', 'gallery_page', 'main']

PICTURE_SIZE = 480
QUALITY = 82


@dataclass(frozen=True)
class Entry:
    """One picture: a name for the file, a title and the arguments of ``oglc-trees-grow`` that make the tree."""

    id: str
    title: str
    args: tuple[str, ...]


@dataclass(frozen=True)
class Section:
    """A heading, a few words of introduction and the pictures under it."""

    title: str
    intro: str
    entries: tuple[Entry, ...] = field(default_factory=tuple)


def load_sections(path: str) -> list[Section]:
    """The sections of a gallery file; a repeated id or a missing field raises ``ValueError`` naming it."""
    with open(path, encoding='utf-8') as handle:
        raw = json.load(handle)
    seen: set[str] = set()
    sections = []
    for section in raw:
        entries = []
        for item in section['entries']:
            if item['id'] in seen:
                raise ValueError('the id %r is used twice' % item['id'])
            seen.add(item['id'])
            entries.append(Entry(item['id'], item['title'], tuple(item['args'])))
        sections.append(Section(section['title'], section.get('intro', ''), tuple(entries)))
    return sections


def picture_name(entry: Entry) -> str:
    return '%s.jpg' % entry.id


def command_line(entry: Entry, picture: str | None = None) -> str:
    """The shell command that makes ``entry``'s tree (and its picture, where ``picture`` names one)."""
    words = ['oglc-trees-grow', *entry.args]
    if picture:
        words += ['--picture', picture]
    return ' '.join(shlex.quote(word) for word in words)


def gallery_page(sections: list[Section], pictures: str = 'gallery') -> str:
    """The markdown of the gallery: every picture with its title and the command line that made it."""
    out = ['# Gallery', '',
           'Every picture is a tree grown by `oglc-trees-grow` from the command line under it and drawn from the '
           'side, standing on grass, with a bar marking a round number of metres. `--set NAME=VALUE` sets a tree '
           'parameter by name; [parameters.md](parameters.md) says what each does, and the pictures are made again '
           'by `oglc-trees-gallery` from [gallery.json](gallery.json).', '']
    for section in sections:
        out += ['## %s' % section.title, '']
        if section.intro:
            out += [section.intro, '']
        for entry in section.entries:
            name = picture_name(entry)
            out += ['### %s' % entry.title, '',
                    '![%s](%s/%s)' % (entry.title, pictures, name), '',
                    '```bash', command_line(entry, '%s.jpg' % entry.id), '```', '']
    return '\n'.join(out).rstrip() + '\n'


def _entry_arguments(entry: Entry) -> argparse.Namespace:
    return build_parser().parse_args(list(entry.args))


def draw(entry: Entry, directory: str, size: int = PICTURE_SIZE) -> str:
    """Grow ``entry`` and write its picture into ``directory``; the path written."""
    arguments = _entry_arguments(entry)
    document, _path = starting_document(arguments)
    tree = grow(document)
    picture = tree_picture(tree, size, CARD_ELEVATION)
    path = os.path.join(directory, picture_name(entry))
    picture.convert('RGB').save(path, quality=QUALITY, optimize=True)
    print('%s: %s' % (entry.id, summary(tree).splitlines()[0]))
    return path


def build_arguments() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description='Draw the pictures and write the page of the gallery')
    parser.add_argument('spec', help='the gallery.json to read')
    parser.add_argument('--pictures', default='gallery', metavar='DIRECTORY', help='where the pictures are written')
    parser.add_argument('--page', default=None, metavar='FILE', help='the markdown page to write')
    parser.add_argument('--only', action='append', default=[], metavar='ID', help='draw only this entry (repeatable)')
    parser.add_argument('--page-only', action='store_true', help='write the page and draw nothing')
    parser.add_argument('--size', type=int, default=PICTURE_SIZE, metavar='PIXELS', help='the height of a picture')
    return parser


def main(argv: list[str] | None = None) -> int:
    arguments = build_arguments().parse_args(argv)
    try:
        sections = load_sections(arguments.spec)
    except (OSError, ValueError, KeyError) as error:
        print('%s' % error, file=sys.stderr)
        return 1
    if arguments.page:
        pictures = os.path.basename(os.path.normpath(arguments.pictures))
        with staged_file(arguments.page, 'w', encoding='utf-8') as handle:
            handle.write(gallery_page(sections, pictures))
        print('wrote %s' % arguments.page)
    if arguments.page_only:
        return 0
    os.makedirs(arguments.pictures, exist_ok=True)
    wanted = set(arguments.only)
    try:
        for section in sections:
            for entry in section.entries:
                if not wanted or entry.id in wanted:
                    draw(entry, arguments.pictures, arguments.size)
    except (ImpostorError, OSError, ValueError) as error:
        print('not drawn: %s' % error, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
