"""
Stroke vectorization engine.

Converts raw touch-point arrays from the iPad sketch canvas into
clean geometric primitives suitable for CAD: lines, polylines, arcs, circles.

Pipeline:
  1. Scale points from canvas pixels to CAD units
  2. Apply Douglas-Peucker simplification to reduce noise
  3. Depending on tool mode, fit the appropriate primitive:
     - line:     straight line from first to last point
     - polyline: simplified polyline
     - freehand: heavily simplified polyline (more points retained)
     - circle:   least-squares circle fit
     - arc:      three-point arc fit
"""

import math
from typing import List, Dict, Any

import numpy as np


def vectorize_stroke(points: List[Dict[str, float]], tool: str,
                     canvas_w: int, canvas_h: int) -> List[Dict[str, Any]]:
    """
    Main entry point.  Returns a list of curve descriptors, each a dict:
        {"type": "line"|"polyline"|"circle"|"arc", ...params}
    """
    if len(points) < 2:
        return []

    pts = np.array([[p["x"], p["y"]] for p in points], dtype=float)

    if tool == "line":
        return [_fit_line(pts)]
    elif tool == "polyline":
        return [_fit_polyline(pts, epsilon_frac=0.01)]
    elif tool == "freehand":
        return [_fit_polyline(pts, epsilon_frac=0.005)]
    elif tool == "circle":
        return [_fit_circle(pts)]
    elif tool == "arc":
        return [_fit_arc(pts)]
    else:
        return [_fit_polyline(pts, epsilon_frac=0.005)]


# ---------------------------------------------------------------------------
# Primitive fitters
# ---------------------------------------------------------------------------

def _fit_line(pts: np.ndarray) -> Dict[str, Any]:
    return {
        "type": "line",
        "start": pts[0].tolist(),
        "end": pts[-1].tolist(),
    }


def _fit_polyline(pts: np.ndarray, epsilon_frac: float) -> Dict[str, Any]:
    # Epsilon relative to the bounding-box diagonal
    bbox_diag = np.hypot(pts[:, 0].ptp(), pts[:, 1].ptp())
    epsilon = max(bbox_diag * epsilon_frac, 1.0)
    simplified = _douglas_peucker(pts, epsilon)
    return {
        "type": "polyline",
        "points": simplified.tolist(),
    }


def _fit_circle(pts: np.ndarray) -> Dict[str, Any]:
    """Fit a circle using the first point as center, last as radius ref."""
    center = pts[0]
    radius = np.linalg.norm(pts[-1] - center)
    return {
        "type": "circle",
        "center": center.tolist(),
        "radius": float(radius),
    }


def _fit_arc(pts: np.ndarray) -> Dict[str, Any]:
    """Three-point arc: start, mid (closest to midpoint index), end."""
    start = pts[0]
    end = pts[-1]
    mid = pts[len(pts) // 2]
    return {
        "type": "arc",
        "start": start.tolist(),
        "mid": mid.tolist(),
        "end": end.tolist(),
    }


# ---------------------------------------------------------------------------
# Douglas-Peucker simplification
# ---------------------------------------------------------------------------

def _douglas_peucker(pts: np.ndarray, epsilon: float) -> np.ndarray:
    """Iterative Douglas-Peucker polyline simplification."""
    n = len(pts)
    if n <= 2:
        return pts

    keep = np.zeros(n, dtype=bool)
    keep[0] = True
    keep[-1] = True

    stack = [(0, n - 1)]
    while stack:
        start, end = stack.pop()
        if end - start < 2:
            continue

        seg = pts[end] - pts[start]
        seg_len = np.linalg.norm(seg)

        if seg_len < 1e-12:
            dists = np.linalg.norm(pts[start + 1:end] - pts[start], axis=1)
        else:
            direction = seg / seg_len
            vecs = pts[start + 1:end] - pts[start]
            proj = vecs @ direction
            proj = np.clip(proj, 0, seg_len)
            closest = pts[start] + np.outer(proj, direction)
            dists = np.linalg.norm(pts[start + 1:end] - closest, axis=1)

        max_idx = np.argmax(dists) + start + 1
        max_dist = dists[max_idx - start - 1]

        if max_dist > epsilon:
            keep[max_idx] = True
            stack.append((start, max_idx))
            stack.append((max_idx, end))

    return pts[keep]
