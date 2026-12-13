"""The shadow a canopy casts on the ground, worked out from where its leaves are."""
import numpy as np
import pytest

from openglcontext_trees.canopy import CanopyShadow, canopy_shadow, card_footprints
from openglcontext_trees.foliage import leaf_cards
from openglcontext_trees.growth import Grove
from openglcontext_trees.mesh import MeshArrays
from openglcontext_trees.parameters import TreeParameters

SUN = (-0.5, -1.0, 0.0)


def disc(height, radius=1.0, count=4000, seed=0):
    rng = np.random.default_rng(seed)
    angle = rng.uniform(0, 2 * np.pi, count)
    reach = radius * np.sqrt(rng.uniform(0, 1, count))
    return np.stack([reach * np.cos(angle), np.full(count, height), reach * np.sin(angle)], axis=1)


def shadow_of(points, areas=None, **settings):
    points = np.asarray(points, float)
    areas = np.full(len(points), 0.01) if areas is None else areas
    return canopy_shadow(points, areas, SUN, **settings)


def centre_of(shadow):
    alpha = shadow.image[..., 3].astype(float)
    rows, columns = np.indices(alpha.shape)
    total = alpha.sum()
    x = shadow.minimum[0] + (columns * alpha).sum() / total * shadow.size[0] / alpha.shape[1]
    z = shadow.minimum[1] + (rows * alpha).sum() / total * shadow.size[1] / alpha.shape[0]
    return x, z


def test_nothing_overhead_casts_nothing():
    assert shadow_of(np.zeros((0, 3))) is None


def test_the_shadow_falls_where_the_sun_carries_it():
    shadow = shadow_of(disc(4.0))
    assert isinstance(shadow, CanopyShadow)
    x, z = centre_of(shadow)
    # 4 m up along (-0.5, -1) reaches the ground 2 m further along -x
    assert x == pytest.approx(-2.0, abs=0.15) and z == pytest.approx(0.0, abs=0.15)


def test_a_higher_canopy_throws_its_shadow_further():
    low, high = centre_of(shadow_of(disc(2.0))), centre_of(shadow_of(disc(6.0)))
    assert high[0] < low[0] - 1.5


def test_denser_leaves_cast_a_darker_shadow_that_is_never_black():
    thin = shadow_of(disc(4.0, count=300)).image[..., 3].max()
    thick = shadow_of(disc(4.0, count=40000)).image[..., 3].max()
    assert thin < thick <= 0.6 * 255 + 1


def test_where_there_are_no_leaves_the_ground_is_clear():
    shadow = shadow_of(disc(4.0))
    assert (shadow.image[..., 3] == 0).mean() > 0.2
    assert (shadow.image[..., :3] == 0).all()


def test_the_picture_covers_the_whole_shadow_with_a_margin():
    shadow = shadow_of(disc(4.0))
    covered = np.argwhere(shadow.image[..., 3] > 0)
    assert covered.min() > 0
    assert covered[:, 0].max() < shadow.image.shape[0] - 1
    assert shadow.size[0] > 2.0 and shadow.size[1] > 2.0


def test_a_larger_card_shades_more_than_a_smaller_one():
    small = shadow_of(disc(4.0), areas=np.full(4000, 0.002)).image[..., 3].max()
    large = shadow_of(disc(4.0), areas=np.full(4000, 0.02)).image[..., 3].max()
    assert small < large


def test_a_sun_that_does_not_reach_the_ground_makes_no_shadow():
    assert canopy_shadow(disc(4.0), np.full(4000, 0.01), (0.0, 1.0, 0.0)) is None


def test_the_picture_stays_a_workable_size_for_a_huge_canopy():
    shadow = shadow_of(disc(4.0, radius=200.0))
    assert max(shadow.image.shape[:2]) <= 512


def test_each_cards_footprint_is_its_centre_and_its_area():
    quad = np.array([[0, 0, 0], [2, 0, 0], [2, 3, 0], [0, 3, 0]], np.float32)
    mesh = MeshArrays(positions=np.concatenate([quad, quad + [10, 0, 0]]),
                      normals=np.zeros((8, 3), np.float32), texcoords=np.zeros((8, 2), np.float32),
                      indices=np.zeros(0, np.uint32))
    centres, areas = card_footprints(mesh)
    assert centres.tolist() == [[1.0, 1.5, 0.0], [11.0, 1.5, 0.0]]
    assert areas == pytest.approx([6.0, 6.0])


def test_a_grown_trees_cards_give_a_shadow():
    parameters = TreeParameters(seasons=7, height_limit=8.0, crown_limit=4.0, internode_length=0.4,
                                leaf_size=0.3)
    grove = Grove(parameters, seed=2)
    grove.grow(7)
    cards = leaf_cards(grove.skeleton, grove.radii(), parameters, seed=1)
    centres, areas = card_footprints(cards)
    assert canopy_shadow(centres, areas, SUN) is not None
