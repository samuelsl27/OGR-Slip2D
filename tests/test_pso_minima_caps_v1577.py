# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.577 (D495) — the two caps of the multimodal Particle Swarm:
``SearchSettings.pso_max_minima`` and ``pso_max_minima_fos`` (OGR-Core
v0.2.30).

The reference's multimodal search reports at most a given number of minima,
and only those below a given factor of safety; its originals declare both
(bank problem 105 MMO: at most 4, below 3). The core stores the two fields
and their rules; applying them is the engine's, and so is this file.

What is anchored here (rule 7: each cap MOVES the list of minima):

* with the same seed, the count cap keeps the FIRST ``n`` minima of the run
  without it, and the factor cap keeps exactly those below it — against the
  uncapped run of the same swarm, never a stored number;
* the caps travel from the project to the search (``build_search``), and do
  nothing with the multimodal mode off;
* the three doors refuse what the core's rules refuse: the analysis
  (``check_analysis_settings``), the API (``settings_set``) and the dialog,
  which writes ``None`` for an unticked box and the value for a ticked one.

The slope is the two-layer undrained one of ``test_multimodal_v1126.py``
(Guo & Griffiths 2020; bank problem 103), whose swarm settles on several
minima; one uncapped run is shared by the file. Cost: every distinct set of
caps is a seeded swarm of 24 particles x 20 iterations under Spencer, about
2 s; five of them, because rule 7 is shown against the uncapped run of the
same swarm and not against a stored number.
"""
from __future__ import annotations

_H, _GAMMA, _CU1 = 18.0, 20.0, 60.0
_N, _ITER, _SLICES, _SEED = 24, 20, 30, 1234
_SHARED: dict = {}


def _p103(cu2: float = 90.0):
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.materials import Material
    from ogr_core.materials.builtin_models import Undrained
    from ogr_core.project import Project
    left = 2.22 * _H
    x_toe = left + 2.0 * _H
    right = x_toe + 1.33 * _H
    p = Project("p103")
    ext = Polyline(vertices=[
        Vertex(0.0, 0.0), Vertex(right, 0.0), Vertex(right, _H),
        Vertex(x_toe, _H), Vertex(left, 2.0 * _H), Vertex(0.0, 2.0 * _H),
    ], closed=True)
    ext.ensure_ccw()
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    p.add_boundary(Boundary(polyline=Polyline(vertices=[
        Vertex(0.0, _H), Vertex(right, _H)], closed=False),
        btype=BoundaryType.MATERIAL))
    emb = Material(name="embankment", unit_weight=_GAMMA,
                   strength=Undrained(cohesion=_CU1))
    fnd = Material(name="foundation", unit_weight=_GAMMA,
                   strength=Undrained(cohesion=cu2))
    p.materials = [emb, fnd]
    p.resolve_regions()
    p.assign_material_at(left + 1.0, 1.5 * _H, emb.id)
    p.assign_material_at(left + 1.0, 0.5 * _H, fnd.id)
    p.settings.methods.num_slices = _SLICES
    return p


def _minima(**caps):
    """The FoS of the minima a seeded multimodal swarm reports, best first."""
    from ogr_slip2d.methods import method_registry
    from ogr_slip2d.particle_swarm import ParticleSwarmSearch
    key = tuple(sorted(caps.items()))
    if key not in _SHARED:
        r = ParticleSwarmSearch(
            method=method_registry()["spencer"](), num_slices=_SLICES,
            num_particles=_N, num_iterations=_ITER, seed=_SEED,
            multiple_minima=caps.pop("multiple_minima", True),
            **caps).run(_p103())
        _SHARED[key] = [m.fos for m in r.minima]
    return _SHARED[key]


class TestEachCapMovesTheMinima:
    def test_the_uncapped_swarm_reports_several(self):
        assert len(_minima()) >= 3, _minima()

    def test_the_count_keeps_the_first_n(self):
        free = _minima()
        assert len(free) > 2, free
        assert _minima(max_minima=2) == free[:2], free

    def test_the_factor_keeps_those_below_it(self):
        free = sorted(_minima())
        cap = 0.5 * (free[0] + free[1])
        assert _minima(max_minima_fos=cap) == [f for f in _minima() if f < cap]
        assert len(_minima(max_minima_fos=cap)) == 1

    def test_the_two_together(self):
        free = sorted(_minima())
        cap = 0.5 * (free[-2] + free[-1])       # drops only the highest
        both = _minima(max_minima=2, max_minima_fos=cap)
        assert both == [f for f in _minima() if f < cap][:2]

    def test_nothing_with_one_minimum(self):
        one = _minima(multiple_minima=False)
        assert _minima(multiple_minima=False, max_minima=1,
                       max_minima_fos=1e-6) == one
        assert len(one) == 1


class TestTheCapsTravel:
    def test_build_search_passes_them(self):
        from ogr_slip2d.analysis_runner import build_search
        p = _p103()
        s = p.settings.search
        s.surface_type, s.search_method = "non_circular", "particle_swarm"
        s.pso_multiple_minima = True
        s.pso_max_minima, s.pso_max_minima_fos = 4, 3.0
        search = build_search(p, "spencer")
        assert (search.max_minima, search.max_minima_fos) == (4, 3.0)
        s.pso_max_minima = s.pso_max_minima_fos = None
        search = build_search(p, "spencer")
        assert (search.max_minima, search.max_minima_fos) == (None, None)


class TestTheDoorsRefuse:
    def test_the_analysis(self):
        from ogr_slip2d.analysis_runner import check_analysis_settings
        p = _p103()
        s = p.settings.search
        s.surface_type, s.search_method = "non_circular", "particle_swarm"
        s.pso_multiple_minima = True
        assert not [x for x in check_analysis_settings(p)
                    if "Particle Swarm reports" in str(x)]
        s.pso_max_minima, s.pso_max_minima_fos = 0, -1.0
        said = [str(x) for x in check_analysis_settings(p)]
        assert any("maximum number of minima" in x for x in said), said
        assert any("factor of safety below which" in x for x in said), said

    def test_the_api(self):
        from ogr_api.errors import InvalidArgument
        from ogr_api.settings_schema import apply_changes as apply_settings
        p = _p103()
        for path, bad, good in (("search.pso_max_minima", 0, 4),
                                ("search.pso_max_minima_fos", -1.0, 3.0)):
            try:
                apply_settings(p, {path: bad})
            except InvalidArgument:
                pass
            else:
                raise AssertionError("%s accepted %r" % (path, bad))
            apply_settings(p, {path: good})
            apply_settings(p, {path: None})

    def test_the_dialog_writes_none_unticked_and_the_value_ticked(self):
        from PySide6.QtWidgets import QApplication
        from ogr_gui.dialogs import SurfaceOptionsDialog
        QApplication.instance() or QApplication([])
        p = _p103()
        p.settings.search.pso_multiple_minima = True
        d = SurfaceOptionsDialog(p)
        d.apply()
        s = p.settings.search
        assert (s.pso_max_minima, s.pso_max_minima_fos) == (None, None)
        d._pso_max_n_cb.setChecked(True)
        d._pso_max_n.setValue(4)
        d._pso_max_fs_cb.setChecked(True)
        d._pso_max_fs.setValue(3.0)
        d.apply()
        assert (s.pso_max_minima, s.pso_max_minima_fos) == (4, 3.0)
        # the spin boxes hold the core's ranges
        assert d._pso_max_n.minimum() == 1 and d._pso_max_fs.minimum() > 0
