# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""An open Interpret and a newer Compute (v0.1.594, D505).

Invariants:

* the notice asks for what is missing: «compute again» while the model has
  no newer run, and the newer run once there is one. It said «compute again»
  just after computing;
* a window keeps the run it was opened on until the user loads another
  (D419): two runs can be compared side by side;
* loading shows the newer run on every part of the window, keeps the view,
  and leaves nothing of a surface of the earlier run.

On 0.1.593 every test fails but ``test_the_model_changed_and_nothing_computed``
and ``test_undoing_the_edit_takes_it_away``, which keep what D419 did.
"""
from __future__ import annotations

import os
import sys
from contextlib import contextmanager
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).parent))

from PySide6.QtWidgets import QApplication  # noqa: E402


def _project():
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.materials import Material, MohrCoulomb
    from ogr_core.project import Project
    p = Project(name="d505")
    p.add_material(Material(
        name="soil", strength=MohrCoulomb(cohesion=10.0, friction_angle=25.0),
        unit_weight=19.0))
    p.add_boundary(Boundary(
        polyline=Polyline([Vertex(*v) for v in (
            (0, 0), (60, 0), (60, 20), (35, 20), (15, 10), (0, 10))],
            closed=True),
        btype=BoundaryType.EXTERNAL))
    s = p.settings.search
    s.surface_type, s.search_method = "circular", "grid"
    s.grid_x_min, s.grid_x_max, s.grid_y_min, s.grid_y_max = 12, 28, 26, 40
    s.grid_nx = s.grid_ny = 3
    s.radius_increment = 4
    return p


def _compute(w, methods):
    from ogr_gui.main_window import _ComputeWorker
    errors: list = []
    w.worker = _ComputeWorker(w.project, list(methods))
    w.worker.failed.connect(errors.append)
    w.worker.run()
    assert not errors, errors
    w._on_compute_done(w.worker.results)


@contextmanager
def _windows(methods=("bishop_simplified",)):
    """A main window with a run, and an Interpret opened on it."""
    from ogr_gui.main_window import MainWindow
    QApplication.instance() or QApplication([])
    w = MainWindow()
    try:
        w._attach_project(_project())
        _compute(w, methods)
        w.act_interpret()
        yield w, w.interpret_windows[-1]
    finally:
        for win in list(w.interpret_windows):
            win.close()
        w.project.is_dirty = False
        w.close()


def _edit(w, unit_weight=21.0):
    w.project.materials[0].unit_weight = unit_weight
    w._check_results_stale()


def _accepting(act):
    """``act()`` with its form accepted as it opens: a modal form has nobody
    to press OK here."""
    from PySide6.QtWidgets import QDialog
    before = QDialog.exec
    QDialog.exec = lambda dlg: QDialog.Accepted
    try:
        return act()
    finally:
        QDialog.exec = before


def _notice(win):
    lab = win.summary_dock.stale_label
    return None if lab.isHidden() else lab.text()


class TestTheNotice:

    def test_up_to_date_says_nothing(self):
        with _windows() as (w, win):
            w._check_results_stale()
            assert _notice(win) is None
            assert not win._act_load_latest.isEnabled()
            assert win._act_load_latest.statusTip()

    def test_the_model_changed_and_nothing_computed(self):
        with _windows() as (w, win):
            _edit(w)
            assert "compute again" in _notice(win)

    def test_a_newer_run_is_said_and_offered(self):
        with _windows() as (w, win):
            old = win.search_result
            _edit(w)
            _compute(w, ("spencer",))
            assert w._stale_timer.isActive(), "the run itself tells it"
            w._check_results_stale()
            assert "more recent" in _notice(win)
            assert "compute again" not in _notice(win)
            assert not win.summary_dock.btn_load_latest.isHidden()
            assert win._act_load_latest.isEnabled()
            # D419: nothing is loaded by itself
            assert win.search_result is old
            assert list(win.results_by_method) == ["bishop_simplified"]

    def test_undoing_the_edit_takes_it_away(self):
        with _windows() as (w, win):
            _edit(w)
            assert _notice(win)
            _compute(w, ("bishop_simplified",))
            _edit(w, 19.0)
            assert _notice(win) is None

    def test_a_window_of_another_project_is_not_offered_it(self):
        with _windows() as (w, win):
            w.project.is_dirty = False
            w._attach_project(_project())
            _edit(w)
            _compute(w, ("spencer",))
            w._check_results_stale()
            assert win._newer_run() is None
            assert not win._act_load_latest.isEnabled()

    def test_an_agents_run_is_offered_too(self):
        from ogr_gui.agent_bridge import WindowHost
        with _windows() as (w, win):
            _edit(w)
            before = dict(w.last_search_results)
            _compute(w, ("spencer",))
            agents = dict(w.last_search_results)
            w.last_search_results = before
            assert win._newer_run() is None
            w._stale_timer.stop()
            WindowHost(w).show_analysis(agents)
            assert w._stale_timer.isActive()
            assert win._newer_run() is not None


class TestLoading:

    def test_the_whole_window_shows_the_new_run(self):
        with _windows() as (w, win):
            _edit(w)
            _compute(w, ("spencer", "bishop_simplified"))
            w._check_results_stale()
            win.summary_dock.btn_load_latest.click()
            new = w.last_search_results
            assert win.results_by_method.keys() == new.keys()
            # the method it was on, not the first of the new run
            assert win.search_result is new["bishop_simplified"]
            assert win.cb_method.currentData() == "bishop_simplified"
            assert win.cb_method.count() == 2
            assert _notice(win) is None
            assert not win._act_load_latest.isEnabled()
            fos = "%.3f" % new["bishop_simplified"].critical.fos
            assert fos in win.summary_dock.label.text()
            assert win.results_dock.table.item(0, 1).text().startswith(
                fos[:4])

    def test_a_method_the_new_run_lacks(self):
        with _windows(("bishop_simplified", "spencer")) as (w, win):
            win.cb_method.setCurrentIndex(win.cb_method.findData("spencer"))
            _edit(w)
            _compute(w, ("bishop_simplified",))
            win.load_latest_run()
            assert win.search_result \
                is w.last_search_results["bishop_simplified"]
            assert "Bishop" in win.lbl_algorithm.text()

    def test_the_view_stays_and_the_surfaces_go(self):
        with _windows() as (w, win):
            win._on_surface_picked(0)
            win._commit_query(win.search_result.critical)
            win._act_show_slices.setChecked(True)
            win.canvas.zoom_by(2.0)
            zoom = win.canvas.transform().m11()
            chart = _accepting(win._graph_sf_along_slope)
            assert chart in win._chart_windows and not chart.isHidden()
            _edit(w)
            _compute(w, ("bishop_simplified",))
            win.load_latest_run()
            assert abs(win.canvas.transform().m11() - zoom) < 1e-12
            assert win._act_show_slices.isChecked()
            assert win._selected_result is None and not win._queries()
            assert win._query_target() is win.search_result.critical
            assert chart.isHidden()

    def test_nothing_of_a_slice_of_the_earlier_run_stays(self):
        """v0.1.597 -- its force arrows and its slice lines did."""
        with _windows() as (w, win):
            win._act_show_slices.setChecked(True)
            old = win.search_result.critical
            win.slice_dock.show_slice(old.slices[3], old)
            win._highlight_slice(old.slices[3], old)
            # a run that replaces the result with no edit, so that nothing
            # rebuilds the scene (as Optimize Surfaces does)
            _compute(w, ("bishop_simplified",))
            new = w.last_search_results["bishop_simplified"]
            other = max(new.valid(), key=lambda r: r.fos)
            new.evaluations = [other]
            w._check_results_stale()
            # the same model: said all the same
            assert "more recent" in _notice(win)
            win.load_latest_run()
            items = win.canvas.scene().items()
            assert not [i for i in items
                        if getattr(i, "_is_slice_highlight", False)]
            assert win.slice_dock.current() == (None, None)
            xs = {round(i.line().x1(), 6) for i in items
                  if getattr(i, "_is_slice_line", False)}
            want = win.search_result.critical
            assert want is other
            edges = {round(s.base_x_left, 6) for s in want.slices}
            assert xs and edges <= xs, (sorted(edges)[:3], sorted(xs)[:3])

    def test_the_groundwater_entries_follow_the_field(self):
        with _windows() as (w, win):
            assert not win._act_gw_iter.isEnabled()
            _edit(w)
            _compute(w, ("bishop_simplified",))
            w.project.seepage_result = object()
            try:
                win._gate_groundwater()
                assert win._act_gw_iter.isEnabled()
                w.project.seepage_result = None
                win.load_latest_run()
                assert not win._act_gw_iter.isEnabled()
            finally:
                w.project.seepage_result = None

    def test_nothing_newer_is_nothing_done(self):
        with _windows() as (w, win):
            old = win.search_result
            win.load_latest_run()
            assert win.search_result is old
