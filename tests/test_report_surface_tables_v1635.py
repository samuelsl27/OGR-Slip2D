# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
The slices of the surfaces the user drew, and of the one chosen in
Interpret, in the PDF report (v0.1.635, D533).

INVARIANT.

* A surface the user drew has its slice table in the report, from the window
  and from ``report_generate``; the critical one of a method, which has its
  table already, is not printed twice.
* The table is of THAT surface: on the published circle of a slope with a
  power-curve envelope (Baker 2003, first example; manual 02, problem 044)
  the caption carries the published factor, and every row's shear strength is
  the envelope at that row's base stress, τ = 1.107·σ^0.86.
* The caption says whose the surface is, where it is, that a weak layer or
  the bottom of the model cut it, the number the run reports it by -- the Ky
  of a rigid wedge and the displacement of a pulse in closed form (Newmark
  1965) -- and that a check rejected it. It is written in the language of
  the moment it is printed.
* A surface the user drew that a method could not divide into slices has no
  table, and that is said.
* What Interpret keeps is of the results the report prints or it is not:
  one of an earlier computation is offered unticked and its table says so,
  whether it was kept before or after computing again; the same surfaces
  under a new result (Optimize Surfaces) are still of them. Another model
  does not take it, and none is saved.

Cost: about 5 s, the windows and the small searches behind them.
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import pytest  # noqa: E402

#: Baker (2003), example 1: the slope, its envelope and the circle published
#: for it with the simplified Janbu method, whose factor is 0.921. The unit
#: weight is the one of the model that factor was computed with, 18 kN/m³:
#: the manual's table prints 19.5, which gives 0.910 on that circle.
_SLOPE = [[0, 0], [20, 0], [20, 6], [6.43, 6]]
_A, _B = 1.107, 0.86
_CIRCLE = dict(centre_x=-2.859, centre_y=9.936, radius=10.283)
_PUBLISHED = 0.921
#: A neighbour a little lower, so that the published one is not the critical
#: surface, whose slices the report has always printed.
_LOWER = dict(centre_x=-3.359, centre_y=10.436, radius=10.963)

_RUNS: dict = {}


def _baker():
    """``(workspace, result id)`` of the two circles beside a coarse
    search, with the simplified Janbu method; once for the file."""
    if not _RUNS:
        from ogr_api import Workspace, call
        ws = Workspace()
        pid = call(ws, "project_new", name="Baker")["project_id"]
        call(ws, "model_define", project_id=pid, spec={
            "external": _SLOPE,
            "materials": [{"name": "Clay", "unit_weight": 18.0,
                           "strength": {"model_id": "power_curve",
                                        "params": {"a": _A, "b": _B,
                                                   "c": 0.0, "d": 0.0}}}],
            "settings": {"methods.enabled_methods": ["janbu_simplified"],
                         "methods.num_slices": 25,
                         "methods.tolerance": 1e-4,
                         "search.grid_nx": 3, "search.grid_ny": 3,
                         "search.radius_increment": 3}})
        for circle in (_CIRCLE, _LOWER):
            call(ws, "user_surface_add", project_id=pid,
                 surface={"type": "circle", **circle})
        run = call(ws, "analysis_run", project_id=pid, wait_seconds=60)
        assert run["state"] == "done", run
        _RUNS["baker"] = (ws, run["result_id"])
    return _RUNS["baker"]


def _generate(**kw):
    """``report_generate`` on it: what it answered, what the core was asked
    to print, and the PDF's text."""
    import ogr_core.report.report_generator as RG
    from ogr_api import call
    from test_report_figures_v1339 import _pdf_text
    ws, rid = _baker()
    asked, real = [], RG.generate_report

    def spy(*a, **k):
        asked.append(k.get("surfaces"))
        return real(*a, **k)
    RG.generate_report = spy
    try:
        with tempfile.TemporaryDirectory() as tmp:
            pdf = str(Path(tmp) / "r.pdf")
            out = call(ws, "report_generate", path=pdf, result_id=rid,
                       figures=False, **kw)
            return out, asked[-1] or [], _pdf_text(pdf)
    finally:
        RG.generate_report = real


def _rows(text) -> list:
    """The rows of the last slice table of a report, as numbers."""
    body = text.split("Slice Data of Chosen Surfaces")[-1]
    out = []
    for line in body.splitlines():
        cells = line.split()
        if len(cells) == 10 and cells[3] == "Clay" and cells[0].isdigit():
            assert cells[4:6] == ["—", "—"]     # it has no c and no φ
            out.append([float(c) for c in cells[:3] + cells[6:]])
    return out


class TestTheUsersSurface:
    def test_the_published_circle_row_by_row(self):
        out, asked, text = _generate()
        (caption, ev), = asked
        assert out["slice_tables"] == [caption]
        assert " ".join(caption.split()) in " ".join(text.split())
        assert "Defined by the user" in caption
        assert "centre (-2.859, 9.936) m, radius 10.283 m" in caption
        fs = float(caption.rsplit("FS = ", 1)[1])
        assert fs == pytest.approx(_PUBLISHED, abs=0.001)
        rows = _rows(text)
        assert [r[0] for r in rows] == list(range(1, len(ev.slices) + 1))
        for _n, _width, _weight, _alpha, sigma, tau, _u in rows:
            # two decimals each: the envelope at the stress of the same row
            assert tau == pytest.approx(_A * sigma ** _B, abs=0.012)
        assert max(r[4] for r in rows) > 10.0

    def test_without_it_the_report_of_always(self):
        out, asked, text = _generate(user_surfaces=False)
        assert out["slice_tables"] == [] and asked == []
        assert "Slice Data of Chosen Surfaces" not in text


class TestTheOnesByRank:
    def test_the_second_and_not_the_critical_twice(self):
        from ogr_api.report_surfaces import ranked_surfaces
        ws, rid = _baker()
        results = ws.find_result(rid)[1].payload()["results"]
        sr = results["janbu_simplified"]
        assert ranked_surfaces(results, [1]) == []
        out, asked, _text = _generate(user_surfaces=False, ranks=[1, 2])
        assert [ev for _c, ev in asked] == [sr.top_n(2)[1]]
        assert sr.critical is sr.user_evaluations[1]
        # and a surface of the user asked by its place too is one table
        mine = sr.user_evaluations[0]
        assert sr.top_n(2)[1] is mine
        assert len(_generate(ranks=[2])[0]["slice_tables"]) == 1

    def test_a_place_with_no_surface_is_said(self):
        from ogr_api import InvalidArgument
        out, asked, _text = _generate(user_surfaces=False, ranks=[999])
        assert asked == []
        assert out["notes"] == ["No method has a surface at rank 999."]
        for bad in (dict(ranks=[0]), dict(ranks=[1001]), dict(ranks=0),
                    dict(user_surfaces="perhaps")):
            with pytest.raises(InvalidArgument):
                _generate(**bad)

    def test_what_an_agent_writes_as_text_is_read(self):
        # "false" is a true string: the tables would be printed
        assert _generate(user_surfaces="false")[0]["slice_tables"] == []


class TestTheOnesWithoutSlices:
    def test_the_agent_and_the_dialog_say_it(self):
        from PySide6.QtWidgets import QApplication

        from ogr_api import Workspace, call
        from ogr_gui.dialogs.report_dialog import ReportDialog
        QApplication.instance() or QApplication([])
        ws = Workspace()
        pid = call(ws, "project_new", name="missed")["project_id"]
        call(ws, "model_define", project_id=pid, spec={
            "external": _SLOPE, "materials": [
                {"name": "Clay", "unit_weight": 18.0,
                 "strength": {"model_id": "mohr_coulomb", "params": {
                     "cohesion": 5.0, "friction_angle": 25.0}}}],
            "settings": {"methods.enabled_methods": ["janbu_simplified"],
                         "search.grid_nx": 2, "search.grid_ny": 2,
                         "search.radius_increment": 2}})
        for circle in (_CIRCLE, dict(centre_x=10.0, centre_y=60.0,
                                     radius=5.0)):       # over the ground
            call(ws, "user_surface_add", project_id=pid,
                 surface={"type": "circle", **circle})
        rid = call(ws, "analysis_run", project_id=pid,
                   wait_seconds=60)["result_id"]
        handle, res = ws.find_result(rid)
        results = res.payload()["results"]
        assert len(results["janbu_simplified"].user_evaluations) == 1

        def notes(**kw):
            with tempfile.TemporaryDirectory() as tmp:
                return call(ws, "report_generate", result_id=rid,
                            path=str(Path(tmp) / "r.pdf"), figures=False,
                            **kw).get("notes", [])
        said, = notes()
        assert said.startswith("1 of the surfaces the user drew")
        assert notes(user_surfaces=False) == []
        for current in (True, False):
            # of a model edited since, the count would be of another
            d = ReportDialog(handle.project, results, current_model=current)
            assert ("could not be divided into slices: Janbu Simplified (1)"
                    in d.lbl_surfaces.text()) is current
        handle.project.user_surfaces.pop()
        d = ReportDialog(handle.project, results)
        assert "could not be divided" not in d.lbl_surfaces.text()


class _Surface:
    def __init__(self, sd):
        self.sd = sd

    def to_dict(self):
        return self.sd


def _double(fos=1.25, valid=True, admissible=True, surface=None, **details):
    from types import SimpleNamespace
    return SimpleNamespace(
        surface=surface or _Surface({"type": "circle", "centre_x": 1.0,
                                     "centre_y": 2.0, "radius": 3.0}),
        fos=fos, is_valid=valid, admissible=admissible, details=details,
        slices=None)


class TestTheCaption:
    def _said(self, ev, translate=None, **kw):
        from types import SimpleNamespace

        from ogr_api.report_surfaces import name_surface
        from ogr_core.project import Project
        sr = SimpleNamespace(critical=_double(), evaluations=[],
                             user_evaluations=[])
        return name_surface(Project("x"), sr, ev, method="bishop_simplified",
                            **kw).text(translate)

    def test_the_number_is_the_runs(self):
        from types import SimpleNamespace
        assert self._said(_double()).endswith("— FS = 1.2500")
        assert self._said(_double(), factor_report=SimpleNamespace(
            applied=True)).endswith("— ODF = 1.2500")

    def test_what_a_check_said(self):
        assert self._said(_double(admissible=False)).endswith(
            "FS = 1.2500 — inadmissible")
        assert self._said(_double(fos=float("nan"), valid=False,
                                  admissible=False)).endswith(
            "— without a valid result")

    def test_in_spanish(self):
        from ogr_gui.core_messages import note_text
        from ogr_gui.i18n import current_language, set_language
        was = current_language()
        set_language("es")
        try:
            said = self._said(_double(admissible=False), translate=note_text)
        finally:
            set_language(was)
        assert "centro (1.000, 2.000) m, radio 3.000 m" in said
        assert said.endswith("— inadmisible")

    def test_what_cut_the_circle(self):
        from test_optimize_weak_layer_v1528 import _composite

        from ogr_slip2d.surface import SlipCircle, WeakLayerSurface
        assert ("centre (120.000, 90.000) m, radius 80.000 m, cut by the "
                "bottom of the model — FS") in self._said(
                    _double(surface=_composite()))
        clipped = WeakLayerSurface(
            base=SlipCircle(centre_x=1.0, centre_y=2.0, radius=3.0))
        assert ("centre (1.000, 2.000) m, radius 3.000 m, following a weak "
                "layer — FS") in self._said(_double(surface=clipped))
        assert ", " not in self._said(_double()).split("radius")[1]

    def test_a_yield_acceleration(self):
        """Newmark (1965): the Ky of a rigid wedge, of the surface whose
        factor is the lowest and whose Ky is not."""
        from ogr_api.report_surfaces import captioned, user_surfaces
        from ogr_slip2d.analysis_runner import run_analysis
        from ogr_slip2d.surface import UserPolylineSurface
        from test_newmark_user_surfaces_v1429 import _plane_project
        from test_report_seismic_v1449 import _A as critical
        from test_report_seismic_v1449 import _B as plane
        from test_report_seismic_v1449 import _COHESION, _wedge
        p = _plane_project(cohesion=_COHESION)
        p.settings.seismic.newmark = False
        p.settings.seismic.compute_ky = True
        p.settings.methods.tolerance = 1e-8
        p.user_polylines = [UserPolylineSurface.from_points(list(pl))
                            for pl in (critical, plane)]
        results = run_analysis(p).results
        (caption, _ev), = captioned(p, results, user_surfaces(results))
        assert "Defined by the user — from (4.000, 4.000) to (11.000, " \
            "10.000) m — Ky = " in caption
        assert float(caption.rsplit(" ", 1)[1]) == pytest.approx(
            _wedge(plane, _COHESION)[1], abs=0.51e-4)

    def test_a_newmark_displacement(self):
        """Newmark (1965): the displacement of a rectangular pulse, in the
        unit of the report."""
        import test_newmark_user_surfaces_v1429 as N

        from ogr_api.report_surfaces import name_surface
        from ogr_slip2d.analysis_runner import run_analysis
        p = N._plane_project()
        (mid, sr), = run_analysis(p).results.items()
        said = name_surface(p, sr, sr.critical, method=mid).text()
        head, value, unit = said.rsplit(" ", 2)
        assert head.endswith("Newmark displacement =") and unit == "cm"
        exact = 100.0 * N._closed_form(N._A, N._block_ky(0.0), N._T0)
        assert float(value) == pytest.approx(exact, rel=2e-3)


def _windows(lang="en"):
    from test_interpret_annotations_v1624 import _Windows
    return _Windows(lang)


def _second(i):
    """The second surface of the method shown, picked in the table."""
    i._on_surface_picked(1)
    return i._selected_result


def _add(i):
    """*Data > Add Slice Table to Report*, by its menu; what it says."""
    from ogr_gui.i18n import tr
    from test_interpret_annotations_v1624 import _entry
    said, real = [], i._info
    i._info = said.append
    try:
        _entry(i, tr("Data"), tr("Add Slice Table to Report")).trigger()
    finally:
        i._info = real
    return said[-1] if said else i.statusBar().currentMessage()


def _report(main, answer=None):
    """*Generate Report* answered by ``answer``: the surfaces the core was
    given, and the PDF's text."""
    import ogr_core.report as R
    from test_interpret_report_views_v1624 import _report as report
    asked, real = [], R.generate_report

    def spy(*a, **k):
        asked.append(k.get("surfaces"))
        return real(*a, **k)
    R.generate_report = spy
    try:
        _views, text = report(main, answer)
    finally:
        R.generate_report = real
    return asked[-1] or [], text


def _caption(main, kept):
    return kept.caption(main.last_search_results)


def _computed_again(main):
    """The main window with the results of another computation."""
    import copy
    main._on_compute_done(copy.deepcopy(main.last_search_results))


class TestFromInterpret:
    def test_the_surface_chosen_is_printed(self):
        with _windows() as t:
            i, main = t.interpret, t.main
            assert "critical surface of its method" in _add(i)
            assert main.report_surfaces == []
            ev = _second(i)
            said = _add(i)
            kept, = main.report_surfaces
            caption = _caption(main, kept)
            assert kept.evaluation is ev and caption in said
            assert caption.endswith("FS = %.4f" % ev.fos)
            assert "already in the report" in _add(i)
            assert main.report_surfaces == [kept]
            from test_interpret_report_views_v1624 import _add as add_view
            for _ in range(3):
                add_view(i)

            def fits(dlg):          # the two lists full, on 1366×728
                assert dlg.sizeHint().height() < 700
            asked, text = _report(main, fits)
            assert asked == [(caption, ev)]
            assert "Slice Data of Chosen Surfaces" in text

            from PySide6.QtCore import Qt
            asked, text = _report(main, lambda d: d.lst_surfaces.item(
                0).setCheckState(Qt.Unchecked))
            assert asked == [] and main.report_surfaces == [kept]
            assert "Slice Data of Chosen Surfaces" not in text

            def remove(dlg):
                assert not dlg.btn_remove_surface.isEnabled()
                dlg.lst_surfaces.item(0).setSelected(True)
                dlg.btn_remove_surface.click()
            asked, _text = _report(main, remove)
            assert asked == [] and main.report_surfaces == []

    def test_a_query_is_of_the_method_that_solved_it(self):
        with _windows() as t:
            i = t.interpret
            _second(i)
            first = i.active_algorithm()
            other = next(m for m in i.results_by_method if m != first)
            i.search_result = i.results_by_method[other]
            _add(i)
            kept, = t.main.report_surfaces
            assert first == "bishop_simplified" == kept.name.method
            assert _caption(t.main, kept).startswith("Method: Bishop")

    def test_one_of_an_earlier_computation_starts_unticked(self):
        from PySide6.QtCore import Qt
        with _windows() as t:
            _second(t.interpret)
            _add(t.interpret)
            _computed_again(t.main)

            def answer(dlg):
                assert dlg.lst_surfaces.item(0).checkState() == Qt.Unchecked
                assert "earlier computation" in dlg.lbl_surfaces.text()
            asked, _text = _report(t.main, answer)
            assert asked == [] and len(t.main.report_surfaces) == 1
            # and ticked by hand, its table says so
            (caption, _ev), = _report(t.main, lambda d: d.lst_surfaces.item(
                0).setCheckState(Qt.Checked))[0]
            assert caption.endswith("— of an earlier computation")

    def test_the_critical_one_of_an_earlier_computation_can_be_kept(self):
        # the report prints the critical surface of the results it has, and
        # this window can still be showing the ones before
        with _windows() as t:
            critical = t.interpret.search_result.critical
            _computed_again(t.main)
            t.interpret._selected_result = critical
            assert "if you tick them there" in _add(t.interpret)
            kept, = t.main.report_surfaces
            assert kept.evaluation is critical

    def test_optimize_surfaces_leaves_it_of_the_same_run(self):
        # it publishes a copy of the result, with the same surfaces
        import copy

        from PySide6.QtCore import Qt
        with _windows() as t:
            _second(t.interpret)
            _add(t.interpret)
            t.main.last_search_results = {
                k: copy.copy(r)
                for k, r in t.main.last_search_results.items()}

            def answer(dlg):
                assert dlg.lst_surfaces.item(0).checkState() == Qt.Checked
            (caption, _ev), = _report(t.main, answer)[0]
            assert "earlier" not in caption

    def test_a_surface_drawn_after_computing_is_not_said_to_have_failed(self):
        from ogr_slip2d.surface import SlipCircle
        with _windows() as t:
            t.project.user_surfaces.append(SlipCircle(**_CIRCLE))

            def answer(dlg):
                assert "could not be divided" not in dlg.lbl_surfaces.text()
            _report(t.main, answer)

    def test_the_caption_follows_the_language(self):
        from ogr_gui.i18n import set_language
        with _windows() as t:
            _second(t.interpret)
            _add(t.interpret)
            kept, = t.main.report_surfaces
            set_language("es")
            assert _caption(t.main, kept).startswith("Método: ")

    def test_they_are_of_the_model_open(self):
        from ogr_core.project import Project
        with _windows() as t:
            _second(t.interpret)
            _add(t.interpret)
            t.project.is_dirty = False
            t.main._attach_project(Project("Another"))
            assert t.main.report_surfaces == []
            assert "no longer has this model" in _add(t.interpret)

    def test_in_spanish(self):
        with _windows("es") as t:
            _second(t.interpret)
            assert _add(t.interpret).startswith("Dovelas añadidas")
            _asked, text = _report(t.main)
            assert "Datos de las dovelas de las superficies elegidas" in text


class TestTheDialog:
    def test_the_users_are_offered_ticked_once_and_stay(self):
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QApplication

        from ogr_api.report_surfaces import name_surface
        from ogr_gui.dialogs.report_dialog import ReportDialog
        from ogr_gui.report_views import ReportSurface
        QApplication.instance() or QApplication([])
        ws, rid = _baker()
        handle, res = ws.find_result(rid)
        results = res.payload()["results"]
        sr = results["janbu_simplified"]
        mine = sr.user_evaluations[0]
        d = ReportDialog(handle.project, results)
        assert d.lst_surfaces.item(0).checkState() == Qt.Checked
        assert [ev for _c, ev in d.chosen_surfaces()] == [mine]
        assert d.kept_surfaces() == []
        assert not d.btn_remove_surface.isVisibleTo(d)

        def kept_of(ev):
            return ReportSurface(name_surface(
                handle.project, sr, ev, method="janbu_simplified"), ev)
        # another beside the user's: only that one can be removed
        kept = kept_of(sr.top_n(3)[-1])
        d = ReportDialog(handle.project, results, surfaces=[kept])
        assert len(d.chosen_surfaces()) == 2 and d.kept_surfaces() == [kept]
        d.lst_surfaces.item(0).setSelected(True)
        assert not d.btn_remove_surface.isEnabled()
        d.lst_surfaces.selectAll()
        d.btn_remove_surface.click()
        assert [ev for _c, ev in d.chosen_surfaces()] == [mine]
