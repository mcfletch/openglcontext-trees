"""The numbers that make one tree: :class:`TreeParameters`.

Lengths are metres and angles are degrees. Each numeric field carries a
:class:`Control` (its label, group, range, step and unit), and the editor
builds its sliders from those, so a parameter added here appears on screen with
no interface work and cannot be left off it.

The growth parameters follow the self-organizing model of Palubicki et al.
(SIGGRAPH 2009) as described in Chema Guerra's *Growing trees*
(brashandplucky.com, 2026-10-15): buds measure light in a voxel grid, light
summed to the base becomes a growth resource ``v = alpha * Q_base``, the
resource is shared out at each branch by the Borchert-Honda rule with bias
``apical_control``, and a bud given at least one unit of resource grows a shoot
of ``floor(v)`` metamers, at most ``max_shoot``.
"""
from __future__ import annotations

import dataclasses
import difflib
import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from openglcontext_trees.seasons import HABITS

__all__ = [
    'CHOICES', 'LEAF_TYPES', 'PHYLLOTAXIS', 'GROUPS', 'Control', 'ParameterError', 'TreeParameters',
    'controls',
]

#: How buds are arranged round a stem: one at each node in a spiral, a pair
#: crossing each node, or a ring of ``whorl_count`` at the end of each season's
#: shoot.
PHYLLOTAXIS = ('spiral', 'opposite', 'whorl')

#: The foliage kinds the card maker draws (:mod:`openglcontext_trees.foliage`).
LEAF_TYPES = (
    'broadleaf', 'heart', 'maple', 'maple_red', 'maple_silver', 'maple_japanese', 'oak', 'compound',
    'needle_pine', 'needle_spruce', 'needle_flat', 'scale',
)

#: The sections the editor shows, in order.
GROUPS = ('Growth', 'Light', 'Direction', 'Branching', 'Shedding', 'Girth', 'Foliage', 'Mesh')


#: The parameters that pick one of a few words: the group the editor shows each in, its words and what it means.
CHOICES: dict[str, tuple[str, tuple[str, ...], str]] = {
    'phyllotaxis': (
        'Branching', PHYLLOTAXIS,
        'How buds stand round a stem. spiral: one a node, each turned by the divergence from the last; opposite: two a '
        'node, on opposite sides; whorl: a ring of Whorl count at the tip of each shoot, as a conifer has.'),
    'leaf_type': (
        'Foliage', LEAF_TYPES,
        'The picture a leaf card carries: a simple leaf (broadleaf, heart), a maple of one of four species, an oak '
        'leaf, a compound leaf of leaflets, pine or spruce needles, the flat needles of a redwood, or scales.'),
    'leaf_habit': (
        'Foliage', HABITS,
        'deciduous trees turn in autumn and are bare in winter; evergreen trees keep their leaves through it.'),
}


class ParameterError(ValueError):
    """A parameter outside its range, or naming something that does not exist."""


@dataclass(frozen=True)
class Control:
    """How one numeric parameter is presented and bounded."""

    label: str
    group: str
    minimum: float
    maximum: float
    step: float
    unit: str = ''
    help: str = ''


def _number(default: float | int, label: str, group: str, minimum: float, maximum: float,
            step: float, unit: str = '', help: str = '') -> Any:
    return field(default=default, metadata={
        'control': Control(label, group, minimum, maximum, step, unit, help)})


@dataclass(frozen=True)
class TreeParameters:
    """Everything a grown tree is made from, apart from the seed and the site."""

    # -- Growth -----------------------------------------------------------
    seasons: int = _number(
        22, 'Seasons', 'Growth', 1, 300, 1, '',
        'Growing seasons simulated. Each adds a shoot to every bud given enough resource.')
    alpha: float = _number(
        2.0, 'Resource per light', 'Growth', 0.2, 8.0, 0.1, '',
        'alpha: the growth resource v = alpha * Q_base the whole tree is given each season.')
    apical_control: float = _number(
        0.52, 'Apical control', 'Growth', 0.2, 0.8, 0.01, '',
        'lambda of the Borchert-Honda split. 0.5 follows the light; above it the leader is '
        'favoured, below it the side branches.')
    trunk_control: float = _number(
        0.0, 'Trunk apical control', 'Growth', 0.0, 0.9, 0.01, '',
        'Apical control on the clear trunk alone, below the height kept free of limbs; the limbs and the crown keep '
        'Apical control. A strong leader there keeps one trunk rising. 0 uses Apical control throughout.')
    crown_control: float = _number(
        0.0, 'Crown apical control', 'Growth', 0.0, 0.9, 0.01, '',
        'Apical control on the trunk above the height kept clear of limbs. Below Apical control the limbs there take '
        'the resource and overtake the leader, so the trunk ends among the limbs of the crown. 0 uses Apical control.')
    max_shoot: int = _number(
        6, 'Longest shoot', 'Growth', 1, 24, 1, 'metamers',
        'The most metamers one shoot grows in a season, however much resource arrives.')
    lateral_vigor: float = _number(
        1.0, 'Branch vigor', 'Growth', 0.2, 1.0, 0.05, '',
        'The longest shoot a side branch grows, as a fraction of Longest shoot. Low values keep '
        'the limbs short and the crown narrow.')
    vigor_halflife: float = _number(
        0.0, 'Vigor half-life', 'Growth', 0.0, 200.0, 1.0, 'seasons',
        'The age at which a tree grows half as long a shoot as a young one does; its growth then slows '
        'until a mature crown only fills out. 0 keeps its vigor for ever.')
    flush: float = _number(
        1.0, 'Growing seasons', 'Growth', 0.05, 1.0, 0.05, '',
        'The share of seasons the trees grow in, spread evenly through the run; in the rest they stand still. '
        'Below 1 a tree grows more slowly, so that a season is nearer a year. The first season always grows.')
    limb_spacing: float = _number(
        0.0, 'Limb spacing', 'Shedding', 0.0, 10.0, 0.1, 'm',
        'The least distance along the trunk between two primary limbs on the same side of it: where two are closer, '
        'the one carrying fewer metamers is shed, so a few large limbs carry the crown. 0 sheds none for crowding.')
    buds_by_length: int = _number(
        0, 'Buds by length', 'Branching', 0, 1, 1, '',
        'Whether a metamer carries a bud for each internode length it is stretched to, so that a vigorous shoot '
        'that grows long metamers has as many buds a metre as a slow one. 0 gives every metamer one bud (spiral only).')
    limb_variation: float = _number(
        0.0, 'Limb variation', 'Growth', 0.0, 1.0, 0.05, '',
        'How much one primary limb differs in vigor from another: the spread of the log of the factor on the resource '
        'of every bud on it. Limbs of unequal vigor reach unequal distances, so a crown is lobed. 0 makes them alike.')
    growth_variation: float = _number(
        0.0, 'Tree variation', 'Growth', 0.0, 0.3, 0.01, '',
        'How much trees of one kind differ in size: the spread of the log of the factor on every shoot length '
        'of a tree, drawn for each tree from the seed. 0 grows every tree to the same height at the same age.')
    crown_roundness: float = _number(
        0.0, 'Crown roundness', 'Growth', 0.0, 1.0, 0.05, '',
        'How far the space a crown grows in is an ellipsoid and not a cylinder: 0 lets branches reach the crown '
        'limit at every height, 1 narrows the crown toward the ground and the top, as a deciduous crown is round.')
    trunk_height: float = _number(
        0.0, 'Trunk height', 'Growth', 0.0, 40.0, 0.5, 'm',
        'The height of bare trunk a tree keeps as it grows: side branches below it are shed while they are small, '
        'though no more than half the tree is bare while it is young. 0 leaves the clear trunk to Crown base alone.')
    internode_length: float = _number(
        0.35, 'Internode length', 'Growth', 0.05, 1.5, 0.01, 'm',
        'The length of one metamer. A shoot of floor(v) metamers is stretched to at most twice it.')

    height_limit: float = _number(
        30.0, 'Height limit', 'Growth', 3.0, 150.0, 0.5, 'm',
        'The height at which shoot vigor reaches nothing, falling from 0.8 of it; a tree grows toward it and is held to it. It also sizes the light grid.')
    crown_limit: float = _number(
        10.0, 'Crown limit', 'Growth', 1.0, 40.0, 0.5, 'm',
        'The distance from the trunk at which shoot vigor reaches nothing, falling from 0.8 of it; a crown is held to it. It also sizes the light grid.')

    # -- Light ------------------------------------------------------------
    voxel_scale: float = _number(
        1.0, 'Voxel size', 'Light', 0.5, 4.0, 0.1, 'internodes',
        'Edge of the light grid, in internode lengths.')
    shadow_depth: int = _number(
        8, 'Shadow depth', 'Light', 2, 20, 1, 'voxels',
        'How many voxels below a bud its shadow reaches, widening by one voxel a side each step.')
    shadow_decay: float = _number(
        1.5, 'Shadow decay', 'Light', 1.05, 3.0, 0.05, '',
        'b: the shadow a bud casts is divided by b for each voxel below it.')
    shadow_strength: float = _number(
        0.3, 'Shadow strength', 'Light', 0.05, 1.0, 0.05, '',
        'a: the shadow one bud casts in its own voxel, as a fraction of full light.')
    perception_angle: float = _number(
        100.0, 'Perception cone', 'Light', 20.0, 180.0, 5.0, 'deg',
        'The full angle round its growth direction within which a bud looks for the best-lit voxel.')
    perception_radius: int = _number(
        2, 'Perception reach', 'Light', 1, 3, 1, 'voxels',
        'How far from itself a bud looks for light.')

    # -- Direction --------------------------------------------------------
    inertia: float = _number(
        1.0, 'Inertia', 'Direction', 0.0, 2.0, 0.05, '',
        'Weight of the previous direction in the next one.')
    light_seeking: float = _number(
        0.45, 'Light seeking', 'Direction', 0.0, 2.0, 0.05, '',
        'Weight of the direction toward the best-lit voxel.')
    tropism: float = _number(
        0.12, 'Tropism', 'Direction', -1.0, 1.0, 0.02, '',
        'Upward (positive) or downward (negative) pull on every new metamer.')
    plagiotropism: float = _number(
        0.0, 'Horizontal spread', 'Direction', 0.0, 1.0, 0.02, '',
        'Pull of side shoots toward the horizontal, which spreads them into tiers.')
    noise: float = _number(
        0.12, 'Wander', 'Direction', 0.0, 1.0, 0.01, '',
        'Weight of a random direction, which makes a crooked tree.')

    # -- Branching --------------------------------------------------------
    phyllotaxis: str = 'spiral'
    divergence: float = _number(
        137.5, 'Divergence', 'Branching', 0.0, 180.0, 0.5, 'deg',
        'Angle round the stem between one node and the next.')
    whorl_count: int = _number(
        4, 'Whorl size', 'Branching', 2, 8, 1, 'buds',
        'Buds in a ring, for whorled branching.')
    limb_whorl: int = _number(
        0, 'Limb whorl size', 'Branching', 0, 8, 1, 'buds',
        'Buds in the ring at the end of a shoot on a limb rather than on the trunk, for whorled branching; '
        '0 gives limbs the same ring as the trunk. Conifer limbs branch in two ranks, so 2 keeps a '
        'whorled tree from branching fivefold at every twig.')
    branching_angle: float = _number(
        50.0, 'Branching angle', 'Branching', 10.0, 120.0, 1.0, 'deg',
        'Angle between a side bud and the stem it sits on.')

    # -- Shedding ---------------------------------------------------------
    shed_threshold: float = _number(
        0.12, 'Shed below', 'Shedding', 0.0, 1.0, 0.01, 'light/metamer',
        'A side branch whose light per metamer falls below this is dropped.')
    crown_base: float = _number(
        0.0, 'Clear trunk', 'Shedding', 0.0, 0.8, 0.01, 'of height',
        'Side branches that start below this share of the tree\'s height are shed once they are past '
        'their grace period, which leaves a bare trunk under the crown.')
    shed_limit: int = _number(
        5000, 'Largest shed branch', 'Shedding', 1, 5000, 1, 'metamers',
        'Shading sheds only branches with no more metamers than this. A limit keeps the limbs of the '
        'crown, and sheds the fine twigs inside it.')
    grace_seasons: int = _number(
        3, 'Grace period', 'Shedding', 0, 12, 1, 'seasons',
        'Seasons a new branch is safe from shedding.')
    bud_lifetime: int = _number(
        6, 'Bud lifetime', 'Shedding', 1, 30, 1, 'seasons',
        'Seasons a bud waits for resource before it dies.')

    # -- Girth ------------------------------------------------------------
    tip_radius: float = _number(
        0.004, 'Twig radius', 'Girth', 0.001, 0.03, 0.001, 'm',
        'Radius of a branch tip. Every radius below is built up from it.')
    girth_rate: float = _number(
        0.012, 'Trunk growth', 'Girth', 0.0, 0.1, 0.001, 'm',
        'How fast every branch thickens with age, whatever it carries: its radius is at least the '
        'twig radius plus this times age (in seasons) to the power 0.7.')
    girth_age: float = _number(
        0.7, 'Girth ageing', 'Girth', 0.4, 1.2, 0.05, '',
        'The power of age a branch thickens by: below 1 a stem thickens ever more slowly, at 1 by the same amount every season.')
    limb_girth: float = _number(
        1.0, 'Limb thickening', 'Girth', 0.0, 1.0, 0.05, '',
        'The share of the trunk\'s thickening with age that a branch takes, once for each order of '
        'branching. At 1 every branch thickens as the trunk does; below it limbs and twigs stay slim.')
    pipe_exponent: float = _number(
        2.0, 'Pipe exponent', 'Girth', 1.5, 3.5, 0.05, '',
        'n of the pipe model, r_parent^n = sum r_child^n. Higher values give a slimmer trunk.')

    # -- Foliage ----------------------------------------------------------
    leaf_type: str = 'broadleaf'
    leaf_size: float = _number(
        0.14, 'Leaf size', 'Foliage', 0.02, 1.5, 0.01, 'm',
        'Length of a leaf, or of a spray of needles.')
    leaf_habit: str = 'deciduous'
    leaf_tone: float = _number(
        0.3, 'Leaf colour', 'Foliage', 0.0, 1.0, 0.01, '',
        'The summer colour, from dark conifer green (0) through fresh green and yellow to autumn red (1).')
    leaf_blue: float = _number(
        0.0, 'Blue cast', 'Foliage', 0.0, 1.0, 0.01, '',
        'How far the leaves or needles are shifted to a blue-green, as the waxy bloom of a blue spruce does.')
    fall_tone: float = _number(
        0.85, 'Autumn colour', 'Foliage', 0.0, 1.0, 0.01, '',
        'The colour the leaves turn to in autumn, on the same scale as the leaf colour.')
    leaf_spray: int = _number(
        1, 'Leaves per card', 'Foliage', 1, 30, 1, '',
        'Leaves drawn on one card. Above 1 a card shows a twig of leaves and stands for a clump; more leaves are smaller, '
        'so fewer, larger cards make a dense crown.')
    leaves_per_node: int = _number(
        2, 'Leaves per twig', 'Foliage', 0, 24, 1, '',
        'Cards put on each twig node.')
    foliage_reach: float = _number(
        2.5, 'Foliage reach', 'Foliage', 1.0, 8.0, 0.1, 'twig radii',
        'Leaves grow on branches no thicker than this many tip radii.')
    foliage_light: float = _number(
        0.0, 'Foliage light', 'Foliage', 0.0, 0.6, 0.01, '',
        'Leaves grow only where at least about this share of the sky shows through the leaves round them: '
        'the outside of the crown and the walls of the gaps between limbs, leaving the inside bare. '
        '0 puts leaves on every twig.')
    clump_size: float = _number(
        0.0, 'Clump size', 'Foliage', 0.0, 10.0, 0.1, 'm',
        'The width of the pads of foliage that separate lobes of the crown, as an oak\'s are, on a crown as wide as its '
        'limit; a narrower crown has smaller pads. 0 leaves foliage even.')
    clump_gaps: float = _number(
        0.3, 'Clump gaps', 'Foliage', 0.0, 0.8, 0.05, '',
        'The share of the foliage between pads that is open sky. Used where Clump size is above 0.')
    normal_blend: float = _number(
        0.6, 'Crown shading', 'Foliage', 0.0, 1.0, 0.05, '',
        'How far leaf normals are turned toward the crown ellipsoid, so foliage shades as a volume.')

    # -- Mesh -------------------------------------------------------------
    bark_sides: int = _number(
        7, 'Bark sides', 'Mesh', 3, 16, 1, '',
        'Sides of each branch tube.')
    trunk_flare: float = _number(
        0.0, 'Trunk flare', 'Mesh', 0.0, 1.0, 0.05, '',
        'How far the trunk swells toward the ground, as a share of its radius at the ground, falling away over about '
        'two trunk radii of height. 0 keeps the trunk a plain taper.')
    dead_wood: int = _number(
        1, 'Leafless branches', 'Mesh', 0, 1, 1, '',
        'Whether branches that carry no leaves are drawn: 1 draws every live branch, 0 only those that lead to a twig '
        'with leaves, as a crown that has shed its leafless wood.')
    branch_support: int = _number(
        1, 'Branch support', 'Mesh', 1, 12, 1, 'twigs',
        'The fewest twigs carrying leaves a branch in the middle of the crown must lead to for it to be drawn, where Leafless branches is 0, on a '
        'crown of 3000 such twigs; more on a larger crown and fewer on a smaller one, in proportion to their number. In the outer shell of the crown one twig is enough, so the branches in the middle drop out and those at the '
        'edge stay fine and dense.')
    bark_tone: float = _number(
        0.25, 'Bark colour', 'Mesh', 0.0, 1.0, 0.01, '',
        'From dark furrowed brown (0) to pale grey-white (1).')
    twig_darkening: float = _number(
        0.0, 'Twig darkening', 'Mesh', 0.0, 1.0, 0.05, '',
        'How far branches thinner than 1 cm are shaded dark brown, so a pale-barked trunk carries dark twigs.')
    bark_tile: float = _number(
        0.5, 'Bark repeat', 'Mesh', 0.1, 4.0, 0.1, 'm',
        'The length of branch one repeat of the bark texture covers.')

    def __post_init__(self) -> None:
        for name, control in controls().items():
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ParameterError('%s must be a number, not %r' % (name, value))
            if not math.isfinite(value) or not control.minimum <= value <= control.maximum:
                raise ParameterError('%s is %r, outside %g to %g'
                                     % (name, value, control.minimum, control.maximum))
        if self.phyllotaxis not in PHYLLOTAXIS:
            raise ParameterError('phyllotaxis %r is not one of %s' % (self.phyllotaxis, PHYLLOTAXIS))
        if self.leaf_type not in LEAF_TYPES:
            raise ParameterError('leaf_type %r is not one of %s' % (self.leaf_type, LEAF_TYPES))
        if self.leaf_habit not in HABITS:
            raise ParameterError('leaf_habit %r is not one of %s' % (self.leaf_habit, HABITS))

    def changed(self, **changes: Any) -> TreeParameters:
        """A copy with ``changes`` made; the copy is checked like any other."""
        known = {f.name for f in dataclasses.fields(self)}
        for name in changes:
            if name not in known:
                raise ParameterError('%s is not a tree parameter' % name)
        return dataclasses.replace(self, **changes)

    def to_dict(self) -> dict[str, Any]:
        """The record as JSON-ready values."""
        return dataclasses.asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any], dropped: list[str] | None = None) -> TreeParameters:
        """The record a dictionary describes.

        A key the record does not have (written by a later version) is left
        out and appended to ``dropped`` where one is given. A field the
        dictionary does not mention keeps its default.
        """
        known = {f.name: f for f in dataclasses.fields(cls)}
        values: dict[str, Any] = {}
        for name, value in data.items():
            if name not in known:
                if dropped is not None:
                    dropped.append(name)
                continue
            if known[name].type in ('int', int) and isinstance(value, float) and value.is_integer():
                value = int(value)
            values[name] = value
        return cls(**values)


def parse_assignments(base: TreeParameters, assignments: Sequence[str]) -> TreeParameters:
    """``base`` with each ``NAME=VALUE`` of ``assignments`` applied, in order, and the result checked.

    The value is read as the kind the parameter is: a whole number, a number or one of the words a
    choice allows. A name that is no parameter raises :class:`ParameterError` listing the names
    nearest it.
    """
    kinds = {f.name: f.type for f in dataclasses.fields(TreeParameters)}
    changes: dict[str, Any] = {}
    for assignment in assignments:
        name, equals, text = assignment.partition('=')
        name, text = name.strip(), text.strip()
        if not equals or not name:
            raise ParameterError('%r is not NAME=VALUE' % assignment)
        if name not in kinds:
            near = difflib.get_close_matches(name, kinds, n=3)
            raise ParameterError('%s is not a tree parameter%s' % (name, ' (did you mean %s?)' % ', '.join(near) if near else ''))
        kind = kinds[name]
        try:
            if kind in ('int', int):
                number = float(text)
                if not number.is_integer():
                    raise ValueError
                changes[name] = int(number)
            elif kind in ('float', float):
                changes[name] = float(text)
            else:
                changes[name] = text
        except ValueError:
            raise ParameterError('%s is %s: %r is not' % (name, 'a whole number' if kind in ('int', int) else 'a number',
                                                           text)) from None
    return base.changed(**changes)


def controls() -> dict[str, Control]:
    """Each numeric parameter's :class:`Control`, in declaration order."""
    return {f.name: f.metadata['control'] for f in dataclasses.fields(TreeParameters)
            if 'control' in f.metadata}
