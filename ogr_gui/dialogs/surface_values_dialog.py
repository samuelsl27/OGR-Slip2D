# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
What to draw on the slip surface, and how (spec 012, RF-4).

Not modal: the drawing is read on the canvas, so each choice moves it at once
while it is there. *Remove* takes it away and leaves the dialog, to draw it
again another way.

Author: Samuel Sáez López
"""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog,
                               QDialogButtonBox, QFormLayout, QHBoxLayout,
                               QLabel, QPushButton, QVBoxLayout)

from ogr_gui import surface_values as V
from ogr_gui.i18n import tr
from ogr_gui.widgets.number_box import NumberBox


class SurfaceValuesDialog(QDialog):
    """Emits ``changed(SurfaceValues or None)``: None to take it away."""

    changed = Signal(object)

    def __init__(self, spec=None, metres_per_pixel=None, parent=None) -> None:
        """``metres_per_pixel()`` is the canvas's scale now, to keep the
        drawing's size when its unit changes."""
        super().__init__(parent)
        self.setWindowTitle(tr("Values on the Surface"))
        self._metres_per_pixel = metres_per_pixel or (lambda: 1.0)
        self._shown = spec is not None
        spec = spec or V.SurfaceValues()
        vbox = QVBoxLayout(self)
        form = QFormLayout()
        self.cbo_quantity = QComboBox()
        for key in V.QUANTITIES:
            self.cbo_quantity.addItem(V.quantity_label(key), key)
        self.cbo_style = QComboBox()
        self.cbo_style.addItem(tr("Bars"), V.BARS)
        self.cbo_style.addItem(tr("Line"), V.LINE)
        self.cbo_labels = QComboBox()
        self.cbo_labels.addItem(tr("Maximum and minimum"), V.EXTREMES)
        self.cbo_labels.addItem(tr("All values"), V.ALL)
        self.chk_opposite = QCheckBox(
            tr("Negative values on the opposite side"))
        self.chk_fill = QCheckBox(tr("Fill"))
        self.spn_size = NumberBox()
        self.spn_size.setDecimals(2)
        self.spn_size.setRange(0.01, 100000.0)
        self.cbo_unit = QComboBox()
        self.cbo_unit.addItem(tr("pixels"), V.PIXELS)
        self.cbo_unit.addItem(tr("metres"), V.MODEL)
        size = QHBoxLayout()
        size.addWidget(self.spn_size)
        size.addWidget(self.cbo_unit)
        form.addRow(tr("Data:"), self.cbo_quantity)
        form.addRow(tr("Draw as:"), self.cbo_style)
        form.addRow(tr("Labels:"), self.cbo_labels)
        form.addRow("", self.chk_opposite)
        form.addRow("", self.chk_fill)
        form.addRow(tr("Size of the largest:"), size)
        vbox.addLayout(form)
        self.lbl_note = QLabel()
        self.lbl_note.setWordWrap(True)
        vbox.addWidget(self.lbl_note)
        box = QDialogButtonBox(QDialogButtonBox.Close)
        self.btn_draw = QPushButton(tr("Draw"))
        self.btn_remove = QPushButton(tr("Remove"))
        box.addButton(self.btn_draw, QDialogButtonBox.ActionRole)
        box.addButton(self.btn_remove, QDialogButtonBox.ActionRole)
        box.rejected.connect(self.close)
        vbox.addWidget(box)

        for combo, value in ((self.cbo_quantity, spec.quantity),
                             (self.cbo_style, spec.style),
                             (self.cbo_labels, spec.labels),
                             (self.cbo_unit, spec.size_unit)):
            combo.setCurrentIndex(combo.findData(value))
        self.chk_opposite.setChecked(spec.opposite)
        self.chk_fill.setChecked(spec.fill)
        self.spn_size.setValue(spec.size)
        self.btn_remove.setEnabled(self._shown)

        self.btn_draw.clicked.connect(self._draw)
        self.btn_remove.clicked.connect(self._remove)
        for combo in (self.cbo_quantity, self.cbo_style, self.cbo_labels):
            combo.currentIndexChanged.connect(self._follow)
        self.cbo_unit.currentIndexChanged.connect(self._convert_size)
        self.chk_opposite.toggled.connect(self._follow)
        self.chk_fill.toggled.connect(self._follow)
        self.spn_size.valueChanged.connect(self._follow)

    def spec(self) -> V.SurfaceValues:
        return V.SurfaceValues(
            quantity=self.cbo_quantity.currentData(),
            style=self.cbo_style.currentData(),
            labels=self.cbo_labels.currentData(),
            opposite=self.chk_opposite.isChecked(),
            fill=self.chk_fill.isChecked(),
            size=self.spn_size.value(),
            size_unit=self.cbo_unit.currentData())

    def set_note(self, text: str) -> None:
        self.lbl_note.setText(text)

    def _draw(self, _checked=False) -> None:
        self._shown = True
        self.btn_remove.setEnabled(True)
        self.changed.emit(self.spec())

    def _remove(self, _checked=False) -> None:
        self._shown = False
        self.btn_remove.setEnabled(False)
        self.set_note("")
        self.changed.emit(None)

    def _follow(self, *_args) -> None:
        if self._shown:
            self.changed.emit(self.spec())

    def _convert_size(self, *_args) -> None:
        """The same size on the screen in the other unit."""
        k = float(self._metres_per_pixel()) or 1.0
        value = self.spn_size.value()
        self.spn_size.blockSignals(True)
        self.spn_size.setValue(value * k
                               if self.cbo_unit.currentData() == V.MODEL
                               else value / k)
        self.spn_size.blockSignals(False)
        self._follow()
