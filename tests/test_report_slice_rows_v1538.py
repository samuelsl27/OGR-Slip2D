# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
The PDF report's table of slices says, row by row, what the slice panel of
Interpret says (v0.1.538, D205).

The table is OGR-Core's (``ogr_core.report.report_generator._slice_table``)
and the panel's rows are this program's (``interpretation.slice_rows``,
which ``test_interpret_slice_data_v187`` holds against the reference's own
Slice Data table of Ej_2). D453 (v0.1.468) made the two agree on the
stresses; D205 found that c and phi did not: the table read
``params.get("cohesion", 0)`` and ``params.get("friction_angle", 0)``, so a
material with a power curve printed c = 0 and phi = 0, a material that does
not exist, where the panel publishes None, and phi was rounded to the whole
degree. OGR Core 0.2.18 prints «—» for a parameter the model does not have,
and c and phi with one decimal (the owner, 2026-12-03).

The invariant is the agreement, cell by cell, at the table's rounding, on a
slope with a Mohr-Coulomb soil (c = 8, phi = 20) and a lens whose strength
is a power curve, which has neither: no digit of the engine is fixed here.
Fails against OGR Core 0.2.17: the lens's c and phi come out "0.0" there
(and phi "20" on the soil, not "20.0").
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from test_supports_all_methods_v164 import _circle, _project  # noqa: E402

LENS = ((44, 6), (49, 6), (49, 8.5), (44, 8.5))

_CACHE: dict = {}


def _result():
    if "res" not in _CACHE:
        from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
        from ogr_core.materials import Material
        from ogr_core.materials.builtin_models import PowerCurve
        from ogr_slip2d.methods.bishop import BishopSimplified
        from ogr_slip2d.slicer import slice_surface
        p = _project(None)
        p.support_types, p.supports = [], []
        pl = Polyline(vertices=[Vertex(*v) for v in LENS], closed=True)
        pl.ensure_ccw()
        p.add_boundary(Boundary(polyline=pl, btype=BoundaryType.MATERIAL))
        lens = Material(name="lens", unit_weight=18.0,
                        strength=PowerCurve(a=1.4, b=0.8, c=0.0, d=0.0,
                                            waviness=0.0))
        p.materials.append(lens)
        p.invalidate_regions_cache()
        assert p.assign_material_at(46.5, 7.0, lens.id)
        sl = slice_surface(p, _circle(), num_slices=25)
        res = BishopSimplified().compute_fos(p, _circle(), sl)
        assert res.is_valid
        _CACHE["res"] = (p, res)
    return _CACHE["res"]


def _table():
    from ogr_core.report.report_generator import _slice_table
    p, res = _result()
    rows = [list(r) for r in _slice_table(res, p)._cellvalues]
    head = [h.split("\n")[0] for h in rows[0]]
    return head, rows[1:]


def _fmt(x, nd):
    return "—" if x is None else "%.*f" % (nd, x)


class TestTheTableIsThePanel:
    def test_one_row_per_slice(self):
        _p, res = _result()
        head, rows = _table()
        assert len(rows) == len(list(res.slices))

    def test_every_cell_agrees(self):
        from ogr_slip2d.interpretation import slice_rows
        _p, res = _result()
        head, rows = _table()
        col = {name: head.index(name) for name in
               ("Width", "Weight", "Base", "c", "φ", "α", "Base σ",
                "Shear str.", "u")}
        bad = []
        for k, (row, want) in enumerate(zip(rows, slice_rows(res))):
            expect = {
                "Width": _fmt(want["width"], 3),
                "Weight": _fmt(want["weight"], 1),
                "Base": want["material"],
                "c": _fmt(want["cohesion"], 1),
                "φ": _fmt(want["friction_angle"], 1),
                "α": _fmt(want["base_angle_deg"], 1),
                "Base σ": _fmt(want["sigma_n"], 2),
                "Shear str.": _fmt(want["tau_f"], 2),
                "u": _fmt(want["pore_pressure"], 1),
            }
            for name, value in expect.items():
                if row[col[name]] != value:
                    bad.append((k + 1, name, row[col[name]], value))
        assert bad == [], bad[:10]

    def test_the_lens_has_no_c_nor_phi_and_the_soil_has_both(self):
        head, rows = _table()
        c, phi, mat = head.index("c"), head.index("φ"), head.index("Base")
        lens = [r for r in rows if r[mat] == "lens"]
        soil = [r for r in rows if r[mat] == "S"]
        assert lens and soil
        assert all(r[c] == "—" and r[phi] == "—" for r in lens), lens[0]
        assert all(r[c] == "8.0" and r[phi] == "20.0" for r in soil), soil[0]

    def test_the_stresses_are_finite(self):
        head, rows = _table()
        sigma = head.index("Base σ")
        assert all(math.isfinite(float(r[sigma])) for r in rows)
