"""Shared pytest fixtures for the Rubik Cube Solver test suite.

This module is intentionally empty for now; fixtures will be added as the
test suite grows. Planned shared fixtures:

- ``solved_cube_state``: a :class:`cube_state.CubeState` initialized to the
  canonical solved configuration.
- ``mock_camera``: a stand-in for :class:`camera_manager.CameraManager`
  that yields pre-recorded frames so detector and orchestrator tests can
  run without real hardware.
- ``headless_pygame``: a fixture that initializes PyGame in a headless
  (dummy video driver) mode so animation tests run in CI.
"""
