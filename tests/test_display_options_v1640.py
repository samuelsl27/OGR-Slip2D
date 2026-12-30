# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
v0.1.640 (D566) — every control of Display Options changes the drawing.

WHAT INVARIANT THIS PROTECTS.

Ten of its controls did nothing, one of them since the dialog exists: they
were stored, restored and read by nobody.

1. **Each control of the real dialog moves the canvas,** changed alone and
   applied, on a model with one of everything. Not by name: a control added
   tomorrow without its drawing fails here.
2. **And the other way round:** each field of ``DisplayOptions`` has its
   control, but the two whose reason is written there.
3. **What a number or a mark says is the model's:** the ids of the mesh, the
   types and the values of the conditions, an arrow that enters the ground.
4. **Cancel is Cancel,** and the View menu says what is drawn.
"""
from __future__ import annotations

import contextlib
import math
import os
import sys
from dataclasses import fields
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).parent))

from PySide6.QtWidgets import (QApplication, QCheckBox,  # noqa: E402
                               QDialogButtonBox, QGraphicsSimpleTextItem)

#: Read by the canvas and without a control, with the reason beside them.
_WITHOUT_CONTROL = {"show_supports", "show_loads"}


@contextlib.contextmanager
def _window():
    from ogr_gui.main_window import MainWindow
    QApplication.instance() or QApplication([])
    w = MainWindow()
    try:
        w.act_load_demo()
        _one_of_everything(w.project)
        w.resize(1400, 900)
        w.show()
        QApplication.processEvents()
        w.canvas.refresh_scene()
        w.canvas.zoom_all()
        yield w
    finally:
        w.project.is_dirty = False
        w.close()
        w.deleteLater()


def _one_of_everything(p) -> None:
    from ogr_core.fem.generator import generate_mesh_for_project
    from ogr_core.fem.seepage_data import BCType, SeepageBoundaryConditions
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.hydraulic.water_pressure_grid import WaterPressureGrid
    from ogr_core.support import SupportInstance

    def line(btype, *points):
        p.add_boundary(Boundary(polyline=Polyline(
            vertices=[Vertex(*xy) for xy in points]), btype=btype))
    p.fem_mesh = generate_mesh_for_project(p, target_elements=40)
    line(BoundaryType.MATERIAL, (0, 6), (50, 6))
    line(BoundaryType.WATER_TABLE, (0, 18), (50, 18))   # over the toe
    line(BoundaryType.PIEZOMETRIC, (0, 9), (50, 9))
    line(BoundaryType.TENSION_CRACK, (0, 23), (24, 23))
    line(BoundaryType.WEAK_LAYER, (0, 3), (50, 4))
    line(BoundaryType.ANISOTROPIC_SURFACE, (0, 1), (50, 2))
    p.supports.append(SupportInstance(
        type_id="soil_nail", head=Vertex(30, 20), tail=Vertex(18, 16)))
    p.water_pressure_grid = WaterPressureGrid(points=[(15.0, 12.0, 20.0)])
    bcs = SeepageBoundaryConditions()
    for n in p.fem_mesh.nodes:
        if n.x < 1e-6:
            bcs.add_node(n.id, BCType.TOTAL_HEAD, 20.0)
        elif n.x > 50 - 1e-6:
            bcs.add_node(n.id, BCType.UNKNOWN)
    top = sorted((n.x, n.id) for n in p.fem_mesh.nodes
                 if abs(n.y - 25.0) < 1e-6)
    bcs.add_segment(top[0][1], top[1][1], 0.25)
    p.seepage_bcs = bcs


def _image(w):
    QApplication.processEvents()
    return w.canvas.grab().toImage()


def _dialog(w):
    from ogr_gui.dialogs.display_options_dialog import DisplayOptionsDialog
    dlg = DisplayOptionsDialog(w.canvas.display_options, w)
    dlg.options_applied.connect(w._on_display_options_applied)
    return dlg


def _press(dlg, which) -> None:
    dlg.findChild(QDialogButtonBox).button(which).click()


def _apply(w, **values) -> None:
    dlg = _dialog(w)
    for field, value in values.items():
        dlg.controls[field].setChecked(value)
    _press(dlg, QDialogButtonBox.Apply)
    dlg.deleteLater()


class TestEveryControl:

    def test_each_one_alone_changes_the_drawing(self):
        with _window() as w:
            w.canvas._draw_points = [(10.0, 10.0), (20.0, 12.0)]
            w.canvas.refresh_scene()        # a drawing in progress
            for field in _dialog(w).controls:
                before = _image(w)
                dlg = _dialog(w)
                control = dlg.controls[field]
                was = dlg._read(control)
                dlg._show(control, (
                    not was if isinstance(control, QCheckBox)
                    else "#00ff00" if field.startswith("color_")
                    else was + 4.0))
                _press(dlg, QDialogButtonBox.Apply)
                assert _image(w) != before, field
                # and back, so that the next one is alone too
                dlg._show(control, was)
                _press(dlg, QDialogButtonBox.Apply)
                assert _image(w) == before, field
                dlg.deleteLater()

    def test_every_option_has_its_control(self):
        from ogr_gui.canvas import DisplayOptions
        from ogr_gui.dialogs.display_options_dialog import \
            DisplayOptionsDialog
        QApplication.instance() or QApplication([])
        dlg = DisplayOptionsDialog(DisplayOptions())
        names = {f.name for f in fields(DisplayOptions)}
        assert names - set(dlg.controls) == _WITHOUT_CONTROL
        assert set(dlg.controls) <= names
        boxes = [b for b in dlg.findChildren(QCheckBox)
                 if b not in dlg.controls.values()]
        assert not boxes, [b.text() for b in boxes]

    def test_cancel_and_restore_defaults(self):
        with _window() as w:
            dlg = _dialog(w)
            dlg.controls["show_ruler"].setChecked(False)
            _press(dlg, QDialogButtonBox.Apply)
            dlg.controls["show_water_table"].setChecked(False)
            _press(dlg, QDialogButtonBox.RestoreDefaults)
            assert dlg.controls["show_ruler"].isChecked()
            dlg.controls["show_material"].setChecked(False)
            dlg.result_options()
            _press(dlg, QDialogButtonBox.Cancel)
            opts = w.canvas.display_options
            assert not opts.show_ruler          # what was applied, and only
            assert opts.show_water_table and opts.show_material

    def test_the_view_menu_and_the_bar_follow(self):
        with _window() as w:
            _apply(w, show_grid=False, show_ruler=False, grayscale=True)
            said = (w._actions["grid_toggle"].isChecked(),
                    w.ogr_status.grid.isChecked(),
                    w._actions["ruler_toggle"].isChecked(),
                    w._actions["grayscale"].isChecked())
            assert said == (False, False, False, True), said
            w._actions["grid_toggle"].trigger()     # and one press is enough
            assert w.canvas.display_options.show_grid


class TestTheNumbersOfTheMesh:

    def test_they_are_its_ids_where_they_are(self):
        with _window() as w:
            _apply(w, show_node_numbers=True, show_element_numbers=True)
            mesh = w.project.fem_mesh
            nodes, elements = w.canvas._mesh_numbers    # ONE item each
            assert nodes.texts == [str(n.id) for n in mesh.nodes]
            assert elements.texts == [str(e.id) for e in mesh.elements]
            i = 7
            assert (elements._x[i], elements._y[i]) == \
                mesh.elements[i].centroid(mesh)

    def test_one_that_does_not_fit_is_not_drawn_and_it_is_said(self):
        with _window() as w:
            bare = _image(w)
            w.canvas.scale(0.02, 0.02)
            w.canvas.refresh_scene()    # which gives the scene more room
            far = _image(w)
            _apply(w, show_node_numbers=True, show_element_numbers=True)
            assert _image(w) == far
            assert "zoom" in w.ogr_status.currentMessage()
            w.canvas.zoom_all()
            assert _image(w) != bare
            w.ogr_status.clearMessage()
            _apply(w, show_node_numbers=True, show_element_numbers=True)
            assert "zoom" not in w.ogr_status.currentMessage()


class TestTheBoundaryConditions:

    def _items(self, project, **what):
        from ogr_gui.canvas.mesh_items import condition_items
        return condition_items(project, **what)

    def test_a_mark_for_each_node_and_an_arrow_into_the_ground(self):
        with _window() as w:
            p = w.project
            marks = self._items(p, values=False)
            assert len(marks) == len(p.seepage_bcs.nodes) + 1
            tips = [m.toolTip() for m in marks]
            assert "Total Head = 20" in tips and "Unknown (P=0 or Q=0)" in tips
            assert tips[-1] == "Infiltration = 0.25"
            # on the crest: from above, down to the segment
            box = marks[-1].path().boundingRect()
            assert box.top() < -15 and abs(box.bottom()) < 1e-6
            p.seepage_bcs.segments[0].q = -0.25     # it goes out
            p.seepage_bcs.segments[0].node_a, p.seepage_bcs.segments[0]\
                .node_b = (p.seepage_bcs.segments[0].node_b,
                           p.seepage_bcs.segments[0].node_a)
            out = self._items(p, values=False)[-1].path()
            assert out.elementAt(0).y == 0.0 and out.elementAt(1).y < -15

    def test_the_values_are_of_those_that_have_one(self):
        with _window() as w:
            (texts,) = self._items(w.project, marks=False)
            heads = [b for b in w.project.seepage_bcs.nodes
                     if b.bc_type.value == "total_head"]
            assert texts.texts == ["20"] * len(heads) + ["0.25"]

    def test_without_any_they_are_the_ones_a_run_would_use(self):
        with _window() as w:
            p = w.project
            p.seepage_bcs = None
            tips = {m.toolTip() for m in self._items(p, values=False)}
            assert tips == {"Unknown (P=0 or Q=0)", "Nodal Flow Rate = 0"}
            p.fem_mesh = None
            assert self._items(p) == []


class TestTheRest:

    def test_the_values_of_the_pressure_grid_and_not_its_points(self):
        from PySide6.QtWidgets import QGraphicsPolygonItem
        with _window() as w:
            def drawn():
                items = [i for i in w.canvas.scene().items()
                         if i.zValue() == 18]
                return (sum(isinstance(i, QGraphicsPolygonItem)
                            for i in items),
                        [i.text() for i in items
                         if isinstance(i, QGraphicsSimpleTextItem)])
            assert drawn() == (1, ["20"])
            _apply(w, show_water_pressure_grid=False)
            assert drawn() == (1, [])

    def test_a_label_is_in_pixels(self):
        from ogr_gui.canvas import CanvasView
        QApplication.instance() or QApplication([])
        item = CanvasView._pixel_label("20", 1.0, 2.0, "#000000")
        from PySide6.QtGui import QTransform
        sizes = [item.deviceTransform(QTransform.fromScale(k, -k)).mapRect(
            item.boundingRect()).height() for k in (1.0, 500.0)]
        assert abs(sizes[0] - sizes[1]) < 1e-6

    def test_a_support_without_its_plates_is_its_axis(self):
        from ogr_core.geometry import Vertex
        from ogr_core.support import SupportInstance
        from ogr_gui.canvas.graphics_items import SupportItem
        QApplication.instance() or QApplication([])
        s = SupportInstance(type_id="soil_nail", head=Vertex(30, 20),
                            tail=Vertex(18, 16))
        assert SupportItem(s, plates=False).path().elementCount() == 2
        assert SupportItem(s).path().elementCount() == 8

    def test_the_last_vertex_says_where_it_is(self):
        with _window() as w:
            _apply(w, show_coordinates_last_vertex=True)
            w.canvas._draw_points = [(10.0, 10.0), (20.5, 12.25)]
            w.canvas._update_draw_preview()
            said = [i.text() for i in w.canvas._draw_preview_items
                    if isinstance(i, QGraphicsSimpleTextItem)]
            assert said == ["(20.500, 12.250)"]
            assert math.isclose(w.canvas._draw_preview_items[-1].x(), 20.5)
            w.canvas._draw_points = []
