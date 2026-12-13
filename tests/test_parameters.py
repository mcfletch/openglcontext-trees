"""The parameter record: its ranges, its file form and the controls built from it."""
import dataclasses

import pytest

from openglcontext_trees.parameters import (
    LEAF_TYPES,
    PHYLLOTAXIS,
    ParameterError,
    TreeParameters,
    controls,
)


def test_defaults_are_inside_their_own_ranges():
    for name, control in controls().items():
        value = getattr(TreeParameters(), name)
        assert control.minimum <= value <= control.maximum, name


def test_every_field_has_a_control_or_is_a_choice():
    choices = {'phyllotaxis', 'leaf_type', 'leaf_habit'}
    described = set(controls())
    declared = {f.name for f in dataclasses.fields(TreeParameters)}
    assert declared == described | choices


def test_a_value_past_its_range_is_refused_by_name():
    with pytest.raises(ParameterError, match='apical_control'):
        TreeParameters(apical_control=1.5)


def test_an_unknown_choice_is_refused():
    with pytest.raises(ParameterError, match='phyllotaxis'):
        TreeParameters(phyllotaxis='helical')
    with pytest.raises(ParameterError, match='leaf_type'):
        TreeParameters(leaf_type='fern')
    with pytest.raises(ParameterError, match='leaf_habit'):
        TreeParameters(leaf_habit='semi')


def test_a_non_finite_number_is_refused():
    with pytest.raises(ParameterError, match='alpha'):
        TreeParameters(alpha=float('nan'))


def test_changed_returns_a_validated_copy():
    base = TreeParameters()
    wider = base.changed(branching_angle=70.0)
    assert wider.branching_angle == 70.0
    assert base.branching_angle != 70.0
    with pytest.raises(ParameterError):
        base.changed(branching_angle=500.0)
    with pytest.raises(ParameterError, match='no_such_field'):
        base.changed(no_such_field=1)


def test_round_trip_through_the_dictionary_form():
    original = TreeParameters(alpha=2.7, phyllotaxis='whorl', leaf_type='needle_pine')
    assert TreeParameters.from_dict(original.to_dict()) == original


def test_unknown_keys_in_a_file_are_dropped_and_reported():
    data = TreeParameters().to_dict()
    data['from_a_later_version'] = 3
    dropped: list[str] = []
    restored = TreeParameters.from_dict(data, dropped=dropped)
    assert restored == TreeParameters()
    assert dropped == ['from_a_later_version']


def test_integers_stay_integers_through_the_file():
    restored = TreeParameters.from_dict({'seasons': 12.0, 'max_shoot': 7.0})
    assert restored.seasons == 12 and isinstance(restored.seasons, int)


def test_the_choices_are_listed():
    assert 'spiral' in PHYLLOTAXIS and 'opposite' in PHYLLOTAXIS and 'whorl' in PHYLLOTAXIS
    assert 'needle_pine' in LEAF_TYPES


def test_assignments_are_read_as_the_kind_each_parameter_is_and_checked():
    from openglcontext_trees.parameters import parse_assignments
    base = TreeParameters()
    changed = parse_assignments(base, ['apical_control=0.62', 'seasons=40', 'leaf_type=oak', ' flush = 0.5 '])
    assert (changed.apical_control, changed.seasons, changed.leaf_type, changed.flush) == (0.62, 40, 'oak', 0.5)
    assert isinstance(changed.seasons, int)
    assert parse_assignments(base, ['seasons=40.0']).seasons == 40
    assert parse_assignments(base, []) == base


def test_a_bad_assignment_says_what_is_wrong_and_what_was_meant():
    from openglcontext_trees.parameters import parse_assignments
    base = TreeParameters()
    with pytest.raises(ParameterError, match='did you mean .*apical_control'):
        parse_assignments(base, ['apical_contro=0.6'])
    for bad in ('apical_control', '=3', 'seasons=forty', 'seasons=4.5', 'apical_control=9', 'leaf_type=cactus'):
        with pytest.raises(ParameterError):
            parse_assignments(base, [bad])
