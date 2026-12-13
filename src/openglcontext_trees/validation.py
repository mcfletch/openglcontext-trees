"""Holding a preset to real trees.

A preset is a guess until it is compared with the species it stands for.
:func:`measure` takes a grown tree's height, crown width, trunk diameter at
breast height, where its foliage begins and the angle its main branches leave
at. ``data/references.json`` holds, for each species, bands for those numbers
taken from published measurements, each with the page it came from, and the
photographs (licence and author named) to judge the look against.
:func:`validate` grows a preset to a stated height and reports each measure
as a :class:`Finding`: the value, the band and whether it held.

A band is the range real trees of the species show, so a preset can sit
anywhere inside it. Photographs are for the eye, and are kept as links and
never as files, since most licences ask for the author's name to travel with
the picture.
"""
from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass, field

import numpy as np

from openglcontext_trees.build import GrownTree, build_meshes, new_grove
from openglcontext_trees.document import TreeDocument
from openglcontext_trees.foliage import SPRAYED, card_fill, spray_leaf_share
from openglcontext_trees.parameters import TreeParameters
from openglcontext_trees.presets import preset

__all__ = ['PHOTOGRAPH_ROWS', 'SOLIDITY_ROWS', 'branch_cover', 'crown_solidity', 'Band', 'Finding', 'Reference', 'TreeMetrics', 'effective_leaf_length', 'grow_to_height',
           'load_references', 'measure', 'validate', 'BREAST_HEIGHT', 'DATA']

#: Where the trunk's diameter is taken, metres above the ground.
BREAST_HEIGHT = 1.3
#: The reference file shipped with the package.
DATA = os.path.join(os.path.dirname(__file__), 'data', 'references.json')

STATUSES = ('validated', 'unvalidated')
#: A tree is drawn this many cells tall when its branches are counted: about what a photograph of a whole tree has.
PHOTOGRAPH_ROWS = 370
#: A tree is drawn this many cells tall when the outline of its leaves is measured.
SOLIDITY_ROWS = 120


@dataclass(frozen=True)
class Band:
    """A range of values, ends included."""

    low: float
    high: float

    def __post_init__(self) -> None:
        if not self.low <= self.high:
            raise ValueError('a band runs from low to high, not %r to %r' % (self.low, self.high))

    def __contains__(self, value: object) -> bool:
        return isinstance(value, (int, float)) and self.low <= value <= self.high

    def distance(self, value: float) -> float:
        """How far ``value`` is outside the band, 0 inside it."""
        return max(self.low - value, value - self.high, 0.0)


@dataclass(frozen=True)
class TreeMetrics:
    """What is measured of a grown tree. Lengths are metres.

    ``trunk_diameter`` is taken at :data:`BREAST_HEIGHT` up the leader.
    ``crown_base_fraction`` is the height at which the lowest twentieth of the
    leaves is, over the height; it is 1 for a tree with no leaves.
    ``branch_angle`` is the mean angle, degrees, between a branch that leaves
    the trunk and the trunk. ``leaf_area_index`` is the area of leaf (card area
    times the share of the card that is leaf) over the ground area under a
    round crown of the measured width; a closed hardwood canopy is 4 to 7.
    ``branch_cover`` is the share of the crown's outline, seen from the front,
    that live branches hide (see :func:`branch_cover`). ``crown_solidity`` is the area
    of the leaves' outline over the area of its convex hull (see :func:`crown_solidity`).
    """

    seasons: int
    height: float
    crown_width: float
    width_over_height: float
    trunk_diameter: float
    trunk_diameter_per_height: float
    crown_base_fraction: float
    branch_angle: float
    leaf_length: float
    leaf_area_index: float
    branch_cover: float
    crown_solidity: float


@dataclass
class Reference:
    """What real trees of a species measure.

    ``bands`` are the ranges by metric name, ``evidence`` says for each the page and
    the words it came from, ``unchecked`` names the measures no source gave a number
    for, and ``photos`` are the photographs to judge the look by. ``height`` is the
    height the preset is grown to before it is measured.
    """

    status: str
    represents: str = ''
    reason: str = ''
    height: float = 0.0
    bands: dict[str, Band] = field(default_factory=dict)
    sources: list[str] = field(default_factory=list)
    evidence: dict[str, str] = field(default_factory=dict)
    unchecked: dict[str, str] = field(default_factory=dict)
    photos: list[dict[str, str]] = field(default_factory=list)


@dataclass(frozen=True)
class Finding:
    """One measure of a preset against its reference."""

    species: str
    metric: str
    value: float
    band: Band
    source: str

    @property
    def ok(self) -> bool:
        """Whether the value is inside the band."""
        return self.value in self.band

    def __str__(self) -> str:
        return '%-14s %-26s %8.3f  band %.3f to %.3f  %s' % (
            self.species, self.metric, self.value, self.band.low, self.band.high,
            'ok' if self.ok else 'OUT by %.3f' % self.band.distance(self.value))


def effective_leaf_length(parameters: TreeParameters) -> float:
    """The length of one leaf, metres: ``leaf_size``, or the share of it one leaf has where a card draws a spray."""
    sprayed = parameters.leaf_spray > 1 and parameters.leaf_type in SPRAYED
    return parameters.leaf_size * (spray_leaf_share(parameters.leaf_spray) if sprayed else 1.0)


def grow_to_height(document: TreeDocument, height: float, maximum_seasons: int = 300) -> GrownTree:
    """Grow a document's trees season by season until the tallest reaches ``height``, or ``maximum_seasons`` pass."""
    grove = new_grove(document)
    for _ in range(maximum_seasons):
        sk = grove.skeleton
        if sk['end'][sk['alive']][:, 1].max() >= height:
            break
        grove.step()
    return build_meshes(document, grove)


def _leader(tree: GrownTree) -> list[int]:
    """The nodes from the top of the tallest tree down to its base."""
    sk = tree.grove.skeleton
    top = int(np.argmax(np.where(sk['alive'], sk['end'][:, 1], -np.inf)))
    path = [top]
    while sk['parent'][path[-1]] >= 0:
        path.append(int(sk['parent'][path[-1]]))
    return path


def measure(tree: GrownTree) -> TreeMetrics:
    """The :class:`TreeMetrics` of the tallest tree in a grown grove."""
    grove, sk = tree.grove, tree.grove.skeleton
    path = _leader(tree)
    root = path[-1]
    mine = sk['alive'] & (sk['tree'] == sk['tree'][root])
    ends = sk['end'][mine]
    height = float(ends[:, 1].max())
    base = sk['base'][root]
    spread = ends[:, [0, 2]] - base[[0, 2]]
    crown_width = float(max(np.ptp(spread[:, 0]), np.ptp(spread[:, 1])))
    radii = tree.radii
    breast = next((node for node in reversed(path) if sk['end'][node, 1] >= BREAST_HEIGHT), root)
    trunk = float(2.0 * radii[breast])
    centres = tree.foliage.positions.reshape(-1, 4, 3).mean(axis=1) if tree.foliage.triangles else None
    crown_base = float(np.percentile(centres[:, 1], 5) / height) if centres is not None else 1.0
    primary = np.flatnonzero(mine & sk['lateral'] & (sk['order'] == 1))
    if primary.size:
        cosine = np.einsum('ij,ij->i', sk['direction'][primary], sk['direction'][sk['parent'][primary]])
        angle = float(np.degrees(np.arccos(np.clip(cosine, -1.0, 1.0))).mean())
    else:
        angle = math.nan
    if centres is not None:
        quads = tree.foliage.positions.reshape(-1, 4, 3).astype(float)
        areas = 0.5 * np.linalg.norm(np.cross(quads[:, 2] - quads[:, 0], quads[:, 3] - quads[:, 1]), axis=1)
        parameters = grove.parameters
        fill = card_fill(parameters.leaf_type, parameters.leaf_spray)
        leaf_area_index = float(areas.sum() * fill / (math.pi * (crown_width / 2.0) ** 2))
    else:
        leaf_area_index = 0.0
    return TreeMetrics(
        seasons=grove.season, height=height, crown_width=crown_width,
        width_over_height=crown_width / height, trunk_diameter=trunk,
        trunk_diameter_per_height=trunk / height, crown_base_fraction=crown_base,
        branch_angle=angle, leaf_length=effective_leaf_length(grove.parameters),
        leaf_area_index=leaf_area_index, branch_cover=branch_cover(tree), crown_solidity=crown_solidity(tree))


def branch_cover(tree: GrownTree) -> float:
    """The share of a tree's crown outline that its branches hide, seen from the front.

    Every live metamer is drawn as a line on a grid of :data:`PHOTOGRAPH_ROWS`
    cells to the tree's height, at least one cell wide, as it would be in a
    photograph of the whole tree (every live metamer that the tree's bark draws); the answer is the cells drawn on over the cells
    of the ellipse that holds the crown. A bare tree with it near 0.25 to 0.4 shows
    sky through its crown; a tangle of twigs reaches 0.8.
    """
    sk = tree.grove.skeleton
    path = _leader(tree)
    drawn = sk['alive'] if tree.wood is None else tree.wood
    mine = np.flatnonzero(drawn & (sk['tree'] == sk['tree'][path[-1]]))
    start, end = sk['base'][mine][:, :2].astype(float), sk['end'][mine][:, :2].astype(float)
    height = float(end[:, 1].max())
    cell = height / PHOTOGRAPH_ROWS
    width_cells = np.maximum(1.0, 2.0 * tree.radii[mine] / cell)
    length = np.linalg.norm(end - start, axis=1)
    steps = np.maximum(1, np.ceil(length / (0.5 * cell)).astype(int))
    which = np.repeat(np.arange(len(mine)), steps)
    along = (np.arange(len(which)) - np.repeat(np.cumsum(steps) - steps, steps)) / np.repeat(steps, steps)
    points = start[which] + (end[which] - start[which]) * along[:, None]
    foot = float(np.percentile(sk['end'][mine][sk['lateral'][mine] | True][:, 1], 5))
    low = np.array([points[:, 0].min(), 0.0])
    grid = np.zeros((PHOTOGRAPH_ROWS + 3, int(np.ceil((points[:, 0].max() - low[0]) / cell)) + 3), bool)
    cells = np.floor((points - low) / cell).astype(int)
    for radius in range(0, int(width_cells.max() / 2.0) + 1):
        pick = np.floor(width_cells[which] / 2.0).astype(int) == radius
        if not pick.any():
            continue
        for dx in range(-radius, radius + 1):
            for dy in range(-radius, radius + 1):
                if dx * dx + dy * dy <= max(radius * radius, 0):
                    grid[np.clip(cells[pick, 1] + dy, 0, grid.shape[0] - 1),
                         np.clip(cells[pick, 0] + dx, 0, grid.shape[1] - 1)] = True
    rows, columns = np.indices(grid.shape)
    centre_x = grid.shape[1] / 2.0 + (np.median(points[:, 0]) - low[0] - grid.shape[1] * cell / 2.0) / cell
    top_cell, foot_cell = height / cell, foot / cell
    inside = (((columns - centre_x) / max(grid.shape[1] / 2.0, 1.0)) ** 2
              + ((rows - (top_cell + foot_cell) / 2.0) / max((top_cell - foot_cell) / 2.0, 1.0)) ** 2) <= 1.0
    return float(grid[inside].mean()) if inside.any() else 0.0


def _hull_area(points: np.ndarray) -> float:
    """The area of the convex hull of ``points`` (n by 2), by the monotone chain."""
    pts = sorted(set(map(tuple, points.tolist())))
    if len(pts) < 3:
        return 0.0

    def turn(o: tuple[float, float], a: tuple[float, float], b: tuple[float, float]) -> float:
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    chains = []
    for sequence in (pts, pts[::-1]):
        chain: list[tuple[float, float]] = []
        for point in sequence:
            while len(chain) >= 2 and turn(chain[-2], chain[-1], point) <= 0:
                chain.pop()
            chain.append(point)
        chains.append(chain[:-1])
    ring = chains[0] + chains[1]
    return 0.5 * abs(sum(ring[i][0] * ring[(i + 1) % len(ring)][1] - ring[(i + 1) % len(ring)][0] * ring[i][1]
                         for i in range(len(ring))))


def crown_solidity(tree: GrownTree) -> float:
    """The area of the outline of a tree's leaves, seen from the front, over the area of its convex hull.

    Each leaf card is drawn as a disc on a grid :data:`SOLIDITY_ROWS` cells to the tree's height. A row's
    span is its leftmost to its rightmost cell, so gaps inside the crown do not count and gaps
    in its edge do. The rows are those from the top to where the crown narrows to a quarter of its
    widest. A crown of separate lobes has less of its hull than a smooth dome: two photographs of
    open-grown oaks measure 0.92 and 0.94, a ball 0.98.
    """
    if not tree.foliage.triangles:
        return 1.0
    quads = tree.foliage.positions.reshape(-1, 4, 3).astype(float)
    centres = quads.mean(axis=1)[:, :2]
    reach = np.linalg.norm(quads[:, 2, :2] - quads[:, 0, :2], axis=1) / 2.0
    height = float(centres[:, 1].max() + reach.max())
    cell = height / SOLIDITY_ROWS
    low = centres.min(axis=0) - reach.max()
    grid = np.zeros((SOLIDITY_ROWS + 3, int(np.ceil((centres[:, 0].max() - low[0] + 2.0 * reach.max()) / cell)) + 3), bool)
    at = np.floor((centres - low) / cell).astype(int)
    radius = np.maximum(1, np.round(reach / cell)).astype(int)
    for size in range(1, int(radius.max()) + 1):
        pick = radius == size
        for dx in range(-size, size + 1):
            for dy in range(-size, size + 1):
                if dx * dx + dy * dy <= size * size:
                    grid[np.clip(at[pick, 1] + dy, 0, grid.shape[0] - 1), np.clip(at[pick, 0] + dx, 0, grid.shape[1] - 1)] = True
    rows = [(row, int(where.min()), int(where.max()) + 1) for row in range(grid.shape[0] - 1, -1, -1)
            if (where := np.flatnonzero(grid[row])).size > 2]
    widest = max(right - left for _row, left, right in rows)
    at_widest = next(i for i, (_row, left, right) in enumerate(rows) if right - left == widest)
    narrow = next((i for i in range(at_widest, len(rows)) if rows[i][2] - rows[i][1] < 0.25 * widest), len(rows))
    kept = rows[:narrow]
    outline = float(sum(right - left for _row, left, right in kept))
    hull = _hull_area(np.array([(x, y) for row, left, right in kept for x in (left, right) for y in (row, row + 1)], float))
    return float(min(outline / hull, 1.0)) if hull > 0.0 else 1.0


def load_references(path: str = DATA) -> dict[str, Reference]:
    """The references in a JSON file, by preset name.

    A file that holds a band with its ends the wrong way round, or a status
    that is neither ``validated`` nor ``unvalidated``, raises ``ValueError``
    naming it.
    """
    with open(path, encoding='utf-8') as handle:
        raw = json.load(handle)
    references: dict[str, Reference] = {}
    for name, entry in raw.items():
        if entry.get('status') not in STATUSES:
            raise ValueError('%s: status %r is not one of %s' % (name, entry.get('status'), STATUSES))
        bands = {}
        for metric, ends in entry.get('bands', {}).items():
            try:
                bands[metric] = Band(float(ends[0]), float(ends[1]))
            except ValueError as error:
                raise ValueError('%s: %s: %s' % (name, metric, error)) from error
        references[name] = Reference(
            status=entry['status'], represents=entry.get('represents', ''), reason=entry.get('reason', ''),
            height=float(entry.get('height', 0.0)), bands=bands, sources=list(entry.get('sources', [])),
            evidence=dict(entry.get('evidence', {})), unchecked=dict(entry.get('unchecked', {})),
            photos=list(entry.get('photos', [])))
    return references


def validate(name: str, seed: int = 1, references: dict[str, Reference] | None = None) -> list[Finding]:
    """Grow preset ``name`` to its reference height and measure it against every band its reference gives.

    The first source of the reference is named on each finding; the
    reference file lists which page gave which band.
    """
    entry = (references or load_references())[name]
    tree = grow_to_height(TreeDocument(preset(name), seed=seed), entry.height)
    metrics = measure(tree)
    values = {
        'width_over_height': metrics.width_over_height,
        'trunk_diameter_per_height': metrics.trunk_diameter_per_height,
        'crown_base_fraction': metrics.crown_base_fraction,
        'branch_angle': metrics.branch_angle,
        'leaf_length': metrics.leaf_length,
        'leaf_area_index': metrics.leaf_area_index,
        'branch_cover': metrics.branch_cover,
        'crown_solidity': metrics.crown_solidity,
        'seasons_to_height': float(metrics.seasons),
    }
    source = entry.sources[0] if entry.sources else ''
    return [Finding(name, metric, values[metric], band, source)
            for metric, band in entry.bands.items() if metric in values]
