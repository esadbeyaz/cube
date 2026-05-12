"""Property-based tests for :class:`cube_state.CubeState` (tasks 2.4-2.8).

Properties exercised in this module:

* Property 1 - CubeState serialization round-trip (task 2.4).
  For any state reachable from a solved cube via a finite move sequence,
  ``CubeState.from_kociemba_string(state.to_kociemba_string()) == state``,
  and the serialized string has length 54 drawn from ``{U, R, F, D, L, B}``.
  Validates Requirements 2.6, 7.1, 7.2, 7.3.

* Property 4 - CubeState validity matches structural invariants (task 2.5).
  Valid scrambles validate as ``is_valid=True`` with empty errors and
  empty ``suggested_rescans``; perturbed states (wrong center, mis-copied
  facelet, or dropped face) validate as ``is_valid=False`` with non-empty
  ``errors`` and ``suggested_rescans``.
  Validates Requirements 4.6, 5.4, 13.2.

* Property 7 - Per-face set/get round-trip (task 2.6).
  After ``state.set_face(f, colors)``, ``state.get_face(f)`` returns a list
  equal to ``colors``.
  Validates Requirement 5.3.

* Property 8 - Re-scan discards stored colors (task 2.7).
  After ``set_face(f, colors)``, ``clear_face(f)`` leaves ``get_face(f)``
  as ``None`` and every other face unchanged.
  Validates Requirement 5.2.

* Property 9 - Completeness iff all six faces are set (task 2.8).
  ``state.is_complete()`` is ``True`` if and only if every face has been
  populated via ``set_face``.
  Validates Requirement 2.5.
"""

from __future__ import annotations

from hypothesis import assume, given, settings, strategies as st

from cube_state import (
    Color,
    CubeState,
    Face,
    Modifier,
    Move,
)


# ----------------------------------------------------------------------
# Shared strategies and helpers
# ----------------------------------------------------------------------


def colors() -> st.SearchStrategy[Color]:
    """Strategy: any single :class:`Color`."""
    return st.sampled_from(list(Color))


def faces() -> st.SearchStrategy[Face]:
    """Strategy: any single :class:`Face`."""
    return st.sampled_from(list(Face))


def modifiers() -> st.SearchStrategy[Modifier]:
    """Strategy: any single :class:`Modifier`."""
    return st.sampled_from(list(Modifier))


def moves() -> st.SearchStrategy[Move]:
    """Strategy: any single :class:`Move` from the legal 18-move set."""
    return st.builds(Move, faces(), modifiers())


def move_lists(
    min_size: int = 0, max_size: int = 20
) -> st.SearchStrategy[list[Move]]:
    """Strategy: a finite list of legal :class:`Move` values."""
    return st.lists(moves(), min_size=min_size, max_size=max_size)


def face_subsets() -> st.SearchStrategy[set[Face]]:
    """Strategy: any subset of the six cube faces (including empty / full)."""
    return st.sets(faces(), min_size=0, max_size=6)


def nine_color_lists() -> st.SearchStrategy[list[Color]]:
    """Strategy: a 9-element list of :class:`Color` values."""
    return st.lists(colors(), min_size=9, max_size=9)


def solved_cube() -> CubeState:
    """Build and return a fresh solved :class:`CubeState`.

    This is a plain helper (not a Hypothesis strategy): each face is set
    to nine copies of its canonical center color so the result satisfies
    every structural invariant.
    """
    state = CubeState()
    for face in CubeState.FACE_ORDER:
        state.set_face(face, [CubeState.CENTER_COLOR[face]] * 9)
    return state


@st.composite
def valid_scrambles(draw, max_depth: int = 20) -> CubeState:
    """Strategy: a :class:`CubeState` produced by scrambling a solved cube.

    Draws a ``move_lists()`` of length up to ``max_depth`` and folds
    :meth:`CubeState.apply_move` over a freshly built solved cube. The
    resulting state is always structurally valid (centers fixed, color
    counts preserved, all faces present).
    """
    move_list = draw(move_lists(max_size=max_depth))
    state = solved_cube()
    for move in move_list:
        state = state.apply_move(move)
    return state


@st.composite
def perturbed_states(draw) -> CubeState:
    """Strategy: a :class:`CubeState` derived from a valid scramble that has
    been mutated so it is guaranteed to fail :meth:`CubeState.validate`.

    Three perturbation kinds are sampled uniformly:

    * ``"wrong_center"`` - replace the center facelet (index 4) of a random
      face with a non-canonical color. Breaks both the center invariant
      and the cube-wide color counts.
    * ``"swap_two_facelets_across_faces"`` - overwrite the facelet at
      ``(f1, i1)`` with the color currently at ``(f2, i2)``. Only one
      direction is written, which makes the color counts go off by 2
      whenever the source colors differ. Iterations where the source
      colors are equal (so the write would be a no-op) are filtered out
      via :func:`hypothesis.assume`.
    * ``"drop_a_face"`` - clear an entire face's facelets so the state
      is no longer complete.
    """
    state = draw(valid_scrambles())
    kind = draw(
        st.sampled_from(
            ["wrong_center", "swap_two_facelets_across_faces", "drop_a_face"]
        )
    )

    if kind == "wrong_center":
        face = draw(faces())
        non_canonical = draw(
            colors().filter(lambda c: c != CubeState.CENTER_COLOR[face])
        )
        face_colors = state.get_face(face)
        assert face_colors is not None  # valid scrambles are complete
        face_colors[4] = non_canonical
        state.set_face(face, face_colors)

    elif kind == "swap_two_facelets_across_faces":
        f1 = draw(faces())
        f2 = draw(faces())
        i1 = draw(st.integers(min_value=0, max_value=8))
        i2 = draw(st.integers(min_value=0, max_value=8))
        face1 = state.get_face(f1)
        face2 = state.get_face(f2)
        assert face1 is not None and face2 is not None
        # Skip iterations where the "swap" would write the same color
        # back; otherwise the state would remain valid and the test would
        # produce a false counter-example.
        assume(face1[i1] != face2[i2])
        face1[i1] = face2[i2]
        state.set_face(f1, face1)

    else:  # "drop_a_face"
        face = draw(faces())
        state.clear_face(face)

    return state


_KOCIEMBA_LETTERS = {"U", "R", "F", "D", "L", "B"}


# ----------------------------------------------------------------------
# Property 1: CubeState serialization round-trip (task 2.4)
# ----------------------------------------------------------------------


class TestSerializationRoundTrip:
    """Property 1: CubeState serialization round-trip.

    Validates: Requirements 2.6, 7.1, 7.2, 7.3.
    """

    # Feature: rubik-cube-solver, Property 1: CubeState serialization round-trip
    @settings(max_examples=100, deadline=None)
    @given(state=valid_scrambles())
    def test_round_trip_and_format(self, state: CubeState) -> None:
        s = state.to_kociemba_string()
        assert len(s) == 54
        assert set(s).issubset(_KOCIEMBA_LETTERS)
        assert CubeState.from_kociemba_string(s) == state


# ----------------------------------------------------------------------
# Property 4: CubeState validity matches structural invariants (task 2.5)
# ----------------------------------------------------------------------


class TestValidityInvariants:
    """Property 4: CubeState validity matches structural invariants.

    Validates: Requirements 4.6, 5.4, 13.2.
    """

    # Feature: rubik-cube-solver, Property 4: CubeState validity matches structural invariants
    @settings(max_examples=100, deadline=None)
    @given(state=valid_scrambles())
    def test_valid_scrambles_are_valid(self, state: CubeState) -> None:
        result = state.validate()
        assert result.is_valid is True
        assert result.errors == []
        assert result.suggested_rescans == []

    @settings(max_examples=100, deadline=None)
    @given(state=perturbed_states())
    def test_perturbed_states_are_invalid_with_rescan_suggestions(
        self, state: CubeState
    ) -> None:
        result = state.validate()
        assert result.is_valid is False
        assert result.errors  # non-empty
        assert result.suggested_rescans  # non-empty


# ----------------------------------------------------------------------
# Property 7: Per-face set/get round-trip (task 2.6)
# ----------------------------------------------------------------------


class TestPerFaceRoundTrip:
    """Property 7: Per-face set/get round-trip.

    Validates: Requirement 5.3.
    """

    # Feature: rubik-cube-solver, Property 7: Per-face set/get round-trip
    @settings(deadline=None)
    @given(face=faces(), face_colors=nine_color_lists())
    def test_set_then_get_returns_equal_list(
        self, face: Face, face_colors: list[Color]
    ) -> None:
        state = CubeState()
        state.set_face(face, face_colors)
        assert state.get_face(face) == face_colors

    def test_get_face_returns_a_defensive_copy(self) -> None:
        # Hand-rolled example: mutating the list returned by get_face
        # must not affect a subsequent get_face call.
        state = CubeState()
        state.set_face(Face.U, [Color.WHITE] * 9)
        first = state.get_face(Face.U)
        assert first is not None
        first[0] = Color.RED
        assert state.get_face(Face.U) == [Color.WHITE] * 9


# ----------------------------------------------------------------------
# Property 8: Re-scan discards stored colors (task 2.7)
# ----------------------------------------------------------------------


class TestRescanDiscards:
    """Property 8: Re-scan discards stored colors.

    Validates: Requirement 5.2.
    """

    # Feature: rubik-cube-solver, Property 8: Re-scan discards stored colors
    @settings(deadline=None)
    @given(face=faces(), face_colors=nine_color_lists())
    def test_clear_face_after_set_face_unsets_only_target_face(
        self, face: Face, face_colors: list[Color]
    ) -> None:
        # Populate every face with its canonical solved colors so we have
        # a known reference for "unchanged" on the other five faces.
        state = CubeState()
        for f in CubeState.FACE_ORDER:
            state.set_face(f, [CubeState.CENTER_COLOR[f]] * 9)

        # Overwrite the target face with arbitrary colors, then clear it.
        state.set_face(face, face_colors)
        state.clear_face(face)

        # The cleared face is unset.
        assert state.get_face(face) is None

        # Every other face still holds its canonical solved colors.
        for f in CubeState.FACE_ORDER:
            if f is face:
                continue
            assert state.get_face(f) == [CubeState.CENTER_COLOR[f]] * 9


# ----------------------------------------------------------------------
# Property 9: Completeness iff all six faces are set (task 2.8)
# ----------------------------------------------------------------------


class TestCompletenessIffAllFacesSet:
    """Property 9: Completeness iff all six faces are set.

    Validates: Requirement 2.5.
    """

    # Feature: rubik-cube-solver, Property 9: Completeness iff all six faces set
    @settings(deadline=None)
    @given(subset=face_subsets())
    def test_is_complete_iff_subset_is_full(self, subset: set[Face]) -> None:
        state = CubeState()
        for f in subset:
            state.set_face(f, [CubeState.CENTER_COLOR[f]] * 9)
        assert state.is_complete() == (subset == set(Face))
