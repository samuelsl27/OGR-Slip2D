# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
Property tables — phase M3.

A read-only overview of the materials, the supports or the hydraulic
properties of the model, side by side in one grid.

**Read-only on purpose.** Editing happens in the dedicated dialogs, where
the validation lives; a second editing path would be a second place for
that validation to be forgotten. What a table is genuinely good at is
COMPARISON — spotting that one material has half the cohesion of its
neighbour, or that a support was left without a capacity — and that is
what this is for.

Author: Samuel Sáez López (UPCT)
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from ogr_gui.i18n import tr
from ogr_gui.labels import (param_label, permeability_model_label,
                            pore_pressure_label, support_choice_label,
                            support_type_label)
from ogr_gui.widgets.number_item import NumberItem


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _fmt(value) -> str:
    if value is None:
        return "—"
    if isinstance(value, bool):
        return tr("yes") if value else tr("no")
    if isinstance(value, float):
        if value != 0.0 and abs(value) < 1e-3:
            return f"{value:.3e}"
        return f"{value:.4g}"
    return str(getattr(value, "value", value))


class _Point(str):
    """The text of a point, with its coordinates for the order of its column
    (v0.1.609): as text, 100 came before 20."""

    def __new__(cls, vertex):
        new = super().__new__(cls, f"({vertex.x:.3f}, {vertex.y:.3f})")
        new.at = (vertex.x, vertex.y)
        return new


class PropertiesTableDialog(QDialog):
    """Materials, supports or hydraulic properties as a grid."""

    def __init__(self, project, what: str = "materials", parent=None):
        super().__init__(parent)
        self.project = project
        self.what = what
        self.is_empty = False
        self.empty_message = ""
        titles = {"materials": tr("Material Properties Table"),
                  "supports": tr("Support Properties Table"),
                  "hydraulic": tr("Hydraulic Properties Table")}
        self.setWindowTitle(titles.get(what, tr("Properties")))
        self.resize(900, 480)

        headers, rows = self._collect()
        if not rows:
            self.is_empty = True
            self.empty_message = {
                "materials": tr("No materials are defined."),
                "supports": tr("No supports are defined."),
                "hydraulic": tr(
                    "No material has hydraulic properties. Define them "
                    "in Groundwater → Define Hydraulic Properties."),
            }.get(what, tr("Nothing to show."))
            return

        v = QVBoxLayout(self)
        self.table = QTableWidget(len(rows), len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        # v0.1.605 (D522) -- a column with a number in it sorts by its
        # numbers, its empty cells last
        numeric = [any(_is_number(row[c]) for row in rows)
                   and all(row[c] is None or _is_number(row[c])
                           for row in rows) for c in range(len(headers))]
        points = [any(isinstance(row[c], _Point) for row in rows)
                  for c in range(len(headers))]
        for r, row in enumerate(rows):
            for c, value in enumerate(row):
                item = (NumberItem(_fmt(value), value) if numeric[c]
                        else NumberItem(value, getattr(value, "at", None))
                        if points[c] else QTableWidgetItem(_fmt(value)))
                if _is_number(value):
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.table.setItem(r, c, item)
        # Sorting goes on AFTER the cells are in. On from the start, the
        # name of a row moved it and the rest of its cells landed in the row
        # that took its place: with four materials two rows came out empty
        # and one showed the unit weight of another. Opened in the order of
        # the model, until a header is clicked.
        self.table.horizontalHeader().setSortIndicator(-1, Qt.AscendingOrder)
        self.table.setSortingEnabled(True)
        self.table.resizeColumnsToContents()
        v.addWidget(self.table, 1)

        note = QLabel(tr(
            "Read-only: edit in the dedicated dialogs, where the "
            "validation lives. Click a column header to sort and compare."))
        note.setWordWrap(True)
        v.addWidget(note)

        btn_copy = QPushButton(tr("Copy to clipboard"))
        btn_copy.clicked.connect(self._copy)
        v.addWidget(btn_copy)

        bb = QDialogButtonBox(QDialogButtonBox.Close)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)

    # ------------------------------------------------------------------
    def _collect(self):
        if self.what == "materials":
            return self._materials()
        if self.what == "supports":
            return self._supports()
        return self._hydraulic()

    def _materials(self):
        mats = list(getattr(self.project, "materials", []))
        if not mats:
            return [], []
        # The union of every strength parameter in use, so materials with
        # different models still line up in one comparable grid.
        params: list = []
        for m in mats:
            for k in (getattr(m.strength, "params", {}) or {}):
                if k not in params:
                    params.append(k)
        # v0.1.433 (D411) -- the parameters by their names, as Define
        # Materials says them («friction angle», «ángulo de rozamiento»)
        headers = [tr("Name"), tr("Strength model"), tr("Unit weight"),
                   tr("Saturated"), tr("Pore pressure")] + \
            [param_label(p) for p in params]
        rows = []
        for m in mats:
            st = m.strength
            model = tr(getattr(st, "DISPLAY_NAME", None)
                       or getattr(st, "MODEL_ID", "")) if st else ""
            # v0.1.60 — leave the saturated column empty when the material
            # does not use it: showing a number the analysis ignores reads
            # as if it were in force.
            sat = (getattr(m, "sat_unit_weight", None)
                   if getattr(m, "use_sat_unit_weight", False) else None)
            pp = getattr(m, "pore_pressure", None)
            # v0.1.433 (D411) -- the pore pressure by its label, not the
            # stored identifier («water_table»)
            row = [m.name, model, getattr(m, "unit_weight", None), sat,
                   pore_pressure_label(pp) if pp is not None else None]
            row += [(getattr(st, "params", {}) or {}).get(p)
                    for p in params]
            rows.append(row)
        return headers, rows

    def _supports(self):
        sups = list(getattr(self.project, "supports", []))
        if not sups:
            return [], []
        from ogr_core.support import resolve_support_type
        # v0.1.149 — the set each support computes with. This read
        # ``s.support_type``, which no instance has, so the table had a
        # blank Type column and not one parameter to compare (D66).
        typed = [(s, getattr(s, "support_type", None)
                  or resolve_support_type(self.project, s) or s)
                 for s in sups]
        params: list = []
        for _s, stype in typed:
            for k in (getattr(stype, "PARAMETERS", {}) or {}):
                if k not in params:
                    params.append(k)
        headers = [tr("#"), tr("Type"), tr("Head"), tr("Tail")] + \
            [param_label(p) for p in params]
        rows = []
        for i, (s, stype) in enumerate(typed, 1):
            head = getattr(s, "head", None)
            tail = getattr(s, "tail", None)
            row = [i,
                   support_type_label(stype),
                   _Point(head) if head else "—",
                   _Point(tail) if tail else "—"]
            # v0.1.433 (D411) -- a choice by its label, as Define Support
            # offers it («Cortante», not «shear»)
            for p in params:
                value = getattr(stype, p, None)
                row.append(support_choice_label(p, value)
                           if isinstance(value, str) else value)
            rows.append(row)
        return headers, rows

    def _hydraulic(self):
        mats = [m for m in getattr(self.project, "materials", [])
                if getattr(m, "hydraulic", None) is not None]
        if not mats:
            return [], []
        headers = [tr("Name"), "Ks", "K2/K1", tr("K1 angle"),
                   tr("Model"), tr("Saturated water content"),
                   tr("Specific storage")]
        rows = []
        for m in mats:
            h = m.hydraulic
            # v0.1.275 (D271): with a user curve, Ks is its first point
            rows.append([m.name, h.saturated_k(), h.k2_k1, h.k1_angle_deg,
                         permeability_model_label(h.model),
                         h.wc_sat, h.specific_storage])
        return headers, rows

    # ------------------------------------------------------------------
    def as_text(self) -> str:
        """Tab-separated text, ready to paste into a spreadsheet."""
        headers, rows = self._collect()
        lines = ["\t".join(headers)]
        for row in rows:
            lines.append("\t".join(_fmt(v) for v in row))
        return "\n".join(lines)

    def _copy(self) -> None:
        from PySide6.QtWidgets import QApplication
        QApplication.clipboard().setText(self.as_text())
        self.setWindowTitle(self.windowTitle().rstrip(" ✓") + " ✓")
