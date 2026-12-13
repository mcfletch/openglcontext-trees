"""Named species: starting points for the parameters of a kind of tree.

A preset is a :class:`~openglcontext_trees.parameters.TreeParameters` that differs from
the defaults in what makes the species look as it does: how strongly the leader
is favoured (``apical_control``), how the buds sit on the stem, the angle the
branches leave at, whether they droop or rise, how readily shaded branches are
shed, and the foliage. The values are tuned by eye against the habit of each
tree, and every one is free to be edited afterwards.
"""
from __future__ import annotations

from openglcontext_trees.parameters import TreeParameters

__all__ = ['PRESETS', 'preset', 'names']


def _species(**changes: object) -> TreeParameters:
    return TreeParameters().changed(**changes)


#: Species by name, in the order the editor lists them.
PRESETS: dict[str, TreeParameters] = {
    # Whorls of near-horizontal limbs, a straight leader, and the lower limbs
    # shed as the crown closes over them.
    'pine': _species(
        phyllotaxis='whorl', whorl_count=5, divergence=72.0, branching_angle=75.0,
        apical_control=0.66, plagiotropism=0.15, tropism=0.06, light_seeking=0.2, inertia=1.3, shed_threshold=0.0,
        grace_seasons=3, seasons=18, internode_length=0.20, max_shoot=3, leaf_type='needle_pine', leaf_habit='evergreen', leaf_tone=0.04, bark_tone=0.3,
        leaf_size=0.13, leaves_per_node=24, noise=0.06, alpha=1.9, height_limit=30.0, crown_limit=12.0,
        lateral_vigor=0.4, crown_base=0.2, shadow_strength=0.2, foliage_reach=6.0, limb_girth=0.3,
        tip_radius=0.003, pipe_exponent=2.4, limb_whorl=2, girth_rate=0.03, leaf_blue=0.4),
    # A dense cone: short whorled limbs that droop at the ends.
    'spruce': _species(
        phyllotaxis='whorl', whorl_count=5, divergence=72.0, branching_angle=50.0,
        apical_control=0.70, plagiotropism=0.1, tropism=-0.02, light_seeking=0.2, inertia=1.3, shed_threshold=0.0, shadow_strength=0.2, foliage_reach=6.0,
        grace_seasons=4, seasons=24, internode_length=0.25, max_shoot=3, leaf_type='needle_spruce', leaf_habit='evergreen', leaf_tone=0.0, bark_tone=0.2,
        leaf_size=0.5, leaves_per_node=3, noise=0.08, alpha=2.0, crown_limit=14.0,
        lateral_vigor=0.3, limb_girth=0.3, tip_radius=0.003, pipe_exponent=2.4, limb_whorl=2, girth_rate=0.03, leaf_blue=0.3),
    # A very tall column with short drooping limbs and flat needles.
    'redwood': _species(
        phyllotaxis='spiral', branching_angle=88.0, apical_control=0.72, tropism=-0.04,
        plagiotropism=0.18, shed_threshold=0.22, grace_seasons=4, seasons=20, internode_length=0.30,
        max_shoot=4, leaf_type='needle_flat', leaf_habit='evergreen', leaf_tone=0.0, bark_tone=0.08, leaf_size=0.45, leaves_per_node=10,
        noise=0.09, alpha=2.3, lateral_vigor=0.4, tip_radius=0.005, height_limit=60.0,
        crown_limit=12.0, shadow_strength=0.2, crown_base=0.35, limb_girth=0.3, pipe_exponent=2.4, girth_rate=0.07, leaf_blue=0.12),
    # Broad, crooked limbs and a spreading crown.
    'oak': _species(
        shed_limit=5000, girth_rate=0.009, girth_age=1.0, bud_lifetime=3, phyllotaxis='spiral', branching_angle=64.0,
        apical_control=0.6, trunk_control=0.75, crown_control=0.5, trunk_height=7.0, tropism=0.05, noise=0.08, inertia=1.5, light_seeking=0.4, plagiotropism=0.4,
        shadow_depth=8, shadow_strength=0.3, shadow_decay=2.5, crown_base=0.35, grace_seasons=2,
        shed_threshold=0.22, alpha=3.4, max_shoot=1, flush=0.4, pipe_exponent=2.5,
        internode_length=0.4, seasons=70, tip_radius=0.005, fall_tone=0.78, leaf_type='oak',
        leaf_size=0.38, leaf_spray=16, leaves_per_node=24, foliage_reach=8.0, height_limit=30.0,
        crown_limit=20.0, crown_roundness=1.0, limb_variation=0.45, growth_variation=0.08, limb_girth=0.9, buds_by_length=1, branch_support=12, limb_spacing=2.0, trunk_flare=0.9, dead_wood=0, foliage_light=0.15, clump_size=7.0, clump_gaps=0.3),
    # A dense, regular, egg-shaped crown of heart-shaped leaves.
    'linden': _species(
        shed_limit=60, phyllotaxis='spiral', divergence=137.5, branching_angle=46.0, apical_control=0.52,
        tropism=0.20, noise=0.08, light_seeking=0.9, shadow_depth=2, shadow_strength=0.10,
        shadow_decay=2.5, crown_base=0.10, grace_seasons=2, shed_threshold=0.05, internode_length=0.30,
        tip_radius=0.002, foliage_reach=4.0, leaf_type='heart', fall_tone=0.72, leaf_size=0.23,
        leaf_spray=16, leaves_per_node=12, crown_roundness=1.0, limb_girth=0.7),
    # A flat-topped, layered crown of fine compound leaves.
    'acacia': _species(
        shed_limit=60,        phyllotaxis='spiral', branching_angle=62.0, apical_control=0.48, tropism=0.02,
        plagiotropism=0.45, noise=0.16, light_seeking=0.60, shed_threshold=0.10,
        internode_length=0.36, seasons=18, leaf_type='compound', fall_tone=0.70, leaf_size=0.30, leaves_per_node=5,
        height_limit=14.0, crown_limit=12.0),
    # Slender, with a light crown whose ends hang.
    'birch': _species(
        shed_limit=60, phyllotaxis='spiral', branching_angle=40.0, apical_control=0.58,
        tropism=-0.02, noise=0.07, light_seeking=0.9, shadow_depth=2, shadow_strength=0.10,
        shadow_decay=2.5, crown_base=0.15, grace_seasons=2, shed_threshold=0.14, internode_length=0.22,
        seasons=16, foliage_reach=4.0, leaf_type='broadleaf', leaf_tone=0.42, fall_tone=0.70,
        bark_tone=0.95, twig_darkening=0.9, leaf_size=0.26, leaves_per_node=12, leaf_spray=20, tip_radius=0.003,
        alpha=1.9, crown_roundness=0.6, limb_girth=0.7),
    # -- the maples ---------------------------------------------------------
    # Acer saccharum: a dense, oval to round crown on a straight trunk; five-lobed leaves that
    # turn orange and red.
    'sugar maple': _species(
        shed_limit=60, phyllotaxis='opposite', divergence=90.0, branching_angle=42.0, apical_control=0.52,
        tropism=0.35, noise=0.12, alpha=2.3, light_seeking=0.9, shadow_depth=2,
        shadow_strength=0.2, shadow_decay=2.5, crown_base=0.08, grace_seasons=2,
        shed_threshold=0.4, internode_length=0.50, seasons=14, tip_radius=0.006,
        leaf_type='maple', leaf_tone=0.36, fall_tone=0.90, leaf_size=0.5, leaves_per_node=8,
        foliage_reach=4.0, leaf_spray=16, bark_tone=0.30, height_limit=30.0, crown_limit=11.0, pipe_exponent=2.4, crown_roundness=1.0, limb_girth=0.7),
    # Acer rubrum: an oval to round crown on a clear trunk; three-lobed, toothed leaves; the earliest
    # and reddest fall colour.
    'red maple': _species(
        shed_limit=60, phyllotaxis='opposite', divergence=90.0, branching_angle=48.0, apical_control=0.50,
        tropism=0.25, noise=0.14, alpha=2.2, light_seeking=0.9, shadow_depth=2,
        shadow_strength=0.25, shadow_decay=2.5, crown_base=0.22, grace_seasons=2,
        shed_threshold=0.6, internode_length=0.5, seasons=14, tip_radius=0.006,
        leaf_type='maple_red', leaf_tone=0.34, fall_tone=1.0, leaf_size=0.33, leaves_per_node=14,
        foliage_reach=6.0, leaf_spray=16, bark_tone=0.45, height_limit=26.0, crown_limit=9.0, pipe_exponent=2.4, crown_roundness=1.0, limb_girth=0.7),
    # Acer saccharinum: fast and wide, with several limbs that rise and arch from low on the trunk
    # and tips that hang; deeply cut leaves, pale yellow in autumn.
    'silver maple': _species(
        shed_limit=60, phyllotaxis='opposite', divergence=90.0, branching_angle=40.0, apical_control=0.45,
        tropism=0.10, noise=0.20, alpha=2.3, light_seeking=0.9, shadow_depth=2,
        shadow_strength=0.18, shadow_decay=2.5, crown_base=0.12, grace_seasons=2,
        shed_threshold=0.6, internode_length=0.55, seasons=21, tip_radius=0.006,
        leaf_type='maple_silver', leaf_tone=0.40, fall_tone=0.68, leaf_size=0.5, leaves_per_node=16,
        foliage_reach=6.0, leaf_spray=25, bark_tone=0.50, height_limit=28.0, crown_limit=14.0, pipe_exponent=2.5, crown_roundness=1.0, limb_girth=0.7),
    # Acer macrophyllum: the Pacific coast's maple, with a broad crown of heavy limbs and the
    # largest leaves of any maple; dark furrowed bark.
    'bigleaf maple': _species(
        shed_limit=60, phyllotaxis='opposite', divergence=90.0, branching_angle=55.0, apical_control=0.47,
        tropism=0.10, noise=0.22, alpha=2.6, light_seeking=0.9, shadow_depth=2,
        shadow_strength=0.25, shadow_decay=2.5, crown_base=0.15, grace_seasons=2,
        shed_threshold=0.6, internode_length=0.55, seasons=14, tip_radius=0.006,
        girth_rate=0.014, leaf_type='maple', leaf_tone=0.33, fall_tone=0.78, leaf_size=0.55,
        leaves_per_node=10, foliage_reach=4.0, leaf_spray=9, bark_tone=0.12, height_limit=28.0,
        crown_limit=14.0, pipe_exponent=2.3, crown_roundness=1.0, limb_girth=0.7),
    # Acer platanoides: a dense, rounded crown that casts deep shade, on a straight trunk; broad
    # leaves, yellow in autumn.
    'Norway maple': _species(
        shed_limit=60, phyllotaxis='opposite', divergence=90.0, branching_angle=48.0, apical_control=0.50,
        tropism=0.30, noise=0.10, alpha=2.2, light_seeking=0.9, shadow_depth=2,
        shadow_strength=0.25, shadow_decay=2.5, crown_base=0.22, grace_seasons=2,
        shed_threshold=0.6, internode_length=0.5, seasons=14, tip_radius=0.006,
        leaf_type='maple', leaf_tone=0.30, fall_tone=0.72, leaf_size=0.42, leaves_per_node=14,
        foliage_reach=4.0, leaf_spray=16, bark_tone=0.25, height_limit=22.0, crown_limit=8.0, pipe_exponent=2.4, crown_roundness=1.0, limb_girth=0.7),
    # Acer palmatum: a small tree of layered, horizontal branches and fine, slender-lobed leaves
    # that turn crimson.
    'Japanese maple': _species(
        shed_limit=60,        lateral_vigor=0.6,        phyllotaxis='opposite', divergence=90.0, branching_angle=60.0, apical_control=0.5,
        plagiotropism=0.2, tropism=0.1, noise=0.20, alpha=2.2, light_seeking=0.9,
        shadow_depth=2, shadow_strength=0.2, shadow_decay=2.5, crown_base=0.2, grace_seasons=2,
        shed_threshold=0.5, internode_length=0.35, max_shoot=2, seasons=8, tip_radius=0.004,
        leaf_type='maple_japanese', leaf_tone=0.97, fall_tone=1.0, leaf_size=0.4,
        leaves_per_node=24, foliage_reach=4.0, leaf_spray=25, bark_tone=0.40, height_limit=8.0,
        crown_limit=4.0, crown_roundness=0.8, limb_girth=0.7),
}


def names() -> tuple[str, ...]:
    """The species names, in listing order."""
    return tuple(PRESETS)


def preset(name: str) -> TreeParameters:
    """The parameters of a named species."""
    try:
        return PRESETS[name]
    except KeyError:
        raise KeyError('no species %r; the species are %s' % (name, ', '.join(PRESETS))) from None
