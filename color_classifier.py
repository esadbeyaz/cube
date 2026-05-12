"""HSV-based color classification for cube facelets.

This module classifies a BGR image patch sampled from a single facelet into
one of the six standard cube colors (white, yellow, red, orange, green, blue)
using HSV thresholding. It is designed to be tolerant of moderate ambient
light variation (200-1500 lux) and reports a confidence score per facelet so
uncertain cells can be flagged for re-scan.

Public classes:
    ColorClassifier: Classifies a BGR patch into a cube color via HSV
        thresholding.

Public dataclasses:
    ClassificationResult: Container for the classified color, confidence, and
        an ``is_uncertain`` flag.
"""
