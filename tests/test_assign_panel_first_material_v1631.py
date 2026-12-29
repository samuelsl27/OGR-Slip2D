# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
v0.1.631 — the material the Assign panel shows as active is the one that
paints.

The invariant
-------------
The panel opens with the first material marked and says «Active: Clay». It
announced that choice at the end of its constructor, before the window had
connected to it, so the window went on without a material and the first click
answered «Pick a material in the Assign panel first». Marking the same row
again does not change the selection: another one had to be picked first.

What the panel says and what the window paints with are compared here through
the menu entry and real clicks on the canvas, on opening, after picking
another, and after closing and opening again.

Cost: one MainWindow, no analysis.
"""
from __future__ import annotations

import os
from contextlib import contextmanager

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_W: list = []


@contextmanager
def _window():
    """A block of one region with two materials, and no panel open."""
    from PySide6.QtWidgets import QApplication
    from ogr_core.geometry import (Boundary, BoundaryType, Polyline, Vertex)
    from ogr_core.materials import Material, MohrCoulomb
    from ogr_core.project import Project
    from ogr_gui.i18n import current_language, set_language
    from ogr_gui.main_window import MainWindow
    p = Project("assign panel")
    p.add_boundary(Boundary(
        btype=BoundaryType.EXTERNAL, polyline=Polyline(
            vertices=[Vertex(*v) for v in
                      ((0, 0), (50, 0), (50, 20), (0, 20))], closed=True)))
    p.materials = [Material(name=name, unit_weight=20.0,
                            strength=MohrCoulomb(cohesion=5.0,
                                                 friction_angle=20.0))
                   for name in ("Clay", "Shale")]
    before = current_language()
    set_language("en")
    if not _W:
        QApplication.instance() or QApplication([])
        _W.append(MainWindow())
    w = _W[0]
    w._attach_project(p)
    w.command_stack.clear()
    w.resize(1200, 800)
    w.show()
    QApplication.processEvents()
    w.canvas.zoom_all()
    try:
        yield w
    finally:
        if w.assign_panel is not None:
            w.assign_panel.close()
        w.hide()
        set_language(before)


def _open(w):
    w._actions["assign"].trigger()
    return w.assign_panel


def _click(w, x, y):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    pos = w.canvas.mapFromScene(x, y)
    assert w.canvas.viewport().rect().contains(pos), pos
    w.statusBar().clearMessage()
    QTest.mouseClick(w.canvas.viewport(), Qt.LeftButton, Qt.NoModifier, pos)
    return w.statusBar().currentMessage()


class TestWhatThePanelShowsIsWhatPaints:

    def test_the_first_click_paints_with_the_material_it_opens_on(self):
        with _window() as w:
            panel = _open(w)
            assert "Clay" in panel.status.text(), panel.status.text()
            assert _click(w, 25, 8) == "Painted region with 'Clay'."
            assert w.project.material_at(25, 8).name == "Clay"
            assert len(w.project.region_assignments) == 1

    def test_picking_another_and_opening_it_again(self):
        with _window() as w:
            panel = _open(w)
            panel.list.setCurrentRow(2)
            assert "Shale" in panel.status.text(), panel.status.text()
            assert _click(w, 25, 8) == "Painted region with 'Shale'."
            panel.close()
            # closed, it leaves no material behind
            assert w._assign_active_material_id is None
            assert "Clay" in _open(w).status.text()
            assert _click(w, 25, 8) == "Painted region with 'Clay'."
