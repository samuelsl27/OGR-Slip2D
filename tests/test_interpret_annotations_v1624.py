# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
Annotating the figure from Interpret (spec 012, RF-5).

INVARIANT.

* Interpret offers the modeller's drawing tools. What they draw is ONE layer
  with ONE history: it shows in both windows, is a step the modeller undoes,
  is saved with the project, and marks no result as of an earlier model.
* An event that leaves the results of the model (an annotation undone) leaves
  the surfaces drawn; an edit of the model does not bring them.
* The methods table and the factor's label read the RESULTS: they stay in the
  window, go nowhere near the ``.ogr``, say the numbers of the run, and are
  dragged where one wants them.
* A window whose model the modeller has closed writes in no other model.
* SNAP, ORTHO and OSNAP on the status bar are the canvas's own settings.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtWidgets import (QApplication, QGraphicsItem,  # noqa: E402
                               QGraphicsTextItem)

_RESULTS: dict = {}


class _Windows:
    """The main window and an Interpret of it, on the demo with two methods."""

    def __init__(self, lang="en", prepare=None):
        self.lang, self.prepare = lang, prepare

    def __enter__(self):
        from ogr_core.project.demo import build_demo_project
        from ogr_gui.i18n import current_language, set_language
        from ogr_gui.main_window import MainWindow
        from ogr_slip2d.analysis_runner import run_analysis
        QApplication.instance() or QApplication([])
        self.was = current_language()
        set_language(self.lang)
        w = self.main = MainWindow()
        p = self.project = build_demo_project()
        p.settings.search.grid_nx = p.settings.search.grid_ny = 3
        p.settings.search.radius_increment = 3
        if self.prepare is not None:
            self.prepare(p)
        w._attach_project(p)
        if not _RESULTS:
            _RESULTS.update(run_analysis(
                p, ["bishop_simplified", "ordinary_fellenius"]).results)
        w._on_compute_done(dict(_RESULTS))
        w.act_interpret()
        i = self.interpret = w.interpret_windows[-1]
        i.resize(1200, 800)
        i.show()
        QApplication.processEvents()
        i.canvas.zoom_all()
        for word in ("SNAP", "ORTHO", "OSNAP"):
            i.indicators.set_state(word, False)
        p.is_dirty = False
        return self

    def __exit__(self, *exc):
        from ogr_gui.i18n import set_language
        self.interpret.close()
        self.main.project.is_dirty = False
        self.main.close()
        self.main.deleteLater()
        QApplication.processEvents()
        set_language(self.was)
        return False


def _entry(w, *path):
    acts = w.menuBar().actions()
    for name in path[:-1]:
        acts = next(a for a in acts if a.text() == name).menu().actions()
    return next(a for a in acts if a.text() == path[-1])


def _click(canvas, *points):
    from PySide6.QtTest import QTest
    for x, y in points:
        QTest.mouseClick(canvas.viewport(), Qt.LeftButton, Qt.NoModifier,
                         QPoint(x, y))
    QApplication.processEvents()


def _boxes(w) -> dict:
    return {i._note_key: i for i in w.canvas.scene().items()
            if getattr(i, "_is_note_box", False)}


def _text(box) -> str:
    return next(c for c in box.childItems()
                if isinstance(c, QGraphicsTextItem)).toPlainText()


def _surfaces(canvas) -> int:
    return len(canvas._result_items)


class TestTheModellersTools:
    def test_a_line_is_in_both_windows_undone_and_saved(self):
        from ogr_core.project import Project
        with _Windows() as t:
            i, w, p = t.interpret, t.main, t.project
            before = len(p.annotations)
            drawn = _surfaces(i.canvas)
            assert drawn > 0
            shown = {c: len(c._annotation_items) for c in (i.canvas, w.canvas)}
            _entry(i, "Tools", "Draw", "Line").trigger()
            _click(i.canvas, (300, 300), (500, 350))
            assert len(p.annotations) == before + 1
            assert "Added" in i.statusBar().currentMessage()
            for c, n in shown.items():
                assert len(c._annotation_items) > n
            # nothing of the results is of an earlier model
            assert i.results_are_current()
            assert not i.summary_dock.btn_load_latest.isVisible()
            assert p.is_dirty
            data = json.loads(json.dumps(p.to_dict()))
            assert len(Project.from_dict(data).annotations) == before + 1
            # undone from Interpret's own menu, which is the modeller's
            undo = w._actions["undo"]
            edit = _entry(i, "Edit").menu()
            assert undo in edit.actions() and undo.text() != "Undo"
            undo.trigger()
            QApplication.processEvents()
            assert len(p.annotations) == before
            for c, n in shown.items():
                assert len(c._annotation_items) == n
            assert _surfaces(i.canvas) == drawn, "the surfaces went"

    def test_an_edit_of_the_model_does_not_bring_the_result_back(self):
        with _Windows() as t:
            i, p = t.interpret, t.project
            p.materials[0].unit_weight += 1.0
            p._notify("material_modified")
            QApplication.processEvents()
            assert not i.results_are_current()
            assert _surfaces(i.canvas) == 0

    def test_drawn_in_the_modeller_seen_in_interpret(self):
        from ogr_core.annotations import AnnotationKind
        with _Windows() as t:
            n = len(t.interpret.canvas._annotation_items)
            t.main._on_annotation_drawn(AnnotationKind.LINE,
                                        [(0.0, 0.0), (5.0, 5.0)])
            assert len(t.interpret.canvas._annotation_items) > n

    def test_every_tool_of_the_modeller_is_here(self):
        """The census: the kinds a mode draws, and the entries beside them."""
        from ogr_gui.canvas.tool_mode import ToolMode
        with _Windows() as t:
            entered = []
            t.interpret.canvas.tool_mode_changed.connect(entered.append)
            menus = [_entry(t.interpret, "Tools", m).menu().actions()
                     for m in ("Draw", "Dimensions")]
            for act in menus[0] + menus[1] + [
                    _entry(t.interpret, "Tools", "Add Axes")]:
                act.trigger()
            t.interpret.canvas.set_tool_mode(ToolMode.SELECT)
            assert {m for m in entered if m.is_drawing_annotation} == {
                m for m in ToolMode if m.is_drawing_annotation}
            here = [a.text() for a in
                    _entry(t.interpret, "Tools").menu().actions()]
            assert "Add Image..." in here and "Annotations" in here

    def test_hide_and_show(self):
        with _Windows() as t:
            i, p = t.interpret, t.project
            _entry(i, "Tools", "Draw", "Line").trigger()
            _click(i.canvas, (300, 300), (500, 350))
            _entry(i, "Tools", "Annotations", "Hide All Annotations").trigger()
            assert not any(a.style.visible for a in p.annotations)
            assert i.canvas._annotation_items == []
            _entry(i, "Tools", "Annotations", "Show All Annotations").trigger()
            assert i.canvas._annotation_items

    def test_not_in_another_model(self):
        """File > New leaves Interpret on the model it was opened on."""
        from ogr_core.annotations import AnnotationKind
        from ogr_core.project import Project
        from ogr_gui.canvas.tool_mode import ToolMode
        with _Windows() as t:
            other = Project("Another")
            t.main._attach_project(other)
            _entry(t.interpret, "Tools", "Draw", "Line").trigger()
            assert t.interpret.canvas.tool_mode is ToolMode.SELECT
            assert "model open" in t.interpret.statusBar().currentMessage()
            t.interpret._on_annotation_drawn(AnnotationKind.LINE,
                                             [(0.0, 0.0), (1.0, 1.0)])
            assert len(other.annotations) == 0

    def test_the_words_are_the_canvas_settings(self):
        with _Windows() as t:
            i = t.interpret
            for word, attr in (("SNAP", "snap"), ("ORTHO", "ortho"),
                               ("OSNAP", "osnap")):
                for on in (True, False, True):
                    i.indicators.set_state(word, on)
                    assert getattr(i.canvas.snap_settings, attr) is on
                i.canvas.snap_flag_changed.emit(attr, False)
                assert i.indicators.state(word) is False


class TestTheNoteBoxes:
    def test_the_table_says_every_method_and_is_not_saved(self):
        from ogr_gui.labels import method_name
        with _Windows() as t:
            i, p = t.interpret, t.project
            saved = json.dumps(p.to_dict(), default=str)
            table = _entry(i, "Tools", "Methods Table on the View")
            table.trigger()
            text = _text(_boxes(i)["table"])
            assert "Factor of safety" in text
            for mid, res in i.results_by_method.items():
                assert method_name(mid) in text
                assert "%.3f" % res.critical.fos in text
            assert json.dumps(p.to_dict(), default=str) == saved
            assert not p.is_dirty
            # it outlives a rebuild, and goes when unticked
            i.canvas.refresh_scene()
            QApplication.processEvents()
            assert "table" in _boxes(i)
            table.trigger()
            assert _boxes(i) == {}

    def test_dragged_with_the_mouse(self):
        from PySide6.QtTest import QTest
        with _Windows() as t:
            i = t.interpret
            _entry(i, "Tools", "Methods Table on the View").trigger()
            canvas, picked = i.canvas, []
            canvas.scene_clicked.connect(lambda x, y: picked.append(x))
            box = _boxes(i)["table"]
            a = canvas.mapFromScene(box.pos())
            b = a + QPoint(240, 130)
            vp = canvas.viewport()
            QTest.mousePress(vp, Qt.LeftButton, Qt.NoModifier, a)
            for k in range(1, 5):
                _move(vp, a + QPoint(60 * k, 130 * k // 4))
            QTest.mouseRelease(vp, Qt.LeftButton, Qt.NoModifier, b)
            at = canvas.mapFromScene(*i._methods_table_at)
            assert abs(at.x() - b.x()) <= 2 and abs(at.y() - b.y()) <= 2
            assert picked == [], "the drag was a click on the surface below"
            # and it stays there when the result is drawn again
            i._refresh_canvas_with_highlights()
            pos = _boxes(i)["table"].pos()
            assert (pos.x(), pos.y()) == i._methods_table_at

    def test_the_label_follows_the_critical_surface(self):
        with _Windows() as t:
            i = t.interpret
            _entry(i, "Tools", "Factor Label on Surface").trigger()
            seen = set()
            for mid, res in i.results_by_method.items():
                i._show_method(mid)
                text = _text(_boxes(i)[0])
                assert "%.3f" % res.critical.fos in text
                seen.add(text)
            assert len(seen) == 2
            # a second one on the same surface is refused, saying so
            _entry(i, "Tools", "Factor Label on Surface").trigger()
            assert len(i._factor_labels) == 1
            remove = _entry(i, "Tools", "Remove Factor Labels")
            assert remove.isEnabled()
            remove.trigger()
            assert _boxes(i) == {} and not remove.isEnabled()

    def test_the_label_of_a_chosen_surface_is_of_its_method(self):
        with _Windows() as t:
            i = t.interpret
            res = i.search_result
            other = next(e for e in res.evaluations
                         if e is not res.critical and e.slices
                         and e.is_valid)
            i._selected_result = other
            i._add_factor_label()
            i._selected_result = None
            i._refresh_canvas_with_highlights()
            assert "%.3f" % other.fos in _text(_boxes(i)[0])
            line = next(x for x in i.canvas.scene().items()
                        if getattr(x, "_note_line", None) == 0)
            s = other.slices[len(other.slices) // 2]
            assert abs(line.line().x1()
                       - (s.base_x_left + s.base_x_right) / 2.0) < 1e-9
            # the box dragged takes its end of the line, and not the other
            i.canvas.note_dragged.emit(0, 3.0, 4.0)
            assert (line.line().x2(), line.line().y2()) == (3.0, 4.0)
            assert i._factor_labels[0]["at"] == (3.0, 4.0)
            mids = list(i.results_by_method)
            i._show_method(mids[1])
            assert _boxes(i) == {}
            i._show_method(mids[0])
            assert 0 in _boxes(i)

    def test_the_boxes_keep_their_size_at_every_zoom(self):
        with _Windows() as t:
            i = t.interpret
            _entry(i, "Tools", "Methods Table on the View").trigger()
            box = _boxes(i)["table"]
            assert box.flags() & QGraphicsItem.ItemIgnoresTransformations

    def test_a_closed_window_keeps_no_surface(self):
        with _Windows() as t:
            t.interpret._add_factor_label()
            t.interpret.close()
            assert t.interpret._factor_labels == []

    def test_in_spanish(self):
        with _Windows("es") as t:
            i = t.interpret
            _entry(i, "Herramientas", "Tabla de métodos en la vista").trigger()
            text = _text(_boxes(i)["table"])
            assert "Factor de seguridad" in text and "Bishop" in text


def _move(vp, pos):
    """A move with the left button down: ``QTest.mouseMove`` sends none."""
    from PySide6.QtCore import QEvent, QPointF
    from PySide6.QtGui import QMouseEvent
    ev = QMouseEvent(QEvent.MouseMove, QPointF(pos),
                     QPointF(vp.mapToGlobal(pos)), Qt.NoButton, Qt.LeftButton,
                     Qt.NoModifier)
    QApplication.sendEvent(vp, ev)
