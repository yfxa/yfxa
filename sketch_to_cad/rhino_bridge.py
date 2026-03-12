"""
Rhino integration bridge.

Uses rhino3dm to build a .3dm file with layers and geometry.
The file is saved after every stroke, so Rhino can watch and reload it live.

For real-time sync inside Rhino, a companion Grasshopper/Python script
(see rhino_plugin/live_reload.py) watches the file for changes.
"""

import logging
import math
from pathlib import Path
from typing import Any, Dict, List

import rhino3dm

logger = logging.getLogger("sketch_to_cad")


class RhinoBridge:
    """Manages a .3dm file, adding vectorized curves as they arrive."""

    def __init__(self, filepath: str, scale: float = 0.1):
        self.filepath = Path(filepath).resolve()
        self.scale = scale
        self._history: List[rhino3dm.CommonObject] = []

        # Create a fresh model
        self._model = rhino3dm.File3dm()
        self._ensure_layers()
        self.save()
        logger.info("Initialized Rhino file: %s (scale=%.3f)", self.filepath, scale)

    # ---- Layer management ----

    _LAYER_COLORS = {
        "Default": (0, 0, 0),
        "Construction": (128, 128, 128),
        "Annotation": (200, 0, 0),
    }

    def _ensure_layers(self):
        existing = {layer.Name for layer in self._model.Layers}
        for name, (r, g, b) in self._LAYER_COLORS.items():
            if name not in existing:
                layer = rhino3dm.Layer()
                layer.Name = name
                layer.Color = (r, g, b, 255)
                self._model.Layers.Add(layer)

    def _layer_index(self, name: str) -> int:
        for i, layer in enumerate(self._model.Layers):
            if layer.Name == name:
                return i
        return 0

    # ---- Geometry creation ----

    def add_curve(self, curve_data: Dict[str, Any], layer: str = "Default"):
        """Add a vectorized curve descriptor to the model."""
        ctype = curve_data["type"]
        obj = None

        if ctype == "line":
            obj = self._make_line(curve_data)
        elif ctype == "polyline":
            obj = self._make_polyline(curve_data)
        elif ctype == "circle":
            obj = self._make_circle(curve_data)
        elif ctype == "arc":
            obj = self._make_arc(curve_data)

        if obj is not None:
            attr = rhino3dm.ObjectAttributes()
            attr.LayerIndex = self._layer_index(layer)
            self._model.Objects.Add(obj, attr)
            self._history.append(obj)

    def _s(self, pt):
        """Scale a 2D canvas point to a 3D Rhino point (XY plane)."""
        return rhino3dm.Point3d(pt[0] * self.scale, -pt[1] * self.scale, 0)

    def _make_line(self, data):
        start = self._s(data["start"])
        end = self._s(data["end"])
        return rhino3dm.LineCurve(start, end)

    def _make_polyline(self, data):
        points = data["points"]
        if len(points) < 2:
            return None
        pl = rhino3dm.Polyline(len(points))
        for pt in points:
            pl.Add(*self._s(pt))
        return pl.ToPolylineCurve()

    def _make_circle(self, data):
        center = self._s(data["center"])
        radius = data["radius"] * self.scale
        if radius < 1e-6:
            return None
        circle = rhino3dm.Circle(center, radius)
        return rhino3dm.ArcCurve(circle)

    def _make_arc(self, data):
        p1 = self._s(data["start"])
        p2 = self._s(data["mid"])
        p3 = self._s(data["end"])
        arc = rhino3dm.Arc(p1, p2, p3)
        return rhino3dm.ArcCurve(arc)

    # ---- File operations ----

    def save(self):
        self._model.Write(str(self.filepath), 7)

    def undo(self):
        if not self._history:
            return
        self._history.pop()
        self._rebuild_model()
        self.save()

    def clear(self):
        self._history.clear()
        self._rebuild_model()
        self.save()

    def _rebuild_model(self):
        """Rebuild the model from history (after undo/clear)."""
        self._model = rhino3dm.File3dm()
        self._ensure_layers()
        for obj in self._history:
            self._model.Objects.Add(obj)
