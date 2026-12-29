# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
D516, second part (v0.1.630) — Assign Material by Clicking reaches the weak
layers.

The invariant
-------------
A weak layer left with no material is told, in the status bar, to be given one
with Properties → Assign Material by Clicking (v0.1.612). The canvas never sent
that tool's click to a boundary: it asked for a material in the panel or, with
one picked there, painted the region under the layer and said so, with the
layer still bare. The tests of v0.1.612 called the window's method by hand, so
they passed. What is protected, with REAL clicks on the canvas:

* doing what the message says gives the layer its material, in both languages;
* a click on the layer never paints the region under it, with the panel or
  without it, and one away from the layer still paints;
* the layer is found where it runs along a contact or the ground, which are
  other boundaries at the same distance;
* a layer that is not drawn, or that the Selection Filter leaves out, does not
  take the click.

Cost: one MainWindow, no analysis.
"""
from __future__ import annotations

import os
from contextlib import contextmanager

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_W: list = []


def _window(weak_y=8.0, contact_y=14.0):
    """A block with two materials, a contact and a bare weak layer. The
    contact goes in first, so a tie between the two is not won by order."""
    from PySide6.QtWidgets import QApplication
    from ogr_core.geometry import (Boundary, BoundaryType as BT, Polyline,
                                   Vertex)
    from ogr_core.materials import Material, MohrCoulomb
    from ogr_core.project import Project
    from ogr_gui.main_window import MainWindow

    def add(btype, pts, closed=False):
        b = Boundary(btype=btype, polyline=Polyline(
            vertices=[Vertex(*v) for v in pts], closed=closed))
        p.add_boundary(b)
        return b

    p = Project("D516")
    add(BT.EXTERNAL, [(0, 0), (50, 0), (50, 20), (0, 20)], closed=True)
    add(BT.MATERIAL, [(0, contact_y), (50, contact_y)])
    weak = add(BT.WEAK_LAYER, [(0, weak_y), (50, weak_y)])
    p.materials = [Material(name=name, unit_weight=20.0,
                            strength=MohrCoulomb(cohesion=5.0,
                                                 friction_angle=20.0))
                   for name in ("Clay", "Shale")]
    if not _W:
        QApplication.instance() or QApplication([])
        _W.append(MainWindow())
    w = _W[0]
    w._attach_project(p)
    w.command_stack.clear()
    # shown, on the offscreen platform: a canvas never shown keeps a viewport
    # of 98 × 28 px (tests/test_canvas_redraw_v1327.py)
    w.resize(1200, 800)
    w.show()
    QApplication.processEvents()
    w.canvas.zoom_all()
    return w, weak


@contextmanager
def _tool(w, material_name, picked=None, language="en"):
    """The tool taken from its menu entry, and the dialog accepted with
    ``material_name`` chosen, never shown. ``picked`` is the material of the
    Assign panel. Yields the list of dialogs that were opened."""
    import ogr_gui.main_window as mw
    from ogr_gui.canvas.tool_mode import ToolMode
    from ogr_gui.i18n import current_language, set_language
    real, before, opened = mw.AssignMaterialDialog, current_language(), []

    class _Accepted(real):
        def exec(self):
            opened.append(self.cbo.currentText())
            self.cbo.setCurrentIndex(self.cbo.findText(material_name))
            return 1

    ids = {m.name: m.id for m in w.project.materials}
    mw.AssignMaterialDialog = _Accepted
    set_language(language)
    w._assign_active_material_id = ids.get(picked)
    try:
        w._actions["assign_material"].trigger()
        assert w.canvas.tool_mode == ToolMode.ASSIGN_MATERIAL
        yield opened
    finally:
        w.hide()
        w._assign_active_material_id = None
        w.canvas.set_tool_mode(ToolMode.SELECT)
        set_language(before)
        mw.AssignMaterialDialog = real


def _click(w, x, y, dy_px=0):
    """A left click at a point of the model, ``dy_px`` pixels lower."""
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    view = w.canvas.viewport()
    pos = w.canvas.mapFromScene(x, y) + QPoint(0, dy_px)
    assert view.rect().contains(pos), pos
    w.statusBar().clearMessage()
    QTest.mouseClick(view, Qt.LeftButton, Qt.NoModifier, pos)
    return w.statusBar().currentMessage()


def _named(w, boundary):
    """The name of the material of ``boundary``, read back from the model."""
    b = next(b for b in w.project.boundaries if b.id == boundary.id)
    mat = w.project.material_by_id(b.material_id) if b.material_id else None
    return mat.name if mat else None


class TestWhatTheMessageSaysCanBeDone:

    def test_the_tool_it_names_gives_the_layer_its_material(self):
        from ogr_gui.i18n import tr
        for language, said in (("en", "Weak layer material assigned."),
                               ("es", "Material de la capa débil asignado.")):
            w, weak = _window()
            index = w.project.boundaries.index(weak)
            with _tool(w, "Shale", language=language) as opened:
                w._set_boundary_material(index, None)
                told = w.statusBar().currentMessage()
                # the entry by the name the message gives it
                assert tr("Assign Material by Clicking") in told, told
                assert _click(w, 25, 8) == said
            assert len(opened) == 1
            assert _named(w, weak) == "Shale"
            assert not w.project.region_assignments
            w.act_undo()
            assert _named(w, weak) is None
            w.act_redo()
            assert _named(w, weak) == "Shale"

    def test_the_hint_of_the_tool_names_the_layer(self):
        from ogr_gui.canvas.tool_mode import ToolMode
        from ogr_gui.i18n import current_language, set_language, tr
        hint, before = ToolMode.ASSIGN_MATERIAL.status_message, \
            current_language()
        assert "region" in hint and "weak layer" in hint, hint
        set_language("es")
        try:
            assert "región" in tr(hint) and "capa débil" in tr(hint), tr(hint)
        finally:
            set_language(before)


class TestTheLayerAndTheRegionUnderIt:

    def test_with_a_material_in_the_panel_the_region_is_not_painted(self):
        w, weak = _window()
        with _tool(w, "Shale", picked="Clay") as opened:
            assert _click(w, 25, 8) == "Weak layer material assigned."
        assert len(opened) == 1 and _named(w, weak) == "Shale"
        assert not w.project.region_assignments

    def test_away_from_the_layer_it_paints_as_before(self):
        w, weak = _window()
        with _tool(w, "Clay", picked="Shale") as opened:
            assert _click(w, 25, 8, dy_px=20) == "Painted region with 'Shale'."
        assert not opened and _named(w, weak) is None
        assert w.project.material_at(25, 4).name == "Shale"

    def test_the_reach_is_in_pixels_whatever_the_zoom(self):
        for factor in (1.0, 4.0):
            w, weak = _window()
            w.canvas.scale(factor, factor)
            w.canvas.centerOn(25, 8)
            with _tool(w, "Shale", picked="Clay") as opened:
                _click(w, 25, 8, dy_px=12)
                assert not opened, factor
                _click(w, 25, 8, dy_px=5)
                assert len(opened) == 1, factor
            assert _named(w, weak) == "Shale", factor

    def test_along_a_contact_and_along_the_ground(self):
        for weak_y in (14.0, 20.0):
            w, weak = _window(weak_y=weak_y)
            with _tool(w, "Shale") as opened:
                _click(w, 25, weak_y)
            assert len(opened) == 1 and _named(w, weak) == "Shale", weak_y


class TestALayerThatIsNotThere:

    def test_not_drawn_it_does_not_take_the_click(self):
        w, weak = _window()
        w.canvas.display_options.show_weak_layer = False
        try:
            with _tool(w, "Clay", picked="Shale") as opened:
                assert _click(w, 25, 8) == "Painted region with 'Shale'."
        finally:
            w.canvas.display_options.show_weak_layer = True
        assert not opened and _named(w, weak) is None

    def test_left_out_by_the_selection_filter(self):
        w, weak = _window()
        w.selection_filter.boundaries = False
        try:
            with _tool(w, "Clay", picked="Shale") as opened:
                assert _click(w, 25, 8) == "Painted region with 'Shale'."
        finally:
            w.selection_filter.boundaries = True
        assert not opened and _named(w, weak) is None

    def test_with_no_materials_it_says_where_to_define_them(self):
        w, weak = _window()
        w.project.materials = []
        with _tool(w, "(none)") as opened:
            said = _click(w, 25, 8)
        assert not opened
        assert "No materials defined" in said and "\n" not in said, said
