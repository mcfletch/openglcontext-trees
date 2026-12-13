"""Species presets, and the site a tree grows on."""
import pytest

from openglcontext_trees.environment import (
    BIOMES,
    NUTRIENT_LEVELS,
    REGIONS,
    Environment,
    resolve,
)
from openglcontext_trees.parameters import TreeParameters
from openglcontext_trees.presets import PRESETS, preset

REQUIRED = ('pine', 'spruce', 'redwood', 'oak', 'linden', 'acacia', 'birch')
MAPLES = ('sugar maple', 'red maple', 'silver maple', 'bigleaf maple', 'Norway maple', 'Japanese maple')


def test_the_named_species_exist():
    for name in REQUIRED:
        assert name in PRESETS, name


def test_each_preset_is_a_valid_distinct_record():
    seen = set()
    for name in PRESETS:
        parameters = preset(name)
        assert isinstance(parameters, TreeParameters)
        seen.add(tuple(sorted(parameters.to_dict().items())))
    assert len(seen) == len(PRESETS)


def test_an_unknown_species_names_the_known_ones():
    with pytest.raises(KeyError, match='pine'):
        preset('baobab')


def test_conifers_carry_needles_and_broadleaves_do_not():
    assert preset('pine').leaf_type.startswith('needle')
    assert preset('oak').leaf_type == 'oak'
    assert preset('acacia').leaf_type == 'compound'


def test_poorer_ground_grows_a_less_vigorous_tree():
    base = preset('pine')
    vigour = []
    for level in ('barren rock', 'poor', 'moderate', 'rich'):
        site = Environment(nutrients=NUTRIENT_LEVELS[level])
        vigour.append(resolve(base, site).alpha)
    assert vigour == sorted(vigour)
    assert vigour[0] < vigour[-1] * 0.6


def test_barren_rock_shortens_the_internodes_and_the_shoots():
    base = preset('pine')
    poor = resolve(base, Environment(nutrients=NUTRIENT_LEVELS['barren rock']))
    assert poor.internode_length < base.internode_length
    assert poor.max_shoot <= base.max_shoot


def test_the_default_site_leaves_a_species_as_it_was_authored():
    base = preset('oak')
    assert resolve(base, Environment()) == base


def test_every_region_and_biome_resolves_to_a_valid_record():
    for region in REGIONS:
        for biome in BIOMES:
            site = Environment(region=region, biome=biome, nutrients=0.4)
            assert isinstance(resolve(preset('sugar maple'), site), TreeParameters)


def test_the_environment_round_trips():
    site = Environment(region='Canadian Shield', biome='boreal forest', nutrients=0.2, wind=0.7)
    assert Environment.from_dict(site.to_dict()) == site


def test_an_environment_out_of_range_is_refused():
    with pytest.raises(ValueError, match='nutrients'):
        Environment(nutrients=2.0)
    with pytest.raises(ValueError, match='region'):
        Environment(region='Atlantis')


def test_the_major_maples_are_there_each_with_its_own_leaf_habit_and_autumn_colour():
    for name in MAPLES:
        assert name in PRESETS, name
        assert PRESETS[name].phyllotaxis == 'opposite' and PRESETS[name].leaf_type.startswith('maple')
        assert PRESETS[name].leaf_habit == 'deciduous'
    kinds = {PRESETS[name].leaf_type for name in MAPLES}
    assert kinds == {'maple', 'maple_red', 'maple_silver', 'maple_japanese'}
    assert PRESETS['red maple'].fall_tone > PRESETS['sugar maple'].fall_tone > PRESETS['silver maple'].fall_tone
    from openglcontext_trees.validation import effective_leaf_length

    assert effective_leaf_length(PRESETS['bigleaf maple']) > 1.4 * effective_leaf_length(PRESETS['sugar maple'])
    assert PRESETS['Japanese maple'].height_limit < 10.0 < PRESETS['sugar maple'].height_limit


def test_conifers_keep_their_needles_and_broadleaves_drop_their_leaves():
    for name in ('pine', 'spruce', 'redwood'):
        assert PRESETS[name].leaf_habit == 'evergreen', name
    for name in ('oak', 'birch', 'linden', *MAPLES):
        assert PRESETS[name].leaf_habit == 'deciduous', name


@pytest.mark.parametrize('species', ['pine', 'spruce', 'redwood'])
def test_a_conifer_leader_stands_straight(species):
    """The tip of the trunk is no more than a tenth of its height off the plumb line from the foot."""
    import numpy as np

    from openglcontext_trees.build import grow
    from openglcontext_trees.document import TreeDocument

    for seed in (1, 2, 3):
        skeleton = grow(TreeDocument(preset(species), seed=seed)).grove.skeleton
        live = np.flatnonzero(skeleton['alive'] & (skeleton['order'] == 0))
        tip = skeleton['end'][live[np.argmax(skeleton['end'][live][:, 1])]]
        assert np.hypot(tip[0], tip[2]) / tip[1] < 0.1, (species, seed)


@pytest.mark.parametrize('species', ['pine', 'spruce', 'redwood'])
def test_a_conifer_carries_foliage_up_its_whole_crown(species):
    """Each of the lower seven tenths of the height above the crown's foot holds at least 2 percent of the foliage cards, and cards reach 90 percent of the height.

    A cone tapers, so its top three tenths hold few cards.
    """
    import numpy as np

    from openglcontext_trees.build import grow
    from openglcontext_trees.document import TreeDocument

    parameters = preset(species)
    for seed in (1, 2):
        tree = grow(TreeDocument(parameters, seed=seed))
        height = float(tree.grove.skeleton['end'][tree.grove.skeleton['alive']][:, 1].max())
        heights = tree.foliage.positions[:, 1]
        foot = max(float(np.percentile(heights, 5)), parameters.crown_base * height)
        bins = np.histogram(heights, bins=10, range=(foot, height))[0] / len(heights)
        assert bins[:7].min() > 0.02, (species, seed, np.round(bins, 3))
        assert heights.max() > foot + 0.9 * (height - foot)


def test_bare_rock_stunts_every_species_and_does_not_stop_it():
    from openglcontext_trees.environment import MINIMUM_ALPHA, Environment, resolve
    from openglcontext_trees.growth import Grove
    for name in ('pine', 'oak', 'sugar maple', 'spruce'):
        rock = resolve(preset(name), Environment(nutrients=0.05))
        assert rock.alpha >= MINIMUM_ALPHA
        grove = Grove(rock.changed(seasons=40), seed=2)
        grove.grow(40)
        sk = grove.skeleton
        assert sk['alive'].sum() > 10, name
        assert sk['end'][sk['alive'], 1].max() < 0.6 * preset(name).height_limit
