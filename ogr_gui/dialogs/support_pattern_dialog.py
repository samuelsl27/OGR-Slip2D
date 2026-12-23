# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
Add Support / Add Support Pattern dialogs.

Add Support is a 2-click canvas interaction (no modal dialog).
Add Support Pattern is a modal dialog that asks for length, spacing,
orientation, and then waits for the user to draw a 2-point segment
on the canvas.

Author: Samuel Sáez López — UPCT
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ogr_core.support import (
    ForceApplication,
    ForceOrientation,
    SupportPattern,
)
from ogr_gui.i18n import tr  # noqa: E402
from ogr_gui.labels import (force_application_label,
                            force_orientation_label, support_type_label)  # noqa: E402
from ogr_gui.widgets.number_box import NumberBox


class AddSupportPatternDialog(QDialog):
    """"Add Support Pattern" dialog, as the reference lays it out.

    Asks the user for length, spacing, orientation. After OK is pressed,
    the MainWindow puts the canvas into pattern-pick mode (2-point
    segment along a boundary). The pattern is generated automatically
    from the picked segment.
    """

    def __init__(self, project, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Add Support Pattern"))
        self.resize(440, 380)
        self.project = project
        self.pattern: SupportPattern | None = None

        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        # 1. Support type
        gtype = QGroupBox(tr("Support type"))
        ftype = QFormLayout(gtype)
        self.cbo_type = QComboBox()
        # v0.1.122 — a type whose capacity is already per metre of slope
        # cannot be laid out in a row: N members would apply the same
        # pressure N times. It is refused HERE, where the choice is made,
        # and not in the analysis, because a pattern leaves no mark on the
        # instances it generates — a warning there could never fire.
        offerable = [st for st in (self.project.support_types or [])
                     if getattr(st, "ALLOWS_PATTERN", True)]
        if offerable:
            for st in offerable:
                name = support_type_label(st)
                # v0.1.149 — the set's id, so two sets of one class
                # are two choices and not one (D66).
                self.cbo_type.addItem(name, st.id)
        elif self.project.support_types:
            self.cbo_type.addItem(
                tr("(no support type in this model can be patterned)"), "",
            )
            self.cbo_type.setEnabled(False)
        else:
            self.cbo_type.addItem(
                tr("(no support types — open Define Support first)"), "",
            )
            self.cbo_type.setEnabled(False)
        ftype.addRow(tr("Type:"), self.cbo_type)
        layout.addWidget(gtype)

        # 2. Geometry
        ggeom = QGroupBox(tr("Geometry"))
        fgeom = QFormLayout(ggeom)
        self.spn_length = NumberBox()
        self.spn_length.setRange(0.01, 1e6)
        self.spn_length.setSuffix(" m")
        self.spn_length.setValue(6.0)
        fgeom.addRow(tr("Length:"), self.spn_length)

        self.spn_spacing = NumberBox()
        self.spn_spacing.setRange(0.01, 1e6)
        self.spn_spacing.setSuffix(" m")
        self.spn_spacing.setValue(1.5)
        fgeom.addRow(tr("In-plane spacing:"), self.spn_spacing)
        layout.addWidget(ggeom)

        # 3. Orientation
        gori = QGroupBox(tr("Orientation along boundary"))
        fori = QFormLayout(gori)
        self.cbo_orientation = QComboBox()
        self.cbo_orientation.addItem(
            tr("Angle from horizontal"), "angle",
        )
        self.cbo_orientation.addItem(
            tr("Perpendicular to boundary"), "normal",
        )
        self.cbo_orientation.addItem(
            tr("Vertical (depth)"), "depth",
        )
        self.cbo_orientation.currentIndexChanged.connect(self._on_ori_changed)
        fori.addRow(tr("Mode:"), self.cbo_orientation)

        self.spn_angle = NumberBox()
        self.spn_angle.setRange(-180, 180)
        self.spn_angle.setSuffix(" °")
        self.spn_angle.setValue(-15.0)
        fori.addRow(tr("Angle:"), self.spn_angle)

        self.chk_flip = QCheckBox(tr("Flip angle 180°"))
        fori.addRow("", self.chk_flip)
        layout.addWidget(gori)

        # 4. Force application & orientation (defaults overridable here)
        gapp = QGroupBox(tr("Force application"))
        fapp = QFormLayout(gapp)
        self.cbo_app = QComboBox()
        for fa in ForceApplication:
            self.cbo_app.addItem(force_application_label(fa), fa)
        fapp.addRow(tr("Application:"), self.cbo_app)
        self.cbo_force_ori = QComboBox()
        for fo in ForceOrientation:
            self.cbo_force_ori.addItem(force_orientation_label(fo), fo)
        fapp.addRow(tr("Force direction:"), self.cbo_force_ori)
        layout.addWidget(gapp)

        # OK / Cancel
        bb = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel
        )
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        layout.addWidget(bb)

    def _on_ori_changed(self, _idx: int) -> None:
        mode = self.cbo_orientation.currentData()
        self.spn_angle.setEnabled(mode == "angle")

    def accept(self) -> None:
        chosen = self.cbo_type.currentData()
        stype = next((st for st in (self.project.support_types or [])
                      if getattr(st, "id", None) == chosen), None)
        if stype is None:
            self.reject()
            return
        self.pattern = SupportPattern(
            type_id=stype.TYPE_ID,
            type_ref=stype.id,
            length=self.spn_length.value(),
            spacing=self.spn_spacing.value(),
            orientation_mode=self.cbo_orientation.currentData(),
            angle_deg=self.spn_angle.value(),
            flip_180=self.chk_flip.isChecked(),
            force_application=self.cbo_app.currentData(),
            orientation=self.cbo_force_ori.currentData(),
        )
        super().accept()
