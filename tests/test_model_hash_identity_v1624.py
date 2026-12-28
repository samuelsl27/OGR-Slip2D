# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
D564 — the data that identify a project do not make its results stale.

WHAT INVARIANT THIS PROTECTS.

``model_hash`` is the fingerprint of what an ANALYSIS reads. The project's
name and its summary (title, analysis, author, company, date, comments) were
in it: whoever computed, and then filled in the author to print the report,
was told by the panel, by Interpret, by the statistics and by the API that
the results were of an earlier model. A false warning teaches to ignore the
true ones.

1. **Each of those fields leaves ``model_hash`` as it was and moves
   ``document_hash``**: it is saved, so it asks to be saved. The census is
   over the fields of ``ProjectSummary``, so a new one is asked for too.
2. **No calculation reads them.** The reason they may stay out, and not a
   list somebody wrote: an analysis with every method, the searches, the
   design standard, the back analysis and a sensitivity run on a project that
   records who asks for its name or its summary. Only the copies may.
3. **What moves a number still makes a result stale**, one change of each
   kind (material, geometry, slices, standard, random variable, seismic).
4. **The window and the API say so**, and an edit that matters still marks.
"""
from __future__ import annotations

import sys
from dataclasses import fields
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))


def _demo(**search):
    from ogr_core.project.demo import build_demo_project
    p = build_demo_project()
    s = p.settings.search
    s.grid_nx = s.grid_ny = 2
    s.radius_increment = 2
    s.path_num_surfaces = s.block_num_surfaces = 10
    s.auto_refine_num_iterations = 1
    s.auto_refine_divisions_along_slope = 3
    s.auto_refine_circles_per_division = 2
    p.settings.advanced.parallel_search = False
    for name, value in search.items():
        setattr(s, name, value)
    return p


def _identity():
    """``(what, change(project))`` of every field that identifies one."""
    from ogr_core.project.settings import ProjectSummary

    def of(name):
        def change(p):
            old = getattr(p.settings.summary, name)
            setattr(p.settings.summary, name,
                    ["note"] if isinstance(old, list) else "other")
        return change
    out = [("summary." + f.name, of(f.name)) for f in fields(ProjectSummary)]
    assert len(out) >= 6
    return out + [("name", lambda p: setattr(p, "name", "other"))]


class TestTheFingerprint:
    def test_what_identifies_the_project_is_left_out(self):
        from ogr_api.snapshot import document_hash, model_hash
        for what, change in _identity():
            p = _demo()
            model, document = model_hash(p), document_hash(p)
            change(p)
            assert model_hash(p) == model, "%s made it stale" % what
            assert document_hash(p) != document, (
                "%s no longer asks to be saved" % what)

    def test_the_names_of_the_rule_are_saved_ones(self):
        """A key renamed in the core would leave the rule on nothing."""
        from ogr_api.snapshot import (IDENTIFICATION,
                                      IDENTIFICATION_SETTINGS)
        saved = _demo().to_dict()
        assert all(k in saved for k in IDENTIFICATION)
        assert all(k in saved["settings"] for k in IDENTIFICATION_SETTINGS)

    def test_what_moves_a_number_is_still_in(self):
        from ogr_api.snapshot import model_hash
        from ogr_core.statistics import available_variables

        def vertex(p):
            v = p.external_boundary().polyline.vertices
            v[4] = type(v[4])(v[4].x + 1.0, v[4].y)

        def variable(p):
            p.random_variables.append(available_variables(p)[0])

        def unit_weight(p):
            p.materials[0].unit_weight += 1.0

        def slices(p):
            p.settings.methods.num_slices += 1

        def standard(p):
            p.settings.design_standard.enabled = True

        def quake(p):
            p.seismic.kh = 0.1
        for change in (unit_weight, vertex, slices, standard, variable,
                       quake):
            p = _demo()
            before = model_hash(p)
            change(p)
            assert model_hash(p) != before, change.__name__


class TestNoCalculationReadsThem:
    def test_run_with_a_project_that_tells(self):
        import traceback
        from ogr_core.project import project as core_project
        from ogr_core.project import settings as core_settings
        from ogr_core.statistics import available_variables
        from ogr_slip2d.analysis_runner import run_analysis
        from ogr_slip2d.back_analysis import run_back_analysis
        from ogr_slip2d.methods.base import method_registry
        from ogr_slip2d.sensitivity import run_sensitivity

        summary, project = core_settings.ProjectSummary, core_project.Project
        asked, names = [], {f.name for f in fields(summary)}
        # A copy goes through every field without looking at what they say.
        copies = {"to_dict", "_asdict_inner", "from_dict", "deepcopy",
                  "_reconstruct", "_deepcopy_dict"}

        def spy(watched):
            def read(self, name):
                if name in watched:
                    who = traceback.extract_stack(limit=2)[0]
                    if who.name not in copies:
                        asked.append((name, who.filename, who.name))
                return object.__getattribute__(self, name)
            return read
        summary.__getattribute__ = spy(names)
        project.__getattribute__ = spy({"name"})
        try:
            assert _demo().settings.summary.author is not None
            assert asked and asked.pop()[0] == "author", "the spy is blind"
            asked.clear()
            done = run_analysis(_demo(), list(method_registry()),
                                allow_unconfigured=True)
            assert done.results
            for kind, search in (("circular", "slope"),
                                 ("circular", "auto_refine"),
                                 ("non_circular", "path"),
                                 ("non_circular", "block")):
                run_analysis(_demo(surface_type=kind, search_method=search),
                             ["bishop_simplified"], allow_unconfigured=True)
            p = _demo()
            p.settings.design_standard.enabled = True
            p.settings.design_standard.factor_cohesion = 1.25
            run_analysis(p, ["spencer"], allow_unconfigured=True)

            p, method = _demo(), "bishop_simplified"
            critical = done.results[method].critical
            weight = next(v for v in available_variables(p)
                          if "unit_weight" in v.key)
            swept = run_sensitivity(p, {method: critical}, [weight],
                                    intervals=2, num_slices=10)
            assert swept is not None

            class One:
                def run(self, *_a, **_k):
                    return done.results[method]
            forced = run_back_analysis(_demo(), One(), target_fos=5.0,
                                       elevation=20.0, method_id=method)
            assert forced.critical is not None, forced.notes
        finally:
            del summary.__getattribute__
            del project.__getattribute__
        assert not asked, asked[:5]


class TestWhoShowsTheResult:
    def test_the_window(self):
        from PySide6.QtWidgets import QApplication
        from ogr_gui.main_window import MainWindow
        from ogr_slip2d.analysis_runner import run_analysis
        QApplication.instance() or QApplication([])
        w = MainWindow()
        try:
            w._attach_project(_demo())
            w._on_compute_done(
                run_analysis(w.project, ["bishop_simplified"]).results)
            for what, change in _identity():
                change(w.project)
                w._check_results_stale()
                assert w.results_dock.is_stale() is False, what
            w.project.settings.methods.num_slices += 1
            w._check_results_stale()
            assert w.results_dock.is_stale() is True
        finally:
            w.project.is_dirty = False
            w.close()
            w.deleteLater()

    def test_the_api(self):
        from ogr_api.workspace import Workspace
        from ogr_api.ops import analysis, settings
        from ogr_api.snapshot import model_hash
        ws = Workspace()
        handle = ws.add(_demo())
        res = ws.store_result(handle, "analysis", {},
                              model_hash=model_hash(handle.project))

        def stale():
            return analysis.results_get(ws, res.id)["stale"]
        settings.settings_set(ws, {"summary.author": "A. Author",
                                   "summary.title": "Dam toe"})
        assert stale() is False
        settings.settings_set(ws, {"methods.num_slices": 31})
        assert stale() is True
