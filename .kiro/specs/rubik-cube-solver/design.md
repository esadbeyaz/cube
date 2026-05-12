# Design Document

## Overview

The Rubik Cube Solver is a Python-based, end-to-end desktop application that scans a physical 3x3 Rubik's cube through a webcam, classifies its facelet colors using HSV-space heuristics, computes an optimal solution via the Kociemba two-phase algorithm, and guides the user through the solution with animated visual feedback while validating each move in real time. The application is launched from the terminal, lets the user pick a camera, walks them through scanning the six faces, and then transitions into a guided solving phase that ends on a "Cube Solved Successfully" results screen.

The design follows a strictly modular, object-oriented architecture: each concern (camera I/O, cube detection, color classification, state representation, solving, animation, UI, orchestration) is implemented as a single primary class in its own Python file. `main.py` is the only module that wires the others together. This separation allows each component to be unit-tested in isolation and lets us replace, for example, the 2D animation backend with a 3D PyGame/OpenGL renderer without touching the detection pipeline.

The system targets ≥ 15 FPS for camera processing, ≥ 30 FPS for move animation, and a sub-10s solver budget. It is designed to be tolerant of moderate misalignment (±15° rotation), variable ambient light (200–1500 lux), and user mistakes (re-scan and wrong-move warnings).

### Research Findings

Key research findings that informed this design:

- **Kociemba two-phase algorithm**: The `kociemba` PyPI package exposes a single function `kociemba.solve(cube_string)` that takes a 54-character facelet string in `URFDLB` order (U1..U9 R1..R9 F1..F9 D1..D9 L1..L9 B1..B9, scanning each face left-to-right, top-to-bottom, with U-face oriented "up" relative to F-face) and returns a whitespace-separated move sequence using the standard Singmaster notation (U, U', U2, R, R', R2, F, F', F2, D, D', D2, L, L', L2, B, B', B2). Invalid states raise a `ValueError`. ([kociemba on PyPI](https://pypi.org/project/kociemba/))
- **OpenCV color spaces**: Hue/Saturation/Value (HSV) is significantly more robust to brightness variation than BGR for color classification because hue isolates dominant wavelength while value absorbs lighting changes. OpenCV's `cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)` produces H ∈ [0, 179], S ∈ [0, 255], V ∈ [0, 255]. Red wraps the hue boundary (≈ 0..10 and ≈ 170..179), so its threshold must be expressed as a union of two ranges. ([OpenCV color conversions](https://docs.opencv.org/4.x/de/d25/imgproc_color_conversions.html))
- **Cube face detection**: A reliable approach is to detect the cube's bounding contour using adaptive thresholding plus morphological operations, then either (a) divide the bounding region into a 3x3 grid, or (b) detect 9 quadrilateral facelet contours and cluster them by row/column. Approach (a) is simpler and faster; approach (b) is more robust to occlusion but more complex. We adopt (a) with a small inner sample window per cell to mitigate edge artifacts and bevels.
- **Rotation tolerance**: Within ±15°, the perspective distortion of a single cube face is small enough that a rotated bounding rectangle (`cv2.minAreaRect`) followed by an affine warp (`cv2.warpAffine`) yields an axis-aligned 3x3 sampling region without significant color contamination across cells.
- **Animation backend**: PyGame is sufficient for both 2D HUD overlays and an optional 3D cube using `pygame.locals` + `OpenGL.GL`. For the 2D path we render directly onto OpenCV frames using `cv2.arrowedLine`, `cv2.rectangle`, and `cv2.putText`, keeping the camera and animation in the same loop. For the 3D path we use a separate PyGame window driven from the same `Animation_Engine` controller.
- **Move validation via re-detection**: After each presented move, we re-run the detection pipeline on each new frame and compare the freshly classified state to the expected post-move state computed by applying the move to the previous known state. The expected state is computed in pure Python using a permutation table per face turn — no library dependency.

## Architecture

### High-Level Architecture

The system is organized as a layered pipeline with a single orchestrator. Data flows from the camera through detection and classification into a cube state, which is then handed to the solver. The solver's output drives the animation engine and the move-validation loop, which feeds back into the camera/detection layer.

```mermaid
flowchart TB
    CLI[CLI / main.py]
    CAM[Camera_Manager]
    DET[Cube_Detector]
    CLS[Color_Classifier]
    STATE[Cube_State]
    SOLVE[Solver]
    ANIM[Animation_Engine]
    UI[UI]

    CLI --> CAM
    CAM -- frame --> DET
    DET -- 9 samples --> CLS
    CLS -- 9 colors + confidences --> STATE
    STATE -- 54-char string --> SOLVE
    SOLVE -- Move_List --> ANIM
    ANIM -- frame overlay --> UI
    UI -- live feed + HUD --> CLI
    DET -. detected state .-> CLI
    CLI -. compare to expected .-> STATE
```

### Runtime Phases

The orchestrator (`main.py`) drives a finite state machine across four phases:

```mermaid
stateDiagram-v2
    [*] --> Startup
    Startup --> Scanning : camera selected
    Scanning --> Solving : 6 faces captured + valid
    Scanning --> Scanning : re-scan requested
    Solving --> Guiding : Move_List computed
    Solving --> Scanning : invalid state / Kociemba error
    Guiding --> Guiding : move verified, advance
    Guiding --> Completion : last move verified
    Completion --> [*]
```

- **Startup**: enumerate cameras, prompt user, open camera, allocate UI.
- **Scanning**: iterate over the six faces (U, R, F, D, L, B in that order), detect grid, classify colors, confirm or re-scan, persist into `Cube_State`.
- **Solving**: build the Cube_State_String, validate it, call Kociemba, print the move list.
- **Guiding**: for each move, animate it, observe the live feed, validate the user's physical rotation, advance.
- **Completion**: render the success screen and statistics.

### Module Layout

```
rubik-cube-solver/
├── main.py
├── camera_manager.py
├── cube_detector.py
├── color_classifier.py
├── cube_state.py
├── solver.py
├── animation_engine.py
├── ui.py
├── requirements.txt
└── README.md
```

Each file contains exactly one primary class with a public interface and a top-of-file docstring describing its responsibility (Requirement 11.1, 11.2, 14.5).

### Threading and Performance Model

The application runs a single main thread driving an OpenCV/PyGame event loop. To meet the ≥ 15 FPS frame target (Requirement 12.1), the loop is structured as:

1. `Camera_Manager.read()` — non-blocking grab of the latest frame.
2. `Cube_Detector.detect(frame)` — fast contour-based detection (target < 20 ms per frame).
3. `Color_Classifier.classify(samples)` — vectorized HSV thresholding (target < 50 ms per face, Requirement 12.2; per-frame sampling is opportunistic, not required every frame).
4. `Animation_Engine.render(frame, ...)` — overlay HUD/animation onto the frame (target < 10 ms per frame).
5. `UI.show(frame)` — `cv2.imshow` plus `cv2.waitKey(1)`.

Heavy work (Kociemba solve) runs synchronously in the Solving phase only and is bounded by a 10 s timeout (Requirement 12.3, 6.5). Re-classification during the Guiding phase is throttled to every Nth frame (configurable, default every 3 frames) so that animation can sustain ≥ 30 FPS (Requirement 12.4).

## Components and Interfaces

Each component is a single Python class. The signatures below describe the public contract; implementation details (helpers, private methods) are intentionally elided.

### Camera_Manager (`camera_manager.py`)

Wraps OpenCV `VideoCapture` and handles enumeration, selection, and frame acquisition.

```python
class CameraManager:
    """Enumerates and manages a single OpenCV VideoCapture device."""

    @staticmethod
    def list_cameras(max_index: int = 8) -> list[int]:
        """Probe indices 0..max_index-1; return indices that opened successfully."""

    def __init__(self, index: int) -> None:
        """Open the camera at the given index. Raises CameraError on failure."""

    def read(self) -> np.ndarray:
        """Return the latest BGR frame. Raises CameraDisconnectedError on failure."""

    def release(self) -> None:
        """Release the underlying capture device."""

    @property
    def fps(self) -> float:
        """Measured frames-per-second over the last 1-second window."""
```

Errors: `CameraError` (open failure), `CameraDisconnectedError` (mid-stream failure, Requirement 13.1).

### Cube_Detector (`cube_detector.py`)

Locates the cube face in a frame, aligns it, and returns 9 BGR samples plus the grid overlay coordinates.

```python
class CubeDetector:
    """Detects the cube face and samples 3x3 facelet centers."""

    def __init__(self, sample_ratio: float = 0.4, rotation_tolerance_deg: float = 15.0) -> None: ...

    def detect(self, frame: np.ndarray) -> DetectionResult | None:
        """
        Return a DetectionResult with 9 BGR samples and grid corners,
        or None if no 3x3 grid was found in this frame.
        """

    def detected_state_for_face(
        self, frame: np.ndarray, classifier: 'ColorClassifier'
    ) -> list[Color] | None:
        """Convenience: detect + classify in one call. Used by move validation."""
```

`DetectionResult` is a small dataclass:

```python
@dataclass
class DetectionResult:
    samples: list[np.ndarray]      # 9 BGR patches in row-major order
    grid_corners: np.ndarray       # 4x2 ndarray, axis-aligned post-warp
    rotation_deg: float            # detected rotation that was corrected
```

### Color_Classifier (`color_classifier.py`)

Maps a BGR sample patch to one of the six cube colors with a confidence score.

```python
class ColorClassifier:
    """Classifies a BGR patch into a cube color via HSV thresholding."""

    HSV_RANGES: dict[Color, list[tuple[np.ndarray, np.ndarray]]]  # class constant

    def __init__(self, confidence_threshold: float = 0.6) -> None: ...

    def classify(self, patch: np.ndarray) -> ClassificationResult:
        """Classify a single BGR patch."""

    def classify_face(self, patches: list[np.ndarray]) -> list[ClassificationResult]:
        """Classify 9 patches; vectorized for the 50 ms/face budget."""
```

```python
@dataclass
class ClassificationResult:
    color: Color           # Color enum
    confidence: float      # 0.0 .. 1.0
    is_uncertain: bool     # confidence < threshold
```

`Color` is `Enum`: `WHITE, YELLOW, RED, ORANGE, GREEN, BLUE`.

### Cube_State (`cube_state.py`)

Holds the 54 facelets, validates them, and serializes to/from the Kociemba string.

```python
class CubeState:
    """Internal representation of a Rubik's cube state."""

    FACE_ORDER: tuple[Face, ...] = (Face.U, Face.R, Face.F, Face.D, Face.L, Face.B)

    def __init__(self) -> None: ...

    def set_face(self, face: Face, colors: list[Color]) -> None:
        """Store 9 colors (row-major) for the given face."""

    def get_face(self, face: Face) -> list[Color] | None: ...

    def is_complete(self) -> bool: ...

    def to_kociemba_string(self) -> str:
        """Return a 54-char string in U/R/F/D/L/B notation, ordered URFDLB."""

    @classmethod
    def from_kociemba_string(cls, s: str) -> 'CubeState':
        """Parse a 54-char Kociemba string back into a CubeState."""

    def validate(self) -> ValidationResult:
        """Check color counts, center colors, and Kociemba parsability."""

    def apply_move(self, move: Move) -> 'CubeState':
        """Return a NEW CubeState that results from applying `move`."""
```

`Face` enum: `U, R, F, D, L, B`. `ValidationResult` carries `is_valid: bool`, `errors: list[str]`, and `suggested_rescans: list[Face]` (Requirement 5.4).

### Solver (`solver.py`)

Wraps the Kociemba library and exposes `Move_List` serialization.

```python
class Solver:
    """Computes a Move_List from a CubeState_String using kociemba."""

    def __init__(self, timeout_seconds: float = 10.0) -> None: ...

    def solve(self, state: CubeState) -> list[Move]:
        """Compute the move list. Raises SolverTimeoutError or SolverInvalidStateError."""

    @staticmethod
    def serialize_moves(moves: list[Move]) -> str:
        """Return a whitespace-separated move string, e.g., 'R U R\\' U\\''."""

    @staticmethod
    def parse_moves(s: str) -> list[Move]:
        """Parse a whitespace-separated move string into a list of Move."""
```

`Move` is a small frozen dataclass: `face: Face`, `modifier: Modifier ∈ {NONE, PRIME, DOUBLE}`, with `__str__` producing standard Singmaster notation.

### Animation_Engine (`animation_engine.py`)

Renders move animations and HUD overlays. Backend is pluggable: the default 2D backend draws onto OpenCV frames; the optional 3D backend opens a PyGame/OpenGL window.

```python
class AnimationEngine:
    """Renders move arrows, overlays, and (optionally) a 3D cube."""

    def __init__(self, backend: Backend = Backend.CV2_OVERLAY) -> None: ...

    def render_move(
        self,
        frame: np.ndarray,
        move: Move,
        progress: float,        # 0.0 -> 1.0 across the transition
    ) -> np.ndarray:
        """Return the frame with the move arrow + label drawn on it."""

    def render_transition(self, frame: np.ndarray, from_move: Move, to_move: Move,
                         elapsed_ms: float) -> np.ndarray:
        """Render a 200..600 ms transition between consecutive moves."""

    def label_for_move(self, move: Move) -> str:
        """e.g., 'Rotate R face clockwise', 'Rotate U face 180°'."""
```

### UI (`ui.py`)

Owns all user-visible chrome: window management, HUD strings, prompts, results screen, and CLI text.

```python
class UI:
    """Renders HUD, prompts, and result screens; reads keyboard input."""

    def __init__(self, window_name: str = "Rubik Cube Solver") -> None: ...

    def show_frame(self, frame: np.ndarray) -> None: ...

    def render_scanning_hud(self, frame: np.ndarray, expected_face: Face,
                           detection: DetectionResult | None,
                           classifications: list[ClassificationResult] | None) -> np.ndarray: ...

    def prompt_confirm_or_rescan(self) -> Literal['confirm', 'rescan']: ...

    def render_guiding_hud(self, frame: np.ndarray, move: Move, index: int, total: int,
                          warning: str | None) -> np.ndarray: ...

    def render_completion(self, stats: SolveStats) -> np.ndarray: ...

    def print_camera_menu(self, indices: list[int]) -> int:
        """CLI prompt; re-prompts on invalid input (Requirement 1.2, 1.4)."""

    def print_move_list(self, moves: list[Move]) -> None: ...

    def print_stats(self, stats: SolveStats) -> None: ...
```

### Main (`main.py`)

The orchestrator. Implements the FSM shown in Architecture and is the only place where modules are wired together (Requirement 11.3).

```python
class Application:
    def __init__(self) -> None: ...
    def run(self) -> int:
        """Returns the process exit code."""
```

`Application.run()` performs: camera enumeration → camera selection → scanning loop → state validation → solver → guiding loop → completion screen → cleanup.

## Data Models

### Color

```python
class Color(Enum):
    WHITE  = 'U'   # Up center
    YELLOW = 'D'   # Down center
    RED    = 'R'   # Right center
    ORANGE = 'L'   # Left center
    GREEN  = 'F'   # Front center
    BLUE   = 'B'   # Back center
```

The enum values are deliberately the Kociemba face letters, which makes serialization a one-line `''.join(c.value for c in facelets)`.

### Face

```python
class Face(Enum):
    U = 'U'
    R = 'R'
    F = 'F'
    D = 'D'
    L = 'L'
    B = 'B'
```

### Modifier and Move

```python
class Modifier(Enum):
    NONE   = ''
    PRIME  = "'"
    DOUBLE = '2'

@dataclass(frozen=True)
class Move:
    face: Face
    modifier: Modifier

    def __str__(self) -> str:
        return f"{self.face.value}{self.modifier.value}"
```

### Cube_State (internal layout)

Internally, `CubeState` stores facelets as a `dict[Face, list[Color]]` where each list has length 9 in row-major order (top-left = index 0, top-middle = 1, …, bottom-right = 8). Center facelet is always index 4.

The Kociemba-compatible serialization concatenates faces in `URFDLB` order:

```
indices 0..8   : U face, row-major
indices 9..17  : R face
indices 18..26 : F face
indices 27..35 : D face
indices 36..44 : L face
indices 45..53 : B face
```

### DetectionResult

See Components section. `samples` are small BGR patches (e.g., 20×20 px) cut from the central region of each grid cell (Requirement 3.5).

### ClassificationResult

See Components section. `is_uncertain` is `True` when `confidence < 0.6` (Requirement 4.4).

### ValidationResult

```python
@dataclass
class ValidationResult:
    is_valid: bool
    errors: list[str]
    suggested_rescans: list[Face]
```

### SolveStats

```python
@dataclass
class SolveStats:
    total_moves: int
    total_seconds: float
    average_seconds_per_move: float | None  # None when total_moves == 0
```

`average_seconds_per_move` is `total_seconds / total_moves` when `total_moves > 0`, else `None` (Requirement 10.5, 10.6).

### Move Application Permutations

Each face turn is encoded as a fixed permutation over the 54 facelet indices. A Clockwise_Turn `X` is the base permutation; `X'` is its inverse; `X2` is `X` applied twice. These permutations live as constants in `cube_state.py` and are used by `apply_move` to compute expected post-move states for move validation (Requirement 9.2).

### HSV Threshold Table

A class-level constant in `ColorClassifier`:

```python
HSV_RANGES = {
    Color.WHITE:  [(np.array([  0,   0, 160]), np.array([179,  60, 255]))],
    Color.YELLOW: [(np.array([ 20, 100, 100]), np.array([ 35, 255, 255]))],
    Color.RED:    [(np.array([  0, 120,  80]), np.array([ 10, 255, 255])),
                   (np.array([170, 120,  80]), np.array([179, 255, 255]))],
    Color.ORANGE: [(np.array([ 11, 120,  80]), np.array([ 19, 255, 255]))],
    Color.GREEN:  [(np.array([ 36,  80,  60]), np.array([ 85, 255, 255]))],
    Color.BLUE:   [(np.array([ 86, 100,  60]), np.array([130, 255, 255]))],
}
```

Confidence is computed as `matched_pixels / total_pixels` within the chosen band; the winning color is the one with the highest match ratio (Requirement 4.4).



## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

Property-based testing is appropriate for this feature because the core domain (cube state, serialization, solver, move semantics, classifier, detector geometry) is rich in pure-function logic with universal "for all inputs" properties (round-trips, invariants, idempotence, equivalence under transformation). Camera I/O, Kociemba runtime performance, and physical FPS targets are excluded from PBT and tested via integration/smoke tests instead.

The properties below were derived from the prework analysis. After consolidation, redundant per-criterion properties were merged into the comprehensive properties below.

### Property 1: CubeState serialization round-trip

*For any* valid `CubeState` (a state in which each face has 9 colors, color counts across the cube total exactly 9 of each, and centers match the face letters), `CubeState.from_kociemba_string(state.to_kociemba_string())` shall produce a `CubeState` equivalent to the original, and the serialized string shall always have length 54 and use only characters in `{U, R, F, D, L, B}`.

**Validates: Requirements 2.6, 7.1, 7.2, 7.3**

### Property 2: Move list serialization round-trip

*For any* finite list of legal `Move` values (face ∈ {U, R, F, D, L, B}, modifier ∈ {NONE, PRIME, DOUBLE}), `Solver.parse_moves(Solver.serialize_moves(moves))` shall produce a list equal to the original.

**Validates: Requirements 7.4, 7.5, 7.6**

### Property 3: Solver returns legal moves that solve any valid scramble

*For any* solvable cube state produced by applying a finite, randomly-generated sequence of legal moves to the solved cube, `Solver.solve(state)` shall return a `Move_List` such that (a) every `Move` in the list has its `face` in {U, R, F, D, L, B} and `modifier` in {NONE, PRIME, DOUBLE}, and (b) applying the returned moves in order to `state` yields the solved cube.

**Validates: Requirements 6.1, 6.2**

### Property 4: CubeState validity matches the structural invariants

*For any* `CubeState` candidate, `state.validate().is_valid` shall be `True` if and only if every face has exactly 9 colors, the multiset of all 54 facelet colors contains each of the six colors exactly 9 times, and each face's center facelet (index 4) matches the face's canonical color (U=white, R=red, F=green, D=yellow, L=orange, B=blue). When `is_valid` is `False`, `validate().suggested_rescans` shall be non-empty.

**Validates: Requirements 4.6, 5.4, 13.2**

### Property 5: Detected post-move state advances the solver loop

*For any* `CubeState` `s` and any legal `Move` `m`, when the orchestrator is waiting on `m` and the detector returns a state equal to `s.apply_move(m)`, the orchestrator shall advance to the next move and shall not raise a "wrong rotation" warning.

**Validates: Requirement 9.2**

### Property 6: Wrong-move warning names the expected move

*For any* `CubeState` `s`, expected legal `Move` `m_expected`, and any other legal `Move` `m_wrong ≠ m_expected`, when the orchestrator is waiting on `m_expected` and the detector returns a state equal to `s.apply_move(m_wrong)`, the rendered UI shall contain a "wrong rotation" warning whose text references `str(m_expected)` and shall not advance the move index.

**Validates: Requirement 9.3**

### Property 7: Per-face set/get round-trip

*For any* `Face` `f` and any list of 9 `Color` values `colors`, after calling `state.set_face(f, colors)`, `state.get_face(f)` shall return a list equal to `colors`.

**Validates: Requirement 5.3**

### Property 8: Re-scan discards stored colors

*For any* `Face` `f` and any list of 9 `Color` values previously stored via `set_face(f, ...)`, invoking the re-scan operation for `f` shall leave `state.get_face(f)` either `None` or otherwise unset, while leaving every other face unchanged.

**Validates: Requirement 5.2**

### Property 9: Completeness iff all six faces are set

*For any* subset `S ⊆ {U, R, F, D, L, B}`, after calling `set_face` exactly for the faces in `S` (with valid 9-color lists), `state.is_complete()` shall return `True` if and only if `S = {U, R, F, D, L, B}`.

**Validates: Requirement 2.5**

### Property 10: CLI rejects all invalid camera indices

*For any* finite sequence of user inputs in which every prefix contains at least one entry that is not a valid camera index (non-integer, negative, or out of the enumerated range), followed by a final valid index `i`, the CLI shall (a) re-prompt for each invalid entry, (b) never invoke `CameraManager(index=...)` for any invalid entry, and (c) invoke `CameraManager(index=i)` exactly once for the final valid entry.

**Validates: Requirement 1.4**

### Property 11: Color classification is invariant under brightness variation

*For any* `Color c` and any HSV value `(H, S, V)` lying within the calibrated band for `c` (with `V` ranging across the spec'd 200–1500 lux proxy `V ∈ [80, 240]`), a synthetically-generated solid BGR patch derived from `(H, S, V)` shall be classified as `c` by `ColorClassifier.classify` with `is_uncertain == False`.

**Validates: Requirement 4.3**

### Property 12: Classification totality and range

*For any* BGR patch (any 3-channel uint8 ndarray of any size ≥ 1×1), `ColorClassifier.classify(patch).color` shall be exactly one of the six values of the `Color` enum.

**Validates: Requirement 4.2**

### Property 13: Uncertainty iff confidence below threshold

*For any* BGR patch and any configured `confidence_threshold τ ∈ [0, 1]`, the `ClassificationResult` returned by `ColorClassifier(confidence_threshold=τ).classify(patch)` shall satisfy `is_uncertain == (confidence < τ)`.

**Validates: Requirement 4.4**

### Property 14: Detector tolerance to ±15° rotation

*For any* synthetic cube-face image `I` (a 3×3 grid of solid-color cells with known facelet colors) and any rotation angle `θ ∈ [-15°, +15°]`, when the rotated image `R_θ(I)` is passed to `CubeDetector.detect`, the resulting 9 sampled colors (after running them through `ColorClassifier`) shall equal the 9 ground-truth colors of `I` in row-major order.

**Validates: Requirement 3.2**

### Property 15: Samples lie within the central region of each cell

*For any* `DetectionResult` produced by `CubeDetector.detect` (with configured `sample_ratio r ∈ (0, 1]`), each of the 9 sample patches shall be fully contained within the inner `r × r` square centered on its corresponding grid cell.

**Validates: Requirement 3.5**

### Property 16: Animation indicator and label match the move

*For any* `Move m` (face × modifier in the 18-move set), the frame returned by `AnimationEngine.render_move(frame, m, progress)` shall contain (a) a visual indicator on the face `m.face` whose direction is clockwise when `m.modifier == NONE`, counter-clockwise when `m.modifier == PRIME`, and a 180° / double-arrow when `m.modifier == DOUBLE`, and (b) the textual label `AnimationEngine.label_for_move(m)` rendered onto the frame. This shall hold for both the 2D and the 3D backends.

**Validates: Requirements 8.1, 8.2, 8.3, 8.4, 8.5, 8.7**

### Property 17: Uncertain facelets are highlighted with re-scan prompt

*For any* face capture in which at least one of the 9 `ClassificationResult` values has `is_uncertain == True`, the rendered scanning HUD shall (a) draw a highlight at the grid position of every uncertain facelet and (b) include a re-scan prompt in its rendered text.

**Validates: Requirement 4.5**

### Property 18: Progress indicator shows current and total

*For any* pair `(index, total)` with `0 ≤ index < total`, the rendered guiding HUD shall contain both `str(index + 1)` (or `str(index)` consistently) and `str(total)` as visible text, indicating the user's position in the move list.

**Validates: Requirement 9.4**

### Property 19: SolveStats computation and rendering correctness

*For any* non-negative integer `total_moves` and non-negative float `total_seconds`, the `SolveStats` value built by the orchestrator shall satisfy: (a) `stats.total_moves == total_moves`; (b) `stats.total_seconds == total_seconds`; (c) `stats.average_seconds_per_move == total_seconds / total_moves` when `total_moves > 0`, otherwise `stats.average_seconds_per_move is None`; and (d) the rendered completion screen and the printed CLI output both contain the textual representations of `total_moves`, `total_seconds`, and (when defined) `average_seconds_per_move`.

**Validates: Requirements 10.2, 10.3, 10.4, 10.5**

### Property 20: HUD shows expected and recorded face names

*For any* `Face f ∈ {U, R, F, D, L, B}`, (a) when `f` is the currently expected face, the rendered scanning HUD contains `f.value` as visible text; and (b) immediately after `f` has been recorded, the confirmation message rendered by the HUD contains `f.value`.

**Validates: Requirements 2.2, 2.4**

### Property 21: Solver/Main resilience to Kociemba exceptions

*For any* exception raised by the underlying Kociemba call (e.g., `ValueError`, `RuntimeError`, custom subclass), `Application.run` shall catch the exception, log a descriptive message containing the original exception type, and present the user a re-scan option rather than terminating with an uncaught exception.

**Validates: Requirement 13.4**

## Error Handling

The system distinguishes recoverable errors (offer the user a path forward) from fatal errors (clean shutdown with non-zero exit code). All errors are surfaced to the user via the UI and, where appropriate, the CLI.

### Error Taxonomy

| Error                              | Source                | Recoverability | User-facing behavior                                           |
| ---------------------------------- | --------------------- | -------------- | -------------------------------------------------------------- |
| `CameraError` (open failed)        | `CameraManager.__init__` | Recoverable    | CLI re-prompts for a different camera index (Req 1.4).         |
| No cameras detected                | `CameraManager.list_cameras` | Fatal     | CLI prints message, exits with non-zero status (Req 1.5).      |
| `CameraDisconnectedError`          | `CameraManager.read`  | Recoverable    | UI shows recovery prompt; user can retry (Req 13.1).           |
| Detection failure (no grid)        | `CubeDetector.detect` | Per-frame      | UI shows "align cube" guidance; do not record face (Req 3.3).  |
| Uncertain facelets                 | `ColorClassifier`     | Recoverable    | UI highlights cells, prompts re-scan (Req 4.5).                |
| Invalid Cube_State_String          | `CubeState.validate`  | Recoverable    | UI shows error + offers re-scan of suggested faces (Req 5.4).  |
| `SolverInvalidStateError`          | `Solver.solve`        | Recoverable    | UI shows "solution not found", offers re-scan (Req 6.5, 13.4). |
| `SolverTimeoutError`               | `Solver.solve`        | Recoverable    | Same as above (Req 6.5).                                       |
| Wrong move detected                | move-validation loop  | Recoverable    | UI displays "wrong rotation" warning naming expected move (Req 9.3). |
| `KeyboardInterrupt` (Ctrl+C)       | OS signal             | Fatal          | `Application.run` releases camera, exits non-zero (Req 13.3).  |

### Error Propagation

Component-level errors are raised as exceptions defined in each module (`CameraError`, `CameraDisconnectedError`, `SolverError`, `SolverTimeoutError`, `SolverInvalidStateError`). The orchestrator (`Application.run`) is the single boundary that decides between recovery (return to a previous FSM state) and termination (release resources, exit non-zero). The orchestrator wraps the main loop in a `try/except (KeyboardInterrupt, SystemExit)` to guarantee `CameraManager.release()` runs.

### Logging

Each module uses Python's `logging` library at the module level (`logging.getLogger(__name__)`) so users can opt into verbose logs. By default, the CLI prints only user-facing messages; the log file (when enabled via `--log-file`) contains stack traces and timing data for debugging.

## Testing Strategy

### Dual Approach

- **Unit tests**: concrete examples, edge cases, and integration with mocked dependencies. Used for CLI prompts, frame rendering snapshots, error-path examples (Ctrl+C, no cameras, already-solved cube), and integration with the real `cv2` / `kociemba` libraries via small fixtures.
- **Property-based tests**: each property listed in the Correctness Properties section is implemented as exactly one PBT test. PBT is appropriate for this codebase because most logic (state, serialization, classifier, detector geometry, solver) is pure or easily mockable.

### Property-based testing library

We use **Hypothesis** for Python. Each property test runs ≥ 100 examples (`max_examples=100` minimum, raised to 200 for fast properties). Each test is tagged with a leading comment in the format:

```
# Feature: rubik-cube-solver, Property {N}: {property_text}
```

We do **not** implement property-based testing from scratch; Hypothesis provides shrinking, statistics, and the strategy combinators we need.

### Strategies (generators)

- `colors()` — `st.sampled_from(list(Color))`
- `faces()` — `st.sampled_from(list(Face))`
- `modifiers()` — `st.sampled_from(list(Modifier))`
- `moves()` — `st.builds(Move, faces(), modifiers())`
- `move_lists(min_size=0, max_size=30)` — `st.lists(moves(), ...)`
- `solved_cube()` — deterministic factory returning a fresh solved `CubeState`.
- `valid_scrambles(max_depth=20)` — apply a random `move_lists()` to a solved cube, return the resulting `CubeState`. This generator guarantees solvability (Property 3).
- `solid_color_patches(color)` — generate a small BGR patch whose pixels are sampled from the HSV band of `color`, with `V` drawn from `[80, 240]`.
- `random_bgr_patches()` — `st.lists(st.integers(0, 255), min_size=3, max_size=3)` tiled into a small ndarray (Property 12).
- `cube_face_images(angle_range=(-15, 15))` — render a synthetic 3×3 cube face image with random known colors, then rotate by an angle drawn from the configured range (Property 14).

### Test allocation per property

| Property | Module under test                     | Strategy                              | Mocks                                    |
| -------- | -------------------------------------- | ------------------------------------- | ---------------------------------------- |
| P1       | `cube_state`                          | `valid_scrambles()`                   | none                                     |
| P2       | `solver`                              | `move_lists()`                        | none                                     |
| P3       | `solver`                              | `valid_scrambles()`                   | real `kociemba` (in-process)             |
| P4       | `cube_state`                          | mix of valid + perturbed states       | none                                     |
| P5, P6   | `main` (orchestrator)                 | `valid_scrambles()` × `moves()`       | mock `CubeDetector`, `UI`                |
| P7       | `cube_state`                          | `faces()` × 9-tuples of `colors()`    | none                                     |
| P8       | `cube_state`                          | `faces()` × 9-tuples of `colors()`    | none                                     |
| P9       | `cube_state`                          | subsets of `Face`                     | none                                     |
| P10      | `ui`/`main`                           | sequences of strings + indices        | mock `CameraManager`                     |
| P11      | `color_classifier`                    | `solid_color_patches(color)`          | none                                     |
| P12      | `color_classifier`                    | `random_bgr_patches()`                | none                                     |
| P13      | `color_classifier`                    | random patches × thresholds           | none                                     |
| P14      | `cube_detector` + `color_classifier`  | `cube_face_images()`                  | none                                     |
| P15      | `cube_detector`                       | random grid corners                   | none                                     |
| P16      | `animation_engine`                    | `moves()` for both backends           | optional headless OpenGL context         |
| P17      | `ui`                                  | random uncertain mask                 | none                                     |
| P18      | `ui`                                  | `(index, total)` pairs                | none                                     |
| P19      | `ui` + `main`                         | `(total_moves, total_seconds)`        | none                                     |
| P20      | `ui`                                  | `faces()`                             | none                                     |
| P21      | `main`                                | `st.sampled_from([ValueError, ...])`  | mock `kociemba.solve` to raise           |

### Example-based and edge-case tests

In addition to the property tests:

- **3.3**: blank/random frames return `None` and HUD shows "align cube".
- **6.4**: solved cube → empty `Move_List` and "cube already solved" message.
- **9.5**: simulating verification of the last move transitions the FSM to Completion.
- **10.6**: `total_moves == 0` → "no moves required" rendered, no average shown.
- **13.1**: `VideoCapture.read()` returning `False` raises `CameraDisconnectedError`.
- **13.3**: simulated `KeyboardInterrupt` triggers `release()` and non-zero exit.

### Integration tests

- **1.1, 1.2, 1.3, 1.5**: real `OpenCV` against a virtual camera (e.g., `v4l2loopback` on Linux, OBS virtual cam elsewhere) to verify camera enumeration and selection. Skipped if no camera is detected.
- **2.1, 12.1**: FPS benchmark with the virtual camera; assert ≥ 15 FPS measured over a 5-second window.
- **6.5, 12.3**: solve 50 random scrambles end-to-end, assert all complete within 10 seconds.
- **8.6**: timing tests using a mocked clock; assert transitions land in [200, 600] ms.
- **12.2**: classify 100 faces; assert p95 ≤ 50 ms on the target hardware.
- **12.4**: render 5 seconds of animation; assert ≥ 30 FPS measured.

### Smoke / static checks

- **11.1**: each of the 8 module files exists and contains exactly one top-level class with the expected name.
- **11.2, 14.5**: each primary class and each module file has a docstring.
- **11.3**: only `main.py` imports more than one of the seven non-main modules at the top level.
- **11.4**: importing each module in isolation does not raise `ImportError`.
- **11.5**: every line in `requirements.txt` matches `^[A-Za-z0-9_\-]+==[0-9A-Za-z\.\-_+]+$`.
- **14.1, 14.2, 14.3, 14.4**: README contains the required sections (installation, run command, sample session, supported Python/OS).

### Test execution

- Unit + property tests run via `pytest`.
- Hypothesis settings: `max_examples=100`, `deadline=None` for slow properties (P3, P14), `deadline=200ms` for fast properties.
- A `conftest.py` defines shared fixtures: `solved_cube_state`, `mock_camera`, `headless_pygame`.
- CI runs unit, property, and smoke tests on every commit; integration tests run nightly with a virtual camera.
