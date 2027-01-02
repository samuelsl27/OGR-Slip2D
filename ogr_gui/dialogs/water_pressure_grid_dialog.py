# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
Water Pressure Grid dialog — edit / import the grid of water-pressure
data points (Phase 0 of the groundwater plan).

Provides an editable (x, y, value) table, CSV import (three numeric
columns, comma/semicolon/whitespace separated, header auto-skipped),
grid value type and interpolation options, and live point count.

Author: Samuel Sáez López
"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QVBoxLayout,
)

from ogr_core.hydraulic import GridValueType, WaterPressureGrid
from ogr_core.hydraulic.water_pressure_grid import value_type_for_method
from ogr_gui.combo_values import select_stored_value  # noqa: E402
from ogr_gui.widgets.number_item import file_cell
from ogr_ui.widgets.number_box import (
    cell_number,
    keep_value,
    kept_value,
    number_columns,
)
from ogr_gui.i18n import tr  # noqa: E402
from ogr_ui.file_folders import get_open_file_name


class WaterPressureGridDialog(QDialog):
    """Edit the project's Water Pressure Grid."""

    def __init__(self, project, parent=None):
        super().__init__(parent)
        self.project = project
        self.setWindowTitle(tr("Water Pressure Grid"))
        self.resize(520, 560)

        old = project.water_pressure_grid
        self._old_grid = old
        grid = old or WaterPressureGrid()

        v = QVBoxLayout(self)

        # --- type / interpolation row ---------------------------------
        # v0.1.202 — the type is the groundwater METHOD's, as in the
        # reference ("Set the desired Water Pressure Grid type in the
        # Project Settings dialog"); shown here, changed there. This was a
        # combo that stored a second, independent type on the grid.
        row = QHBoxLayout()
        row.addWidget(QLabel(tr("Grid type:")))
        vt = value_type_for_method(project.settings.groundwater.method)
        names = {GridValueType.TOTAL_HEAD: tr("Total Head"),
                 GridValueType.PRESSURE_HEAD: tr("Pressure Head"),
                 GridValueType.PORE_PRESSURE: tr("Pore Pressure")}
        self.lbl_type = QLabel(names.get(vt, tr("(not a grid method)")))
        self.lbl_type.setToolTip(tr(
            "Set by the groundwater method in Project Settings > "
            "Groundwater."))
        row.addWidget(self.lbl_type)

        row.addWidget(QLabel(tr("Interpolation:")))
        self.cbo_interp = QComboBox()
        self.cbo_interp.addItem(tr("Thin Plate Spline"), "tps")
        self.cbo_interp.addItem(tr("Inverse Distance (IDW)"), "idw")
        # v0.1.544 (D470) -- an interpolation this version does not know is
        # shown and kept. The combo used to be set only when the value was
        # found, so it stayed on its first option, Thin Plate Spline, and
        # accepting wrote it back. A file
        # cannot bring one (the reader refuses it, D429); a grid assigned
        # in code can.
        select_stored_value(self.cbo_interp, grid.interpolation)
        row.addWidget(self.cbo_interp)
        v.addLayout(row)

        row2 = QHBoxLayout()
        row2.addWidget(QLabel(tr("IDW neighbours:")))
        self.spn_nb = QSpinBox()
        self.spn_nb.setRange(1, 64)
        # v0.1.618 -- a file's number over 64 was clipped on OK
        keep_value(self.spn_nb, grid.idw_neighbours)
        row2.addWidget(self.spn_nb)
        self.chk_suction = QCheckBox(tr("Allow suction (keep u < 0)"))
        self.chk_suction.setChecked(grid.allow_suction)
        row2.addWidget(self.chk_suction)
        row2.addStretch(1)
        v.addLayout(row2)

        # v0.1.584 (D543, OGR-Core 0.2.32) -- the water table as data of
        # pressure 0: on in a grid the user creates, the grid's own value
        # when it is edited (``groundwater.NEW_GRID_TAKES_WATER_TABLE``, the
        # API's). Greyed out with a total head grid, where the water table
        # is not a place of known value and the option does nothing (rule
        # 7); its value is kept, not cleared.
        from ogr_api.ops.groundwater import NEW_GRID_TAKES_WATER_TABLE
        from ogr_core.hydraulic.water_pressure_grid import (
            WATER_TABLE_AS_DATA_TYPES)
        self.chk_water_table = QCheckBox(
            tr("Water table as data of zero pressure"))
        self.chk_water_table.setChecked(
            old.water_table_as_data if old is not None
            else NEW_GRID_TAKES_WATER_TABLE)
        takes = vt in WATER_TABLE_AS_DATA_TYPES
        self.chk_water_table.setEnabled(takes)
        self.chk_water_table.setToolTip(tr(
            "Points of pressure 0 along the water table join the grid's own "
            "points in the interpolation, so the pressure falls to 0 at the "
            "water table instead of being cut there. Read with a grid of "
            "pore pressure or pressure head.") if takes else tr(
            "Read only with a grid of pore pressure or pressure head: on a "
            "total head the water table is not a place of known value."))
        v.addWidget(self.chk_water_table)

        # --- points table ---------------------------------------------
        self.table = QTableWidget(0, 3)
        number_columns(self.table, 0, 1, 2)
        self.table.setHorizontalHeaderLabels(["x", "y", tr("value")])
        self.table.horizontalHeader().setStretchLastSection(True)
        for (x, y, val) in grid.points:
            self._append_row(x, y, val)
        v.addWidget(self.table, 1)

        # --- buttons row ----------------------------------------------
        brow = QHBoxLayout()
        b_add = QPushButton(tr("Add row"))
        b_add.clicked.connect(lambda: self._append_row(0.0, 0.0, 0.0))
        b_del = QPushButton(tr("Delete selected"))
        b_del.clicked.connect(self._delete_selected)
        b_csv = QPushButton(tr("Import CSV…"))
        b_csv.clicked.connect(self._import_csv)
        b_clear = QPushButton(tr("Clear"))
        b_clear.clicked.connect(lambda: self.table.setRowCount(0))
        for b in (b_add, b_del, b_csv, b_clear):
            brow.addWidget(b)
        brow.addStretch(1)
        self.lbl_count = QLabel("")
        brow.addWidget(self.lbl_count)
        v.addLayout(brow)
        self._update_count()

        bb = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self._accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)

    # ------------------------------------------------------------------
    def _append_row(self, x, y, val) -> None:
        r = self.table.rowCount()
        self.table.insertRow(r)
        for c, value in enumerate((x, y, val)):
            # v0.1.617 (D559) -- shown with six figures, kept whole
            self.table.setItem(r, c, file_cell(value, f"{value:g}"))
        self._update_count()

    def _delete_selected(self) -> None:
        rows = sorted({i.row() for i in self.table.selectedIndexes()},
                      reverse=True)
        for r in rows:
            self.table.removeRow(r)
        self._update_count()

    def _update_count(self) -> None:
        if hasattr(self, "lbl_count"):
            self.lbl_count.setText(tr('{0} points').format(self.table.rowCount()))

    # ------------------------------------------------------------------
    def _import_csv(self) -> None:
        path, _ = get_open_file_name(
            # v0.1.370 (D344) -- the title and the filter through tr()
            self.parentWidget() or self, tr("Import grid points"),
            tr("CSV / text files (*.csv *.txt *.dat);;All files (*)"),
            parent=self)
        if not path:
            return
        pts = parse_grid_csv_text(open(path, encoding="utf-8",
                                       errors="ignore").read())
        if not pts:
            QMessageBox.warning(
                self, tr("Import"),
                tr("No (x, y, value) rows could be parsed from the file."))
            return
        for x, y, val in pts:
            self._append_row(x, y, val)

    # ------------------------------------------------------------------
    def _accept(self) -> None:
        pts: list[tuple[float, float, float]] = []
        for r in range(self.table.rowCount()):
            try:
                x, y, val = (cell_number(self.table.item(r, c))
                             for c in range(3))
            except ValueError:
                QMessageBox.warning(
                    self, tr("Water Pressure Grid"),
                    tr('Row {0} is not numeric.').format(r + 1))
                return
            pts.append((x, y, val))
        grid = WaterPressureGrid(
            points=pts,
            interpolation=self.cbo_interp.currentData(),
            idw_neighbours=kept_value(self.spn_nb),
            allow_suction=self.chk_suction.isChecked(),
            water_table_as_data=self.chk_water_table.isChecked(),
        ) if pts else None
        # v0.1.587 -- the type a script declared (``declared_type``, never in
        # a file) stays while the points are those of the grid it declared
        # it for, as in ``water_grid_set``; edited points are read as the
        # groundwater method shown above says.
        old = self._old_grid
        if (grid is not None and old is not None
                and [tuple(q) for q in old.points] == pts):
            grid.declared_type = old.declared_type
        # v0.1.617 (D559) -- accepted as it opened, it changes nothing. An
        # old grid with no points is stored as none, which is a change
        if grid != old:
            self.project.water_pressure_grid = grid
            self.project.is_dirty = True
        self.accept()


# ----------------------------------------------------------------------
def parse_grid_csv_text(text: str) -> list[tuple[float, float, float]]:
    """(x, y, value) rows from CSV-like text. v0.1.200 — moved to
    ``ogr_core.hydraulic.water_pressure_grid.parse_grid_csv_text``, which
    an agent's file goes through too; kept here under its old name."""
    from ogr_core.hydraulic.water_pressure_grid import (
        parse_grid_csv_text as _core)
    return _core(text)
