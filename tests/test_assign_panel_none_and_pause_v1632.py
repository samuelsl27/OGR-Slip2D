# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
v0.1.632 — «(None — unassign)» unassigns, and the Assign panel never sits
there open and dead.

The invariants
--------------
1. **Unassigning leaves the region clicked without a material of its own, and
   no other region changes.** Erasing the click that painted it is not enough
   when the model was divided after painting: that click also feeds its
   neighbours (they inherit by its footprint), and a region may have its
   material from a click that is in a neighbour. The rule is checked on the
   four shapes that make the difference, without Qt.
2. **The row does what it says from the menu and a real click**, in one undo
   step, and says which material the region is left with.
3. **While the panel is open, it says whether a click paints**, and a click on
   a material, the marked one too, or its menu entry, go back to painting.
   Esc or any other tool left it saying «Active: Clay» while the canvas did
   nothing.

Cost: one MainWindow, no analysis.
"""
from __future__ import annotations

import os
from contextlib import contextmanager

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_W: list = []


def _project():
    """A 50 × 20 block, with Clay (the first), Shale and Sand."""
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.materials import Material, MohrCoulomb
    from ogr_core.project import Project
    p = Project("assign panel")
    p.add_boundary(Boundary(
        btype=BoundaryType.EXTERNAL, polyline=Polyline(
            vertices=[Vertex(*v) for v in
                      ((0, 0), (50, 0), (50, 20), (0, 20))], closed=True)))
    p.materials = [Material(name=name, unit_weight=20.0,
                            strength=MohrCoulomb(cohesion=5.0,
                                                 friction_angle=20.0))
                   for name in ("Clay", "Shale", "Sand")]
    return p


def _line(p, *points, closed=False):
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    p.add_boundary(Boundary(
        btype=BoundaryType.MATERIAL, polyline=Polyline(
            vertices=[Vertex(*v) for v in points], closed=closed)))


def _id(p, name):
    return next(m.id for m in p.materials if m.name == name)


def _paint(p, x, y, name):
    assert p.assign_material_at(x, y, _id(p, name))


def _own(p, *points):
    """The material each region has of its own, None for one that takes the
    first of the list: it changes when another material is put there."""
    from ogr_core.materials import Material, MohrCoulomb
    kept = p.materials
    p.materials = [Material(name="Put first", unit_weight=1.0,
                            strength=MohrCoulomb(cohesion=1.0,
                                                 friction_angle=1.0)), *kept]
    try:
        names = [p.material_at(x, y).name for x, y in points]
    finally:
        p.materials = kept
    return [None if n == "Put first" else n for n in names]


class TestTheRule:

    def test_a_painted_region_goes_back_to_having_none(self):
        from ogr_api.region_unassign import (NOTHING, OUTSIDE, REMOVED,
                                             unassign_region_at)
        p = _project()
        assert unassign_region_at(p, 25, 8) == NOTHING
        # two clicks in the same region: the older one must not come back
        _paint(p, 25, 8, "Shale")
        _paint(p, 10, 5, "Sand")
        p.is_dirty = False
        assert unassign_region_at(p, 80, 8) == OUTSIDE
        assert len(p.region_assignments) == 2 and not p.is_dirty
        assert unassign_region_at(p, 40, 15) == REMOVED
        assert p.region_assignments == [] and p.is_dirty
        assert _own(p, (25, 8)) == [None]
        assert p.material_at(25, 8).name == "Clay"
        # painted with the first of the list is not the same as unpainted
        _paint(p, 25, 8, "Clay")
        assert _own(p, (25, 8)) == ["Clay"]
        assert unassign_region_at(p, 40, 15) == REMOVED
        assert _own(p, (25, 8)) == [None]

    def test_the_click_it_erases_was_feeding_a_neighbour(self):
        from ogr_api.region_unassign import REMOVED, unassign_region_at
        p = _project()
        _paint(p, 25, 5, "Shale")            # painted whole, divided after
        _line(p, (0, 7), (50, 7))
        _line(p, (0, 14), (50, 14))
        pts = ((25, 3), (25, 10), (25, 17))
        assert _own(p, *pts) == ["Shale"] * 3
        assert unassign_region_at(p, 40, 3) == REMOVED
        assert _own(p, *pts) == [None, "Shale", "Shale"]

    def test_the_click_that_feeds_it_is_in_a_neighbour(self):
        from ogr_api.region_unassign import REMOVED, unassign_region_at
        p = _project()
        _paint(p, 25, 5, "Shale")
        _line(p, (0, 7), (50, 7))
        _line(p, (0, 14), (50, 14))
        pts = ((25, 3), (25, 10), (25, 17))
        assert unassign_region_at(p, 40, 17) == REMOVED
        assert _own(p, *pts) == ["Shale", "Shale", None]
        # its own click went, and the one of the whole block showed again
        _paint(p, 25, 10, "Sand")
        assert unassign_region_at(p, 40, 10) == REMOVED
        assert _own(p, *pts) == ["Shale", None, None]

    def test_a_lens_and_the_region_around_it(self):
        from ogr_api.region_unassign import REMOVED, unassign_region_at
        p = _project()
        _paint(p, 5, 5, "Shale")
        _line(p, (20, 6), (30, 6), (30, 14), (20, 14), closed=True)
        around, lens = (5, 5), (25, 10)
        assert _own(p, around, lens) == ["Shale", "Shale"]
        assert unassign_region_at(p, *lens) == REMOVED
        assert _own(p, around, lens) == ["Shale", None]
        _paint(p, *lens, "Sand")
        assert unassign_region_at(p, 45, 18) == REMOVED
        assert _own(p, around, lens) == [None, "Sand"]

    def test_a_region_left_with_a_deleted_material(self):
        from ogr_api.region_unassign import REMOVED, unassign_region_at
        from ogr_core.project.rules import orphan_assignments
        p = _project()
        _paint(p, 25, 8, "Sand")
        p.materials = p.materials[:2]
        assert len(orphan_assignments(p)) == 1
        assert unassign_region_at(p, 10, 8) == REMOVED
        assert orphan_assignments(p) == []


@contextmanager
def _window():
    from PySide6.QtWidgets import QApplication
    from ogr_gui.i18n import current_language, set_language
    from ogr_gui.main_window import MainWindow
    before = current_language()
    set_language("en")
    if not _W:
        QApplication.instance() or QApplication([])
        _W.append(MainWindow())
    w = _W[0]
    w._attach_project(_project())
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


def _pick(panel, name):
    """Click the row of ``name``, as the user does."""
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    item = next(panel.list.item(i) for i in range(panel.list.count())
                if panel.list.item(i).text().startswith(name))
    panel.list.scrollToItem(item)
    QTest.mouseClick(panel.list.viewport(), Qt.LeftButton, Qt.NoModifier,
                     panel.list.visualItemRect(item).center())


def _esc(w):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    QTest.keyClick(w.canvas, Qt.Key_Escape)


class TestTheNoneRow:

    def test_it_unassigns_and_says_what_the_region_is_left_with(self):
        with _window() as w:
            panel = _open(w)
            _pick(panel, "Shale")
            assert _click(w, 25, 8) == "Painted region with 'Shale'."
            _pick(panel, "(None")
            said = _click(w, 10, 5)
            assert said == ("Assignment removed: it takes 'Clay', the first "
                            "of the list."), said
            assert w.project.region_assignments == []
            assert w.project.material_at(25, 8).name == "Clay"
            # one step, there and back
            w.act_undo()
            assert w.project.material_at(25, 8).name == "Shale"
            w.act_redo()
            assert w.project.region_assignments == []

    def test_with_nothing_to_remove_it_says_so_and_leaves_no_step(self):
        with _window() as w:
            _pick(_open(w), "(None")
            said = _click(w, 25, 8)
            assert said == ("It had no assignment: it takes 'Clay', the "
                            "first of the list."), said
            assert not w.command_stack.can_undo


class TestThePanelIsNeverOpenAndDead:

    def test_after_esc_it_says_so_and_a_click_on_the_material_resumes(self):
        from ogr_gui.canvas.tool_mode import ToolMode
        with _window() as w:
            panel = _open(w)
            assert "Clay" in panel.status.text()
            _click(w, 25, 8)
            _esc(w)
            assert w.canvas.tool_mode == ToolMode.SELECT
            assert w.assign_panel is panel and panel.isVisible()
            assert "Paused" in panel.status.text(), panel.status.text()
            assert "Clay" not in panel.status.text()
            # the row already marked: the selection does not change
            _pick(panel, "Clay")
            assert "Clay" in panel.status.text(), panel.status.text()
            assert _click(w, 25, 8) == "Painted region with 'Clay'."
            # and another one, after another tool
            w._actions["pan"].trigger()
            assert "Paused" in panel.status.text()
            _pick(panel, "Shale")
            assert _click(w, 25, 8) == "Painted region with 'Shale'."

    def test_both_entries_of_the_menu_resume_with_the_marked_material(self):
        with _window() as w:
            panel = _open(w)
            _pick(panel, "Shale")
            for entry in ("assign", "assign_material"):
                _esc(w)
                assert "Paused" in panel.status.text(), entry
                w._actions[entry].trigger()
                assert w.assign_panel is panel, entry
                assert "Shale" in panel.status.text(), entry
                said = _click(w, 25, 8)
                assert said == "Painted region with 'Shale'.", (entry, said)
