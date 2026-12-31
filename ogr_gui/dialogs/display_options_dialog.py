# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
Display Options dialog — what the canvas draws, and how.

Each control is one field of the canvas's :class:`DisplayOptions`, and the
table of them (``controls``) is the only list there is: what is read back,
and what Restore Defaults puts on them, go through it.

v0.1.640 (D566) -- ten of the controls did nothing, and three lists of the
same fields hid it. The dialog hands over a COPY: it edited the options it
had given to the canvas, so what was typed after Apply was kept by Cancel.

Author: Samuel Sáez López
"""
from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ogr_gui.canvas import DisplayOptions
from ogr_gui.i18n import tr
from ogr_gui.widgets.number_box import NumberBox


# ----------------------------------------------------------------------
class _ColorButton(QPushButton):
    color_changed = Signal(str)

    def __init__(self, hex_color: str, parent=None) -> None:
        super().__init__(parent)
        self.setFixedSize(60, 22)
        self._hex = hex_color
        self._refresh()
        self.clicked.connect(self._pick)

    def hex(self) -> str:
        return self._hex

    def set_hex(self, h: str) -> None:
        self._hex = h
        self._refresh()

    def _refresh(self) -> None:
        self.setStyleSheet(
            f"background:{self._hex}; border:1px solid #666; border-radius:2px;"
        )
        self.setText("")

    def _pick(self) -> None:
        c = QColorDialog.getColor(QColor(self._hex), self, tr("Color"))
        if c.isValid():
            self._hex = c.name()
            self._refresh()
            self.color_changed.emit(self._hex)


# ----------------------------------------------------------------------
class DisplayOptionsDialog(QDialog):
    """Edits a copy of the canvas's :class:`DisplayOptions`; Apply and OK
    hand a new one over."""

    options_applied = Signal(object)  # emits DisplayOptions on Apply / OK

    def __init__(self, options: DisplayOptions, parent=None) -> None:
        super().__init__(parent)
        # v0.1.421 (D363) -- the window's name, not the menu entry's «...»
        self.setWindowTitle(tr("Display Options"))
        self.resize(560, 480)
        self._opts = replace(options)  # shallow copy

        #: field of ``DisplayOptions`` -> its control
        self.controls: dict = {}

        root = QVBoxLayout(self)
        self.tabs = QTabWidget()
        root.addWidget(self.tabs, 1)

        self.tabs.addTab(self._build_general_tab(), tr("View"))
        self.tabs.addTab(self._build_mesh_tab(), tr("Mesh"))
        self.tabs.addTab(self._build_water_tab(), tr("Water"))
        self.tabs.addTab(self._build_bc_tab(), tr("Boundary Conditions"))

        buttons = QDialogButtonBox(
            QDialogButtonBox.Ok
            | QDialogButtonBox.Apply
            | QDialogButtonBox.RestoreDefaults
            | QDialogButtonBox.Cancel
        )
        buttons.accepted.connect(self._ok)
        buttons.rejected.connect(self.reject)
        buttons.button(QDialogButtonBox.Apply).clicked.connect(self._apply)
        buttons.button(QDialogButtonBox.RestoreDefaults).clicked.connect(
            self._defaults)
        root.addWidget(buttons)

    def _check(self, field: str, text: str, tip: str = "") -> QCheckBox:
        box = QCheckBox(text)
        box.setToolTip(tip)
        return self._bind(field, box)

    def _bind(self, field: str, control):
        self.controls[field] = control
        self._show(control, getattr(self._opts, field))
        return control

    @staticmethod
    def _show(control, value) -> None:
        if isinstance(control, QCheckBox):
            control.setChecked(value)
        elif isinstance(control, _ColorButton):
            control.set_hex(value)
        else:
            control.setValue(value)

    @staticmethod
    def _read(control):
        if isinstance(control, QCheckBox):
            return control.isChecked()
        if isinstance(control, _ColorButton):
            return control.hex()
        return control.value()

    # ==================================================================
    def _build_general_tab(self) -> QWidget:
        w = QWidget()
        root = QVBoxLayout(w)

        bnd = QGroupBox(tr("Boundaries"))
        form = QFormLayout(bnd)
        for name, text in (
                ("external", tr("External Boundary")),
                ("material", tr("Material Boundary")),
                ("water_table", tr("Water Table")),
                ("piezometric", tr("Piezometric Line")),
                ("tension_crack", tr("Tension Crack")),
                ("weak_layer", tr("Weak Layer")),
                ("anisotropic_surface", tr("Anisotropic Surface"))):
            row = QHBoxLayout()
            row.addWidget(self._check("show_" + name, text), 1)
            row.addWidget(QLabel(tr("Color") + ":"))
            colour = self._bind("color_" + name, _ColorButton("#000000"))
            if name == "external":
                colour.setToolTip(tr(
                    "In the dark theme the default colour is drawn light, to "
                    "be seen. Another colour is drawn as chosen."))
            row.addWidget(colour)
            container = QWidget()
            container.setLayout(row)
            form.addRow(container)
        form.addRow(self._check("show_boundary_vertices",
                                tr("Show Boundary Vertices")))
        width = NumberBox()
        width.setRange(0.1, 10.0)
        width.setSingleStep(0.1)
        form.addRow(tr("Line Width:"), self._bind("line_width", width))
        root.addWidget(bnd)

        misc = QGroupBox(tr("Miscellaneous"))
        mform = QFormLayout(misc)
        for box in (
                self._check("show_ruler", tr("Show Ruler")),
                self._check("show_grid", tr("Show Grid")),
                self._check("grayscale", tr("Grayscale")),
                self._check("show_support_face_plates",
                            tr("Show support face plates and anchorage")),
                self._check("show_coordinates_last_vertex",
                            tr("Coordinates of last vertex"),
                            tr("While a boundary is being drawn: the "
                               "coordinates of its last point, beside it."))):
            mform.addRow(box)
        root.addWidget(misc)

        root.addStretch(1)
        return w

    def _build_mesh_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        form.addRow(self._check("show_fem_mesh",
                                tr("Discretizations (mesh edges)")))
        form.addRow(self._check("show_node_numbers", tr("Node Numbers")))
        form.addRow(self._check("show_element_numbers",
                                tr("Element Numbers")))
        note = QLabel(tr("A number is drawn where it fits: zoom in to see "
                         "them all."))
        note.setWordWrap(True)
        form.addRow(note)
        return w

    def _build_water_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        for field, text in (
                ("show_water_pressure_grid",
                 tr("Water pressure grid values")),
                ("show_ponded_water", tr("Ponded water")),
                ("ponded_water_fill", tr("Fill")),
                ("ponded_water_hatch", tr("Hatch pattern"))):
            form.addRow(self._check(field, text))
        return w

    def _build_bc_tab(self) -> QWidget:
        w = QWidget()
        form = QFormLayout(w)
        tip = tr("Those of the finite-element groundwater analysis: a mark "
                 "at each node, by its type, and an arrow on each segment of "
                 "infiltration.")
        form.addRow(self._check("show_boundary_conditions",
                                tr("Boundary Conditions"), tip))
        form.addRow(self._check("show_boundary_condition_values",
                                tr("Boundary Condition Values"), tip))
        return w

    # ==================================================================
    def result_options(self) -> DisplayOptions:
        """New options, with what the controls say."""
        return replace(self._opts, **{
            field: self._read(control)
            for field, control in self.controls.items()})

    def _apply(self) -> None:
        self.options_applied.emit(self.result_options())

    def _ok(self) -> None:
        self._apply()
        self.accept()

    def _defaults(self) -> None:
        """The defaults on the controls; applied when one asks for it."""
        fresh = DisplayOptions()
        for field, control in self.controls.items():
            self._show(control, getattr(fresh, field))
