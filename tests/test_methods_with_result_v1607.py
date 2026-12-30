# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""A run where only some methods solved says so (v0.1.607, D508).

Invariant: the window shows the FIRST method of a run, and when that method
has no critical surface and others do, the panel and the status bar name the
others with their number. «No valid failure surface found» is only said when
no method found one. The results file is of the method shown, and is written
in every case: it used to be skipped, which left on disk the file of an
earlier run.

One small run (27 circles, two methods), shared. The method with no critical
surface is that run's Bishop with its valid surfaces taken out: same class,
same invalid evaluations, ``critical`` None.
"""

import copy
import tempfile
from pathlib import Path

_RUN: dict = {}
_FIRST, _SECOND = "bishop_simplified", "janbu_simplified"


def _run():
    if not _RUN:
        from examples.quick_slope import build_demo_slope
        from ogr_slip2d.analysis_runner import run_analysis
        p = build_demo_slope()
        s = p.settings.search
        s.grid_nx = s.grid_ny = 2
        s.radius_increment = 2
        p.settings.advanced.parallel_search = False
        _RUN.update(run_analysis(p, [_FIRST, _SECOND]).results)
    return dict(_RUN)


def _without_critical(result):
    r = copy.copy(result)
    r.evaluations = [e for e in r.evaluations if not e.is_valid]
    r.valid_count = 0
    assert r.evaluations and r.critical is None
    return r


def _window():
    from PySide6.QtWidgets import QApplication
    from ogr_gui.i18n import current_language
    from ogr_gui.main_window import MainWindow
    QApplication.instance() or QApplication([])
    assert current_language() == "en"
    w = MainWindow()
    w.act_load_demo()
    w.project.is_dirty = False
    return w


def _done(w):
    w.project.is_dirty = False
    w.close()
    w.deleteLater()


class TestOnlyAnotherMethodSolved:

    def test_the_panel_and_the_bar_name_it_with_its_number(self):
        run = _run()
        number = "%.3f" % run[_SECOND].critical.fos
        run[_FIRST] = _without_critical(run[_FIRST])
        w = _window()
        try:
            w._on_compute_done(run)
            said = w.ogr_status.currentMessage()
            assert "No valid failure surface found" not in said, said
            dock = w.results_dock
            assert "No valid surfaces found" in dock.header_label.text()
            assert dock.others_label.isVisibleTo(dock)
            for text in (said, dock.others_label.text()):
                assert "Janbu" in text and number in text, text
                assert "Interpret" in text and "Critical FoS" in text, text
            assert "Bishop" in said, said
            # the first method is still the one shown
            assert w.last_search_result is run[_FIRST]
        finally:
            _done(w)

    def test_an_agents_run_says_it_too(self):
        from ogr_gui.agent_bridge import WindowHost
        run = _run()
        run[_FIRST] = _without_critical(run[_FIRST])
        w = _window()
        try:
            WindowHost(w).show_analysis(run)
            dock = w.results_dock
            assert dock.others_label.isVisibleTo(dock)
            assert "Janbu" in dock.others_label.text()
        finally:
            _done(w)

    def test_a_design_standard_changes_the_name_of_the_number(self):
        from types import SimpleNamespace
        from ogr_gui.reported_quantity import other_methods_line
        run = _run()
        run[_FIRST] = _without_critical(run[_FIRST])
        line = other_methods_line(run, run[_FIRST],
                                  SimpleNamespace(applied=True))
        assert "Over-design factor" in line and "FoS" not in line, line

    def test_the_line_goes_with_the_next_run(self):
        run = _run()
        bad = dict(run)
        bad[_FIRST] = _without_critical(run[_FIRST])
        w = _window()
        try:
            dock = w.results_dock
            w._on_compute_done(bad)
            assert dock.others_label.isVisibleTo(dock)
            w._on_compute_done(run)
            assert not dock.others_label.isVisibleTo(dock)
            assert "2 methods computed" in w.ogr_status.currentMessage()
        finally:
            _done(w)


class TestNoMethodSolved:

    def test_only_then_is_it_said_of_the_run(self):
        run = {k: _without_critical(r) for k, r in _run().items()}
        w = _window()
        try:
            w._on_compute_done(run)
            assert ("No valid failure surface found"
                    in w.ogr_status.currentMessage())
            dock = w.results_dock
            assert not dock.others_label.isVisibleTo(dock)
        finally:
            _done(w)


    def test_a_run_of_no_method_leaves_no_earlier_result(self):
        """v0.1.609 -- the panel kept the previous run's."""
        bad = _run()
        bad[_FIRST] = _without_critical(bad[_FIRST])
        w = _window()
        try:
            w._on_compute_done(bad)
            w._on_compute_done({})
            dock = w.results_dock
            assert dock.header_label.text() == "No results yet."
            assert not dock.others_label.isVisibleTo(dock)
            assert w._results_model_hash is None
        finally:
            _done(w)


class TestTheResultsFile:

    def test_it_is_written_and_is_of_the_method_shown(self):
        from ogr_api.results_file import file_meta
        from ogr_core.project import save_results
        run = _run()
        run[_FIRST] = _without_critical(run[_FIRST])
        w = _window()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "model.h5"
                path.write_bytes(b"an earlier run")
                w.project.results_path = path
                w._on_compute_done(run)
                w._wait_results_writer()
                ref = Path(tmp) / "ref.h5"
                save_results(ref, run[_FIRST], project_id=w.project.id,
                             extra_meta=file_meta(w._results_model_hash))
                assert path.read_bytes() == ref.read_bytes()
        finally:
            _done(w)
