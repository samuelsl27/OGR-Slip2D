# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""A table of numbers accepted with nothing touched changes no number
(v0.1.617, D559).

**The invariant.** The dialogs show a coordinate with four decimals or a
pressure with six figures, and read the model back from what they show: OK
with nothing edited moved a grid point at an elevation of 4171234.5 to
4171230, and the time of a stage from 2678400.5 s to 2678400. Now

1. what nobody writes comes back bit for bit, in the water pressure grid, the
   coordinates of a boundary, the vertices being drawn, the transient stages
   and the support sets;
2. writing in a cell changes that cell alone, and what the user writes is the
   user's, also when it is the very text the cell was showing;
3. a cell opens with its whole number, so that changing one figure does not
   lose the ones the table does not show.

The numbers compared are the ones put in, with ``==``: no tolerance.
"""
from __future__ import annotations

import os
from contextlib import contextmanager

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt                                   # noqa: E402
from PySide6.QtTest import QTest                                # noqa: E402
from PySide6.QtWidgets import (                                 # noqa: E402
    QApplication, QDialog, QLineEdit, QStyleOptionViewItem, QTableWidget)

T = 1.0 / 3.0


def _app():
    return QApplication.instance() or QApplication([])


@contextmanager
def _open(dialog):
    try:
        yield dialog
    finally:
        dialog.close()
        dialog.deleteLater()


def _editor(table, row, col):
    d = table.itemDelegateForColumn(col)
    index = table.model().index(row, col)
    ed = d.createEditor(table.viewport(), QStyleOptionViewItem(), index)
    d.setEditorData(ed, index)
    return d, ed, index


def _write(table, row, col, text):
    """``text`` typed over the cell, as the view does it: the editor opens
    with everything selected."""
    d, ed, index = _editor(table, row, col)
    ed.selectAll()
    QTest.keyClicks(ed, text)
    d.setModelData(ed, table.model(), index)
    ed.deleteLater()


# ======================================================================
class TestTheCell:

    def _table(self):
        from ogr_gui.widgets.number_box import number_cell, number_columns
        _app()
        t = QTableWidget(1, 1)
        number_columns(t, 0)
        t.setItem(0, 0, number_cell(T, "0.3333"))
        return t

    def test_opened_and_left_it_keeps_its_number(self):
        from ogr_gui.widgets.number_box import cell_number
        t = self._table()
        d, ed, index = _editor(t, 0, 0)
        assert float(ed.text()) == T, ed.text()
        d.setModelData(ed, t.model(), index)
        assert t.item(0, 0).text() == "0.3333"
        assert cell_number(t.item(0, 0)) == T

    def test_the_text_shown_written_by_the_user_is_the_users(self):
        from ogr_gui.widgets.number_box import cell_number
        t = self._table()
        _write(t, 0, 0, "0.3333")
        assert cell_number(t.item(0, 0)) == 0.3333

    def test_a_text_set_by_the_program_counts_too(self):
        from ogr_gui.widgets.number_box import cell_number
        t = self._table()
        t.item(0, 0).setText("2.5")
        assert cell_number(t.item(0, 0)) == 2.5

    def test_in_a_real_view(self):
        """The view's own order of calls: open, type, Enter; open, Enter."""
        from ogr_gui.widgets.number_box import cell_number
        t = self._table()
        t.show()
        try:
            for typed, value in ((None, T), ("0.3333", 0.3333),
                                 ("7", 7.0)):
                t.editItem(t.item(0, 0))
                ed = t.viewport().findChild(QLineEdit)
                assert ed is not None
                if typed:
                    ed.selectAll()
                    QTest.keyClicks(ed, typed)
                QTest.keyClick(ed, Qt.Key.Key_Return)
                QApplication.processEvents()
                ed.setParent(None)
                assert cell_number(t.item(0, 0)) == value, typed
        finally:
            t.close()
            t.deleteLater()

    def test_no_number_is_said(self):
        from ogr_gui.widgets.number_box import cell_number
        t = self._table()
        t.item(0, 0).setText("")
        for item in (None, t.item(0, 0)):
            try:
                cell_number(item)
            except ValueError:
                continue
            raise AssertionError("a cell with no number gave one")


# ======================================================================
class TestTheWaterPressureGrid:

    #: a UTM northing, which six figures cannot say
    POINTS = [(T, 2 * T, 10 * T), (654321.25, 4171234.5, T)]

    def _project(self):
        from ogr_core.hydraulic import WaterPressureGrid
        from ogr_core.project import Project
        p = Project()
        p.water_pressure_grid = WaterPressureGrid(points=list(self.POINTS))
        p.is_dirty = False
        return p

    def _dialog(self, p):
        from ogr_gui.dialogs.water_pressure_grid_dialog import (
            WaterPressureGridDialog)
        _app()
        return _open(WaterPressureGridDialog(p))

    def test_untouched(self):
        p = self._project()
        with self._dialog(p) as d:
            d._accept()
        assert p.water_pressure_grid.points == self.POINTS
        assert p.is_dirty is False, "nothing changed"

    def test_an_option_changed_moves_no_point(self):
        p = self._project()
        with self._dialog(p) as d:
            d.spn_nb.setValue(d.spn_nb.value() + 1)
            d._accept()
        assert p.water_pressure_grid.points == self.POINTS
        assert p.is_dirty is True

    def test_one_cell_edited(self):
        p = self._project()
        with self._dialog(p) as d:
            _write(d.table, 1, 0, "10")
            d._accept()
        assert p.water_pressure_grid.points == [
            self.POINTS[0], (10.0, 4171234.5, T)]
        assert p.is_dirty is True


# ======================================================================
class TestTheCoordinates:

    PTS = [(T, 2 * T), (10 * T, T), (10.0, 20 * T), (T / 7, 5.0)]

    def _boundary(self):
        from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
        return Boundary(polyline=Polyline([Vertex(x, y)
                                           for x, y in self.PTS]),
                        btype=BoundaryType.MATERIAL)

    def _dialog(self):
        from ogr_gui.dialogs.boundary_dialogs import EditCoordinatesDialog
        _app()
        return _open(EditCoordinatesDialog(self._boundary()))

    @staticmethod
    def _points(d):
        d._accept()
        return [(v.x, v.y) for v in d.result_boundary().vertices]

    def test_untouched(self):
        with self._dialog() as d:
            assert self._points(d) == self.PTS

    def test_a_row_moved_takes_its_numbers(self):
        with self._dialog() as d:
            d.table.setCurrentCell(0, 0)
            d._move_row(+1)
            assert d.table.currentRow() == 1
            a, b, *rest = self.PTS
            assert self._points(d) == [b, a, *rest]

    def test_one_cell_edited(self):
        with self._dialog() as d:
            _write(d.table, 2, 1, "0.3333")
            assert self._points(d) == [
                self.PTS[0], self.PTS[1], (10.0, 0.3333), self.PTS[3]]

    def test_the_vertices_being_drawn(self):
        """The table of the drawing in progress: a point snapped to a vertex
        has to stay on it."""
        from ogr_gui.main_window import MainWindow
        _app()
        w = MainWindow()
        real = QDialog.exec
        try:
            for edited in (False, True):
                w.canvas._draw_points = list(self.PTS)

                def accept(dlg):
                    if edited:
                        _write(dlg.findChild(QTableWidget), 1, 0, "3")
                    return QDialog.DialogCode.Accepted
                QDialog.exec = accept
                w.canvas._show_coord_table_dialog()
                want = list(self.PTS)
                if edited:
                    want[1] = (3.0, self.PTS[1][1])
                assert w.canvas._draw_points == want
        finally:
            QDialog.exec = real
            w.canvas._draw_points = []
            w.project.is_dirty = False
            w.close()
            w.deleteLater()


# ======================================================================
class TestTheTransientStages:

    STAGES = [{"time": T * 1e6, "calculate_sf": True, "label": "a"},
              {"time": 2678400.5, "calculate_sf": False, "label": "b"}]

    def _settings(self):
        from ogr_core.project import Project
        gw = Project().settings.groundwater
        gw.set_transient(True, [dict(s) for s in self.STAGES],
                         tolerance=1e-10 * T)
        return gw

    def _dialog(self, gw):
        from ogr_gui.dialogs.transient_stages_dialog import (
            TransientStagesDialog)
        _app()
        return _open(TransientStagesDialog(gw))

    def test_untouched(self):
        gw = self._settings()
        with self._dialog(gw) as d:
            d._accept()
        assert gw.transient_stages == self.STAGES
        assert gw.transient_tolerance == 1e-10 * T

    def test_one_cell_edited(self):
        gw = self._settings()
        with self._dialog(gw) as d:
            _write(d.table, 0, 0, "86400")
            d._accept()
        assert [s["time"] for s in gw.transient_stages] == [86400.0,
                                                            2678400.5]


# ======================================================================
class TestTheSupportSets:

    TABLE = [(0.0, 100 * T), (T, 200 * T), (1.0, 50.0)]

    @staticmethod
    def _table_field(cls):
        return getattr(cls, "TABLE_FIELD", None) or (
            "points" if cls.TYPE_ID == "user_defined" else None)

    def _set(self, cls):
        """One of ``cls`` whose numbers no fixed count of decimals says."""
        st = cls()
        for name, (default, _unit, _desc) in cls.PARAMETERS.items():
            if isinstance(default, float):
                setattr(st, name, (default or 1.0) + T * 1e-3)
        if self._table_field(cls):
            setattr(st, self._table_field(cls), list(self.TABLE))
        # the shape that reads the table: with another one it is greyed out
        if getattr(cls, "TABLE_SHOWN_FOR", None):
            setattr(st, cls.MODE_FIELD, cls.TABLE_SHOWN_FOR[0])
        return st

    @staticmethod
    def _dialog(st):
        from ogr_core.project import Project
        from ogr_gui.dialogs.define_support_dialog import DefineSupportDialog
        _app()
        p = Project()
        p.support_types = [st]
        return p, _open(DefineSupportDialog(p))

    def test_untouched_every_type(self):
        from ogr_gui.dialogs.define_support_dialog import support_registry
        assert len(support_registry()) >= 9
        for tid, cls in support_registry().items():
            st = self._set(cls)
            before = {k: v for k, v in st.to_dict().items()
                      if k != "_extras"}       # what the dialog adds of its own
            p, opened = self._dialog(st)
            with opened as d:
                d.accept()
            after = p.support_types[0].to_dict()
            assert {k: after.get(k) for k in before} == before, tid

    def test_one_cell_edited(self):
        from ogr_gui.dialogs.define_support_dialog import support_registry
        for tid in ("user_defined", "retaining_wall_efp"):
            cls = support_registry()[tid]
            p, opened = self._dialog(self._set(cls))
            with opened as d:
                _write(d.param_panel._user_table, 1, 1, "66.667")
                d.accept()
            got = getattr(p.support_types[0], self._table_field(cls))
            assert [tuple(q) for q in got] == [
                self.TABLE[0], (T, 66.667), self.TABLE[2]], tid

    def test_a_typed_number_out_of_the_range_is_still_clipped(self):
        from ogr_gui.dialogs.define_support_dialog import support_registry
        cls = support_registry()["retaining_wall_efp"]
        top = cls.TABLE_COLUMNS[0][2]
        p, opened = self._dialog(self._set(cls))
        with opened as d:
            _write(d.param_panel._user_table, 2, 0, str(top + 0.5))
            d.accept()
        got = getattr(p.support_types[0], self._table_field(cls))
        assert got[2][0] == top


# ======================================================================
class TestTheInterslicePoints:

    def test_they_are_shown_whole(self):
        """This table shows the number itself: twelve figures were not it."""
        from ogr_core.project import Project
        from ogr_gui.dialogs.project_settings_dialog import _MethodsPage
        _app()
        s = Project().settings
        s.methods.interslice_points = [[0.0, T], [T, 2 * T], [1.0, T]]
        page = _MethodsPage(s)
        try:
            assert page.points_from_table() == [[0.0, T], [T, 2 * T],
                                                [1.0, T]]
        finally:
            page.deleteLater()
