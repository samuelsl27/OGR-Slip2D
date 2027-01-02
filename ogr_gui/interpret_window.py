# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
InterpretWindow — separate post-processing window.

Mirrors the specification for the Interpret module: a stand-alone
QMainWindow with its own menus (File, Edit, Data, Query, Groundwater,
Statistics, Tools, Window, Help), a read-only canvas showing the
computed results, a results dock, and a data-tips engine that
interrogates slices on mouse hover.

Activated via Analysis → Interpret (Ctrl+I) in the main window.

Author: Samuel Sáez López
"""
from __future__ import annotations

import copy
import functools
import math
import os
import re
from typing import Optional

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QKeySequence
from PySide6.QtWidgets import (
    QDockWidget,
    QHeaderView,
    QLabel,
    QMainWindow,
    QMessageBox,
    QTableWidget,
    QTableWidgetItem,
    QToolBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ogr_core.project import Project
from ogr_ui.resources import icon
from ogr_ui.themes import theme_color

from .canvas import CanvasView
from ogr_ui.disabled_reasons import gate
from ogr_ui.disabled_reasons import install as install_disabled_reasons
from ogr_ui.file_folders import attach as attach_folders
from ogr_ui.file_folders import get_save_file_name
from .i18n import tr
from .labels import circle_cells, method_name
from .reported_quantity import reported_quantity
from .user_prefs import PREFERENCES


# ======================================================================
# v0.1.201 — the per-slice readers moved to ``ogr_slip2d.interpretation``
# (an agent reads slices through them too); the names stay for the panel.
from ogr_slip2d.checks import equilibrium_fos as _equilibrium_fos  # noqa: E402
from ogr_slip2d.interpretation import (  # noqa: E402
    base_parameter as _mc_param,
    distance_to_path as _distance_to_path,
    per_slice as _per_slice,
    slice_stress as _slice_stress,
    slip_centre as _slip_centre,
    surface_path as _surface_path,
)
from ogr_ui.dialogs.number_prompt import ask_number
from ogr_ui.widgets.number_box import NumberBox


def _ring_distance(ring, x: float, y: float) -> float:
    """The distance from (x, y) to the polygon ``ring``, 0 inside it."""
    from shapely.geometry import Point, Polygon
    return float(Polygon(ring).distance(Point(x, y)))


def _wedge_forces(result):
    """``postprocess.sarma_wedge_forces`` of ``result``, computed once per
    result (v0.1.467, D357): the highlight and the diagram ask for it on
    every click."""
    if result is None:
        return None
    cached = getattr(result, "_ogr_wedge_forces", None)
    if cached is None:
        try:
            from ogr_slip2d.postprocess import sarma_wedge_forces
            cached = sarma_wedge_forces(result) or False
        except Exception:  # noqa: BLE001
            cached = False
        try:
            result._ogr_wedge_forces = cached
        except Exception:  # noqa: BLE001
            pass
    return cached or None


#: v0.1.467 -- the colour of each force of a wedge in the highlight
_WEDGE_COLOURS = {"Wv": "#2c3e50", "kh·Ws": "#7f8c8d", "Px": "#7f8c8d",
                  "N′": "#2980b9", "U": "#27ae60", "S": "#c0392b",
                  "E": "#8e44ad", "X": "#16a085"}


def _wedge_highlight_arrows(s, result):
    """The arrows ``(x0, y0, dx, dy, colour)`` of the forces on wedge ``s``
    of a result of Sarma's method, to a scale that fits the wedge, or None
    when the result has no wedge forces (v0.1.467, D357)."""
    forces = _wedge_forces(result)
    i = getattr(s, "index", None)
    if forces is None or i is None or not (0 <= i < len(forces)):
        return None
    live = [f for f in forces[i] if math.hypot(f.fx, f.fy) > 1e-9]
    ring = list(s.polygon)
    xs = [p[0] for p in ring]
    ys = [p[1] for p in ring]
    span = max(max(xs) - min(xs), max(ys) - min(ys), 1e-9)
    unit = 0.6 * span / max([math.hypot(f.fx, f.fy) for f in live] + [1e-9])
    return [(f.x, f.y, f.fx * unit, f.fy * unit,
             _WEDGE_COLOURS.get(f.name, "#2c3e50")) for f in live]


class _SliceDataDock(QDockWidget):
    """Dock panel: property table for the currently selected slice.

    v0.1.12 — extended to the full reference-style slice property set.
    v0.1.87 — takes the RESULT as well as the slice, so the stresses it
    used to show as dashes are actually available, and reports the same
    quantities the reference's Slice Data table does.

    Every getter takes ``(s, res)``. ``res`` may be None: the panel is
    also used from paths that only have a slice.
    """

    @staticmethod
    def _r(v, ndigits=3):
        if v is None:
            return "—"
        try:
            return round(float(v), ndigits)
        except Exception:  # noqa: BLE001
            return v

    # The reference reports STRESSES on the slice base, not forces, so the
    # per-slice forces are divided by the base length here. Both are shown:
    # the force is what the method solved for, the stress is what compares
    # against a strength envelope.
    @staticmethod
    def _stress(res, name, s):
        return _slice_stress(res, name, s)

    FIELDS = [
        # --- Geometry --------------------------------------------------
        ("─ Geometry ─", lambda s, r: ""),
        # v0.1.420 (D360) -- from 1, as the PDF's table and the graph along
        # the surface number them; ``s.index`` stays the engine's, from 0
        ("Slice Number",     lambda s, r: s.index + 1),
        ("X centre (m)",     lambda s, r: round(s.x_centre, 3)),
        ("Width b (m)",      lambda s, r: round(s.width, 3)),
        ("Base length l (m)", lambda s, r: round(s.base_length, 3)),
        ("Base angle α (°)", lambda s, r: round(s.to_dict()["base_angle_deg"], 2)),
        ("Height h (m)",     lambda s, r: round(s.height, 3)),
        ("Base y left (m)",  lambda s, r: round(s.base_y_left, 3)),
        ("Base y right (m)", lambda s, r: round(s.base_y_right, 3)),
        # v0.1.624 (spec 012, RF-1) -- the four corners
        ("Base x left (m)",  lambda s, r: round(s.base_x_left, 3)),
        ("Base x right (m)", lambda s, r: round(s.base_x_right, 3)),
        ("Top x left (m)",
         lambda s, r: round(_SliceDataDock._top(r, s, 0)[0], 3)),
        ("Top y left (m)",
         lambda s, r: round(_SliceDataDock._top(r, s, 0)[1], 3)),
        ("Top x right (m)",
         lambda s, r: round(_SliceDataDock._top(r, s, 1)[0], 3)),
        ("Top y right (m)",
         lambda s, r: round(_SliceDataDock._top(r, s, 1)[1], 3)),
        # --- Forces ----------------------------------------------------
        ("─ Forces ─", lambda s, r: ""),
        ("Weight W (kN/m)",    lambda s, r: round(s.weight, 2)),
        # v0.1.242 (D226a) -- the permanent-action factor the weight above
        # already carries: 1.0 without a design standard.
        ("Weight factor",
         lambda s, r: round(getattr(s, "weight_factor", 1.0), 3)),
        ("Pore pressure u (kPa)",   lambda s, r: round(s.pore_pressure, 2)),
        ("Surface load q (kPa)",    lambda s, r: round(s.surface_pressure, 2)),
        ("Base normal force N (kN/m)",
         lambda s, r: _SliceDataDock._r(
             _per_slice(r, "base_normal_force",
                        getattr(s, "index", None)), 2)),
        # W·sin(α) — what drives the slice, which is NOT the mobilised
        # shear. They are different quantities and the difference is the
        # whole point of a factor of safety; labelling this one "mobilised"
        # was the first mistake this panel made when it was given real
        # numbers instead of dashes.
        #
        # v0.1.107 — and until then the row was telling the truth for only
        # two methods. Corps #1, Corps #2, Lowe-Karafiath, Spencer and GLE
        # put the MOBILISED shear in that field — 41.0 against 2.58 on the
        # same slice — and the two Janbu put nothing there at all. All nine
        # report the driving force now; the mobilised shear is the row
        # three below, which divides the strength by F.
        ("Driving shear W·sinα (kN/m)",
         lambda s, r: _SliceDataDock._r(
             _per_slice(r, "base_shear_force", getattr(s, "index", None)), 2)),
        # v0.1.624 -- a datum that does not apply says why, never zero
        # (``ogr_slip2d.slice_data``)
        ("Horizontal seismic force, +x (kN/m)",
         lambda s, r: _SliceDataDock._datum(r, s, "seismic_h")),
        ("Vertical seismic force, downwards (kN/m)",
         lambda s, r: _SliceDataDock._datum(r, s, "seismic_v")),
        # --- Pore pressure ---------------------------------------------
        ("─ Pore pressure ─", lambda s, r: ""),
        ("Positive pore pressure (kPa)",
         lambda s, r: _SliceDataDock._datum(r, s, "positive_pore_pressure")),
        ("Matric suction (kPa)",
         lambda s, r: _SliceDataDock._datum(r, s, "suction")),
        ("Initial pore pressure (kPa)",
         lambda s, r: _SliceDataDock._datum(r, s, "initial_pore_pressure")),
        ("Excess pore pressure (kPa)",
         lambda s, r: _SliceDataDock._datum(r, s, "excess_pore_pressure")),
        # --- Stresses --------------------------------------------------
        ("─ Stresses ─", lambda s, r: ""),
        ("Base normal stress σₙ (kPa)",
         lambda s, r: _SliceDataDock._r(
             _SliceDataDock._stress(r, "base_normal_force", s), 2)),
        ("Effective normal σ′ₙ (kPa)",
         lambda s, r: _SliceDataDock._r(
             None if _SliceDataDock._stress(
                 r, "base_normal_force", s) is None
             else _SliceDataDock._stress(r, "base_normal_force", s)
             - (s.pore_pressure or 0.0), 2)),
        ("Shear strength τ_f (kPa)",
         lambda s, r: _SliceDataDock._r(
             _SliceDataDock._stress(r, "base_shear_strength", s), 2)),
        ("Frictional part of τ_f (kPa)",
         lambda s, r: _SliceDataDock._datum(r, s, "strength_friction")),
        ("Cohesive part of τ_f (kPa)",
         lambda s, r: _SliceDataDock._datum(r, s, "strength_cohesion")),
        ("m-alpha coefficient",
         lambda s, r: _SliceDataDock._datum(r, s, "m_alpha", 4)),
        # v0.1.220 (D211) -- the F of the row below: the factor the
        # method's equilibrium was solved at. It is the reported factor for
        # every method but Janbu Corrected, whose equilibrium is solved at
        # F0 and reported as f0*F0; shown so the row below can be read.
        ("Equilibrium factor of safety F",
         lambda s, r: _SliceDataDock._r(
             _equilibrium_fos(r) if r is not None and r.fos else None, 4)),
        # τ_f / F, which is what the reference's report calls "Shear
        # Stress". Verified against its own table: slice 1 of the Ej_2
        # global minimum has τ_f = 31.082 and F = 1.11442, and the report
        # prints 27.8907 = 31.082 / 1.11442.
        #
        # v0.1.220 (D211) -- with the F of the EQUILIBRIUM, the one above:
        # the mobilised shear is the equilibrium shear stress, tau = s/F
        # (Duncan, Wright & Brandon 2014, Eqs. 6.1-6.2), and only with that
        # F does it close the slice with the published normal.
        ("Mobilised shear τ_m = τ_f/F (kPa)",
         lambda s, r: _SliceDataDock._r(
             None if (_SliceDataDock._stress(r, "base_shear_strength", s)
                      is None or not r or not r.fos)
             else _SliceDataDock._stress(r, "base_shear_strength", s)
             / _equilibrium_fos(r),
             2)),
        # --- Material --------------------------------------------------
        ("─ Material ─", lambda s, r: ""),
        ("Material",
         lambda s, r: s.material.name if s.material else "—"),
        ("Strength model",
         lambda s, r: (tr(s.material.strength.DISPLAY_NAME)
                       if s.material else "—")),
        ("Strength parameters",
         lambda s, r: _SliceDataDock._strength_parameters(s)),
        ("Unit weight γ (kN/m³)",
         lambda s, r: (round(s.material.unit_weight, 2)
                       if s.material else "—")),
        # The two columns the reference's report carries and this panel
        # did not: the strength parameters AT THE BASE, which is where the
        # shear strength above is evaluated.
        ("Base cohesion c (kPa)",
         lambda s, r: _SliceDataDock._parameter(s, "cohesion")),
        ("Base friction angle φ (°)",
         lambda s, r: _SliceDataDock._parameter(s, "friction_angle")),
        # --- Interslice ------------------------------------------------
        # v0.1.91 — shown for the methods that SOLVE the interslice
        # inclination and refused to the ones that do not. The test is the
        # DATUM, ``details["boundary_ratios"]``, not a list of method
        # names: a method added later that solves λ gets this for free,
        # and one that does not can never be given numbers it never
        # computed. Printing an interslice force for Bishop would be
        # printing an assumption, which is the mistake v0.1.82 corrected
        # in the line of thrust.
        ("─ Interslice forces ─", lambda s, r: ""),
        ("Resolved by this method",
         lambda s, r: _SliceDataDock._inter_status(r)),
        ("E left (kN/m)",
         lambda s, r: _SliceDataDock._datum(r, s, "e_left")),
        ("E right (kN/m)",
         lambda s, r: _SliceDataDock._datum(r, s, "e_right")),
        ("X left (kN/m)",
         lambda s, r: _SliceDataDock._datum(r, s, "x_left")),
        ("X right (kN/m)",
         lambda s, r: _SliceDataDock._datum(r, s, "x_right")),
        # v0.1.624 -- their resultant and its angle from the normal to the
        # face, which is the horizontal on a vertical slice
        ("Resultant left (kN/m)",
         lambda s, r: _SliceDataDock._datum(r, s, "z_left")),
        ("Resultant right (kN/m)",
         lambda s, r: _SliceDataDock._datum(r, s, "z_right")),
        ("Resultant angle left (°)",
         lambda s, r: _SliceDataDock._datum(r, s, "z_angle_left")),
        ("Resultant angle right (°)",
         lambda s, r: _SliceDataDock._datum(r, s, "z_angle_right")),
        # v0.1.467 (D357) -- the faces of a wedge of Sarma's are inclined
        # and carry water: their angle (90 on a vertical slice, which is
        # what every other method's faces are) and E′ = E − PW, which only
        # Sarma's method solves
        ("E′ left (kN/m)",
         lambda s, r: _SliceDataDock._effective_thrust(r, s, 0)),
        ("E′ right (kN/m)",
         lambda s, r: _SliceDataDock._effective_thrust(r, s, 1)),
        ("Face angle left θ (°)",
         lambda s, r: _SliceDataDock._face_angle(r, s, 0)),
        ("Face angle right θ (°)",
         lambda s, r: _SliceDataDock._face_angle(r, s, 1)),
    ]

    #: v0.1.467 (D357) -- the details Sarma's method publishes its face
    #: forces in, model order, one per face (n + 1)
    _SARMA_FACE_KEYS = {"E": "sarma_face_thrusts", "X": "sarma_face_shears",
                        "E′": "sarma_face_effective"}

    # ------------------------------------------------------------------
    @staticmethod
    def _not_applicable(reason: str) -> str:
        """What a row says of a datum this method or model does not have
        (spec 012, RF-1): «not applicable» and why, never a zero."""
        return "%s (%s)" % (tr("not applicable"), tr(reason))

    @staticmethod
    def _datum(result, s, key, ndigits=2):
        """A datum of ``ogr_slip2d.slice_data``, computed once per result;
        «—» with no result to ask."""
        if result is None:
            return "—"
        table = getattr(result, "_ogr_slice_data", None)
        if table is None:
            from ogr_slip2d.slice_data import slice_data
            table = slice_data(result)
            try:
                result._ogr_slice_data = table
            except Exception:  # noqa: BLE001
                pass
        i = getattr(s, "index", None)
        if i is None or not 0 <= i < len(table):
            return "—"
        d = table[i][key]
        return (_SliceDataDock._not_applicable(d.reason) if d.value is None
                else round(d.value, ndigits) + 0.0)

    @staticmethod
    def _parameter(s, name):
        value = _mc_param(s, name)
        if value is None and getattr(s, "material", None) is not None:
            return _SliceDataDock._not_applicable(
                "its strength model has no such parameter")
        return _SliceDataDock._r(value, 2)

    @staticmethod
    def _strength_parameters(s) -> str:
        """Every parameter of the strength of the base, by its name and with
        its unit; a table of them (a digitised envelope) by its size."""
        from ogr_gui.data_tips import _line
        from ogr_gui.labels import param_label
        if s.material is None:
            return "—"
        said = []
        for key, v in (s.material.strength.params or {}).items():
            if v is None:
                continue
            if isinstance(v, (list, tuple, dict)):
                said.append("%s: %s" % (param_label(key),
                                        tr("%d values") % len(v)))
            else:
                said.append(_line(key, v))
        return "; ".join(said) or "—"

    @staticmethod
    def _effective_thrust(result, s, side):
        if result is not None and not _SliceDataDock._is_sarma(result):
            return _SliceDataDock._not_applicable(
                "only Sarma's method solves it")
        return _SliceDataDock._inter(result, s, "E′", side)

    @staticmethod
    def _top(result, s, side) -> tuple:
        """The upper corner of slice ``s`` on one side: over its base, or
        where its inclined face meets the ground for a wedge."""
        faces = getattr(getattr(result, "slices", None), "faces", None)
        i = getattr(s, "index", None)
        if faces and i is not None and 0 <= i + side < len(faces):
            return faces[i + side].x_top, faces[i + side].y_top
        return ((s.base_x_right, s.top_y_right) if side
                else (s.base_x_left, s.top_y_left))

    @staticmethod
    def solves_interslice(result) -> bool:
        """Whether the method actually solved the interslice inclination.

        Spencer, GLE and Lowe-Karafiath publish ``boundary_ratios``;
        Bishop, Janbu and Ordinary do not, because they never form them.
        """
        details = getattr(result, "details", None) or {}
        # v0.1.467 (D357) -- and Sarma's, which solves E and X on its faces
        return bool(details.get("boundary_ratios")
                    or details.get("sarma_face_thrusts"))

    @staticmethod
    def _is_sarma(result) -> bool:
        return "sarma_kc" in (getattr(result, "details", None) or {})

    @staticmethod
    def _face_angle(result, s, side):
        """The angle θ (degrees from +x) of the left (0) or right (1) face
        of slice ``s``: a wedge's own, 90 for a vertical slice."""
        if s is None:
            return "—"
        faces = getattr(getattr(result, "slices", None), "faces", None)
        i = getattr(s, "index", None)
        if faces and i is not None and 0 <= i + side < len(faces):
            return round(math.degrees(faces[i + side].theta), 2)
        return 90.0

    @staticmethod
    def _inter_status(result):
        if result is None:
            return "—"
        if _SliceDataDock._is_sarma(result):
            # v0.1.467 -- it resolves them even where a result lost them
            return tr("yes")
        return (tr("yes") if _SliceDataDock.solves_interslice(result)
                else tr("no — this method does not resolve them"))

    @staticmethod
    def _inter_state(result):
        """The interslice state of a result, computed once per result.

        Cached on the result object: the panel asks for four of these per
        slice redraw, and the march is O(n) over every slice.
        """
        if result is None or not _SliceDataDock.solves_interslice(result):
            return None
        # v0.1.467 (D357) -- Sarma's face forces are no march of vertical
        # faces: read from its details (``_inter``), drawn as a wedge's
        if _SliceDataDock._is_sarma(result):
            return None
        cached = getattr(result, "_ogr_interslice_state", None)
        if cached is None:
            try:
                from ogr_slip2d.postprocess import compute_interslice_state
                cached = compute_interslice_state(result)
            except Exception:  # noqa: BLE001
                cached = False
            try:
                result._ogr_interslice_state = cached
            except Exception:  # noqa: BLE001
                pass
        return cached or None

    @staticmethod
    def _inter(result, s, name, side):
        """``E``/``X`` at the left (side 0) or right (side 1) boundary.

        The march carries n+1 boundary values, so slice ``i`` sits between
        boundaries ``i`` and ``i+1``. Sarma's method publishes its own, one
        per face in model order (v0.1.467), None where a q vanished.
        """
        if _SliceDataDock._is_sarma(result):
            key = _SliceDataDock._SARMA_FACE_KEYS.get(name)
            values = (result.details or {}).get(key) if key else None
            i = getattr(s, "index", None)
            if not values or i is None or not (0 <= i + side < len(values)):
                return "—"
            return _SliceDataDock._r(values[i + side], 2)
        st = _SliceDataDock._inter_state(result)
        if st is None:
            return "—"
        values = getattr(st, name, None) or []
        i = getattr(s, "index", None)
        if i is None or not (0 <= i + side < len(values)):
            return "—"
        return _SliceDataDock._r(values[i + side], 2)

    # v0.1.91 — the dock owns the buttons but not what they mean on the
    # canvas, so zooming and hiding leave as signals for the window.
    # Copying is the exception: it needs nothing but the table.
    zoom_requested = Signal()
    geometry_hidden_changed = Signal(bool)
    #: v0.1.624 (spec 012, RF-2) -- −1 or +1: the slice beside this one
    step_requested = Signal(int)

    def __init__(self, parent=None) -> None:
        super().__init__(tr("Slice Data"), parent)
        #: v0.1.624 (RF-3) -- the labels of the rows not shown, while the
        #: window is open: a way of reading, not a part of the model
        self._hidden_rows: set = set()
        self._rows_dialog = None
        self.setObjectName("SliceDataDock")
        self._slice = None
        self._result = None
        container = QWidget()
        vbox = QVBoxLayout(container)
        self.table = QTableWidget(len(self.FIELDS), 2)
        self.table.setHorizontalHeaderLabels([tr("Property"), tr("Value")])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        for i, (label, _) in enumerate(self.FIELDS):
            item_label = QTableWidgetItem(tr(label))
            # Section headers (start with ─) drawn slightly bolder
            if label.startswith("─"):
                from PySide6.QtGui import QFont
                f = QFont(); f.setBold(True)
                item_label.setFont(f)
            self.table.setItem(i, 0, item_label)
            self.table.setItem(i, 1, QTableWidgetItem("—"))
        vbox.addWidget(self.table)

        # v0.1.91 — the three buttons the reference's dialog carries. They
        # move no number; they exist so the panel can be USED: read a
        # value out, find the slice on screen, and photograph it without
        # the rest of the model on top.
        from PySide6.QtWidgets import QHBoxLayout, QPushButton
        row = QHBoxLayout()
        self.btn_copy = QPushButton(tr("Copy"))
        self.btn_copy.setToolTip(tr("Copy the table to the clipboard"))
        self.btn_copy.clicked.connect(self.copy_to_clipboard)
        self.btn_zoom = QPushButton(tr("Zoom Slice"))
        self.btn_zoom.setToolTip(tr("Centre the view on the selected slice"))
        self.btn_zoom.clicked.connect(self.zoom_requested)
        self.btn_geometry = QPushButton(tr("Hide Geometry"))
        self.btn_geometry.setCheckable(True)
        self.btn_geometry.setToolTip(
            tr("Show only the selected slice and its slip surface, for a "
               "clean capture"))
        self.btn_geometry.toggled.connect(self._on_geometry_toggled)
        # v0.1.624 (spec 012, RF-2 and RF-3)
        self.btn_previous = QToolButton()
        self.btn_previous.setArrowType(Qt.LeftArrow)
        self.btn_previous.setToolTip(tr("Previous slice, to the left"))
        self.btn_previous.setAccessibleName(tr("Previous slice, to the left"))
        self.btn_previous.clicked.connect(self._step_left)
        self.btn_next = QToolButton()
        self.btn_next.setArrowType(Qt.RightArrow)
        self.btn_next.setToolTip(tr("Next slice, to the right"))
        self.btn_next.setAccessibleName(tr("Next slice, to the right"))
        self.btn_next.clicked.connect(self._step_right)
        self.btn_rows = QPushButton(tr("Rows..."))
        self.btn_rows.setToolTip(tr("Choose the rows of the table"))
        self.btn_rows.clicked.connect(self.choose_rows)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setContextMenuPolicy(Qt.ActionsContextMenu)
        self.act_copy_rows = QAction(tr("Copy Row"), self.table)
        self.act_copy_rows.setShortcut(QKeySequence.Copy)
        self.act_copy_rows.setShortcutContext(Qt.WidgetShortcut)
        self.act_copy_rows.triggered.connect(self.copy_selected_rows)
        self.act_copy_table = QAction(tr("Copy Table"), self.table)
        self.act_copy_table.triggered.connect(self.copy_to_clipboard)
        self.table.addActions([self.act_copy_rows, self.act_copy_table])
        for b in (self.btn_previous, self.btn_next, self.btn_copy,
                  self.btn_zoom, self.btn_geometry, self.btn_rows):
            row.addWidget(b)
        row.addStretch(1)
        vbox.addLayout(row)
        self._set_buttons_enabled(False)
        self.setWidget(container)

    # ------------------------------------------------------------------
    def _set_buttons_enabled(self, on: bool) -> None:
        """Copy and Zoom need a slice; hiding the model does not."""
        self.btn_copy.setEnabled(on)
        self.btn_zoom.setEnabled(on)
        self.act_copy_rows.setEnabled(on)
        self.act_copy_table.setEnabled(on)
        for b, d in ((self.btn_previous, -1), (self.btn_next, 1)):
            b.setEnabled(on and self.neighbour(d) is not None)

    def _step_left(self, _checked=False) -> None:
        self.step_requested.emit(-1)

    def _step_right(self, _checked=False) -> None:
        self.step_requested.emit(1)

    def neighbour(self, step: int):
        """The slice ``step`` places to the right of the one shown (−1, to
        its left), or None past an end or with no result to ask."""
        slices = getattr(self._result, "slices", None)
        i = getattr(self._slice, "index", None)
        if slices is None or i is None or not 0 <= i + step < len(slices):
            return None
        return slices[i + step]

    # -- the rows shown (v0.1.624, RF-3) --------------------------------
    def choose_rows(self, _checked=False) -> None:
        from .dialogs.slice_rows_dialog import SliceRowsDialog
        if self._rows_dialog is None:
            dlg = SliceRowsDialog(
                [(label, label.startswith("─")) for label, _ in self.FIELDS],
                self._hidden_rows, self)
            dlg.changed.connect(self.set_hidden_rows)
            self._rows_dialog = dlg
        self._rows_dialog.show()
        self._rows_dialog.raise_()

    def set_hidden_rows(self, labels) -> None:
        """Hide the rows of these labels, and every heading left with none
        under it; the copy leaves them out too."""
        self._hidden_rows = set(labels)
        if self._rows_dialog is not None:
            self._rows_dialog.set_hidden(self._hidden_rows)
        heading, left = None, 0
        for i, (label, _) in enumerate(self.FIELDS):
            if label.startswith("─"):
                if heading is not None:
                    self.table.setRowHidden(heading, left == 0)
                heading, left = i, 0
                continue
            hidden = label in self._hidden_rows
            self.table.setRowHidden(i, hidden)
            left += not hidden
        if heading is not None:
            self.table.setRowHidden(heading, left == 0)

    def _row_tsv(self, i: int) -> str:
        label = self.FIELDS[i][0]
        if label.startswith("─"):
            return tr(label)                     # section header, no value
        return f"{tr(label)}\t{self.table.item(i, 1).text()}"

    def copy_selected_rows(self, _checked=False) -> None:
        from PySide6.QtWidgets import QApplication
        rows = sorted({ix.row() for ix in self.table.selectedIndexes()
                       if not self.table.isRowHidden(ix.row())})
        text = "\n".join(self._row_tsv(i) for i in rows)
        clipboard = QApplication.clipboard()
        if text and clipboard is not None:
            clipboard.setText(text)

    def _on_geometry_toggled(self, hidden: bool) -> None:
        self.btn_geometry.setText(
            tr("Show Geometry") if hidden else tr("Hide Geometry"))
        self.geometry_hidden_changed.emit(bool(hidden))

    def current(self):
        """``(slice, result)`` currently displayed, or ``(None, None)``."""
        return self._slice, self._result

    def as_tsv(self) -> str:
        """The table as tab-separated text — property, then value.

        TSV rather than CSV because the destination is a spreadsheet or a
        report table, and several of these labels carry commas.
        """
        return "\n".join(self._row_tsv(i) for i in range(len(self.FIELDS))
                         if not self.table.isRowHidden(i))

    def copy_to_clipboard(self) -> None:
        from PySide6.QtWidgets import QApplication
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(self.as_tsv())

    def show_slice(self, s, result=None) -> None:
        self._slice, self._result = s, result
        for i, (_, getter) in enumerate(self.FIELDS):
            try:
                value = getter(s, result)
            except Exception:  # noqa: BLE001
                value = "—"
            self.table.item(i, 1).setText(str(value))
            self.table.item(i, 1).setToolTip(
                value if isinstance(value, str) and len(value) > 40 else "")
        self._set_buttons_enabled(True)

    def clear_slice(self) -> None:
        self._slice = self._result = None
        for i in range(len(self.FIELDS)):
            self.table.item(i, 1).setText("—")
        self._set_buttons_enabled(False)


# ======================================================================
# v0.1.127 — what a seismic run reports instead of a factor of safety.
#
# With "Compute Ky" on, the reference states that "the output will be in
# terms of Ky values rather than Factor of Safety"; with Newmark on, the
# critical surface is the one that MOVES the most. Both are properties of
# the run, so the window asks the result which of the three it is holding
# rather than asking the project — a window that reads the settings can
# disagree with the results it is showing, which is how a stale panel
# reports a number the analysis never produced.
#
# v0.1.165 (D96) — the body moved to ``ogr_gui.reported_quantity``, because
# the status bar and the results dock print the same headline number and
# were each captioning it their own way. A design standard adds a fourth
# thing it can be called, and three widgets deciding that separately is how
# they came to disagree in the first place. The rule above is unchanged and
# now covers the factor report too: it is a property of the RUN.
_reported_quantity = reported_quantity


def _reported_value(result, item, project=None, factor_report=None):
    """The number to print for ``item``, under this run's objective.

    Returns ``(text, tooltip)``. The displacement is stored in metres, as
    every length in this program is, and printed through the project's
    SMALL_LENGTH quantity - the one the units page already reserves for
    settlements and displacements - so a metric model reads centimetres
    and an imperial one reads inches without this function knowing what
    an inch is. With no project to ask, it falls back to centimetres,
    which is what the reference prints.
    """
    kind, _label = _reported_quantity(result)
    details = getattr(item, "details", None) or {}
    if kind == "newmark":
        metres = details.get("newmark_displacement")
        if metres is None:
            return "", ""
        # v0.1.449 (D408) — the conversion moved to the core, word for word
        # (D225's ``get_system()`` included), because the PDF report prints
        # the same displacement and cannot import this window
        from ogr_slip2d.reported import displacement_in_units
        value, unit = displacement_in_units(project, metres)
        return ("%.3f %s" % (value, unit),
                tr("Ky:") + " %.4f" % details.get("ky", float("nan")))
    if kind == "ky":
        ky = details.get("ky")
        if ky is None:
            return "", ""
        # v0.1.452 (D409) -- the factor of the surface is the one at the kh
        # it was computed at, the project's (``factor_kh``, read of the
        # result, never of the open project): «(0)», «without earthquake»,
        # only when that is zero. With kh = 0.10 this wrote «FS(0) = 1.454»
        # of the wedge at 0.10, whose factor at 0 is 2.021. The Ky beside it
        # is solved over kh from zero, with the project's kv kept, so «(0)»
        # means kh = 0, as the solver means it.
        from ogr_slip2d.reported import factor_kh
        kh = factor_kh(item)
        at = "(0)" if kh == 0.0 else "(kh = %g)" % kh
        if bool(getattr(factor_report, "applied", False)):
            # v0.1.430 (D405) -- with a design standard the factor of that
            # surface is an over-design factor, as the status bar calls it
            return "%.4f" % ky, tr("ODF") + at + " = %.3f" % item.fos
        return "%.4f" % ky, "FS" + at + " = %.3f" % item.fos
    return "%.3f" % item.fos, ""


def minimum_row_text(i: int, sd: dict) -> str:
    """One row of *Pick GM Surfaces*: what the surface is, extent included.

    v0.1.237 (D87) — two rows read the same whenever they were the two
    sliding masses of one circle, or a composite and its uncut circle: the
    row named a circle by its centre and radius alone, which was also the
    identity Overall Slope accumulated under. Dispatched on the serialised
    ``type``, not on whether the dictionary has a ``radius`` (a composite
    has one too, and that shape test is D59). A bare dictionary with a
    radius and no type is still a circle, as in the statistical engine.
    """
    stype = sd.get("type") or ("circle" if "radius" in sd else None)
    xl, xr = sd.get("x_left"), sd.get("x_right")
    if stype in ("circle", "composite"):
        head = (i, sd["centre_x"], sd["centre_y"], sd["radius"])
        if xl is None or xr is None:
            return tr("%d: circle centre (%.2f, %.2f) r = %.2f") % head
        if stype == "composite":
            return tr("%d: composite surface, circle centre (%.2f, %.2f) "
                      "r = %.2f, x from %.2f to %.2f") % (head + (xl, xr))
        return tr("%d: circle centre (%.2f, %.2f) r = %.2f, "
                  "x from %.2f to %.2f") % (head + (xl, xr))
    # v0.1.252 (D251) — a weak-layer surface said "non-circular surface",
    # which is true and names nothing; it is the surface clipped onto a
    # weak layer, and its ends are its mass's.
    if stype == "weak_layer" and xl is not None and xr is not None:
        return tr("%d: weak-layer surface, x from %.2f to %.2f") % (
            i, xl, xr)
    if xl is None or xr is None:
        verts = (sd.get("polyline") or {}).get("vertices") or sd.get(
            "vertices") or []
        if verts:
            xl, xr = min(v[0] for v in verts), max(v[0] for v in verts)
    if xl is None or xr is None:
        return tr("%d: non-circular surface") % i
    return tr("%d: non-circular surface, x from %.2f to %.2f") % (i, xl, xr)


def _fingerprint_of(project) -> Optional[str]:
    """``model_hash`` of ``project``, or None for one that cannot be
    serialised (a test's stand-in): a window without a fingerprint cannot
    tell, and treats its results as current (v0.1.440, D419)."""
    from ogr_api.snapshot import model_hash
    try:
        return model_hash(project)
    except Exception:  # noqa: BLE001 - whatever a stand-in lacks
        return None


# ======================================================================
def _stale_text(newer: bool) -> str:
    """What a window on an earlier run says: that the model was computed
    again since (D505), or that it has to be (D419)."""
    return (tr("There is a more recent result of this model: load it with "
               "Data > Load Latest Results.") if newer
            else tr("Results of an earlier model: compute again."))


class _SummaryDock(QDockWidget):
    """Header summary: method, number of valid surfaces, critical FoS."""

    def __init__(self, parent=None) -> None:
        super().__init__(tr("Summary"), parent)
        self.setObjectName("SummaryDock")
        container = QWidget()
        vbox = QVBoxLayout(container)
        # v0.1.440 (D419) — said when the model is no longer the one these
        # results were computed on, as the main window's results panel says
        # it (D304), with its sentence and its colours; hidden otherwise
        self.stale_label = QLabel(tr(
            "Results of an earlier model: compute again."))
        self.stale_label.setWordWrap(True)
        self.stale_label.setStyleSheet(
            "color: #5a3b00; background: #fff1c2; padding: 3px; "
            "border-radius: 2px;")
        self.stale_label.setVisible(False)
        vbox.addWidget(self.stale_label)
        # v0.1.594 (D505) — beside the notice when there IS a newer run
        from PySide6.QtWidgets import QPushButton
        self.btn_load_latest = QPushButton(tr("Load Latest Results"))
        self.btn_load_latest.setVisible(False)
        vbox.addWidget(self.btn_load_latest)
        self.label = QLabel(tr("<i>No results to display.</i>"))
        self.label.setWordWrap(True)
        self.label.setStyleSheet("padding: 8px; font-size: 10.5pt;")
        vbox.addWidget(self.label)
        vbox.addStretch(1)
        self.setWidget(container)

    def set_stale(self, stale: bool, newer: bool = False) -> None:
        """Show, or take away, the notice; with ``newer`` it says that the
        model was computed again since, and offers that run (D505)."""
        self.stale_label.setText(_stale_text(newer))
        self.stale_label.setVisible(bool(stale))
        self.btn_load_latest.setVisible(bool(stale and newer))

    def show_result(self, result, project=None, factor_report=None) -> None:
        self.project = project if project is not None else getattr(
            self, "project", None)
        # v0.1.165 (D96) — kept beside the result it belongs to, never read
        # back from the settings: see ``ogr_gui.reported_quantity``.
        self.factor_report = (factor_report if factor_report is not None
                              else getattr(self, "factor_report", None))
        # v0.1.443 (D401) -- every surface the run analysed, the user's
        # included: a search that leaves no population and a valid surface
        # drawn by hand is a run with a critical surface, and this said
        # «No results to display.»
        from ogr_slip2d.search import all_evaluations_of, is_user_surface_of
        if result is None or not all_evaluations_of(result):
            self.label.setText(tr("<i>No results to display.</i>"))
            return
        c = result.critical
        if c is None:
            self.label.setText(
                tr('Method: <b>{0}</b><br><i>No valid surfaces ({1} invalid)</i>').format(method_name(result.method_id), result.invalid_count)
            )
            # v0.1.127 - and under a seismic objective "no critical
            # surface" is not the same statement as "no valid surfaces".
            # Every surface can converge perfectly well and still have no
            # critical seismic coefficient, because none of them reached
            # the target factor below the search ceiling. Saying "no valid
            # surfaces" there would send the user to look at the geometry
            # for a problem that is in the seismic settings.
            if (getattr(result, "objective", "fos") != "fos"
                    and result.valid_count):
                self.label.setText(
                    tr('Method: <b>{0}</b><br><i>{1} valid surfaces, none with a critical seismic coefficient: no coefficient within the search range brings them to the target factor of safety.</i>').format(method_name(result.method_id), result.valid_count))
            return
        sd = c.surface.to_dict()
        # v0.1.82 — the hard-coded colour table that used to live here is
        # gone. It listed eight bands (red ≤ 1.00 … grey > 3.00) copied
        # from a colour function the canvas no longer uses, so the window
        # carried TWO legends for one plot and they disagreed: the real
        # scale in the dock on the left, and this table claiming the
        # heatmap meant something else. A legend that is not generated
        # from the mapping it explains will always end up saying that.
        # v0.1.84 — the count that can actually produce the answer below
        # it. A surface screened out by a post-analysis check converged,
        # so it is "valid", but it is barred from being the critical
        # surface; reporting it here made the panel contradict itself.
        n_ok = getattr(result, "analysed_count", result.valid_count)
        # v0.1.127 - the headline number is whatever the run minimised.
        # Printing "FoS" over a Ky run would be the panel contradicting
        # the analysis, which is the fault v0.1.84 fixed one line above.
        kind, label = _reported_quantity(result, self.factor_report)
        value, note = _reported_value(result, c, getattr(self, "project", None),
                                      self.factor_report)
        extra = f"<br><i>{note}</i>" if note else ""
        # v0.1.187 (D160) — the EFFORT, under the population. "Valid / N"
        # says what was analysed; it does not say what it cost, and the
        # two differ by whatever a focus object removed, which belongs to
        # neither count. Shown only when the search reports it, so a
        # result loaded from an older file does not grow a "0".
        intentos = getattr(result, "attempts", 0)
        foco = getattr(result, "focus_rejected", 0)
        if not intentos:
            esfuerzo = ""
        elif foco:
            esfuerzo = (tr("Generation attempts: %d (%d rejected by the "
                           "focus object)") % (intentos, foco)) + "<br>"
        else:
            esfuerzo = (tr("Generation attempts: %d") % intentos) + "<br>"
        # v0.1.419 (D361) -- «—» for a surface that is not a circle: the
        # summary wrote a centre and a radius of 0.00 for it
        cx, cy, radius = circle_cells(sd)
        if radius != "—":
            radius += " m"
        # v0.1.443 (D401) -- the counts above are the search's (D58), so a
        # critical surface the user drew says whose it is
        heading = (tr('Critical surface, defined by the user')
                   if is_user_surface_of(result, c)
                   else tr('Critical surface'))
        self.label.setText(
            tr("Method: <b>{0}</b><br>Valid surfaces: <b>{1}</b> / {2}<br>{3}<br><b>{4}</b><br>{5} = <span style='color:{6}; font-size:14pt;'><b>{7}</b></span>{8}<br>Iterations: {9}<br>Centre: ({10}, {11})<br>Radius: {12}").format(method_name(result.method_id), n_ok, getattr(result, 'total_count', len(result.evaluations)), esfuerzo, heading, label, theme_color('accent'), value, extra, c.iterations, cx, cy, radius)
        )


# ======================================================================
class _ResultsTableDock(QDockWidget):
    """Top-N surfaces table, sortable by FoS."""

    surface_picked = Signal(int)

    def __init__(self, parent=None) -> None:
        super().__init__(tr("Surfaces"), parent)
        self.setObjectName("ResultsTableDock")
        container = QWidget()
        vbox = QVBoxLayout(container)
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(
            ["#", tr("FoS"), tr("Method"), tr("Centre X"), tr("Centre Y"),
             tr("Radius"), tr("Note")]
        )
        # v0.1.421 (D363) -- each column as wide as its contents, heading
        # included, and the table scrolls sideways when they do not fit:
        # stretched, seven columns shared 331 px and every heading was cut
        # («létod», «entro»)
        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.ResizeToContents)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.itemSelectionChanged.connect(self._on_sel)
        vbox.addWidget(self.table)
        self.setWidget(container)

    def show_result(self, result, factor_report=None) -> None:
        self.table.setRowCount(0)
        if result is None:
            return
        # v0.1.369 (D345) — the heading is the run's, every time a result
        # arrives: "FoS" was fixed, and said it over an over-design factor
        # (the summary and the PDF said FSD) and over the factors of a list
        # ordered by Ky. The value follows the heading.
        from ogr_gui.reported_quantity import column_caption, column_value
        self.table.setHorizontalHeaderItem(1, QTableWidgetItem(
            column_caption(result, factor_report)))
        from ogr_gui.core_messages import surface_note
        # v0.1.419 (D361) -- in the order ``critical`` chooses (``top_n``):
        # the admissible surfaces first, then the rejected ones, greyed and
        # with their reason; the row a click picks is the same list
        for i, res in enumerate(result.top_n(100)):
            sd = res.surface.to_dict()
            self.table.insertRow(i)
            self.table.setItem(i, 0, QTableWidgetItem(str(i + 1)))
            self.table.setItem(i, 1, QTableWidgetItem(
                column_value(result, res, factor_report)))
            self.table.setItem(i, 2, QTableWidgetItem(method_name(res.method_id)))
            for col, text in zip((3, 4, 5), circle_cells(sd)):
                self.table.setItem(i, col, QTableWidgetItem(text))
            # v0.1.443 (D401) -- and whose the surface is, when the user
            # drew it (``surface_note``, the results panel's too)
            text, tip = surface_note(result, res)
            note = QTableWidgetItem(text)
            note.setToolTip(tip)
            self.table.setItem(i, 6, note)
            if not getattr(res, "admissible", True):
                for c in range(self.table.columnCount()):
                    self.table.item(i, c).setForeground(
                        QColor(theme_color("muted")))

    def _on_sel(self) -> None:
        rows = self.table.selectionModel().selectedRows()
        if rows:
            self.surface_picked.emit(rows[0].row())


# ======================================================================
class InterpretWindow(QMainWindow):
    """Stand-alone post-processing window."""

    closed = Signal()

    def __init__(self, project: Project, search_result, parent=None, *,
                 factor_report=None, model_fingerprint=None) -> None:
        # v0.1.165 (D96) — keyword-only and defaulted: ten tests build this
        # window positionally, and a run with no design standard has nothing
        # to say here.
        super().__init__(parent)
        # v0.1.440 (D419) — the fingerprint of the model these results were
        # computed on (``ogr_api.snapshot.model_hash``, the one of D304):
        # the main window's, taken as the run started. Without one, the
        # model's as this window is built -- whoever builds it by hand says
        # so that the results are of the model as it is. What the window
        # computes anew on the run's slices (the back analysis) reads the
        # project too, so it has to know whether that is still the model.
        opened_on = _fingerprint_of(project)
        self._model_fingerprint = (model_fingerprint
                                   if model_fingerprint is not None
                                   else opened_on)
        # v0.1.328 (D325) — set before anything writes to it: a long message
        # ends in «…» where the indicators begin, whole in its tooltip
        from ogr_ui.widgets.status_bar import ElidingStatusBar
        self.setStatusBar(ElidingStatusBar(self))
        self.factor_report = factor_report
        # v0.1.433 (D411) -- a default project name translated
        from ogr_gui.labels import project_label
        self.setWindowTitle(tr('OGR Slip2D — Interpret — {0}').format(
            project_label(project)))
        self.resize(1200, 800)
        self.project = project
        # v0.1.655 (spec 014, P4) — the folder last used outlives the session
        attach_folders(self, PREFERENCES)

        # v0.1.9: accept either {method_id: SearchResult} or a single
        # SearchResult (back-compat). Normalize to dict.
        if isinstance(search_result, dict):
            self.results_by_method: dict = dict(search_result)
        else:
            self.results_by_method = {"single": search_result}

        if not self.results_by_method:
            self.search_result = None
        else:
            first_id = next(iter(self.results_by_method))
            self.search_result = self.results_by_method[first_id]
            self._current_method_id = first_id

        # Central read-only canvas
        self.canvas = CanvasView(project, self)
        self.setCentralWidget(self.canvas)
        # v0.1.431 (D398) — a rebuilt scene takes the thrust line and the
        # query label with it
        self.canvas.scene_rebuilt.connect(self._on_scene_rebuilt)
        # v0.1.624 (spec 012, RF-5) -- an event of the project that leaves
        # the results of this model (an annotation, or its undo) rebuilds
        # the scene, and nobody drew the result again: this does, once,
        # unless whoever rebuilt it already did
        self._result_lost = False
        self._redraw_timer = QTimer(self)
        self._redraw_timer.setSingleShot(True)
        self._redraw_timer.setInterval(0)
        self._redraw_timer.timeout.connect(self._draw_lost_result)
        #: the note boxes of this view (``figure_notes``): where the middle
        #: of the methods table is, or None; and the surfaces' labels
        self._methods_table_at = None
        self._factor_labels: list = []
        self.canvas.note_dragged.connect(self._on_note_dragged)
        self.canvas.annotation_drawn.connect(self._on_annotation_drawn)
        #: v0.1.624 (spec 012, RF-4) -- what is drawn on the surface
        #: (``surface_values.SurfaceValues``), or None
        self._surface_values = None
        self._surface_values_dialog = None
        self.canvas.view_scaled.connect(self._on_view_scaled)
        self.canvas.paper_changed.connect(self._draw_surface_values)
        # v0.1.20 — surface display mode (Data menu): the default is the
        # global minimum surface, matching the checked menu radio.
        self._surface_mode = "global_min"
        # v0.1.126 — whether *Show GM Surfaces* is ticked. Declared here
        # rather than left to ``getattr``: a piece of view state that only
        # exists once a slot has run is exactly how the action it belongs
        # to came to draw nothing for so long.
        self._show_minima = False
        self._selected_surface_id = None
        self._fos_filter = None
        self._error_filter = None
        self._query_points: list = []
        self._refresh_canvas_with_highlights()

        # Docks
        self.summary_dock = _SummaryDock(self)
        self.addDockWidget(Qt.RightDockWidgetArea, self.summary_dock)
        self.summary_dock.show_result(self.search_result, self.project,
                                      self.factor_report)

        self.results_dock = _ResultsTableDock(self)
        self.addDockWidget(Qt.RightDockWidgetArea, self.results_dock)
        self.results_dock.show_result(self.search_result, self.factor_report)
        self.results_dock.surface_picked.connect(self._on_surface_picked)

        self.slice_dock = _SliceDataDock(self)
        self.addDockWidget(Qt.BottomDockWidgetArea, self.slice_dock)
        self.slice_dock.zoom_requested.connect(self._zoom_to_current_slice)
        self.slice_dock.geometry_hidden_changed.connect(
            self._set_geometry_hidden)
        self.slice_dock.step_requested.connect(self._step_slice)

        self.summary_dock.btn_load_latest.clicked.connect(
            lambda _=False: self.load_latest_run())

        self._run_search_method = self._search_method_of_run(opened_on)
        # Menus + toolbar
        self._build_menus()
        # v0.1.328 (D324) — a disabled entry says why on the status bar, as
        # in the main window (D289b); these said nothing
        self._disabled_reason = install_disabled_reasons(self)
        self._build_toolbar()
        self._build_method_selector()

        # v0.1.12 — interactive hover/selection state
        self._selected_surface_id = None
        self._selected_result = None
        self._slices_visible = False
        self._query_slice_target = None
        #: v0.1.420 (D360) -- Query Slice Data is a mode, entered from its
        #: menu and left with Esc, the same menu or another query
        self._slice_query_active = False
        self._hover_grid_idx = None  # index of last hovered (cx, cy) cell
        self._hover_throttle_ms = 50
        # Connect canvas hover signal for grid-cell preview
        try:
            self.canvas.scene_hovered.connect(self._on_canvas_hover)
        except AttributeError:
            pass
        # v0.1.420 (D360) -- ONE owner of the clicks, which hands each one
        # to the mode it was made in (the pattern of the main window's
        # ``_on_segment_picked``, D308). The default handler and the slice
        # query's were both connected, and with the query on a click near
        # the grid also picked another surface and put its slice 0 in the
        # panel.
        try:
            self.canvas.scene_clicked.connect(self._on_scene_clicked)
            self.canvas.escape_pressed.connect(self._leave_query_modes)
            self.canvas.tool_mode_changed.connect(self._on_tool_mode)
            # v0.1.331 (D329a) — Measure
            self.canvas.segment_picked.connect(self._on_segment_picked)
            # v0.1.513 (D456) -- the one action a support's context menu
            # offers here, and what the canvas says (Copy Coordinates)
            self.canvas.support_diagram_requested.connect(
                lambda i: self._support_force_diagram(support_index=i))
            self.canvas.status_message.connect(
                lambda m: self.statusBar().showMessage(m, 3000))
        except AttributeError:
            pass

        self.statusBar().showMessage(tr("Post-processing — read-only view. "
                                     "Close this window to return to the model."), 5000)

        # v0.1.49 (phase I1) — the pieces the post-processor
        # specification calls for and this window lacked: a graphical
        # colour scale, the clickable status indicators, an active
        # algorithm read-out and the factor of safety anchored to the
        # critical surface.
        # v0.1.50 (phase I2) — contour settings drive both the canvas
        # colours and the legend, so the two are one source of truth.
        from .contour_fields import start_of_results
        # v0.1.500 (D438) -- by what the run reports: a Ky or a Newmark
        # displacement is not drawn on the fixed scale of a factor
        self._contours_for = self._run_quantity()
        self._contours_edited = False
        # v0.1.650 (D573) -- of *Define User Data*; of this window alone
        self._user_expression = ""
        self.contours = start_of_results(self._contours_for)
        self._build_legend_dock()
        self._build_status_indicators()
        self.canvas.scalar_field_shapes = self._scalar_field_shapes
        self._refresh_legend()
        self._refresh_algorithm_label()
        # v0.1.82 — the first draw above happened before the contour
        # settings existed, so the surfaces came up in the fallback green
        # and only picked up their factor-of-safety colours the next time
        # anything touched the canvas. Draw once more now that the colour
        # function is installed.
        self._refresh_canvas_with_highlights()
        # v0.1.332 (D329b) — the water layers the Groundwater menu opens
        # with (the phreatic surface is ticked): with a finite-element field
        # they are this window's own drawing, which nothing else puts there
        if self._seepage_field() is not None:
            self._refresh_overlays()
        self._fit_dock_titles()
        # v0.1.440 (D419) — as it opens: Interpret can be opened on a result
        # the main window already marks as of an earlier model
        self.refresh_stale(opened_on)
        # v0.1.625 (spec 012, RF-13) -- what Reset View goes back to
        self._opening_options = copy.deepcopy(self.canvas.display_options)
        self._opening_docks = [(dock, self.dockWidgetArea(dock)) for dock in (
            self.legend_dock, self.summary_dock, self.results_dock,
            self.slice_dock)]
        self._opening_checks = [
            (act, act.isChecked()) for act in self.findChildren(
                QAction, options=Qt.FindDirectChildrenOnly)
            if act.isCheckable() and act.actionGroup() is None]

    def _reset_view(self) -> None:
        """View > Reset View: what is shown and how, as the window opened
        (spec 012, RF-13).

        The work stays: the queries, the factor labels and the annotations,
        which have their own Delete; and the method, which is not a way of
        drawing."""
        from ogr_ui.data_tip_mode import DataTipMode
        from .contour_fields import start_of_results
        from ogr_ui.widgets.legend import PANEL
        self._leave_query_modes()
        # first what is drawn the most, so that the rest redraws little
        self._fos_filter = self._error_filter = None
        self._surface_mode = "global_min"
        self._surface_mode_group.actions()[0].setChecked(True)
        self.slice_dock.btn_geometry.setChecked(False)
        self.slice_dock.set_hidden_rows(())
        for act, on in self._opening_checks:
            act.setChecked(on)
        self.indicators.set_state("GRID", self._opening_options.show_grid)
        self._data_tips_last = DataTipMode.MAXIMUM
        self._set_data_tips_mode(DataTipMode.MAXIMUM)
        self._surface_values = None
        if self._surface_values_dialog is not None:
            self._surface_values_dialog.close()
            self._surface_values_dialog.deleteLater()
            self._surface_values_dialog = None
        self._legend_place = PANEL
        self.legend.set_background(False)
        self._place_legend()
        for dock, area in self._opening_docks:
            if dock.isFloating():
                dock.setFloating(False)
            if self.dockWidgetArea(dock) != area:
                self.addDockWidget(area, dock)
            if dock is not self.legend_dock:
                dock.show()
        self.canvas.display_options = copy.deepcopy(self._opening_options)
        self._contours_edited = False
        self._contours_for = self._run_quantity()
        self.contours = start_of_results(self._contours_for)
        self._draw_contours()
        self.canvas.zoom_all()
        self.statusBar().showMessage(tr("The view is as it opened."), 3000)

    def _fit_dock_titles(self) -> None:
        """Every dock at least as wide as its title (v0.1.421, D363): the
        legend's, 96 px wide, read «Leye…» in Spanish at any window size."""
        from PySide6.QtWidgets import QDockWidget, QStyle
        st = self.style()
        room = (2 * (16 + 2 * st.pixelMetric(
            QStyle.PM_DockWidgetTitleBarButtonMargin))
                + 2 * st.pixelMetric(QStyle.PM_DockWidgetTitleMargin) + 8)
        for dock in self.findChildren(QDockWidget):
            need = dock.fontMetrics().horizontalAdvance(dock.windowTitle())
            dock.setMinimumWidth(max(dock.minimumWidth(), need + room))

    # ==================================================================
    # Result context (phase I1)
    # ==================================================================
    def _build_legend_dock(self) -> None:
        """The vertical colour bar, replacing a hand-written HTML table.

        The old legend hard-coded its bands, so it said the same thing
        whatever the results contained. This one is generated from the
        SAME colour function the canvas uses, so the two can never
        disagree.
        """
        from PySide6.QtWidgets import QDockWidget

        from ogr_ui.widgets.legend import ColourScaleLegend

        self.legend = ColourScaleLegend(self)
        # v0.1.657 -- the shared piece has no title of its own, and a search
        # with no valid surface configures no scale
        self.legend.configure(*self.legend.value_range(), None,
                              title=tr("Factor of safety"))
        dock = QDockWidget(tr("Legend"), self)
        dock.setWidget(self.legend)
        dock.setAllowedAreas(Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea)
        self.addDockWidget(Qt.LeftDockWidgetArea, dock)
        self.legend_dock = dock

    # v0.1.625 (spec 012, RF-12)
    def _place_legend(self, *_args) -> None:
        """The legend where Legend Options says, if View > Show Legend is
        ticked. It is one widget: in a corner, its panel is not shown."""
        from ogr_ui.widgets.legend import PANEL
        shown = self._act_legend.isChecked()
        if self._legend_place == PANEL:
            self.legend.leave_view()
            self.legend_dock.setWidget(self.legend)
            self.legend.show()
            self.legend_dock.setVisible(shown)
            return
        self.legend_dock.hide()
        self.legend.stick_to(
            self.canvas, self._legend_place,
            self.canvas.RULER_PX if self.canvas.ruler_shown
            else (0, 0))
        self.legend.setVisible(shown)

    def _run_quantity(self) -> str:
        """``"ky"``, ``"newmark"`` or ``"fos"``: what the active result
        reports (``reported_caption``; an over-design factor is a factor
        here, drawn on the factor's scale). v0.1.500 (D438)."""
        from ogr_slip2d.reported import KY, NEWMARK, reported_caption
        res = getattr(self, "search_result", None)
        caption = reported_caption(res) if res is not None else "fos"
        return caption if caption in (KY, NEWMARK) else "fos"

    def _follow_run_quantity(self) -> None:
        """A method switch to a result that reports another quantity takes
        that quantity's starting scale, unless the user set one in the
        contour options (v0.1.500, D438)."""
        from .contour_fields import start_of, start_of_results
        kind = self._run_quantity()
        if kind != getattr(self, "_contours_for", kind) and not getattr(
                self, "_contours_edited", False):
            field = self.contours.field
            self.contours = start_of_results(kind)
            if field != "fos":
                self.contours = start_of(field)
        self._contours_for = kind

    def _field_title(self) -> str:
        """The title of a groundwater field's scale, with its unit; of the
        user's, the expression, whose unit only they know."""
        from .contour_fields import SCALAR_FIELDS, USER_FIELD, field_unit
        field = self.contours.field
        if field == USER_FIELD:
            return self._user_expression
        return "%s [%s]" % (tr(SCALAR_FIELDS.get(field, field)),
                            field_unit(self.project, field)[1])

    def _nodal_field(self, field: str):
        """``contour_fields.nodal_field``, and the user's field (v0.1.650, D573):
        its EXPRESSION is what the window keeps, so that a new groundwater
        run has its own values. Evaluated once per run, expression and system
        of units; None where it cannot be."""
        from .contour_fields import (USER_FIELD, UserFieldError, nodal_field,
                                     user_field)
        if field != USER_FIELD:
            return nodal_field(self.project, field)
        if not self._user_expression:
            return None
        mesh = getattr(self.project, "fem_mesh", None)
        water = getattr(self.project, "seepage_result", None)
        units = (self._user_expression,
                 self.project.settings.units.system_id)
        kept = getattr(self, "_user_field_kept", None)
        if kept is None or kept[0] is not mesh or kept[1] is not water \
                or kept[2] != units:
            try:
                found = user_field(self.project, self._user_expression)
            except UserFieldError:
                found = None
            kept = self._user_field_kept = (mesh, water, units, found)
        return kept[3]

    def _scalar_field_shapes(self):
        """The contours of the groundwater field chosen, for the canvas,
        which asks each time it draws the model (v0.1.626, D570); None with
        the factor of safety, whose colours are on the slip centres.

        The field is the one the project has NOW, so a new groundwater run
        is drawn, on a scale fitted to it, and one that is gone leaves the
        scale of the results instead of a legend of nothing."""
        from .contour_fields import start_of_results
        if self.contours.field == "fos":
            return None
        found = self._nodal_field(self.contours.field)
        if found is None:
            self.contours = start_of_results(self._run_quantity())
            self._contours_edited = False
            self._refresh_legend()
            return None
        if self._geometry_hidden:
            return None         # the slice alone, for a capture
        self._refresh_legend()
        # v0.1.650 (D573) -- and the expression: two of them share the run
        # and can share the settings
        of = (found[0], getattr(self.project, "seepage_result", None),
              self._user_expression)
        drawn = getattr(self, "_field_drawn", None)
        if drawn is None or drawn[0][0] is not of[0] \
                or drawn[0][1] is not of[1] or drawn[0][2] != of[2] \
                or drawn[1] != self.contours:
            import dataclasses
            from ogr_gui.field_contours import field_shapes
            drawn = self._field_drawn = (
                of, dataclasses.replace(self.contours),
                field_shapes(*found, self.contours))
        return drawn[2]

    def current_field_values(self) -> list:
        """The scalar values behind the active contour field.

        For the factor, the SEARCH's population alone (v0.1.443, D401:
        reported and left as it was). The scale and the legend are fitted to
        these values, so with the automatic range the mark of a critical
        surface the user drew can fall below the scale, and with a search
        that left no population there is no legend at all. The canvas's
        heat map does not read this list: it paints the minimum per centre
        of ``valid()``, which has the user's circles.
        """
        field = self.contours.field
        if field == "fos":
            res = self.search_result
            if res is None:
                return []
            # v0.1.500 (D438) -- on a Ky or Newmark run, the run's number of
            # each surface (the Ky, the displacement in the project's unit),
            # which the centre map and the lines are painted in
            kind = self._run_quantity()
            if kind != "fos":
                from ogr_gui.reported_quantity import centre_value
                values = (centre_value(self.project, res, e, kind)
                          for e in getattr(res, "evaluations", [])
                          if e.is_valid)
                return [v for v in values if v is not None]
            return [e.fos for e in getattr(res, "evaluations", [])
                    if e.is_valid]
        found = self._nodal_field(field)
        return [] if found is None else found[1]

    def _refresh_legend(self) -> None:
        """Point the legend at the active field, through the contour
        settings.

        Legend and canvas both ask the SAME ``ContourSettings`` for the
        colour of a value, so a change of palette, range or interval
        count is reflected in both without any further plumbing.
        """
        legend = getattr(self, "legend", None)
        if legend is None:
            return
        # v0.1.626 (D570) -- the field chosen owns the colours: with one of
        # the groundwater, no factor is painted in its scale, neither the
        # centres' nor the surfaces'
        from ogr_ui.contours import ContourMode as _CMode
        from .contour_fields import USER_FIELD, fit_percentile
        water = self.contours.field != "fos"
        # v0.1.649 (D572) -- and with the contours off there is no map: it
        # was painted all the same, in the fixed bands of the main window
        self.canvas.centre_map_shown = (
            not water and self.contours.mode != _CMode.OFF)
        self._gate_supplemental_contours()
        if water:
            self.canvas.set_contour_colour_fn(None)
        values = self.current_field_values()
        if not values:
            return
        kind = self._run_quantity()
        if self.contours.auto_range:
            # v0.1.500 (D438) -- a displacement's critical end is its TOP,
            # which the percentile that trims a deep-seated factor would cut
            self.contours.fit_to(values, percentile=fit_percentile(
                self.contours.field, kind))
        res = self.search_result
        crit = (res.critical.fos
                if (self.contours.field == "fos" and res
                    and res.critical) else None)
        seismic_title = ""
        if self.contours.field == "fos" and kind != "fos":
            from ogr_gui.reported_quantity import (centre_scale_title,
                                                   centre_value)
            seismic_title = centre_scale_title(self.project, kind)
            crit = (centre_value(self.project, res, res.critical, kind)
                    if res is not None and res.critical is not None
                    else None)
        # v0.1.82 — a banded plot gets a banded legend, with the boundary
        # labels the settings compute (so the top one reads "6.000+").
        banded = self.contours.mode in (_CMode.FILLED,
                                        _CMode.FILLED_LINES)
        legend.configure(
            self.contours.vmin, self.contours.vmax,
            self.contours.colour_for,
            # v0.1.435 (D413) -- the factor by its name under a standard
            # an expression is one word to the legend: it may be cut after
            # a sign, with a break that has no width
            title=(re.sub(r"([-+*/%()])(?=.)", "\\1\u200b",
                          self._field_title())
                   if self.contours.field == USER_FIELD
                   else self._field_title() if water else seismic_title or (
                tr("Over-design factor") if self._factored_view()
                else tr("Factor of safety"))),
            steps=self.contours.intervals,
            decimals=self.contours.decimals,
            scientific=self.contours.scientific, mark=crit,
            bands=(self.contours.band_colours() if banded else None),
            labels=([self.contours.band_label(i)
                     for i in range(self.contours.intervals + 1)]
                    if banded else None))
        # And the canvas uses the same mapping
        if not water:
            self.canvas.set_contour_colour_fn(
                None if self.contours.mode == _CMode.OFF
                else self.contours.colour_for)

    def _contour_options(self) -> None:
        """Configure the contour plot."""
        self._edit_contours(self.contours)

    def _edit_contours(self, start) -> None:
        """The contour options, opened on the settings ``start``."""
        from .contour_fields import (USER_FIELD, available_fields,
                                     options_dialog)
        fields = available_fields(self.project, self.search_result) \
            or ["fos"]
        if self._nodal_field(USER_FIELD) is not None:
            fields.append(USER_FIELD)
        # v0.1.502 -- with what the run reports, so that the dialog starts,
        # fits and restores the scale the window draws
        if start.field == self.contours.field:
            values = self.current_field_values()
        else:
            found = self._nodal_field(start.field)
            values = [] if found is None else found[1]
        dlg = options_dialog(start, fields, values, self,
                             quantity=self._run_quantity(),
                             expression=self._user_expression)
        if not dlg.exec():
            return
        self.contours = dlg.settings
        # v0.1.500 (D438) -- the user's scale is kept across a method switch
        self._contours_edited = True
        self._draw_contours()

    def _draw_contours(self) -> None:
        self._refresh_legend()
        if hasattr(self.canvas, "refresh_scene"):
            self.canvas.refresh_scene()
        self._refresh_canvas_with_highlights()

    #: The constraints of a click, by their word on the status bar
    _SNAP_WORDS = {"SNAP": "snap", "ORTHO": "ortho", "OSNAP": "osnap"}

    def _build_status_indicators(self) -> None:
        """Coordinates plus the clickable SNAP / GRID / ORTHO / OSNAP and
        DATA TIPS words the specification requires in the status bar."""
        from ogr_ui.widgets.legend import StatusIndicators

        self.indicators = StatusIndicators(
            self.statusBar(),
            initial={"DATA TIPS": True,
                     # v0.1.625 -- it said off over a grid that was drawn,
                     # so the first click changed nothing
                     "GRID": self.canvas.display_options.show_grid,
                     **{word: getattr(self.canvas.snap_settings, attr)
                        for word, attr in self._SNAP_WORDS.items()}})
        # v0.1.624 (spec 012, RF-5) -- three words that changed nothing (and
        # SNAP said off over a canvas that snapped): the tools need them
        for word, attr in self._SNAP_WORDS.items():
            self.indicators.connect(word, functools.partial(
                setattr, self.canvas.snap_settings, attr))
        self.canvas.snap_flag_changed.connect(
            lambda attr, on: self.indicators.set_state(attr.upper(), on))
        try:
            self.canvas.scene_hovered.connect(
                lambda x, y: self.indicators.set_coordinates(x, y))
        except Exception:  # noqa: BLE001
            pass
        self.indicators.connect("GRID", self._on_grid_toggled)
        self.indicators.connect("DATA TIPS", self._on_datatips_toggled)
        # v0.1.624 (D528) -- after the preview of the grid cell, which
        # redraws the scene and the labels this reads
        try:
            self.canvas.tip_source = self._on_tip_hover
        except AttributeError:       # a stub canvas in a test
            pass

    def _on_grid_toggled(self, on: bool) -> None:
        if hasattr(self.canvas, "set_grid_visible"):
            self.canvas.set_grid_visible(bool(on))

    # ------------------------------------------------------------------
    # v0.1.624 (D528, spec 012 RF-10) -- the data tips. The menu and the
    # word on the status bar wrote two attributes that nothing read. They
    # are ONE setting: the mode, and the last one that was not None, which is
    # what the word brings back.
    def _on_datatips_toggled(self, on: bool) -> None:
        from ogr_ui.data_tip_mode import DataTipMode
        self._set_data_tips_mode(self._data_tips_last if on
                                 else DataTipMode.NONE)

    def _set_data_tips_mode(self, mode) -> None:
        """Data Tips: None, Maximum or Minimum, for the canvas, the menu and
        the word on the status bar alike."""
        from ogr_ui.data_tip_mode import DataTipMode
        self._data_tips_mode = mode
        if mode != DataTipMode.NONE:
            self._data_tips_last = mode
        act = self._data_tip_actions.get(mode)
        if act is not None:
            act.setChecked(True)
        indicators = getattr(self, "indicators", None)
        if indicators is not None:
            indicators.set_state("DATA TIPS", mode != DataTipMode.NONE)
        self.canvas.setToolTip("")
        self.canvas.tips_off = mode == DataTipMode.NONE

    def _on_tip_hover(self, x: float, y: float) -> None:
        """The data tip of a point, for the canvas to show: worked out when
        Qt asks for one, since looking for what is under the pointer takes
        half a second among 20 000 surfaces drawn.

        The label of a factor first, then the surface's own line (whose item
        already says its factor), then what the modeller window reads:
        loads, supports, materials (``data_tips.tip_at``)."""
        from ogr_gui.data_tips import surface_tip, tip_at
        from ogr_ui.data_tip_mode import DataTipMode
        mode = self._data_tips_mode
        if mode == DataTipMode.NONE:
            self.canvas.setToolTip("")
            return
        from .canvas import SlipSurfaceItem
        text = None
        for item in self.canvas.items(self.canvas.mapFromScene(x, y)):
            res = getattr(item, "_surface_result", None)
            if res is not None:
                text = surface_tip(self.search_result, res, mode,
                                   self.project, self.factor_report,
                                   self._run_search_method)
                break
            if isinstance(item, SlipSurfaceItem):
                text = ""
        if text is None:
            scale = abs(self.canvas.transform().m11()) or 1.0
            text = tip_at(self.project, x, y, mode, 8.0 / scale)
        self.canvas.setToolTip(text)

    def _search_method_of_run(self, model_now=None):
        """The search that made the run shown, while the model is still the
        one it was run on; None once it is not: the search is a setting of
        the project, and the result does not keep it."""
        search = getattr(getattr(self.project, "settings", None), "search",
                         None)
        return (getattr(search, "search_method", None)
                if self.results_are_current(model_now) else None)

    def critical_label_text(self) -> str:
        """Text of the label anchored to the critical surface.

        v0.1.127 - it carries the quantity the run reports, so a Newmark
        run labels its surface in centimetres and a Ky run in
        coefficients. The specification describes the factor of safety
        because until now there was nothing else to describe.
        """
        res = self.search_result
        if res is None or res.critical is None:
            return ""
        text, _tip = _reported_value(res, res.critical,
                                     getattr(self, "project", None),
                                     getattr(self, "factor_report", None))
        return text

    def active_algorithm(self) -> str:
        """Which numerical method produced what is on screen."""
        res = self.search_result
        return getattr(res, "method_id", "") if res else ""

    # ==================================================================
    # Menus
    # ==================================================================
    def _build_menus(self) -> None:
        mb = self.menuBar()

        # -- File ------------------------------------------------------
        m_file = mb.addMenu(tr("File"))
        m_file.addAction(QAction(tr("Export Image..."), self, triggered=self._export_image))
        m_file.addAction(QAction(tr("Export Data (CSV)..."), self, triggered=self._export_data_csv))
        # v0.1.624 (spec 012, RF-6)
        m_file.addAction(QAction(tr("Print Preview..."), self,
                                 triggered=self._print_preview))
        m_file.addSeparator()
        act_close = QAction(tr("Close"), self, shortcut=QKeySequence("Ctrl+W"))
        act_close.triggered.connect(self.close)
        m_file.addAction(act_close)

        # -- Edit ------------------------------------------------------
        m_edit = mb.addMenu(tr("Edit"))
        # v0.1.624 (spec 012, RF-5) -- the modeller's own two, with the name
        # of the step they would undo: what is drawn here is in its history
        history = getattr(self.parent(), "_actions", None) or {}
        self._m_edit = m_edit
        self._history_actions = [history[key] for key in ("undo", "redo")
                                 if key in history]
        for act in self._history_actions:
            m_edit.addAction(act)
        if history:
            m_edit.addSeparator()
        m_edit.addAction(QAction(tr("Copy Image"), self,
                                 triggered=self._copy_image))

        # -- Data ------------------------------------------------------
        # -- View ------------------------------------------------------
        from ogr_ui.widgets.legend import PANEL
        m_view = mb.addMenu(tr("View"))
        m_zoom = m_view.addMenu(tr("Zoom"))
        m_zoom.addAction(QAction(tr("Zoom All"), self,
                                 triggered=self.canvas.zoom_all))
        m_zoom.addAction(QAction(tr("Zoom In"), self,
                                 triggered=lambda: self.canvas.zoom_by(1.25)))
        m_zoom.addAction(QAction(tr("Zoom Out"), self,
                                 triggered=lambda: self.canvas.zoom_by(1 / 1.25)))
        m_view.addSeparator()
        # v0.1.625 (spec 012, RF-13)
        m_view.addAction(QAction(tr("Reset View"), self,
                                 triggered=self._reset_view))
        m_view.addSeparator()
        act_leg = self._act_legend = QAction(tr("Show Legend"), self,
                                             checkable=True)
        act_leg.setChecked(True)
        self._legend_place = PANEL
        act_leg.toggled.connect(self._place_legend)
        m_view.addAction(act_leg)
        m_view.addAction(QAction(tr("Contour Options..."), self,
                                 triggered=self._contour_options))
        m_view.addAction(QAction(tr("Legend Options..."), self,
                                 triggered=self._legend_options))
        m_view.addSeparator()
        m_tips = m_view.addMenu(tr("Data Tips"))
        from PySide6.QtGui import QActionGroup

        from ogr_ui.data_tip_mode import DataTipMode
        self._data_tips_mode = self._data_tips_last = DataTipMode.MAXIMUM
        self._data_tip_actions: dict = {}
        tips_group = QActionGroup(self)      # one mode at a time (D528)
        tips_group.setExclusive(True)
        for label, mode in ((tr("None"), DataTipMode.NONE),
                            (tr("Maximum"), DataTipMode.MAXIMUM),
                            (tr("Minimum"), DataTipMode.MINIMUM)):
            act = QAction(label, self, checkable=True)
            act.setChecked(mode == DataTipMode.MAXIMUM)
            act.triggered.connect(
                lambda _c=False, m=mode: self._set_data_tips_mode(m))
            tips_group.addAction(act)
            m_tips.addAction(act)
            self._data_tip_actions[mode] = act

        m_data = mb.addMenu(tr("Data"))
        self._surface_mode_group = QActionGroup(self)
        self._surface_mode_group.setExclusive(True)
        act_gm = QAction(tr("Global Minimum"), self, checkable=True,
                         checked=True)
        act_min = QAction(tr("Minimum Surfaces"), self, checkable=True)
        act_all = QAction(tr("All Surfaces"), self, checkable=True)
        act_min.setToolTip(tr(
            "The lowest factor of safety at each slip-centre grid point."))
        act_all.setToolTip(tr("Every valid slip surface analysed."))
        act_gm.triggered.connect(lambda: self._set_surface_mode("global_min"))
        act_min.triggered.connect(lambda: self._set_surface_mode("minimum"))
        act_all.triggered.connect(lambda: self._set_surface_mode("all"))
        for a in (act_gm, act_min, act_all):
            self._surface_mode_group.addAction(a)
            m_data.addAction(a)
        m_data.addSeparator()
        # v0.1.594 (D505)
        self._act_load_latest = QAction(tr("Load Latest Results"), self,
                                        triggered=self.load_latest_run)
        m_data.addAction(self._act_load_latest)
        m_data.addAction(QAction(tr("Filter Surfaces..."), self,
                                 triggered=self._filter_surfaces))
        m_data.addAction(QAction(tr("Graph SF Along Slope..."), self,
                                 triggered=self._graph_sf_along_slope))
        m_data.addAction(QAction(tr("Export Raw Data..."), self,
                                 triggered=self._export_raw_data))
        # v0.1.201 — it exported one row per SURFACE, the same file as
        # Export Data; now the slices of the selected (or critical)
        # surface, with the method's numbers.
        m_data.addAction(QAction(tr("Export Slice Data (CSV)..."), self,
                                 triggered=self._export_slice_data_csv))
        # v0.1.635 (D533)
        m_data.addAction(QAction(tr("Add Slice Table to Report"), self,
                                 triggered=self._add_slices_to_report))
        m_data.addAction(QAction(tr("Summary of Invalid Surfaces..."), self,
                                 triggered=self._query_invalid_summary))
        # v0.1.625 (spec 012, RF-8)
        self._act_by_method = QAction(tr("Factor by Method..."), self,
                                      triggered=self._chart_by_method)
        self._gate_by_method()
        m_data.addAction(self._act_by_method)
        # v0.1.53 (phase I3) — the remaining Data entries. Those that
        # depend on something the project may not have (a transient run,
        # supports) are DISABLED rather than hidden, so the user can see
        # the capability exists and what it needs.
        m_data.addSeparator()
        self._act_sf_time = QAction(tr("Graph SF with Time..."), self,
                                    triggered=self._graph_sf_with_time)
        # v0.1.328 (D324) — the reason in the status tip too, while
        # disabled: no menu shows a tooltip (``disabled_reasons.gate``)
        reason = tr("Requires a transient groundwater analysis with "
                    "per-stage factors of safety.")
        gate(self._act_sf_time,
             getattr(self.project, "transient_results", None), reason)
        self._act_sf_time.setToolTip(reason)
        m_data.addAction(self._act_sf_time)

        self._act_support_force = QAction(
            tr("Support Force Analysis..."), self,
            triggered=self._support_force_analysis)
        reason = tr("Requires at least one support in the model.")
        gate(self._act_support_force,
             getattr(self.project, "supports", []), reason)
        self._act_support_force.setToolTip(reason)
        m_data.addAction(self._act_support_force)

        # v0.1.124 -- what ``Support Force Analysis`` cannot say: WHICH
        # failure mode governs. A helical anchor has seven competing, and
        # the winner changes twice along a five-metre anchor.
        self._act_support_diagram = QAction(
            tr("Support Force Diagram..."), self,
            triggered=self._support_force_diagram)
        gate(self._act_support_diagram,
             getattr(self.project, "supports", []), reason)
        self._act_support_diagram.setToolTip(reason)
        m_data.addAction(self._act_support_diagram)

        # v0.1.440 (D419) — kept, to gate it: it prices the run's critical
        # surface against the project, so it needs the run's model
        # (``refresh_stale``)
        self._act_back_analysis = QAction(
            tr("Back Analysis..."), self,
            triggered=self._back_analysis_report)
        m_data.addAction(self._act_back_analysis)
        self._act_supp_contours = QAction(tr("Supplemental Contours"), self,
                                          checkable=True)
        self._act_supp_contours.setToolTip(tr(
            "Overlay iso-lines of the contoured field on top of the "
            "filled bands."))
        self._act_supp_contours.toggled.connect(
            self._toggle_supplemental_contours)
        # gated by the field drawn, with the legend
        m_data.addAction(self._act_supp_contours)

        # -- Query -----------------------------------------------------
        # v0.1.82 — ordered as the reference orders it: the three Query
        # verbs first, then what a Query lets you look at.
        m_query = mb.addMenu(tr("Query"))
        m_query.addAction(QAction(tr("Add Query"), self,
                                  triggered=self._add_query))
        m_query.addAction(QAction(tr("Graph Query..."), self,
                                  triggered=self._graph_query))
        m_query.addAction(QAction(tr("Delete Query..."), self,
                                  triggered=self._delete_query))
        m_query.addSeparator()
        self._act_show_slices = QAction(tr("Show Slices"), self,
                                        checkable=True)
        self._act_show_slices.toggled.connect(self._toggle_slices)
        m_query.addAction(self._act_show_slices)
        # v0.1.420 (D360) -- a mode, so it is ticked while it is on
        self._act_query_slice = QAction(tr("Query Slice Data"), self,
                                        checkable=True)
        self._act_query_slice.toggled.connect(self._on_query_slice_toggled)
        m_query.addAction(self._act_query_slice)
        # v0.1.22 — line of thrust overlay (interslice resultants)
        self._act_thrust = QAction(tr("Show Line of Thrust"), self,
                                   checkable=True)
        self._act_thrust.toggled.connect(self._toggle_thrust_line)
        m_query.addAction(self._act_thrust)
        m_query.addSeparator()
        m_query.addAction(QAction(tr("Show Values Along Surface..."), self,
                                  triggered=self._show_values_along))
        # v0.1.624 (spec 012, RF-4)
        m_query.addAction(QAction(tr("Draw Values on Surface..."), self,
                                  triggered=self._values_on_surface))
        # v0.1.625 (spec 012, RF-7)
        self._act_lambda = QAction(tr("Factor against Lambda..."), self,
                                   triggered=self._lambda_chart)
        m_query.addAction(self._act_lambda)
        # v0.1.15 — additional queries the reference offers
        m_query.addAction(QAction(tr("Free Body Diagram of Slice..."), self,
                                  triggered=self._free_body_diagram))
        m_query.addAction(QAction(tr("Surfaces Crossing Point..."), self,
                                  triggered=self._surfaces_through_point))
        m_query.addAction(QAction(tr("Add Result Table (sortable)..."), self,
                                  triggered=self._add_result_table))
        m_query.addSeparator()
        # Both of these used to be dead: "Query Invalid Surfaces" opened a
        # summary (a Data-menu thing, still available there) and "Text
        # during Query" was a checkbox connected to nothing at all. They
        # are toggles that govern what Add Query shows, which is what the
        # reference documents and what makes them worth having.
        self._act_query_invalid = QAction(tr("Query Invalid Surfaces"), self,
                                          checkable=True, checked=True)
        self._act_query_invalid.setToolTip(tr(
            "While picking a query, show the error code of centres where "
            "no valid surface could be computed."))
        m_query.addAction(self._act_query_invalid)
        self._act_query_text = QAction(tr("Text during Query"), self,
                                       checkable=True, checked=True)
        self._act_query_text.setToolTip(tr(
            "Show the factor of safety, radius and centre in a floating "
            "label while picking a query."))
        self._act_query_text.toggled.connect(
            lambda on: None if on else self._clear_query_label())
        m_query.addAction(self._act_query_text)

        # -- Groundwater ----------------------------------------------
        m_gw = mb.addMenu(tr("Groundwater"))
        # v0.1.332 (D329b) — four check boxes that changed nothing (rule 7).
        # Each one now draws a layer over this canvas (``_water_overlays``):
        # the free surface of the finite-element result or, without one,
        # the model's water table; the model's piezometric lines; the
        # element velocities; and streamlines traced through them.
        self._act_gw_phreatic = QAction(tr("Phreatic Surface"), self,
                                        checkable=True, checked=True)
        self._act_gw_piezo = QAction(
            tr("Piezometric Lines"), self, checkable=True,
            checked=bool(self.canvas.display_options.show_piezometric))
        self._act_gw_vectors = QAction(tr("Flow Vectors"), self,
                                       checkable=True)
        self._act_gw_streams = QAction(tr("Streamlines"), self,
                                       checkable=True)
        for act in (self._act_gw_phreatic, self._act_gw_piezo,
                    self._act_gw_vectors, self._act_gw_streams):
            act.toggled.connect(lambda _on: self._refresh_overlays())
            m_gw.addAction(act)
        m_gw.addSeparator()
        m_gw.addAction(QAction(tr("Export All Nodal Values..."), self,
                                triggered=self._export_nodal_values))
        # v0.1.626 (D570) -- the contour options of View, starting at a
        # groundwater field, and the legend of what is drawn. They were said
        # to be settings of their own (v0.1.53): the contours' were stored
        # and drew nothing, and the legend's were View's already.
        m_gw.addSeparator()
        self._act_gw_contours = QAction(tr("Contour Options..."), self,
                                        triggered=self._gw_contour_options)
        m_gw.addAction(self._act_gw_contours)
        m_gw.addAction(QAction(tr("Legend Options..."), self,
                                triggered=self._legend_options))
        m_gw.addSeparator()
        m_gw.addAction(QAction(tr("Query..."), self,
                                triggered=self._gw_query))
        self._act_gw_user_data = QAction(tr("Define User Data..."), self,
                                         triggered=self._gw_user_data)
        m_gw.addAction(self._act_gw_user_data)
        m_gw.addSeparator()
        self._act_gw_iter = QAction(tr("Iteration History..."), self,
                                    triggered=self._gw_iteration_history)
        self._act_gw_conv = QAction(tr("Convergence Plot..."), self,
                                    triggered=self._gw_convergence)
        for act in (self._act_gw_iter, self._act_gw_conv):
            m_gw.addAction(act)
        self._gate_groundwater()

        # -- Statistics -----------------------------------------------
        m_stat = mb.addMenu(tr("Statistics"))
        m_stat.addAction(QAction(tr("Histogram Plot..."), self,
                                  triggered=self._histogram))
        m_stat.addAction(QAction(tr("Cumulative Plot..."), self,
                                  triggered=self._cumulative))
        m_stat.addAction(QAction(tr("Scatter Plot..."), self,
                                  triggered=self._scatter))
        # v0.1.53 — the rest of the statistics module. Every one of these
        # needs a probabilistic or sensitivity result, so they are
        # disabled with a tooltip saying what to run first.
        m_stat.addSeparator()
        self._act_sens_plot = QAction(tr("Sensitivity Plot..."), self,
                                      triggered=self._sensitivity_plot)
        # v0.1.433 (D411) -- the tornado, by the owner's decision: the dialog
        # existed and no menu opened it
        self._act_sens_tornado = QAction(tr("Sensitivity Tornado..."), self,
                                         triggered=self._sensitivity_tornado)
        self._act_conv_plot = QAction(tr("Convergence Plot..."), self,
                                      triggered=self._convergence_plot)
        self._act_export_stats = QAction(
            tr("Export Statistics Data..."), self,
            triggered=self._export_statistics)
        self._act_show_gm = QAction(tr("Show GM Surfaces"), self,
                                    checkable=True)
        self._act_show_gm.toggled.connect(self._toggle_gm_surfaces)
        self._act_pick_gm = QAction(tr("Pick GM Surfaces"), self,
                                    triggered=self._pick_gm_surfaces)
        self._act_crit_prob = QAction(
            tr("Critical Probabilistic Surface"), self, checkable=True)
        self._act_crit_prob.toggled.connect(self._toggle_critical_prob)
        for act in (self._act_sens_plot, self._act_sens_tornado,
                    self._act_conv_plot, self._act_export_stats,
                    self._act_crit_prob):
            m_stat.addAction(act)

        # v0.1.126 — the two "several minima" actions have a SECOND source
        # since this version: a multimodal search fills
        # ``SearchResult.minima`` without any statistics being run. Gating
        # them on a probabilistic result alone would leave the minima of a
        # Particle Swarm search unreachable from any menu, which is the
        # defect rule 3 exists to catch — and it would be a new one, not
        # an inherited one.
        # v0.1.328 (D324) — their tooltip says what they do; the status tip
        # says what they need (``refresh_statistics_gates``)
        for act in (self._act_show_gm, self._act_pick_gm):
            act.setToolTip(tr(
                "Draws every minimum the result reports: the regions a "
                "multimodal search told apart, or the per-sample global "
                "minima of an Overall Slope run."))
            m_stat.addAction(act)
        self.refresh_statistics_gates()

        # -- Tools ----------------------------------------------------
        m_tools = mb.addMenu(tr("Tools"))
        # v0.1.624 (spec 012, RF-5) -- the modeller's annotation tools, in
        # the modeller's order
        from .canvas.tool_mode import ToolMode
        m_draw = m_tools.addMenu(tr("Draw"))
        m_dim = m_tools.addMenu(tr("Dimensions"))
        for menu, name, mode in (
                (m_draw, tr("Line"), ToolMode.DRAW_ANN_LINE),
                (m_draw, tr("Arrow"), ToolMode.DRAW_ANN_ARROW),
                (m_draw, tr("Polyline"), ToolMode.DRAW_ANN_POLYLINE),
                (m_draw, tr("Polygon"), ToolMode.DRAW_ANN_POLYGON),
                (m_draw, tr("Rectangle"), ToolMode.DRAW_ANN_RECTANGLE),
                (m_draw, tr("Circle"), ToolMode.DRAW_ANN_CIRCLE),
                (m_draw, tr("Add Text"), ToolMode.DRAW_ANN_TEXT),
                (m_draw, tr("Water Level Symbol"),
                 ToolMode.DRAW_ANN_WATER_LEVEL),
                (m_dim, tr("Dimension Length"), ToolMode.DRAW_ANN_DIM_LENGTH),
                (m_dim, tr("Dimension Angle"), ToolMode.DRAW_ANN_DIM_ANGLE),
                (m_dim, tr("Dimension X"), ToolMode.DRAW_ANN_DIM_X),
                (m_dim, tr("Dimension Y"), ToolMode.DRAW_ANN_DIM_Y),
                (m_tools, tr("Add Axes"), ToolMode.DRAW_ANN_AXES)):
            menu.addAction(QAction(
                name, self,
                triggered=lambda _c=False, m=mode: self._annotate(m)))
        m_tools.addAction(QAction(tr("Add Image..."), self,
                                  triggered=self._add_image))
        # v0.1.331 (D329a) — two clicks on this canvas, nothing written
        m_tools.addAction(QAction(
            tr("Measure"), self,
            triggered=lambda: self.canvas.set_tool_mode(ToolMode.MEASURE)))
        m_ann = m_tools.addMenu(tr("Annotations"))
        for name, slot in (
                (tr("Manage Annotations..."), self._manage_annotations),
                (tr("Show All Annotations"), self._show_annotations),
                (tr("Hide All Annotations"), self._hide_annotations),
                (tr("Delete All Annotations"), self._delete_annotations)):
            m_ann.addAction(QAction(name, self, triggered=slot))
        m_tools.addSeparator()
        # and the two that read the results, of this window alone
        self._act_methods_table = QAction(tr("Methods Table on the View"),
                                          self, checkable=True)
        self._act_methods_table.toggled.connect(self._toggle_methods_table)
        m_tools.addAction(self._act_methods_table)
        m_tools.addAction(QAction(tr("Factor Label on Surface"), self,
                                  triggered=self._add_factor_label))
        self._act_remove_factor_labels = QAction(
            tr("Remove Factor Labels"), self,
            triggered=self._remove_factor_labels)
        self._gate_factor_labels()
        m_tools.addAction(self._act_remove_factor_labels)

        # -- Window ---------------------------------------------------
        m_win = mb.addMenu(tr("Window"))
        m_win.addAction(self.summary_dock.toggleViewAction())
        m_win.addAction(self.results_dock.toggleViewAction())
        m_win.addAction(self.slice_dock.toggleViewAction())

        # -- Help -----------------------------------------------------
        # v0.1.250 — the same door as F1 in the main window: the online
        # documentation in the language of the interface, instead of a box
        # of its own with one line of text (see ``ogr_gui.documentation``).
        m_help = mb.addMenu(tr("Help"))
        self._act_help_topics = QAction(tr("Help Topics"), self)
        self._act_help_topics.triggered.connect(self._open_documentation)
        m_help.addAction(self._act_help_topics)

    def _open_documentation(self) -> None:
        from .documentation import open_documentation
        open_documentation(self)

    # ==================================================================
    # v0.1.9 — Method selector toolbar (top of window)
    # ==================================================================
    def _build_method_selector(self) -> None:
        """Add a toolbar with a dropdown to switch between LEM methods.

        Only shown when more than one method has been computed.
        """
        from PySide6.QtWidgets import QComboBox, QLabel, QToolBar

        if len(self.results_by_method) <= 1:
            # v0.1.49 — the method SELECTOR is pointless with one method,
            # but the active algorithm read-out is not: which method
            # produced the numbers on screen is the first thing a reader
            # of a report needs, single method or not. So the toolbar is
            # still created, just without the combo box.
            tb = QToolBar(tr("Method"), self)
            tb.setMovable(False)
            tb.setObjectName("MethodSelectorToolbar")
            self.lbl_algorithm = QLabel("")
            self.lbl_algorithm.setStyleSheet(
                "QLabel { padding: 0 8px; font-weight: bold; }")
            tb.addWidget(self.lbl_algorithm)
            self.addToolBar(Qt.TopToolBarArea, tb)
            return

        tb = QToolBar(tr("Method"), self)
        tb.setMovable(False)
        tb.setObjectName("MethodSelectorToolbar")

        # v0.1.321 (D300) — the names live in ogr_gui.labels; this table
        # had six of the nine and showed the identifier of the other three.
        from ogr_gui.labels import method_name

        lbl = QLabel(tr("  Method:  "))
        lbl.setStyleSheet("font-weight: bold; padding: 0 6px;")
        tb.addWidget(lbl)

        self.cb_method = QComboBox()
        for mid, result in self.results_by_method.items():
            label = method_name(mid)
            crit = result.critical if result is not None else None
            if crit is not None:
                # v0.1.165 (D96) — this one still said "FoS" when the
                # summary dock two panels away already said "Critical
                # seismic coefficient", so the window contradicted itself
                # for every Ky run since v0.1.127, and would have done the
                # same for an over-design factor.
                _kind, _name = _reported_quantity(result, self.factor_report)
                _shown, _tip = _reported_value(result, crit, self.project,
                                               self.factor_report)
                self.cb_method.addItem(
                    f"{label}  —  {_name} = {_shown}", mid,
                )
            else:
                self.cb_method.addItem(
                    tr('{0}  —  no valid surface').format(label), mid,
                )
        self.cb_method.setMinimumWidth(340)
        self.cb_method.currentIndexChanged.connect(self._on_method_changed)
        tb.addWidget(self.cb_method)
        # v0.1.49 — active algorithm read-out. Which method produced the
        # numbers on screen is the first thing a reader of a report needs
        # to know, and a combo box alone does not read as a statement.
        tb.addSeparator()
        self.lbl_algorithm = QLabel("")
        self.lbl_algorithm.setStyleSheet(
            "QLabel { padding: 0 8px; font-weight: bold; }")
        tb.addWidget(self.lbl_algorithm)

        self.addToolBar(Qt.TopToolBarArea, tb)

    # Methods for which a line of thrust exists at all. The thrust line is
    # the locus of the interslice-force resultants, so it is only defined
    # for methods that RESOLVE those forces. Bishop, Janbu and Ordinary
    # assume them away, and the reference lists them as unavailable for
    # exactly that reason — offering the option there would invite the
    # user to read a curve computed from an assumption.
    _THRUST_METHODS = frozenset({
        "spencer", "gle_morgenstern_price", "lowe_karafiath",
        "corps_engineers_1", "corps_engineers_2",
        "janbu_generalized",                # v0.1.586 (D501)
    })

    def _refresh_algorithm_label(self) -> None:
        lab = getattr(self, "lbl_algorithm", None)
        if lab is None:
            return
        mid = self.active_algorithm()
        fos = self.critical_label_text()
        # v0.1.165 (D96) — this read-out is the SINGLE-method path, so it is
        # the one most runs land on, and it said "FS" over whatever the run
        # reported. Left alone it would now contradict the summary dock in
        # its own window. The separator carries no word of its own any more,
        # so it needs no key: the word arrives already translated.
        _kind, name = _reported_quantity(self.search_result,
                                         self.factor_report)
        lab.setText(tr("Method: %s") % method_name(mid)
                    + ("   |   %s = %s" % (name, fos) if fos else ""))
        act = getattr(self, "_act_thrust", None)
        if act is not None:
            available = mid in self._THRUST_METHODS
            reason = self._why_no_thrust_line(mid)
            gate(act, available, reason)
            act.setToolTip("" if available else reason)
            if not available and act.isChecked():
                act.setChecked(False)
        # v0.1.625 (spec 012, RF-7)
        from ogr_slip2d.lambda_curve import METHODS
        act = getattr(self, "_act_lambda", None)
        if act is not None:
            gate(act, mid in METHODS, tr(
                "Only Spencer and GLE/Morgenstern-Price solve for lambda."))

    def _on_method_changed(self, index: int) -> None:
        """Switch the displayed method's results."""
        mid = self.cb_method.itemData(index)
        if mid is None or mid not in self.results_by_method:
            return
        self._show_method(mid)

    def _show_method(self, mid) -> None:
        """Put the result of method ``mid`` on every part of the window."""
        cb = getattr(self, "cb_method", None)
        if cb is not None and cb.itemData(cb.currentIndex()) != mid:
            cb.blockSignals(True)
            cb.setCurrentIndex(cb.findData(mid))
            cb.blockSignals(False)
        result = self.results_by_method[mid]
        self._current_method_id = mid
        self.search_result = result
        self._follow_run_quantity()
        # The slice shown is of the result that goes. v0.1.597 -- before the
        # canvas is redrawn: it draws the highlight again from the panel, so
        # emptying the panel afterwards left the forces of a slice of the
        # earlier result over the new one
        self.slice_dock.clear_slice()
        self._clear_slice_highlight()
        self._refresh_canvas_with_highlights()
        if getattr(self, "_slices_visible", False):
            self._redraw_slices_for_selected()
        self.summary_dock.show_result(result, self.project,
                                      self.factor_report)
        self.results_dock.show_result(result, self.factor_report)
        # v0.1.49 — the legend range and the algorithm read-out belong to
        # the ACTIVE method: each one has its own critical surface and its
        # own spread of factors, so both must follow the switch.
        self._refresh_legend()
        self._refresh_algorithm_label()
        # v0.1.22 — the thrust line depends on the active method
        if getattr(self, "_thrust_visible", False):
            self._redraw_thrust_line()
        # v0.1.435 (D413) -- the GM entries depend on the method's minima
        self.refresh_statistics_gates()

    # ==================================================================
    # Toolbar
    # ==================================================================
    def _build_toolbar(self) -> None:
        tb = QToolBar(tr("Interpret"), self)
        tb.setMovable(False)
        self.addToolBar(Qt.TopToolBarArea, tb)
        tb.addAction(icon("zoom_all"), tr("Zoom All"), self.canvas.zoom_all)
        tb.addAction(icon("zoom_in"), tr("Zoom In"),
                     lambda: self.canvas.zoom_by(1.25))
        tb.addAction(icon("zoom_out"), tr("Zoom Out"),
                     lambda: self.canvas.zoom_by(1 / 1.25))
        tb.addSeparator()
        tb.addAction(icon("copy"), tr("Copy Image"), self._copy_image)

    # ==================================================================
    # Actions
    # ==================================================================
    def _on_canvas_hover(self, x: float, y: float) -> None:
        """Hover preview: when the cursor is over a cell of the FoS
        heatmap grid, draw the slip surface of the centre with the
        lowest FoS in that cell.

        v0.1.12 — preview as the reference draws it. The grid is the array of slip-
        circle centres used by Grid Search; we find the centre closest
        to (x, y), look up its best evaluated radius among
        ``search_result.evaluations`` and draw a dashed grey arc.
        """
        if not self.search_result or self._geometry_hidden:
            return
        # v0.1.82 — while Add Query is active the hover means something
        # different: it previews the surface a click would keep, anywhere
        # in the model, and reads out its factor of safety, radius and
        # centre. Handled first, and it returns, so the grid-cell preview
        # below does not fight it for the canvas.
        if getattr(self, "_query_pick_mode", False):
            self._hover_for_query(x, y)
            return
        # v0.1.83 — one grid-cell lookup for the whole window. This used
        # to be a second, hand-rolled copy that read the grid from
        # ``project.settings.search`` instead of from the result, so after
        # the user edited the grid without recomputing, a hover resolved
        # against a grid none of the numbers on screen came from. The same
        # copy existed again in the click handler below.
        best = self._best_at_grid_centre(x, y)
        if best is None:
            if self._hover_grid_idx is not None:
                self._hover_grid_idx = None
                self._refresh_canvas_with_highlights()
            return

        sd = best.surface.to_dict()
        # Throttle: only redraw when the hovered centre actually changed.
        cell = (round(sd.get("centre_x", 0.0), 6),
                round(sd.get("centre_y", 0.0), 6))
        if cell == self._hover_grid_idx:
            return
        self._hover_grid_idx = cell

        sd["_hover_fos"] = best.fos
        self._refresh_canvas_with_highlights(hover_id=sd.get("id"),
                                             hover_surface_dict=sd)
        self.statusBar().showMessage(
            (tr('Centre ({0:.2f}, {1:.2f}) — best ODF at this centre = {2:.3f}')
             if self._factored_view() else
             tr('Centre ({0:.2f}, {1:.2f}) — best FoS at this centre = {2:.3f}')).format(cell[0], cell[1], best.fos),
            2000,
        )
        self._refresh_legend()
        self._refresh_algorithm_label()

    def _hover_for_query(self, x: float, y: float) -> None:
        """Preview, while Add Query is active, the surface a click keeps."""
        res = self._surface_at(x, y)
        if res is None:
            self._clear_query_label()
            if self._act_query_invalid.isChecked():
                note = self._invalid_note_at(x, y)
                if note:
                    # You cannot query an invalid surface — there is no
                    # data — but the error is what the user came for.
                    self._show_query_label(x, y, note)
            self._refresh_canvas_with_highlights()
            return
        sd = res.surface.to_dict()
        sd["_hover_fos"] = res.fos
        self._refresh_canvas_with_highlights(hover_id=sd.get("id"),
                                             hover_surface_dict=sd)
        self._show_query_label(x, y, self._query_label_text(res))
        self.statusBar().showMessage(self._query_label_text(res), 2000)

    def _draw_overlays_again(self) -> None:
        """After a rebuild, once, with the result (v0.1.431, D398): the
        thrust line and the slice lines of Show Slices, while their entries
        are on. They vanished with the scene, the entries still checked.
        Not while the geometry is hidden: that view shows the slice alone
        (``_set_geometry_hidden``), and putting it back draws them again."""
        if not getattr(self, "_overlays_lost", False):
            return
        if self._geometry_hidden:
            return
        self._overlays_lost = False
        if getattr(self, "_thrust_visible", False):
            self._redraw_thrust_line()
        if getattr(self, "_slices_visible", False):
            self._redraw_slices_for_selected()

    def _refresh_canvas_with_highlights(self, hover_id=None,
                                        hover_surface_dict=None) -> None:
        """Re-render the canvas from the window's current state.

        v0.1.82 — the ONE place that draws the result. There were six call
        sites passing four different subsets of the state, so every new
        piece of state — the surface filter, the queries — had to be
        threaded through all of them or it would silently apply in some
        views and not others.
        """
        self._result_lost = False
        self.canvas.alone = (self._surface_alone() if self._geometry_hidden
                             else None)
        self.canvas.display_search_result(
            self.search_result,
            selected_id=self._selected_surface_id,
            hover_id=hover_id,
            hover_surface_dict=hover_surface_dict,
            surface_mode=self._surface_mode,
            fos_filter=getattr(self, "_fos_filter", None),
            error_filter=getattr(self, "_error_filter", None),
            invalid_reason_fn=self.invalid_reason,
            # v0.1.624 -- a surface with its factor's label is drawn, too
            query_ids=[q.surface.to_dict().get("id")
                       for q in self._queries()
                       + [lab["result"] for lab in self._labels_shown()
                          if lab["result"] is not None]],
            extra_surface_dicts=(self.reported_minima()
                                 if getattr(self, "_show_minima", False)
                                 else None),
            # v0.1.503 (D442)
            probabilistic_surface_dict=self._critical_probabilistic_dict(),
        )
        # v0.1.86 — the read-outs are re-added here, after the canvas has
        # rebuilt the scene, for the same reason everything else is: this
        # is the ONE place that draws the result, and a label added
        # anywhere else would survive into a view it does not belong to.
        self._draw_persistent_query_labels()
        # v0.1.91 — and the slice overlay, for exactly the same reason.
        # Hiding the geometry rebuilds the scene, and the highlight the
        # user pressed the button to photograph would have been the one
        # thing the rebuild threw away.
        #
        # getattr, because __init__ paints once before the docks exist:
        # this method is called from there, and asking for a dock that is
        # three lines further down raised on every window ever opened.
        dock = getattr(self, "slice_dock", None)
        if dock is not None:
            s, res = dock.current()
            if s is not None:
                self._highlight_slice(s, res)
        # v0.1.431 (D398) — and the thrust line and the slice lines, which a
        # rebuild took
        self._draw_overlays_again()
        self._draw_surface_values()
        self._draw_notes()

    # ------------------------------------------------------------------
    # v0.1.332 (D329b) — what this window draws over the model and does not
    # store: the water layers.
    def _gate_groundwater(self) -> None:
        """The entries that need a computed groundwater field: when the menu
        is built, and when a newer run is loaded, which can be the first one
        with a field (v0.1.597)."""
        reason = tr("Requires a computed groundwater analysis.")
        has_field = self._seepage_field() is not None
        from .contour_fields import nodal_field
        contourable = nodal_field(self.project, "pore_pressure") is not None
        for act, can in ((self._act_gw_vectors, has_field),
                         (self._act_gw_streams, has_field),
                         (self._act_gw_contours, contourable),
                         (self._act_gw_user_data, contourable)):
            gate(act, can, reason)
            act.setToolTip(reason if not can else "")
        for act in (self._act_gw_iter, self._act_gw_conv):
            gate(act, getattr(self.project, "seepage_result", None)
                 is not None, reason)
            act.setToolTip(reason)

    def _seepage_field(self):
        """``(mesh, result)`` of the project's finite-element groundwater
        analysis, or None when it has none to draw."""
        mesh = getattr(self.project, "fem_mesh", None)
        result = getattr(self.project, "seepage_result", None)
        if mesh is None or result is None or not getattr(result, "ok", False):
            return None
        velocity = getattr(result, "velocity", None) or []
        if len(velocity) != len(mesh.elements):
            return None
        return mesh, result

    def _water_overlays(self) -> list:
        """The water layers the Groundwater menu has on, as annotations
        drawn on this canvas only (``annotation_items``)."""
        import math
        from ogr_core.annotations import (Annotation, AnnotationKind,
                                          AnnotationStyle)
        out = []
        field = self._seepage_field()
        if getattr(self, "_act_gw_phreatic", None) is not None \
                and self._act_gw_phreatic.isChecked() and field is not None:
            from ogr_core.fem.seepage import free_surface_points
            mesh, result = field
            surface = free_surface_points(mesh, result)
            if len(surface) >= 2:
                out.append(Annotation(
                    kind=AnnotationKind.POLYLINE, points=list(surface),
                    style=AnnotationStyle(colour="#0b3d91", line_width=2.0,
                                          line_style="dash")))
        if field is not None and getattr(self, "_act_gw_vectors", None) \
                is not None and self._act_gw_vectors.isChecked():
            mesh, result = field
            step = max(1, len(mesh.elements) // 220)
            chosen = mesh.elements[::step]
            v_max = max((math.hypot(*result.velocity[e.id]) for e in chosen),
                        default=0.0)
            spacing = math.sqrt(mesh.total_area() * step
                                / max(len(mesh.elements), 1))
            if v_max > 0.0:
                for e in chosen:
                    vx, vy = result.velocity[e.id]
                    speed = math.hypot(vx, vy)
                    if speed <= 0.0:
                        continue
                    length = 0.8 * spacing * speed / v_max
                    cx, cy = e.centroid(mesh)
                    out.append(Annotation(
                        kind=AnnotationKind.ARROW,
                        points=[(cx, cy), (cx + length * vx / speed,
                                           cy + length * vy / speed)],
                        style=AnnotationStyle(colour="#c0182c")))
        if field is not None and getattr(self, "_act_gw_streams", None) \
                is not None and self._act_gw_streams.isChecked():
            from ogr_core.fem.streamlines import streamlines
            mesh, result = field
            for line in streamlines(mesh, result.velocity, count=12):
                out.append(Annotation(
                    kind=AnnotationKind.POLYLINE, points=line,
                    style=AnnotationStyle(colour="#1f6fbf")))
        return out

    def _refresh_overlays(self) -> None:
        """Redraw the model with this window's water layers over it, and the
        result over both."""
        import dataclasses
        piezo = getattr(self, "_act_gw_piezo", None)
        phreatic = getattr(self, "_act_gw_phreatic", None)
        opts = self.canvas.display_options
        changes = {}
        if piezo is not None:
            changes["show_piezometric"] = piezo.isChecked()
        if phreatic is not None and self._seepage_field() is None:
            # no finite-element field: the phreatic surface is the model's
            # own water table
            changes["show_water_table"] = phreatic.isChecked()
        if changes:
            self.canvas.display_options = dataclasses.replace(opts, **changes)
        self.canvas.overlay_annotations = self._water_overlays()
        self.canvas.refresh_scene()
        self._refresh_canvas_with_highlights()

    def _on_segment_picked(self, x0: float, y0: float,
                           x1: float, y1: float) -> None:
        """Two clicks made in Measure (v0.1.331, D329a): the distance, on
        the status bar. v0.1.624 -- Dimension Length is now the modeller's,
        kept with the project (spec 012, RF-5)."""
        from .canvas.tool_mode import ToolMode
        from .labels import measurement_text
        if self.canvas.tool_mode is ToolMode.MEASURE:
            self.statusBar().showMessage(
                measurement_text(x0, y0, x1, y1), 15000)

    # ------------------------------------------------------------------
    # v0.1.624 (spec 012, RF-5) -- annotating the figure. The tools are the
    # modeller's, and what they draw is written by the main window's own
    # methods: one layer, one history, and this window still writes nothing.
    def follow_history(self) -> None:
        """Undo and Redo are the modeller's own: they leave this window's
        menu, and their keys with them, once the modeller has another model
        (the main window calls this as it changes it). Left in, they undid
        the steps of a model that is not the one shown."""
        if getattr(self.parent(), "project", None) is not self.project:
            for act in self._history_actions:
                self._m_edit.removeAction(act)
            self._history_actions = []

    def retheme(self) -> None:
        """What this window draws in the colours of the theme (the main
        window calls it as its own is redrawn)."""
        self.canvas.retheme()
        self._draw_surface_values()
        self.legend.update()

    def _modeller(self):
        """The main window, while its model is the one shown here; or None,
        saying so. File > New leaves this window on the earlier project, and
        an annotation drawn here would have landed in the new one."""
        main = self.parent()
        if (hasattr(main, "_on_annotation_drawn")
                and getattr(main, "project", None) is self.project):
            return main
        self.statusBar().showMessage(tr(
            "The main window no longer has this model open: the annotations "
            "are kept with the model, and cannot be changed from here."),
            8000)
        return None

    def _annotate(self, mode) -> None:
        if self._modeller() is not None:
            self._leave_query_modes()
            self.canvas.set_tool_mode(mode)

    def _on_annotation_drawn(self, kind, points) -> None:
        main = self._modeller()
        if main is not None:
            main._on_annotation_drawn(kind, points, window=self)

    def _add_image(self) -> None:
        main = self._modeller()
        if main is not None:
            main._add_image(window=self)

    def _manage_annotations(self) -> None:
        main = self._modeller()
        if main is not None:
            main._manage_annotations(window=self)

    def _show_annotations(self) -> None:
        main = self._modeller()
        if main is not None:
            main._set_annotations_visible(True, window=self)

    def _hide_annotations(self) -> None:
        main = self._modeller()
        if main is not None:
            main._set_annotations_visible(False, window=self)

    def _delete_annotations(self) -> None:
        main = self._modeller()
        if main is not None:
            main._delete_all_annotations(window=self)

    # -- the note boxes, which read the results and stay in this window --
    def methods_table_rows(self) -> list:
        """``(method id, name, value)`` of every method computed: the value
        the method selector shows, or that it has no valid surface."""
        rows = []
        for mid, result in self.results_by_method.items():
            crit = result.critical if result is not None else None
            value = (_reported_value(result, crit, self.project,
                                     self.factor_report)[0]
                     if crit is not None else tr("no valid surface"))
            rows.append((mid,
                         method_name(getattr(result, "method_id", "") or mid),
                         value))
        return rows

    def _toggle_methods_table(self, on: bool) -> None:
        """In the corner of the view as it is now, whence it is dragged;
        off and on again brings back one left out of sight."""
        if on:
            box = self._methods_box(0.0, 0.0)
            size = box.rect()
            at = self.canvas.mapToScene(
                int(size.width() / 2.0) + 12, int(size.height() / 2.0) + 12)
            self._methods_table_at = (at.x(), at.y())
            self.statusBar().showMessage(tr(
                "Drag the table to place it. It is drawn in Interpret only: "
                "not saved in the model."), 8000)
        else:
            self._methods_table_at = None
        self._draw_notes()

    def _methods_box(self, x: float, y: float):
        from . import figure_notes as N
        rows = self.methods_table_rows()
        any_result = next((r for r in self.results_by_method.values()
                           if r is not None and r.critical is not None),
                          self.search_result)
        title = _reported_quantity(any_result, self.factor_report)[1]
        return N.note_box(N.table_html(
            title, rows,
            current=self._current_method_id if len(rows) > 1 else None),
            x, y, N.TABLE)

    def _add_factor_label(self) -> None:
        """Tools > Factor Label on Surface: on the one the Query options act
        on. On the critical surface it follows the method shown, which has
        its own; on any other it is of that surface, and of its method."""
        from .figure_notes import surface_point
        res = self._target_of_the_method()
        point = surface_point(res) if res is not None else None
        if point is None:
            self.statusBar().showMessage(tr("No results to query."), 4000)
            return
        critical = res is self.search_result.critical
        for label in self._labels_shown():
            if self._label_result(label) is res:
                self.statusBar().showMessage(
                    tr("This surface already has its label: drag it."), 5000)
                return
        gap = 60.0 * self._metres_per_pixel()
        self._factor_labels.append({
            "method": self._current_method_id,
            "result": None if critical else res,
            "at": (point[0] + gap, point[1] - gap)})
        self._gate_factor_labels()
        self._refresh_canvas_with_highlights()
        self.statusBar().showMessage(tr(
            "Drag the label to place it. It is drawn in Interpret only: not "
            "saved in the model."), 8000)

    def _label_result(self, label):
        """The surface a label is of, among the results shown."""
        if label["result"] is not None:
            return label["result"]
        return self.search_result.critical if self.search_result else None

    def _labels_shown(self) -> list:
        """The labels of the method on screen: the critical surface's, and
        those of its own surfaces."""
        return [lab for lab in self._factor_labels if self._is_shown(lab)]

    def _is_shown(self, label) -> bool:
        return (label["result"] is None
                or label["method"] == self._current_method_id)

    def _remove_factor_labels(self) -> None:
        self._factor_labels = []
        self._gate_factor_labels()
        self._refresh_canvas_with_highlights()

    def _gate_factor_labels(self) -> None:
        gate(self._act_remove_factor_labels, self._factor_labels,
             tr("No surface has a factor label."))

    def _draw_notes(self) -> None:
        """The table and the labels, again; not while the geometry is
        hidden, a view of the slice alone."""
        from html import escape

        from . import figure_notes as N
        scene = self.canvas.scene()
        for item in list(scene.items()):
            if (getattr(item, "_is_note_box", False)
                    or getattr(item, "_note_line", None) is not None):
                scene.removeItem(item)
        if self._geometry_hidden:
            return
        if self._methods_table_at is not None:
            scene.addItem(self._methods_box(*self._methods_table_at))
        for key, label in enumerate(self._factor_labels):
            res = self._label_result(label) if self._is_shown(label) else None
            point = N.surface_point(res) if res is not None else None
            if point is None:
                continue
            text, _tip = _reported_value(self.search_result, res,
                                         self.project, self.factor_report)
            name = _reported_quantity(self.search_result,
                                      self.factor_report)[1]
            html = "<b>%s = %s</b><br>%s" % (
                escape(name), escape(text or "—"),
                escape(method_name(self.active_algorithm())))
            scene.addItem(N.note_line(*point, *label["at"], key))
            scene.addItem(N.note_box(html, *label["at"], key))

    def _on_note_dragged(self, key, x: float, y: float) -> None:
        from .figure_notes import TABLE
        if key == TABLE:
            self._methods_table_at = (x, y)
            return
        self._factor_labels[key]["at"] = (x, y)
        for item in self.canvas.scene().items():
            if getattr(item, "_note_line", None) == key:
                line = item.line()
                item.setLine(line.x1(), line.y1(), x, y)

    def _on_canvas_click_default(self, x: float, y: float) -> None:
        """Default click handler in Interpret mode.

        v0.1.12 — when Query Slice Data mode is NOT active, a click on
        the canvas selects the best surface of the grid cell containing
        the click, as the reference does. The selected surface is highlighted in
        purple in the canvas and the slice dock updates.
        """
        if not self.search_result:
            return
        # v0.1.82 — a click during Add Query commits the previewed
        # surface as a Query and leaves the mode, as the reference does.
        if getattr(self, "_query_pick_mode", False):
            res = self._surface_at(x, y)
            if res is not None:
                self._commit_query(res)
            return
        # v0.1.83 — the same lookup the hover uses, derived from the
        # result rather than from the search settings (see the note in
        # ``_centre_tolerance``). This was the second copy of it.
        best = self._best_at_grid_centre(x, y)
        if best is None:
            return

        sd = best.surface.to_dict()
        cx = sd.get("centre_x", 0.0)
        cy = sd.get("centre_y", 0.0)
        self._selected_surface_id = sd.get("id")
        self._selected_result = best
        self._refresh_canvas_with_highlights()
        if best.slices:
            self._show_slice(best.slices[0], best)
        if self._slices_visible:
            self._redraw_slices_for_selected()
        self.statusBar().showMessage(
            (tr('Selected surface at ({0:.2f}, {1:.2f}) — ODF = {2:.3f}')
             if self._factored_view() else
             tr('Selected surface at ({0:.2f}, {1:.2f}) — FoS = {2:.3f}')).format(cx, cy, best.fos),
            3000,
        )

    def _on_surface_picked(self, row: int) -> None:
        """User clicked a row in the Surfaces dock.

        v0.1.12 — instead of replacing the search result with a wrapper
        that hid all other surfaces, we now keep the full result on the
        canvas and pass the selected surface id to display_search_result
        so it gets highlighted in PURPLE while everything else stays
        visible (heatmap, top-N surfaces, critical-red surface).
        """
        if self.search_result is None:
            return
        top = self.search_result.top_n(100)
        if not (0 <= row < len(top)):
            return
        res = top[row]
        sd = res.surface.to_dict()
        self._selected_surface_id = sd.get("id")
        self._selected_result = res

        # Re-render with selection highlight (full result still visible)
        self._refresh_canvas_with_highlights()

        # Show first slice in the slice-data dock
        if res.slices and len(res.slices) > 0:
            self._show_slice(res.slices[0], res)

        # If Show Slices is active, redraw slices for the picked surface
        if getattr(self, "_slices_visible", False):
            self._redraw_slices_for_selected()

    def _copy_image(self) -> None:
        from PySide6.QtWidgets import QApplication
        pix = self.canvas.grab()
        QApplication.clipboard().setPixmap(pix)
        self.statusBar().showMessage(tr("Canvas image copied to clipboard."), 2000)


    # ==================================================================
    # Phase I3 — the remaining menu entries
    # ==================================================================
    def refresh_statistics_gates(self) -> None:
        """Each Statistics entry enabled when the result it draws is there,
        and grey with its reason otherwise (v0.1.435, D413).

        The sensitivity charts need a sensitivity run, the convergence, the
        export and the critical probabilistic surface a probabilistic one,
        and the GM surfaces a probabilistic run or a search that reports
        several minima. All five were gated on «either run», so each
        answered the other with a message box, and the gates were computed
        once, when the menus were built: the main window calls this when the
        statistics change (``_update_statistics_actions``)."""
        if getattr(self, "_act_sens_plot", None) is None:
            return                              # the menus are not built
        prob, sens = self._stat_results()
        # what is missing, by the project's statistics settings: Compute
        # Statistics runs only the analyses switched on there, so with one
        # of them off the reason that sent the user to it pointed at an
        # action that could not help (review of 0.1.435)
        st = getattr(getattr(self.project, "settings", None), "statistics",
                     None)
        if getattr(st, "sensitivity_analysis", True):
            sens_reason = tr("Requires a sensitivity analysis: run "
                             "Statistics → Compute Statistics in the "
                             "modeller.")
        else:
            sens_reason = tr("Requires a sensitivity analysis: switch it on "
                             "in Project Settings > Statistics and run "
                             "Statistics → Compute Statistics in the "
                             "modeller.")
        if getattr(st, "probabilistic_analysis", True):
            prob_reason = tr("Requires a probabilistic analysis: run "
                             "Statistics → Compute Statistics in the "
                             "modeller.")
        else:
            prob_reason = tr("Requires a probabilistic analysis: switch it "
                             "on in Project Settings > Statistics and run "
                             "Statistics → Compute Statistics in the "
                             "modeller.")
        for act, have, reason in (
                (self._act_sens_plot, sens is not None, sens_reason),
                (self._act_sens_tornado, sens is not None, sens_reason),
                (self._act_conv_plot, prob is not None, prob_reason),
                (self._act_export_stats, prob is not None, prob_reason),
                (self._act_crit_prob, prob is not None, prob_reason)):
            gate(act, have, reason)
            act.setToolTip(reason)
        has_minima = bool(getattr(self.search_result, "minima", None))
        gm_reason = tr("Requires a probabilistic analysis, or a search that "
                       "reports several minima (a multimodal search or an "
                       "Overall Slope run).")
        for act in (self._act_show_gm, self._act_pick_gm):
            gate(act, prob is not None or has_minima, gm_reason)
        # a checked entry that goes grey is unchecked, as the line of thrust
        # (_on_method_changed): Show GM stayed ticked over the minima of a
        # result that was gone, and the only entry that clears them was grey
        for act in (self._act_show_gm, self._act_crit_prob):
            if not act.isEnabled() and act.isChecked():
                act.setChecked(False)
        self._compare_statistics_overlay()

    def _compare_statistics_overlay(self, model_now=None) -> None:
        """While the critical probabilistic surface, or the minima of the
        statistics, are drawn: whether they are of an earlier model, said
        beside the status bar (v0.1.609). In its message alone it lasted
        seconds, and an edit made after ticking the entry said nothing."""
        label = getattr(self, "_statistics_overlay_label", None)
        run = getattr(self.parent(), "_statistics_model_hash", None)
        if not (getattr(self, "_show_crit_prob", False)
                or (getattr(self, "_show_minima", False)
                    and not getattr(self.search_result, "minima", None)
                    and self.reported_minima())):
            run = None
        if label is None:
            if run is None:
                return
            from .widgets.stale_label import StaleStatisticsLabel
            label = self._statistics_overlay_label = StaleStatisticsLabel()
            label.setWordWrap(False)
            self.statusBar().addPermanentWidget(label)
            label.setVisible(False)
        label.fingerprint = run
        if run is not None and model_now is None:
            model_now = _fingerprint_of(self.project)
        label.compare(model_now)

    def _stat_results(self):
        parent = self.parent()
        # v0.1.609 -- the statistics of ANOTHER project are not of this one:
        # an Interpret left open over a New or an Open showed the new
        # project's over its own surfaces (as ``latest_run_of``)
        if getattr(parent, "project", self.project) is not self.project:
            return None, None
        return (getattr(parent, "_prob_result", None),
                getattr(parent, "_sens_result", None))

    def results_are_current(self, model_now=None) -> bool:
        """Whether the model is still the one these results were computed on
        (v0.1.440, D419): the fingerprint of D304, compared now.
        ``model_now`` is the model's hash when the caller already has it
        (the main window computes it once for its panel and every open
        Interpret). A window with no fingerprint cannot tell, and says
        yes; so does one whose model cannot be read now: "an earlier
        model" is said of a model that was compared, not of one that could
        not be."""
        if self._model_fingerprint is None:
            return True
        if model_now is None:
            model_now = _fingerprint_of(self.project)
        if model_now is None:
            return True
        return model_now == self._model_fingerprint

    def refresh_stale(self, model_now=None) -> None:
        """Show, or take away, the notice that the results are of an
        earlier model, and gate what computes anew against the project
        (v0.1.440, D419): the main window calls it once the edits pause,
        as it marks its own results panel; undoing the edit takes both
        away. The other entries read the run and stay as they are.

        v0.1.594 (D505) — the notice asked for a Compute just after one: a
        window keeps the run it was opened on (D419), and said «compute
        again» of a model that had been. With a newer run in the main window
        it says so and offers it; it is never loaded by itself, because a
        window left on an earlier run is how two runs are compared."""
        stale = not self.results_are_current(model_now)
        run = self._newer_run()
        newer = run is not None
        # v0.1.597 -- a newer result of the SAME model too (Optimize Surfaces
        # replaces it without an edit); not one of a model since undone,
        # when the run shown here is the model's
        same_model = newer and run[2] == self._model_fingerprint
        self.summary_dock.set_stale(stale or same_model, newer)
        # The sentence of D304 as the reason, on the status bar while the
        # entry is disabled (``disabled_reasons.gate``, D324)
        gate(self._act_back_analysis, not stale, _stale_text(newer))
        gate(self._act_load_latest, newer,
             tr("There is no more recent result to load."))
        # v0.1.608 (D517) -- and the statistics charts open, each against
        # the model of its run
        self._compare_statistics_charts(model_now)

    def _compare_statistics_charts(self, model_now=None) -> None:
        import shiboken6
        self._compare_statistics_overlay(model_now)
        charts = (list(getattr(self, "_chart_windows", None) or [])
                  + [getattr(self, "_pick_minima_dialog", None)])
        labels = [chart.stale_label for chart in charts
                  if chart is not None and shiboken6.isValid(chart)
                  and not chart.isHidden()
                  and getattr(chart, "stale_label", None) is not None]
        if not labels:
            return
        if model_now is None:
            model_now = _fingerprint_of(self.project)
        for label in labels:
            label.compare(model_now)

    def _statistics_chart(self, chart):
        """``chart``, drawn from the statistics, with the notice that they
        are of an earlier model above it (v0.1.608, D517)."""
        if chart is None or chart.layout() is None:
            return chart
        from .widgets.stale_label import StaleStatisticsLabel
        chart.stale_label = StaleStatisticsLabel(
            getattr(self.parent(), "_statistics_model_hash", None))
        chart.layout().insertWidget(0, chart.stale_label)
        chart.stale_label.compare(_fingerprint_of(self.project))
        return chart

    def _statistics_said(self, text: str) -> str:
        """``text`` of the status bar, about the statistics, after the
        notice when they are of an earlier model (v0.1.608, D517): before
        it, because the bar cuts the end of what does not fit."""
        run = getattr(self.parent(), "_statistics_model_hash", None)
        now = None if run is None else _fingerprint_of(self.project)
        if now is None or now == run:
            return text
        from .widgets.stale_label import stale_statistics_text
        return stale_statistics_text() + " " + text

    def _newer_run(self):
        """``(results, factor_report, fingerprint)`` of the main window's
        last run of this window's project, or None when it is the one shown
        here (v0.1.594, D505). Asked of the parent each time, as the
        statistics are (``_stat_results``): a run kept here could itself
        have been replaced."""
        ask = getattr(self.parent(), "latest_run_of", None)
        run = ask(self.project) if ask is not None else None
        if run is None:
            return None
        mine = self.results_by_method
        same = (run[0].keys() == mine.keys()
                and all(run[0][k] is mine[k] for k in mine))
        return None if same else run

    def load_latest_run(self) -> None:
        """Show the main window's last run in this window (v0.1.594, D505).

        The view stays: zoom, layers, filters, contour options, and the
        method when the new run has it. What was of a SURFACE of the
        earlier run goes: the selection, the queries, the slice panel, and
        the charts, which would pass for charts of the run now shown."""
        run = self._newer_run()
        if run is None:
            return
        results, report, fingerprint = run
        self._leave_query_modes()
        for chart in (list(getattr(self, "_chart_windows", None) or [])
                      + [getattr(self, "_pick_minima_dialog", None)]):
            try:
                if chart is not None:
                    chart.close()
            except RuntimeError:            # closed, its C++ side gone
                pass
        self._pick_minima_dialog = None
        self._query_points = []
        self._selected_result = None
        self._selected_surface_id = None
        self._query_slice_target = None
        self._hover_grid_idx = None
        self._centre_tol_cache = None
        # v0.1.624 -- the label of the critical surface follows the new run
        self._factor_labels = [lab for lab in self._factor_labels
                               if lab["result"] is None]
        self._gate_factor_labels()

        self.results_by_method = dict(results)
        self.factor_report = report
        self._model_fingerprint = fingerprint
        self._run_search_method = self._search_method_of_run()
        mid = getattr(self, "_current_method_id", None)
        if mid not in self.results_by_method:
            mid = next(iter(self.results_by_method))
        self._rebuild_method_selector()
        self._gate_by_method()
        self._show_method(mid)
        # the water layers are of the field the project has now
        self._gate_groundwater()
        self._refresh_overlays()
        # what the model has now may not be what it had when the menus were
        # built; each entry's tooltip is its reason
        supports = getattr(self.project, "supports", [])
        for act, have in (
                (self._act_sf_time,
                 getattr(self.project, "transient_results", None)),
                (self._act_support_force, supports),
                (self._act_support_diagram, supports)):
            gate(act, have, act.toolTip())
        self.refresh_stale()
        self.statusBar().showMessage(tr("Latest results loaded."), 5000)

    def _rebuild_method_selector(self) -> None:
        """The method toolbar for the run now shown: other methods, other
        values, or one method and no selector."""
        old = self.findChild(QToolBar, "MethodSelectorToolbar")
        if old is not None:
            self.removeToolBar(old)
            old.setObjectName("")
            old.deleteLater()
        self.cb_method = None
        self._build_method_selector()

    def _factored_view(self) -> bool:
        """Whether the deterministic run on screen was factored by a design
        standard, so each surface's ``.fos`` is an over-design factor
        (v0.1.435, D413): asked of the window's own report, as the summary
        and the Surfaces table ask it (``reported_quantity``). Its charts
        named the factor of safety under a standard."""
        return bool(getattr(getattr(self, "factor_report", None), "applied",
                            False))

    def _stat_factored(self) -> bool:
        """Whether the statistics shown were factored by a design standard.

        v0.1.236 (D93) — asked of the report of the STATISTICS run, which
        the main window keeps beside its results, and not of
        ``self.factor_report``: that one belongs to the deterministic run
        this window was opened on, and the two need not share a standard.
        """
        report = getattr(self.parent(), "last_statistics_factor_report",
                         None)
        return bool(getattr(report, "applied", False))

    def _plot_xy(self, title, series, xlabel, ylabel, marker="o",
                 yscale="linear"):
        """A one-off XY chart window.

        Centralised because eight of the new entries are 'plot these
        numbers': repeating the matplotlib boilerplate eight times is how
        eight subtly different charts appear. ``yscale`` is matplotlib's
        (v0.1.269: the convergence chart spans ten decades, and plotting
        log10 of the values instead would turn a zero change into -inf).
        v0.1.308 (D311): the chart itself is ``ogr_ui.xy_chart``, which
        *Interpret Groundwater* uses too.
        """
        from ogr_ui.xy_chart import show_xy_chart
        dlg = show_xy_chart(self, title, series, xlabel, ylabel,
                            marker=marker, yscale=yscale)
        if dlg is None:
            self._info(tr("matplotlib is not installed."))
        return dlg

    # ---- Data --------------------------------------------------------
    def _graph_sf_with_time(self) -> None:
        """Factor of safety against time, from the transient stages.
        v0.1.308 (D311): the series is ``fos_history``, the same one
        *Interpret Groundwater* plots."""
        from ogr_slip2d.transient_stability import fos_history
        series = fos_history(
            getattr(self.project, "transient_results", None) or [],
            getattr(self.project, "transient_initial_result", None))
        if not series:
            self._info(tr(
                "No stage has a computed factor of safety. Tick "
                "'Calculate SF' on the stages you need and recompute."))
            return
        # v0.1.369 (D343) — each series by its method's name in the legend;
        # ``fos_history`` keeps the identifier, which the API reads
        series = [(method_name(mid), times, factors)
                  for mid, times, factors in series]
        self._plot_xy(tr("Factor of safety vs time"), series,
                      tr("Time"), tr("Factor of safety"))

    # v0.1.625 (spec 012, RF-7 and RF-8)
    def _gate_by_method(self) -> None:
        gate(self._act_by_method, len(self.results_by_method) > 1,
             tr("Only one method was computed: there is nothing to compare."))

    def _chart_by_method(self):
        """The critical value of each method of the run, on one axis."""
        from ogr_ui.xy_chart import show_value_chart
        rows = []
        for (_mid, name, text), result in zip(
                self.methods_table_rows(), self.results_by_method.values()):
            crit = result.critical if result is not None else None
            rows.append((name, None if crit is None else
                         self._number_reported(result, crit), text))
        name = _reported_quantity(self.search_result, self.factor_report)[1]
        if self._run_quantity() == "newmark":
            from ogr_gui.reported_quantity import centre_scale_title
            name = centre_scale_title(self.project, "newmark")
        return self._said_chart(show_value_chart(
            self, tr("Critical result of each method"), rows, name))

    def _number_reported(self, result, item):
        """The number of ``item`` in what the run reports, in the project's
        unit (``_reported_value`` gives its text)."""
        kind = self._run_quantity()
        if kind == "fos":
            return item.fos
        from ogr_gui.reported_quantity import centre_value
        return centre_value(self.project, result, item, kind)

    def _said_chart(self, dlg):
        if dlg is None:
            self._info(tr("matplotlib is not installed."))
        return dlg

    def _lambda_chart(self):
        """The factor by moments and the factor by forces of the surface the
        Query options act on, against λ, with the crossing the method
        answered with (``ogr_slip2d.lambda_curve``)."""
        from ogr_slip2d import lambda_curve as L
        target = self._target_of_the_method()
        if target is None:
            self.statusBar().showMessage(tr("No results to query."), 4000)
            return None
        # solved again on the model, so it has to be the run's (D419)
        if not self.results_are_current():
            self.statusBar().showMessage(
                _stale_text(self._newer_run() is not None), 8000)
            return None
        curve = L.lambda_curve(self.project, target)
        if isinstance(curve, str):
            self.statusBar().showMessage(
                tr("This surface has no solution to plot against lambda.")
                if curve != L.NOT_REPRODUCED else
                tr("Solving this surface again does not give the factor the "
                   "run published: there is no curve to trust."), 8000)
            return None
        gap = float("nan")

        def branch(values):
            return [gap if v is None else v for v in values]
        from ogr_ui.xy_chart import show_xy_chart
        name = (tr("Over-design factor") if self._factored_view()
                else tr("Factor of safety"))
        return self._said_chart(show_xy_chart(
            self, tr("{0} against lambda: {1}").format(
                name, method_name(curve.method_id)),
            [(tr("Moment equilibrium"), curve.lambdas, branch(curve.moment)),
             (tr("Force equilibrium"), curve.lambdas, branch(curve.force))],
            "λ", name, marker="",
            mark=(curve.lambda_star, curve.fos,
                  (tr("λ = %.4f, factor = %.4f") if curve.crosses else
                   tr("They do not cross: nearest at λ = %.4f, factor = "
                      "%.4f")) % (curve.lambda_star, curve.fos))))

    def _support_force_analysis(self) -> None:
        """Force carried by each support on the critical surface."""
        res = self.search_result
        crit = res.critical if res else None
        if crit is None:
            self._info(tr("No critical surface."))
            return
        rows = []
        from ogr_core.support import resolve_support_type
        for i, sup in enumerate(getattr(self.project, "supports", []), 1):
            # v0.1.149 — resolved like the analysis; ``sup.support_type``
            # never existed, so every row read "capacity not defined".
            stype = (getattr(sup, "support_type", None)
                     or resolve_support_type(self.project, sup) or sup)
            # v0.1.433 (D411) -- a default name in the interface's language
            from ogr_gui.labels import support_name
            label = (support_name(sup, stype)
                     or tr('support {0}').format(i))
            cap = None
            for attr in ("anchor_capacity", "tensile_capacity",
                         "plate_capacity"):
                cap = getattr(stype, attr, None)
                if cap:
                    break
            rows.append(f"{i}. {label}: "
                        + (tr("capacity %.2f kN") % cap if cap
                           else tr("capacity not defined")))
        self._info((tr("Supports on the critical surface (ODF = %.4f):")
                    if self._factored_view() else
                    tr("Supports on the critical surface (FS = %.4f):"))
                   % crit.fos + "\n\n" + "\n".join(rows))

    def _support_force_diagram(self, *_args, support_index=None) -> None:
        """Capacity of one support along its length, mode by mode.

        NON-modal, like every other informative chart here: the diagram is
        meant to be read beside the model, not instead of it.

        v0.1.513 (D456) -- ``support_index``, the support whose context menu
        asked for it, comes chosen; keyword-only, because the menu action's
        ``triggered`` hands its ``checked`` flag positionally.
        """
        if not getattr(self.project, "supports", None):
            self._info(tr("Requires at least one support in the model."))
            return
        from ogr_gui.dialogs.support_force_diagram import (
            SupportForceDiagramWindow,
        )
        res = self.search_result
        crit = res.critical if res else None
        from ogr_ui.xy_chart import keep_chart
        return keep_chart(self, SupportForceDiagramWindow(
            self.project, crit, self, support_index=support_index))

    def _back_analysis_report(self) -> None:
        """Support force required to reach a target factor of safety."""
        from PySide6.QtWidgets import QInputDialog

        from ogr_slip2d.back_analysis import required_force_of_result
        res = self.search_result
        crit = res.critical if res else None
        if crit is None or not getattr(crit, "slices", None):
            self._info(tr("No critical surface with slice data."))
            return
        # v0.1.440 (D419) — before asking anything: the force is found on
        # the run's slices WITH the model's supports, and the result does
        # not carry the supports it was computed with. So the model has to
        # be the run's, and it is asked now, not read off the notice (the
        # main window refreshes that once the edits pause). With the model
        # changed this priced the run's slices against the supports and the
        # earthquake of now: 36.42 kN/m for 145.99 after adding a nail.
        if not self.results_are_current():
            self._info(_stale_text(self._newer_run() is not None))
            return
        # v0.1.201 — prefilled from the project's back-analysis settings
        # (1.3 and 0.0 were typed in here).
        cfg = self.project.settings.back_analysis
        # v0.1.220 (D210) -- the model's own supports enter the sums, as the
        # method applied them, so the project goes too: the FACTORED copy,
        # which is the one the analysis ran on (the original when no design
        # standard is on). v0.1.435 (D413) -- with a standard the target is
        # an over-design factor, and the prompt and the report say so (the
        # owner's decision). Named by the RUN's report, as every other text
        # of this window (``_factored_view``): the force is read off the
        # run's slices, so the project's standard of now does not say what
        # the target is (review of 0.1.435)
        from ogr_core.project import prepare_analysis_project
        odf = self._factored_view()
        target, ok = ask_number(
            self, tr("Back Analysis"),
            tr("Target over-design factor:") if odf
            else tr("Target factor of safety:"),
            float(cfg.target_fos), 0.01, 100.0, 3)
        if not ok:
            return
        elevation, ok = ask_number(
            self, tr("Back Analysis"), tr("Elevation of the force:"),
            float(cfg.elevation), -1e6, 1e6, 3)
        if not ok:
            return
        # v0.1.440 (D419) — and asked again, with the answers in hand: the
        # two inputs are modal, an agent's edit is delivered through the
        # event loop they keep running, and this window opens no undo step
        # that would make the agent wait (review of 0.1.440). The model the
        # run was computed on is rebuilt only now, from a model known to be
        # the run's.
        if not self.results_are_current():
            self._info(_stale_text(self._newer_run() is not None))
            return
        factored, _report = prepare_analysis_project(self.project)
        # v0.1.440 (D419) — the coefficients the method APPLIED, read off
        # the result with its slices (``required_force_of_result``), and the
        # result's own method. This read the project's earthquake of now,
        # without the seismic factor of the standard the run had applied:
        # 258.49 kN/m for the run's 314.73 with nothing changed (factor 1.5).
        mid = getattr(crit, "method_id", None) or self._current_method_id
        r = required_force_of_result(crit, target, elevation,
                                     project=factored, method_id=mid)
        if r is None:
            # v0.1.428 (D396) -- Bishop with a critical surface that is not a
            # circle (a polyline, the user's or the search's, or a surface a
            # weak layer clipped) was told "only available for Bishop": the
            # reason the run's back analysis gives for the same surface
            from ogr_slip2d import run_messages as RM
            from ogr_slip2d.surface import SlipCircle

            from .core_messages import note_text
            if (mid == "bishop_simplified"
                    and not isinstance(crit.surface, SlipCircle)):
                self._info(note_text(RM.run_note(
                    RM.BACK_NOT_CIRCULAR_LEFT_OUT, n=1)))
                return
            self._info(tr(
                "Back analysis is only available for Bishop, Janbu and "
                "Janbu Corrected, and the force must have a moment arm."))
            return
        # v0.1.441 (D418) -- the two surfaces a back analysis does not
        # analyse, by the rule the run uses (the owner's decision): one
        # already at the target printed "active: 0.00, passive: 0.00", and
        # one the force does not touch printed a force.
        # v0.1.516 (D467) -- and, with Bishop, the force above the centre
        for key in ("above_target", "untouched", "above_centre"):
            if r.notes.get(key):
                from .core_messages import note_text
                self._info(note_text(r.notes[key]))
                return
        # v0.1.215 (D204) -- a curved envelope whose point did not settle:
        # no force at all, and it says why instead of printing "nan".
        if r.notes.get("envelope_not_settled"):
            self._info(tr(
                "The strength envelope depends on the normal stress, and on "
                "at least one slice the stress it is read at did not settle "
                "on the stress the method resolves at the target over-design "
                "factor. No support force is reported for this surface.")
                if odf else tr(
                "The strength envelope depends on the normal stress, and on "
                "at least one slice the stress it is read at did not settle "
                "on the stress the method resolves at the target factor of "
                "safety. No support force is reported for this surface."))
            return
        # v0.1.443 (D401) -- which surface was priced, on a line of its
        # own (the owner's decision): the run's critical one, by its method.
        # The back analysis of the modeller prices the surface that needs
        # the MOST force, which can be another (145.99 kN/m here for the
        # run's 166.33, with a circle of the user that is not critical), and
        # the message did not say which one this was.
        from ogr_slip2d.search import is_user_surface_of
        priced = (tr("Back-analysed on the critical surface of the run "
                     "({0}), defined by the user.")
                  if is_user_surface_of(res, crit) else
                  tr("Back-analysed on the critical surface of the run "
                     "({0}).")).format(method_name(mid))
        # v0.1.616 (D527) -- in the project's units and saying which, as
        # the back analysis of the main window: they were bare SI numbers
        from .labels import force_per_length
        force, unit = force_per_length(self.project)
        self._info(
            (tr("Required support force for ODF = %g") if odf
             else tr("Required support force for FS = %g")) % target
            + "\n" + priced
            + "\n\n"
            + tr("active: %.2f %s") % (force(r.active_force), unit) + "\n"
            + tr("passive: %.2f %s") % (force(r.passive_force), unit)
            + "\n\n"
            + tr("The passive value is the larger and therefore the "
                 "conservative one for design."))

    def _gate_supplemental_contours(self) -> None:
        """*Supplemental Contours* is the mode *Filled (with lines)* of the
        contour options: offered for the same fields, and ticked while that
        is the mode drawn, whichever of the two chose it (v0.1.649, D572)."""
        act = getattr(self, "_act_supp_contours", None)
        if act is None:
            return          # the legend is refreshed before the menus exist
        from ogr_ui.contours import ContourMode
        from .contour_fields import NO_ISO_LINES, has_iso_lines
        lines = has_iso_lines(self.contours.field)
        gate(act, lines, tr(NO_ISO_LINES))
        was = act.blockSignals(True)
        act.setChecked(lines
                       and self.contours.mode == ContourMode.FILLED_LINES)
        act.blockSignals(was)

    def _toggle_supplemental_contours(self, on: bool) -> None:
        from ogr_ui.contours import ContourMode
        self.contours.mode = (ContourMode.FILLED_LINES if on
                              else ContourMode.FILLED)
        self._draw_contours()

    # ==================================================================
    # Query — v0.1.82
    #
    # A Query is a SLIP SURFACE the user has picked out for detailed
    # inspection, which is what the reference means by the word and what
    # every other option in the Query menu (Show Slices, Query Slice Data,
    # Graph Query, Line of Thrust) actually needs.
    #
    # Until v0.1.81 a "query" here was a typed (x, y) pair: the user was
    # asked for coordinates in a modal box, and the pair could not be
    # shown on the canvas, sliced, or graphed against anything. The
    # surface it was meant to designate was never identified.
    # ==================================================================
    def _queries(self) -> list:
        """The picked surfaces, in the order they were picked."""
        if not hasattr(self, "_query_points"):
            self._query_points = []
        return self._query_points

    def _query_label_text(self, res) -> str:
        """The read-out the reference shows while picking.

        Format matched deliberately, spacing included: it is what the
        user is comparing against on screen when they check one program's
        answer with the other.
        """
        sd = res.surface.to_dict()
        # v0.1.111 — a COMPOSITE reads out like the circle it came from,
        # because that is what identifies it: the reference reports centre
        # and radius for a composite surface exactly as for a circular one,
        # and the reader comparing two programs is comparing those numbers.
        if sd.get("type") in ("circle", "composite"):
            return (f"FS ={res.fos:.3f} r ={sd['radius']:.3f} "
                    f"c=({sd['centre_x']:.3f},{sd['centre_y']:.3f})")
        return f"FS ={res.fos:.3f}"

    def _surface_at(self, x: float, y: float):
        """The surface a click at (x, y) means, or None.

        Two ways of pointing, both documented: over the slip-centre grid
        the nearest CENTRE decides (and the answer is the minimum surface
        at that centre); anywhere else the nearest SURFACE does.
        """
        res = self.search_result
        if res is None:
            return None
        best = self._best_at_grid_centre(x, y)
        if best is not None:
            return best
        # v0.1.252 (D252) — measured to the surface the engine PRICED (the
        # base of its slices), with the helpers v0.1.201 moved to
        # ``ogr_slip2d.interpretation``. That move took
        # ``_distance_point_to_surface`` away and left this call behind:
        # every pick away from a grid centre raised AttributeError, so a
        # polyline or a weak-layer surface could not be queried at all.
        nearest, nearest_d = None, float("inf")
        for ev in res.valid():
            path = _surface_path(ev)
            if len(path) < 2:
                continue
            d = _distance_to_path(x, y, path)
            if d < nearest_d:
                nearest, nearest_d = ev, d
        # A pick has to land somewhere near a surface to mean anything.
        try:
            xmin, ymin, xmax, ymax = self.project.bounding_box()
            tol = 0.03 * max(xmax - xmin, ymax - ymin)
        except Exception:  # noqa: BLE001
            tol = 5.0
        return nearest if nearest_d <= tol else None

    def _centre_tolerance(self) -> float:
        """Half the spacing of the slip-centre grid, in model units.

        Derived from the RESULT, not from the project's search settings.
        The settings can have moved on since the analysis was run — the
        user may have edited the grid and not recomputed — and picking
        would then resolve clicks against a grid the numbers on screen
        never came from.
        """
        res = self.search_result
        if res is None:
            return 0.0
        cached = getattr(self, "_centre_tol_cache", None)
        if cached is not None and cached[0] is res:
            return cached[1]
        xs, ys = set(), set()
        for r in res.evaluations:
            # v0.1.252 (D251) — the centre a weak-layer surface's base was
            # drawn about counts too (``slip_centre``).
            centre = _slip_centre(r.surface.to_dict())
            if centre is None:
                continue
            xs.add(round(centre[0], 6))
            ys.add(round(centre[1], 6))

        def _spacing(vals):
            vals = sorted(vals)
            diffs = sorted(b - a for a, b in zip(vals, vals[1:]) if b > a)
            return diffs[len(diffs) // 2] if diffs else 0.0

        tol = 0.5 * max(_spacing(xs), _spacing(ys))
        self._centre_tol_cache = (res, tol)
        return tol

    def _at_grid_centre(self, x: float, y: float) -> list:
        """Every evaluation whose centre is the one nearest to (x, y)."""
        res = self.search_result
        tol = self._centre_tolerance()
        if res is None or tol <= 0.0:
            return []
        hits = []
        for r in res.evaluations:
            # A composite belongs to the grid centre its circle was drawn
            # about; excluding it would make the surfaces the option exists
            # to produce unclickable on the very grid that generated them.
            # v0.1.252 (D251) — and a weak-layer surface to the centre of
            # its base, for the same reason (``slip_centre``).
            centre = _slip_centre(r.surface.to_dict())
            if centre is None:
                continue
            cx, cy = centre
            if abs(cx - x) <= tol and abs(cy - y) <= tol:
                hits.append(r)
        return hits

    def _best_at_grid_centre(self, x: float, y: float):
        """Minimum VALID surface at the grid centre nearest to (x, y)."""
        best, best_fos = None, float("inf")
        for r in self._at_grid_centre(x, y):
            if r.is_valid and r.fos < best_fos:
                best, best_fos = r, r.fos
        return best

    def _invalid_note_at(self, x: float, y: float):
        """Why no surface could be computed near (x, y), or None.

        The reference shows this while Add Query is active so a blank
        patch in the contoured grid can be diagnosed instead of guessed
        at. You cannot query an invalid surface — there is no data — but
        you can be told why.
        """
        hits = self._at_grid_centre(x, y)
        if not hits or any(r.is_valid and getattr(r, "admissible", True)
                           for r in hits):
            return None
        for r in hits:
            if (getattr(r, "error_message", None)
                    or getattr(r, "admissibility_note", None)):
                # v0.1.333 (D314) -- in the reader's language, by its code
                return self.invalid_text(r)
        return tr("no valid slip surface at this centre")

    # ------------------------------------------------------------------
    def _leave_drawing_tool(self) -> None:
        """A query takes the next click: a tool left waiting on the canvas
        took it instead, and drew in the project (v0.1.624)."""
        from .canvas.tool_mode import ToolMode
        if self.canvas.tool_mode is not ToolMode.SELECT:
            self.canvas.set_tool_mode(ToolMode.SELECT)

    def _add_query(self) -> None:
        """Enter pick mode: hover to inspect, click to keep."""
        # v0.1.420 (D360) -- another query ends the slice query
        self._leave_slice_query()
        if self.search_result is None:
            return
        self._leave_drawing_tool()
        self._query_pick_mode = True
        self.statusBar().showMessage(
            tr("Pick the surface to query — Esc to cancel"))

    def _clear_query_label(self) -> None:
        item = getattr(self, "_query_label_item", None)
        try:
            if item is not None and item.scene() is not None:
                item.scene().removeItem(item)
        except RuntimeError:     # the scene was rebuilt: the item is gone
            pass
        self._query_label_item = None

    def _on_scene_rebuilt(self) -> None:
        """The canvas cleared its scene (v0.1.431, D398): the thrust line and
        the query label went with it, and the next toggle raised RuntimeError
        on the dead items. Their wrappers are forgotten here, and the thrust
        line is drawn again with the result, by
        ``_refresh_canvas_with_highlights``: Contour Options, the water layers
        and Hide Geometry rebuild the scene and then call it. An edit of the
        model rebuilds the scene WITHOUT the result (the canvas draws a
        result only while it is of the model, D323), and the thrust line of
        that result stays off with it."""
        self._thrust_items = []
        self._query_label_item = None
        self._overlays_lost = True
        self._result_lost = True
        self._redraw_timer.start()

    def _draw_lost_result(self) -> None:
        """The result again after a rebuild nobody followed with it, while
        it is of the model (v0.1.624): undoing an annotation, or an edit,
        left the window without the surfaces it lists."""
        if (self._result_lost and self.search_result is not None
                and self.results_are_current()):
            self._refresh_canvas_with_highlights()

    def _show_query_label(self, x: float, y: float, text: str) -> None:
        """The floating read-out shown while picking.

        A scene item, not a dialog: modal boxes cannot follow a cursor,
        and a project rule forbids them on any path a test may execute.
        """
        from PySide6.QtGui import QFont
        from ogr_gui.canvas.inks import EdgedText

        self._clear_query_label()
        if not self._act_query_text.isChecked():
            return
        item = EdgedText(text, "#101010")
        font = QFont(); font.setPointSizeF(8.0)
        item.setFont(font)
        item.setFlag(item.GraphicsItemFlag.ItemIgnoresTransformations, True)
        item.setPos(x, y)
        item.setZValue(20.0)
        self.canvas.scene().addItem(item)
        self._query_label_item = item

    def _commit_query(self, res) -> None:
        qs = self._queries()
        qid = res.surface.to_dict().get("id")
        if not any(q.surface.to_dict().get("id") == qid for q in qs):
            qs.append(res)
        self._query_pick_mode = False
        self._clear_query_label()
        self._selected_result = res
        self._selected_surface_id = qid
        self._refresh_canvas_with_highlights()
        if getattr(self, "_slices_visible", False):
            self._redraw_slices_for_selected()
        self.statusBar().showMessage(
            tr("Query added — %s") % self._query_label_text(res), 6000)

    # ------------------------------------------------------------------
    # v0.1.86 — a Query keeps its read-out
    #
    # The floating label that follows the cursor while picking was
    # DELETED on commit, so the moment a surface became a Query its
    # factor of safety vanished from the screen. That defeats the point
    # of being able to keep several: the reference draws the value beside
    # each queried surface precisely so two or three of them can be
    # compared at a glance, which is what the report asks for.
    #
    # Anchored at the centre of rotation, where the radial lines already
    # converge and where the reference puts it.
    # ------------------------------------------------------------------
    def _clear_persistent_query_labels(self) -> None:
        scene = self.canvas.scene()
        for item in list(scene.items()):
            if (getattr(item, "_is_query_label", False)
                    or getattr(item, "_is_critical_label", False)):
                scene.removeItem(item)

    def _draw_critical_label(self, queries, crit_id) -> None:
        """The value of the critical surface at its centre, framed
        (v0.1.624, spec 012 RF-10): ``critical_label_text`` said it was the
        text of that label since v0.1.49, and nothing drew one. Not while
        that surface is a Query, which has its own at the same place."""
        from PySide6.QtGui import QBrush, QColor, QFont, QPen
        from PySide6.QtWidgets import (QGraphicsRectItem,
                                       QGraphicsSimpleTextItem)
        if getattr(self, "_error_filter", None) is not None:
            return                  # a view without the critical surface
        crit = self.search_result.critical if self.search_result else None
        text = self.critical_label_text()
        if crit is None or not text or any(
                q.surface.to_dict().get("id") == crit_id for q in queries):
            return
        anchor = self._label_anchor(crit.surface.to_dict())
        if anchor is None:
            return
        label = QGraphicsSimpleTextItem(text)
        font = QFont(); font.setPointSizeF(8.5); font.setBold(True)
        label.setFont(font)
        label.setBrush(QBrush(QColor("#c0392b")))
        label.setPos(4.0, 2.0)
        box = QGraphicsRectItem(
            label.boundingRect().adjusted(0.0, 0.0, 8.0, 4.0))
        box.setBrush(QBrush(QColor("#ffffff")))
        box.setPen(QPen(QColor("#c0392b"), 1.0))
        label.setParentItem(box)
        box.setFlag(box.GraphicsItemFlag.ItemIgnoresTransformations, True)
        box.setPos(anchor[0], anchor[1])
        box.setZValue(21.0)
        for item in (box, label):
            item._surface_result = crit
        box._is_critical_label = True
        self.canvas.scene().addItem(box)

    def _draw_persistent_query_labels(self) -> None:
        from PySide6.QtGui import QFont
        from ogr_gui.canvas.inks import EdgedText

        self._clear_persistent_query_labels()
        if self._geometry_hidden:
            return
        queries = self._queries()
        scene = self.canvas.scene()
        crit_id = None
        if self.search_result is not None and self.search_result.critical:
            crit_id = self.search_result.critical.surface.to_dict().get("id")
        self._draw_critical_label(queries, crit_id)
        if not queries:
            return
        for q in queries:
            sd = q.surface.to_dict()
            anchor = self._label_anchor(sd)
            if anchor is None:
                continue
            # The Global Minimum is drawn in red by the canvas; a Query on
            # it keeps that identity so the two never look like different
            # surfaces sitting on top of each other.
            is_crit = sd.get("id") == crit_id
            item = EdgedText(f"{q.fos:.3f}",
                             "#c0392b" if is_crit else "#101010", own=is_crit)
            font = QFont(); font.setPointSizeF(8.5); font.setBold(True)
            item.setFont(font)
            item.setFlag(item.GraphicsItemFlag.ItemIgnoresTransformations,
                         True)
            item.setPos(anchor[0], anchor[1])
            item.setZValue(21.0)
            item._is_query_label = True
            item._surface_result = q
            scene.addItem(item)

    @staticmethod
    def _label_anchor(surface_dict) -> tuple[float, float] | None:
        """Where a Query's read-out sits, in scene coordinates."""
        cx, cy = surface_dict.get("centre_x"), surface_dict.get("centre_y")
        if cx is not None and cy is not None:
            return (cx, cy)
        # Non-circular: the crest end of the surface, which is the only
        # point of it that is never buried under the sliding mass.
        verts = surface_dict.get("vertices") or []
        if verts:
            v = max(verts, key=lambda p: p[1] if isinstance(p, (list, tuple))
                    else p.get("y", 0.0))
            if isinstance(v, (list, tuple)):
                return (float(v[0]), float(v[1]))
            return (float(v.get("x", 0.0)), float(v.get("y", 0.0)))
        return None

    def _ensure_a_query(self):
        """The documented shortcut: options that need a Query and find
        none create one on the Global Minimum rather than refusing."""
        qs = self._queries()
        if qs:
            return qs[-1]
        res = self.search_result
        if res is None or res.critical is None:
            return None
        self._commit_query(res.critical)
        return res.critical

    # ------------------------------------------------------------------
    def _graph_query(self) -> None:
        """Plot a slice quantity along each queried surface."""
        # v0.1.420 (D360) -- another query ends the slice query
        self._leave_slice_query()
        if self._ensure_a_query() is None:
            self.statusBar().showMessage(tr("No results to query."), 4000)
            return
        from PySide6.QtWidgets import (
            QComboBox, QDialog, QDialogButtonBox, QFormLayout,
        )
        fields = [
            ("fos", tr("Factor of safety")),
            ("weight", tr("Slice weight")),
            ("base_normal_force", tr("Base normal stress")),
            ("shear_strength", tr("Shear strength")),
            ("shear_stress", tr("Mobilised shear stress")),
            ("pore_pressure", tr("Pore pressure")),
            ("base_angle", tr("Base inclination")),
        ]
        dlg = QDialog(self)
        dlg.setWindowTitle(tr("Graph Query"))
        form = QFormLayout(dlg)
        cbo = QComboBox()
        for key, label in fields:
            cbo.addItem(label, key)
        cbo.setCurrentIndex(2)
        form.addRow(tr("Data:"), cbo)
        cbo_x = QComboBox()
        cbo_x.addItem(tr("Distance along surface"), "distance")
        cbo_x.addItem(tr("Slice number"), "index")
        cbo_x.addItem(tr("X coordinate"), "x")
        form.addRow(tr("Horizontal axis:"), cbo_x)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(dlg.accept); bb.rejected.connect(dlg.reject)
        form.addRow(bb)
        if dlg.exec() != QDialog.Accepted:
            return
        self._graph_query_data(cbo.currentData(), cbo_x.currentData(),
                               dict(fields))

    def _graph_query_data(self, key: str, xkey: str = "distance",
                          labels: dict | None = None) -> None:
        """Plot ``key`` along every queried surface.

        Split from the dialog on purpose: choosing what to plot is a
        modal question, plotting it is not, and a modal box cannot appear
        on any path a test executes.
        """
        if self._ensure_a_query() is None:
            return
        series = []
        for n, q in enumerate(self._queries(), 1):
            xs, ys = [], []
            dist = 0.0
            for i, s in enumerate(q.slices or []):
                dist += math.hypot(s.base_x_right - s.base_x_left,
                                   s.base_y_right - s.base_y_left)
                xs.append({"distance": dist, "index": i + 1,
                           "x": s.x_centre}[xkey])
                ys.append(self._slice_value(q, s, i, key))
            if xs:
                series.append((tr("Query %d") % n, xs, ys))
        if not series:
            self.statusBar().showMessage(
                tr("The queried surface has no slice data."), 4000)
            return
        label = (labels or {}).get(key, key)
        # v0.1.435 (D413, the owner's decision in its review) -- under a
        # standard the factor plotted is an over-design factor, and the
        # window and its axis say so; the dialog's combo keeps its entry
        if key == "fos" and self._factored_view():
            label = tr("Over-design factor")
        return self._plot_xy(label, series,
                             {"distance": tr("Distance along surface"),
                              "index": tr("Slice number"),
                              "x": tr("X coordinate")}[xkey], label)

    @staticmethod
    def _slice_value(result, s, i, key: str) -> float:
        """One slice quantity, by name, for Graph Query."""
        if key == "fos":
            return result.fos
        if key == "weight":
            return s.weight
        if key == "pore_pressure":
            return s.pore_pressure
        if key == "base_angle":
            return math.degrees(s.base_angle)
        # The per-slice arrays are FORCES; the plots want stresses, so
        # they are divided by the base length of their own slice.
        # v0.1.468 -- by the rule the report, the panel and the CSV ask
        # (``result_rows.slice_stress``; the review of 0.1.468 found this
        # copy): a slice without a number is a gap in the plot, NaN, where
        # the copy plotted a 0 that reads as a measured zero (a base of no
        # length was divided by 1e-12)
        from ogr_core.result_rows import slice_stress
        name = {"base_normal_force": "base_normal_force",
                "shear_strength": "base_shear_strength",
                "shear_stress": "base_shear_strength"}.get(key)
        if name is None:
            return 0.0
        value = slice_stress(result, name, s)
        if value is None:
            return math.nan
        if key == "shear_stress":
            # v0.1.220 (D211) -- the equilibrium's F, as the slice panel.
            value /= _equilibrium_fos(result) if result.fos else 1.0
        return value

    def _delete_query(self) -> None:
        # v0.1.420 (D360) -- another query ends the slice query
        self._leave_slice_query()
        qs = self._queries()
        if not qs:
            self._info(tr("No queries to delete."))
            return
        from PySide6.QtWidgets import QInputDialog
        items = [f"{i}: {self._query_label_text(q)}"
                 for i, q in enumerate(qs, 1)]
        items.append(tr("(all)"))
        choice, ok = QInputDialog.getItem(
            self, tr("Delete Query"), tr("Remove:"), items, 0, False)
        if not ok:
            return
        if choice == tr("(all)"):
            qs.clear()
        else:
            qs.pop(int(choice.split(":")[0]) - 1)
        self._refresh_canvas_with_highlights()
        self.statusBar().showMessage(tr("%d quer(y/ies)") % len(qs), 4000)

    @staticmethod
    def invalid_reason(ev) -> str | None:
        """Why an evaluation was rejected, or None if it was not.

        One definition, used by the summary, by the error-code filter and
        by the hover read-out — three places that were each deciding it
        for themselves.
        """
        # v0.1.201 — the core's (``interpretation.invalid_reason``).
        from ogr_slip2d.interpretation import invalid_reason
        if invalid_reason(ev) is None:
            return None
        # v0.1.333 (D314) -- the label of its GROUP, by the message's code
        # and in the reader's language: the sentence with the values that
        # vary between surfaces left out. Grouping by the sentence put the
        # same condition in one group per value (an m-alpha rejection "on
        # N slice(s)" for every N).
        from .core_messages import invalid_label
        return invalid_label(ev)

    @staticmethod
    def invalid_text(ev) -> str:
        """Why one evaluation was rejected, in full and in the reader's
        language (v0.1.333, D314): what the hover read-out shows."""
        from .core_messages import invalid_text
        return invalid_text(ev)

    @staticmethod
    def _unevaluated_rejections(res) -> tuple:
        """``(counted, not_sliced)``: the rejections of ``res`` that left no
        evaluation, so no "Error code" can show them — those the census
        codes (``counted_rejections``: the -103, the -101 of D263) and the
        rest. One reading for the summary and the filter (v0.1.445, D420).
        """
        from ogr_slip2d.interpretation import (counted_rejections,
                                               invalid_summary)
        return counted_rejections(res), invalid_summary(res)["not_sliced"]

    def _no_reason_text(self) -> str:
        """What "Error code:" of the filter offers when no evaluation has a
        reason to filter by. v0.1.445 (D420) — it was "Every surface
        evaluated successfully." whatever the census said, also of a run
        whose rejections all left no evaluation."""
        counted, silent = self._unevaluated_rejections(self.search_result)
        if not counted and silent <= 0:
            return tr("Every surface evaluated successfully.")
        return tr("No rejected surface can be displayed: they were "
                  "discarded before slicing.")

    def _invalid_reasons(self) -> list:
        """``[(reason, count)]``, commonest first."""
        res = self.search_result
        if res is None:
            return []
        counts: dict = {}
        for ev in res.evaluations:
            why = self.invalid_reason(ev)
            if why:
                counts[why] = counts.get(why, 0) + 1
        return sorted(counts.items(), key=lambda t: -t[1])

    def _query_invalid_summary(self) -> None:
        """Why surfaces were rejected — grouped, because a list of two
        hundred identical messages is not a diagnosis."""
        res = self.search_result
        if res is None:
            return
        reasons = self._invalid_reasons()
        # v0.1.445 (D420) — the rejections the search counted without an
        # evaluation, from the census itself: this window kept a census of
        # its own and called them "discarded before slicing, so they carry
        # no error code", of surfaces the census codes (-103, and the -101
        # of D263). And the census decides there is nothing to say: a run
        # whose rejections all left no evaluation (27 circles that miss the
        # ground, say) was "Every surface evaluated successfully".
        counted, silent = self._unevaluated_rejections(res)
        if not reasons and not counted and silent <= 0:
            self._info(tr("Every surface evaluated successfully."))
            return
        generated = getattr(res, "total_count", len(res.evaluations))
        # v0.1.84 — rejected against the count that can actually be the
        # answer, so this total and the summary panel agree.
        n_ok = getattr(res, "analysed_count", res.valid_count)
        lines = [tr("%d surface(s) rejected of %d generated:")
                 % (generated - n_ok, generated), ""]
        listed = [f"  {n} × {why}" for why, n in reasons]
        listed += [f"  {n} × {tr(why)}" for _code, why, n in counted]
        lines += listed
        # v0.1.83 — the two numbers rarely agree, and saying so is the
        # point. A circle rejected BEFORE it was sliced and not counted
        # under a code — reverse curvature with the option off, say — is
        # in the total but has no LEMResult, hence no reason to group it
        # under and no geometry to draw in "Surfaces with error code".
        # Reporting only the ones with a reason would understate the
        # rejections by two thirds on a typical grid.
        if silent > 0 and listed:
            lines += ["", tr("%d more were discarded before slicing, so "
                             "they carry no error code and cannot be "
                             "displayed.") % silent]
        elif silent > 0:
            # v0.1.445 (D420) — nothing above to be "more" than (reverse
            # curvature with the option off, every evaluation valid), and
            # no second blank line.
            lines += [tr("%d were discarded before slicing, so they carry "
                         "no error code and cannot be displayed.") % silent]
        # v0.1.187 (D160) — and the ones a FOCUS object removed,
        # which are in neither of the numbers above: a focus
        # rejection skips without counting as valid or as invalid,
        # on purpose, so that a focused run and an unfocused one
        # keep comparable populations. Saying nothing about them
        # made the difference between "generated" and what the
        # search actually did invisible.
        foco = getattr(res, "focus_rejected", 0)
        if foco:
            lines += ["", tr("A focus object also removed %d "
                             "candidate(s) before they were "
                             "analysed. They are in neither count "
                             "above: the population stays "
                             "comparable to an unfocused run.")
                      % foco]
        self._info("\n".join(lines))

    # ---- Groundwater -------------------------------------------------
    def _seepage(self):
        return getattr(self.project, "seepage_result", None)

    def _gw_contour_options(self) -> None:
        """The contour options, at the groundwater field drawn or, with the
        factor on screen, at the pore pressure.

        v0.1.626 (D570) -- one set of contours for the window: this entry
        wrote one of its own, which nothing drew. Each field starts from its
        own scale (``contour_fields.start_of``): a head and a factor of
        safety in one range would make both useless."""
        from .contour_fields import start_of
        self._edit_contours(
            self.contours if self.contours.field != "fos"
            else start_of("pore_pressure"))

    def _gw_query(self) -> None:
        """Nodal values at a point of the mesh."""
        seepage = self._seepage()
        mesh = getattr(self.project, "fem_mesh", None)
        if seepage is None or mesh is None:
            self._info(tr("Requires a computed groundwater analysis."))
            return
        from PySide6.QtWidgets import QInputDialog
        text, ok = QInputDialog.getText(
            self, tr("Groundwater Query"), tr("Point as x,y:"))
        if not ok or not text:
            return
        try:
            x, y = (float(v) for v in text.replace(";", ",").split(","))
        except ValueError:
            self._info(tr("Enter two numbers: x,y"))
            return
        try:
            head = mesh.interpolate(seepage.total_head, x, y)
        except Exception:  # noqa: BLE001
            head = None
        if head is None:
            self._info(tr("The point lies outside the mesh."))
            return
        self._info(
            tr("At (%.3f, %.3f)") % (x, y) + "\n\n"
            + tr("total head: %.4f") % head + "\n"
            + tr("pressure head: %.4f") % (head - y))

    def _gw_user_data(self) -> None:
        """Contour an expression of the groundwater fields: one more field,
        drawn as the others are (v0.1.650, D573).

        Its values were computed, kept in this window and read by nothing:
        92 of them on the demo, and not one pixel moved. It lives as long as
        the window and is not in the project file (the owner's decision), and
        it must not be while ``user_field`` evaluates it with Python."""
        from PySide6.QtWidgets import QInputDialog

        from .contour_fields import (USER_FIELD, UserFieldError, field_unit,
                                     start_of, user_field)
        head = field_unit(self.project, "total_head")[1]
        text, ok = QInputDialog.getText(
            self, tr("Define User Data"),
            tr("Expression of the nodal values, for example  H - 25\n"
               "H: total head ({0})\nP: pressure head ({0})\n"
               "u: pore pressure ({1})").format(
                   head, field_unit(self.project, "pore_pressure")[1]),
            text=self._user_expression)
        text = text.strip()
        if not ok or not text:
            return
        try:
            found = user_field(self.project, text)
        except UserFieldError as exc:
            from .core_messages import error_text
            why = (tr("it has no finite value") if exc.__cause__ is None
                   else error_text(exc.__cause__))
            if exc.node is not None:
                node = self.project.fem_mesh.nodes[exc.node]
                why = tr("{0}, at node {1} ({2:.3f}, {3:.3f})").format(
                    why, exc.node, node.x, node.y)
            self._info(tr("The expression could not be evaluated: %s") % why)
            return
        if found is None:
            self._info(tr("Requires a computed groundwater analysis."))
            return
        self._user_expression = text
        values = found[1]
        self.contours = start_of(USER_FIELD)
        # two figures of its step, which may be of any size
        step = (max(values) - min(values)) / self.contours.intervals
        if step > 0.0:
            self.contours.decimals = min(
                8, max(2, 1 - math.floor(math.log10(step))))
        self._contours_edited = True
        self._draw_contours()
        self.statusBar().showMessage(
            tr("User data computed for %d nodes: range %.4f to %.4f")
            % (len(values), min(values), max(values)), 8000)

    def _gw_iteration_history(self) -> None:
        seepage = self._seepage()
        if seepage is None:
            return
        hist = (seepage.notes or {}).get("history")
        if not hist:
            self._info(
                tr("Iterations: %d") % getattr(seepage, "iterations", 0)
                + "\n" + tr("converged: %s")
                % (tr("yes") if seepage.converged else tr("no"))
                + "\n\n" + tr("No per-iteration history was recorded "
                                "for this run."))
            return
        self._plot_xy(tr("Iteration history"),
                      [p[:3] for p in self._gw_history_parts(seepage)],
                      tr("Iteration"),
                      tr("Maximum head change, unrelaxed (m)"))

    @staticmethod
    def _gw_history_parts(seepage) -> list:
        """The published history (``solve_unsaturated``, v0.1.269) as one
        chart series per part — the Picard loop and each road of the
        rescue — as ``(label, xs, ys, name)``; xs count passes from 1
        across the whole run. A single part gets no label."""
        notes = seepage.notes or {}
        hist = [float("nan") if v is None else float(v)
                for v in notes.get("history") or []]
        segments = notes.get("history_segments") or [["picard", 0]]
        out = []
        for k, (name, start) in enumerate(segments):
            end = (segments[k + 1][1] if k + 1 < len(segments)
                   else len(hist))
            if end <= start:
                continue
            if name == "picard":
                label = tr("Picard loop")
            elif name.startswith("anderson"):
                label = (tr("Rescue: Anderson acceleration (depth %s)")
                         % name.split()[-1])
            elif name == "continuation-piecewise":
                # v0.1.362 (D367)
                label = tr("Rescue: continuation followed across the kinks "
                           "of the curves")
            else:
                label = tr("Rescue: continuation with Newton's method")
            out.append((label, list(range(start + 1, end + 1)),
                        hist[start:end], name))
        if len(out) == 1:
            out[0] = ("",) + out[0][1:]
        return out

    def _gw_convergence(self) -> None:
        seepage = self._seepage()
        if seepage is None:
            return
        hist = (seepage.notes or {}).get("history") or []
        if not hist:
            self._info(tr(
                "This run recorded no convergence history. The seepage "
                "solver reports its iteration count and final state "
                "instead: %d iterations, converged = %s.")
                % (getattr(seepage, "iterations", 0),
                   tr("yes") if seepage.converged else tr("no")))
            return
        notes = seepage.notes or {}
        parts = self._gw_history_parts(seepage)
        series = [p[:3] for p in parts]
        # The thresholds each part actually stopped on: the loop judges
        # the RELAXED change, so its line is tolerance / relaxation in the
        # unrelaxed units of the series (D267); the rescue judges the
        # unrelaxed change against the tolerance itself.
        tol = notes.get("tolerance")
        w = notes.get("relaxation")
        loop = [p[1] for p in parts if p[3] == "picard"]
        rescue = [x for p in parts if p[3] != "picard" for x in p[1]]
        if tol and w and loop:
            series.append((tr("Stop threshold of the loop "
                              "(tolerance / relaxation)"),
                           [loop[0][0], loop[0][-1]], [tol / w, tol / w]))
        if tol and rescue:
            series.append((tr("Stop threshold of the rescue (tolerance)"),
                           [rescue[0], rescue[-1]], [tol, tol]))
        self._plot_xy(tr("Convergence"), series, tr("Iteration"),
                      tr("Maximum head change, unrelaxed (m)"),
                      yscale="log")

    def _export_nodal_values(self) -> None:
        """Every nodal field to CSV."""
        seepage = self._seepage()
        mesh = getattr(self.project, "fem_mesh", None)
        if seepage is None or mesh is None:
            self._info(tr("Requires a computed groundwater analysis."))
            return
        path, _f = get_save_file_name(
            self, tr("Export All Nodal Values..."),
            tr("CSV (*.csv);;All files (*)"))
        if not path:
            return
        if not path.lower().endswith(".csv"):
            path += ".csv"
        import csv
        try:
            with open(path, "w", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh)
                w.writerow(["node", "x", "y", "total_head",
                            "pressure_head", "pore_pressure"])
                for i, nd in enumerate(mesh.nodes):
                    w.writerow([i, f"{nd.x:.6f}", f"{nd.y:.6f}",
                                f"{seepage.total_head[i]:.6f}",
                                f"{seepage.pressure_head[i]:.6f}",
                                f"{seepage.pore_pressure[i]:.6f}"])
        except Exception as exc:  # noqa: BLE001
            from .core_messages import error_text
            self._info(tr("Could not write the file: %s") % error_text(exc))
            return
        self.statusBar().showMessage(
            tr("Exported %d nodes to %s") % (mesh.node_count, path), 8000)

    # ---- Statistics --------------------------------------------------
    def _sensitivity_plot(self) -> None:
        _prob, sens = self._stat_results()
        if sens is None or not sens.ok:
            self._info(tr("No sensitivity result."))
            return
        mid = self._sensitivity_method(sens)
        sweeps = sens.by_method.get(mid, {})
        # v0.1.164 (D91) — a variable whose target no longer matches
        # the model now comes back with a note and NO points. Left in, it
        # would put a legend entry with no curve in the window the user
        # looks at second, which is the same silence this version removed
        # from the engine. An all-refused run falls to the empty-series
        # branch below and says so.
        # v0.1.433 (D411) -- each variable as Define Random Variables
        # names it, not its stored label («Mat1 — friction_angle»)
        from ogr_gui.labels import variable_label
        series = [(variable_label(self.project, vs.key, vs.label),
                   vs.percent_of_range(), vs.fos)
                  for vs in sweeps.values() if vs.values]
        if not series:
            self._info(tr("No sensitivity result."))
            return
        return self._statistics_chart(self._plot_xy(
            tr("Sensitivity — {0}").format(method_name(mid)),
            series, tr("Percent of variable range (%)"),
            tr("Over-design factor") if self._stat_factored()
            else tr("Factor of safety"), marker=""))

    def _sensitivity_method(self, sens):
        """The method the sensitivity charts draw: the one Interpret shows,
        when the run swept it, else the run's first (v0.1.435, D413). They
        drew the first always, and named none."""
        mid = self.active_algorithm()
        if mid in sens.by_method:
            return mid
        return next(iter(sens.by_method), None)

    def _sensitivity_tornado(self) -> None:
        """The tornado of the sensitivity run: each variable's change of the
        factor over its range, with its sign — the ranking's numbers. Non
        modal, as every chart of this window (v0.1.433, D411)."""
        _prob, sens = self._stat_results()
        if sens is None or not sens.ok:
            self._info(tr("No sensitivity result."))
            return
        from ogr_gui.labels import variable_label
        from .dialogs.chart_dialogs import (SensitivityDialog,
                                            sensitivity_effects)
        mid = self._sensitivity_method(sens)
        effects = sensitivity_effects(
            sens.by_method.get(mid, {}),
            lambda key, stored: variable_label(self.project, key, stored))
        if not effects:
            self._info(tr("No sensitivity result."))
            return
        xlabel = (tr("Range of the over-design factor over the variable's "
                     "sweep (positive: larger at the variable's maximum)")
                  if self._stat_factored() else None)
        from ogr_ui.xy_chart import keep_chart
        return self._statistics_chart(keep_chart(self, SensitivityDialog(
            effects, xlabel=xlabel, method=mid, parent=self)))

    def _convergence_plot(self) -> None:
        prob, _sens = self._stat_results()
        if prob is None or not prob.ok:
            self._info(tr("No probabilistic result."))
            return
        # v0.1.169 (D127) — ``reported`` and not ``next(iter(...))``: in
        # Overall Slope a method that lost every search keeps its entry, so
        # the first one need not be the one with samples, and this said
        # "No probabilistic result" over a run that had one.
        st = prob.reported.statistics
        conv = st.convergence(steps=60)
        if not conv:
            self._info(tr("No probabilistic result."))
            return
        self._statistics_chart(self._plot_xy(
            tr("Convergence"),
            [(tr("mean over-design factor") if self._stat_factored()
              else tr("mean FoS"), [c[0] for c in conv],
              [c[1] for c in conv]),
             (tr("probability of failure (%)"), [c[0] for c in conv],
              [100.0 * c[2] for c in conv])],
            tr("Number of samples"), tr("Value"), marker=""))

    def _export_statistics(self) -> None:
        prob, _sens = self._stat_results()
        if prob is None or not prob.ok:
            self._info(tr("No probabilistic result."))
            return
        path, _f = get_save_file_name(
            self, tr("Export Statistics Data..."),
            tr("CSV (*.csv);;All files (*)"))
        if not path:
            return
        if not path.lower().endswith(".csv"):
            path += ".csv"
        import csv
        try:
            with open(path, "w", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh)
                keys = sorted(prob.samples or {})
                w.writerow(["sample"] + keys + ["fos"])
                # v0.1.169 (D127) — same reason as the convergence plot:
                # the first method could be one with no samples, and this
                # wrote a CSV with a header and no rows.
                # v0.1.201 — each factor with ITS sample (the index the
                # engine now records): enumerating the factors paired every
                # one after the first failed sample with the next sample.
                m = prob.reported
                idx = list(getattr(m, "sample_index", None) or [])
                values = list(m.statistics.values)
                if len(idx) != len(values):
                    idx = []
                for i, fos in zip(idx, values):
                    row = [i + 1]
                    for k in keys:
                        col = prob.samples.get(k) or []
                        row.append(f"{col[i]:.6g}" if i < len(col) else "")
                    row.append(f"{fos:.6f}")
                    w.writerow(row)
        except Exception as exc:  # noqa: BLE001
            from .core_messages import error_text
            self._info(tr("Could not write the file: %s") % error_text(exc))
            return
        self.statusBar().showMessage(self._statistics_said(
            tr("Statistics exported to %s") % path), 8000)

    def reported_minima(self) -> list:
        """Surface dicts of the several minima this result reports.

        Two sources, and they never both apply: a multimodal search fills
        ``SearchResult.minima`` with the most critical surface of each
        region it could tell apart, and an Overall Slope probabilistic run
        fills ``global_minima`` with the critical surface of each sample.
        The question the user asks of both is the same — where else could
        this slope fail — so one pair of actions answers it.
        """
        out = []
        res = self.search_result
        for r in (getattr(res, "minima", None) or []):
            sd = dict(r.surface.to_dict())
            sd["_fos"] = r.fos
            out.append(sd)
        if out:
            return out
        prob, _sens = self._stat_results()
        if prob is not None and prob.ok:
            # v0.1.170 (D129) — the FOURTH site of the D127 migration, left
            # behind when the other three moved. In Overall Slope a method
            # that lost every search KEEPS its entry, so
            # ``next(iter(by_method))`` could hand back exactly that one and
            # its ``global_minima`` is empty: "Show GM Surfaces" drew
            # nothing and said nothing. ``ok`` is precisely the claim that
            # ``reported`` is not None, so the ``by_method`` test it
            # replaces was redundant as well as wrong.
            for sd in (getattr(prob.reported, "global_minima", []) or []):
                if sd:
                    out.append(dict(sd))
        return out

    def _toggle_gm_surfaces(self, on: bool) -> None:
        """DRAW every reported minimum, not merely count them.

        v0.1.126 — until this version the body of this slot was one
        status-bar message and nothing else: the action was checkable, it
        was in the menu, and ticking it drew no surface anywhere. A
        control that does nothing is worse than no control, because the
        user believes the picture in front of them shows what they asked
        for. Found while building the multimodal search, which needed
        exactly this machinery.
        """
        self._show_minima = bool(on)
        n = len(self.reported_minima()) if on else 0
        self._refresh_canvas_with_highlights()
        self.statusBar().showMessage(
            tr("%d distinct minimum surface(s)") % n if on else "", 8000)
        self._compare_statistics_overlay()

    def _pick_gm_surfaces(self) -> None:
        """Pick one reported minimum and select it on the canvas.

        v0.1.126 — this used to open a MODAL ``QInputDialog`` and throw
        the answer away: whatever the user picked, nothing happened.
        Two defects in four lines, and the modal one is the graver, since
        this project forbids a modal dialog in code a test may execute.
        The list is now non-modal and picking a row selects the surface.
        """
        from PySide6.QtWidgets import QDialog, QListWidget, QVBoxLayout

        minima = self.reported_minima()
        # v0.1.435 (D413) -- a search's minima carry the window's factor, a
        # probabilistic run's the statistics' (``reported_minima``)
        odf = (self._factored_view()
               if getattr(self.search_result, "minima", None)
               else self._stat_factored())
        if not minima:
            self._info(tr(
                "This search reported no separate minima. They come from "
                "the Particle Swarm search with several minima "
                "requested."))
            return

        dlg = QDialog(self)
        dlg.setWindowTitle(tr("Pick GM Surfaces"))
        lay = QVBoxLayout(dlg)
        lst = QListWidget(dlg)
        for i, sd in enumerate(minima, 1):
            fos = sd.get("_fos")
            tail = ("" if fos is None
                    else (tr("   |   ODF = %s") if odf
                          else tr("   |   FS = %s")) % ("%.3f" % fos))
            lst.addItem(minimum_row_text(i, sd) + tail)
        lay.addWidget(lst)

        def _picked(row: int) -> None:
            if 0 <= row < len(minima):
                self._selected_surface_id = minima[row].get("id")
                self._refresh_canvas_with_highlights()

        lst.currentRowChanged.connect(_picked)
        # NON-modal, and kept on the window so Python does not collect it
        # the moment this method returns.
        dlg.setModal(False)
        self._pick_minima_dialog = dlg
        # a search's own minima are of the run shown here, not of the
        # statistics (``reported_minima``)
        if not getattr(self.search_result, "minima", None):
            self._statistics_chart(dlg)
        dlg.show()

    def _critical_probabilistic(self):
        """The critical probabilistic surface of the statistics, or None."""
        prob, _sens = self._stat_results()
        if prob is None or not prob.ok:
            return None
        return getattr(prob.reported, "critical_probabilistic", None)

    def _critical_probabilistic_dict(self):
        """The surface the toggle draws (v0.1.503, D442), while it is on and
        the statistics still have one: asked on every redraw, so a result
        that goes takes its drawing with it."""
        if not getattr(self, "_show_crit_prob", False):
            return None
        cp = self._critical_probabilistic()
        return None if cp is None else (cp.surface or None)

    def _toggle_critical_prob(self, on: bool) -> None:
        """DRAW the critical probabilistic surface and report it.

        v0.1.503 (D442) -- from v0.1.37 this slot only wrote the PF on the
        status bar, and ticking it left the canvas the same image bit for
        bit: the defect v0.1.126 mended in its neighbour Show GM Surfaces.
        Since v0.1.454 (D417) the surface can be one the user defined, and
        the user could neither see it nor tell that it was theirs.
        """
        was = getattr(self, "_show_crit_prob", False)
        self._show_crit_prob = False
        prob, _sens = self._stat_results()
        if prob is None or not prob.ok:
            if was:
                self._refresh_canvas_with_highlights()
            if on:
                self._info(tr("No probabilistic result."))
            return
        # v0.1.169 (D127) — the method that has samples, not the first
        # one. ``cp`` itself needs no guard: entries of ``per_surface`` are
        # born holding a value and only surfaces with one in every counted
        # sample (at least ``min_evaluations`` of them, v0.1.237) are
        # eligible, so its ``pf`` is always a float and a "--" branch here
        # would be dead code.
        cp = getattr(prob.reported, "critical_probabilistic", None)
        if cp is None:
            if was:
                self._refresh_canvas_with_highlights()
            if on:
                # v0.1.237 (D87) — an Overall Slope run can have none too,
                # and then it says why (a search that steers on its own
                # factors, the Ky objective, or no surface with a factor in
                # every sample). That sentence is the engine's, so it is
                # looked up by value: its Spanish entry is in the
                # dictionary.
                why = (getattr(prob.reported, "notes", None) or {}).get(
                    "critical_probabilistic")
                # v0.1.353 (D335) -- through its code
                from .core_messages import note_text
                self._info(note_text(why) if why else tr(
                    "No critical probabilistic surface: it comes from the "
                    "Overall Slope analysis type."))
            return
        self._show_crit_prob = bool(on)
        self._refresh_canvas_with_highlights()
        if on:
            # with D401's words, as the back analysis says it
            text = (tr("Critical probabilistic surface: PF = %.2f %%, "
                       "reliability index = %.3f, defined by the user.")
                    if getattr(cp, "user_defined", False) else
                    tr("Critical probabilistic surface: PF = %.2f %%, "
                       "reliability index = %.3f"))
            self.statusBar().showMessage(
                text % (cp.probability_of_failure * 100.0,
                        cp.reliability_index), 12000)
        else:
            self.statusBar().clearMessage()
        self._compare_statistics_overlay()

    def _legend_options(self) -> None:
        """The numbers of the colour scale and where its legend stands.

        v0.1.625 (spec 012, RF-12) -- they are written in the contour
        settings, which the legend is read from. Until now they were written
        on the legend alone: a banded one turned into a gradient, over a
        drawing in bands, and the next refresh (another method) undid them.
        """
        import dataclasses

        from .dialogs.legend_options_dialog import LegendOptionsDialog
        dlg = LegendOptionsDialog(self.contours, self._legend_place,
                                  self.legend.has_background(), self)
        if dlg.exec():
            self._legend_place = dlg.place()
            self.legend.set_background(dlg.background())
            self._place_legend()
            numbers = dlg.numbers()
            if any(getattr(self.contours, k) != v
                   for k, v in numbers.items()):
                self.contours = dataclasses.replace(self.contours, **numbers)
                self._contours_edited = True
                self._draw_contours()
        dlg.deleteLater()

    def _export_image(self) -> None:
        path, _ = get_save_file_name(
            # v0.1.370 (D344) -- the title through tr(): the census of
            # untranslated text did not see QFileDialog
            self, tr("Export Image"), "PNG (*.png);;JPEG (*.jpg)"
        )
        if not path:
            return
        pix = self.canvas.grab()
        pix.save(path)
        self.statusBar().showMessage(tr('Saved {0}').format(path), 3000)

    # v0.1.624 (spec 012, RF-6) -- printing, with a scale and a title block
    def _print_preview(self) -> None:
        from .dialogs.print_dialog import PrintFigureDialog
        from .printing import new_printer
        dlg = getattr(self, "_print_dialog", None)
        if dlg is None:
            self._printer = new_printer(landscape=True)
            dlg = self._print_dialog = PrintFigureDialog(
                self._printer, self._paint_sheet, parent=self,
                add=self._add_to_report)
        dlg.show()
        dlg.raise_()
        dlg.refresh()

    def _paint_sheet(self, printer, options):
        from .printing import paint_sheet
        return paint_sheet(
            printer, self.canvas, options,
            lambda scale: self.title_block(options.figure_number, scale),
            legend=self.legend)

    def _add_to_report(self, options) -> str:
        """Keep the figure for the PDF report of the main window, which is
        of the model it has open; what to say of it."""
        from PySide6.QtCore import QBuffer, QIODevice

        from .printing import view_image
        from .report_views import ReportView
        main = self.parent()
        views = getattr(main, "report_views", None)
        if views is None or getattr(main, "project", None) is not self.project:
            return tr("The main window no longer has this model open, and "
                      "the report is of the model it has.")
        image = view_image(self.canvas, self.legend, options.area)
        if image is None:
            return tr("The view shows nothing to print.")
        data = QBuffer()
        data.open(QIODevice.OpenModeFlag.WriteOnly)
        image.save(data, "PNG")
        caption = self.report_caption(options.figure_number)
        views.append(ReportView(caption, bytes(data.data()),
                                self.search_result))
        return tr("Added to the report: «{0}». File > Generate Report of "
                  "the main window prints it, and lets you change its "
                  "caption.").format(caption)

    def _add_slices_to_report(self, _checked: bool = False) -> None:
        """Keep the surface chosen, whose slices the PDF report of the main
        window then prints (v0.1.635, D533)."""
        from ogr_api.report_surfaces import name_surface, user_surfaces

        from .report_views import ReportSurface
        main = self.parent()
        kept = getattr(main, "report_surfaces", None)
        if kept is None or getattr(main, "project", None) is not self.project:
            self._info(tr("The main window no longer has this model open, "
                          "and the report is of the model it has."))
            return
        target = self._query_target()
        if target is None or not getattr(target, "slices", None):
            self._info(tr("No slices available — run a compute first."))
            return
        # What the report prints already, asked of ITS results: this window
        # can show those of an earlier computation
        printed = getattr(main, "last_search_results", None) or {}
        if any(target is getattr(r, "critical", None)
               for r in printed.values()):
            self._info(tr(
                "This is the critical surface of its method, and the report "
                "always prints its slices. Click another surface first."))
            return
        if any(target is ev for _m, ev in user_surfaces(printed)):
            self._info(tr(
                "This surface was defined by the user, and Generate Report "
                "already offers its slices."))
            return
        if any(s.evaluation is target for s in kept):
            self._info(tr("The slices of this surface are already in the "
                          "report."))
            return
        # A Query outlives a change of method, so the surface is named after
        # the method that solved it, which need not be the one shown
        mid, run = next(
            ((m, r) for m, r in self.results_by_method.items()
             if getattr(r, "method_id", None)
             == getattr(target, "method_id", None)),
            (self.active_algorithm(), self.search_result))
        # out of the run's file on disk, which would last as long as this
        from ogr_slip2d.slice_store import rehydrate
        rehydrate(target)
        surface = ReportSurface(
            name_surface(self.project, run, target, method=mid,
                         factor_report=self.factor_report), target)
        kept.append(surface)
        text = (tr("Slices added to the report: «{0}». File > Generate "
                   "Report of the main window prints them.")
                if surface.is_of(printed) else
                tr("Slices kept for the report: «{0}». File > Generate "
                   "Report of the main window prints them if you tick "
                   "them there."))
        self.statusBar().showMessage(
            text.format(surface.caption(printed)), 8000)

    def report_caption(self, figure_number: str = "") -> str:
        """What a view is of: the method and its critical result, the field
        drawn, and whether the model has changed since."""
        parts = []
        if self.search_result is not None:
            parts.append(method_name(self.active_algorithm()))
        value = self.critical_label_text()
        if value:
            parts.append("%s = %s" % (_reported_quantity(
                self.search_result, self.factor_report)[1], value))
        if self.contours.field != "fos":
            parts.append(self._field_title())
        if not self.results_are_current():
            parts.append(tr("Results of an earlier version of the model"))
        text = " · ".join(parts)
        if figure_number:
            text = tr("Figure {0}").format(figure_number) + (
                ". " + text if text else "")
        return text

    def title_block(self, figure_number: str = "", scale: str = "") -> list:
        """The rows of the title block of the run shown, without the fields
        nobody filled (``printing.title_block_rows``)."""
        from datetime import datetime

        from ogr_core.project.settings import DEFAULT_SUMMARY_TITLE
        from ogr_core.report.report_generator import STAMP_FORMAT

        from . import __version__
        from .labels import project_label, search_method_label
        from .printing import title_block_rows
        summary = self.project.settings.summary
        # the program's own title is not one somebody wrote; the project's
        # name is, or says in the reader's language that it has none
        title = summary.title
        if not title or title == DEFAULT_SUMMARY_TITLE:
            title = self.project.name
        value = self.critical_label_text()
        name = _reported_quantity(self.search_result, self.factor_report)[1]
        search = self._run_search_method
        path = getattr(self.project, "file_path", None)
        return title_block_rows(
            title=project_label(title), analysis=summary.analysis,
            author=summary.author, company=summary.company,
            figure_number=figure_number,
            method=method_name(self.active_algorithm()),
            factor="%s = %s" % (name, value) if value else "",
            search=search_method_label(search) if search is not None else "",
            scale=scale, date=datetime.now().strftime(STAMP_FORMAT),
            file=path.name if path else "",
            program="OGR Slip2D v%s" % __version__,
            note=("" if self.results_are_current() else
                  tr("Results of an earlier version of the model")))

    def _export_slice_data_csv(self) -> None:
        """The slices of the selected surface, or of the critical one, with
        the method's per-slice numbers (``interpretation.slice_rows``)."""
        from ogr_slip2d.interpretation import face_rows, slice_rows
        target = getattr(self, "_selected_result", None)
        if target is None and self.search_result is not None:
            target = self.search_result.critical
        if target is None or not getattr(target, "slices", None):
            self._info(tr("No slices available — run a compute first."))
            return
        path, _ = get_save_file_name(
            self, tr("Export Slice Data"), "CSV (*.csv)")
        if not path:
            return
        rows = slice_rows(target)
        # v0.1.468 (D357) -- the faces of Sarma's wedges go to a second file
        # beside the chosen one (the owner's decision): one row per face, a
        # table of its own, with the forces the method solved on it
        faces = face_rows(target)
        faces_path = (os.path.splitext(path)[0] + "_faces.csv"
                      if faces else None)
        try:
            import csv
            for out, table in ((path, rows), (faces_path, faces)):
                if out is None:
                    continue
                keys = list(table[0]) if table else []
                with open(out, "w", newline="", encoding="utf-8") as fh:
                    w = csv.writer(fh)
                    w.writerow(keys)
                    for r in table:
                        w.writerow(["" if r[k] is None else r[k]
                                    for k in keys])
            if faces_path is None:
                self.statusBar().showMessage(tr("Slice data exported to %s")
                                             % path, 3000)
            else:
                self.statusBar().showMessage(tr(
                    "Wedge and face data exported to %s and %s")
                    % (path, faces_path), 3000)
        except Exception as e:  # noqa: BLE001
            # v0.1.434 (D412) -- the system's text inside a translated frame:
            # it was shown alone
            from .core_messages import error_text
            QMessageBox.critical(self, tr("Error"), tr(
                "Could not write the file: %s") % error_text(e))

    def _valid_surfaces(self) -> list:
        """Every valid surface of the result on screen, the user's included,
        the search's first and in their order (v0.1.443, D401).

        What the CSV, the filter and the result table list. They read
        ``evaluations``, the search's population alone, while the canvas
        draws from ``valid()``: a surface the user drew was on the drawing
        and in none of the three, and the filter's «Showing N of M» counted
        its M without a surface the canvas can draw.
        A run without surfaces of the user gives the list of always.
        """
        from ogr_slip2d.search import all_evaluations_of
        res = self.search_result
        if not res:
            return []
        return [r for r in all_evaluations_of(res) if r.is_valid]

    def _is_users(self, evaluation) -> bool:
        from ogr_slip2d.search import is_user_surface_of
        return is_user_surface_of(self.search_result, evaluation)

    def _export_data_csv(self) -> None:
        if self.search_result is None:
            self._info(tr("No results to export."))
            return
        path, _ = get_save_file_name(
            self, tr("Export Raw Data"), "CSV (*.csv)"
        )
        if not path:
            return
        # v0.1.443 (D401) -- the valid surfaces of the run, the user's
        # included (``_valid_surfaces``), and whose each is in a last
        # column that is there only when the run analysed one of the user's,
        # as the raw data since v0.1.442: without any, the file of always.
        from ogr_slip2d.interpretation import RAW_DATA_USER_COLUMN
        marked = bool(getattr(self.search_result, "user_evaluations", None))
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write("rank,fos,method,centre_x,centre_y,radius,"
                        "x_left,x_right,iterations,converged"
                        + (f",{RAW_DATA_USER_COLUMN}" if marked else "")
                        + "\n")
                for i, r in enumerate(
                    sorted(self._valid_surfaces(), key=lambda x: x.fos)
                ):
                    sd = r.surface.to_dict()
                    whose = (("," + ("1" if self._is_users(r) else "0"))
                             if marked else "")
                    f.write(
                        f"{i+1},{r.fos:.6f},{r.method_id},"
                        f"{sd.get('centre_x', '')},{sd.get('centre_y', '')},"
                        f"{sd.get('radius', '')},{sd.get('x_left', '')},"
                        f"{sd.get('x_right', '')},{r.iterations},"
                        f"{r.converged}{whose}\n"
                    )
            self.statusBar().showMessage(tr('Saved {0}').format(path), 3000)
        except Exception as e:  # noqa: BLE001
            from .core_messages import error_text
            QMessageBox.critical(self, tr("Error"), tr(
                "Could not write the file: %s") % error_text(e))

    # ------------------------------------------------------------------
    def _raw_data_rows(self, which: str = "all") -> list:
        """Every surface analysed, valid or not, for the active method; or
        (v0.1.625, spec 012 RF-9) the one each centre is drawn by, or those
        the view shows.

        v0.1.82 — the reference's *Export Raw Data* is a different thing
        from the slice-data CSV this window already had: it is one row per
        SURFACE — centre, radius, the two slope intersection points, and
        the factor of safety **or a negative error code in its place**.
        Dropping the invalid surfaces would throw away exactly the rows
        that explain a blank patch in the contoured grid.
        """
        # v0.1.201 — ``interpretation.raw_data_rows``, whose
        # ``error_code`` is the one mapping of -120/-112/-111/-101 (the
        # agent's census reads it too).
        from ogr_slip2d.interpretation import raw_data_rows
        res = self.search_result
        if res is None:
            return []
        if which == "all":
            return raw_data_rows(res)
        if which == "per_centre":
            from ogr_slip2d.interpretation import critical_per_centre
            return raw_data_rows(res, only=critical_per_centre(res))
        # drawn beside the population: the surfaces Show GM Surfaces draws,
        # which the view of one error code does without
        minima = (getattr(res, "minima", None) or []
                  if getattr(self, "_show_minima", False)
                  and self._error_filter is None else [])
        return raw_data_rows(
            res, only=list(self.canvas.drawn_surfaces) + list(minima))

    def _export_raw_data(self) -> None:
        """Export the per-surface raw data, to a file or the clipboard."""
        if not self._raw_data_rows():
            self._info(tr("No results to export."))
            return
        # v0.1.442 (D400) -- the header of these rows, from where the rows
        # come: with a surface of the user in the run it has a seventh name.
        from ogr_slip2d.interpretation import raw_data_columns
        header = raw_data_columns(self.search_result)

        from .dialogs.raw_data_dialog import RawDataDialog
        dlg = RawDataDialog(header, self._raw_data_rows,
                            method_name(self.active_algorithm()), self,
                            centres=any(circle_cells(
                                r.surface.to_dict())[0] != "—"
                                for r in self.search_result.valid()))
        dlg.btn_copy.clicked.connect(lambda: self._copy_raw_data(dlg))
        dlg.btn_save.clicked.connect(lambda: self._save_raw_data(dlg))
        dlg.exec()
        dlg.deleteLater()

    def _copy_raw_data(self, dlg) -> None:
        from PySide6.QtWidgets import QApplication
        QApplication.clipboard().setText(dlg.text())
        self.statusBar().showMessage(
            tr("%d rows copied to the clipboard") % dlg.row_count(), 3000)

    def _save_raw_data(self, dlg) -> None:
        path, _ = get_save_file_name(
            self, tr("Export Raw Data"),
            tr("Text (*.txt);;CSV (*.csv)"), parent=dlg)
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(dlg.text("," if path.lower().endswith(".csv")
                                 else "\t") + "\n")
        except OSError as e:
            from .core_messages import error_text
            QMessageBox.critical(dlg, tr("Error"), tr(
                "Could not write the file: %s") % error_text(e))
            return
        self.statusBar().showMessage(tr('Saved {0}').format(path), 3000)
        dlg.accept()

    # ------------------------------------------------------------------
    # v0.1.22 — Line of thrust overlay
    # ------------------------------------------------------------------
    def _toggle_thrust_line(self, on: bool) -> None:
        """Show/hide the line of thrust (locus of interslice-force
        application points) for the selected surface (or the critical
        one), computed by the interslice post-processor."""
        self._thrust_visible = bool(on)
        self._redraw_thrust_line()

    def _redraw_thrust_line(self) -> None:
        from PySide6.QtGui import QColor, QPen
        from PySide6.QtWidgets import QGraphicsPathItem
        from PySide6.QtGui import QPainterPath

        scene = self.canvas.scene()
        for it in getattr(self, "_thrust_items", []):
            try:
                if it.scene() is scene:
                    scene.removeItem(it)
            except RuntimeError:     # the scene was rebuilt: the item is gone
                pass
        self._thrust_items = []
        if not getattr(self, "_thrust_visible", False):
            return
        if self._geometry_hidden:
            self._overlays_lost = True      # drawn when the model is back
            return

        target = self._query_target()
        if target is None or not target.slices:
            return
        if _SliceDataDock._is_sarma(target):
            # v0.1.467 (D357) -- said with its reason
            self.statusBar().showMessage(
                self._why_no_thrust_line("sarma"), 6000)
            return

        from ogr_slip2d.postprocess import compute_interslice_state
        # v0.1.214 (D173) -- the earthquake the method APPLIED, which the
        # result carries (``details["kh"]``/``["kv"]``); the project's may
        # have changed since the run, and the slice-data panel, which has
        # no project, reads the same thing.
        st = compute_interslice_state(target)
        if not st.ok:
            # v0.1.648 (D569) -- with its reason, the slice panel's: there
            # was always a state, which could be another than the method's
            self.statusBar().showMessage(
                self._why_no_forces(tr("There is no line of thrust to "
                                       "draw"), st)
                or tr("Line of thrust unavailable for this result"), 8000)
            return

        # v0.1.596 (D504) -- in two strokes: dashed inside the mass, as it
        # was, and dotted where it leaves it. The free ends, where E≈0 and
        # the application point is undefined, have no piece.
        from ogr_slip2d.postprocess import thrust_line_pieces, thrust_outside
        slist = list(target.slices)
        pieces = thrust_line_pieces(slist, st)
        from PySide6.QtCore import Qt
        for outside, style in ((False, Qt.PenStyle.DashLine),
                               (True, Qt.PenStyle.DotLine)):
            path, last = QPainterPath(), None
            for out, (a, b) in pieces:
                if out != outside:
                    continue
                if last != a:
                    path.moveTo(*a)
                path.lineTo(*b)
                last = b
            if path.isEmpty():
                continue
            item = QGraphicsPathItem(path)
            pen = QPen(QColor("#9400d3"), 0)
            pen.setCosmetic(True)
            pen.setWidthF(2.0)
            pen.setStyle(style)
            item.setPen(pen)
            item.setZValue(60)
            scene.addItem(item)
            self._thrust_items.append(item)
        from ogr_gui.labels import method_name
        msg = tr("Line of thrust — %s") % method_name(target.method_id)
        if st.e_max > 0 and st.relative_closure > 0.02:
            # v0.1.648 (D569) -- a method that resolves these forces is no
            # moment-only method: what is left is its iteration's
            msg += (tr("  (the iteration of the method leaves {0:.1f} % of "
                       "the largest E at the end)").format(
                           st.relative_closure * 100)
                    if _SliceDataDock.solves_interslice(target) else
                    tr("  (closure %.1f%%: moment-only method)") % (
                        st.relative_closure * 100))
        faces = sum(thrust_outside(slist, st))
        if faces:
            msg += ". " + tr(
                "Dotted outside the mass ({0} of {1} faces): {2}").format(faces, len(slist) - 1,
                              self._why_thrust_outside(target.method_id))
        self.statusBar().showMessage(msg, 10000 if faces else 4000)

    @staticmethod
    def _why_no_forces(what: str, st) -> str:
        """``what`` is missing, and why, for a method that resolves the
        forces between slices and left some that do not balance
        (``InterSliceState.reason``); empty for any other state (v0.1.648,
        D569)."""
        if st.ok or not st.reason:
            return ""
        return tr("{0}: {1}. Those the method left on this surface do not "
                  "balance over the whole mass; another method may give "
                  "them.").format(what, tr(st.reason))

    @staticmethod
    def _why_no_thrust_line(mid) -> str:
        """Why method ``mid`` has no line of thrust, wherever it is said:
        on the grey entry and on the status bar.

        v0.1.606 (D509) -- the entry gave every method the reason of those
        that assume the interslice forces away. Sarma's method solves them,
        and the panel of the wedge shows them; what it does not give is
        where they act. Its own reason, of v0.1.467, was only said by the
        overlay, which the grey entry does not let anyone turn on."""
        if mid == "sarma":
            return tr(
                "The line of thrust is not computed for Sarma's method: it "
                "balances the forces of each wedge, not their moments, so "
                "where the forces act on a face is not part of its "
                "solution.")
        return tr(
            "The line of thrust is only defined for methods that "
            "resolve the interslice forces (Spencer, GLE/"
            "Morgenstern-Price, Lowe-Karafiath, Corps of Engineers, "
            "generalized Janbu).")

    @staticmethod
    def _why_thrust_outside(mid) -> str:
        """Why a line of thrust can leave the mass with this method
        (v0.1.596, D504; ``postprocess.thrust_outside`` has the sources)."""
        if mid in ("spencer", "gle_morgenstern_price"):
            return tr("a sign of tension there.")
        if mid == "janbu_generalized":
            return tr("it is the line its forces give, not the one the "
                      "method assumes.")
        return tr("this method does not give where the interslice forces "
                  "act.")

    def _set_surface_mode(self, mode: str) -> None:
        """Switch the surface display mode (Data menu) and redraw.

        v0.1.20 — ``mode`` is one of ``"global_min"`` (critical surface
        only), ``"minimum"`` (top-N lowest-FoS surfaces), or ``"all"``
        (every valid surface, drawn faint behind the critical one). The
        FoS heatmap is unaffected and continues to reflect the active
        method.
        """
        if mode not in ("global_min", "minimum", "all"):
            return
        self._surface_mode = mode
        self._refresh_canvas_with_highlights()
        shown = getattr(self.canvas, "last_surface_count", 0)
        labels = {
            "global_min": tr("Global minimum surface"),
            "minimum": tr("Minimum surface at each grid centre — %d shown"),
            "all": tr("All valid surfaces — %d shown"),
        }
        text = labels[mode]
        self.statusBar().showMessage(
            text if mode == "global_min" else text % shown, 4000)

    def _toggle_slices(self, on: bool) -> None:
        """Show/hide slice subdivision lines.

        v0.1.12 — uses the SELECTED surface (or critical if none
        selected) instead of always showing the critical one.
        Updates when the user clicks another surface in the list.

        v0.1.83 — and it CREATES the Query when there is none, which is
        the reference's documented shortcut. Falling back to the critical
        surface without creating it drew the right slices but left the
        query list empty, so the surface was not marked as queried and
        Delete Query answered "no queries to delete" straight after.
        """
        self._slices_visible = bool(on)
        if self._slices_visible:
            self._ensure_a_query()
        self._redraw_slices_for_selected()

    def _target_of_the_method(self):
        """The surface the Query options act on, if the method shown solved
        it; its critical one otherwise. A Query outlives a change of method,
        and what names the method beside the number cannot take one's number
        with the other's name."""
        target, res = self._query_target(), self.search_result
        if (target is None or res is None or getattr(
                target, "method_id", None) == getattr(res, "method_id", None)):
            return target
        return res.critical

    def _query_target(self):
        """The surface the Query options act on.

        In order: what the user last clicked, then the most recent Query,
        then the Global Minimum — the reference's documented fallback, so
        an option never simply refuses to do anything.
        """
        target = getattr(self, "_selected_result", None)
        if target is not None:
            return target
        qs = self._queries()
        if qs:
            return qs[-1]
        res = self.search_result
        return res.critical if res is not None else None

    def _slice_surfaces(self) -> list:
        """Every surface whose slices Show Slices must draw.

        v0.1.87 — all the Queries, not one of them. The reference is
        explicit: "Show Slices operates on a per view basis, and applies
        to ALL QUERIES IN THE CURRENT VIEW, if more than one Query exists
        in a given view". Drawing only the last one made the option
        contradict the feature it depends on, now that v0.1.86 lets a
        user hold several.
        """
        out = list(self._queries())
        if not out:
            target = self._query_target()
            if target is not None:
                out = [target]
        return [t for t in out if getattr(t, "slices", None)]

    def _redraw_slices_for_selected(self) -> None:
        """Redraw the slice lines for every queried surface."""
        from PySide6.QtGui import QColor, QPen
        from PySide6.QtWidgets import QGraphicsLineItem

        scene = self.canvas.scene()
        # Always remove old slice lines
        for item in list(scene.items()):
            if getattr(item, "_is_slice_line", False):
                scene.removeItem(item)
        if not self._slices_visible:
            return
        if self._geometry_hidden:
            self._overlays_lost = True      # drawn when the model is back
            return

        pen = QPen(QColor("#e63946"), 0.8)
        pen.setCosmetic(True)
        for target in self._slice_surfaces():
            faces = getattr(target.slices, "faces", None)
            if faces:
                # v0.1.464 (D357) -- Sarma's wedges: their inclined faces.
                # The rest of what Interpret draws of a wedge (its forces,
                # its free body) comes in v0.1.467.
                for f in faces:
                    if f.length <= 0.0:
                        continue
                    line = QGraphicsLineItem(f.x_base, f.y_base, f.x_top,
                                             f.y_top)
                    line.setPen(pen)
                    line._is_slice_line = True
                    line.setZValue(6.5)
                    scene.addItem(line)
                continue
            for s in target.slices:
                top_y = s.top_y_left
                bot_y = s.base_y_left
                line = QGraphicsLineItem(s.base_x_left, bot_y,
                                         s.base_x_left, top_y)
                line.setPen(pen)
                line._is_slice_line = True
                line.setZValue(6.5)
                scene.addItem(line)

    # ------------------------------------------------------------------
    # v0.1.87 — the selected slice, drawn
    #
    # The reference: "Click on any slice, and the data for the slice will
    # be displayed in the dialog. Force arrows will also be displayed on
    # the slice, representing the various forces acting on the slice, such
    # as slice weight, interslice forces and base forces."
    #
    # The arrows are scaled against the LARGEST force on this slice, not
    # against an absolute length: a 9 kN slice at the toe and a 300 kN one
    # mid-slope must both be readable, and only a relative scale does
    # that. It is a diagram of directions and proportions, not a
    # measurement — the numbers are in the panel beside it.
    # ------------------------------------------------------------------
    # ------------------------------------------------------------------
    def _zoom_to_current_slice(self) -> None:
        """Centre the view on the slice the panel is showing.

        Reuses ``CanvasView.zoom_to_point``, which already preserves the
        upward y of the model — a zoom written here would have had to
        rediscover that the hard way. The half-width is the slice's own
        size, so the slice fills the view with a little of its
        surroundings rather than becoming a single point.
        """
        s, _res = self.slice_dock.current()
        if s is None:
            return
        ring = getattr(s, "polygon", None)
        if ring:
            # v0.1.467 (D357) -- a wedge is framed by its polygon
            xs = [p[0] for p in ring]
            ys = [p[1] for p in ring]
            span = max(max(xs) - min(xs), max(ys) - min(ys))
            self.canvas.zoom_to_point(0.5 * (min(xs) + max(xs)),
                                      0.5 * (min(ys) + max(ys)),
                                      half_width=max(span, 1e-6) * 1.2)
            return
        x = 0.5 * (s.base_x_left + s.base_x_right)
        y = 0.5 * (0.5 * (s.base_y_left + s.base_y_right)
                   + 0.5 * (s.top_y_left + s.top_y_right))
        span = max(s.width, abs(s.top_y_left - s.base_y_left),
                   abs(s.top_y_right - s.base_y_right))
        self.canvas.zoom_to_point(x, y, half_width=max(span, 1e-6) * 2.0)

    def _set_geometry_hidden(self, hidden: bool) -> None:
        """Show only the slice, its forces and its slip surface, for a
        capture — and put it all back.

        v0.1.639 (D563) — a state of the canvas (``CanvasView.result_only``)
        and not eleven Display Options turned off and put back: what had no
        option of its own (loads, limits, focus objects, annotations, the
        centres) stayed in the capture, and an option changed meanwhile was
        lost on the way back. The options are the user's, and this does not
        touch them.
        """
        self.canvas.result_only = bool(hidden)
        # the scene again, without the model or with it; the result after
        self.canvas.refresh_scene()
        self._refresh_canvas_with_highlights()
        if self.legend.corner() is not None:
            self._place_legend()    # clear of the ruler, or of none

    @property
    def _geometry_hidden(self) -> bool:
        return self.canvas.result_only

    def _surface_alone(self):
        """The surface Hide Geometry leaves: the one of the slice in the
        panel, or with no slice there the one the Query options act on, so
        the view is never an empty sheet."""
        dock = getattr(self, "slice_dock", None)    # not while it is built
        shown = dock.current()[1] if dock is not None else None
        return shown if shown is not None else self._query_target()

    def _clear_slice_highlight(self) -> None:
        scene = self.canvas.scene()
        for item in list(scene.items()):
            if getattr(item, "_is_slice_highlight", False):
                scene.removeItem(item)

    def _highlight_slice(self, s, result=None) -> None:
        from PySide6.QtGui import QBrush, QColor, QPen, QPolygonF
        from PySide6.QtCore import QPointF
        from PySide6.QtWidgets import (
            QGraphicsLineItem, QGraphicsPolygonItem,
        )

        self._clear_slice_highlight()
        scene = self.canvas.scene()

        ring = getattr(s, "polygon", None)
        if ring:
            # v0.1.464 (D357) -- a wedge of Sarma's: its own polygon
            poly = QPolygonF([QPointF(x, y) for x, y in ring])
        else:
            poly = QPolygonF([
                QPointF(s.base_x_left, s.base_y_left),
                QPointF(s.base_x_right, s.base_y_right),
                QPointF(s.base_x_right, s.top_y_right),
                QPointF(s.base_x_left, s.top_y_left),
            ])
        body = QGraphicsPolygonItem(poly)
        body.setBrush(QBrush(QColor(255, 200, 0, 90)))
        pen = QPen(QColor("#e67e22"), 1.6); pen.setCosmetic(True)
        body.setPen(pen)
        body.setZValue(7.0)
        body._is_slice_highlight = True
        scene.addItem(body)

        # v0.1.467 (D357) -- a wedge of Sarma's: the forces the method
        # solved on it, each where Interpret draws it (the points are a
        # convention: the method balances forces, not moments)
        wedge = _wedge_highlight_arrows(s, result) if ring else None
        if wedge is not None:
            self._draw_highlight_arrows(scene, wedge)
            return
        if ring:
            # a wedge whose forces could not be recovered: its polygon, and
            # no arrows of a vertical slice it is not
            return

        # Forces, as (dx, dy) from the point they act on.
        idx = getattr(s, "index", None)
        W = float(getattr(s, "weight", 0.0) or 0.0)
        N = _per_slice(result, "base_normal_force", idx) or 0.0
        T = _per_slice(result, "base_shear_force", idx) or 0.0
        alpha = float(getattr(s, "base_angle", 0.0) or 0.0)
        xc = 0.5 * (s.base_x_left + s.base_x_right)
        y_base = 0.5 * (s.base_y_left + s.base_y_right)
        y_top = 0.5 * (s.top_y_left + s.top_y_right)

        # v0.1.91 — the interslice forces join the scale. They are of the
        # same order as the weight, so leaving them out made every other
        # arrow shrink to nothing the moment they were drawn.
        _st = _SliceDataDock._inter_state(result)
        _inter_mags = []
        if _st is not None and idx is not None:
            for _arr in (getattr(_st, "E", []), getattr(_st, "X", [])):
                for _k in (idx, idx + 1):
                    if _arr and 0 <= _k < len(_arr):
                        _inter_mags.append(abs(_arr[_k]))
        biggest = max(abs(W), abs(N), abs(T), *_inter_mags, 1e-9)
        span = max(s.width, abs(y_top - y_base), 1e-9)
        unit = span / biggest      # scene units per kN

        arrows = [
            # Weight: from the centroid, straight down.
            (xc, 0.5 * (y_base + y_top), 0.0, -W * unit, "#2c3e50"),
            # Base normal: perpendicular to the base, into the mass.
            (xc, y_base, -N * unit * math.sin(alpha),
             N * unit * math.cos(alpha), "#2980b9"),
            # Base shear: along the base, resisting the movement.
            (xc, y_base, -T * unit * math.cos(alpha),
             -T * unit * math.sin(alpha), "#c0392b"),
        ]

        # v0.1.91 — the interslice forces on the two vertical faces, drawn
        # ONLY when the method actually solved them. The test is the datum
        # the method published, not a list of method names: Spencer, GLE
        # and Lowe-Karafiath carry ``boundary_ratios``; Bishop, Janbu and
        # Ordinary never form them. Drawing an arrow for those would be
        # drawing an assumption of the solver as if it were a result —
        # the same mistake v0.1.82 removed from the line of thrust. The
        # panel says so in words instead.
        st = _SliceDataDock._inter_state(result)
        if st is not None and idx is not None:
            E = getattr(st, "E", []) or []
            X = getattr(st, "X", []) or []
            for side, x_face in ((0, s.base_x_left), (1, s.base_x_right)):
                k = idx + side
                if not (0 <= k < len(E) and k < len(X)):
                    continue
                y_face = 0.5 * ((s.base_y_left + s.top_y_left) if side == 0
                                else (s.base_y_right + s.top_y_right))
                # E is horizontal, X vertical; both scaled like the rest.
                arrows.append((x_face, y_face, E[k] * unit, 0.0, "#8e44ad"))
                arrows.append((x_face, y_face, 0.0, X[k] * unit, "#16a085"))
        self._draw_highlight_arrows(scene, arrows)

    def _draw_highlight_arrows(self, scene, arrows) -> None:
        """Arrows ``(x0, y0, dx, dy, colour)`` in scene units, each with
        its two barbs, as highlight items."""
        from PySide6.QtGui import QColor, QPen
        from PySide6.QtWidgets import QGraphicsLineItem
        from ogr_gui.canvas.inks import ArrowsEdge
        segments = []
        for x0, y0, dx, dy, colour in arrows:
            if abs(dx) < 1e-12 and abs(dy) < 1e-12:
                continue
            apen = QPen(QColor(colour), 1.4); apen.setCosmetic(True)
            shaft = QGraphicsLineItem(x0, y0, x0 + dx, y0 + dy)
            shaft.setPen(apen); shaft.setZValue(7.5)
            shaft._is_slice_highlight = True
            scene.addItem(shaft)
            segments.append((x0, y0, x0 + dx, y0 + dy))
            # Arrow head: two short strokes at the tip, 25° either side.
            mag = math.hypot(dx, dy)
            head = 0.18 * mag
            ang = math.atan2(dy, dx)
            for sgn in (+1, -1):
                a = ang + math.pi + sgn * math.radians(25.0)
                barb = QGraphicsLineItem(
                    x0 + dx, y0 + dy,
                    x0 + dx + head * math.cos(a),
                    y0 + dy + head * math.sin(a))
                barb.setPen(apen); barb.setZValue(7.5)
                barb._is_slice_highlight = True
                scene.addItem(barb)
                line = barb.line()
                segments.append((line.x1(), line.y1(), line.x2(), line.y2()))
        if segments:
            # v0.1.644 (D578), and in both themes since v0.1.646
            edge = ArrowsEdge(segments, 1.4)
            edge.setZValue(7.45)
            edge._is_slice_highlight = True
            scene.addItem(edge)

    def _query_slice(self) -> None:
        """Activate click-to-pick mode for slice interrogation.

        v0.1.12 — opens the slice data dock; clicking on any slice of the
        selected surface shows that slice's full property set in it.
        v0.1.420 (D360) — a mode: ``_on_scene_clicked`` hands it the clicks
        while it is on, and Esc, its menu entry or another query end it.
        """
        if not self.search_result:
            self._info(tr("No results to query."))
            return
        # v0.1.82 — the same target the rest of the Query menu uses, so
        # Show Slices, Query Slice Data and the thrust line can never end
        # up interrogating three different surfaces.
        # v0.1.83 — and it becomes a real Query, as the reference does.
        self._ensure_a_query()
        target = self._query_target()
        if target is None or not target.slices:
            self._info(tr("No slices available — run a compute first."))
            return

        # Make sure slices are visible so the user has something to click
        if not getattr(self, "_slices_visible", False):
            self._act_show_slices.setChecked(True)

        self._leave_drawing_tool()
        self._query_slice_target = target
        self.slice_dock.show()
        self.slice_dock.raise_()
        self._slice_query_active = True
        self._tick_slice_query(True)
        self.statusBar().showMessage(
            tr("Click on any slice to view its properties (Esc to exit)."),
            8000,
        )
        if not hasattr(self.canvas, "scene_clicked"):
            # No signal (a stub canvas in a test): show a slice anyway
            # rather than leaving the panel empty.
            mid = len(target.slices) // 2
            self._show_slice(target.slices[mid], target)

    # ------------------------------------------------------------------
    # v0.1.420 (D360) -- the slice query as a mode
    def _tick_slice_query(self, on: bool) -> None:
        act = getattr(self, "_act_query_slice", None)
        if act is not None and act.isChecked() != on:
            act.blockSignals(True)
            act.setChecked(on)
            act.blockSignals(False)

    def _on_query_slice_toggled(self, on: bool) -> None:
        if on:
            self._query_slice()
            # with nothing to query it says why and stays off
            self._tick_slice_query(self._slice_query_active)
        else:
            self._leave_slice_query()

    def _leave_slice_query(self) -> None:
        """Leave Query Slice Data, saying so; nothing when it is off."""
        if not self._slice_query_active:
            return
        self._slice_query_active = False
        self._tick_slice_query(False)
        self.statusBar().showMessage(tr("Slice query ended."), 3000)

    def _leave_query_modes(self) -> None:
        """Esc: leave Add Query or Query Slice Data, whichever is on, from
        the window or from the canvas (which takes Esc when focused)."""
        if getattr(self, "_query_pick_mode", False):
            self._query_pick_mode = False
            self._clear_query_label()
            self._refresh_canvas_with_highlights()
            self.statusBar().showMessage(tr("Add Query cancelled"), 3000)
        else:
            self._leave_slice_query()

    def _on_tool_mode(self, mode) -> None:
        """Measure and Dimension are other queries: they end this one."""
        from .canvas import ToolMode
        if mode != ToolMode.SELECT:
            self._leave_slice_query()

    def _on_scene_clicked(self, x: float, y: float) -> None:
        if (self._slice_query_active
                and not getattr(self, "_query_pick_mode", False)):
            self._on_canvas_click_for_query(x, y)
        else:
            self._on_canvas_click_default(x, y)

    def _on_canvas_click_for_query(self, x: float, y: float) -> None:
        """Pick the slice containing the clicked x and show its data.

        v0.1.87 — searches every queried surface, not just the one Query
        Slice Data was opened on, so with two Queries on screen the click
        interrogates the slice the user actually pointed at. The vertical
        distance decides between two surfaces that overlap in x.
        """
        candidates = self._slice_surfaces()
        target = getattr(self, "_query_slice_target", None)
        # v0.1.408 (D383) — by identity: ``in`` falls back to the
        # dataclass ``==``, which compares the slices of two results field
        # by field, and a spilled population reads them from disk for it
        if target is not None and not any(c is target for c in candidates):
            candidates = [target] + candidates
        best, best_d = None, float("inf")
        for res in candidates:
            for s in res.slices or []:
                ring = getattr(s, "polygon", None)
                if ring:
                    # v0.1.467 (D357) -- a wedge of Sarma's is its polygon:
                    # a click above an inclined face is in the wedge beyond
                    # it, which the column of the base would not say
                    d = _ring_distance(ring, x, y)
                    # outside every polygon (a click just above the ground),
                    # the nearest among those whose extent covers x, not
                    # their base (the review of v0.1.467: the base's picked a
                    # wedge 35 m away)
                    xs = [p[0] for p in ring]
                    if d > 0.0 and not (min(xs) <= x <= max(xs)):
                        continue
                    if d < best_d:
                        best, best_d = (s, res), d
                    continue
                if not (s.base_x_left <= x <= s.base_x_right):
                    continue
                lo = min(s.base_y_left, s.base_y_right)
                hi = max(s.top_y_left, s.top_y_right)
                d = 0.0 if lo <= y <= hi else min(abs(y - lo), abs(y - hi))
                if d < best_d:
                    best, best_d = (s, res), d
        if best is None:
            self.statusBar().showMessage(
                tr("Click was outside the slice range."), 3000)
            return
        s, res = best
        self._query_slice_target = res
        self._show_slice(s, res)
        self.slice_dock.raise_()
        self._say_slice(s, res)

    def _show_slice(self, s, res) -> None:
        """Slice ``s`` of ``res`` in the panel and marked on the canvas with
        its forces, always the two (spec 012, RF-2). The clicks on a surface
        gave the panel its first slice WITHOUT the result, and every row of
        the method read «—»."""
        self.slice_dock.show_slice(s, res)
        if self._geometry_hidden and res is not self.canvas.alone:
            self._refresh_canvas_with_highlights()  # of another surface
        else:
            self._highlight_slice(s, res)

    def _step_slice(self, step: int) -> None:
        """The slice beside the one shown, from the panel's ◀ and ▶."""
        s = self.slice_dock.neighbour(step)
        if s is None:
            return
        _old, res = self.slice_dock.current()
        self._show_slice(s, res)
        self._say_slice(s, res)

    def _say_slice(self, s, res) -> None:
        """Which slice the panel shows, on the status bar."""
        ring = getattr(s, "polygon", None)
        if ring:
            xs = [p[0] for p in ring]
            self.statusBar().showMessage(
                tr("Wedge %d of %d — x from %.2f to %.2f")
                % (s.index + 1, len(res.slices), min(xs), max(xs)), 4000)
            return
        self.statusBar().showMessage(
            tr("Slice %d of %d — x from %.2f to %.2f")
            % (s.index + 1, len(res.slices), s.base_x_left, s.base_x_right),
            4000,
        )

    def _show_values_along(self) -> None:
        """Show slice-base quantities (σn, τ, u, α) along the critical
        surface as a chart. v0.1.15 — real implementation."""
        # v0.1.420 (D360) -- another query ends the slice query
        self._leave_slice_query()
        target = getattr(self, "_selected_result", None)
        if target is None and self.search_result and self.search_result.critical:
            target = self.search_result.critical
        if target is None or not target.slices:
            self._info(tr("No slices available — run a compute first."))
            return
        # v0.1.201 — the METHOD's numbers (``interpretation.slice_rows``):
        # N / l from its base normal force and its shear strength. This
        # recomputed sigma'n = W cos(alpha) / b - u, which is no method's
        # answer — not even the Ordinary method's, whose N / l divides by
        # the base length, b / cos(alpha).
        from ogr_slip2d.interpretation import slice_rows
        rows = slice_rows(target)
        xs = [r["x_centre"] for r in rows]
        sn = [r["sigma_n_eff"] if r["sigma_n_eff"] is not None else math.nan
              for r in rows]
        tau = [r["tau_f"] if r["tau_f"] is not None else math.nan
               for r in rows]
        u = [r["pore_pressure"] for r in rows]
        alpha = [r["base_angle_deg"] for r in rows]
        # v0.1.434 (review) -- one list of names for the chart and for the
        # table it falls back on, which wrote its own («σnef», «τavail»)
        series = [
            ("σ'ₙ (kPa)", sn),
            (tr("τ avail. (kPa)"), tau),
            ("u (kPa)", u),
            ("α (°)", alpha),
        ]
        # Chart in a dialog
        try:
            from .dialogs.chart_dialogs import MultiLineDialog
            from ogr_ui.xy_chart import keep_chart
            keep_chart(self, MultiLineDialog(
                xs,
                series=series,
                xlabel=tr("x along surface (m)"),
                title=(tr('Values along surface (ODF={0:.3f})')
                       if self._factored_view() else
                       tr('Values along surface (FoS={0:.3f})')).format(target.fos),
                parent=self,
            ))
        except Exception:  # noqa: BLE001
            # v0.1.70 — this caught only ImportError, so when the chart
            # itself was broken the option raised out of the window
            # instead of falling back. The fallback is the point: the
            # numbers are what the user asked for, the chart is how they
            # are shown.
            # v0.1.433 (D411) -- through tr(): the heading was English
            html = "<b>%s</b><br><pre>" % tr("Values along critical surface")
            columns = [("x (m)", xs, ".2f")] + [
                (name, values, ".1f" if values is alpha else ".2f")
                for name, values in series]
            html += " ".join("%14s" % name for name, _v, _f in columns) + "<br>"
            for i in range(len(xs)):
                html += " ".join(format(values[i], "14" + spec)
                                 for _n, values, spec in columns) + "<br>"
            html += "</pre>"
            self._info(html)

    # -- v0.1.624 (spec 012, RF-4): the values on the surface itself -----
    def _values_on_surface(self) -> None:
        """Query > Draw Values on Surface."""
        from .dialogs.surface_values_dialog import SurfaceValuesDialog
        self._leave_slice_query()
        if not self._slice_surfaces():
            self.statusBar().showMessage(tr("No results to query."), 4000)
            return
        if self._surface_values_dialog is None:
            dlg = SurfaceValuesDialog(self._surface_values,
                                      self._metres_per_pixel, self)
            dlg.changed.connect(self._set_surface_values)
            self._surface_values_dialog = dlg
        self._surface_values_dialog.show()
        self._surface_values_dialog.raise_()

    def _set_surface_values(self, spec) -> None:
        self._surface_values = spec
        self._draw_surface_values()

    def _metres_per_pixel(self) -> float:
        return 1.0 / (abs(self.canvas.transform().m11()) or 1.0)

    def _on_view_scaled(self) -> None:
        """A size asked in pixels is one at every zoom."""
        from .surface_values import PIXELS
        spec = self._surface_values
        if spec is not None and spec.size_unit == PIXELS:
            self._draw_surface_values()

    def _draw_surface_values(self, on_paper: bool = False) -> None:
        """The diagram on every surface Show Slices draws the slices of (the
        Queries, or the one the Query options act on), all to one scale; not
        while the geometry is hidden, a view of the slice alone."""
        from . import surface_values as V
        scene = self.canvas.scene()
        for item in list(scene.items()):
            if getattr(item, "_is_surface_value", False):
                scene.removeItem(item)
        spec = self._surface_values
        if spec is None or self._geometry_hidden:
            return
        shown = [(res, V.values(res, spec.quantity))
                 for res in self._slice_surfaces()]
        top = V.largest([vals for _res, vals in shown])
        size = spec.size * (self._metres_per_pixel()
                            if spec.size_unit == V.PIXELS else 1.0)
        for res, vals in shown:
            for item in V.diagram_items(
                    V.diagram(res, spec, vals, top, size),
                    V.quantity_label(spec.quantity),
                    res.slices[0].base_x_left, spec,
                    "light" if on_paper else None):
                item._is_surface_value = True
                scene.addItem(item)
        if self._surface_values_dialog is not None:
            self._surface_values_dialog.set_note(
                "" if top > 0.0 else
                tr("This surface has no value of it to draw."))

    def _filter_surfaces(self) -> None:
        """Restrict which surfaces Minimum / All Surfaces draw.

        v0.1.82 — until now this dialog computed ``self._fos_filter`` and
        **nothing read it**: the user set a filter, was told it was
        active, and the canvas went on drawing every surface. Both
        documented forms of filtering are offered — a factor-of-safety
        range, and the N lowest — and the *Apply* button refreshes without
        closing, because choosing a threshold is something you do by
        looking at the result.
        """
        if not self.search_result:
            return
        # v0.1.443 (D401) -- what the canvas draws (``_valid_surfaces``)
        valid = self._valid_surfaces()
        if not valid:
            self._info(tr("No valid surfaces."))
            return
        from PySide6.QtWidgets import (
            QCheckBox, QComboBox, QDialog, QDialogButtonBox,
            QFormLayout, QLabel, QSpinBox, QVBoxLayout,
        )
        lo_all = min(r.fos for r in valid)
        hi_all = max(r.fos for r in valid)
        dlg = QDialog(self)
        dlg.setWindowTitle(tr("Filter Surfaces"))
        dlg.resize(380, 280)
        v = QVBoxLayout(dlg)
        form = QFormLayout()
        chk_range = QCheckBox(tr("By factor of safety"))
        chk_range.setChecked(True)
        form.addRow("", chk_range)
        fos_lo = NumberBox()
        fos_lo.setRange(0.0, 1000.0); fos_lo.setDecimals(3)
        fos_lo.setValue(lo_all)
        fos_hi = NumberBox()
        fos_hi.setRange(0.0, 1000.0); fos_hi.setDecimals(3)
        fos_hi.setValue(hi_all)
        form.addRow(tr("Minimum:"), fos_lo)
        form.addRow(tr("Maximum:"), fos_hi)
        chk_n = QCheckBox(tr("Only the N lowest"))
        form.addRow("", chk_n)
        sp_n = QSpinBox()
        sp_n.setRange(1, 100000)
        sp_n.setValue(min(10, len(valid)))
        form.addRow(tr("Number of surfaces:"), sp_n)
        # The reference's "Surfaces With Error Code": show ONLY the
        # invalid surfaces of one kind, drawn in purple, with the valid
        # ones hidden. It is how a blank patch in the contoured grid gets
        # diagnosed — which surfaces failed there, and why.
        reasons = self._invalid_reasons()
        chk_err = QCheckBox(tr("Surfaces with error code"))
        chk_err.setEnabled(bool(reasons))
        form.addRow("", chk_err)
        cbo_err = QComboBox()
        for why, n in reasons:
            cbo_err.addItem(f"{why} ({n})", why)
        cbo_err.setEnabled(bool(reasons))
        if not reasons:
            cbo_err.addItem(self._no_reason_text())
        form.addRow(tr("Error code:"), cbo_err)
        v.addLayout(form)
        info = QLabel()
        v.addWidget(info)

        def collect():
            lo = fos_lo.value() if chk_range.isChecked() else None
            hi = fos_hi.value() if chk_range.isChecked() else None
            n = sp_n.value() if chk_n.isChecked() else None
            return None if (lo is None and hi is None and n is None) \
                else (lo, hi, n)

        def collect_err():
            return (cbo_err.currentData()
                    if (chk_err.isChecked() and reasons) else None)

        def apply_now():
            self._fos_filter = collect()
            self._error_filter = collect_err()
            self._refresh_canvas_with_highlights()
            info.setText(tr("Showing %d of %d surfaces.") % (
                getattr(self.canvas, "last_surface_count", 0), len(valid)))

        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel
                              | QDialogButtonBox.Apply | QDialogButtonBox.Reset)
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        bb.button(QDialogButtonBox.Apply).clicked.connect(apply_now)

        previous = getattr(self, "_fos_filter", None)
        previous_err = getattr(self, "_error_filter", None)

        def reset_now():
            self._fos_filter = None
            self._error_filter = None
            chk_range.setChecked(False)
            chk_n.setChecked(False)
            chk_err.setChecked(False)
            self._refresh_canvas_with_highlights()
            info.setText(tr("Showing %d of %d surfaces.") % (
                getattr(self.canvas, "last_surface_count", 0), len(valid)))

        bb.button(QDialogButtonBox.Reset).clicked.connect(reset_now)
        v.addWidget(bb)
        apply_now()
        if dlg.exec() != QDialog.Accepted:
            # Cancel means cancel, including the effect of Apply.
            self._fos_filter = previous
            self._error_filter = previous_err
            self._refresh_canvas_with_highlights()
            return
        self._fos_filter = collect()
        self._error_filter = collect_err()
        self._refresh_canvas_with_highlights()
        shown = getattr(self.canvas, "last_surface_count", 0)
        self.statusBar().showMessage(
            tr("Filter active — %d of %d surfaces shown. The global "
               "minimum is always kept.") % (shown, len(valid)), 6000)

    # v0.1.15 — additional queries the reference offers
    def _free_body_diagram(self) -> None:
        """The free body of a slice: the slice with every force on it, and
        the polygon the forces make (``free_body_chart``, v0.1.595, D503).

            W  — slice weight (at the centroid), with the vertical loads
            kv·W, kh·W — the seismic forces the method applied
            Pw, Hw — ponded water on the top; horizontal water forces
            N  — total base normal computed by the equilibrium march
            S  — mobilised base shear (method-consistent, at FoS)
            U  — pore-water resultant on the base (u·l), part of N
            Z_L, Z_R — resultants of E and X on each face, at the
                line-of-thrust application heights
            T  — the support force the method applied to the slice
                (v0.1.221, D212), on its line of action

        v0.1.22 — vectors come from the interslice post-processor
        (``ogr_slip2d.postprocess``), not from single-slice statics, so
        the diagram is consistent with the selected method's FoS.
        """
        # v0.1.420 (D360) -- another query ends the slice query
        self._leave_slice_query()
        target = getattr(self, "_selected_result", None)
        if target is None and self.search_result and self.search_result.critical:
            target = self.search_result.critical
        if target is None or not target.slices:
            self._info(tr("No slices available."))
            return
        from PySide6.QtWidgets import QInputDialog
        sarma = _SliceDataDock._is_sarma(target)
        if sarma:
            # v0.1.467 -- whether there is anything to draw, said before the
            # number is asked, with the reason that is true
            if not getattr(target.slices, "faces", None):
                self.statusBar().showMessage(tr(
                    "This result of Sarma's method has no wedges to draw: it "
                    "was computed on vertical slices handed to it as such."),
                    6000)
                return
            if _wedge_forces(target) is None:
                self.statusBar().showMessage(tr(
                    "The forces on the wedges of this result could not be "
                    "recovered, so there is no free body diagram to draw."),
                    6000)
                return
        else:
            # v0.1.214 (D173) -- the earthquake the method APPLIED, which the
            # result carries (``details["kh"]``/``["kv"]``); the project's may
            # have changed since the run, and the slice-data panel, which has
            # no project, reads the same thing.
            from ogr_slip2d.postprocess import compute_interslice_state
            st = compute_interslice_state(target)
            # v0.1.648 (D569) -- and where the method left forces that do not
            # balance, no diagram: it drew another state
            why = self._why_no_forces(
                tr("There is no free body diagram to draw"), st)
            if why:
                self.statusBar().showMessage(why, 8000)
                return
        # v0.1.420 (D360) -- asked and shown from 1, as every slice number
        # the reader sees; ``idx`` is the engine's, from 0
        number, ok = QInputDialog.getInt(
            self, tr("Free Body Diagram"),
            tr("Wedge number:") if sarma else tr("Slice number:"),
            len(target.slices) // 2 + 1, 1, len(target.slices),
        )
        if not ok:
            return
        idx = number - 1
        try:
            import matplotlib
            matplotlib.use("QtAgg", force=False)
            import matplotlib.backends.backend_qtagg  # noqa: F401
        except ImportError:
            self._info(tr("matplotlib not installed."))
            return

        # v0.1.467 (D357) -- a wedge of Sarma's: its own diagram, with the
        # forces the method solved on its inclined faces
        if sarma:
            forces = _wedge_forces(target)
            if forces is None or not (0 <= idx < len(forces)):
                self.statusBar().showMessage(tr(
                    "The forces on the wedges of this result could not be "
                    "recovered, so there is no free body diagram to draw."),
                    6000)
                return
            return self._wedge_free_body_diagram(target, idx, forces[idx])

        from ogr_gui.free_body_chart import free_body_figure, show_free_body
        from ogr_slip2d.postprocess import slice_forces_drawn, thrust_outside
        s = list(target.slices)[idx]
        ring = [(s.base_x_left, s.base_y_left), (s.base_x_right, s.base_y_right),
                (s.base_x_right, s.top_y_right), (s.base_x_left, s.top_y_left)]
        # Interslice forces are drawn at the heights of the line of thrust
        thrust = ([(s.base_x_left, st.y_thrust[idx]),
                   (s.base_x_right, st.y_thrust[idx + 1])] if st.ok else None)
        # v0.1.595 (D503) -- the note on a line of its own: on the title's
        # line both were cut
        note = ""
        if st.ok and st.e_max > 0 and st.relative_closure > 0.02:
            note = (tr("the iteration of the method leaves {0:.1f} % of the "
                       "largest E at the last slice")
                    if _SliceDataDock.solves_interslice(target) else
                    tr("closure |E_n|/max|E| = {0:.1f} % — expected for "
                       "moment-only methods")).format(
                           st.relative_closure * 100)
        foot = []
        if getattr(s, "pore_pressure", 0.0) > 0:
            foot.append(tr("N is the total normal: it includes U."))
        # v0.1.596 (D504) -- an interslice force drawn off the slice
        if st.ok:
            out = thrust_outside(list(target.slices), st)
            names = [z for z, o in (("Z_L", out[idx]), ("Z_R", out[idx + 1]))
                     if o]
            if names:
                foot.append(tr("Outside the slice: {0}; {1}").format(
                    ", ".join(names),
                    self._why_thrust_outside(target.method_id)))
        fig = free_body_figure(
            ring, slice_forces_drawn(target, idx, st),
            (tr('Slice {0}: α={1:.1f}°, b={2:.2f} m, ODF={3:.4f}')
             if self._factored_view() else
             tr('Slice {0}: α={1:.1f}°, b={2:.2f} m, FoS={3:.4f}')).format(
                idx + 1, math.degrees(s.base_angle), max(s.width, 1e-9),
                target.fos),
            note, " ".join(foot), thrust)
        # v0.1.435 (D413) -- non-modal, as every chart (the slice is asked
        # first, by ``getInt``, which is an input and stays modal)
        return show_free_body(
            self, tr('Free Body Diagram — slice {0} ({1})').format(
                idx + 1, method_name(target.method_id)), fig)

    def _wedge_free_body_diagram(self, target, idx, forces):
        """The free body of wedge ``idx`` of a result of Sarma's method
        (v0.1.467, D357): its polygon and every force the method solved on
        it (``postprocess.sarma_wedge_forces``), with their sum, which is
        zero when the wedge is in equilibrium. E and X are drawn at the
        middle of their face, and the diagram says that the method does not
        give where they act."""
        from ogr_gui.free_body_chart import free_body_figure, show_free_body
        s = list(target.slices)[idx]
        load = max(abs(sum(f.fy for f in forces if f.name == "Wv")), 1e-9)
        closure = math.hypot(sum(f.fx for f in forces),
                             sum(f.fy for f in forces))
        fig = free_body_figure(
            list(s.polygon), forces,
            (tr("Wedge {0}: α={1:.1f}°, ODF={2:.4f}") if self._factored_view()
             else tr("Wedge {0}: α={1:.1f}°, FoS={2:.4f}")).format(
                idx + 1, math.degrees(s.base_angle), target.fos),
            foot=tr(
                "Sum of the forces: {0:.2g} kN/m ({1:.1g} of Wv). E and X "
                "are drawn at mid-face: Sarma's method does not give where "
                "they act.").format(closure, closure / load))
        return show_free_body(
            self, tr("Free Body Diagram — wedge {0} ({1})").format(
                idx + 1, method_name(target.method_id)), fig)

    def _surfaces_through_point(self) -> None:
        """Count the surfaces that pass within a tolerance of a point, and
        name the one with the lowest factor of safety.

        v0.1.201 — measured to the surface the engine PRICED
        (``interpretation.surfaces_through_point``), not to the whole
        circle; and the prompt no longer promises a highlight it never
        drew."""
        # v0.1.420 (D360) -- another query ends the slice query
        self._leave_slice_query()
        if not self.search_result:
            return
        from PySide6.QtWidgets import (
            QDialog, QFormLayout, QDialogButtonBox,
            QVBoxLayout, QLabel,
        )
        dlg = QDialog(self)
        dlg.setWindowTitle(tr("Surfaces Crossing Point"))
        v = QVBoxLayout(dlg)
        # v0.1.435 (D413) -- the form promises what the answer gives: under
        # a standard the lowest over-design factor (review of 0.1.435)
        v.addWidget(QLabel(tr(
            "Enter the coordinates of a point. The surfaces whose slip "
            "surface passes within the tolerance are counted, and the one "
            "with the lowest over-design factor is reported.")
            if self._factored_view() else tr(
            "Enter the coordinates of a point. The surfaces whose slip "
            "surface passes within the tolerance are counted, and the one "
            "with the lowest factor of safety is reported.")))
        form = QFormLayout()
        spn_x = NumberBox()
        spn_x.setRange(-1e9, 1e9); spn_x.setDecimals(3); spn_x.setSuffix(" m")
        spn_y = NumberBox()
        spn_y.setRange(-1e9, 1e9); spn_y.setDecimals(3); spn_y.setSuffix(" m")
        spn_tol = NumberBox()
        spn_tol.setRange(0.001, 1e6); spn_tol.setValue(0.5); spn_tol.setSuffix(" m")
        form.addRow(tr("x:"), spn_x)
        form.addRow(tr("y:"), spn_y)
        form.addRow(tr("tolerance:"), spn_tol)
        v.addLayout(form)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(dlg.accept); bb.rejected.connect(dlg.reject)
        v.addWidget(bb)
        if dlg.exec() != QDialog.Accepted:
            return
        px, py = spn_x.value(), spn_y.value()
        tol = spn_tol.value()
        from ogr_slip2d.interpretation import (slope_intercepts,
                                               surfaces_through_point)
        hits = surfaces_through_point(self.search_result, px, py, tol)
        best = ""
        if hits:
            r = hits[0][1]
            try:
                xl, xr = slope_intercepts(r)
                where = tr(' (x {0:.2f} to {1:.2f})').format(xl, xr)
            except Exception:  # noqa: BLE001
                where = ""
            best = (tr('ODF = {0:.4f}{1}') if self._factored_view()
                    else tr('FoS = {0:.4f}{1}')).format(r.fos, where)
        self._info(
            tr('<b>{0}</b> surfaces pass within {1} m of ({2:.2f}, {3:.2f}).<br>').format(len(hits), tol, px, py)
            + (tr("Lowest over-design factor among them: ")
               if self._factored_view()
               else tr("Lowest factor of safety among them: "))
            + (best or tr("(none)")))

    def _add_result_table(self) -> None:
        """Open a sortable table with the full results: FoS, surface type,
        area of the sliding mass and slices, for every valid surface."""
        # v0.1.420 (D360) -- another query ends the slice query
        self._leave_slice_query()
        if not self.search_result:
            return
        # v0.1.443 (D401) -- the user's surfaces too (``_valid_surfaces``),
        # and a last column with the Note of the other two tables
        # (``surface_note``: whose a surface is, and why a check rejected
        # it), only in a run that has surfaces of the user: without them,
        # the five columns of always
        valid = self._valid_surfaces()
        if not valid:
            self._info(tr("No valid surfaces."))
            return
        marked = bool(getattr(self.search_result, "user_evaluations", None))
        from PySide6.QtWidgets import (
            QDialog, QVBoxLayout, QTableWidget, QTableWidgetItem,
        )
        dlg = QDialog(self)
        dlg.setWindowTitle(tr('Result Table — {0} surfaces').format(len(valid)))
        dlg.resize(640, 480)
        v = QVBoxLayout(dlg)
        tbl = QTableWidget(len(valid), 6 if marked else 5)
        tbl.setHorizontalHeaderLabels(
            ["#", tr("ODF") if self._factored_view() else tr("FoS"),
             tr("Type"), tr("Area (m²)"), tr("Slices")]
            + ([tr("Note")] if marked else []))
        # v0.1.201 — sorting switched on AFTER the rows are in: with it on,
        # each inserted row re-sorts and the next ``setItem`` lands in a
        # row that has moved.
        from ogr_gui.widgets.number_item import NumberItem
        from ogr_slip2d.interpretation import surface_area
        for i, r in enumerate(valid):
            # v0.1.605 (D522) -- by the number, not by its digits
            tbl.setItem(i, 0, NumberItem(str(i), i))
            tbl.setItem(i, 1, NumberItem(f"{r.fos:.4f}", r.fos))
            # v0.1.433 (D411) -- the serialised type by its label: the
            # column read «circle» (the owner's decision on the review)
            from ogr_gui.labels import surface_kind_label
            tbl.setItem(i, 2, QTableWidgetItem(surface_kind_label(
                str(r.surface.to_dict().get("type", "?")))))
            # v0.1.201 — the area of the sliding mass. This divided each
            # weight by a ``unit_weight`` the slice does not have, so the
            # exception made every row 0.0.
            area = surface_area(r)
            tbl.setItem(i, 3, NumberItem(f"{area:.1f}", area))
            tbl.setItem(i, 4, NumberItem(str(len(r.slices)), len(r.slices)))
            if marked:
                from .core_messages import surface_note
                text, tip = surface_note(self.search_result, r)
                note = QTableWidgetItem(text)
                note.setToolTip(tip)
                tbl.setItem(i, 5, note)
        # opened as numbered: Qt's own first order is the last one first
        tbl.horizontalHeader().setSortIndicator(0, Qt.AscendingOrder)
        tbl.setSortingEnabled(True)
        v.addWidget(tbl)
        # v0.1.435 (D413) -- non-modal, as every chart
        from ogr_ui.xy_chart import keep_chart
        return keep_chart(self, dlg)

    # ------------------------------------------------------------------
    # Graph SF Along Slope — v0.1.82
    # ------------------------------------------------------------------
    def sf_along_slope_series(self, use_left: bool = True,
                              use_right: bool = True,
                              bins: int | None = None):
        """Factor of safety against position along the ground surface.

        v0.1.82 — the previous version plotted the CRITICAL surface only,
        and assigned it the global factor of safety slice by slice, with
        the comment "very coarse: treat every slice with the global FoS".
        What that draws is a horizontal line: one number, repeated. It
        answered no question at all.

        What the option is for, per the reference, is finding WHERE on the
        slope the low factors of safety come from, so a search can be
        aimed there. It therefore uses **every valid surface**, and takes
        each one's two intersection points with the ground — the left and
        right *slope intercepts* — plotting that surface's factor of
        safety at each of them.

        ``bins`` collapses the cloud to the MINIMUM within each of ``bins``
        equal intervals along the slope, which is the reading that matters:
        the lowest factor of safety that daylights at each position. Left
        as None, every point is returned, which is a far more scattered
        plot and is the reference's other documented choice.
        """
        # v0.1.201 — ``interpretation.sf_along_slope``, which also stops
        # reading an intercept at x = 0.0 as missing.
        from ogr_slip2d.interpretation import sf_along_slope
        res = self.search_result
        if res is None:
            return [], []
        return sf_along_slope(res, use_left, use_right, bins)

    def _graph_sf_along_slope(self) -> None:
        """Factor of safety along the slope, from ALL valid surfaces."""
        res = self.search_result
        if res is None or not res.valid():
            self._info(tr("No valid surfaces."))
            return
        from PySide6.QtWidgets import (
            QCheckBox, QDialog, QDialogButtonBox, QFormLayout, QRadioButton,
            QSpinBox,
        )
        dlg = QDialog(self)
        dlg.setWindowTitle(tr("Over-design Factor Along Slope")
                           if self._factored_view()
                           else tr("Factor of Safety Along Slope"))
        form = QFormLayout(dlg)
        chk_l = QCheckBox(tr("Left slope intercept"))
        chk_r = QCheckBox(tr("Right slope intercept"))
        chk_l.setChecked(True)
        chk_r.setChecked(True)
        form.addRow(tr("Data to plot:"), chk_l)
        form.addRow("", chk_r)
        rb_bin = QRadioButton(tr("Minimum value in each bin"))
        rb_all = QRadioButton(tr("All data"))
        rb_bin.setChecked(True)
        sp_bins = QSpinBox()
        sp_bins.setRange(2, 500)
        sp_bins.setValue(50)
        form.addRow(tr("Filter data:"), rb_bin)
        form.addRow(tr("Number of bins:"), sp_bins)
        form.addRow("", rb_all)
        rb_all.toggled.connect(lambda on: sp_bins.setEnabled(not on))
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        form.addRow(bb)
        if dlg.exec() != QDialog.Accepted:
            return
        if not (chk_l.isChecked() or chk_r.isChecked()):
            self._info(tr("Select at least one slope intercept."))
            return
        xs, ys = self.sf_along_slope_series(
            chk_l.isChecked(), chk_r.isChecked(),
            sp_bins.value() if rb_bin.isChecked() else None)
        if not xs:
            self._info(tr("No valid surfaces."))
            return
        # v0.1.433 (D411) -- drawn by SFAlongSlopeDialog, by the owner's
        # decision: the same numbers, one chart; non modal, as before
        from .dialogs.chart_dialogs import SFAlongSlopeDialog
        from ogr_ui.xy_chart import keep_chart
        return keep_chart(self, SFAlongSlopeDialog(
            xs, ys, binned=rb_bin.isChecked(), parent=self,
            factored=self._factored_view()))

    def _scatter(self) -> None:
        """FoS vs Radius scatter over the full search population: the
        search's, without the surfaces the user drew (v0.1.443, D401: this
        chart, the histogram and the cumulative curve describe how the
        factors of a SEARCH are distributed, and stay so)."""
        if not self.search_result:
            return
        valid = [r for r in self.search_result.evaluations if r.is_valid]
        if not valid:
            self._info(tr("No valid surfaces to scatter."))
            return
        xs = [r.surface.to_dict().get("radius", 0.0) for r in valid]
        ys = [r.fos for r in valid]
        try:
            from .dialogs.chart_dialogs import ScatterDialog
            from ogr_ui.xy_chart import keep_chart
            odf = self._factored_view()
            return keep_chart(self, ScatterDialog(
                xs, ys,
                xlabel=tr("Radius (m)"),
                ylabel=(tr("Over-design factor") if odf
                        else tr("Factor of Safety")),
                title=(tr('ODF vs Radius — {0} surfaces') if odf
                       else tr('FoS vs Radius — {0} surfaces')).format(len(valid)),
                parent=self,
            ))
        except ImportError:
            self._info(tr("matplotlib not installed."))

    def _histogram(self) -> None:
        """The factors of the search's population; see ``_scatter``."""
        if not self.search_result:
            self._info(tr("No results."))
            return
        valid = [r.fos for r in self.search_result.evaluations if r.is_valid]
        if not valid:
            self._info(tr("No valid surfaces."))
            return
        try:
            from .dialogs.chart_dialogs import HistogramDialog
            from ogr_ui.xy_chart import keep_chart
            return keep_chart(self, HistogramDialog(
                valid, self, factored=self._factored_view()))
        except ImportError:
            self._info(
                tr("matplotlib not installed. Run <code>pip install matplotlib</code> "
                "to enable interactive charts.")
            )

    def _cumulative(self) -> None:
        """The factors of the search's population; see ``_scatter``."""
        if not self.search_result:
            return
        valid = sorted([r.fos for r in self.search_result.evaluations if r.is_valid])
        if not valid:
            return
        try:
            from .dialogs.chart_dialogs import CumulativeDialog
            from ogr_ui.xy_chart import keep_chart
            return keep_chart(self, CumulativeDialog(
                valid, self, factored=self._factored_view()))
        except ImportError:
            n_fail = sum(1 for f in valid if f < 1.0)
            pf = n_fail / len(valid) if valid else 0.0
            self._info(
                (tr('<b>Cumulative distribution (text fallback)</b><br>Surfaces with ODF &lt; 1.0 : {0} / {1}<br>P(ODF &lt; 1) ≈ {2:.3%}<br><i>Install matplotlib for an interactive CDF plot.</i>')
                 if self._factored_view() else
                 tr('<b>Cumulative distribution (text fallback)</b><br>Surfaces with FoS &lt; 1.0 : {0} / {1}<br>P(FoS &lt; 1) ≈ {2:.3%}<br><i>Install matplotlib for an interactive CDF plot.</i>')).format(n_fail, len(valid), pf)
            )

    # ------------------------------------------------------------------
    def _info(self, html: str) -> None:
        QMessageBox.information(self, tr("Interpret"), html)

    # ==================================================================
    def keyPressEvent(self, event) -> None:  # noqa: N802
        """Esc leaves Add Query, as the prompt on the status bar says.

        A pick mode with no way out but a successful pick is a trap: on a
        model where nothing is close enough to click, the user would be
        stuck in it.
        """
        from PySide6.QtCore import Qt as _Qt
        if (event.key() == _Qt.Key_Escape
                and (getattr(self, "_query_pick_mode", False)
                     or self._slice_query_active)):
            self._leave_query_modes()
            event.accept()
            return
        super().keyPressEvent(event)

    def closeEvent(self, event) -> None:  # noqa: N802
        self.closed.emit()
        # v0.1.404 (D389) — a closed Interpret window lets its result go.
        # It stayed alive, hidden, with every result it was opened on (the
        # interface test of 0.1.402 reached 8 GB), and its canvas stayed on
        # the project's listeners even once the window itself was deleted.
        # The main window deletes it on close (``act_interpret``), and taking
        # the canvas off the listeners is what lets it go. What it holds is
        # dropped as well, for a window closed without being deleted (a
        # script's): the object outlives its closing, and holds nothing.
        self.canvas.detach_project()
        self.canvas.tip_source = None
        # v0.1.624 -- the labels of the factors carry their surface
        self._clear_persistent_query_labels()
        self._factor_labels = []
        self._redraw_timer.stop()
        self.results_by_method = {}
        self.search_result = None
        super().closeEvent(event)
