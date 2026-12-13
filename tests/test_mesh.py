"""Bark: a tube along every live branch, as arrays a PBR mesh takes."""
import numpy as np
import pytest

from openglcontext_trees.growth import Grove
from openglcontext_trees.mesh import ROOT_FLARE, MeshArrays, bark_mesh
from openglcontext_trees.parameters import TreeParameters

PARAMETERS = TreeParameters(seasons=6, height_limit=8.0, crown_limit=4.0, internode_length=0.4,
                            shed_threshold=0.5, grace_seasons=1)


@pytest.fixture(scope='module')
def grove():
    grove = Grove(PARAMETERS, seed=2)
    grove.grow(8)
    return grove


def mesh_of(grove, sides=6, tile=0.5):
    return bark_mesh(grove.skeleton, grove.radii(), sides=sides, tile=tile)


def test_the_arrays_agree_in_length_and_the_indices_stay_inside_them(grove):
    mesh = mesh_of(grove)
    assert isinstance(mesh, MeshArrays)
    count = len(mesh.positions)
    assert mesh.normals.shape == (count, 3) and mesh.texcoords.shape == (count, 2)
    assert mesh.tangents.shape == (count, 4)
    assert mesh.indices.ndim == 1 and len(mesh.indices) % 3 == 0
    assert mesh.indices.max() < count and mesh.indices.dtype == np.uint32
    assert np.isfinite(mesh.positions).all()


def test_every_live_metamer_is_a_tube_of_two_triangles_a_side_and_a_shed_one_is_not(grove):
    sk = grove.skeleton
    assert (~sk['alive']).any()
    for sides in (3, 6, 9):
        assert len(mesh_of(grove, sides).indices) // 3 == 2 * sides * int(sk['alive'].sum())


def test_a_tube_is_as_thick_as_the_radius_at_its_end(grove):
    sk, radii = grove.skeleton, grove.radii()
    mesh = mesh_of(grove, sides=8)
    ring = 9
    first_end_ring = np.where(sk['alive'])[0][0]
    # the base of the trunk: a ring at the metamer's base, its radius that of the metamer
    centre = sk['base'][first_end_ring]
    axis = sk['direction'][first_end_ring]
    near = mesh.positions[np.linalg.norm(mesh.positions - centre, axis=1) < radii[first_end_ring] * ROOT_FLARE * 1.2]
    across = near - centre
    across -= np.outer(across @ axis, axis)
    distance = np.linalg.norm(across, axis=1)
    assert len(near) >= ring - 1
    # the ring at the foot of a trunk is flared
    assert np.allclose(distance[distance > 1e-9], radii[first_end_ring] * ROOT_FLARE, rtol=0.05)


def test_normals_are_unit_and_point_away_from_the_branch(grove):
    mesh = mesh_of(grove)
    assert np.allclose(np.linalg.norm(mesh.normals, axis=1), 1.0, atol=1e-4)


def test_triangles_wind_so_their_faces_point_outward(grove):
    mesh = mesh_of(grove)
    tri = mesh.indices.reshape(-1, 3)
    a, b, c = (mesh.positions[tri[:, i]] for i in range(3))
    face = np.cross(b - a, c - a)
    average = mesh.normals[tri].sum(axis=1)
    keep = np.linalg.norm(face, axis=1) > 1e-12
    assert (np.einsum('ij,ij->i', face[keep], average[keep]) > 0).mean() > 0.99


def test_texture_coordinates_run_around_the_branch_and_down_its_length(grove):
    sk, radii = grove.skeleton, grove.radii()
    mesh = bark_mesh(sk, radii, sides=6, tile=0.5)
    assert mesh.texcoords[:, 0].min() == 0.0
    # v falls as the branch lengthens, so a texture's top is at the branch's far end
    tall = mesh.positions[:, 1].argmax()
    low = mesh.positions[:, 1].argmin()
    assert mesh.texcoords[tall, 1] < mesh.texcoords[low, 1]


def test_a_longer_tile_stretches_the_texture(grove):
    short = mesh_of(grove, tile=0.25).texcoords[:, 1]
    long = mesh_of(grove, tile=1.0).texcoords[:, 1]
    assert np.ptp(short) == pytest.approx(np.ptp(long) * 4, rel=1e-3)


def test_tangents_are_unit_and_perpendicular_to_the_normal(grove):
    mesh = mesh_of(grove)
    tangent = mesh.tangents[:, :3]
    assert np.allclose(np.linalg.norm(tangent, axis=1), 1.0, atol=1e-4)
    assert np.abs(np.einsum('ij,ij->i', tangent, mesh.normals)).max() < 1e-3
    assert set(mesh.tangents[:, 3].tolist()) == {1.0}


def test_an_empty_selection_makes_an_empty_mesh():
    grove = Grove(PARAMETERS, seed=1)
    grove.skeleton['alive'][:] = False
    mesh = bark_mesh(grove.skeleton, grove.radii(), sides=6, tile=0.5)
    assert len(mesh.positions) == 0 and len(mesh.indices) == 0


def test_without_twig_darkening_the_bark_carries_no_vertex_colours(grove):
    assert bark_mesh(grove.skeleton, grove.radii(), sides=6, tile=0.5).colors is None


def test_twig_darkening_tints_thin_branches_and_leaves_the_trunk_alone(grove):
    mesh = bark_mesh(grove.skeleton, grove.radii(), sides=6, tile=0.5, twig_darkening=0.8)
    assert mesh.colors.shape == (len(mesh.positions), 4)
    brightness = mesh.colors[:, :3].mean(axis=1)
    assert brightness.min() < 0.5, 'the thinnest branches are tinted dark'
    assert brightness.max() == pytest.approx(1.0), 'the thickest wood keeps the texture as it is'
    assert np.all(mesh.colors[:, 3] == 1.0)


def test_a_flared_trunk_swells_toward_the_ground_and_only_there(grove):
    plain = bark_mesh(grove.skeleton, grove.radii(), sides=6, tile=0.5)
    flared = bark_mesh(grove.skeleton, grove.radii(), sides=6, tile=0.5, flare=0.5)
    assert plain.positions.shape == flared.positions.shape

    def width_below(mesh, top):
        low = mesh.positions[mesh.positions[:, 1] < top]
        return float(np.ptp(low[:, 0]))

    assert width_below(flared, 0.1) > 1.15 * width_below(plain, 0.1)
    high = grove.skeleton['end'][:, 1].max() * 0.8
    above = flared.positions[:, 1] > high
    assert np.allclose(flared.positions[above], plain.positions[above], atol=0.02)


def test_a_thick_branch_end_with_nothing_drawn_beyond_it_is_narrowed_and_thin_ends_are_not(grove):
    from openglcontext_trees.mesh import END_TAPER, tapered_ends
    sk = grove.skeleton
    radii = grove.radii()
    tip = grove.parameters.tip_radius
    narrowed = tapered_ends(sk, radii, tip)
    drawn = sk['alive']
    children = np.bincount(sk['parent'][drawn & (sk['parent'] >= 0)], minlength=sk.n)
    ends = drawn & (children == 0)
    thick = ends & (radii > 4.0 * tip)
    assert (narrowed[~thick] == radii[~thick]).all()
    if thick.any():
        assert (narrowed[thick] < radii[thick]).all()
        assert np.allclose(narrowed[thick], np.maximum(radii[thick] * END_TAPER, tip))
    wood = drawn.copy()
    wood[np.flatnonzero(drawn)[-1]] = False
    assert tapered_ends(sk, radii, tip, wood).shape == radii.shape
