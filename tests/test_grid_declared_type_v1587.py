# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.587 -- the type a script declares for a water pressure grid stays with
its points when the grid is edited.

WHAT INVARIANT THIS PROTECTS.

``WaterPressureGrid(value_type=...)`` keeps the type its builder believed
the values have (``declared_type``; never written to a file, where the
loader turns it into the groundwater method). The analysis refuses a model
whose method contradicts it (``check_analysis_settings``,
``test_block4_v1202``). Until v0.1.586 the API's ``water_grid_set`` and the
window's dialog rebuilt the grid without it: a change of interpolation, or
the dialog accepted with nothing changed, took the refusal away and the
analysis read the values in the method's sense without a word (measured:
refused before ``water_grid_set(interpolation="idw")``, computed after).

1. A change that keeps the points keeps the declared type, and the refusal
   with it -- through the API and through the dialog.
2. New points are read as the groundwater method says, as they always were:
   the declared type goes (the method is what the dialog shows and what
   ``value_type`` of the API sets).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

POINTS = [(0.0, 0.0, 1.0), (10.0, 0.0, 2.0), (0.0, 10.0, 3.0)]


def _contradicted():
    """A model read as pore pressure, its grid declared as total head."""
    from ogr_core.hydraulic import GridValueType, WaterPressureGrid
    from test_block4_v1202 import _grid_project
    p = _grid_project("grid_pore_pressure")
    p.water_pressure_grid = WaterPressureGrid(
        points=list(POINTS), value_type=GridValueType.TOTAL_HEAD)
    return p


def _refused(p) -> bool:
    from ogr_slip2d.analysis_runner import check_analysis_settings
    return any("grid_total_head" in m for m in check_analysis_settings(p))


class TestTheApi:

    def test_the_premise(self):
        assert _refused(_contradicted())

    def test_a_change_of_options_keeps_the_type(self):
        from ogr_api import Workspace, call
        ws = Workspace()
        pid = ws.add(_contradicted()).id
        call(ws, "water_grid_set", project_id=pid, interpolation="idw")
        call(ws, "water_grid_set", project_id=pid, allow_suction=True)
        assert _refused(ws.get(pid).project)

    def test_new_points_take_the_methods_type(self):
        from ogr_api import Workspace, call
        ws = Workspace()
        pid = ws.add(_contradicted()).id
        call(ws, "water_grid_set", project_id=pid,
             points=[list(q) for q in POINTS])
        p = ws.get(pid).project
        assert p.water_pressure_grid.declared_type is None
        assert not _refused(p)


class TestTheDialog:

    def _dialog(self, p):
        from PySide6.QtWidgets import QApplication
        from ogr_gui.dialogs.water_pressure_grid_dialog import (
            WaterPressureGridDialog)
        QApplication.instance() or QApplication([])
        return WaterPressureGridDialog(p)

    def test_accepted_unchanged_it_keeps_the_type(self):
        p = _contradicted()
        d = self._dialog(p)
        try:
            d._accept()
        finally:
            d.deleteLater()
        assert _refused(p)

    def test_with_its_points_edited_the_type_goes(self):
        p = _contradicted()
        d = self._dialog(p)
        try:
            d._append_row(5.0, 5.0, 4.0)
            d._accept()
        finally:
            d.deleteLater()
        assert p.water_pressure_grid.declared_type is None
        assert not _refused(p)
