# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""A table sorts its numbers as numbers, and each row is of one object
(v0.1.605, D522).

Invariants:

* the Result Table of Interpret orders #, factor, area and slices by value,
  with the same decimals on screen as before;
* the property tables show, in every row, the data of the material that row
  names. With the sorting on while the cells went in, a row moved as soon as
  its name was written and the rest of it landed in another: four materials
  gave two empty rows and a unit weight under the wrong name. Compared here
  with what the dialog collects from the model, which was right.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).parent))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QTableWidget  # noqa: E402

_UP, _DOWN = Qt.SortOrder.AscendingOrder, Qt.SortOrder.DescendingOrder


def _column(table, c) -> list:
    return [table.item(r, c).text() for r in range(table.rowCount())]


def _rows(table) -> list:
    return [[table.item(r, c).text() if table.item(r, c) else None
             for c in range(table.columnCount())]
            for r in range(table.rowCount())]


class TestTheResultTable:

    def _table(self, surfaces):
        """The table over made-up surfaces: factor, area and slices."""
        import ogr_slip2d.interpretation as interpretation
        from ogr_core.project.demo import build_demo_project
        from ogr_gui.interpret_window import InterpretWindow
        QApplication.instance() or QApplication([])
        win = InterpretWindow(build_demo_project(), {}, None)
        kept = interpretation.surface_area
        try:
            interpretation.surface_area = lambda r: r.area
            win.search_result = SimpleNamespace(user_evaluations=[])
            win._valid_surfaces = lambda: [SimpleNamespace(
                fos=f, area=a, slices=[None] * n,
                surface=SimpleNamespace(to_dict=lambda: {"type": "circle"}))
                for f, a, n in surfaces]
            win._leave_slice_query = lambda: None
            dlg = win._add_result_table()
            table = dlg.findChild(QTableWidget)
            out = {}
            out["opened"] = _column(table, 0)
            for c in (0, 1, 3, 4):
                for order in (_UP, _DOWN):
                    table.sortItems(c, order)
                    out[c, order] = _column(table, c)
            dlg.close()
            return out
        finally:
            interpretation.surface_area = kept
            win.close()

    def test_every_numeric_column(self):
        n = 12
        out = self._table([(100.0, 9.0, 9), (2.5, 1000.0, 100),
                           (12.0, 30.0, 25)]
                          + [(20.0 + i, 40.0 + i, 26 + i)
                             for i in range(n - 3)])
        assert out["opened"] == [str(i) for i in range(n)]
        for c in (0, 1, 3, 4):
            up = [float(t) for t in out[c, _UP]]
            assert up == sorted(up), (c, up)
            assert out[c, _DOWN] == out[c, _UP][::-1], c
        # the decimals of always
        assert out[1, _UP][0] == "2.5000" and out[1, _UP][-1] == "100.0000"
        assert out[3, _UP][0] == "9.0" and out[3, _UP][-1] == "1000.0"


class TestThePropertiesTable:

    def _dialog(self, what="materials"):
        import copy
        from ogr_core.project.demo import build_demo_project
        from ogr_gui.dialogs.properties_table_dialog import (
            PropertiesTableDialog)
        QApplication.instance() or QApplication([])
        p = build_demo_project()
        base = p.materials[0]
        p.materials.clear()
        for name, weight, sat in (("Clay", 20.0, None), ("Alluvium", 9.5, 21.0),
                                  ("Zinc", 100.0, None), ("Bed", 18.0, 19.0)):
            m = copy.deepcopy(base)
            m.id, m.name, m.unit_weight = name, name, weight
            if sat is not None:
                m.use_sat_unit_weight, m.sat_unit_weight = True, sat
            p.materials.append(m)
        return PropertiesTableDialog(p, what)

    def test_each_row_is_of_its_material(self):
        from ogr_gui.dialogs.properties_table_dialog import _fmt
        dlg = self._dialog()
        model = [[_fmt(v) for v in row] for row in dlg._collect()[1]]
        # as opened, in the order of the model
        assert _rows(dlg.table) == model
        # and after sorting by any column, the same rows
        for c in range(dlg.table.columnCount()):
            dlg.table.sortItems(c, _UP)
            assert sorted(_rows(dlg.table)) == sorted(model), c

    def test_its_numbers_sort_as_numbers(self):
        dlg = self._dialog()
        dlg.table.sortItems(2, _UP)
        assert _column(dlg.table, 2) == ["9.5", "18", "20", "100"]
        # the empty cells of a column of numbers go after the numbers
        dlg.table.sortItems(3, _UP)
        assert _column(dlg.table, 3) == ["19", "21", "—", "—"]


class TestTheSupportsTable:

    def test_the_points_sort_by_their_coordinates(self):
        """v0.1.609 -- as text, x = 100 came before 20 and before 5."""
        from types import SimpleNamespace
        from ogr_gui.dialogs.properties_table_dialog import (
            PropertiesTableDialog)
        QApplication.instance() or QApplication([])

        def end(x):
            return SimpleNamespace(x=x, y=20.0)
        supports = [SimpleNamespace(head=end(x), tail=end(x + 1.0),
                                    support_type=SimpleNamespace(TYPE_ID="x"))
                    for x in (100.0, 5.0, 20.0)] + [SimpleNamespace(
                        head=None, tail=None,
                        support_type=SimpleNamespace(TYPE_ID="x"))]
        dlg = PropertiesTableDialog(SimpleNamespace(supports=supports),
                                    "supports")
        dlg.table.sortItems(2, _UP)
        assert _column(dlg.table, 2) == [
            "(5.000, 20.000)", "(20.000, 20.000)", "(100.000, 20.000)", "—"]


class TestTheCell:

    def test_a_number_of_numpy(self):
        import numpy as np
        from ogr_gui.widgets.number_item import NumberItem
        QApplication.instance() or QApplication([])
        table = QTableWidget(3, 1)
        for r, v in enumerate((100.0, 2.5, 12.0)):
            table.setItem(r, 0, NumberItem(str(v), np.float64(v)))
        table.sortItems(0, _UP)
        assert _column(table, 0) == ["2.5", "12.0", "100.0"]

    def test_what_is_not_a_number_goes_last(self):
        from ogr_gui.widgets.number_item import NumberItem
        QApplication.instance() or QApplication([])
        table = QTableWidget(4, 1)
        for r, v in enumerate((float("nan"), 3.0, None, -1.0)):
            table.setItem(r, 0, NumberItem(str(v), v))
        table.sortItems(0, _UP)
        assert _column(table, 0)[:2] == ["-1.0", "3.0"]
