# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
v0.1.633 — the list of the Assign panel is the materials of the model.

The invariants
--------------
1. **While the panel is open, its rows are the materials the project has
   now**, whoever changed them: Define Materials, Undo, an agent, or another
   project taking the place of this one. The list was written once, when the
   panel opened.
2. **Following them never chooses for the user.** The material marked stays
   marked. If it is gone, no row is marked, the click is refused (D413, the
   owner's decision) and it is marked again if an undo brings it back.
3. **Nor does it take the tool**: a paused panel goes on paused.

Cost: one MainWindow, no analysis.
"""
from __future__ import annotations

import os
from contextlib import contextmanager

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

NONE = "(None — unassign)"
_W: list = []


def _material(name, color="#d4a373"):
    from ogr_core.materials import Material, MohrCoulomb
    return Material(name=name, unit_weight=20.0, color=color,
                    strength=MohrCoulomb(cohesion=5.0, friction_angle=20.0))


def _project(*names):
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.project import Project
    p = Project("assign panel")
    p.add_boundary(Boundary(
        btype=BoundaryType.EXTERNAL, polyline=Polyline(
            vertices=[Vertex(*v) for v in
                      ((0, 0), (50, 0), (50, 20), (0, 20))], closed=True)))
    p.materials = [_material(n) for n in names]
    return p


@contextmanager
def _window(*names):
    from PySide6.QtWidgets import QApplication
    from ogr_gui.i18n import current_language, set_language
    from ogr_gui.main_window import MainWindow
    before = current_language()
    set_language("en")
    if not _W:
        QApplication.instance() or QApplication([])
        _W.append(MainWindow())
    w = _W[0]
    w._attach_project(_project(*names))
    w.command_stack.clear()
    w.resize(1200, 800)
    w.show()
    QApplication.processEvents()
    w.canvas.zoom_all()
    w._actions["assign"].trigger()
    try:
        yield w, w.assign_panel
    finally:
        if w.assign_panel is not None:
            w.assign_panel.close()
        w.hide()
        set_language(before)


def _rows(panel):
    return [panel.list.item(i).text() for i in range(panel.list.count())]


def _marked(panel):
    return [i.text() for i in panel.list.selectedItems()]


def _click(w, x=25, y=8):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    pos = w.canvas.mapFromScene(x, y)
    assert w.canvas.viewport().rect().contains(pos), pos
    w.statusBar().clearMessage()
    QTest.mouseClick(w.canvas.viewport(), Qt.LeftButton, Qt.NoModifier, pos)
    return w.statusBar().currentMessage()


def _pick(panel, name):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    item = panel.list.item(_rows(panel).index(name))
    QTest.mouseClick(panel.list.viewport(), Qt.LeftButton, Qt.NoModifier,
                     panel.list.visualItemRect(item).center())


def _define(w, change):
    """Properties → Define Materials, accepted with ``change`` made on the
    dialog's own copy of the list. Only the dialog's window is left out."""
    import copy

    class Accepted:
        def exec(self):
            return 1

        def result_materials(self):
            return change([copy.deepcopy(m) for m in w.project.materials])

        def names_in_old_form(self):
            return []

    w._materials_dialog = Accepted
    try:
        w._actions["def_materials"].trigger()
    finally:
        del w._materials_dialog


GONE = "The material picked in the Assign panel no longer exists: pick another."


class TestTheRowsAreTheMaterialsOfTheModel:

    def test_what_define_materials_adds_renames_and_recolours(self):
        with _window("Clay", "Shale") as (w, panel):
            _pick(panel, "Shale")

            def change(ms):
                ms[0].name = "Soft clay"
                ms[1].color = "#112233"
                return [*ms, _material("Sand")]
            _define(w, change)
            assert w.assign_panel is panel
            assert _rows(panel) == [NONE, "Soft clay", "Shale", "Sand"]
            assert _marked(panel) == ["Shale"]
            swatch = panel.list.item(2).icon().pixmap(8, 8).toImage()
            assert swatch.pixelColor(4, 4).name() == "#112233"
            assert _click(w) == "Painted region with 'Shale'."
            _pick(panel, "Sand")
            assert _click(w) == "Painted region with 'Sand'."

    def test_another_project_brings_its_own(self):
        with _window("Clay", "Shale") as (w, panel):
            w._attach_project(_project("Rock", "Fill"))
            w.canvas.zoom_all()
            assert _rows(panel) == [NONE, "Rock", "Fill"]
            # none of them was picked
            assert _marked(panel) == []
            assert "Clay" not in panel.status.text(), panel.status.text()
            w._actions["assign"].trigger()
            assert _click(w) == GONE
            assert w.project.region_assignments == []
            _pick(panel, "Fill")
            assert _click(w) == "Painted region with 'Fill'."

    def test_an_agent_too(self):
        from ogr_gui.agent_bridge import WindowHost
        with _window("Clay") as (w, panel):
            host = WindowHost(w)
            w.project.materials.append(_material("Sand"))   # notifies nothing
            assert _rows(panel) == [NONE, "Clay"]
            host.after_edit()
            assert _rows(panel) == [NONE, "Clay", "Sand"]
            assert _marked(panel) == ["Clay"]


class TestItNeverChoosesForTheUser:

    def test_the_marked_one_removed_and_brought_back(self):
        with _window("Clay", "Shale") as (w, panel):
            _pick(panel, "Shale")
            _define(w, lambda ms: ms[:1])
            assert _rows(panel) == [NONE, "Clay"]
            assert _marked(panel) == []
            assert "No material selected" in panel.status.text()
            assert _click(w) == GONE
            assert w.project.region_assignments == []
            w.act_undo()
            assert _rows(panel) == [NONE, "Clay", "Shale"]
            assert _marked(panel) == ["Shale"]
            assert "Shale" in panel.status.text(), panel.status.text()
            assert _click(w) == "Painted region with 'Shale'."

    def test_the_none_row_stays_marked(self):
        with _window("Clay", "Shale") as (w, panel):
            _pick(panel, NONE)
            _define(w, lambda ms: [*ms, _material("Sand")])
            assert _marked(panel) == [NONE]
            assert _click(w).startswith("It had no assignment")

    def test_with_no_row_marked_the_keyboard_focus_marks_none(self):
        from PySide6.QtCore import QEvent, Qt
        from PySide6.QtGui import QFocusEvent
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication
        with _window("Clay", "Shale") as (w, panel):
            _pick(panel, "Shale")
            _define(w, lambda ms: ms[:1])
            # Qt gives a list without a current row its first one on focus
            QApplication.sendEvent(panel.list, QFocusEvent(
                QEvent.FocusIn, Qt.TabFocusReason))
            w._actions["assign"].trigger()
            assert _marked(panel) == []
            assert "No material selected" in panel.status.text()
            assert _click(w) == GONE
            # and Enter on that row does pick it
            panel.list.itemActivated.emit(panel.list.item(1))
            assert _marked(panel) == ["Clay"]
            assert _click(w) == "Painted region with 'Clay'."

    def test_a_paused_panel_goes_on_paused(self):
        from PySide6.QtCore import Qt
        from PySide6.QtTest import QTest
        from ogr_gui.canvas.tool_mode import ToolMode
        with _window("Clay", "Shale") as (w, panel):
            QTest.keyClick(w.canvas, Qt.Key_Escape)
            _define(w, lambda ms: [*ms, _material("Sand")])
            assert _rows(panel)[-1] == "Sand"
            assert w.canvas.tool_mode == ToolMode.SELECT
            assert "Paused" in panel.status.text(), panel.status.text()

    def test_an_edit_of_something_else_leaves_the_rows_alone(self):
        with _window("Clay", "Shale") as (w, panel):
            row = panel.list.item(2)
            w.project._notify("vertex_moved")
            assert panel.list.item(2) is row
