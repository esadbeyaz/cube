"""Camera management for the Rubik Cube Solver.

This module is responsible for enumerating available video capture devices,
opening a selected camera, delivering BGR frames to the rest of the pipeline,
and reporting disconnection events. It wraps OpenCV's :class:`cv2.VideoCapture`
behind a single primary class so that the rest of the application is decoupled
from the underlying capture API.

Public classes:
    CameraManager: Enumerates and manages a single OpenCV VideoCapture device.

Public exceptions:
    CameraError: Raised when a camera cannot be opened.
    CameraDisconnectedError: Raised when an open camera fails mid-stream.
"""
