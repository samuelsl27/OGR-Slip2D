# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
What of the raw data of a run is exported: which surfaces and which columns
(spec 012, RF-9).

Author: Samuel Sáez López
"""
from __future__ import annotations

from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog,
                               QDialogButtonBox, QFormLayout, QGroupBox,
                               QLabel, QVBoxLayout)

from ogr_gui.i18n import tr
from ogr_slip2d.interpretation import (RAW_DATA_COLUMNS,
                                       RAW_DATA_USER_COLUMN)

#: Which surfaces: every one analysed, valid or not; the one each centre of
#: the grid is drawn by; or those the view draws now.
ALL, PER_CENTRE, VISIBLE = "all", "per_centre", "visible"

#: What each column of ``interpretation`` is, in its order. The file is
#: headed with the names of there, in either language.
_COLUMNS = dict(zip(
    RAW_DATA_COLUMNS + (RAW_DATA_USER_COLUMN,),
    ("Centre X", "Centre Y", "Radius", "Left end X", "Right end X",
     "Factor of safety or error code", "Drawn by the user"), strict=True))


class RawDataDialog(QDialog):
    """``rows_of(which)`` gives the rows; ``columns`` their names. Without
    ``centres`` (a run of polylines) there is no minimum of each to offer."""

    def __init__(self, columns, rows_of, method, parent=None,
                 centres: bool = True) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Export Raw Data"))
        self._columns, self._rows_of = list(columns), rows_of
        self._method = method
        self._rows: list = []
        vbox = QVBoxLayout(self)
        form = QFormLayout()
        self.cbo_which = QComboBox()
        self.cbo_which.addItem(tr("All the surfaces analysed"), ALL)
        if centres:
            self.cbo_which.addItem(tr("The minimum of each grid centre"),
                                   PER_CENTRE)
        self.cbo_which.addItem(tr("The ones the view shows"), VISIBLE)
        form.addRow(tr("Surfaces:"), self.cbo_which)
        vbox.addLayout(form)
        group = QGroupBox(tr("Columns"))
        inner = QVBoxLayout(group)
        self.checks: dict = {}
        for name in self._columns:
            box = QCheckBox(tr(_COLUMNS.get(name, name)))
            box.setChecked(True)
            box.toggled.connect(self._follow)
            inner.addWidget(box)
            self.checks[name] = box
        vbox.addWidget(group)
        self.lbl_count = QLabel()
        self.lbl_count.setWordWrap(True)
        vbox.addWidget(self.lbl_count)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Close)
        self.btn_copy = self.buttons.addButton(tr("Copy"),
                                               QDialogButtonBox.ActionRole)
        self.btn_save = self.buttons.addButton(tr("Save..."),
                                               QDialogButtonBox.ActionRole)
        self.buttons.rejected.connect(self.reject)
        vbox.addWidget(self.buttons)
        self.cbo_which.currentIndexChanged.connect(self._read)
        self._read()

    def _read(self, *_args) -> None:
        self._rows = list(self._rows_of(self.cbo_which.currentData()))
        text = tr("%d surfaces for method %s. A negative value in place of "
                  "the factor of safety is an error code.") % (
                      len(self._rows), self._method)
        self.lbl_count.setText(text)
        self._follow()

    def _follow(self, *_args) -> None:
        some = bool(self._rows) and any(
            box.isChecked() for box in self.checks.values())
        self.btn_copy.setEnabled(some)
        self.btn_save.setEnabled(some)

    def row_count(self) -> int:
        return len(self._rows)

    def text(self, separator: str = "\t") -> str:
        """The columns ticked of the surfaces chosen, under their names."""
        keep = [k for k, name in enumerate(self._columns)
                if self.checks[name].isChecked()]
        return "\n".join(
            separator.join(row[k] for k in keep)
            for row in [self._columns] + self._rows)
