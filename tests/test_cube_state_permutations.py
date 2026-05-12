"""Property-based and example tests for the face-turn permutation table.

Task 2.2 introduces ``CLOCKWISE_PERMUTATIONS`` plus the helpers
``_apply_perm`` and ``_inverse`` in :mod:`cube_state`. These tests exercise
the universal properties any quarter-turn permutation must satisfy:

* applying it four times is the identity,
* applying it twice equals applying its inverse twice (cube-algebra
  identity ``X2 == X'2``),
* composing it with its inverse is the identity, and
* :func:`_apply_perm` does not mutate its input.

Validates: Requirement 9.2 (move-application permutations used by the
move-validation loop).
"""

from __future__ import annotations

import pytest
from hypothesis import given, settings, strategies as st

from cube_state import (
    CLOCKWISE_PERMUTATIONS,
    Face,
    _apply_perm,
    _inverse,
)


_IDENTITY_LIST = list(range(54))


def _facelet_lists() -> st.SearchStrategy[list[int]]:
    """Strategy for 54-element lists of distinct integers (a permutation of 0..53)."""
    return st.permutations(range(54)).map(list)


class TestPermutationTableShape:
    """Smoke checks that the table is structurally well-formed."""

    def test_all_six_faces_have_an_entry(self) -> None:
        assert set(CLOCKWISE_PERMUTATIONS.keys()) == set(Face)

    @pytest.mark.parametrize("face", list(Face))
    def test_every_permutation_has_length_54(self, face: Face) -> None:
        assert len(CLOCKWISE_PERMUTATIONS[face]) == 54

    @pytest.mark.parametrize("face", list(Face))
    def test_every_permutation_is_a_bijection(self, face: Face) -> None:
        perm = CLOCKWISE_PERMUTATIONS[face]
        assert sorted(perm) == _IDENTITY_LIST


class TestQuarterTurnOrderFour:
    """Applying any quarter-turn permutation four times must be the identity."""

    @pytest.mark.parametrize("face", list(Face))
    def test_four_applications_to_identity(self, face: Face) -> None:
        perm = CLOCKWISE_PERMUTATIONS[face]
        s = list(_IDENTITY_LIST)
        for _ in range(4):
            s = _apply_perm(s, perm)
        assert s == _IDENTITY_LIST

    @settings(max_examples=50, deadline=None)
    @given(facelets=_facelet_lists(), face=st.sampled_from(list(Face)))
    def test_four_applications_to_arbitrary_facelets(
        self, facelets: list[int], face: Face
    ) -> None:
        perm = CLOCKWISE_PERMUTATIONS[face]
        s = list(facelets)
        for _ in range(4):
            s = _apply_perm(s, perm)
        assert s == facelets


class TestDoubleTurnEqualsInverseDouble:
    """In cube algebra ``X2 == X'2``: two CW turns equal two CCW turns."""

    @settings(max_examples=50, deadline=None)
    @given(facelets=_facelet_lists(), face=st.sampled_from(list(Face)))
    def test_x2_equals_xprime2(self, facelets: list[int], face: Face) -> None:
        perm = CLOCKWISE_PERMUTATIONS[face]
        inv = _inverse(perm)
        x2 = _apply_perm(_apply_perm(facelets, perm), perm)
        xp2 = _apply_perm(_apply_perm(facelets, inv), inv)
        assert x2 == xp2


class TestInverseIsLeftAndRightInverse:
    """Composing a permutation with its inverse yields the identity."""

    @pytest.mark.parametrize("face", list(Face))
    def test_inverse_then_perm_is_identity_on_identity(self, face: Face) -> None:
        perm = CLOCKWISE_PERMUTATIONS[face]
        inv = _inverse(perm)
        assert _apply_perm(_apply_perm(_IDENTITY_LIST, perm), inv) == _IDENTITY_LIST
        assert _apply_perm(_apply_perm(_IDENTITY_LIST, inv), perm) == _IDENTITY_LIST

    @settings(max_examples=50, deadline=None)
    @given(facelets=_facelet_lists(), face=st.sampled_from(list(Face)))
    def test_inverse_then_perm_is_identity_on_arbitrary_facelets(
        self, facelets: list[int], face: Face
    ) -> None:
        perm = CLOCKWISE_PERMUTATIONS[face]
        inv = _inverse(perm)
        assert _apply_perm(_apply_perm(facelets, perm), inv) == facelets
        assert _apply_perm(_apply_perm(facelets, inv), perm) == facelets

    def test_inverse_of_inverse_is_original(self) -> None:
        for face in Face:
            perm = CLOCKWISE_PERMUTATIONS[face]
            assert _inverse(_inverse(perm)) == perm


class TestApplyPermDoesNotMutateInput:
    """``_apply_perm`` must return a fresh list and leave its input unchanged."""

    def test_input_list_is_unchanged_after_apply(self) -> None:
        perm = CLOCKWISE_PERMUTATIONS[Face.R]
        original = list(_IDENTITY_LIST)
        snapshot = list(original)
        result = _apply_perm(original, perm)
        assert original == snapshot
        # The result must be a distinct object (a fresh list).
        assert result is not original

    @settings(max_examples=50, deadline=None)
    @given(facelets=_facelet_lists(), face=st.sampled_from(list(Face)))
    def test_input_list_unchanged_for_arbitrary_inputs(
        self, facelets: list[int], face: Face
    ) -> None:
        perm = CLOCKWISE_PERMUTATIONS[face]
        snapshot = list(facelets)
        _ = _apply_perm(facelets, perm)
        assert facelets == snapshot
