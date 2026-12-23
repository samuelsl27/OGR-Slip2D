# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
Define Tension Crack dialog (v0.1.7).

Reactive UI: the visible & enabled fields depend on the selected
``Water Level`` mode, exactly as the reference's Tension Crack
documentation describes it. Implements:
    - Dry, Filled, Percent Filled
    - Filled below Elevation, Filled to Depth
    - Use Water Table, Use Piezometric Line

Author: Samuel Sáez López (UPCT).
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QVBoxLayout,
)

from ogr_core.geometry import BoundaryType
from ogr_core.geometry.tension_crack import TensionCrackProperties, WaterLevelMode
from ogr_gui.i18n import tr  # noqa: E402
from ogr_gui.labels import WATER_LEVEL_MODE, water_surface_label
from ogr_gui.themes import theme_color
from ogr_gui.widgets.number_box import NumberBox


# ======================================================================
class DefineTensionCrackDialog(QDialog):
    """Edit the hydraulic properties of the Tension Crack zone."""

    # User-facing labels for each WaterLevelMode (in display order).
    # v0.1.321 (D300) — English here, through tr() where shown.
    #: v0.1.432 (D399) -- the names live in ``ogr_gui.labels``, where the
    #: window's status bar reads them too (it printed the identifier)
    _MODES = list(WATER_LEVEL_MODE.items())

    def __init__(self, project, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Define Tension Crack"))
        self.project = project
        self._props = TensionCrackProperties(
            mode=project.tension_crack_properties.mode,
            percent_filled=project.tension_crack_properties.percent_filled,
            elevation=project.tension_crack_properties.elevation,
            depth=project.tension_crack_properties.depth,
            height=project.tension_crack_properties.height,
            piezo_id=project.tension_crack_properties.piezo_id,
        )

        # Detect availability of WT / piezo (for greying out)
        self._has_wt = any(
            b.btype == BoundaryType.WATER_TABLE for b in project.boundaries
        )
        self._piezos = [
            b for b in project.boundaries if b.btype == BoundaryType.PIEZOMETRIC
        ]

        root = QVBoxLayout(self)
        root.addWidget(QLabel(
            tr('<b>Tension Crack hydraulic properties.</b><br>Defines the water level inside the tension crack zone, used to compute the hydrostatic force on slip surfaces.<br><i>γ_w = {0:.2f} kN/m³ (from Project Settings)</i>').format(project.settings.groundwater.pore_fluid_unit_weight)
        ))

        form = QFormLayout()

        # 1. Water Level mode selector
        self.cb_mode = QComboBox()
        for mode, label in self._MODES:
            self.cb_mode.addItem(tr(label), mode)
        # Disable WT / Piezo entries that are unavailable
        for i, (mode, _) in enumerate(self._MODES):
            if mode == WaterLevelMode.USE_WATER_TABLE and not self._has_wt:
                self.cb_mode.model().item(i).setEnabled(False)
                # v0.1.432 (D399) -- a disabled entry's tool tip, through
                # tr(): the census did not read setItemData
                self.cb_mode.setItemData(
                    i, tr("No Water Table defined in this model. Add one "
                          "first."),
                    Qt.ToolTipRole,
                )
            elif mode == WaterLevelMode.USE_PIEZOMETRIC and not self._piezos:
                self.cb_mode.model().item(i).setEnabled(False)
                self.cb_mode.setItemData(
                    i, tr("No Piezometric Lines defined. Add one first."),
                    Qt.ToolTipRole,
                )
        # Pre-select current mode
        for i, (mode, _) in enumerate(self._MODES):
            if mode == self._props.mode:
                self.cb_mode.setCurrentIndex(i)
                break
        self.cb_mode.currentIndexChanged.connect(self._refresh_visibility)
        form.addRow(tr("Water Level:"), self.cb_mode)

        # 2. Percent Filled
        self.sb_percent = NumberBox()
        self.sb_percent.setRange(0.0, 100.0)
        self.sb_percent.setDecimals(1)
        self.sb_percent.setSuffix(" %")
        self.sb_percent.setValue(self._props.percent_filled)
        form.addRow(tr("Percent Filled:"), self.sb_percent)

        # 3. Elevation (absolute Y)
        self.sb_elevation = NumberBox()
        self.sb_elevation.setRange(-1e6, 1e6)
        self.sb_elevation.setDecimals(3)
        self.sb_elevation.setSuffix(" m")
        self.sb_elevation.setValue(self._props.elevation)
        form.addRow(tr("Elevation (Y):"), self.sb_elevation)

        # 4. Depth (from crack top)
        self.sb_depth = NumberBox()
        self.sb_depth.setRange(0.0, 1e6)
        self.sb_depth.setDecimals(3)
        self.sb_depth.setSuffix(" m")
        self.sb_depth.setValue(self._props.depth)
        form.addRow(tr("Depth from crack top:"), self.sb_depth)

        # 4b. Height above the crack's own boundary -- v0.1.579 (D546,
        # OGR-Core 0.2.31). The water stands this high over the Tension Crack
        # boundary at the wall of each surface, so on an inclined boundary
        # its elevation follows the boundary. A value from a file below 0 is
        # shown as it is, not clipped, and the analysis refuses it with the
        # core's reason (``tension_crack_height_refusal``), as D473 does with
        # the lambda floor.
        self.sb_height = NumberBox()
        self.sb_height.setRange(min(0.0, self._props.height), 1e6)
        self.sb_height.setDecimals(3)
        self.sb_height.setSuffix(" m")
        self.sb_height.setValue(self._props.height)
        self.sb_height.setToolTip(tr(
            "Height of the water above the Tension Crack boundary, measured "
            "at the wall of each slip surface."))
        form.addRow(tr("Height above crack boundary:"), self.sb_height)

        # 5. Piezometric line selector
        self.cb_piezo = QComboBox()
        # v0.1.432 (D399) -- named as the material dialog names it («Línea
        # piezométrica 2»): the stored name is the type's English name
        for p in self._piezos:
            self.cb_piezo.addItem(water_surface_label(project, p), p.id)
        if not self._piezos:
            self.cb_piezo.addItem(tr("(no piezometric line in model)"), None)
        # Pre-select
        if self._props.piezo_id is not None:
            for i in range(self.cb_piezo.count()):
                if self.cb_piezo.itemData(i) == self._props.piezo_id:
                    self.cb_piezo.setCurrentIndex(i)
                    break
        form.addRow(tr("Piezo Line:"), self.cb_piezo)

        # Keep reference to label widgets so we can grey them out too
        self._labels = {}
        for i in range(form.rowCount()):
            try:
                lbl_item = form.itemAt(i, QFormLayout.LabelRole)
                fld_item = form.itemAt(i, QFormLayout.FieldRole)
                if lbl_item is None or fld_item is None:
                    continue
                lbl = lbl_item.widget()
                field = fld_item.widget()
                if lbl is not None and field is not None:
                    self._labels[id(field)] = lbl
            except Exception:
                continue

        root.addLayout(form)

        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        root.addWidget(bb)

        self._refresh_visibility()
        self.resize(420, self.sizeHint().height())

    # ------------------------------------------------------------------
    def _refresh_visibility(self) -> None:
        """Enable / disable fields per the selected mode."""
        mode = self.cb_mode.currentData()
        # Default: all disabled
        widgets = {
            self.sb_percent: False,
            self.sb_elevation: False,
            self.sb_depth: False,
            self.sb_height: False,
            self.cb_piezo: False,
        }
        if mode == WaterLevelMode.PERCENT_FILLED:
            widgets[self.sb_percent] = True
        elif mode == WaterLevelMode.FILLED_BELOW_ELEVATION:
            widgets[self.sb_elevation] = True
        elif mode == WaterLevelMode.FILLED_TO_DEPTH:
            widgets[self.sb_depth] = True
        elif mode == WaterLevelMode.FILLED_HEIGHT_ABOVE_BOUNDARY:
            widgets[self.sb_height] = True
        elif mode == WaterLevelMode.USE_PIEZOMETRIC:
            widgets[self.cb_piezo] = True
        for w, enabled in widgets.items():
            w.setEnabled(enabled)
            lbl = self._labels.get(id(w))
            if lbl is not None:
                lbl.setStyleSheet(
                    "" if enabled else f"color: {theme_color('disabled')};"
                )

    # ------------------------------------------------------------------
    def result_properties(self) -> TensionCrackProperties:
        return TensionCrackProperties(
            mode=self.cb_mode.currentData(),
            percent_filled=self.sb_percent.value(),
            elevation=self.sb_elevation.value(),
            depth=self.sb_depth.value(),
            height=self.sb_height.value(),
            piezo_id=self.cb_piezo.currentData(),
        )
