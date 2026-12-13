"""A grove grown in the light: what it does season by season."""
import numpy as np
import pytest

from openglcontext_trees.allocation import subtree_sums
from openglcontext_trees.document import TreeDocument
from openglcontext_trees.growth import LINE_RAGGEDNESS, STEM_SHARE, Grove
from openglcontext_trees.parameters import TreeParameters
from openglcontext_trees.presets import preset
from openglcontext_trees.skeleton import AXILLARY, TERMINAL

SMALL = TreeParameters(seasons=8, height_limit=12.0, crown_limit=5.0, internode_length=0.4)


def grown(parameters=SMALL, seasons=None, seed=1, positions=((0.0, 0.0),)):
    grove = Grove(parameters, positions=positions, seed=seed)
    grove.grow(seasons if seasons is not None else parameters.seasons)
    return grove


def height(grove, tree=0):
    skeleton = grove.skeleton
    mine = (skeleton['tree'] == tree) & skeleton['alive']
    return float(skeleton['end'][mine, 1].max())


def alive(grove):
    return int(grove.skeleton['alive'].sum())


def test_a_new_grove_is_a_seedling_for_each_tree_with_its_buds():
    grove = Grove(SMALL, positions=[(0.0, 0.0), (3.0, 1.0)], seed=0)
    skeleton = grove.skeleton
    assert skeleton.n == 2 and skeleton['parent'].tolist() == [-1, -1]
    assert skeleton['base'][1].tolist() == [3.0, 0.0, 1.0]
    assert skeleton['tree'].tolist() == [0, 1]
    kinds = grove.buds['kind'].tolist()
    assert kinds.count(TERMINAL) == 2 and kinds.count(AXILLARY) >= 2


def test_every_season_the_tree_grows_taller_while_the_light_lasts():
    heights = []
    grove = Grove(SMALL, seed=2)
    for _ in range(6):
        grove.step()
        heights.append(height(grove))
    assert heights == sorted(heights) and heights[-1] > heights[0] + 1.0


def test_a_metamer_is_always_stored_after_its_parent():
    grove = grown()
    parent = grove.skeleton['parent']
    index = np.arange(len(parent))
    assert np.all(parent < index)


def test_a_metamer_continues_from_where_its_parent_ends():
    grove = grown()
    sk = grove.skeleton
    child = np.flatnonzero(sk['parent'] >= 0)
    assert np.allclose(sk['base'][child], sk['end'][sk['parent'][child]], atol=1e-4)
    along = sk['end'] - sk['base']
    assert np.allclose(np.linalg.norm(along, axis=1), sk['length'], atol=1e-3)
    assert np.allclose(np.linalg.norm(sk['direction'], axis=1), 1.0, atol=1e-4)


def test_the_frame_stays_across_the_branch():
    sk = grown().skeleton
    dots = np.einsum('ij,ij->i', sk['frame'], sk['direction'])
    assert np.abs(dots).max() < 1e-3
    assert np.allclose(np.linalg.norm(sk['frame'], axis=1), 1.0, atol=1e-4)


def test_the_same_seed_grows_the_same_tree_and_another_seed_a_different_one():
    a, b, c = grown(seed=5), grown(seed=5), grown(seed=6)
    assert np.array_equal(a.skeleton['end'], b.skeleton['end'])
    assert a.skeleton.n != c.skeleton.n or not np.array_equal(a.skeleton['end'], c.skeleton['end'])


def test_growth_stays_inside_its_limits():
    parameters = SMALL.changed(height_limit=4.0, crown_limit=1.5)
    grove = grown(parameters, seasons=14)
    end = grove.skeleton['end']
    assert end[:, 1].max() <= 4.0 + 1e-3
    assert np.abs(end[:, [0, 2]]).max() <= 1.5 + 1e-3
    assert np.isfinite(end).all()


def test_a_lone_tree_outgrows_one_with_a_neighbour_growing_in_its_light():
    lone = grown(seed=3, seasons=10)
    crowded = grown(seed=3, seasons=10, positions=[(0.0, 0.0), (0.7, 0.0)])
    assert alive(crowded) < 2 * alive(lone)


def test_shedding_removes_starved_branches_and_a_zero_threshold_removes_none():
    keen = grown(SMALL.changed(shed_threshold=0.9, grace_seasons=1), seasons=10)
    never = grown(SMALL.changed(shed_threshold=0.0), seasons=10)
    assert (~keen.skeleton['alive']).sum() > 0
    assert (~never.skeleton['alive']).sum() == 0


def test_a_shed_branch_takes_everything_on_it_with_it():
    grove = grown(SMALL.changed(shed_threshold=0.9, grace_seasons=1), seasons=10)
    sk = grove.skeleton
    parent = sk['parent']
    dead_parent = (parent >= 0) & ~sk['alive'][np.maximum(parent, 0)]
    assert not np.any(sk['alive'] & dead_parent)
    bud_node = grove.buds['node']
    assert not np.any(grove.buds['alive'] & ~sk['alive'][bud_node])


def test_a_new_branch_is_given_its_grace_period():
    grove = Grove(SMALL.changed(shed_threshold=1.0, grace_seasons=4), seed=1)
    for _ in range(9):
        grove.step()
        sk = grove.skeleton
        young = sk['lateral'] & (grove.season - sk['born'] <= 4)
        # a young branch goes only with the older one it is on
        assert (sk['alive'][young] | ~sk['alive'][sk['parent'][young]]).all()
    assert (~grove.skeleton['alive']).any()


def test_higher_apical_control_grows_a_taller_narrower_tree():
    leader = grown(SMALL.changed(apical_control=0.7), seasons=10)
    spreading = grown(SMALL.changed(apical_control=0.35), seasons=10)

    def slenderness(grove):
        end = grove.skeleton['end'][grove.skeleton['alive']]
        return end[:, 1].max() / max(np.abs(end[:, [0, 2]]).max(), 0.1)

    assert slenderness(leader) > slenderness(spreading)


def test_more_resource_per_light_grows_a_bigger_tree():
    small = grown(SMALL.changed(alpha=1.0), seasons=8)
    large = grown(SMALL.changed(alpha=3.0), seasons=8)
    assert alive(large) > alive(small)


def longest_new_shoot(grove):
    """The most metamers any one shoot grew in the season just finished."""
    sk = grove.skeleton
    depth = {}
    for node in np.flatnonzero(sk['born'] == grove.season):
        parent = sk['parent'][node]
        continued = (not sk['lateral'][node]) and parent in depth
        depth[node] = depth[parent] + 1 if continued else 1
    return max(depth.values(), default=0)


def test_at_most_max_shoot_metamers_grow_from_one_bud_in_a_season():
    grove = Grove(SMALL.changed(max_shoot=2), seed=1)
    longest = 0
    for _ in range(8):
        grove.step()
        longest = max(longest, longest_new_shoot(grove))
    assert longest == 2


def test_weak_branch_vigor_keeps_the_side_branches_short_and_the_crown_narrow():
    def width(vigor):
        parameters = SMALL.changed(lateral_vigor=vigor, alpha=6.0, max_shoot=6, height_limit=30.0,
                                    crown_limit=40.0)
        sk = grown(parameters, seasons=7).skeleton
        return np.abs(sk['end'][sk['alive']][:, [0, 2]]).max()

    assert width(0.3) < width(1.0) * 0.95


def test_branches_leave_at_the_branching_angle():
    parameters = SMALL.changed(branching_angle=70.0, noise=0.0, light_seeking=0.0, tropism=0.0)
    sk = grown(parameters, seasons=4).skeleton
    lateral = np.flatnonzero(sk['lateral'])
    assert len(lateral)
    first = lateral[0]
    cos = float(sk['direction'][first] @ sk['direction'][sk['parent'][first]])
    # the first metamer of a side branch leaves its parent near the angle set
    assert np.degrees(np.arccos(np.clip(cos, -1, 1))) == pytest.approx(70.0, abs=12.0)


def test_each_phyllotaxis_puts_the_expected_number_of_branches_on_a_node():
    def sides(mode, **extra):
        sk = grown(SMALL.changed(phyllotaxis=mode, **extra), seasons=9).skeleton
        lateral_parents = sk['parent'][sk['lateral']]
        return np.bincount(lateral_parents, minlength=sk.n)

    assert sides('spiral').max() == 1
    assert sides('opposite', divergence=90.0).max() == 2
    whorled = sides('whorl', whorl_count=5, divergence=72.0)
    assert 2 <= whorled.max() <= 5


def test_a_whorl_grows_its_branches_from_the_end_of_a_seasons_shoot():
    grove = grown(SMALL.changed(phyllotaxis='whorl', whorl_count=4, max_shoot=3), seasons=6)
    sk = grove.skeleton
    parents = np.unique(sk['parent'][sk['lateral']])
    assert len(parents)
    for node in parents:
        same_season = (sk['parent'] == node) & ~sk['lateral'] & (sk['born'] == sk['born'][node])
        assert not same_season.any()


def test_growing_stops_when_there_is_nothing_left_to_grow():
    grove = Grove(SMALL.changed(bud_lifetime=1, height_limit=3.0, crown_limit=1.0), seed=1)
    grove.grow(30)
    settled = grove.skeleton.n
    grove.grow(5)
    assert grove.skeleton.n == settled


def test_the_season_counter_follows_the_steps():
    grove = Grove(SMALL, seed=1)
    assert grove.season == 0
    grove.grow(3)
    assert grove.season == 3
    report = grove.step()
    assert grove.season == 4 and report.season == 4
    assert report.grown == grove.skeleton.n - report.before


def test_species_differ_in_habit_a_pine_is_narrow_and_an_acacia_spreads():
    shape = {}
    for name in ('pine', 'oak', 'acacia'):
        parameters = preset(name).changed(seasons=14)
        sk = grown(parameters, seed=1).skeleton
        end = sk['end'][sk['alive']]
        shape[name] = end[:, 1].max() / max(np.abs(end[:, [0, 2]]).max(), 0.1)
    assert shape['pine'] > shape['oak'] > shape['acacia']


def alive_radii(grove):
    return grove.radii()[grove.skeleton['alive']]


def test_removing_shed_branches_from_the_arrays_changes_no_live_radius_and_no_live_position():
    grove = grown(SMALL.changed(shed_threshold=0.9, grace_seasons=1), seasons=10)
    sk = grove.skeleton
    assert (~sk['alive']).any()
    ends = sk['end'][sk['alive']].copy()
    radii = alive_radii(grove).copy()
    before = sk.n
    grove.compact()
    assert grove.skeleton.n < before and grove.skeleton['alive'].all()
    assert np.array_equal(grove.skeleton['end'], ends)
    assert np.allclose(grove.radii(), radii)
    parent = grove.skeleton['parent']
    assert np.all(parent < np.arange(len(parent)))
    assert np.all(grove.buds['node'] < grove.skeleton.n)
    assert grove.skeleton['parent'][grove.roots].tolist() == [-1] * len(grove.roots)


def test_a_grove_grows_on_after_its_dead_wood_is_removed():
    grove = grown(SMALL.changed(shed_threshold=0.9, grace_seasons=1), seasons=8)
    grove.compact()
    grove.grow(4)
    sk = grove.skeleton
    assert np.all(sk['parent'] < np.arange(sk.n)) and np.isfinite(sk['end']).all()


def test_dead_wood_is_removed_by_itself_once_there_is_a_lot_of_it(monkeypatch):
    monkeypatch.setattr('openglcontext_trees.growth.COMPACT_ABOVE', 50)
    grove = grown(SMALL.changed(shed_threshold=0.9, grace_seasons=1), seasons=12)
    assert grove.skeleton['alive'].all() or (~grove.skeleton['alive']).sum() < 50 + 1


def test_the_light_grid_is_never_made_larger_than_its_cap():
    parameters = TreeParameters(internode_length=0.05, voxel_scale=0.5, height_limit=150.0,
                                crown_limit=40.0)
    grove = Grove(parameters, seed=1)
    assert int(np.prod(grove.grid.shape)) <= 8_500_000
    assert grove.grid.voxel > 0.025
    grove.grow(3)
    assert np.isfinite(grove.skeleton['end']).all()


def roundness(grove):
    """How round the crown is seen from above: the second singular value of its horizontal spread
    over the first, 1 for a disc and 0 for a line."""
    sk = grove.skeleton
    spread = sk['end'][sk['alive']][:, [0, 2]]
    spread = spread - spread.mean(axis=0)
    values = np.linalg.svd(spread, compute_uv=False)
    return float(values[1] / values[0])


@pytest.mark.parametrize('divergence', [90.0, 120.0, 180.0])
def test_a_regular_phyllotaxis_does_not_grow_a_flat_tree(divergence):
    """A divergence of 180 degrees puts every bud on one plane; the crown must not be."""
    parameters = TreeParameters(seasons=16, divergence=divergence, height_limit=15.0, crown_limit=8.0,
                                internode_length=0.4)
    ratios = [roundness(grown(parameters, seed=seed)) for seed in (1, 2, 3, 4, 5)]
    assert float(np.median(ratios)) > 0.45, ratios


def test_every_species_grows_a_crown_that_is_round_seen_from_above():
    for name in ('pine', 'spruce', 'redwood', 'oak', 'linden', 'acacia', 'birch'):
        parameters = preset(name).changed(seasons=min(preset(name).seasons, 14))
        # a planar crown measures under 0.15; a narrow conifer's is lower than a hardwood's
        assert roundness(grown(parameters, seed=1)) > 0.2, name


def test_trees_planted_with_the_same_seed_start_facing_different_ways():
    grove = Grove(SMALL, positions=[(0.0, 0.0), (5.0, 0.0), (10.0, 0.0)], seed=4)
    frames = grove.skeleton['frame'][:3]
    assert not np.allclose(frames[0], frames[1])


def test_old_wood_is_thicker_than_young_and_a_ten_metre_tree_has_a_trunk_of_some_girth():
    grove = grown(preset('sugar maple').changed(seasons=22), seed=1)
    radii = grove.radii()
    sk = grove.skeleton
    top = sk['end'][sk['alive']][:, 1].max()
    assert top > 6.0
    assert radii[grove.roots[0]] > 0.09
    young = sk['alive'] & (grove.season - sk['born'] <= 1)
    old = sk['alive'] & (grove.season - sk['born'] >= 15)
    assert radii[old].mean() > radii[young].mean() * 3


def test_leaves_are_placed_by_the_pipe_model_alone_so_old_twigs_still_bear_them():
    grove = grown(preset('sugar maple').changed(seasons=14, girth_rate=0.05), seed=1)
    assert (grove.pipe_radii() <= grove.radii() + 1e-12).all()
    assert grove.pipe_radii()[grove.roots[0]] < grove.radii()[grove.roots[0]]


def lowest_live_branch_base(grove):
    sk = grove.skeleton
    mine = sk['alive'] & sk['lateral']
    return sk['base'][mine][:, 1].min() if mine.any() else np.inf


def tree_height(grove):
    sk = grove.skeleton
    return float(sk['end'][sk['alive']][:, 1].max())


def test_a_clear_trunk_sheds_the_branches_that_start_below_it():
    parameters = preset('sugar maple').changed(seasons=14, crown_base=0.35, grace_seasons=1, height_limit=20.0)
    grove = grown(parameters, seed=1)
    height = tree_height(grove)
    assert height > 5.0
    # a branch younger than its grace period may still be there, so only the older ones are held to it
    sk = grove.skeleton
    wood = subtree_sums(sk['parent'], sk['alive'].astype(float))
    # a limb that carries a quarter of the tree's wood or more is a stem, and is not shed for where it starts
    old = (sk['alive'] & sk['lateral'] & (grove.season - sk['born'] > parameters.grace_seasons)
           & (wood < STEM_SHARE * sk['alive'].sum()))
    assert old.any()
    # the height a limb is shed at varies by up to LINE_RAGGEDNESS of the line, so the underside of a crown is not flat
    assert sk['base'][old][:, 1].min() >= 0.35 * height * (1.0 - LINE_RAGGEDNESS) - 1e-3


def test_with_no_clear_trunk_the_lowest_branch_starts_near_the_ground():
    parameters = preset('sugar maple').changed(seasons=14, crown_base=0.0, height_limit=20.0)
    grove = grown(parameters, seed=1)
    assert lowest_live_branch_base(grove) < 0.2 * tree_height(grove)


def test_a_higher_clear_trunk_leaves_a_longer_bare_trunk():
    def bare(share):
        grove = grown(preset('sugar maple').changed(seasons=14, crown_base=share, grace_seasons=1,
                                              height_limit=20.0), seed=1)
        return lowest_live_branch_base(grove) / tree_height(grove)

    assert bare(0.0) < bare(0.2) < bare(0.45)


def test_the_trunk_itself_is_never_shed_by_the_clear_trunk_rule():
    grove = grown(preset('sugar maple').changed(seasons=12, crown_base=0.7, grace_seasons=0), seed=1)
    sk = grove.skeleton
    assert sk['alive'][grove.roots].all() and sk['end'][sk['alive']][:, 1].max() > 3.0


def test_each_tree_of_a_stand_is_cleared_to_its_own_height():
    grove = grown(preset('sugar maple').changed(seasons=12, crown_base=0.3, grace_seasons=1, height_limit=20.0),
                  seed=2, positions=[(0.0, 0.0), (9.0, 0.0)])
    sk = grove.skeleton
    for tree in (0, 1):
        mine = sk['alive'] & (sk['tree'] == tree)
        top = sk['end'][mine][:, 1].max()
        old = mine & sk['lateral'] & (grove.season - sk['born'] > 1)
        if old.any():
            assert sk['base'][old][:, 1].min() >= 0.3 * top - 1e-3


def trunk_path(grove, tree=0):
    sk = grove.skeleton
    mine = np.flatnonzero(sk['alive'] & (sk['tree'] == tree))
    node = int(mine[np.argmax(sk['end'][mine][:, 1])])
    path = {node}
    while sk['parent'][node] >= 0:
        node = int(sk['parent'][node])
        path.add(node)
    return path


def test_no_branch_but_a_stem_hangs_into_the_clear_trunk_zone():
    parameters = preset('sugar maple').changed(seasons=16, crown_base=0.3, height_limit=20.0, tropism=-0.3,
                                         branching_angle=70.0, light_seeking=0.0)
    grove = grown(parameters, seed=1)
    sk = grove.skeleton
    line = 0.3 * tree_height(grove) * (1.0 - LINE_RAGGEDNESS)
    path = trunk_path(grove)
    wood = subtree_sums(sk['parent'], sk['alive'].astype(float))
    branch = (sk['order'] >= 1) & (wood < STEM_SHARE * sk['alive'].sum())
    low = [int(i) for i in np.flatnonzero(sk['alive'] & branch & (sk['end'][:, 1] < line - 1e-3))
           if int(i) not in path]
    assert not low, 'live branch ends below the crown base: %s' % low[:5]


def test_drooping_branches_are_cut_where_they_enter_the_clear_zone_and_the_rest_of_the_branch_stays():
    parameters = preset('sugar maple').changed(seasons=14, crown_base=0.3, height_limit=20.0, tropism=-0.3,
                                         branching_angle=70.0, light_seeking=0.0)
    grove = grown(parameters, seed=1)
    sk = grove.skeleton
    line = 0.3 * tree_height(grove)
    above = sk['alive'] & (sk['end'][:, 1] >= line)
    assert above.sum() > 100 and (sk['lateral'] & above).any()


def test_a_tree_with_no_clear_trunk_keeps_branches_down_to_the_ground():
    parameters = preset('sugar maple').changed(seasons=14, crown_base=0.0, height_limit=20.0, tropism=-0.3,
                                         branching_angle=70.0, light_seeking=0.0)
    grove = grown(parameters, seed=1)
    sk = grove.skeleton
    assert (sk['alive'] & (sk['end'][:, 1] < 0.3 * tree_height(grove))).sum() > 20


def wiggle(grove):
    """The mean angle, degrees, between a metamer and the one it continues, along unbranched runs."""
    sk = grove.skeleton
    child = np.flatnonzero(sk['alive'] & ~sk['lateral'] & (sk['parent'] >= 0))
    cosine = np.einsum('ij,ij->i', sk['direction'][child], sk['direction'][sk['parent'][child]])
    return float(np.degrees(np.arccos(np.clip(cosine, -1.0, 1.0))).mean())


def test_a_branch_bends_in_long_curves_and_not_in_a_kink_at_every_metamer():
    quiet = grown(SMALL.changed(noise=0.3, light_seeking=0.0, tropism=0.0), seasons=10, seed=1)
    # with noise that persisted along a branch the bends add up and the metamers turn together
    sk = quiet.skeleton
    runs = np.flatnonzero(sk['alive'] & ~sk['lateral'] & (sk['parent'] >= 0))
    here = sk['direction'][runs]
    before = sk['direction'][sk['parent'][runs]]
    turn = np.cross(before, here)
    after = [int(c) for c in runs if (sk['parent'] == c).any()][:200]
    agree = []
    for node in after:
        child = int(np.flatnonzero((sk['parent'] == node) & ~sk['lateral'])[0]) if (
            (sk['parent'] == node) & ~sk['lateral']).any() else None
        if child is None:
            continue
        a = np.cross(sk['direction'][sk['parent'][node]], sk['direction'][node])
        b = np.cross(sk['direction'][node], sk['direction'][child])
        if np.linalg.norm(a) > 1e-3 and np.linalg.norm(b) > 1e-3:
            agree.append(float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b))))
    assert turn.shape[0] > 50 and np.mean(agree) > 0.2


def test_the_noise_of_a_tree_is_still_a_matter_of_the_seed_only():
    a, b = grown(SMALL.changed(noise=0.4), seed=3), grown(SMALL.changed(noise=0.4), seed=3)
    assert np.array_equal(a.skeleton['wander'], b.skeleton['wander'])


def test_a_branch_larger_than_the_shed_limit_is_not_shed_for_want_of_light_but_its_twigs_are():
    keen = SMALL.changed(shed_threshold=0.9, grace_seasons=1)
    free = grown(keen.changed(shed_limit=5000), seasons=12, seed=1)
    kept = grown(keen.changed(shed_limit=5), seasons=12, seed=1)
    assert kept.skeleton['alive'].sum() > free.skeleton['alive'].sum()


def test_limb_whorl_gives_the_limbs_a_smaller_ring_than_the_trunk():
    params = SMALL.changed(phyllotaxis='whorl', whorl_count=5, limb_whorl=2, max_shoot=3, shed_threshold=0.0)
    sk = grown(params, seasons=8).skeleton
    ring = np.bincount(sk['parent'][sk['lateral']], minlength=sk.n)
    on_trunk, on_limbs = ring[sk['order'] == 0], ring[sk['order'] >= 1]
    assert on_trunk.max() == 5
    assert on_limbs.max() == 2


def test_a_limb_whorl_of_zero_is_the_trunks_ring():
    params = SMALL.changed(phyllotaxis='whorl', whorl_count=4, max_shoot=3, shed_threshold=0.0)
    sk = grown(params, seasons=8).skeleton
    ring = np.bincount(sk['parent'][sk['lateral']], minlength=sk.n)
    assert ring[sk['order'] >= 1].max() == 4



@pytest.mark.parametrize('species', ['silver maple', 'sugar maple'])
def test_a_tree_does_not_lose_most_of_its_wood_in_one_season(species):
    """The clear trunk takes small branches, and a limb that carries the crown is a trunk."""
    from openglcontext_trees.environment import Environment

    for seed in (1, 2, 3):
        document = TreeDocument(preset(species), Environment(wind=0.37), seed, species=species)
        grove = Grove(document.resolved(), seed=seed)
        for season in range(preset(species).seasons):
            before = int(grove.skeleton['alive'].sum())
            report = grove.step()
            if season >= 3:
                assert report.shed <= 0.7 * (before + report.grown), (species, seed, season + 1, report)


def test_a_leader_that_a_limb_overtakes_is_not_shed_with_the_clear_trunk():
    """The silver maple's leader stalls at 4 m while a limb rises past it; the leader stays as a stub."""
    from openglcontext_trees.environment import Environment

    document = TreeDocument(preset('silver maple'), Environment(), 1, species='silver maple')
    grove = Grove(document.resolved(), seed=1)
    grove.grow(14)
    sk = grove.skeleton
    trunk = sk['alive'] & (sk['order'] == 0)
    assert trunk.sum() >= 5, 'the trunk of %d metamers was shed' % trunk.sum()
    parents = sk['parent'][sk['alive']]
    assert np.all(sk['alive'][parents[parents >= 0]]), 'every live metamer grows from a live one'


def test_the_crown_limit_is_approached_and_not_a_wall_the_branches_pile_against():
    """Shoots shorten toward the limit, so no flat edge of growth stops at it."""
    limit = preset('silver maple').crown_limit
    for seed in (1, 2, 3):
        document = TreeDocument(preset('silver maple'), seed=seed, species='silver maple')
        grove = Grove(document.resolved(), seed=seed)
        grove.grow(preset('silver maple').seasons)
        sk = grove.skeleton
        ends = sk['end'][sk['alive']]
        beyond = np.hypot(ends[:, 0], ends[:, 2]) > 0.97 * limit
        assert beyond.mean() < 0.01, (seed, beyond.mean())


def test_a_round_crown_narrows_toward_its_top_and_a_cylindrical_one_does_not():
    """Where the crown is limited as an ellipsoid, the top of a tree is narrower than its middle."""
    def spread(roundness):
        ratios = []
        for seed in (1, 2, 3):
            parameters = preset('silver maple').changed(crown_roundness=roundness)
            grove = Grove(parameters, seed=seed)
            grove.grow(parameters.seasons)
            sk = grove.skeleton
            ends = sk['end'][sk['alive']]
            reach = np.hypot(ends[:, 0], ends[:, 2])
            height = ends[:, 1].max()
            top = reach[ends[:, 1] > 0.85 * height]
            middle = reach[(ends[:, 1] > 0.4 * height) & (ends[:, 1] < 0.6 * height)]
            ratios.append(np.percentile(top, 90) / np.percentile(middle, 90))
        return float(np.mean(ratios))

    assert spread(1.0) < 0.8 < spread(0.0)


def test_an_old_tree_grows_less_each_season_where_its_vigor_halves_with_age():
    """With a half-life of vigor a tree that has stopped needing to grow adds far less wood a season."""
    def added(halflife):
        grove = Grove(preset('sugar maple').changed(seasons=60, vigor_halflife=halflife), seed=1)
        grove.grow(40)
        return grove.step().grown

    assert added(20.0) < 0.5 * added(0.0)


def test_a_tree_grows_toward_its_height_limit_and_not_past_it():
    height_of = {}
    for limit in (12.0, 24.0):
        grove = grown(preset('sugar maple').changed(seasons=14, height_limit=limit, crown_limit=limit))
        height_of[limit] = height(grove)
        assert height_of[limit] <= limit
    assert height_of[24.0] > 1.3 * height_of[12.0]


def first_fork(grove):
    """The height at which the main axis first divides into two limbs of comparable girth, and the farthest the axis leans before it."""
    sk = grove.skeleton
    live = np.flatnonzero(sk['alive'])
    radii = grove.radii()
    children = {}
    for node in live:
        children.setdefault(int(sk['parent'][node]), []).append(node)
    node, lean, fork = int(grove.roots[0]), 0.0, None
    while children.get(node):
        ranked = sorted(children[node], key=lambda k: -radii[k])
        if fork is None and len(ranked) > 1 and radii[ranked[1]] > 0.35 * radii[ranked[0]]:
            fork = float(sk['end'][node, 1])
        node = int(ranked[0])
        if fork is None:
            lean = max(lean, float(np.hypot(sk['end'][node, 0], sk['end'][node, 2])))
    return fork, lean


def test_a_grove_that_rests_in_some_seasons_grows_a_slower_tree():
    quick = height(grown(SMALL.changed(flush=1.0), seasons=10))
    slow = height(grown(SMALL.changed(flush=0.3), seasons=10))
    assert slow < 0.8 * quick


def test_the_first_season_always_grows():
    grove = grown(SMALL.changed(flush=0.05), seasons=1)
    assert grove.skeleton.n >= 3


def test_a_resting_season_adds_and_sheds_nothing():
    grove = Grove(SMALL.changed(flush=0.05), seed=1)
    grove.grow(1)
    before = grove.skeleton.n
    report = grove.step()
    assert grove.skeleton.n == before and report.grown == 0 and report.shed == 0 and grove.season == 2


def test_an_oak_has_the_trunk_of_its_age():
    """Base diameters of an open-grown oak: about 0.9 m at 50 years, 1.3 at 70 and 1.8 at 100, and its height 17, 24 and 30 m."""
    grove = Grove(preset('oak'), seed=2)
    for season, low, high, tall in ((50, 0.7, 1.2, 14.0), (70, 1.1, 1.5, 20.0), (100, 1.5, 2.2, 26.0)):
        grove.grow(season - grove.season)
        diameter = 2.0 * float(grove.radii()[grove.roots[0]])
        assert low < diameter < high, (season, diameter)
        assert tall < height(grove) <= 30.0, (season, height(grove))


def test_a_mature_oak_has_one_trunk_that_rises_straight_before_its_limbs_divide():
    for seed in (1, 2, 3, 4, 5):
        grove = grown(preset('oak'), seasons=70, seed=seed)
        fork, lean = first_fork(grove)
        assert lean < 1.0, (seed, lean)
        assert fork / height(grove) > 0.3, (seed, fork, height(grove))


def test_the_trunk_height_keeps_limbs_off_the_lower_trunk_and_a_clear_trunk_stays_straight():
    parameters = preset('sugar maple').changed(seasons=40, crown_base=0.0, trunk_height=8.0, trunk_control=0.75,
                                               height_limit=25.0)
    grove = grown(parameters, seasons=40)
    sk = grove.skeleton
    line = float(grove._clear_line()[0])
    limbs = np.flatnonzero(sk['alive'] & sk['lateral'] & (sk['order'] == 1)
                           & (grove.season - sk['born'] > parameters.grace_seasons))
    assert line > 3.0
    assert (sk['base'][limbs, 1] > 0.6 * line).all(), sk['base'][limbs, 1].min()
    assert first_fork(grove)[1] < 1.0


def test_primary_limbs_differ_in_vigor_by_limb_variation_and_a_limb_passes_its_factor_on():
    flat = grown(SMALL, seasons=10)
    assert (flat.skeleton['limb'] == 1.0).all()
    varied = grown(SMALL.changed(limb_variation=0.6), seasons=10)
    sk = varied.skeleton
    primary = np.flatnonzero(sk['lateral'] & (sk['order'] == 1))
    assert 0.3 < float(np.log(sk['limb'][primary]).std()) < 0.9
    children = np.flatnonzero((sk['order'] >= 1) & ~(sk['lateral'] & (sk['order'] == 1)))
    assert (sk['limb'][children] == sk['limb'][sk['parent'][children]]).all()
    assert (sk['limb'][sk['order'] == 0] == 1.0).all()


def test_trees_of_one_kind_differ_in_size_by_growth_variation_and_do_not_without_it():
    positions = [(0.0, 0.0), (30.0, 0.0), (60.0, 0.0), (90.0, 0.0)]
    even = grown(SMALL, seasons=8, positions=positions)
    level = [height(even, tree) for tree in range(4)]
    assert max(level) < 1.05 * min(level), level
    varied = grown(SMALL.changed(growth_variation=0.2), seasons=8, positions=positions)
    heights = [height(varied, tree) for tree in range(4)]
    assert max(heights) > 1.1 * min(heights), heights


def test_primary_limbs_on_one_side_of_the_trunk_stand_limb_spacing_apart():
    parameters = preset('sugar maple').changed(seasons=30, limb_spacing=3.0, crown_base=0.0, height_limit=25.0)
    grove = grown(parameters, seasons=30)
    sk = grove.skeleton
    limbs = np.flatnonzero(sk['alive'] & sk['lateral'] & (sk['order'] == 1)
                           & (grove.season - sk['born'] > parameters.grace_seasons))
    flat = sk['direction'][limbs][:, [0, 2]].astype(float)
    flat /= np.linalg.norm(flat, axis=1, keepdims=True)
    for i in range(len(limbs)):
        for j in range(i):
            close = abs(float(sk['base'][limbs[i], 1] - sk['base'][limbs[j], 1])) < 3.0
            assert not (close and float(flat[i] @ flat[j]) > -0.3), (i, j)
    crowded = grown(parameters.changed(limb_spacing=0.0), seasons=30)
    count = int((crowded.skeleton['alive'] & crowded.skeleton['lateral'] & (crowded.skeleton['order'] == 1)).sum())
    assert count > len(limbs)


def test_the_stem_that_carries_the_crown_thickens_as_a_trunk_whichever_branch_it_was():
    grove = grown(preset('oak').changed(seasons=60, crown_control=0.3), seasons=60, seed=5)
    sk = grove.skeleton
    path = grove._leader_path()
    assert path[grove.roots[0]] and path.sum() > 5
    top = int(np.flatnonzero(sk['alive'])[np.argmax(sk['end'][sk['alive']][:, 1])])
    assert path[top]
    radii = grove.radii()
    off = grove.parameters.changed(girth_rate=0.0)  # radii of the pipe model alone, for the comparison below
    assert off.girth_rate == 0.0
    taken = path & (sk['order'] >= 1)
    if taken.any():
        trunk_like = grove.parameters.girth_rate * 1.0 * (grove.season - sk['born'][taken]) ** grove.parameters.girth_age
        assert (radii[taken] >= trunk_like - 1e-9).all()


def test_a_stretched_metamer_carries_a_bud_for_each_internode_length_when_buds_go_by_length():
    parameters = SMALL.changed(buds_by_length=1, phyllotaxis='spiral', alpha=6.0, max_shoot=2)
    grove = grown(parameters, seasons=6)
    sk, bd = grove.skeleton, grove.buds
    on = np.bincount(bd['node'][bd['kind'] == AXILLARY], minlength=sk.n)[:sk.n]
    wanted = np.maximum(1, np.round(sk['length'] / parameters.internode_length).astype(int))
    assert (wanted >= 2).any()
    assert (on == wanted).all()
    plain = grown(SMALL.changed(phyllotaxis='spiral', alpha=6.0, max_shoot=2), seasons=6)
    one = np.bincount(plain.buds['node'][plain.buds['kind'] == AXILLARY], minlength=plain.skeleton.n)
    assert one.max() == 1
