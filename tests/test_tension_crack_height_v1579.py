# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.579 (D546, OGR-Core 0.2.31) — a tension crack filled to a HEIGHT above
its own boundary.

The reference fills a crack "to a depth" measured from the Tension Crack
boundary, not from the top. With a horizontal boundary that is a fixed
elevation (``FILLED_BELOW_ELEVATION``); with an inclined one it is not, and no
mode of OGR could say it until OGR-Core 0.2.31 added
``WaterLevelMode.FILLED_HEIGHT_ABOVE_BOUNDARY`` and
``TensionCrackProperties.height``: the water stands ``height`` over the
boundary at the wall of each surface (``slicer`` passes the boundary's
elevation at the wall as ``crack_bottom_y``).

The external reference (rule 1) is problem 27, analysis 4, of the reference's
slope stability verification manual: its original file converted by the bank
(``_tools/slide2_a_ogr.py``), written out here in SI, with the inclined crack
boundary from (30.785, 26.822) to (60.96, 30.175) m and 6 ft of water. On the
reference's own critical circle, four methods within 0.1 % of the factors the
reference reports (with the crack taken as full, as the bank converted it
until v0.1.578, they were 3.0 to 3.6 % low).

Rule 7: the height moves the factor. And the three doors ask the core's rule
``tension_crack_height_refusal`` (finite and at least 0): the analysis, the
API's ``tension_crack_set``, and the dialog, whose field cannot go below 0.

Cost: a few single-circle evaluations and one dialog. About 1 s.
"""
from __future__ import annotations

_FT = 0.3048
_EXT = [(0.0, 4.572), (8.8392, 7.3152), (15.5448, 7.9248), (23.7744, 17.0688),
        (28.6512, 19.812), (34.4424, 19.5072), (40.5384, 17.0688),
        (49.0728, 17.6784), (60.96, 23.1648), (60.96, 30.1752), (60.96, 33.528),
        (42.0624, 31.3944), (30.7848, 26.8224), (19.2106934261, 22.2295005657),
        (11.5824, 19.2024), (6.7056, 20.4216), (0.0, 20.7264)]
_WT = [(0.0, 20.7264), (6.7056, 20.4216), (11.5824, 19.2024),
       (19.2106934261, 22.2295005657), (25.2984, 23.7744), (31.6992, 24.9936),
       (37.1856, 25.908), (42.672, 26.5176), (60.96, 28.3464)]
_CRACK = [(30.7848, 26.8224), (60.96, 30.1752)]
#: the reference's critical circle (ft) and its factors on it
_CIRCLE = (59.52 * _FT, 219.21 * _FT, 157.68 * _FT)
_REF = {"bishop_simplified": 1.51117, "spencer": 1.51042,
        "janbu_corrected": 1.5198, "gle_morgenstern_price": 1.51035}


def _model(mode="height", height=6.0 * _FT):
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.geometry.tension_crack import (TensionCrackProperties,
                                                 WaterLevelMode)
    from ogr_core.materials import Material, PorePressureType
    from ogr_core.materials.builtin_models import MohrCoulomb
    from ogr_core.project import Project

    p = Project("027-4")
    ext = Polyline(vertices=[Vertex(x, y) for x, y in _EXT], closed=True)
    ext.ensure_ccw()
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    p.add_boundary(Boundary(polyline=Polyline(
        vertices=[Vertex(x, y) for x, y in _WT], closed=False),
        btype=BoundaryType.WATER_TABLE))
    p.add_boundary(Boundary(polyline=Polyline(
        vertices=[Vertex(x, y) for x, y in _CRACK], closed=False),
        btype=BoundaryType.TENSION_CRACK))
    m = Material(name="Soil 1", unit_weight=18.28498079170301,
                 sat_unit_weight=19.510263009703728,
                 strength=MohrCoulomb(cohesion=23.94012949016792,
                                      friction_angle=14.0),
                 pore_pressure=PorePressureType.WATER_TABLE)
    m.use_sat_unit_weight = True
    m.auto_hu = True
    p.materials = [m]
    p.settings.groundwater.pore_fluid_unit_weight = 9.802257744005736
    p.settings.methods.num_slices = 25
    p.settings.methods.tolerance = 1e-4      # the bank's
    modes = {"height": WaterLevelMode.FILLED_HEIGHT_ABOVE_BOUNDARY,
             "filled": WaterLevelMode.FILLED}
    p.tension_crack_properties = TensionCrackProperties(
        mode=modes[mode], height=height)
    return p


def _fos(p, method):
    from ogr_slip2d.analysis_runner import build_method
    from ogr_slip2d.search import GridSearch
    from ogr_slip2d.surface import SlipCircle
    cx, cy, r = _CIRCLE
    ev = GridSearch(method=build_method(p, method, 25), num_slices=25,
                    min_area=0.0)
    res = ev.evaluate_circle(p, SlipCircle(centre_x=cx, centre_y=cy, radius=r))
    assert res is not None and res.is_valid, method
    return res.fos


class TestTheReferenceProblem:

    def test_four_methods_within_a_tenth_of_a_percent(self):
        p = _model()
        for method, ref in _REF.items():
            f = _fos(p, method)
            assert abs(f / ref - 1.0) < 1e-3, (method, f, ref)

    def test_the_full_crack_it_was_converted_to_is_3_percent_low(self):
        """The control: what the bank gave until v0.1.578."""
        p = _model("filled")
        f = _fos(p, "spencer")
        assert -0.04 < f / _REF["spencer"] - 1.0 < -0.025, f


class TestTheHeightMovesTheFactor:
    """Rule 7: a higher water column pushes harder and lowers the factor."""

    def test_more_water_less_factor(self):
        f = [_fos(_model(height=h), "spencer") for h in (0.0, 1.0, 1.8288, 3.0)]
        assert f[0] > f[1] > f[2] > f[3], f

    def test_no_water_is_a_dry_crack(self):
        from ogr_core.geometry.tension_crack import TensionCrackProperties, WaterLevelMode
        dry = _model()
        dry.tension_crack_properties = TensionCrackProperties(mode=WaterLevelMode.DRY)
        assert abs(_fos(_model(height=0.0), "spencer") - _fos(dry, "spencer")) < 1e-12


class TestTheDoorsAskTheRule:

    def test_the_analysis(self):
        from ogr_slip2d.analysis_runner import check_analysis_settings
        assert not [x for x in check_analysis_settings(_model())
                    if "tension crack" in str(x)]
        said = [str(x) for x in check_analysis_settings(_model(height=-1.0))]
        assert any("measured from the crack's boundary" in x for x in said), said

    def test_the_api(self):
        """``tension_crack_set``: the mode reads ``height``, the core's rule
        refuses a negative or non-finite one, and another mode refuses it."""
        from ogr_api import Conflict, InvalidArgument, Workspace, call
        ws = Workspace()
        try:
            pid = ws.add(_model("filled")).id
            # a negative height reaches the core's rule; NaN and infinity are
            # refused one step earlier, by the API's own number check
            for bad, says in ((-1.0, "crack's boundary"), (float("nan"), ""),
                              (float("inf"), "")):
                try:
                    call(ws, "tension_crack_set", project_id=pid,
                         mode="filled_height_above_boundary", height=bad)
                except InvalidArgument as e:
                    assert says in str(e), e
                else:
                    raise AssertionError("height %r accepted" % bad)
            for wrong in (lambda: call(ws, "tension_crack_set", project_id=pid,
                                       mode="filled_height_above_boundary"),):
                try:
                    wrong()
                except InvalidArgument:
                    pass
                else:
                    raise AssertionError("the mode without its height accepted")
            try:
                call(ws, "tension_crack_set", project_id=pid,
                     mode="filled_to_depth", depth=1.0, height=1.0)
            except Conflict:
                pass
            else:
                raise AssertionError("height accepted with another mode")
            out = call(ws, "tension_crack_set", project_id=pid,
                       mode="filled_height_above_boundary", height=6.0 * _FT)
            assert abs(out["tension_crack"]["height"] - 6.0 * _FT) < 1e-12
            assert out["tension_crack"]["mode"] == "filled_height_above_boundary"
        finally:
            ws.shutdown()

    def test_the_dialog_round_trip(self):
        from PySide6.QtWidgets import QApplication
        from ogr_core.geometry.tension_crack import WaterLevelMode
        from ogr_gui.dialogs.tension_crack_dialog import DefineTensionCrackDialog
        QApplication.instance() or QApplication([])
        p = _model(height=1.25)
        d = DefineTensionCrackDialog(p)
        try:
            assert d.cb_mode.currentData() == WaterLevelMode.FILLED_HEIGHT_ABOVE_BOUNDARY
            assert d.sb_height.isEnabled() and not d.sb_depth.isEnabled()
            assert d.sb_height.value() == 1.25
            assert d.sb_height.minimum() == 0.0
            d.sb_height.setValue(2.5)
            props = d.result_properties()
            assert (props.mode, props.height) == (
                WaterLevelMode.FILLED_HEIGHT_ABOVE_BOUNDARY, 2.5)
        finally:
            d.deleteLater()
