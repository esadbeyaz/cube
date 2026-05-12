"""Unit tests for the enums and value types defined in :mod:`cube_state`.

These tests exercise the public surface of task 2.1: the ``Color``, ``Face``,
and ``Modifier`` enums, the frozen ``Move`` dataclass and its Singmaster
``__str__`` representation, and the ``ValidationResult`` and ``SolveStats``
value containers. They serve as a minimal smoke test before the larger
``CubeState`` class is built on top in tasks 2.2 and 2.3.
"""

from __future__ import annotations

import pytest

from cube_state import (
    Color,
    Face,
    Modifier,
    Move,
    SolveStats,
    ValidationResult,
)


class TestColorEnum:
    def test_color_values_are_kociemba_face_letters(self) -> None:
        assert Color.WHITE.value == "U"
        assert Color.YELLOW.value == "D"
        assert Color.RED.value == "R"
        assert Color.ORANGE.value == "L"
        assert Color.GREEN.value == "F"
        assert Color.BLUE.value == "B"

    def test_all_six_colors_present(self) -> None:
        assert {c.name for c in Color} == {
            "WHITE",
            "YELLOW",
            "RED",
            "ORANGE",
            "GREEN",
            "BLUE",
        }


class TestFaceEnum:
    def test_face_values(self) -> None:
        assert Face.U.value == "U"
        assert Face.R.value == "R"
        assert Face.F.value == "F"
        assert Face.D.value == "D"
        assert Face.L.value == "L"
        assert Face.B.value == "B"

    def test_all_six_faces_present(self) -> None:
        assert {f.name for f in Face} == {"U", "R", "F", "D", "L", "B"}


class TestModifierEnum:
    def test_modifier_values(self) -> None:
        assert Modifier.NONE.value == ""
        assert Modifier.PRIME.value == "'"
        assert Modifier.DOUBLE.value == "2"


class TestMove:
    @pytest.mark.parametrize(
        ("face", "modifier", "expected"),
        [
            (Face.R, Modifier.NONE, "R"),
            (Face.R, Modifier.PRIME, "R'"),
            (Face.R, Modifier.DOUBLE, "R2"),
            (Face.U, Modifier.NONE, "U"),
            (Face.U, Modifier.PRIME, "U'"),
            (Face.U, Modifier.DOUBLE, "U2"),
        ],
    )
    def test_str_returns_singmaster_notation(
        self, face: Face, modifier: Modifier, expected: str
    ) -> None:
        assert str(Move(face=face, modifier=modifier)) == expected

    def test_move_is_frozen(self) -> None:
        move = Move(face=Face.R, modifier=Modifier.NONE)
        with pytest.raises(Exception):
            # Frozen dataclass raises FrozenInstanceError (a subclass of
            # AttributeError) when assignment is attempted.
            move.face = Face.U  # type: ignore[misc]

    def test_move_is_hashable_and_equatable(self) -> None:
        a = Move(face=Face.R, modifier=Modifier.PRIME)
        b = Move(face=Face.R, modifier=Modifier.PRIME)
        c = Move(face=Face.R, modifier=Modifier.NONE)
        assert a == b
        assert hash(a) == hash(b)
        assert a != c
        assert {a, b, c} == {a, c}


class TestValidationResult:
    def test_construct_valid_with_defaults(self) -> None:
        result = ValidationResult(is_valid=True)
        assert result.is_valid is True
        assert result.errors == []
        assert result.suggested_rescans == []

    def test_construct_invalid_with_errors_and_rescans(self) -> None:
        result = ValidationResult(
            is_valid=False,
            errors=["U center is not white"],
            suggested_rescans=[Face.U, Face.R],
        )
        assert result.is_valid is False
        assert result.errors == ["U center is not white"]
        assert result.suggested_rescans == [Face.U, Face.R]

    def test_default_factories_are_independent(self) -> None:
        a = ValidationResult(is_valid=True)
        b = ValidationResult(is_valid=True)
        a.errors.append("oops")
        a.suggested_rescans.append(Face.B)
        assert b.errors == []
        assert b.suggested_rescans == []


class TestSolveStats:
    def test_construct_with_average(self) -> None:
        stats = SolveStats(
            total_moves=20, total_seconds=40.0, average_seconds_per_move=2.0
        )
        assert stats.total_moves == 20
        assert stats.total_seconds == 40.0
        assert stats.average_seconds_per_move == 2.0

    def test_construct_with_no_moves_uses_none_average(self) -> None:
        stats = SolveStats(
            total_moves=0, total_seconds=0.0, average_seconds_per_move=None
        )
        assert stats.total_moves == 0
        assert stats.total_seconds == 0.0
        assert stats.average_seconds_per_move is None
