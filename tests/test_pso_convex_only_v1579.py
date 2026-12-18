# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.579 (D495, OGR-Core 0.2.31) — «Convex Surfaces Only» for the Particle
Swarm limits the OPTIMISATION of the swarm's surfaces.

The particles are circles (``ogr_slip2d.particle_swarm``), convex by
construction, and Surface Altering proposes only convex surfaces, so the one
place a concave vertex can appear in a swarm's result is the vertex walk of
Optimize Surfaces with a Maximum Concave Angle ticked. The reference's help
does not say what the box does for its own swarm, whose surfaces are
spherical or ellipsoidal; every original of the verification bank that uses
the swarm ticks it (``convex: 1``). Owner's decision (2026-12-18): with the
box, the swarm's optimisation gets that limit at 0 degrees, which is what the
walk already does with the angle unticked, provided «Use checks for depth,
elevation, concave surface» is on: the reference's Optimize Surfaces help says
that box is what makes the optimisation use the search method's Surface
Options (``OptimizeSettings.convex_only``, which
``analysis_runner.build_search`` sets for the swarm). A concave turn below
``optimize.CONVEX_NOISE_DEG`` (1e-6 degrees) is read as straight.

The invariants:

* rule 7: on a seeded swarm with the vertex walk, the surface checks on and a
  45-degree Maximum Concave Angle ticked, the box moves the critical factor;
* with the surface checks off, the box changes nothing (the reference's rule);
* ``build_search`` hands the swarm ``convex_only`` with the box and not
  without it; the dialog writes the box.

The model is the two-layer slope of problem 103 (``test_pso_minima_caps_v1577``).
Cost: four seeded runs of 8 particles, 5 iterations and 300 optimisation
steps, about 1 s each; shared between the cases.
"""
from __future__ import annotations

_SHARED: dict = {}


def _p103():
    import importlib.util
    import sys
    from pathlib import Path
    name = "test_pso_minima_caps_v1577"
    mod = sys.modules.get(name)
    if mod is None:
        spec = importlib.util.spec_from_file_location(
            name, Path(__file__).with_name(name + ".py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    return mod._p103()


def _project(convex, angle, checks=True):
    p = _p103()
    s = p.settings.search
    s.surface_type, s.search_method = "non_circular", "particle_swarm"
    s.pso_num_particles, s.pso_num_iterations = 8, 5
    s.optimize_enabled = True
    s.optimize_technique = "monte_carlo"
    s.optimize_max_iterations = 300
    s.optimize_max_concave_angle_enabled = angle is not None
    if angle is not None:
        s.optimize_max_concave_angle_deg = angle
    s.optimize_use_depth_elevation_concave_checks = checks
    s.pso_convex_only = convex
    p.settings.statistics.seed = 1234
    return p


def _fos(convex, angle, checks=True):
    key = (convex, angle, checks)
    if key not in _SHARED:
        from ogr_slip2d.analysis_runner import run_analysis
        o = run_analysis(_project(convex, angle, checks), ["spencer"],
                         allow_unconfigured=True)
        _SHARED[key] = o.results["spencer"].critical.fos
    return _SHARED[key]


class TestTheBoxMovesTheFactor:

    def test_with_a_concave_angle_ticked_the_box_moves_it(self):
        assert _fos(True, 45.0) != _fos(False, 45.0)

    def test_without_the_surface_checks_the_box_changes_nothing(self):
        assert _fos(True, 45.0, checks=False) == _fos(False, 45.0, checks=False)


class TestTheBoxTravels:

    def test_build_search_hands_the_swarm_the_box(self):
        from ogr_slip2d.analysis_runner import build_search
        on = build_search(_project(True, 45.0), "spencer")
        off = build_search(_project(False, 45.0), "spencer")
        assert on.optimize.convex_only and not off.optimize.convex_only
        # the user's angle is left as it is: the box is its own limit
        assert on.optimize.max_concave_angle_deg == 45.0

    def test_the_dialog_writes_the_box(self):
        from PySide6.QtWidgets import QApplication
        from ogr_gui.dialogs import SurfaceOptionsDialog
        QApplication.instance() or QApplication([])
        p = _project(False, None)
        d = SurfaceOptionsDialog(p)
        try:
            assert not d._pso_convex.isChecked()
            d._pso_convex.setChecked(True)
            d.apply()
            assert p.settings.search.pso_convex_only is True
            d._pso_convex.setChecked(False)
            d.apply()
            assert p.settings.search.pso_convex_only is False
        finally:
            d.deleteLater()
