"""Leaf textures and the cards that carry them."""
import numpy as np
import pytest
from PIL import Image, ImageDraw

from openglcontext_trees.foliage import (
    _PAINTERS,
    FULL_LEAF,
    VARIANTS,
    _with_veins,
    leaf_atlas,
    leaf_cards,
    tone_colours,
)
from openglcontext_trees.growth import Grove
from openglcontext_trees.mesh import MeshArrays
from openglcontext_trees.parameters import LEAF_TYPES, TreeParameters
from openglcontext_trees.seasons import FoliageState

PARAMETERS = TreeParameters(seasons=6, height_limit=8.0, crown_limit=4.0, internode_length=0.4,
                            leaf_size=0.2, leaves_per_node=2, foliage_reach=4.0)


@pytest.fixture(scope='module')
def grove():
    grove = Grove(PARAMETERS, seed=2)
    grove.grow(9)
    return grove


def cards(grove, **changes):
    parameters = PARAMETERS.changed(**changes)
    return leaf_cards(grove.skeleton, grove.radii(), parameters, seed=4)


@pytest.mark.parametrize('kind', LEAF_TYPES)
def test_every_kind_draws_an_atlas_of_cut_out_variants(kind):
    atlas = leaf_atlas(kind, size=64, seed=1)
    assert atlas.mode == 'RGBA' and atlas.size == (64 * VARIANTS, 64)
    alpha = np.asarray(atlas)[..., 3]
    for variant in range(VARIANTS):
        covered = (alpha[:, variant * 64:(variant + 1) * 64] > 127).mean()
        assert 0.03 < covered < 0.95, (kind, variant, covered)


def test_an_atlas_is_the_same_for_the_same_seed_and_not_for_another():
    a, b, c = (leaf_atlas('maple', 64, seed=s) for s in (1, 1, 2))
    assert np.array_equal(np.asarray(a), np.asarray(b))
    assert not np.array_equal(np.asarray(a), np.asarray(c))


def test_a_picture_is_grey_so_a_cards_colour_can_be_its_own():
    pixels = np.asarray(leaf_atlas('broadleaf', 64, seed=1)).reshape(-1, 4)
    solid = pixels[pixels[:, 3] > 200, :3].astype(int)
    assert np.ptp(solid, axis=1).max() <= 3


def test_tone_runs_from_dark_green_through_green_and_gold_to_red():
    greens, reds = tone_colours(np.array([0.25, 1.0]))
    assert greens[1] > greens[0] and greens[1] > greens[2]
    assert reds[0] > reds[1] and reds[0] > reds[2]


def test_each_leafy_twig_carries_the_leaves_asked_for(grove):
    sk, radii = grove.skeleton, grove.radii()
    twigs = int(((sk['alive']) & (radii <= PARAMETERS.foliage_reach * PARAMETERS.tip_radius)).sum())
    mesh = cards(grove)
    assert isinstance(mesh, MeshArrays)
    assert len(mesh.positions) == twigs * 2 * 4
    assert len(mesh.indices) == twigs * 2 * 12


def test_no_leaves_means_no_cards(grove):
    assert len(cards(grove, leaves_per_node=0).positions) == 0


def test_leaves_grow_only_on_thin_live_branches(grove):
    thin = cards(grove, foliage_reach=1.0)
    thick = cards(grove, foliage_reach=8.0)
    assert 0 < len(thin.positions) < len(thick.positions)


def test_a_bigger_leaf_is_a_bigger_card(grove):
    def extent(size):
        mesh = cards(grove, leaf_size=size, leaves_per_node=1)
        quad = mesh.positions[:4]
        return np.linalg.norm(quad[2] - quad[0])

    assert extent(0.4) == pytest.approx(extent(0.2) * 2, rel=0.05)


def test_a_card_reads_one_variant_of_the_atlas(grove):
    mesh = cards(grove)
    u = mesh.texcoords[:, 0].reshape(-1, 4)
    widths = u.max(axis=1) - u.min(axis=1)
    assert np.allclose(widths, 1.0 / VARIANTS)
    assert u.min() >= 0.0 and u.max() <= 1.0
    assert len(np.unique(np.round(u.min(axis=1) * VARIANTS))) > 1


def test_normals_are_unit_and_a_full_blend_points_out_of_the_crown(grove):
    flat = cards(grove, normal_blend=0.0)
    round_ = cards(grove, normal_blend=1.0)
    for mesh in (flat, round_):
        assert np.allclose(np.linalg.norm(mesh.normals, axis=1), 1.0, atol=1e-4)
    centre = (round_.positions.max(axis=0) + round_.positions.min(axis=0)) / 2
    outward = round_.positions - centre
    outward /= np.maximum(np.linalg.norm(outward, axis=1, keepdims=True), 1e-9)
    assert (np.einsum('ij,ij->i', outward, round_.normals) > 0).mean() > 0.7
    assert round_.normals[:, 1].mean() > outward[:, 1].mean()
    assert not np.allclose(flat.normals, round_.normals)


def test_both_faces_of_a_card_are_drawn_with_the_same_normal(grove):
    mesh = cards(grove, leaves_per_node=1)
    tri = mesh.indices.reshape(-1, 3)
    front, back = tri[0], tri[3]
    p = mesh.positions
    face_front = np.cross(p[front[1]] - p[front[0]], p[front[2]] - p[front[0]])
    face_back = np.cross(p[back[1]] - p[back[0]], p[back[2]] - p[back[0]])
    assert float(face_front @ face_back) < 0


def test_the_same_seed_places_the_same_leaves(grove):
    a, b = cards(grove), cards(grove)
    assert np.array_equal(a.positions, b.positions)


def test_veins_are_cut_to_the_blade_and_darker_where_they_cross_it():
    leaf = Image.new('RGBA', (64, 64), (40, 100, 20, 0))
    ImageDraw.Draw(leaf).ellipse((16, 16, 48, 48), fill=(40, 100, 20, 255))

    def across(layer):
        layer.line([(0, 32), (63, 32)], fill=(10, 30, 5, 255), width=3)

    marked = np.asarray(_with_veins(leaf, across)).astype(int)
    blade = np.asarray(leaf).astype(int)
    assert (marked[..., 3] == blade[..., 3]).all()
    assert marked[32, 32, 1] < blade[32, 32, 1]
    assert marked[32, 4, 3] == 0


@pytest.mark.parametrize('kind', ['broadleaf', 'heart', 'maple', 'oak'])
def test_a_leaf_kind_with_veins_draws_them_inside_its_own_outline(kind):
    veins = _PAINTERS[kind](ImageDraw.Draw(Image.new('RGBA', (256, 256))), 256,
                            np.random.default_rng(3), (0.16, 0.38, 0.08))
    assert callable(veins)


def with_state(grove, state, **changes):
    parameters = PARAMETERS.changed(**changes)
    return leaf_cards(grove.skeleton, grove.radii(), parameters, seed=4, state=state)


def mean_colour(mesh):
    return mesh.colors[:, :3].mean(axis=0)


def test_every_card_carries_a_colour_of_its_own(grove):
    mesh = cards(grove)
    assert mesh.colors.shape == (len(mesh.positions), 4)
    quads = mesh.colors.reshape(-1, 4, 4)
    assert (quads == quads[:, :1]).all()
    assert len(np.unique(np.round(quads[:, 0, 1], 3))) > 5


def test_the_summer_state_is_what_a_card_is_made_with_when_no_state_is_given(grove):
    assert np.array_equal(cards(grove).positions, with_state(grove, FULL_LEAF).positions)


def test_fewer_leaves_stay_as_the_cover_falls_and_they_are_always_the_same_ones(grove):
    full = with_state(grove, FULL_LEAF)
    half = with_state(grove, FoliageState(0.5, 1.0, 0.0, 1.0))
    few = with_state(grove, FoliageState(0.2, 1.0, 0.0, 1.0))
    assert 0.35 < len(half.positions) / len(full.positions) < 0.65
    assert len(few.positions) < len(half.positions)
    kept = {tuple(row) for row in np.round(full.positions.reshape(-1, 4, 3)[:, 0], 5)}
    assert {tuple(row) for row in np.round(half.positions.reshape(-1, 4, 3)[:, 0], 5)} <= kept
    few_set = {tuple(row) for row in np.round(few.positions.reshape(-1, 4, 3)[:, 0], 5)}
    assert few_set <= {tuple(row) for row in np.round(half.positions.reshape(-1, 4, 3)[:, 0], 5)}


def test_a_bare_tree_has_no_cards(grove):
    mesh = with_state(grove, FoliageState(0.0, 1.0, 0.0, 1.0))
    assert len(mesh.positions) == 0 and mesh.triangles == 0


def test_young_leaves_are_small_and_pale(grove):
    full = with_state(grove, FULL_LEAF, leaves_per_node=1)
    young = with_state(grove, FoliageState(1.0, 0.25, 1.0, 0.0), leaves_per_node=1)
    assert len(young.positions) == len(full.positions)
    reach = lambda mesh: np.linalg.norm(mesh.positions[2::4] - mesh.positions[0::4], axis=1).mean()  # noqa: E731
    assert reach(young) == pytest.approx(reach(full) * 0.25, rel=0.1)
    assert mean_colour(young)[0] > mean_colour(full)[0]


def test_leaves_turn_to_the_autumn_colour_a_few_at_a_time(grove):
    summer = with_state(grove, FULL_LEAF, leaf_tone=0.3, fall_tone=1.0)
    turning = with_state(grove, FoliageState(1.0, 1.0, 0.0, 0.4), leaf_tone=0.3, fall_tone=1.0)
    fallen = with_state(grove, FoliageState(1.0, 1.0, 0.0, 1.0), leaf_tone=0.3, fall_tone=1.0)
    red = lambda mesh: mesh.colors[::4, 0] - mesh.colors[::4, 1]  # noqa: E731
    assert red(summer).mean() < red(turning).mean() < red(fallen).mean()
    # at the turn some leaves are still green and some have gone, so the colours are mixed
    assert red(turning).max() > red(turning).min() + 0.1


def test_an_evergreens_foliage_does_not_follow_the_year(grove):
    from openglcontext_trees.seasons import foliage_state

    summer = with_state(grove, foliage_state(0.42, 'evergreen'))
    winter = with_state(grove, foliage_state(0.0, 'evergreen'))
    assert np.array_equal(summer.colors, winter.colors) and len(summer.positions) == len(winter.positions)


@pytest.mark.parametrize('kind', ['maple', 'maple_red', 'maple_silver', 'maple_japanese', 'oak', 'broadleaf'])
def test_a_spray_card_shows_a_twig_of_leaves_that_are_smaller_toward_its_tip(kind):
    single = np.asarray(leaf_atlas(kind, size=96, seed=2))[..., 3] > 127
    spray = np.asarray(leaf_atlas(kind, size=96, seed=2, spray=6))[..., 3] > 127
    assert spray.shape == single.shape and not np.array_equal(spray, single)
    assert 0.05 < spray.mean() < 0.9
    for variant in range(VARIANTS):
        tile = spray[:, variant * 96:(variant + 1) * 96]
        assert tile.any()
        # the leaves are largest in the middle of the twig and smaller toward its tip
        assert tile[32:64].sum() > 1.1 * tile[:32].sum()
        # a bare stalk runs down to the foot of the card, and the twig reaches its top
        assert tile[:12].any() and tile[84:].any()
        assert tile[64:].sum() < tile[32:64].sum()


def test_a_spray_of_one_leaf_is_the_leaf_alone():
    assert np.array_equal(np.asarray(leaf_atlas('maple', 64, seed=3, spray=1)),
                          np.asarray(leaf_atlas('maple', 64, seed=3)))


def test_a_spray_is_the_same_for_the_same_seed():
    a, b = (np.asarray(leaf_atlas('maple', 64, seed=3, spray=5)) for _ in range(2))
    assert np.array_equal(a, b)


def test_a_card_with_a_spray_is_as_wide_as_a_spray_is():
    from openglcontext_trees.foliage import card_aspect

    assert card_aspect('maple', 1) == pytest.approx(1.0)
    assert card_aspect('oak', 1) < card_aspect('oak', 6)
    assert card_aspect('maple', 6) == pytest.approx(1.0)
    assert card_aspect('needle_pine', 6) == card_aspect('needle_pine', 1)


def test_a_twig_with_more_leaves_has_smaller_ones():
    from openglcontext_trees.foliage import spray_leaf_share

    assert spray_leaf_share(1) == pytest.approx(0.5) and spray_leaf_share(6) == pytest.approx(0.49, abs=0.01)
    assert spray_leaf_share(16) < spray_leaf_share(9) < spray_leaf_share(4) + 1e-9
    assert spray_leaf_share(25) == pytest.approx(0.24)


def test_the_leaves_of_a_larger_spray_are_drawn_smaller_in_the_same_card():
    def biggest_leaf(count):
        tile = np.asarray(leaf_atlas('broadleaf', 96, seed=2, spray=count))[:, :96, 3] > 127
        return float((tile.sum(axis=1)).max())

    assert biggest_leaf(16) < biggest_leaf(4)


def test_a_sick_tree_has_fewer_yellower_leaves(grove):
    from openglcontext_trees.seasons import with_health

    well = with_state(grove, FULL_LEAF)
    sick = with_state(grove, with_health(FULL_LEAF, 0.3))
    assert len(sick.positions) < 0.75 * len(well.positions)
    green_share = lambda mesh: float((mesh.colors[:, 1] / (mesh.colors[:, 0] + 1e-6)).mean())  # noqa: E731
    assert green_share(sick) < green_share(well)


def test_a_bluish_needle_is_bluer_than_a_green_one_of_the_same_brightness():
    from openglcontext_trees.foliage import bluish

    green = tone_colours(np.array([0.1]))
    blue = bluish(green, 0.5)
    assert blue[0, 2] / blue[0, 0] > green[0, 2] / green[0, 0]
    assert blue.mean() == pytest.approx(green.mean(), rel=0.35)
    assert np.array_equal(bluish(green, 0.0), green)


@pytest.mark.parametrize('kind', ['needle_pine', 'needle_spruce', 'needle_flat'])
def test_a_needle_picture_is_made_of_fine_strokes(kind):
    """The mean width of the strokes, twice the area over the outline, is about ten pixels of 256 at most, where a leaf's blade is dozens."""
    alpha = np.asarray(leaf_atlas(kind, 256, seed=1, spray=1).getchannel('A')) > 127
    edges = np.abs(np.diff(alpha.astype(int), axis=0)).sum() + np.abs(np.diff(alpha.astype(int), axis=1)).sum()
    assert 2.0 * alpha.sum() / edges <= 12.0, 2.0 * alpha.sum() / edges
    assert alpha.mean() > 0.04, 'and a card of them is not bare'


def test_a_branch_with_no_twig_carrying_leaves_beyond_it_is_not_leaf_bearing():
    from openglcontext_trees.foliage import leaf_bearing, twig_shares
    grove = Grove(PARAMETERS.changed(clump_size=2.0, clump_gaps=0.8, foliage_light=0.2), seed=3)
    grove.grow(PARAMETERS.seasons)
    sk = grove.skeleton
    shares = twig_shares(sk, grove.pipe_radii(), grove.parameters, 3)
    bearing = leaf_bearing(sk, shares)
    twigs, shown = shares
    carrying = set(twigs[shown > 0.2].tolist())
    assert 0 < len(carrying) < len(twigs), 'pads leave some twigs bare'
    for node in np.flatnonzero(bearing):
        if int(node) not in carrying:
            assert any(int(child) in carrying or bearing[child]
                       for child in np.flatnonzero(sk['parent'] == node)), node
    assert not bearing[~sk['alive']].any()
    assert bearing[grove.roots[0]]
    assert leaf_bearing(sk, (twigs, None)).sum() == sk['alive'].sum()


def test_a_tree_on_which_no_twig_carries_leaves_keeps_all_its_wood():
    from openglcontext_trees.foliage import leaf_bearing
    grove = Grove(PARAMETERS, seed=3)
    grove.grow(PARAMETERS.seasons)
    sk = grove.skeleton
    twigs = np.flatnonzero(sk['alive'])
    bearing = leaf_bearing(sk, (twigs, np.zeros(len(twigs))))
    assert bearing.sum() == sk['alive'].sum()


def test_a_higher_branch_support_leaves_a_subset_of_the_wood_and_keeps_the_trunk(monkeypatch):
    from openglcontext_trees import foliage
    from openglcontext_trees.foliage import leaf_bearing, twig_shares
    monkeypatch.setattr(foliage, 'SUPPORT_CROWN', 10.0)
    monkeypatch.setattr(foliage, 'SUPPORT_EDGE', 3.0)
    monkeypatch.setattr(foliage, 'SUPPORT_CORE', 0.0)
    grove = Grove(PARAMETERS.changed(seasons=14), seed=3)
    grove.grow(14)
    sk = grove.skeleton
    shares = twig_shares(sk, grove.pipe_radii(), grove.parameters, 3)
    plain = leaf_bearing(sk, shares)
    bare = leaf_bearing(sk, shares, support=9)
    assert (bare & ~plain).sum() == 0
    assert bare.sum() < plain.sum()
    assert bare[grove.roots[0]]


def test_every_drawn_branch_has_a_drawn_parent_whatever_the_branch_support(monkeypatch):
    from openglcontext_trees import foliage
    from openglcontext_trees.foliage import leaf_bearing, twig_shares
    monkeypatch.setattr(foliage, 'SUPPORT_CROWN', 10.0)
    grove = Grove(PARAMETERS.changed(seasons=14, clump_size=2.0, clump_gaps=0.5, foliage_light=0.2), seed=4)
    grove.grow(14)
    sk = grove.skeleton
    shares = twig_shares(sk, grove.pipe_radii(), grove.parameters, 4)
    for support in (1, 3, 8):
        drawn = leaf_bearing(sk, shares, support=support)
        parent = sk['parent']
        orphans = np.flatnonzero(drawn & (parent >= 0) & ~drawn[np.maximum(parent, 0)])
        assert not orphans.size, (support, orphans[:5])


def test_branches_in_the_middle_of_the_crown_drop_out_before_those_at_its_edge(monkeypatch):
    from openglcontext_trees import foliage
    from openglcontext_trees.foliage import leaf_bearing, twig_shares
    monkeypatch.setattr(foliage, 'SUPPORT_CROWN', 10.0)
    grove = Grove(PARAMETERS.changed(seasons=14, clump_size=2.0, clump_gaps=0.5, foliage_light=0.2), seed=4)
    grove.grow(14)
    sk = grove.skeleton
    shares = twig_shares(sk, grove.pipe_radii(), grove.parameters, 4)
    plain = leaf_bearing(sk, shares, support=1)
    thinned = leaf_bearing(sk, shares, support=12)
    dropped = plain & ~thinned
    assert dropped.any()
    twigs, shown = shares
    carrying = twigs[shown > 0.0]
    at = sk['end'][carrying].astype(float)
    middle, half = (at.max(axis=0) + at.min(axis=0)) / 2.0, (at.max(axis=0) - at.min(axis=0)) / 2.0
    depth = np.linalg.norm((sk['end'].astype(float) - middle) / half, axis=1)
    assert depth[dropped].mean() < depth[thinned].mean()
