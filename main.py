"""Entry point and orchestrator for the Rubik Cube Solver.

This module wires together the perception, solving, and presentation
components into a single command-line application. It owns the four-phase
finite state machine (Startup -> Scanning -> Solving -> Guiding ->
Completion) and is the only module that imports every other primary module.

Public classes:
    Application: Top-level orchestrator with a ``run() -> int`` entry point.
"""
