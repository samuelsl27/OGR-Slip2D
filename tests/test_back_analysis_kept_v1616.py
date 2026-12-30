# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""The result of a back analysis can be read again, and says its unit
(v0.1.616, D527).

**The invariants**

1. What *Back Analysis of Support Force* found is a line of *Analysis Notes*,
   the first of its section, word for word the one of the status bar. It was
   on the status bar alone, for 15 seconds: a result nobody could read again
   without computing it again. A run that found no force adds no such line.
   Its own notes follow it, the one of an inadmissible surface that governs
   (v0.1.634) among them.
2. Interpret says its two forces in the project's units and names the unit.
   They were bare numbers, in SI whatever the project was in.

The conversion is checked against the definition of the pound-force
(4.4482216152605 N) and of the foot (0.3048 m), not against the program's
own table.
"""
from __future__ import annotations

import os
import re

import test_interpret_back_analysis_v1440 as IB

#: lbf/ft in one kN/m
_LBS_FT = 1000.0 / 4.4482216152605 * 0.3048


def _result(found=True):
    from ogr_slip2d.back_analysis import (BackAnalysisResult,
                                          BackAnalysisSurfaceResult)
    if not found:
        return BackAnalysisResult(method_id="bishop_simplified",
                                  surfaces_analysed=5, critical=None)
    return BackAnalysisResult(
        method_id="bishop_simplified", surfaces_analysed=5,
        target_fos=1.3,
        critical=BackAnalysisSurfaceResult(
            active_force=100.0, passive_force=120.0, unsupported_fos=1.1))


def _main_window_run(res, system=None):
    """``(bar, notes, panel lines, said)`` of the window after a run that
    gave ``res``: faked, because what is tested is what the window keeps."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    IB._app()
    from PySide6.QtWidgets import QDialog

    import ogr_slip2d.analysis_runner as runner
    from ogr_gui.main_window import MainWindow
    w = MainWindow()
    w.act_load_demo()
    if system:
        w.project.settings.units.system_id = system
    said: list = []
    try:
        with IB._swapped(runner, "run_configured_back_analysis",
                         lambda project, **kw: (res, None, [])), \
                IB._swapped(QDialog, "exec",
                            lambda self: QDialog.DialogCode.Accepted), \
                IB._swapped(w, "_info", lambda text, *a: said.append(text)):
            w._back_analysis()
        bar = w.statusBar().currentMessage()
        w.statusBar().clearMessage()
        # read as the user reads it, with the status bar already empty
        w.act_analysis_notes()
        tree = w._analysis_notes_panel.tree
        shown = [tree.topLevelItem(i).child(j).text(0)
                 for i in range(tree.topLevelItemCount())
                 for j in range(tree.topLevelItem(i).childCount())]
        return bar, dict(w.last_task_notes), shown, said
    finally:
        panel = getattr(w, "_analysis_notes_panel", None)
        if panel is not None:
            panel.close()
        w.project.is_dirty = False
        w.close()
        w.deleteLater()


class TestTheResultIsKept:

    def test_it_is_the_first_note_and_the_same_text_as_the_bar(self):
        for code in ("en", "es"):
            with IB._language(code):
                bar, notes, shown, said = _main_window_run(_result())
                assert not said, said
                (_sub, lines), = notes["back_analysis"]
                assert "120.0 kN/m" in lines[0], lines
                assert bar.startswith(lines[0]), (bar, lines)
                assert lines[0] in shown, shown

    def test_a_run_without_a_force_adds_no_result(self):
        with IB._language("en"):
            _bar, notes, _shown, said = _main_window_run(_result(False))
            assert said, "the window says why there is no force"
            assert "back_analysis" not in notes or not any(
                "required force" in line
                for _sub, lines in notes["back_analysis"] for line in lines)

    def test_the_note_of_an_inadmissible_surface_that_governs(self):
        from ogr_slip2d import run_messages as RM
        res = _result()
        res.notes["inadmissible_governs"] = RM.run_note(
            RM.BACK_GOVERNED_BY_INADMISSIBLE)
        for code, word in (("en", "inadmissible"), ("es", "inadmisible")):
            with IB._language(code):
                _bar, notes, shown, _said = _main_window_run(res)
            (_sub, lines), = notes["back_analysis"]
            assert len(lines) == 2 and word in shown[-1], (lines, shown)

    def test_the_kept_line_is_in_the_projects_units(self):
        with IB._language("en"):
            _bar, notes, _shown, _said = _main_window_run(
                _result(), "imperial_psf")
        (_sub, lines), = notes["back_analysis"]
        assert "%.1f lbs/ft" % (120.0 * _LBS_FT) in lines[0], lines[0]


class TestInterpretSaysTheUnit:

    def _forces(self, system):
        # a run of its own: ``IB._run`` is that file's memo, and the units
        # are set before computing (a change makes the results stale)
        from ogr_gui.interpret_window import InterpretWindow
        from ogr_slip2d.analysis_runner import run_analysis
        IB._app()
        p = IB._grid_project(("janbu_simplified",))
        p.settings.units.system_id = system
        outcome = run_analysis(p)
        w = InterpretWindow(p, dict(outcome.results), None,
                            factor_report=outcome.factor_report)
        try:
            got = IB._ask(w, 1.5)
        finally:
            w.close()
            w.deleteLater()
        r = got.calls[0].result
        lines = [re.fullmatch(r"(\w+): ([0-9.]+) (\S+)", line)
                 for line in got.said[0].split("\n")]
        return r, {m[1]: (float(m[2]), m[3]) for m in lines if m}

    def test_si(self):
        with IB._language("en"):
            r, shown = self._forces("metric_kpa")
        assert shown["active"][1] == shown["passive"][1] == "kN/m", shown
        assert abs(shown["active"][0] - r.active_force) <= 0.005001
        assert abs(shown["passive"][0] - r.passive_force) <= 0.005001

    def test_imperial(self):
        with IB._language("en"):
            r, shown = self._forces("imperial_psf")
        assert shown["active"][1] == shown["passive"][1] == "lbs/ft", shown
        for name, force in (("active", r.active_force),
                            ("passive", r.passive_force)):
            assert abs(shown[name][0] / (force * _LBS_FT) - 1.0) < 1e-4, (
                name, shown[name], force)
