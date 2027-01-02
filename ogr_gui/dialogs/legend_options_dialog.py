# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
The numbers of the colour scale and where its legend stands (spec 012,
RF-12).

Author: Samuel Sáez López
"""
from __future__ import annotations

from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog,
                               QDialogButtonBox, QFormLayout, QSpinBox,
                               QVBoxLayout)

from ogr_gui.i18n import tr
from ogr_gui.widgets.legend import CORNERS, PANEL

_PLACES = dict(zip((PANEL,) + CORNERS, (
    "In its own panel", "Top left corner", "Top right corner",
    "Bottom left corner", "Bottom right corner"), strict=True))


class LegendOptionsDialog(QDialog):
    """``contours`` gives the numbers it opens with; it writes on nothing."""

    def __init__(self, contours, place, background, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Legend Options"))
        vbox = QVBoxLayout(self)
        form = QFormLayout()
        self.sp_decimals = QSpinBox()
        self.sp_decimals.setRange(0, 8)
        self.sp_decimals.setValue(contours.decimals)
        form.addRow(tr("Decimal places:"), self.sp_decimals)
        self.sp_intervals = QSpinBox()
        # those of the contour options, or the ones there are
        self.sp_intervals.setRange(min(2, contours.intervals),
                                   max(40, contours.intervals))
        self.sp_intervals.setValue(contours.intervals)
        # v0.1.657 -- the contour options can give the intervals by their
        # size: their number is then a result, and one written here would
        # change nothing
        self.sp_intervals.setEnabled(not contours.interval_size)
        if contours.interval_size:
            self.sp_intervals.setToolTip(
                tr("It comes out of the size of the intervals."))
        form.addRow(tr("Number of intervals:"), self.sp_intervals)
        self.chk_scientific = QCheckBox(tr("Scientific notation"))
        self.chk_scientific.setChecked(contours.scientific)
        form.addRow("", self.chk_scientific)
        self.cbo_place = QComboBox()
        for key, name in _PLACES.items():
            self.cbo_place.addItem(tr(name), key)
        self.cbo_place.setCurrentIndex(self.cbo_place.findData(place))
        form.addRow(tr("Position:"), self.cbo_place)
        self.chk_background = QCheckBox(tr("With a background"))
        self.chk_background.setChecked(background)
        self.chk_background.setToolTip(tr(
            "In a corner of the view: covers the drawing behind the legend."))
        form.addRow("", self.chk_background)
        vbox.addLayout(form)
        self.cbo_place.currentIndexChanged.connect(self._follow)
        self._follow()
        buttons = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        vbox.addWidget(buttons)

    def _follow(self, *_args) -> None:
        self.chk_background.setEnabled(self.place() != PANEL)

    def place(self) -> str:
        return self.cbo_place.currentData()

    def background(self) -> bool:
        return self.chk_background.isChecked()

    def numbers(self) -> dict:
        """The fields of ``ContourSettings`` this dialog edits."""
        out = {"decimals": self.sp_decimals.value(),
               "scientific": self.chk_scientific.isChecked()}
        if self.sp_intervals.isEnabled():
            out["intervals"] = self.sp_intervals.value()
        return out
