"""The scale figures: a person 1.8 m tall and a ruler marked in metres."""
import numpy as np
import pytest

from openglcontext_trees.figures import HUMAN_HEIGHT, human_mesh, ruler_meshes


def facing_outward(mesh):
    tri = mesh.indices.reshape(-1, 3)
    a, b, c = (mesh.positions[tri[:, i]] for i in range(3))
    face = np.cross(b - a, c - a)
    average = mesh.normals[tri].sum(axis=1)
    keep = np.linalg.norm(face, axis=1) > 1e-12
    return (np.einsum('ij,ij->i', face[keep], average[keep]) > 0).all()


def test_the_person_stands_on_the_ground_at_the_height_asked():
    for height in (1.8, 1.5):
        mesh = human_mesh(height)
        assert mesh.positions[:, 1].min() == pytest.approx(0.0, abs=1e-6)
        assert mesh.positions[:, 1].max() == pytest.approx(height, abs=1e-3)
    assert HUMAN_HEIGHT == 1.8


def test_the_person_is_a_thin_figure_with_a_head_and_two_legs():
    mesh = human_mesh()
    feet = mesh.positions[np.abs(mesh.positions[:, 1]) < 1e-6]
    # two legs reach the ground, with air between them
    xs = np.sort(np.unique(np.round(feet[:, 0], 3)))
    assert (np.diff(xs) > 0.05).any()
    head = mesh.positions[mesh.positions[:, 1] > 1.7]
    assert np.ptp(head[:, 0]) < 0.3


def test_the_person_is_seen_from_the_front_and_from_the_side():
    mesh = human_mesh(crossed=True)
    assert np.ptp(mesh.positions[:, 0]) > 0.5 and np.ptp(mesh.positions[:, 2]) > 0.5
    flat = human_mesh(crossed=False)
    assert np.ptp(flat.positions[:, 2]) < 0.1


def test_every_face_of_the_person_points_outward():
    assert facing_outward(human_mesh())


def test_the_ruler_alternates_two_colours_of_a_metre_each():
    red, white, ticks = ruler_meshes(10.0)
    for part in (red, white):
        assert facing_outward(part)
    top = max(red.positions[:, 1].max(), white.positions[:, 1].max())
    assert top == pytest.approx(10.0)
    assert red.positions[:, 1].min() == pytest.approx(0.0)
    # five bands of each
    assert len(red.indices) == len(white.indices)


def test_the_ruler_has_a_tick_at_every_metre_and_longer_ones_at_five_and_ten():
    _, _, ticks = ruler_meshes(10.0)
    heights = np.unique(np.round(ticks.positions[:, 1], 3))
    for metre in range(0, 11):
        assert any(abs(h - metre) < 0.05 for h in heights)
    at = lambda metre: ticks.positions[np.abs(ticks.positions[:, 1] - metre) < 0.04]  # noqa: E731
    reach = {metre: float(np.abs(at(metre)[:, [0, 2]]).max()) for metre in (3, 5, 10)}
    assert reach[3] < reach[5] < reach[10]


def test_a_ruler_of_a_height_that_is_not_whole_ends_at_it():
    red, white, _ = ruler_meshes(7.5)
    top = max(red.positions[:, 1].max(), white.positions[:, 1].max())
    assert top == pytest.approx(7.5)


def test_a_ruler_needs_a_height():
    with pytest.raises(ValueError):
        ruler_meshes(0.0)
