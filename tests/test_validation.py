"""Measuring a grown tree, and holding a preset to what real trees of its species measure."""
import json

import numpy as np
import pytest

from openglcontext_trees.build import build_meshes
from openglcontext_trees.document import TreeDocument
from openglcontext_trees.growth import Grove
from openglcontext_trees.presets import PRESETS, preset
from openglcontext_trees.validation import (
    Band,
    Finding,
    TreeMetrics,
    effective_leaf_length,
    grow_to_height,
    load_references,
    measure,
    validate,
)

SMALL = preset('sugar maple').changed(seasons=8, height_limit=14.0, crown_limit=6.0)


def metrics_of(parameters=SMALL, seed=1, height=6.0):
    return measure(grow_to_height(TreeDocument(parameters, seed=seed), height))


def test_a_tree_is_grown_until_it_reaches_the_height_asked():
    tree = grow_to_height(TreeDocument(SMALL, seed=1), 6.0)
    sk = tree.grove.skeleton
    top = sk['end'][sk['alive']][:, 1].max()
    assert 6.0 <= top < 6.0 + SMALL.max_shoot * SMALL.internode_length * 2 + 0.01


def test_a_tree_that_cannot_reach_the_height_stops_at_its_limit_and_says_so():
    stunted = SMALL.changed(height_limit=3.0)
    tree = grow_to_height(TreeDocument(stunted, seed=1), 8.0, maximum_seasons=40)
    assert tree.grove.season == 40
    assert measure(tree).height <= 3.0 + 1e-3


def test_the_metrics_of_a_tree_are_its_height_crown_trunk_and_branching():
    m = metrics_of()
    assert isinstance(m, TreeMetrics)
    assert 6.0 <= m.height < 9.0
    assert m.crown_width > 1.0 and m.width_over_height == pytest.approx(m.crown_width / m.height)
    assert 0.0 < m.trunk_diameter_per_height < 0.2
    assert 0.0 <= m.crown_base_fraction <= 1.0
    assert 10.0 < m.branch_angle < 120.0
    assert m.leaf_area_index > 0.0
    assert m.seasons > 0 and m.leaf_length == pytest.approx(effective_leaf_length(SMALL))


def test_the_trunk_is_measured_at_breast_height_up_the_leader():
    grove = Grove(SMALL, seed=1)
    grove.grow(10)
    tree = build_meshes(TreeDocument(SMALL, seed=1), grove)
    m = measure(tree)
    radii = grove.radii()
    sk = grove.skeleton
    top = int(np.argmax(np.where(sk['alive'], sk['end'][:, 1], -1.0)))
    path = [top]
    while sk['parent'][path[-1]] >= 0:
        path.append(int(sk['parent'][path[-1]]))
    at_breast = next(n for n in reversed(path) if sk['end'][n, 1] >= 1.3)
    assert m.trunk_diameter == pytest.approx(2 * radii[at_breast])


def test_the_effective_leaf_length_is_the_leaf_and_not_the_card():
    single = preset('oak').changed(leaf_size=0.3, leaf_spray=1)
    sprayed = preset('oak').changed(leaf_size=0.5, leaf_spray=6)
    assert effective_leaf_length(single) == pytest.approx(0.3)
    assert effective_leaf_length(sprayed) < 0.5
    needles = preset('pine').changed(leaf_size=0.2)
    assert effective_leaf_length(needles) == pytest.approx(0.2)


def test_a_band_contains_its_ends_and_says_how_far_a_value_is_outside():
    band = Band(1.0, 2.0)
    assert 1.0 in band and 2.0 in band and 2.01 not in band
    assert band.distance(1.5) == 0.0 and band.distance(3.0) == pytest.approx(1.0)
    assert band.distance(0.5) == pytest.approx(0.5)


def test_a_reference_that_does_not_make_sense_is_refused(tmp_path):
    bad = tmp_path / 'refs.json'
    bad.write_text(json.dumps({'oak': {'status': 'validated', 'bands': {'width_over_height': [2.0, 1.0]}}}))
    with pytest.raises(ValueError, match='width_over_height'):
        load_references(str(bad))
    bad.write_text(json.dumps({'oak': {'status': 'maybe'}}))
    with pytest.raises(ValueError, match='status'):
        load_references(str(bad))


def test_a_finding_says_the_metric_the_value_the_band_and_whether_it_held():
    finding = Finding('oak', 'width_over_height', 1.8, Band(0.8, 1.4), 'https://example.org')
    assert not finding.ok and finding.source == 'https://example.org'
    assert 'width_over_height' in str(finding) and '1.8' in str(finding)


def test_every_preset_has_a_reference_entry_validated_or_marked_unvalidated_with_a_reason():
    references = load_references()
    assert set(PRESETS) <= set(references), sorted(set(PRESETS) - set(references))
    for name in PRESETS:
        entry = references[name]
        if entry.status == 'unvalidated':
            assert entry.reason, name
        else:
            assert entry.sources and entry.bands, name
            for source in entry.sources:
                assert source.startswith('https://'), (name, source)


@pytest.mark.parametrize('name', sorted(PRESETS))
def test_each_validated_preset_grows_a_tree_that_real_trees_of_its_species_could_be(name):
    entry = load_references()[name]
    if entry.status != 'validated':
        pytest.skip('unvalidated: %s' % entry.reason)
    findings = validate(name)
    failed = [str(f) for f in findings if not f.ok]
    assert findings and not failed, failed


def test_a_bare_crown_with_more_branches_covers_more_of_the_sky_behind_it():
    from openglcontext_trees.validation import branch_cover

    # the same tree, with and without the shedding that thins a crown
    thin = grow_to_height(TreeDocument(SMALL.changed(shed_threshold=0.9, grace_seasons=1), seed=1), 6.0)
    dense = grow_to_height(TreeDocument(SMALL.changed(shed_threshold=0.0), seed=1), 6.0)
    assert 0.0 < branch_cover(thin) < branch_cover(dense) <= 1.0


def test_the_branch_cover_of_a_tree_is_the_same_for_the_same_tree_and_is_measured_at_the_photographs_scale():
    from openglcontext_trees.validation import PHOTOGRAPH_ROWS, branch_cover

    tree = grow_to_height(TreeDocument(SMALL, seed=2), 6.0)
    assert branch_cover(tree) == branch_cover(tree)
    assert PHOTOGRAPH_ROWS == 370


def test_the_cover_a_validated_species_reports_is_in_the_metrics():
    m = metrics_of()
    assert 0.0 < m.branch_cover < 1.0


def test_the_convex_hull_area_of_a_unit_square_with_a_point_inside_is_one():
    from openglcontext_trees.validation import _hull_area
    assert _hull_area(np.array([[0, 0], [1, 0], [1, 1], [0, 1], [0.5, 0.5]], float)) == pytest.approx(1.0)
    assert _hull_area(np.array([[0, 0], [1, 1]], float)) == 0.0


def test_the_solidity_of_a_crown_is_the_share_of_its_hull_its_leaves_fill_and_a_lobed_crown_has_less():
    from openglcontext_trees.validation import crown_solidity
    ball = crown_solidity(grow_to_height(TreeDocument(SMALL.changed(foliage_light=0.0, clump_size=0.0), seed=1), 6.0))
    lobed = crown_solidity(grow_to_height(
        TreeDocument(SMALL.changed(foliage_light=0.2, clump_size=2.5, clump_gaps=0.8), seed=1), 6.0))
    assert 0.5 < lobed < ball <= 1.0, (lobed, ball)


def test_measure_reports_the_crown_solidity():
    assert 0.5 < metrics_of().crown_solidity <= 1.0
