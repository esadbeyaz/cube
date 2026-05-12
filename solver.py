"""Kociemba two-phase solver wrapper.

This module wraps the third-party :mod:`kociemba` library to compute a move
list that solves a given :class:`cube_state.CubeState`. It also exposes
serialization helpers that round-trip a list of :class:`cube_state.Move`
values to and from a whitespace-separated move string.

Public classes:
    Solver: Computes a Move_List from a CubeState using kociemba.

Public exceptions:
    SolverError: Base class for solver errors.
    SolverInvalidStateError: The cube state is not solvable.
    SolverTimeoutError: The solver exceeded its configured time budget.
"""
