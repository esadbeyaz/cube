"""User interface chrome for the Rubik Cube Solver.

This module owns all user-visible chrome: the OpenCV display window, the
HUD overlays drawn on top of camera frames during scanning and guiding, the
completion screen, and the CLI prompts that drive camera selection and
re-scan confirmation. It is the only module that calls ``cv2.imshow`` and
the only module that reads from stdin.

Public classes:
    UI: Renders HUD, prompts, and result screens; reads keyboard input.
"""
