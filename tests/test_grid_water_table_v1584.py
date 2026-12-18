# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.584 (D543) -- a water pressure grid the user creates takes the water
table as data of pressure 0 (``WaterPressureGrid.water_table_as_data``,
OGR-Core 0.2.32), in the API, the MCP and the window's dialog.

WHAT INVARIANT THIS PROTECTS.

1. **The published case (rule 1).** Verification problem 12 of the
   reference (the Lanester embankment, Pilot et al. 1982): a pore-pressure
   grid of 22 points under a water table at y = 10, its critical circle
   published -- centre (25.193; 15.283), R 7.715, 30 slices -- with Bishop
   1.069, Spencer 1.079 and GLE 1.077. The grid points are those of the
   reference's model file, which puts points 16 and 21 at x = 26.5 where the
   manual's Table 12.2 prints 26 (OGR-Core's changelog of 0.2.32, section
   0). With the water table as data the three come within 0.3 % (measured
   -0.21, -0.20, -0.20 %); without, 3 to 4.5 % low, because just below the
   water table the grid alone gives 20 to 28 kPa where the pressure tends to
   0. The core checks the pressure itself, base by base, against the
   reference's result file.
2. **Who turns it on.** A grid created through the API or the dialog takes
   it; a grid being edited keeps its own value; ``water_table_as_data`` set
   explicitly is obeyed. With a total head grid it is noted (API) and
   greyed out (dialog), not cleared.
3. **Rule 7.** The flag moves the three factors.

The model is one circle and three methods: about a second.
"""
from __future__ import annotations

#: Verification problem 12: the grid of the reference's model file
GRID = [
    (26.5, 9.0, 20), (31.5, 8.5, 20),
    (10.5, 9.3, 40), (16.0, 9.3, 40), (21.0, 9.3, 40), (26.5, 7.5, 40),
    (31.5, 6.8, 40),
    (10.5, 8.5, 60), (16.0, 8.5, 60), (21.0, 8.2, 60), (26.5, 6.0, 60),
    (31.5, 5.0, 60),
    (10.5, 7.5, 80), (16.0, 7.5, 80), (21.0, 5.6, 80), (26.5, 4.2, 80),
    (31.5, 3.0, 80),
    (10.5, 6.0, 100), (16.0, 5.0, 100), (21.0, 4.5, 100), (26.5, 2.5, 100),
    (31.5, 1.3, 100),
]
CIRCLE = (25.193, 15.283, 7.715)
PUBLISHED = {"bishop_simplified": 1.069, "spencer": 1.079,
             "gle_morgenstern_price": 1.077}


def _lanester():
    """Problem 12 without its grid: geometry, four materials, the water
    table at y = 10 and the dry tension crack zone over the embankment."""
    from ogr_core.geometry import (Boundary, BoundaryType, Polyline,
                                   TensionCrackProperties, Vertex,
                                   WaterLevelMode)
    from ogr_core.materials import Material
    from ogr_core.materials.builtin_models import MohrCoulomb
    from ogr_core.project import Project
    p = Project("Lanester")
    ext = Polyline(vertices=[
        Vertex(0, 1), Vertex(10, 1), Vertex(26, 1), Vertex(32, 1),
        Vertex(40, 1), Vertex(40, 4), Vertex(40, 6), Vertex(40, 10),
        Vertex(26, 10), Vertex(20, 14), Vertex(0, 14),
        Vertex(0, 10), Vertex(0, 6), Vertex(0, 4)], closed=True)
    ext.ensure_ccw()
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    for y in (10.0, 6.0, 4.0):
        p.add_boundary(Boundary(polyline=Polyline(vertices=[
            Vertex(0, y), Vertex(40, y)], closed=False),
            btype=BoundaryType.MATERIAL))
    p.add_boundary(Boundary(polyline=Polyline(vertices=[
        Vertex(0, 10), Vertex(40, 10)], closed=False),
        btype=BoundaryType.WATER_TABLE))
    p.add_boundary(Boundary(polyline=Polyline(vertices=[
        Vertex(0, 10), Vertex(40, 10)], closed=False),
        btype=BoundaryType.TENSION_CRACK))
    p.tension_crack_properties = TensionCrackProperties(
        mode=WaterLevelMode.DRY)
    mats = [Material(name=n, unit_weight=g, sat_unit_weight=g,
                     strength=MohrCoulomb(cohesion=c, friction_angle=f))
            for n, g, c, f in (("Embankment", 18.2, 30.0, 31.0),
                               ("Soft Clay", 14.0, 4.0, 37.0),
                               ("Silty Clay", 13.2, 7.5, 33.0),
                               ("Sandy Clay", 13.7, 8.5, 35.0))]
    p.materials = mats
    p.resolve_regions()
    for m, y in zip(mats, (12.0, 8.0, 5.0, 2.5)):
        p.assign_material_at(10.0, y, m.id)
    # the crest on the left: the mass slides towards +x
    from ogr_core.project.units import FailureDirection
    p.settings.units.failure_direction = FailureDirection.LEFT_TO_RIGHT
    p.settings.methods.tolerance = 1e-4      # the bank's stopping criterion
    return p


def _with_grid_from_the_api(**kw):
    from ogr_api import Workspace, call
    ws = Workspace()
    pid = ws.add(_lanester()).id
    out = call(ws, "water_grid_set", project_id=pid,
               points=[list(r) for r in GRID], value_type="pore_pressure",
               interpolation="tps", **kw)
    return ws, pid, out


def _factors(p):
    from ogr_slip2d.analysis_runner import build_method
    from ogr_slip2d.search import GridSearch
    from ogr_slip2d.surface import SlipCircle
    out = {}
    for mid in PUBLISHED:
        met = build_method(p, mid, 30)
        r = GridSearch(method=met, num_slices=30, min_area=0.0) \
            .evaluate_circle(p, SlipCircle(centre_x=CIRCLE[0],
                                           centre_y=CIRCLE[1],
                                           radius=CIRCLE[2]))
        out[mid] = r.fos
    return out


_SHARED: dict = {}


def _both():
    """The three factors with the flag on (as the API creates the grid) and
    off, computed once for the file."""
    if not _SHARED:
        ws, pid, out = _with_grid_from_the_api()
        p = ws.get(pid).project
        assert out["water_table_as_data"] is True
        _SHARED["on"] = _factors(p)
        p.water_pressure_grid.water_table_as_data = False
        _SHARED["off"] = _factors(p)
    return _SHARED


class TestTheVerificationProblem:

    def test_the_three_factors_with_the_water_table_as_data(self):
        got = _both()["on"]
        for mid, ref in PUBLISHED.items():
            assert abs(got[mid] - ref) <= 0.003 * ref, (mid, got[mid], ref)

    def test_without_it_the_grid_alone_is_well_below(self):
        got = _both()["off"]
        for mid, ref in PUBLISHED.items():
            assert got[mid] < 0.975 * ref, (mid, got[mid], ref)


class TestWhoTurnsItOn:

    def test_a_grid_edited_through_the_api_keeps_its_value(self):
        from ogr_api import call
        ws, pid, _ = _with_grid_from_the_api(water_table_as_data=False)
        assert ws.get(pid).project.water_pressure_grid \
            .water_table_as_data is False
        out = call(ws, "water_grid_set", project_id=pid, allow_suction=True)
        assert out["water_table_as_data"] is False
        out = call(ws, "water_grid_set", project_id=pid,
                   water_table_as_data=True)
        assert out["water_table_as_data"] is True

    def test_a_total_head_grid_is_told(self):
        from ogr_api import Workspace, call
        ws = Workspace()
        pid = ws.add(_lanester()).id
        out = call(ws, "water_grid_set", project_id=pid,
                   points=[[x, y, y + u / 9.81] for x, y, u in GRID],
                   value_type="total_head")
        assert out["water_table_as_data"] is True
        assert any("water_table_as_data" in n for n in out["notes"])

    def test_the_dialog_turns_it_on_in_a_new_grid(self):
        from PySide6.QtWidgets import QApplication
        from ogr_gui.dialogs.water_pressure_grid_dialog import (
            WaterPressureGridDialog)
        QApplication.instance() or QApplication([])
        p = _lanester()
        p.settings.groundwater.method = "grid_pore_pressure"
        d = WaterPressureGridDialog(p)
        try:
            assert d.chk_water_table.isChecked()
            assert d.chk_water_table.isEnabled()
            d._append_row(26.5, 9.0, 20.0)
            d._accept()
            assert p.water_pressure_grid.water_table_as_data is True
        finally:
            d.deleteLater()

    def test_the_dialog_keeps_an_edited_grids_value(self):
        from PySide6.QtWidgets import QApplication
        from ogr_core.hydraulic.water_pressure_grid import WaterPressureGrid
        from ogr_gui.dialogs.water_pressure_grid_dialog import (
            WaterPressureGridDialog)
        QApplication.instance() or QApplication([])
        p = _lanester()
        p.settings.groundwater.method = "grid_pore_pressure"
        p.water_pressure_grid = WaterPressureGrid(points=list(GRID))
        d = WaterPressureGridDialog(p)
        try:
            assert not d.chk_water_table.isChecked()
            d._accept()
            assert p.water_pressure_grid.water_table_as_data is False
        finally:
            d.deleteLater()

    def test_the_dialog_greys_it_out_with_a_total_head_grid(self):
        from PySide6.QtWidgets import QApplication
        from ogr_gui.dialogs.water_pressure_grid_dialog import (
            WaterPressureGridDialog)
        QApplication.instance() or QApplication([])
        p = _lanester()
        p.settings.groundwater.method = "grid_total_head"
        d = WaterPressureGridDialog(p)
        try:
            assert not d.chk_water_table.isEnabled()
        finally:
            d.deleteLater()
