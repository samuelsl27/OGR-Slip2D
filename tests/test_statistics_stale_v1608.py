# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""Statistics of an earlier model say so (v0.1.608, D517).

Invariant: what shows a statistics run compares the model as that run
STARTED with the model of now, by the fingerprint the results panel uses
(D304). An edit an analysis reads brings the notice, undoing it takes it
away, an annotation brings nothing, and a new run is of the new model. It
holds for the statistics window (one already open too) and for the charts
and the critical probabilistic surface of Interpret.

One small run (48 circles, 8 samples and a sensitivity), shared by the
cases, each of which leaves the model as it found it.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import test_statistics_from_the_window_v1236 as W  # noqa: E402

_SHARED: dict = {}


def _computed():
    if "w" not in _SHARED:
        p = W._slope("d517")
        st = p.settings.statistics
        st.num_samples = 8
        st.sensitivity_analysis = True
        p.settings.advanced.parallel_search = False
        w = W._attached(p)
        w._compute_statistics()
        assert not w.shown_info, w.shown_info
        assert w._prob_result is not None and w._sens_result is not None
        _SHARED["w"] = w
    return _SHARED["w"]


def _edit(w, change, event="material_changed"):
    change(w.project)
    w.project._notify(event)
    assert w._stale_timer.isActive()    # the edit asks for the check
    w._stale_timer.stop()
    w._check_results_stale()


def _weight(value):
    def change(project):
        project.materials[0].unit_weight = value
    return change


def _says(widget):
    return widget.stale_label.isVisibleTo(widget)


class TestTheStatisticsWindow:

    def test_an_open_one_follows_the_model(self):
        w = _computed()
        win = w._stats_window
        assert not _says(win)
        try:
            _edit(w, _weight(21.0))
            assert _says(win)
            assert "compute them again" in win.stale_label.text()
        finally:
            _edit(w, _weight(19.0))
        assert not _says(win)

    def test_one_opened_after_the_edit_says_it_at_once(self):
        w = _computed()
        try:
            _edit(w, _weight(21.0))
            w._show_statistics()
            assert _says(w._stats_window)
        finally:
            _edit(w, _weight(19.0))
        assert not _says(w._stats_window)

    def test_a_deleted_variable(self):
        w = _computed()
        kept = list(w.project.random_variables)
        try:
            _edit(w, lambda p: p.random_variables.clear(), "changed")
            assert _says(w._stats_window)
        finally:
            _edit(w, lambda p: p.random_variables.extend(kept), "changed")
        assert not _says(w._stats_window)

    def test_an_annotation_is_not_another_model(self):
        from ogr_core.annotations import Annotation, AnnotationKind
        w = _computed()
        note = Annotation(kind=AnnotationKind.TEXT, points=[(5.0, 30.0)])
        try:
            _edit(w, lambda p: p.annotations.add(note), "changed")
            assert not _says(w._stats_window)
        finally:
            _edit(w, lambda p: p.annotations.remove(note.id), "changed")

    def test_a_new_run_is_of_the_new_model(self):
        """And the window of the earlier run keeps its own model."""
        w = _computed()
        earlier = w._stats_window
        state = (w._statistics_model_hash, w._prob_result, w._sens_result)
        try:
            _edit(w, _weight(21.0))
            w._compute_statistics()
            assert w._stats_window is not earlier
            assert not _says(w._stats_window)
            assert _says(earlier)
        finally:
            _edit(w, _weight(19.0))
            assert _says(w._stats_window) and not _says(earlier)
            (w._statistics_model_hash, w._prob_result,
             w._sens_result) = state
            w._stats_window.close()
            w._stats_window = earlier

    def test_another_project_forgets_the_run(self):
        w = W._attached(W._slope("other"))
        w._statistics_model_hash = "of another"
        w._attach_project(W._slope("next"))
        assert w._statistics_model_hash is None


class TestInterpret:

    def _open(self, w):
        from ogr_gui.interpret_window import InterpretWindow
        from ogr_slip2d.analysis_runner import run_analysis
        if "run" not in _SHARED:
            _SHARED["run"] = run_analysis(
                w.project, ["bishop_simplified"]).results
        iw = InterpretWindow(w.project, _SHARED["run"], w)
        iw._info = lambda *a, **_k: None
        w.interpret_windows.append(iw)
        return iw

    def _close(self, w, iw):
        w.interpret_windows.remove(iw)
        for chart in list(getattr(iw, "_chart_windows", ())):
            chart.close()
        iw.close()

    def test_its_statistics_charts(self):
        w = _computed()
        iw = self._open(w)
        try:
            iw._sensitivity_plot()
            iw._sensitivity_tornado()
            iw._convergence_plot()
            charts = list(iw._chart_windows)
            assert len(charts) == 3
            assert not any(_says(c) for c in charts)
            _edit(w, _weight(21.0))
            assert all(_says(c) for c in charts)
            iw._convergence_plot()
            assert _says(iw._chart_windows[-1])
            # a chart of the search is not one of the statistics
            iw._histogram()
            assert getattr(iw._chart_windows[-1], "stale_label", None) is None
        finally:
            _edit(w, _weight(19.0))
        try:
            assert not any(_says(c) for c in charts)
        finally:
            self._close(w, iw)

    def test_the_critical_probabilistic_surface(self):
        from types import SimpleNamespace as NS
        w = _computed()
        iw = self._open(w)
        cp = NS(probability_of_failure=0.25, reliability_index=0.7,
                surface=None, user_defined=False)
        iw._stat_results = lambda: (
            NS(ok=True, reported=NS(critical_probabilistic=cp)), None)
        try:
            iw._toggle_critical_prob(True)
            said = iw.statusBar().currentMessage()
            assert said.startswith("Critical probabilistic surface"), said
            notice = iw._statistics_overlay_label
            assert not notice.isVisibleTo(iw)
            # v0.1.609 -- the edit after ticking it, with no second click
            _edit(w, _weight(21.0))
            assert notice.isVisibleTo(iw)
            iw._toggle_critical_prob(False)
            assert not notice.isVisibleTo(iw)
            iw._toggle_critical_prob(True)
            assert notice.isVisibleTo(iw)
        finally:
            _edit(w, _weight(19.0))
        try:
            assert not notice.isVisibleTo(iw)
        finally:
            self._close(w, iw)

    def test_the_minima_of_the_statistics(self):
        """v0.1.609 -- drawn, and in the list to pick one of them."""
        from types import SimpleNamespace as NS
        w = _computed()
        iw = self._open(w)
        circle = {"type": "circle", "id": "m", "centre_x": 35.0,
                  "centre_y": 30.0, "radius": 16.0}
        iw._stat_results = lambda: (
            NS(ok=True, reported=NS(global_minima=[circle])), None)
        iw._refresh_canvas_with_highlights = lambda *a, **k: None
        try:
            iw._toggle_gm_surfaces(True)
            iw._pick_gm_surfaces()
            dlg = iw._pick_minima_dialog
            assert not _says(dlg)
            _edit(w, _weight(21.0))
            assert _says(dlg)
            assert iw._statistics_overlay_label.isVisibleTo(iw)
        finally:
            _edit(w, _weight(19.0))
            iw._pick_minima_dialog.close()
            self._close(w, iw)

    def test_another_projects_statistics_are_not_shown(self):
        """v0.1.609 -- an Interpret left open over an Open."""
        w = W._attached(W._slope("first"))
        iw = self._open(w)
        try:
            w._prob_result = w._sens_result = object()
            assert iw._stat_results()[0] is w._prob_result
            w._attach_project(W._slope("second"))
            w._prob_result = w._sens_result = object()
            assert iw._stat_results() == (None, None)
            iw.refresh_statistics_gates()
            assert not iw._act_conv_plot.isEnabled()
            assert not iw._act_sens_plot.isEnabled()
        finally:
            w._prob_result = w._sens_result = None
            self._close(w, iw)
