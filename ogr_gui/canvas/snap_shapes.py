# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
What the snap engine of ``ogr_ui`` is given to snap to, out of this
program's boundaries (v0.1.656, spec 014).

The engine reads :class:`ogr_ui.canvas.snap_engine.SnapShape`, not the
core's ``Boundary``, and since its 0.2.14 measures only what the cursor can
reach of a shape it has been given before. So the shape of a boundary is kept
for as long as its vertices are the same, and a move over a model of 20 000
vertices costs next to nothing (the pieces and their boxes were made here
until v0.1.659).

Nobody has to say that the model changed: a kept boundary is compared with
the vertices it has now, and ``Vertex`` is immutable, so two equal lists ARE
the same geometry, whoever edited it (a drag, an undo, an agent, the
terminal). Python compares the elements of two lists by identity first: an
untouched boundary costs next to nothing.

Author: Samuel Sáez López
"""
from __future__ import annotations

from ogr_ui.canvas.snap_engine import SnapShape


class BoundaryShapes:
    """The boundaries as the engine reads them, redone only for those whose
    vertices are not the ones they were made with."""

    def __init__(self) -> None:
        #: one (vertices, closed, shape) for each boundary, in order
        self._kept: list[tuple[list, bool, SnapShape]] = []

    def of(self, boundaries) -> list[SnapShape]:
        """One shape for each of ``boundaries``, in their order."""
        kept, now = self._kept, []
        for i, boundary in enumerate(boundaries):
            line = boundary.polyline
            vertices = list(line.vertices)
            old = kept[i] if i < len(kept) else None
            same = (old is not None and old[1] == line.closed
                    and old[0] == vertices)
            # the list of now also when it was equal: an undo brings equal
            # vertices that are other objects, slow to compare every time
            now.append((vertices, line.closed, old[2] if same else
                        SnapShape.polyline(vertices, line.closed)))
        self._kept = now
        return [shape for _vertices, _closed, shape in now]


__all__ = ["BoundaryShapes"]
