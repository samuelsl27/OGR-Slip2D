# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
What the snap engine of ``ogr_ui`` is given to snap to, out of this
program's boundaries (v0.1.656, spec 014).

The engine reads :class:`ogr_ui.canvas.snap_engine.SnapShape`, not the
core's ``Boundary``, and looks at every vertex and every segment it is
given, on every mouse move. Two things keep a move over a model of 20 000
vertices from costing what that costs:

* **The shapes are kept between moves.** Nobody has to say that the model
  changed: a kept boundary is compared with the vertices it has now, and
  ``Vertex`` is immutable, so two equal lists ARE the same geometry, whoever
  edited it (a drag, an undo, an agent, the terminal). Python compares the
  elements of two lists by identity first: an untouched boundary costs next
  to nothing.
* **Only what is near the cursor is given.** Each boundary is kept in
  pieces with the box of each, and a piece further than every tolerance
  cannot win: the engine would have measured it and let it go. The answer is
  the same with it or without it
  (``tests/test_ogr_ui_entry_snap_v1656.py``).

Author: Samuel Sáez López
"""
from __future__ import annotations

from ogr_ui.canvas.snap_engine import SnapSettings, SnapShape

#: Segments in a piece: few enough for its box to be small, enough for the
#: boxes to be few.
_PIECE = 64


def _pieces(vertices: list, closed: bool) -> list[tuple]:
    """``(shape, xmin, ymin, xmax, ymax)`` of each piece, in order. Its
    points are the boundary's own: the engine takes anything with ``x`` and
    ``y``."""
    after = vertices[1:] + vertices[:1] if closed else vertices[1:]
    segments = list(zip(vertices, after)) if len(vertices) > 1 else []
    out = []
    for i in range(0, len(vertices), _PIECE):
        own = tuple(vertices[i:i + _PIECE])
        segs = tuple(segments[i:i + _PIECE])
        points = own + tuple(b for _a, b in segs)
        xs, ys = [p.x for p in points], [p.y for p in points]
        out.append((SnapShape(vertices=own, segments=segs),
                    min(xs), min(ys), max(xs), max(ys)))
    return out


def reach_of(settings: SnapSettings, pixels_per_unit: float) -> float:
    """How far from the cursor the engine can find something, in model
    units. OSNAP looks for vertices at three times its tolerance."""
    return max(settings.vertex_tolerance_px, settings.line_tolerance_px,
               3.0 * settings.extension_tolerance_px
               ) / max(pixels_per_unit, 1e-9)


class BoundaryShapes:
    """The boundaries as the engine reads them, redone only for those whose
    vertices are not the ones they were made with."""

    def __init__(self) -> None:
        #: one (vertices, closed, pieces) for each boundary, in order
        self._kept: list[tuple[list, bool, list]] = []

    def _refresh(self, boundaries) -> None:
        kept, now = self._kept, []
        for i, boundary in enumerate(boundaries):
            line = boundary.polyline
            vertices = list(line.vertices)
            old = kept[i] if i < len(kept) else None
            same = (old is not None and old[1] == line.closed
                    and old[0] == vertices)
            # the list of now also when it was equal: an undo brings equal
            # vertices that are other objects, slow to compare every time
            now.append((vertices, line.closed,
                        old[2] if same else _pieces(vertices, line.closed)))
        self._kept = now

    def near(self, boundaries, cursor, reach: float,
             reference=None) -> list[SnapShape]:
        """The pieces of ``boundaries`` within ``reach`` of ``cursor``, in
        their order, and with a ``reference`` those its horizontal or its
        vertical crosses: ORTHO looks for the crossing along the axis, far
        from the cursor too."""
        self._refresh(boundaries)
        x0, x1 = cursor.x - reach, cursor.x + reach
        y0, y1 = cursor.y - reach, cursor.y + reach
        out = []
        for _vertices, _closed, pieces in self._kept:
            for shape, xmin, ymin, xmax, ymax in pieces:
                if not (xmax < x0 or xmin > x1 or ymax < y0 or ymin > y1):
                    out.append(shape)
                elif reference is not None and (
                        ymin <= reference.y <= ymax
                        or xmin <= reference.x <= xmax):
                    out.append(shape)
        return out


__all__ = ["BoundaryShapes", "reach_of"]
