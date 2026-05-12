"""Unit tests for the :class:`cube_state.CubeState` class (task 2.3).

These tests exercise the public surface of ``CubeState`` directly with
hand-crafted examples: per-face mutation/copy semantics, completeness,
the Kociemba serialization round-trip, structural validation, move
application (including the universal undo property and the double-turn
identity), and equality semantics.

Property-based coverage of the same surface lives in tasks 2.4-2.8.
"""

from __future__ import annotations

import pytest

from cube_state import (
    Color,
    CubeState,
    Face,
    Modifier,
    Move,
)


# ----------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------


def _make_solved() -> CubeState:
    """Construct a solved :class:`CubeState`.

    Each face is set to nine copies of its canonical center color.
    """
    state = CubeState()
    for face in CubeState.FACE_ORDER:
        color = CubeState.CENTER_COLOR[face]
        state.set_face(face, [color] * 9)
    return state


SOLVED_KOCIEMBA = (
    "UUUUUUUUU"
    "RRRRRRRRR"
    "FFFFFFFFF"
    "DDDDDDDDD"
    "LLLLLLLLL"
    "BBBBBBBBB"
)


# ----------------------------------------------------------------------
# Construction and per-face state
# ----------------------------------------------------------------------


class TestConstruction:
    def test_initial_state_has_all_faces_none(self) -> None:
        state = CubeState()
        for face in Face:
            assert state.get_face(face) is None

    def test_initial_state_is_not_complete(self) -> None:
        assert CubeState().is_complete() is False


class TestSetFace:
    def test_set_face_stores_values(self) -> None:
        state = CubeState()
        colors = [Color.WHITE] * 9
        state.set_face(Face.U, colors)
        assert state.get_face(Face.U) == colors

    def test_set_face_stores_a_copy_of_input(self) -> None:
        state = CubeState()
        colors = [Color.WHITE] * 9
        state.set_face(Face.U, colors)
        # Mutate the original list after handing it off.
        colors[0] = Color.RED
        assert state.get_face(Face.U) == [Color.WHITE] * 9

    def test_set_face_with_wrong_length_raises_value_error(self) -> None:
        state = CubeState()
        with pytest.raises(ValueError):
            state.set_face(Face.U, [Color.WHITE] * 8)
        with pytest.raises(ValueError):
            state.set_face(Face.U, [Color.WHITE] * 10)
        with pytest.raises(ValueError):
            state.set_face(Face.U, [])

    def test_set_face_with_non_color_element_raises_type_error(self) -> None:
        state = CubeState()
        bad = [Color.WHITE] * 9
        bad[3] = "U"  # type: ignore[list-item]
        with pytest.raises(TypeError):
            state.set_face(Face.U, bad)  # type: ignore[arg-type]


class TestGetFace:
    def test_get_face_returns_a_copy(self) -> None:
        state = CubeState()
        state.set_face(Face.U, [Color.WHITE] * 9)
        first = state.get_face(Face.U)
        assert first is not None
        first[0] = Color.RED
        # The internal storage must be untouched.
        assert state.get_face(Face.U) == [Color.WHITE] * 9


class TestClearFace:
    def test_clear_face_resets_to_none(self) -> None:
        state = CubeState()
        state.set_face(Face.U, [Color.WHITE] * 9)
        state.clear_face(Face.U)
        assert state.get_face(Face.U) is None

    def test_clear_face_does_not_affect_other_faces(self) -> None:
        state = _make_solved()
        state.clear_face(Face.U)
        for face in Face:
            if face is Face.U:
                assert state.get_face(face) is None
            else:
                assert state.get_face(face) == [
                    CubeState.CENTER_COLOR[face]
                ] * 9


class TestIsComplete:
    def test_incomplete_until_all_six_faces_set(self) -> None:
        state = CubeState()
        for face in CubeState.FACE_ORDER[:-1]:
            state.set_face(face, [CubeState.CENTER_COLOR[face]] * 9)
            assert state.is_complete() is False
        last = CubeState.FACE_ORDER[-1]
        state.set_face(last, [CubeState.CENTER_COLOR[last]] * 9)
        assert state.is_complete() is True


# ----------------------------------------------------------------------
# Kociemba serialization
# ----------------------------------------------------------------------


class TestKociembaSerialization:
    def test_to_kociemba_string_requires_complete_state(self) -> None:
        with pytest.raises(ValueError):
            CubeState().to_kociemba_string()

    def test_solved_state_serializes_to_canonical_string(self) -> None:
        assert _make_solved().to_kociemba_string() == SOLVED_KOCIEMBA

    def test_round_trip_through_kociemba_string(self) -> None:
        state = _make_solved()
        s = state.to_kociemba_string()
        rebuilt = CubeState.from_kociemba_string(s)
        assert rebuilt == state

    def test_from_kociemba_string_rejects_wrong_length(self) -> None:
        with pytest.raises(ValueError):
            CubeState.from_kociemba_string("U" * 53)
        with pytest.raises(ValueError):
            CubeState.from_kociemba_string("U" * 55)
        with pytest.raises(ValueError):
            CubeState.from_kociemba_string("")

    def test_from_kociemba_string_rejects_illegal_characters(self) -> None:
        with pytest.raises(ValueError):
            CubeState.from_kociemba_string("X" * 54)
        # Single bad character in an otherwise valid string is also rejected.
        bad = "Z" + SOLVED_KOCIEMBA[1:]
        with pytest.raises(ValueError):
            CubeState.from_kociemba_string(bad)


# ----------------------------------------------------------------------
# Validation
# ----------------------------------------------------------------------


class TestValidate:
    def test_solved_state_is_valid(self) -> None:
        result = _make_solved().validate()
        assert result.is_valid is True
        assert result.errors == []
        assert result.suggested_rescans == []

    def test_incomplete_state_is_invalid(self) -> None:
        state = _make_solved()
        state.clear_face(Face.U)
        result = state.validate()
        assert result.is_valid is False
        assert any("U" in err for err in result.errors)
        assert Face.U in result.suggested_rescans

    def test_wrong_center_is_flagged_for_face(self) -> None:
        state = _make_solved()
        # Replace the U center with a non-canonical color.
        wrong_u = [Color.WHITE] * 9
        wrong_u[4] = Color.RED
        state.set_face(Face.U, wrong_u)
        result = state.validate()
        assert result.is_valid is False
        assert Face.U in result.suggested_rescans
        assert any("U" in err for err in result.errors)

    def test_color_count_imbalance_is_flagged(self) -> None:
        state = _make_solved()
        # Mutate one of U's facelets (not the center) to YELLOW. This
        # pushes WHITE to 8 and YELLOW to 10 across the cube.
        u = [Color.WHITE] * 9
        u[0] = Color.YELLOW
        state.set_face(Face.U, u)
        result = state.validate()
        assert result.is_valid is False
        assert any(
            "WHITE" in err or "YELLOW" in err for err in result.errors
        )
        assert result.suggested_rescans  # non-empty


# ----------------------------------------------------------------------
# Move application
# ----------------------------------------------------------------------


class TestApplyMove:
    def test_apply_move_on_incomplete_state_raises(self) -> None:
        state = CubeState()
        with pytest.raises(ValueError):
            state.apply_move(Move(face=Face.R, modifier=Modifier.NONE))

    def test_apply_move_returns_new_instance_and_does_not_mutate_self(
        self,
    ) -> None:
        state = _make_solved()
        snapshot = _make_solved()
        result = state.apply_move(Move(face=Face.R, modifier=Modifier.NONE))
        assert result is not state
        assert state == snapshot  # original unchanged

    def test_clockwise_then_prime_undoes(self) -> None:
        state = _make_solved()
        cw = state.apply_move(Move(face=Face.R, modifier=Modifier.NONE))
        roundtrip = cw.apply_move(Move(face=Face.R, modifier=Modifier.PRIME))
        assert roundtrip == state

    def test_double_applied_twice_is_identity(self) -> None:
        state = _make_solved()
        once = state.apply_move(Move(face=Face.R, modifier=Modifier.DOUBLE))
        twice = once.apply_move(Move(face=Face.R, modifier=Modifier.DOUBLE))
        assert twice == state


# ----------------------------------------------------------------------
# Equality
# ----------------------------------------------------------------------


class TestEquality:
    def test_identical_states_are_equal(self) -> None:
        assert _make_solved() == _make_solved()

    def test_different_states_are_not_equal(self) -> None:
        a = _make_solved()
        b = _make_solved()
        b.clear_face(Face.U)
        assert a != b

    def test_compare_to_non_cubestate_returns_false(self) -> None:
        assert (_make_solved() == "not a cube state") is False
        assert (_make_solved() == 42) is False
        assert (_make_solved() == None) is False  # noqa: E711
