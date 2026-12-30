# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
v0.1.636 (D560) — the results file beside the project is of the result shown,
whoever computed it, and says of which model it is.

WHAT INVARIANT THIS PROTECTS.

Only a Compute of the window wrote ``model.h5``. An agent's analysis shown in
the window, and Optimize Surfaces, changed the result and left the file of
the run before: with OGR 0.1.611, 2.4977 in the window and 1.0928 in the
file, and 1.1101 against 1.2907. Nothing in the file told: it carried no
fingerprint of the model.

1. **The file is the result shown**, after a Compute, after an agent's
   analysis in the window and after Optimize Surfaces: the lowest factor of
   its surfaces is the one of the window.
2. **An agent without a window writes it too** (the owner's decision,
   2026-12-30), when the project is saved and the model is still the one
   analysed; a file that cannot be written does not fail the analysis.
3. **It says of which model it is:** the fingerprint of the model as the
   run STARTED (D362), and the version of the program. After an edit the
   fingerprint is not the model's.
4. **A project never saved writes nothing**, and nothing fails.

The numbers compared come from the results themselves: what is tested is
that two places say the same, not what the factor is.
"""
from __future__ import annotations

import contextlib
import copy
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

_M = "bishop_simplified"
_RUNS = {}


def _project(cohesion=None):
    from ogr_core.project.demo import build_demo_project
    p = build_demo_project()
    s = p.settings.search
    s.grid_nx = s.grid_ny = 2
    s.radius_increment = 2
    p.settings.advanced.parallel_search = False
    p.settings.methods.enabled_methods = [_M]
    if cohesion is not None:
        _strengthen(p, cohesion)
    return p


def _strengthen(p, cohesion):
    for m in p.materials:
        m.strength.params["cohesion"] = cohesion


def _run(cohesion=None):
    """The run of the demo, once per strength for the whole file."""
    if cohesion not in _RUNS:
        from ogr_slip2d.analysis_runner import run_analysis
        _RUNS[cohesion] = run_analysis(_project(cohesion), [_M]).results
    return copy.copy(_RUNS[cohesion])


@contextlib.contextmanager
def _window(project=None):
    from PySide6.QtWidgets import QApplication
    from ogr_gui.main_window import MainWindow
    QApplication.instance() or QApplication([])
    w = MainWindow()
    try:
        w._attach_project(project or _project())
        yield w
    finally:
        w.project.is_dirty = False
        w.close()
        w.deleteLater()


def _meta(path) -> dict:
    from ogr_core.project.results_io import load_summary
    return load_summary(path)["meta"]


def _is_of(path, result) -> bool:
    """Whether the file holds the factors of ``result``, one by one."""
    import math
    from ogr_core.project.results_io import load_summary
    there = [None if math.isnan(f) else float(f)
             for f in load_summary(path)["fos_array"]]
    assert any(f is not None for f in there)
    return there == [float(r.fos) if r.is_valid else None
                     for r in result.evaluations]


# ======================================================================
class TestTheFileIsTheResultShown:
    """Invariant 1."""

    def test_after_an_agents_analysis(self):
        from ogr_gui.agent_bridge import WindowHost
        with tempfile.TemporaryDirectory() as tmp, _window() as w:
            path = w.project.results_path = Path(tmp) / "model.h5"
            w._on_compute_done(_run())
            before = w.last_search_result
            assert _is_of(path, before)
            _strengthen(w.project, 40.0)
            WindowHost(w).show_analysis(_run(40.0))
            w._wait_results_writer()
            shown = w.last_search_result
            assert shown.critical.fos - before.critical.fos > 0.1
            assert _is_of(path, shown)

    def test_after_optimize_surfaces(self):
        import test_optimize_wiring_v1104 as ow
        from PySide6.QtWidgets import QInputDialog
        from ogr_slip2d.analysis_runner import build_search
        p = ow._slope()
        sr = build_search(p, _M).run(p)
        raw = QInputDialog.getInt
        QInputDialog.getInt = staticmethod(
            lambda *a, **k: (ow._MAX_ITERATIONS, True))
        try:
            with tempfile.TemporaryDirectory() as tmp, _window(p) as w:
                path = w.project.results_path = Path(tmp) / "model.h5"
                w._on_compute_done({_M: sr})
                w._optimize_surfaces()
                w._wait_results_writer()
                new = w.last_search_results[_M]
                assert new.optimized is not None
                assert new.critical.fos < sr.critical.fos
                assert _is_of(path, new)
        finally:
            QInputDialog.getInt = raw


class TestItSaysOfWhichModel:
    """Invariant 3."""

    def test_the_fingerprint_and_the_version(self):
        import ogr_slip2d
        from ogr_api.snapshot import model_hash
        with tempfile.TemporaryDirectory() as tmp, _window() as w:
            path = w.project.results_path = Path(tmp) / "model.h5"
            started = model_hash(w.project)
            w._on_compute_done(_run(), started)
            meta = _meta(path)
            assert meta["model_hash"] == started
            assert meta["program_version"] == ogr_slip2d.__version__
            assert meta["project_id"] == w.project.id
            assert meta["method"] == _M
            _strengthen(w.project, 40.0)
            assert meta["model_hash"] != model_hash(w.project)

    def test_it_is_of_the_model_as_the_run_started(self):
        """An edit that got in while it ran (D362)."""
        with tempfile.TemporaryDirectory() as tmp, _window() as w:
            path = w.project.results_path = Path(tmp) / "model.h5"
            w._on_compute_done(_run(), "the model as it was")
            assert _meta(path)["model_hash"] == "the model as it was"


class TestAProjectNeverSaved:
    """Invariant 4."""

    def test_nothing_is_written(self):
        from ogr_gui.agent_bridge import WindowHost
        import ogr_api.results_file as rf
        real, calls = rf.write_results, []
        rf.write_results = lambda *a, **k: calls.append(a)
        try:
            with _window() as w:
                assert w.project.results_path is None
                w._on_compute_done(_run())
                WindowHost(w).show_analysis(_run())
                w._wait_results_writer()
        finally:
            rf.write_results = real
        assert calls == []


# ======================================================================
@contextlib.contextmanager
def _workspace(folder, *, saved=True):
    from ogr_api.workspace import Workspace
    ws = Workspace()
    try:
        p = _project()
        if saved:
            p.save(Path(folder) / "model.ogr")
        yield ws, ws.add(p)
    finally:
        ws.shutdown()


class TestAnAgentWithoutAWindow:
    """Invariant 2, through the job of ``analysis_run``."""

    def test_the_file_is_the_run_it_answered(self):
        from ogr_api import call
        from ogr_api.snapshot import model_hash
        with tempfile.TemporaryDirectory() as tmp:
            with _workspace(tmp) as (ws, handle):
                path = Path(tmp) / "model.h5"
                path.write_bytes(b"an earlier run")
                out = call(ws, "analysis_run",
                           project_id=handle.id, wait_seconds=120)
                assert out["state"] == "done", out
                assert out["results_file"] == str(path)
                res = handle.results[out["result_id"]]
                assert _is_of(path, res.payload()["results"][_M])
                assert _meta(path)["model_hash"] == model_hash(handle.project)
                assert not list(Path(tmp).glob("*.tmp"))


class TestWhatTheAgentsFileWaitsFor:
    """Invariant 2, without a process: the finisher alone."""

    def _finish(self, tmp, *, saved=True, changed=False, window=False,
                broken=False):
        from types import SimpleNamespace
        from ogr_api.ops.analysis import _finish_analysis
        from ogr_api.snapshot import model_hash
        with _workspace(tmp, saved=saved) as (ws, handle):
            made = Path(tmp) / "job.h5"
            if not broken:
                made.write_bytes(b"this run")
            if window:
                ws.host = SimpleNamespace(handle_id=handle.id,
                                          show_analysis=lambda *a: None)
            job = SimpleNamespace(
                id="j", result_id=None, results_file=made,
                model_hash=("another" if changed
                            else model_hash(handle.project)),
                load_results=lambda: {"results": {}},
                status=lambda: {"results_file_error": "OSError: disk full"}
                if broken else {})
            return _finish_analysis(ws, job, handle, {})

    def test_it_is_put_beside_the_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = self._finish(tmp)
            assert out == {"results_file": str(Path(tmp) / "model.h5")}
            assert (Path(tmp) / "model.h5").read_bytes() == b"this run"

    def test_not_of_a_model_that_changed(self):
        with tempfile.TemporaryDirectory() as tmp:
            assert self._finish(tmp, changed=True) == {}
            assert not (Path(tmp) / "model.h5").exists()

    def test_not_of_a_project_never_saved(self):
        with tempfile.TemporaryDirectory() as tmp:
            assert self._finish(tmp, saved=False) == {}

    def test_the_window_writes_its_own(self):
        with tempfile.TemporaryDirectory() as tmp:
            assert self._finish(tmp, window=True) == {
                "shown_in_window": True}
            assert not (Path(tmp) / "model.h5").exists()

    def test_a_failure_is_said_and_the_earlier_file_kept(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "model.h5").write_bytes(b"an earlier run")
            out = self._finish(tmp, broken=True)
            assert out == {"results_file_error": "OSError: disk full"}
            assert (Path(tmp) / "model.h5").read_bytes() == b"an earlier run"
