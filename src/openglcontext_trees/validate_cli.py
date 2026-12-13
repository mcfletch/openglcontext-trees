"""``oglc-trees-validate``: each preset against what real trees of its species measure.

    oglc-trees-validate                 # every species
    oglc-trees-validate "sugar maple"   # one

For each validated species the command grows the preset to the reference
height, prints each measure against its band and the page the band came from,
and lists the photographs to compare the look with. The exit status is 1 when
any measure is outside its band.
"""
from __future__ import annotations

import argparse
import sys

from openglcontext_trees.validation import Reference, load_references, validate

__all__ = ['main']


def _report(name: str, entry: Reference, seed: int, references: dict[str, Reference]) -> bool:
    """Print one species; whether every measure held."""
    print('%s%s' % (name, ' (%s)' % entry.represents if entry.represents else ''))
    if entry.status != 'validated':
        print('  unvalidated: %s' % entry.reason)
        return True
    findings = validate(name, seed, references)
    for finding in findings:
        print('  %s' % finding)
    for metric, why in entry.evidence.items():
        print('  %s: %s' % (metric, why))
    for metric, why in entry.unchecked.items():
        print('  not checked, %s: %s' % (metric, why))
    for photo in entry.photos:
        print('  photo: %s  (%s, %s) %s' % (photo.get('file_page', ''), photo.get('licence', ''),
                                            photo.get('author', ''), photo.get('shows', '')))
    return all(finding.ok for finding in findings)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description='Check species presets against reference measurements')
    parser.add_argument('species', nargs='*', help='preset names (default every one with a reference)')
    parser.add_argument('--references', default=None, help='a references JSON file (default the packaged one)')
    parser.add_argument('--seed', type=int, default=1)
    arguments = parser.parse_args(argv)
    references = load_references(arguments.references) if arguments.references else load_references()
    names = arguments.species or list(references)
    unknown = [name for name in names if name not in references]
    if unknown:
        print('no reference for %s; the references are %s' % (', '.join(unknown), ', '.join(references)),
              file=sys.stderr)
        return 2
    held = [_report(name, references[name], arguments.seed, references) for name in names]
    return 0 if all(held) else 1


if __name__ == '__main__':
    sys.exit(main())
