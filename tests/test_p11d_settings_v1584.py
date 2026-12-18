# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.584 (D544, D500, D501) -- the three method settings of OGR-Core 0.2.32
at the doors that write them: the API (``settings_set``) and the Methods
page of Project Settings.

WHAT INVARIANT THIS PROTECTS.

1. **One rule, three doors.** The API refuses what the core's rule refuses
   (``corps1_interslice_angle_refusal``, ``janbu_gps_thrust_ratio_refusal``,
   and the choices of ``ordinary_pore_force``) and takes what it accepts,
   null for the angle included; the analysis asks the same rules
   (``check_analysis_settings``, tested with each method).
2. **The dialog writes what it shows** -- and leaves untouched what the user
   did not touch: 1/3 shows as 0.333, and accepting the dialog must not
   store 0.333, which would rewrite the file and make every result stale.
3. **Rule 7 in the dialog.** Each control is greyed out while its method is
   not ticked, as the interslice function is with GLE.
"""
from __future__ import annotations

_KEEP: list = []


def _ws():
    from ogr_api import Workspace, call
    ws = Workspace()
    pid = call(ws, "project_new", name="p11d")["project_id"]
    return ws, pid


def _set(ws, pid, changes):
    from ogr_api import call
    return call(ws, "settings_set", project_id=pid, changes=changes)


def _refused(fn):
    from ogr_api.errors import OgrApiError as ApiError
    try:
        fn()
    except ApiError as exc:
        return exc
    raise AssertionError("not refused")


class TestTheApi:

    def test_the_angle(self):
        ws, pid = _ws()
        _set(ws, pid, {"advanced.corps1_interslice_angle_deg": 19.4})
        adv = ws.get(pid).project.settings.advanced
        assert adv.corps1_interslice_angle_deg == 19.4
        _set(ws, pid, {"advanced.corps1_interslice_angle_deg": None})
        assert adv.corps1_interslice_angle_deg is None
        exc = _refused(lambda: _set(
            ws, pid, {"advanced.corps1_interslice_angle_deg": 90.0}))
        assert "Corps of Engineers #1" in str(exc)
        assert adv.corps1_interslice_angle_deg is None

    def test_the_line_of_thrust(self):
        ws, pid = _ws()
        _set(ws, pid, {"advanced.janbu_gps_thrust_ratio": 0.4})
        adv = ws.get(pid).project.settings.advanced
        assert adv.janbu_gps_thrust_ratio == 0.4
        for bad in (0.0, 1.0, -0.2):
            exc = _refused(lambda: _set(
                ws, pid, {"advanced.janbu_gps_thrust_ratio": bad}))
            assert "line of thrust" in str(exc), bad
        assert adv.janbu_gps_thrust_ratio == 0.4

    def test_the_form_of_the_pore_force(self):
        ws, pid = _ws()
        _set(ws, pid, {"advanced.ordinary_pore_force": "side_water_thrusts"})
        adv = ws.get(pid).project.settings.advanced
        assert adv.ordinary_pore_force == "side_water_thrusts"
        _refused(lambda: _set(
            ws, pid, {"advanced.ordinary_pore_force": "neither"}))
        assert adv.ordinary_pore_force == "side_water_thrusts"

    def test_settings_get_says_the_ranges(self):
        from ogr_api import call
        ws, pid = _ws()
        got = call(ws, "settings_get", project_id=pid, section="advanced")
        text = repr(got)
        assert "above -90 and below 90" in text
        assert "above 0 and below 1" in text
        assert "side_water_thrusts" in text


def _page(project_settings):
    from PySide6.QtWidgets import QApplication
    from ogr_gui.dialogs.project_settings_dialog import ProjectSettingsDialog
    QApplication.instance() or QApplication([])
    d = ProjectSettingsDialog(project_settings)
    _KEEP.append(d)
    return d.pages[1]


class TestTheMethodsPage:

    def test_untouched_values_are_kept(self):
        from ogr_core.project import ProjectSettings
        s = ProjectSettings()
        before = s.to_dict()["advanced"] if "advanced" in s.to_dict() \
            else s.to_dict()
        page = _page(s)
        page.apply()
        assert s.advanced.janbu_gps_thrust_ratio == 1.0 / 3.0
        assert s.advanced.corps1_interslice_angle_deg is None
        assert s.advanced.ordinary_pore_force == "turnbull_hvorslev"
        after = s.to_dict()["advanced"] if "advanced" in s.to_dict() \
            else s.to_dict()
        assert after == before

    def test_what_is_set_is_written(self):
        from ogr_core.project import ProjectSettings
        s = ProjectSettings()
        page = _page(s)
        page.checkboxes["corps_engineers_1"].setChecked(True)
        page.checkboxes["ordinary_fellenius"].setChecked(True)
        page.chk_corps1_angle.setChecked(True)
        page.dsp_corps1_angle.setValue(19.4)
        page.cbo_ordinary_water.setCurrentIndex(
            page.cbo_ordinary_water.findData("side_water_thrusts"))
        page.dsp_janbu_ratio.setValue(0.4)
        page.apply()
        assert s.advanced.corps1_interslice_angle_deg == 19.4
        assert s.advanced.ordinary_pore_force == "side_water_thrusts"
        assert s.advanced.janbu_gps_thrust_ratio == 0.4

    def test_a_control_is_grey_while_its_method_is_not_ticked(self):
        from ogr_core.project import ProjectSettings
        s = ProjectSettings()
        s.methods.enabled_methods = ["bishop_simplified"]
        page = _page(s)
        assert not page.chk_corps1_angle.isEnabled()
        assert not page.dsp_corps1_angle.isEnabled()
        assert not page.cbo_ordinary_water.isEnabled()
        assert not page.dsp_janbu_ratio.isEnabled()
        page.checkboxes["corps_engineers_1"].setChecked(True)
        assert page.chk_corps1_angle.isEnabled()
        assert not page.dsp_corps1_angle.isEnabled()
        page.chk_corps1_angle.setChecked(True)
        assert page.dsp_corps1_angle.isEnabled()
        page.checkboxes["ordinary_fellenius"].setChecked(True)
        assert page.cbo_ordinary_water.isEnabled()

    def test_a_file_value_outside_the_range_is_shown_as_it_is(self):
        from ogr_core.project import ProjectSettings
        s = ProjectSettings()
        s.advanced.corps1_interslice_angle_deg = 95.0
        s.advanced.janbu_gps_thrust_ratio = 1.5
        page = _page(s)
        assert page.dsp_corps1_angle.value() == 95.0
        assert page.dsp_janbu_ratio.value() == 1.5
        page.apply()
        assert s.advanced.corps1_interslice_angle_deg == 95.0
        assert s.advanced.janbu_gps_thrust_ratio == 1.5
