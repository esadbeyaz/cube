# Implementation Plan: Rubik Cube Solver

## Overview

This plan converts the Rubik Cube Solver design into a sequence of incremental coding tasks. Implementation proceeds bottom-up: first project scaffolding, then pure-data modules (`cube_state.py`, `solver.py`), then pure-function modules (`color_classifier.py`, `cube_detector.py`), then I/O modules (`camera_manager.py`), then presentation (`animation_engine.py`, `ui.py`), and finally the orchestrator (`main.py`) that wires them together. Each step builds on prior steps so that no orphaned code is left at the end of any task.

Property-based tests are written with [Hypothesis](https://hypothesis.readthedocs.io/) and live close to the module they exercise. Each of the 21 correctness properties has its own dedicated sub-task. Tests sub-tasks are marked optional with `*` and can be skipped for a faster MVP, but are recommended for full traceability.

The implementation language is **Python** (3.10+), as specified throughout the design (type hints, dataclasses, `numpy`, `cv2`, `kociemba`).

## Tasks

- [x] 1. Set up project scaffolding and dependencies
  - Create the module layout from design.md: `camera_manager.py`, `cube_detector.py`, `color_classifier.py`, `cube_state.py`, `solver.py`, `animation_engine.py`, `ui.py`, `main.py` (each as an empty stub with the top-of-file docstring describing its responsibility).
  - Create `requirements.txt` with pinned versions: `opencv-python`, `numpy`, `kociemba`, `pygame`, `PyOpenGL`, `hypothesis`, `pytest`.
  - Create `tests/` directory with an empty `conftest.py` for shared fixtures (`solved_cube_state`, `mock_camera`, `headless_pygame`).
  - Add a `.gitignore` covering `__pycache__/`, `*.pyc`, `.pytest_cache/`, `.hypothesis/`.
  - _Requirements: 11.1, 11.2, 11.5, 14.5_

- [ ] 2. Implement core data models in `cube_state.py`
  - [x] 2.1 Define enums and immutable value types
    - Implement `Color` enum with values `'U','D','R','L','F','B'` (Kociemba face letters) for `WHITE, YELLOW, RED, ORANGE, GREEN, BLUE`.
    - Implement `Face` enum with values `'U','R','F','D','L','B'`.
    - Implement `Modifier` enum with values `'', "'", '2'` for `NONE, PRIME, DOUBLE`.
    - Implement frozen `@dataclass Move(face: Face, modifier: Modifier)` with a `__str__` returning Singmaster notation.
    - Implement `@dataclass ValidationResult(is_valid, errors, suggested_rescans)`.
    - Implement `@dataclass SolveStats(total_moves, total_seconds, average_seconds_per_move)`.
    - _Requirements: 6.2, 11.2_

  - [x] 2.2 Encode the 18-move face-turn permutation table over 54 facelet indices
    - Define a module-level constant `CLOCKWISE_PERMUTATIONS: dict[Face, tuple[int, ...]]` mapping each face to its base clockwise permutation.
    - Provide a helper `_apply_perm(facelets, perm)` and `_inverse(perm)` so `'`-moves and `2`-moves can be derived without duplication.
    - _Requirements: 9.2_

  - [x] 2.3 Implement the `CubeState` class
    - Constructor initializes an empty `dict[Face, list[Color] | None]`.
    - `set_face(face, colors)` validates length 9 and stores a copy.
    - `get_face(face)` returns the stored list or `None`.
    - `is_complete()` returns `True` iff all six faces are set.
    - `to_kociemba_string()` concatenates faces in `URFDLB` order producing a 54-char string of `Color.value` characters.
    - `from_kociemba_string(s)` (classmethod) parses a 54-char string back into a `CubeState`, raising `ValueError` on malformed input.
    - `validate()` returns a `ValidationResult` covering: each face has 9 colors, each color appears exactly 9 times across the cube, each center facelet (index 4) matches the face's canonical color. Populate `suggested_rescans` with faces whose center is wrong or whose color counts deviate.
    - `apply_move(move)` returns a new `CubeState` produced by applying the appropriate permutation (clockwise / inverse / squared).
    - _Requirements: 2.5, 2.6, 5.3, 7.1, 7.2, 7.3, 9.2, 13.2_

  - [ ] 2.4 Property test for CubeState serialization round-trip
    - **Property 1: CubeState serialization round-trip**
    - **Validates: Requirements 2.6, 7.1, 7.2, 7.3**
    - Use the `valid_scrambles()` strategy (apply random move list to a solved cube) and assert `from_kociemba_string(state.to_kociemba_string()) == state` and that the serialized string has length 54 over `{U,R,F,D,L,B}`.

  - [ ] 2.5 Property test for CubeState validity invariants
    - **Property 4: CubeState validity matches the structural invariants**
    - **Validates: Requirements 4.6, 5.4, 13.2**
    - Generate both valid scrambles and perturbed states (swap two facelets, alter a center, drop a color) and assert `validate().is_valid` matches the structural invariants and that `suggested_rescans` is non-empty when invalid.

  - [ ] 2.6 Property test for per-face set/get round-trip
    - **Property 7: Per-face set/get round-trip**
    - **Validates: Requirement 5.3**
    - For any `Face` and any 9-tuple of `Color`, `set_face` followed by `get_face` returns an equal list.

  - [ ] 2.7 Property test for re-scan discards stored colors
    - **Property 8: Re-scan discards stored colors**
    - **Validates: Requirement 5.2**
    - After `set_face(f, colors)`, invoking the re-scan operation for `f` (clearing the entry) leaves `get_face(f)` unset and every other face unchanged.

  - [ ] 2.8 Property test for completeness iff all six faces set
    - **Property 9: Completeness iff all six faces are set**
    - **Validates: Requirement 2.5**
    - For any subset `S ⊆ {U,R,F,D,L,B}`, `is_complete()` returns `True` iff `S = {U,R,F,D,L,B}`.

- [ ] 3. Implement `solver.py`
  - [ ] 3.1 Implement move serialization helpers
    - `Solver.serialize_moves(moves)` returns moves joined by single spaces using each `Move`'s `__str__`.
    - `Solver.parse_moves(s)` splits on whitespace, parses each token into a `Move`, raising `ValueError` for unknown tokens.
    - _Requirements: 7.4, 7.5, 7.6_

  - [ ] 3.2 Implement the Kociemba wrapper
    - `Solver.__init__(timeout_seconds=10.0)` stores the timeout.
    - `Solver.solve(state)` calls `kociemba.solve(state.to_kociemba_string())`, parses the returned move string into `list[Move]`, and returns it.
    - Define module-level `SolverError`, `SolverInvalidStateError`, `SolverTimeoutError`. Wrap the underlying `kociemba` call so `ValueError` becomes `SolverInvalidStateError` and timeouts (enforced via `concurrent.futures` with the configured budget) become `SolverTimeoutError`.
    - Handle the already-solved case: if `state` serializes to the canonical solved string, return `[]` without invoking Kociemba.
    - _Requirements: 6.1, 6.2, 6.4, 6.5, 12.3_

  - [ ] 3.3 Property test for move list serialization round-trip
    - **Property 2: Move list serialization round-trip**
    - **Validates: Requirements 7.4, 7.5, 7.6**
    - `parse_moves(serialize_moves(moves)) == moves` for any `move_lists()`.

  - [ ] 3.4 Property test for solver returns legal moves that solve any valid scramble
    - **Property 3: Solver returns legal moves that solve any valid scramble**
    - **Validates: Requirements 6.1, 6.2**
    - Generate via `valid_scrambles(max_depth=20)`, call `Solver.solve`, and assert (a) every returned `Move` is in the legal 18-move set and (b) folding `apply_move` over the returned list yields the solved cube. Use `deadline=None` for this property.

- [ ] 4. Checkpoint - cube state and solver
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 5. Implement `color_classifier.py`
  - [ ] 5.1 Define the HSV threshold table and result type
    - Implement the `HSV_RANGES` class constant exactly as in design.md (red as a union of two ranges).
    - Implement `@dataclass ClassificationResult(color, confidence, is_uncertain)`.
    - _Requirements: 4.1, 4.2, 4.3_

  - [ ] 5.2 Implement `ColorClassifier.classify`
    - Convert the BGR patch to HSV via `cv2.cvtColor(patch, cv2.COLOR_BGR2HSV)`.
    - For each color, compute `matched_pixels / total_pixels` across the union of its HSV ranges using `cv2.inRange` masks.
    - Return the color with the highest match ratio. Confidence = winning ratio. `is_uncertain = confidence < self.confidence_threshold`.
    - _Requirements: 4.1, 4.2, 4.3, 4.4_

  - [ ] 5.3 Implement `ColorClassifier.classify_face`
    - Vectorize across 9 patches; the entire call must complete within the 50 ms/face budget on the target hardware.
    - Return a `list[ClassificationResult]` of length 9.
    - _Requirements: 12.2_

  - [ ] 5.4 Property test for color classification brightness invariance
    - **Property 11: Color classification is invariant under brightness variation**
    - **Validates: Requirement 4.3**
    - Use `solid_color_patches(color)` strategy with `V ∈ [80, 240]` and assert `classify(patch).color == color` and `is_uncertain == False`.

  - [ ] 5.5 Property test for classification totality and range
    - **Property 12: Classification totality and range**
    - **Validates: Requirement 4.2**
    - For any `random_bgr_patches()`, the returned `color` is one of the six `Color` enum values.

  - [ ] 5.6 Property test for uncertainty iff confidence below threshold
    - **Property 13: Uncertainty iff confidence below threshold**
    - **Validates: Requirement 4.4**
    - For any patch and any `τ ∈ [0, 1]`, `ColorClassifier(confidence_threshold=τ).classify(patch).is_uncertain == (confidence < τ)`.

- [ ] 6. Implement `cube_detector.py`
  - [ ] 6.1 Implement contour-based face localization
    - Convert frame to grayscale, apply `cv2.adaptiveThreshold` and morphological close/open to suppress noise.
    - Find external contours, pick the largest 4-vertex contour whose aspect ratio is near 1.
    - Use `cv2.minAreaRect` to obtain the rotated bounding box; expose its angle as `rotation_deg`.
    - _Requirements: 3.1, 3.2_

  - [ ] 6.2 Implement axis-aligned warp and 3x3 grid sampling
    - Build an affine transform that rotates the bounding rectangle to axis-aligned orientation; warp the frame via `cv2.warpAffine`.
    - Slice the warped face into a 3x3 grid; for each cell extract a central patch sized by `sample_ratio` (default 0.4) of the cell.
    - Return a `DetectionResult(samples, grid_corners, rotation_deg)` (dataclass) or `None` if no grid was found this frame.
    - _Requirements: 3.4, 3.5_

  - [ ] 6.3 Implement `detected_state_for_face`
    - Convenience method that runs `detect` then `classifier.classify_face(samples)`, returning a 9-element `list[Color]` or `None` if detection failed.
    - Used by the move validation loop and by Property 14.
    - _Requirements: 9.1, 9.2_

  - [ ] 6.4 Property test for detector tolerance to ±15° rotation
    - **Property 14: Detector tolerance to ±15° rotation**
    - **Validates: Requirement 3.2**
    - Use the `cube_face_images(angle_range=(-15, 15))` strategy: render a synthetic 3x3 grid of solid-color cells with known colors, rotate by `θ ∈ [-15°, +15°]`, then assert that `detect` + `classify_face` recover the 9 ground-truth colors in row-major order. Use `deadline=None`.

  - [ ] 6.5 Property test that samples lie within the central region of each cell
    - **Property 15: Samples lie within the central region of each cell**
    - **Validates: Requirement 3.5**
    - For any random grid corners and configured `sample_ratio r`, each of the 9 sample patches is fully contained within the inner `r × r` square centered on its grid cell.

- [ ] 7. Implement `camera_manager.py`
  - [ ] 7.1 Implement camera enumeration and lifecycle
    - `CameraManager.list_cameras(max_index=8)` probes indices 0..max_index-1 by attempting to open each `cv2.VideoCapture`, releases any opened handle immediately, and returns the indices that succeeded.
    - `__init__(index)` opens the device; raise `CameraError` if `isOpened()` is `False`.
    - `read()` calls `cap.read()`; raise `CameraDisconnectedError` if the read returns `False` mid-stream.
    - `release()` releases the handle; safe to call multiple times.
    - `fps` property returns frames-per-second measured over the trailing 1-second window.
    - Define `CameraError` and `CameraDisconnectedError` exception classes in this module.
    - _Requirements: 1.1, 1.3, 1.6, 12.1, 13.1_

  - [ ] 7.2 Unit tests for camera_manager behavior
    - Mock `cv2.VideoCapture` to test `list_cameras` filters out indices that fail to open, that `__init__` raises `CameraError` on failure, that `read` raises `CameraDisconnectedError` when `cap.read()` returns `False`, and that `release()` is idempotent.
    - _Requirements: 1.1, 1.3, 13.1_

- [ ] 8. Checkpoint - perception modules
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 9. Implement `animation_engine.py`
  - [ ] 9.1 Implement the 2D OpenCV overlay backend
    - `Backend` enum with at least `CV2_OVERLAY` (default) and `PYGAME_3D` (optional).
    - `render_move(frame, move, progress)` draws (a) a per-face arrow on `move.face` using `cv2.arrowedLine` whose direction is clockwise for `NONE`, counter-clockwise for `PRIME`, and a 180° / double-headed arrow for `DOUBLE`; (b) the textual label from `label_for_move(move)` via `cv2.putText`.
    - `label_for_move(move)` returns "Rotate {face} face clockwise" / "counter-clockwise" / "180°" depending on the modifier.
    - `render_transition(frame, from_move, to_move, elapsed_ms)` interpolates between move indicators across a duration in `[200, 600]` ms.
    - _Requirements: 8.1, 8.2, 8.3, 8.4, 8.5, 8.6, 12.4_

  - [ ] 9.2 Wire the optional PyGame/OpenGL 3D backend
    - When `Backend.PYGAME_3D` is selected, open a separate PyGame window and render the cube in 3D with the same `Move` semantics as the 2D backend.
    - Maintain ≥ 30 FPS render rate during animation.
    - _Requirements: 8.7, 12.4_

  - [ ] 9.3 Property test for animation indicator and label match the move
    - **Property 16: Animation indicator and label match the move**
    - **Validates: Requirements 8.1, 8.2, 8.3, 8.4, 8.5, 8.7**
    - For any `Move m`, `render_move(blank_frame, m, progress)` produces a frame containing (a) a visible indicator on the correct face whose direction matches the modifier and (b) the `label_for_move(m)` text. Run for both backends (skip the OpenGL path if no headless context is available).

- [ ] 10. Implement `ui.py`
  - [ ] 10.1 Implement window management and CLI prompts
    - `__init__(window_name)` creates an OpenCV named window.
    - `show_frame(frame)` calls `cv2.imshow` and `cv2.waitKey(1)`.
    - `print_camera_menu(indices)` numbers the indices, prompts on stdin, re-prompts on non-integer / out-of-range input, returns the chosen integer index.
    - `prompt_confirm_or_rescan()` reads keyboard input ('y'/'n' or equivalent) and returns `'confirm'` or `'rescan'`.
    - _Requirements: 1.2, 1.4, 5.1_

  - [ ] 10.2 Implement scanning HUD
    - `render_scanning_hud(frame, expected_face, detection, classifications)` overlays: the expected face name (`f.value`), the detected grid outline when present, per-cell highlights for any `is_uncertain` classification, and a "Rescan?" prompt when any cell is uncertain. When `detection is None`, show "align cube" guidance text instead.
    - _Requirements: 2.2, 2.4, 3.3, 3.4, 4.5_

  - [ ] 10.3 Implement guiding HUD and completion screen
    - `render_guiding_hud(frame, move, index, total, warning)` overlays the textual move label, an `index/total` progress indicator, and (when `warning` is non-`None`) the warning text (e.g., "Wrong rotation, expected R'").
    - `render_completion(stats)` renders the "Cube Solved Successfully" screen showing `total_moves`, `total_seconds`, and `average_seconds_per_move` (or "no moves required" when `total_moves == 0`).
    - `print_move_list(moves)` prints the serialized move list to stdout.
    - `print_stats(stats)` prints the same statistics to stdout in human-readable format.
    - _Requirements: 9.3, 9.4, 10.1, 10.3, 10.4, 10.6_

  - [ ] 10.4 Property test for uncertain facelets are highlighted with re-scan prompt
    - **Property 17: Uncertain facelets are highlighted with re-scan prompt**
    - **Validates: Requirement 4.5**
    - For any 9-tuple of `ClassificationResult` with at least one `is_uncertain=True`, the rendered frame has a highlight at the uncertain grid cells and the rendered text contains a re-scan prompt.

  - [ ] 10.5 Property test for progress indicator shows current and total
    - **Property 18: Progress indicator shows current and total**
    - **Validates: Requirement 9.4**
    - For any `(index, total)` with `0 ≤ index < total`, the frame from `render_guiding_hud` contains both `str(index + 1)` and `str(total)` as visible text.

  - [ ] 10.6 Property test for HUD shows expected and recorded face names
    - **Property 20: HUD shows expected and recorded face names**
    - **Validates: Requirements 2.2, 2.4**
    - For any `Face f`, `render_scanning_hud` with `expected_face=f` contains `f.value`, and the post-record confirmation message contains `f.value`.

- [ ] 11. Implement `main.py` orchestrator
  - [ ] 11.1 Implement the `Application` class skeleton and FSM
    - Define `Application` with `run() -> int`. Implement the four-phase FSM (Startup → Scanning → Solving → Guiding → Completion) using a private `_phase` field and a top-level loop.
    - Wrap the loop in `try / except (KeyboardInterrupt, SystemExit)` so that `CameraManager.release()` always runs and the process exits with non-zero status on interrupt.
    - This task wires the previously-built modules; no new perception/solver logic.
    - _Requirements: 11.3, 11.4, 13.3_

  - [ ] 11.2 Implement Startup phase: camera enumeration and selection
    - Call `CameraManager.list_cameras()`. If empty, print "no camera detected" and exit non-zero.
    - Otherwise print the menu via `UI.print_camera_menu`, re-prompting on invalid input until a valid index is entered, and only then invoke `CameraManager(index=...)`.
    - _Requirements: 1.1, 1.2, 1.3, 1.4, 1.5_

  - [ ] 11.3 Implement Scanning phase
    - Iterate over `CubeState.FACE_ORDER` (U, R, F, D, L, B). For each expected face: read frames, run `Cube_Detector.detect`, when a stable grid is found classify the 9 cells, render the scanning HUD, prompt confirm-or-rescan. On confirm, store via `CubeState.set_face` and advance. On rescan, drop the stored entry for that face and stay on it.
    - When `CubeState.is_complete()`, run `validate()`. If invalid, print errors, surface `suggested_rescans`, and return to scanning the relevant faces; otherwise transition to Solving.
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 5.1, 5.2, 5.3, 5.4_

  - [ ] 11.4 Implement Solving phase
    - Call `Solver.solve(state)`. On `SolverInvalidStateError` / `SolverTimeoutError` / any other exception raised by Kociemba, log a descriptive message including the original exception type, render the "solution not found" UI, and offer the user a re-scan path back to Scanning rather than terminating.
    - On success, print the move list via `UI.print_move_list`. If empty, render the "cube already solved" message and skip directly to Completion.
    - _Requirements: 6.1, 6.3, 6.4, 6.5, 13.4_

  - [ ] 11.5 Implement Guiding phase with move validation
    - Track `current_move_index` and the `expected_state` (initially the scanned state, updated by `apply_move` after each verified move).
    - Each frame: read camera, run `Cube_Detector.detected_state_for_face` for each visible face (or the full cube via re-scan when needed), compare against `expected_state.apply_move(move_list[current_move_index])`. If equal, advance to the next move and update `expected_state`. If equal to `expected_state.apply_move(some_other_move)`, render a "wrong rotation" warning that names `str(expected_move)` and do not advance.
    - Render the guiding HUD via `UI.render_guiding_hud(frame, move, current_move_index, len(move_list), warning)`. Render move animation via `Animation_Engine.render_move`.
    - When `current_move_index == len(move_list)`, transition to Completion.
    - _Requirements: 8.1, 9.1, 9.2, 9.3, 9.4, 9.5_

  - [ ] 11.6 Implement Completion phase and statistics
    - Build `SolveStats(total_moves=len(move_list), total_seconds=elapsed, average_seconds_per_move=elapsed/total_moves if total_moves > 0 else None)`.
    - Render the "Cube Solved Successfully" screen via `UI.render_completion`. Print the same stats via `UI.print_stats`. When `total_moves == 0`, render "no moves required" instead of an average.
    - Release the camera and return exit code 0.
    - _Requirements: 10.1, 10.2, 10.3, 10.4, 10.5, 10.6_

  - [ ] 11.7 Property test for detected post-move state advances the solver loop
    - **Property 5: Detected post-move state advances the solver loop**
    - **Validates: Requirement 9.2**
    - With a mocked `CubeDetector` that returns `s.apply_move(m_expected)`, advance the orchestrator's guiding loop one step and assert (a) `current_move_index` increments and (b) no "wrong rotation" warning is rendered.

  - [ ] 11.8 Property test for wrong-move warning names the expected move
    - **Property 6: Wrong-move warning names the expected move**
    - **Validates: Requirement 9.3**
    - With a mocked `CubeDetector` that returns `s.apply_move(m_wrong)` where `m_wrong != m_expected`, assert the rendered HUD contains `str(m_expected)` in its warning text and that `current_move_index` is unchanged.

  - [ ] 11.9 Property test for CLI rejects all invalid camera indices
    - **Property 10: CLI rejects all invalid camera indices**
    - **Validates: Requirement 1.4**
    - Mock `CameraManager` and stdin. For any sequence of inputs whose every prefix contains an invalid entry followed by a final valid index `i`, assert (a) the CLI re-prompts on each invalid entry, (b) `CameraManager(index=...)` is never called for invalid entries, and (c) it is called exactly once with `i`.

  - [ ] 11.10 Property test for SolveStats computation and rendering correctness
    - **Property 19: SolveStats computation and rendering correctness**
    - **Validates: Requirements 10.2, 10.3, 10.4, 10.5**
    - For any non-negative `total_moves` and non-negative `total_seconds`, the constructed `SolveStats` satisfies the four sub-conditions and both the rendered completion frame and the printed CLI output contain the textual representations of those values (or "no moves required" when `total_moves == 0`).

  - [ ] 11.11 Property test for Solver/Main resilience to Kociemba exceptions
    - **Property 21: Solver/Main resilience to Kociemba exceptions**
    - **Validates: Requirement 13.4**
    - Patch `kociemba.solve` to raise each of `ValueError`, `RuntimeError`, and a custom subclass. Assert `Application.run` catches the exception, logs a message containing the original exception type name, and presents the user a re-scan option without raising.

- [ ] 12. Checkpoint - end-to-end orchestrator
  - Ensure all tests pass, ask the user if questions arise.

- [ ] 13. Author `README.md` and document the entry point
  - [ ] 13.1 Write the README sections required by the spec
    - Add: project overview, supported Python versions and operating systems, installation steps (`python -m venv`, `pip install -r requirements.txt`), the exact terminal command to start the application (`python main.py`), and any optional flags (`--log-file`).
    - Include a "Sample terminal session" section with a verbatim transcript showing: camera enumeration listing, the user typing a camera index, scanning prompts for each face (`Show U face... captured U face`), the printed `Move_List`, and the printed solve statistics.
    - _Requirements: 14.1, 14.2, 14.3, 14.4_

  - [ ] 13.2 Verify each module file has a top-of-file docstring
    - Confirm every primary module (`camera_manager.py`, `cube_detector.py`, `color_classifier.py`, `cube_state.py`, `solver.py`, `animation_engine.py`, `ui.py`, `main.py`) opens with a docstring summarizing its responsibility and listing its public class.
    - Confirm each primary class has a class-level docstring.
    - _Requirements: 11.2, 14.5_

- [ ] 14. Final checkpoint - end-to-end smoke + tests pass
  - Run `pytest` (unit + property tests) and confirm all non-optional tests pass.
  - Run `python main.py` against a real or virtual camera once to confirm the full Startup → Scanning → Solving → Guiding → Completion path executes without uncaught exceptions.
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for a faster MVP. They cover unit and property-based tests.
- Each task references specific sub-requirements (e.g., `5.4`, `7.3`) for traceability. References to user-story headings alone are intentionally avoided.
- Property tests are placed close to the module they exercise so failures are caught at the earliest moment.
- Each of the 21 correctness properties from the design has exactly one dedicated sub-task, annotated with its property number and the requirements clause(s) it validates.
- Checkpoints provide natural pauses for the user to review before moving on to the next layer.
- Property 3 (full-stack solver) and Property 14 (synthetic rotated detection) need `deadline=None` in their Hypothesis settings; all other properties can use the default 200 ms deadline.

## Workflow Completion

This workflow has produced the three planning artifacts for the rubik-cube-solver feature: `requirements.md`, `design.md`, and `tasks.md`. The spec workflow is complete.

You can now begin executing tasks by:
- Opening `.kiro/specs/rubik-cube-solver/tasks.md`
- Clicking "Start task" next to any top-level or sub-task item
