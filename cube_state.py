"""Internal Rubik's cube state representation and serialization.

This module owns the in-memory representation of a Rubik's cube, validates
that a captured state is structurally well-formed, serializes to and parses
from the 54-character Kociemba face-letter string, and applies face-turn
permutations so the orchestrator can compute expected post-move states for
real-time move validation.

Public classes:
    CubeState: Internal representation of a Rubik's cube state.

Public enums and value types:
    Color: The six cube colors mapped to their Kociemba face letters.
    Face: The six cube faces (U, R, F, D, L, B).
    Modifier: Move modifier (NONE, PRIME, DOUBLE).
    Move: A single Singmaster-notation move.
    ValidationResult: Result of structural validation.
    SolveStats: Statistics computed at the end of a solve.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Color(Enum):
    """The six cube colors, with values set to their Kociemba face letters.

    Each cube color is mapped to the face letter of the face whose center
    facelet bears that color on a solved cube. This makes serialization to
    the Kociemba 54-character string a one-line ``''.join(c.value for c in
    facelets)``.

    Mapping:
        WHITE  -> ``'U'`` (up center)
        YELLOW -> ``'D'`` (down center)
        RED    -> ``'R'`` (right center)
        ORANGE -> ``'L'`` (left center)
        GREEN  -> ``'F'`` (front center)
        BLUE   -> ``'B'`` (back center)
    """

    WHITE = "U"
    YELLOW = "D"
    RED = "R"
    ORANGE = "L"
    GREEN = "F"
    BLUE = "B"


class Face(Enum):
    """The six cube faces, identified by their Kociemba face letters.

    Faces are named by their position on the cube relative to the solver's
    point of view: U (up), R (right), F (front), D (down), L (left),
    B (back).
    """

    U = "U"
    R = "R"
    F = "F"
    D = "D"
    L = "L"
    B = "B"


class Modifier(Enum):
    """Move modifier in Singmaster notation.

    NONE   -> ``''``  (90 degrees clockwise)
    PRIME  -> ``"'"`` (90 degrees counter-clockwise)
    DOUBLE -> ``'2'`` (180 degrees)
    """

    NONE = ""
    PRIME = "'"
    DOUBLE = "2"


@dataclass(frozen=True)
class Move:
    """A single cube move in Singmaster notation.

    Attributes:
        face: The face being rotated.
        modifier: The modifier applied to the rotation (NONE, PRIME, DOUBLE).

    The ``__str__`` representation concatenates the face letter and the
    modifier value, producing tokens such as ``'R'``, ``"R'"``, or ``'R2'``.
    Instances are frozen and hashable so they can be used in sets and as
    dictionary keys.
    """

    face: Face
    modifier: Modifier

    def __str__(self) -> str:
        return f"{self.face.value}{self.modifier.value}"


@dataclass
class ValidationResult:
    """Result of validating a :class:`CubeState`.

    Attributes:
        is_valid: ``True`` when the cube state satisfies all structural
            invariants (each face has 9 colors, each color appears exactly
            9 times across the cube, and each center facelet matches its
            face's canonical color).
        errors: Human-readable descriptions of every invariant that failed.
            Empty when ``is_valid`` is ``True``.
        suggested_rescans: Faces that the user should re-scan to fix the
            detected issues (e.g., faces whose center color is wrong or
            whose color counts deviate). Empty when ``is_valid`` is
            ``True``.
    """

    is_valid: bool
    errors: list[str] = field(default_factory=list)
    suggested_rescans: list[Face] = field(default_factory=list)


@dataclass
class SolveStats:
    """Statistics reported on the completion screen and CLI.

    Attributes:
        total_moves: Number of moves performed to solve the cube.
        total_seconds: Wall-clock time spent in the guiding phase.
        average_seconds_per_move: ``total_seconds / total_moves`` when
            ``total_moves > 0``; ``None`` when ``total_moves == 0`` (the
            cube was already solved and no moves were required).
    """

    total_moves: int
    total_seconds: float
    average_seconds_per_move: float | None


# ---------------------------------------------------------------------------
# Face-turn permutation table over the 54 facelet indices
# ---------------------------------------------------------------------------
#
# The Kociemba 54-character index layout is:
#
#     U: 0..8     R: 9..17    F: 18..26
#     D: 27..35   L: 36..44   B: 45..53
#
# with each face stored row-major (top-left = 0, top-middle = 1, ...,
# bottom-right = 8, relative to that face's index base).
#
# A "permutation" ``perm`` is a 54-tuple of ints where applying it to a list
# ``facelets`` is defined as::
#
#     new_facelets[i] = facelets[perm[i]]
#
# i.e. ``perm[i]`` is the *source* index whose value lands at index ``i``
# after the turn. With this convention, function composition matches normal
# left-to-right cube-move composition: applying ``A`` then ``B`` is
# ``_apply_perm(_apply_perm(state, A), B)``.
#
# Each clockwise face turn is built from eight 4-cycles:
#
#   - 2 cycles on the turning face itself (4 corners cycle, 4 edges cycle)
#   - 6 cycles on the four adjacent faces (3 stickers per adjacent face,
#     grouped into 3 cross-face 4-cycles, one per row/column position)


_IDENTITY: tuple[int, ...] = tuple(range(54))
"""The identity permutation over the 54 facelet indices."""


def _build_perm(cycles: list[tuple[int, ...]]) -> tuple[int, ...]:
    """Build a 54-element permutation tuple from a list of disjoint cycles.

    Each cycle ``(a, b, c, d)`` is interpreted as ``a -> b -> c -> d -> a``;
    that is, the value previously at ``a`` ends up at ``b``, the value at
    ``b`` ends up at ``c``, and so on. Indices not mentioned in any cycle
    are mapped to themselves.

    Args:
        cycles: A list of disjoint cycles, each cycle a tuple of facelet
            indices in ``range(54)``.

    Returns:
        A 54-tuple ``perm`` such that ``new[i] = old[perm[i]]`` realizes the
        composition of all the cycles.
    """
    perm = list(_IDENTITY)
    for cycle in cycles:
        n = len(cycle)
        for i in range(n):
            src = cycle[i]
            dst = cycle[(i + 1) % n]
            perm[dst] = src
    return tuple(perm)


# Cycle descriptions per face.  Each face contributes:
#   - one 4-cycle of its own corners (0,2,8,6 relative to face base)
#   - one 4-cycle of its own edges   (1,5,7,3 relative to face base)
#   - three 4-cycles of side stickers, derived from the standard URFDLB
#     Kociemba layout described above.

# U: cycle is F_top -> L_top -> B_top -> R_top -> F_top
_U_CYCLES: list[tuple[int, ...]] = [
    (0, 2, 8, 6),          # U-face corners
    (1, 5, 7, 3),          # U-face edges
    (18, 36, 45, 9),       # leftmost column of top rows
    (19, 37, 46, 10),
    (20, 38, 47, 11),
]

# D: cycle is F_bot -> R_bot -> B_bot -> L_bot -> F_bot
_D_CYCLES: list[tuple[int, ...]] = [
    (27, 29, 35, 33),      # D-face corners
    (28, 32, 34, 30),      # D-face edges
    (24, 15, 51, 42),
    (25, 16, 52, 43),
    (26, 17, 53, 44),
]

# R: cycle is D_right -> F_right -> U_right -> B_left(reversed) -> D_right
_R_CYCLES: list[tuple[int, ...]] = [
    (9, 11, 17, 15),       # R-face corners
    (10, 14, 16, 12),      # R-face edges
    (29, 20, 2, 51),
    (32, 23, 5, 48),
    (35, 26, 8, 45),
]

# L: cycle is U_left -> F_left -> D_left -> B_right(reversed) -> U_left
_L_CYCLES: list[tuple[int, ...]] = [
    (36, 38, 44, 42),      # L-face corners
    (37, 41, 43, 39),      # L-face edges
    (0, 18, 27, 53),
    (3, 21, 30, 50),
    (6, 24, 33, 47),
]

# F: cycle is U_bot -> R_left -> D_top(reversed) -> L_right(reversed) -> U_bot
_F_CYCLES: list[tuple[int, ...]] = [
    (18, 20, 26, 24),      # F-face corners
    (19, 23, 25, 21),      # F-face edges
    (6, 9, 29, 44),
    (7, 12, 28, 41),
    (8, 15, 27, 38),
]

# B: cycle is U_top(reversed) -> L_left -> D_bot -> R_right(reversed) -> U_top(rev)
_B_CYCLES: list[tuple[int, ...]] = [
    (45, 47, 53, 51),      # B-face corners
    (46, 50, 52, 48),      # B-face edges
    (2, 36, 33, 17),
    (1, 39, 34, 14),
    (0, 42, 35, 11),
]


CLOCKWISE_PERMUTATIONS: dict[Face, tuple[int, ...]] = {
    Face.U: _build_perm(_U_CYCLES),
    Face.R: _build_perm(_R_CYCLES),
    Face.F: _build_perm(_F_CYCLES),
    Face.D: _build_perm(_D_CYCLES),
    Face.L: _build_perm(_L_CYCLES),
    Face.B: _build_perm(_B_CYCLES),
}
"""Base 90-degree clockwise face-turn permutations over 54 facelet indices.

Each value is a 54-tuple ``perm`` such that applying it once produces a
single clockwise quarter-turn of the keyed face::

    new_facelets[i] = facelets[perm[i]]

The prime (counter-clockwise) and double (180-degree) variants are derived
from these by :func:`_inverse` and self-composition, so this table is the
single source of truth for the 18-move set.
"""


def _apply_perm(facelets, perm: tuple[int, ...]) -> list:
    """Apply a 54-index permutation to a sequence of facelets.

    Returns a brand new list ``result`` such that
    ``result[i] = facelets[perm[i]]`` for every ``i``. The input is not
    mutated and may be any sequence indexable by integers in ``range(54)``
    (typically ``list[Color]`` or ``list[int]``).

    Args:
        facelets: A sequence of length 54.
        perm: A 54-tuple of source indices.

    Returns:
        A new list of length 54 holding the permuted facelets.
    """
    return [facelets[perm[i]] for i in range(54)]


def _inverse(perm: tuple[int, ...]) -> tuple[int, ...]:
    """Return the inverse of a 54-index permutation.

    If ``perm`` realizes a clockwise quarter-turn (``X``), then
    ``_inverse(perm)`` realizes the counter-clockwise quarter-turn
    (``X'``). The inverse satisfies
    ``_apply_perm(_apply_perm(s, perm), _inverse(perm)) == list(s)``
    for any 54-element sequence ``s``.

    Args:
        perm: A 54-tuple permutation.

    Returns:
        The inverse permutation as a 54-tuple.
    """
    inv = [0] * 54
    for i, src in enumerate(perm):
        inv[src] = i
    return tuple(inv)


# ---------------------------------------------------------------------------
# Module-load self-check: each clockwise permutation must be a true bijection
# on range(54), and applying it four times must yield the identity. This
# catches any typo in the cycle tables above before the rest of the module
# tries to use them.
# ---------------------------------------------------------------------------
def _self_check_permutations() -> None:
    for face, perm in CLOCKWISE_PERMUTATIONS.items():
        assert len(perm) == 54, f"{face.value}: permutation length is not 54"
        assert sorted(perm) == list(range(54)), (
            f"{face.value}: permutation is not a bijection on range(54)"
        )
        s = list(_IDENTITY)
        for _ in range(4):
            s = _apply_perm(s, perm)
        assert s == list(_IDENTITY), (
            f"{face.value}: applying clockwise permutation 4 times does not "
            f"yield identity"
        )


_self_check_permutations()


# ---------------------------------------------------------------------------
# CubeState class
# ---------------------------------------------------------------------------


class CubeState:
    """Internal representation of a Rubik's cube state.

    A ``CubeState`` holds the 54 facelets of a cube as six per-face lists of
    nine :class:`Color` values in row-major order (top-left = 0, top-middle
    = 1, ..., bottom-right = 8). Faces that have not yet been scanned are
    stored as ``None`` so the orchestrator can distinguish "missing" from
    "captured but wrong".

    Public surface:

    * :meth:`set_face` / :meth:`get_face` / :meth:`clear_face`: per-face
      mutation. ``set_face`` validates length and element type and stores a
      defensive copy; ``get_face`` returns a copy so callers cannot mutate
      internal state; ``clear_face`` resets a face to ``None`` (the re-scan
      operation).
    * :meth:`is_complete`: ``True`` iff every face has been set.
    * :meth:`to_kociemba_string` / :meth:`from_kociemba_string`: serialize
      to / parse from the 54-character Kociemba face-letter string in the
      ``URFDLB`` order specified by :attr:`FACE_ORDER`.
    * :meth:`validate`: structural validation returning a
      :class:`ValidationResult` covering face length, center colors, and
      total color counts.
    * :meth:`apply_move`: returns a brand-new ``CubeState`` resulting from
      applying a :class:`Move` (clockwise / inverse / squared); the receiver
      is never mutated.

    Equality (``__eq__``) compares per-face lists exactly. ``CubeState`` is
    intentionally not hashable because it is mutable via ``set_face``.
    """

    FACE_ORDER: tuple[Face, ...] = (Face.U, Face.R, Face.F, Face.D, Face.L, Face.B)
    """Kociemba serialization order: U, R, F, D, L, B."""

    CENTER_COLOR: dict[Face, Color] = {
        Face.U: Color.WHITE,
        Face.R: Color.RED,
        Face.F: Color.GREEN,
        Face.D: Color.YELLOW,
        Face.L: Color.ORANGE,
        Face.B: Color.BLUE,
    }
    """Canonical center-facelet color for each face on a solved cube."""

    def __init__(self) -> None:
        self._faces: dict[Face, list[Color] | None] = {face: None for face in Face}

    # ------------------------------------------------------------------ #
    # Per-face mutators / accessors
    # ------------------------------------------------------------------ #

    def set_face(self, face: Face, colors: list[Color]) -> None:
        """Store the nine colors of ``face`` in row-major order.

        Args:
            face: The cube face being recorded.
            colors: Exactly nine :class:`Color` values in row-major order.

        Raises:
            ValueError: If ``len(colors) != 9``.
            TypeError: If any element of ``colors`` is not a :class:`Color`.
        """
        if len(colors) != 9:
            raise ValueError(
                f"{face.value} face requires 9 colors, got {len(colors)}"
            )
        for i, c in enumerate(colors):
            if not isinstance(c, Color):
                raise TypeError(
                    f"{face.value} face color at index {i} is not a Color: "
                    f"{c!r}"
                )
        # Defensive copy so later mutations of the input don't leak in.
        self._faces[face] = list(colors)

    def get_face(self, face: Face) -> list[Color] | None:
        """Return a copy of the stored colors for ``face`` or ``None``.

        The returned list is a fresh copy, so callers can mutate it without
        affecting the internal state.
        """
        stored = self._faces[face]
        if stored is None:
            return None
        return list(stored)

    def clear_face(self, face: Face) -> None:
        """Discard any colors previously stored for ``face`` (re-scan)."""
        self._faces[face] = None

    # ------------------------------------------------------------------ #
    # Completeness / serialization
    # ------------------------------------------------------------------ #

    def is_complete(self) -> bool:
        """Return ``True`` iff every face has been set."""
        return all(self._faces[face] is not None for face in self.FACE_ORDER)

    def to_kociemba_string(self) -> str:
        """Serialize the state into a 54-char Kociemba face-letter string.

        Faces are concatenated in :attr:`FACE_ORDER` (``URFDLB``), and each
        face contributes its nine ``Color.value`` characters in row-major
        order.

        Raises:
            ValueError: If the cube state is not complete.
        """
        if not self.is_complete():
            raise ValueError("Cube state is not complete")
        parts: list[str] = []
        for face in self.FACE_ORDER:
            colors = self._faces[face]
            assert colors is not None  # is_complete() guarantees this
            parts.append("".join(c.value for c in colors))
        return "".join(parts)

    @classmethod
    def from_kociemba_string(cls, s: str) -> "CubeState":
        """Parse a 54-char Kociemba face-letter string into a ``CubeState``.

        Args:
            s: A 54-character string consisting solely of the face letters
                ``U``, ``R``, ``F``, ``D``, ``L``, ``B``.

        Returns:
            A new :class:`CubeState` whose six faces are populated from
            ``s`` in :attr:`FACE_ORDER`.

        Raises:
            ValueError: If ``s`` is not a 54-character string or contains
                any character outside ``{U, R, F, D, L, B}``.
        """
        if not isinstance(s, str) or len(s) != 54:
            raise ValueError(
                f"Kociemba string must be 54 characters, got "
                f"{len(s) if isinstance(s, str) else type(s).__name__}"
            )
        valid_letters = {"U", "R", "F", "D", "L", "B"}
        for i, ch in enumerate(s):
            if ch not in valid_letters:
                raise ValueError(
                    f"Kociemba string contains illegal character "
                    f"{ch!r} at index {i}; expected one of "
                    f"{sorted(valid_letters)}"
                )
        color_for_letter: dict[str, Color] = {c.value: c for c in Color}
        state = cls()
        for i, face in enumerate(cls.FACE_ORDER):
            chunk = s[i * 9 : (i + 1) * 9]
            colors = [color_for_letter[ch] for ch in chunk]
            state.set_face(face, colors)
        return state

    # ------------------------------------------------------------------ #
    # Validation
    # ------------------------------------------------------------------ #

    def validate(self) -> ValidationResult:
        """Validate structural invariants of the current state.

        Checks performed:

        1. Each face has been set (9 colors).
        2. Each set face's center facelet (index 4) matches the canonical
           color for that face.
        3. Across all set faces, each :class:`Color` appears exactly nine
           times.

        ``suggested_rescans`` is populated with faces whose center is
        wrong, faces that have not yet been scanned, and (when total
        color counts deviate) every face that is currently set.

        Returns:
            A :class:`ValidationResult` whose ``is_valid`` is ``True`` only
            when every check above passes.
        """
        errors: list[str] = []
        rescans: set[Face] = set()

        # Check 1: each face has 9 colors.
        any_missing = False
        for face in self.FACE_ORDER:
            colors = self._faces[face]
            if colors is None:
                errors.append(f"{face.value} face has not been scanned")
                rescans.add(face)
                any_missing = True

        # Check 2: center facelet matches the canonical color.
        for face in self.FACE_ORDER:
            colors = self._faces[face]
            if colors is None:
                continue
            center = colors[4]
            expected = self.CENTER_COLOR[face]
            if center != expected:
                errors.append(
                    f"{face.value} center is {center.name}, expected "
                    f"{expected.name}"
                )
                rescans.add(face)

        # Check 3: each color appears exactly 9 times across the cube.
        # Only meaningful when every face is present; with missing faces
        # the totals can't add up to 54 by definition.
        if not any_missing:
            counts: dict[Color, int] = {c: 0 for c in Color}
            for face in self.FACE_ORDER:
                colors = self._faces[face]
                assert colors is not None
                for c in colors:
                    counts[c] += 1
            count_off = False
            for color, count in counts.items():
                if count != 9:
                    errors.append(
                        f"{color.name} appears {count} times, expected 9"
                    )
                    count_off = True
            if count_off:
                # We can't tell which face is the culprit just from totals,
                # so suggest re-scanning every set face.
                for face in self.FACE_ORDER:
                    if self._faces[face] is not None:
                        rescans.add(face)

        is_valid = not errors
        return ValidationResult(
            is_valid=is_valid,
            errors=errors,
            suggested_rescans=sorted(
                rescans, key=lambda f: self.FACE_ORDER.index(f)
            ),
        )

    # ------------------------------------------------------------------ #
    # Move application
    # ------------------------------------------------------------------ #

    def apply_move(self, move: Move) -> "CubeState":
        """Return a new ``CubeState`` produced by applying ``move``.

        The receiver is never mutated. Requires the cube state to be
        complete (every face set); raises :class:`ValueError` otherwise.

        ``move.modifier`` selects the variant of the base clockwise
        permutation:

        * :attr:`Modifier.NONE`   - apply once (clockwise quarter-turn).
        * :attr:`Modifier.PRIME`  - apply the inverse (counter-clockwise).
        * :attr:`Modifier.DOUBLE` - apply the base permutation twice (180°).

        Args:
            move: The move to apply.

        Returns:
            A brand-new :class:`CubeState` reflecting the post-move
            configuration.

        Raises:
            ValueError: If the cube state is not complete.
        """
        if not self.is_complete():
            raise ValueError("Cannot apply a move to an incomplete cube state")

        base = CLOCKWISE_PERMUTATIONS[move.face]

        # Flatten current state into a 54-element list in FACE_ORDER.
        flat: list[Color] = []
        for face in self.FACE_ORDER:
            colors = self._faces[face]
            assert colors is not None
            flat.extend(colors)

        if move.modifier is Modifier.NONE:
            permuted = _apply_perm(flat, base)
        elif move.modifier is Modifier.PRIME:
            permuted = _apply_perm(flat, _inverse(base))
        elif move.modifier is Modifier.DOUBLE:
            permuted = _apply_perm(_apply_perm(flat, base), base)
        else:  # pragma: no cover - exhaustive enum
            raise ValueError(f"Unknown move modifier: {move.modifier!r}")

        # Unflatten back into a fresh CubeState.
        new_state = CubeState()
        for i, face in enumerate(self.FACE_ORDER):
            new_state.set_face(face, permuted[i * 9 : (i + 1) * 9])
        return new_state

    # ------------------------------------------------------------------ #
    # Equality
    # ------------------------------------------------------------------ #

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, CubeState):
            return NotImplemented
        for face in self.FACE_ORDER:
            if self._faces[face] != other._faces[face]:
                return False
        return True

    # CubeState is mutable via set_face / clear_face, so it must not be
    # hashable; setting __hash__ to None disables hashing on instances.
    __hash__ = None  # type: ignore[assignment]
