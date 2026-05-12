"""Cube face detection for the Rubik Cube Solver.

This module locates a Rubik's cube face within a camera frame, auto-aligns
the detected face within a small rotation tolerance, and samples the central
region of each of the nine facelet cells. Sampled BGR patches are handed to
:class:`color_classifier.ColorClassifier` for color classification.

Public classes:
    CubeDetector: Detects the cube face and samples 3x3 facelet centers.

Public dataclasses:
    DetectionResult: Container for sampled patches, grid corners, and the
        rotation that was corrected during alignment.
"""
