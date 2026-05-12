"""Move animation and overlay rendering for the Rubik Cube Solver.

This module renders move arrows, face highlights, and textual labels onto
camera frames during the guiding phase. It supports two pluggable backends:
a default 2D OpenCV overlay backend that draws directly onto BGR frames, and
an optional 3D PyGame/OpenGL backend that renders the cube in a separate
window with the same Move semantics.

Public classes:
    AnimationEngine: Renders move arrows, overlays, and (optionally) a 3D
        cube.

Public enums:
    Backend: Selects between the 2D overlay and 3D PyGame/OpenGL backends.
"""
