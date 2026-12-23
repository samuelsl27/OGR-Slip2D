# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
Load dialogs for Distributed and Line loads.

Reactive UI: the angle field is enabled only for ANGLE_FROM_HORIZONTAL
or ANGLE_TO_BOUNDARY orientations. The "magnitude 2" field is enabled
only for non-CONSTANT distributions.

Author: Samuel Sáez López (UPCT).
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QLabel,
    QVBoxLayout,
)

from ogr_core.loads import LoadAction, LoadDistribution, LoadOrientation
from ogr_gui.i18n import tr  # noqa: E402
from ogr_gui.labels import (load_distribution_label,  # noqa: E402
                            load_orientation_label)
from ogr_gui.widgets.number_box import NumberBox


# ======================================================================
class _BaseLoadDialog(QDialog):
    """Common UI scaffolding for distributed/line load definition."""

    def __init__(
        self,
        title: str,
        magnitude_unit: str,
        show_distribution: bool,
        existing=None,
        parent=None,
        design_standard: bool = False,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(440, self.sizeHint().height())

        root = QVBoxLayout(self)
        root.addWidget(QLabel(
            tr('<b>{0}</b><br>Magnitude in {1}. Always positive — direction is set by Orientation.').format(title, magnitude_unit)
        ))

        form = QFormLayout()

        # Magnitude 1
        self.sb_mag1 = NumberBox()
        self.sb_mag1.setRange(0.0, 1e9)
        self.sb_mag1.setDecimals(3)
        self.sb_mag1.setSuffix(f" {magnitude_unit}")
        form.addRow(tr("Magnitude:"), self.sb_mag1)

        # Distribution (only for distributed loads)
        self.cb_distribution: QComboBox | None = None
        self.sb_mag2: QDoubleSpinBox | None = None
        if show_distribution:
            self.cb_distribution = QComboBox()
            for d in LoadDistribution:
                self.cb_distribution.addItem(load_distribution_label(d), d)
            form.addRow(tr("Distribution:"), self.cb_distribution)

            self.sb_mag2 = NumberBox()
            self.sb_mag2.setRange(0.0, 1e9)
            self.sb_mag2.setDecimals(3)
            self.sb_mag2.setSuffix(f" {magnitude_unit}")
            form.addRow(tr("Magnitude (end):"), self.sb_mag2)

        # Orientation
        self.cb_orientation = QComboBox()
        # v0.1.321 (D300) — the labels live in ogr_gui.labels, through
        # tr(); this table went to the combo in English.
        self._orientations = [
            (o, load_orientation_label(o)) for o in (
                LoadOrientation.NORMAL_TO_BOUNDARY, LoadOrientation.VERTICAL,
                LoadOrientation.HORIZONTAL,
                LoadOrientation.ANGLE_FROM_HORIZONTAL,
                LoadOrientation.ANGLE_TO_BOUNDARY)]
        for orient, label in self._orientations:
            self.cb_orientation.addItem(label, orient)
        form.addRow(tr("Orientation:"), self.cb_orientation)

        # Angle (only for angle-based orientations)
        self.sb_angle = NumberBox()
        self.sb_angle.setRange(-360.0, 360.0)
        self.sb_angle.setDecimals(2)
        self.sb_angle.setSuffix(" °")
        self.sb_angle.setToolTip(tr(
            "Positive angle = counter-clockwise. From the +X axis for "
            "Angle from Horizontal; for Angle to Boundary, from the ground "
            "surface running left to right, so -90° is the normal into "
            "the ground."))
        form.addRow(tr("Angle:"), self.sb_angle)

        # Excess pore pressure (only relevant in B-bar mode)
        self.cb_excess = QCheckBox(
            tr("Load creates excess pore pressure (B-bar method)")
        )
        self.cb_excess.setToolTip(
            tr("Only the vertical component of the load contributes to\n"
            "excess pore pressure on undrained materials with B-bar > 0.")
        )
        form.addRow("", self.cb_excess)

        # v0.1.243 (D226b) — the action a design standard factors the load
        # by. Shown only with a standard on, as the reference shows it: off,
        # nothing reads it (rule 7), and the load keeps the action it had.
        self.cb_action = QComboBox()
        self.cb_action.addItem(tr("Variable (live load)"),
                               LoadAction.VARIABLE)
        self.cb_action.addItem(tr("Permanent (dead load)"),
                               LoadAction.PERMANENT)
        self.cb_action.setToolTip(tr(
            "With a design standard, a permanent load takes the factors of "
            "permanent actions and a variable one those of variable "
            "actions, each by whether the whole load drives the sliding of "
            "the surface or resists it."))
        self.lbl_action = QLabel(tr("Load action:"))
        form.addRow(self.lbl_action, self.cb_action)
        self.lbl_action.setVisible(bool(design_standard))
        self.cb_action.setVisible(bool(design_standard))

        root.addLayout(form)

        # Pre-fill with existing values
        if existing is not None:
            # v0.1.75 — a DistributedLoad carries ``magnitude_1`` and a
            # LineLoad carries ``magnitude``. This read the first
            # unconditionally, so Modify Load on an existing LINE load
            # raised AttributeError and the dialog never opened — since
            # v0.1.59, the first public release. Found by the test that
            # checks the excess-pore-pressure checkbox pre-fills.
            self.sb_mag1.setValue(
                getattr(existing, "magnitude_1", None)
                if hasattr(existing, "magnitude_1")
                else existing.magnitude)
            if self.cb_distribution is not None:
                idx = self.cb_distribution.findData(existing.distribution)
                # D470: N -- an enum the reader checks (read, not measured).
                self.cb_distribution.setCurrentIndex(max(0, idx))
            if self.sb_mag2 is not None and existing.magnitude_2 is not None:
                self.sb_mag2.setValue(existing.magnitude_2)
            for i, (orient, _) in enumerate(self._orientations):
                if orient == existing.orientation:
                    self.cb_orientation.setCurrentIndex(i)
                    break
            self.sb_angle.setValue(existing.angle_deg)
            # v0.1.75 — the field is ``creates_excess_pore_pressure``.
            # This read ``excess_pp``, an attribute no load class ever
            # had, so reopening a load whose checkbox was ticked showed
            # it unticked — which nobody noticed, because the tick was
            # never stored in the first place.
            self.cb_excess.setChecked(
                getattr(existing, "creates_excess_pore_pressure", False))
            idx = self.cb_action.findData(
                getattr(existing, "action", LoadAction.VARIABLE))
            # D470: N -- LoadAction, an enum (read, not measured).
            self.cb_action.setCurrentIndex(max(0, idx))

        # Reactive visibility
        self.cb_orientation.currentIndexChanged.connect(self._refresh)
        if self.cb_distribution is not None:
            self.cb_distribution.currentIndexChanged.connect(self._refresh)
        self._refresh()

        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        root.addWidget(bb)

    def _refresh(self) -> None:
        orient = self.cb_orientation.currentData()
        angle_active = orient in (
            LoadOrientation.ANGLE_FROM_HORIZONTAL,
            LoadOrientation.ANGLE_TO_BOUNDARY,
        )
        self.sb_angle.setEnabled(angle_active)
        if self.cb_distribution is not None and self.sb_mag2 is not None:
            dist = self.cb_distribution.currentData()
            self.sb_mag2.setEnabled(dist != LoadDistribution.CONSTANT)

    def magnitude_1(self) -> float:
        return self.sb_mag1.value()

    def magnitude_2(self) -> float | None:
        if self.sb_mag2 is None or not self.sb_mag2.isEnabled():
            return None
        return self.sb_mag2.value()

    def orientation(self) -> LoadOrientation:
        return self.cb_orientation.currentData()

    def angle_deg(self) -> float:
        return self.sb_angle.value() if self.sb_angle.isEnabled() else 0.0

    def distribution(self) -> LoadDistribution:
        if self.cb_distribution is None:
            return LoadDistribution.CONSTANT
        return self.cb_distribution.currentData()

    def excess_pp(self) -> bool:
        return self.cb_excess.isChecked()

    def action(self) -> LoadAction:
        """The load's action; the one it had when the combo is hidden."""
        return self.cb_action.currentData()


# ======================================================================
class DistributedLoadDialog(_BaseLoadDialog):
    def __init__(self, existing=None, parent=None,
                 design_standard: bool = False) -> None:
        super().__init__(
            title=tr("Add Distributed Load"),
            magnitude_unit="kN/m²",
            show_distribution=True,
            existing=existing,
            parent=parent,
            design_standard=design_standard,
        )


# ======================================================================
class LineLoadDialog(_BaseLoadDialog):
    def __init__(self, existing=None, parent=None,
                 design_standard: bool = False) -> None:
        super().__init__(
            title=tr("Add Line Load"),
            magnitude_unit="kN/m",
            show_distribution=False,
            existing=existing,
            parent=parent,
            design_standard=design_standard,
        )
