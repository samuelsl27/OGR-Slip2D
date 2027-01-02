# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
Project Settings dialog — hierarchical configuration tree.

Mirrors the menu specified in ``Analysis → Project Settings...`` with
General → Methods → Groundwater → Transient → Statistics → Advanced
→ Project Summary pages.

Each page is a self-contained QWidget so new pages can be added without
touching this file (plugin-style).

Author: Samuel Sáez López
"""
from __future__ import annotations

import copy
import dataclasses

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPlainTextEdit,
    QSpinBox,
    QPushButton,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ogr_core.project import ProjectSettings
from ogr_core.project.rules import PERMANENT_ACTION_FACTOR_BOUND
from ogr_core.project.settings import (
    MIN_LAMBDA_FLOOR,
    GroundwaterMethod,
    LEMMethod as LEM,
)
from ogr_core.project.units import (
    FailureDirection,
    PermeabilityUnit,
    TimeUnit,
    UnitSystem,
)
from ogr_ui.dialog_size import (VerticalScrollArea, WrappingCheckBox,
                                  list_width, open_at_content_size)
from ogr_gui.combo_values import select_stored_value
from ogr_gui.i18n import tr
from ogr_gui.labels import (groundwater_method_label, permeability_unit_label,
                            time_unit_label)  # noqa: E402
from ogr_ui.themes import theme_color
from ogr_ui.numbers import exact_text
from ogr_ui.widgets.number_box import (
    NumberBox,
    PreciseNumberBox,
    keep_value,
    kept_value,
    number_columns,
)

# v0.1.127 — the separator the Seismic page prints between a
# record's name and its peak acceleration.
DASH = "—"


def _part_of(target, source, part):
    """The part of ``target`` that ``part`` is of ``source``.

    v0.1.310 (D309) — every page keeps in ``self.s`` what it edits: the
    settings themselves or one of their sections. Found by identity, so no
    page has to declare it; a page that kept anything else makes this
    raise instead of writing somewhere it should not.
    """
    if part is source:
        return target
    for name in vars(source):
        if getattr(source, name) is part:
            return getattr(target, name)
    raise LookupError(
        f"{type(part).__name__} is not a section of the settings")


def _copy_fields(src, dst) -> None:
    """Write into ``dst`` every field of ``src`` that differs from it.

    v0.1.310 (D309) — section by section, so the sections keep their
    identity: ``settings.search`` stays the object everything else holds.
    """
    for f in dataclasses.fields(src):
        a, b = getattr(src, f.name), getattr(dst, f.name)
        if dataclasses.is_dataclass(a) and type(a) is type(b):
            _copy_fields(a, b)
        elif a != b:
            setattr(dst, f.name, copy.deepcopy(a))


# ----------------------------------------------------------------------
class _FailureDirectionSelector(QWidget):
    """Two options with a drawing of which way the mass is expected to go.

    A drop-down of two items reads as a preference; the direction is a
    statement about the model, and a picture of a slope with an arrow on
    it says that in a way "R2L" does not.

    Drawn with QPainter rather than shipped as an icon file: forty lines
    of code weigh less than two PNGs, scale with the display's DPI
    instead of blurring on a high-density screen, and take their colours
    from the active palette, so the widget follows a dark theme without a
    second set of assets.
    """

    _W, _H = 92, 46

    def __init__(self, current: FailureDirection) -> None:
        super().__init__()
        from PySide6.QtWidgets import QRadioButton

        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)

        self.rb_r2l = QRadioButton(tr("Right to Left"))
        self.rb_l2r = QRadioButton(tr("Left to Right"))
        self.rb_r2l.setToolTip(tr(
            "The sliding mass moves towards decreasing x: the crest is "
            "on the right and the toe on the left."))
        self.rb_l2r.setToolTip(tr(
            "The sliding mass moves towards increasing x: the crest is "
            "on the left and the toe on the right."))
        (self.rb_l2r if current == FailureDirection.LEFT_TO_RIGHT
         else self.rb_r2l).setChecked(True)

        self._sketch = _SlopeSketch(self)
        self._sketch.setFixedSize(self._W, self._H)
        self.rb_r2l.toggled.connect(self._sketch.update)

        buttons = QVBoxLayout()
        buttons.setContentsMargins(0, 0, 0, 0)
        buttons.addWidget(self.rb_r2l)
        buttons.addWidget(self.rb_l2r)
        row.addLayout(buttons)
        row.addWidget(self._sketch)
        row.addStretch(1)

    def value(self) -> FailureDirection:
        return (FailureDirection.LEFT_TO_RIGHT if self.rb_l2r.isChecked()
                else FailureDirection.RIGHT_TO_LEFT)

    def set_value(self, direction: FailureDirection) -> None:
        (self.rb_l2r if direction == FailureDirection.LEFT_TO_RIGHT
         else self.rb_r2l).setChecked(True)


class _SlopeSketch(QWidget):
    """The slope-and-arrow drawing beside the two options.

    Kept apart from the selector so ``paintEvent`` has nothing to do with
    the radio buttons' state handling; it just asks the parent which way
    the arrow points.
    """

    def __init__(self, selector: "_FailureDirectionSelector") -> None:
        super().__init__(selector)
        self._selector = selector

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt name)
        from PySide6.QtGui import QPainter, QPainterPath, QPen, QPolygonF
        from PySide6.QtCore import QPointF

        l2r = self._selector.rb_l2r.isChecked()
        w, h = self.width(), self.height()
        pal = self.palette()
        ground = pal.mid().color()
        ink = pal.text().color()

        # A profile drawn for a crest on the RIGHT, then mirrored about
        # the vertical centre line when the crest is on the left. One
        # shape, one transform: the two cases cannot drift apart.
        pts = [(0.06, 0.86), (0.40, 0.86), (0.66, 0.24),
               (0.94, 0.24), (0.94, 0.97), (0.06, 0.97)]
        path = QPainterPath()
        for i, (fx, fy) in enumerate(pts):
            x = (1.0 - fx) if l2r else fx
            point = QPointF(x * w, fy * h)
            path.moveTo(point) if i == 0 else path.lineTo(point)
        path.closeSubpath()

        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.fillPath(path, ground)
        p.setPen(QPen(ink, 1.0))
        p.drawPath(path)

        # The arrow points the way the mass moves: left for right-to-left.
        y = 0.52 * h
        x_from, x_to = (0.30 * w, 0.78 * w) if l2r else (0.70 * w, 0.22 * w)
        p.setPen(QPen(ink, 1.6))
        p.drawLine(QPointF(x_from, y), QPointF(x_to, y))
        tip = -1.0 if x_to < x_from else 1.0
        head = QPolygonF([
            QPointF(x_to, y),
            QPointF(x_to - tip * 0.09 * w, y - 0.10 * h),
            QPointF(x_to - tip * 0.09 * w, y + 0.10 * h),
        ])
        p.setBrush(ink)
        p.drawPolygon(head)
        p.end()


# ----------------------------------------------------------------------
class _GeneralPage(QWidget):
    """General settings — units, max counts, failure direction.

    v0.1.13 — replaces the simple metric/imperial dropdown with the
    full 6-system selector the reference offers (Pattern A: stored as SI). The
    selected system controls how every value is displayed and entered
    in the GUI; internal storage remains in SI (m, kN, kPa, kN/m³).
    """

    def __init__(self, s: ProjectSettings) -> None:
        super().__init__()
        self.s = s

        # Lazy-import the detailed unit module
        from ogr_core.units import SYSTEMS, get_system

        layout = QVBoxLayout(self)

        # --- Units group ---------------------------------------------
        from PySide6.QtWidgets import QGroupBox, QLabel
        ug = QGroupBox(tr("Units"))
        ufrm = QFormLayout(ug)

        self.cbo_unit_system = QComboBox()
        # Keep the systems in the canonical order the reference shows:
        ordered_ids = [
            "metric_mpa", "metric_kpa", "metric_tonnes",
            "imperial_tons", "imperial_ksf", "imperial_psf",
        ]
        for sid in ordered_ids:
            sys_obj = SYSTEMS[sid]
            # v0.1.321 (D300) — the system's label comes from ogr_core in
            # English; it is translated where it is shown.
            self.cbo_unit_system.addItem(tr(sys_obj.label), sid)
        # Select the project's current system
        idx = ordered_ids.index(s.units.system_id) if s.units.system_id in ordered_ids else 1
        self.cbo_unit_system.setCurrentIndex(idx)

        # Summary label (auto-updates)
        self._unit_summary = QLabel()
        self._unit_summary.setStyleSheet(
            f"color: {theme_color('muted')}; font-style: italic; padding-left: 6px;"
        )
        self._refresh_unit_summary()
        self.cbo_unit_system.currentIndexChanged.connect(
            self._refresh_unit_summary
        )

        ufrm.addRow(tr("Units:"), self.cbo_unit_system)
        ufrm.addRow("", self._unit_summary)
        layout.addWidget(ug)

        # --- Other settings -----------------------------------------
        og = QGroupBox(tr("Other settings"))
        form = QFormLayout(og)
        self.cbo_time = QComboBox()
        for t in TimeUnit:
            self.cbo_time.addItem(time_unit_label(t), t)
        self.cbo_time.setCurrentIndex(list(TimeUnit).index(s.units.time))

        self.cbo_perm = QComboBox()
        for p in PermeabilityUnit:
            self.cbo_perm.addItem(permeability_unit_label(p), p)
        self.cbo_perm.setCurrentIndex(
            list(PermeabilityUnit).index(s.units.permeability)
        )

        self.sel_dir = _FailureDirectionSelector(s.units.failure_direction)

        self.spn_mats = QSpinBox()
        self.spn_mats.setRange(1, 500)
        keep_value(self.spn_mats, s.max_materials)
        self.spn_sups = QSpinBox()
        self.spn_sups.setRange(0, 500)
        keep_value(self.spn_sups, s.max_supports)

        form.addRow(tr("Time Units:"), self.cbo_time)
        form.addRow(tr("Permeability Units:"), self.cbo_perm)
        form.addRow(tr("Failure Direction:"), self.sel_dir)
        form.addRow(tr("Max Materials:"), self.spn_mats)
        form.addRow(tr("Max Supports:"), self.spn_sups)
        layout.addWidget(og)
        layout.addStretch()

    def _refresh_unit_summary(self) -> None:
        from ogr_core.units import get_system
        sid = self.cbo_unit_system.currentData()
        sys_obj = get_system(sid)
        self._unit_summary.setText(tr(sys_obj.summary))

    def apply(self) -> None:
        # Detailed unit system (v0.1.13)
        new_sid = self.cbo_unit_system.currentData() or "metric_kpa"
        self.s.units.system_id = new_sid
        # Keep legacy ``system`` aligned (used by older code paths)
        self.s.units.system = (
            UnitSystem.IMPERIAL if new_sid.startswith("imperial")
            else UnitSystem.METRIC
        )
        self.s.units.time = self.cbo_time.currentData()
        self.s.units.permeability = self.cbo_perm.currentData()
        self.s.units.failure_direction = self.sel_dir.value()
        self.s.max_materials = kept_value(self.spn_mats)
        self.s.max_supports = kept_value(self.spn_sups)


# ----------------------------------------------------------------------
class _MethodsPage(QWidget):
    #: The order of the check boxes. v0.1.321 (D300) — the names are no
    #: longer written here: ogr_gui.labels holds them, through tr().
    METHODS = [
        LEM.BISHOP_SIMPLIFIED, LEM.JANBU_SIMPLIFIED, LEM.JANBU_CORRECTED,
        LEM.JANBU_GENERALIZED,          # v0.1.584 (D501)
        LEM.ORDINARY_FELLENIUS, LEM.SPENCER, LEM.GLE_MORGENSTERN_PRICE,
        LEM.CORPS_OF_ENGINEERS_1, LEM.CORPS_OF_ENGINEERS_2,
        LEM.LOWE_KARAFIATH, LEM.SARMA,
    ]

    #: The methods that read ``interslice_forces``. Same three ids as
    #: ``analysis_runner._PRESCRIBED_THETA_METHODS``.
    _PRESCRIBED_THETA = (
        LEM.LOWE_KARAFIATH.value,
        LEM.CORPS_OF_ENGINEERS_1.value,
        LEM.CORPS_OF_ENGINEERS_2.value,
        LEM.JANBU_GENERALIZED.value,        # v0.1.586 (D501)
    )

    def __init__(self, s: ProjectSettings) -> None:
        super().__init__()
        self.s = s
        root = QVBoxLayout(self)

        grp = QGroupBox(tr("Methods (enable/disable)"))
        vbox = QVBoxLayout(grp)
        self.checkboxes: dict[str, QCheckBox] = {}
        enabled = set(s.methods.enabled_methods)
        # Imported here, not at module scope: ogr_gui must stay importable
        # without pulling the analysis engine in for a settings dialog.
        from ogr_slip2d.methods import method_registry
        registry = set(method_registry())
        from ogr_gui.labels import method_name
        for m in self.METHODS:
            cb = QCheckBox(method_name(m))
            cb.setChecked(m.value in enabled)
            # v0.1.78: ask the method registry, never a hand-written list.
            # This used to be a tuple of six ids frozen at v0.1.7; v0.1.20
            # added Lowe-Karafiath and nobody updated it, so a method that
            # was registered AND validated (error < 1 % against the
            # reference) stayed greyed out with "Not yet implemented" for
            # four versions. It is the same failure `build_method` already
            # documents for `janbu_corrected` (analysis_runner.py:160-164):
            # a second list of methods can only ever drift from the first.
            # Corps of Engineers #1/#2 were genuinely absent from the
            # registry until v0.1.98, so they stayed disabled — and the day
            # someone registered them, they lit up on their own, with no
            # edit here. That day was v0.1.98, and this block did not
            # change: that is the whole point of asking the registry.
            implemented = m.value in registry
            if not implemented:
                cb.setEnabled(False)
                cb.setToolTip(tr("Not yet implemented in OGR Slip2D"))
            self.checkboxes[m.value] = cb
            vbox.addWidget(cb)
        root.addWidget(grp)

        conv = QGroupBox(tr("Convergence Options"))
        form = QFormLayout(conv)
        self.spn_slices = QSpinBox(); self.spn_slices.setRange(3, 500); keep_value(self.spn_slices, s.methods.num_slices)
        self.dsp_tol = PreciseNumberBox(); self.dsp_tol.setRange(1e-12, 1.0); keep_value(self.dsp_tol, s.methods.tolerance)
        self.spn_iter = QSpinBox(); self.spn_iter.setRange(1, 500); keep_value(self.spn_iter, s.methods.max_iterations)
        # v0.1.173 (D117) — this used to read a plain "Maximum iterations:",
        # which names one loop and governs a different one in each family of
        # methods. The census goes in the tooltip because a form label
        # cannot hold it, and the pass budget is interpolated from the
        # engine rather than spelled out here so the two cannot drift apart.
        #
        # The KEY is new and the old one deliberately stays alive: the
        # Groundwater page of this same dialog and transient_stages_dialog
        # both use 'Maximum iterations:' for the seepage solver, so renaming
        # the key would have put a sentence about Spencer and GLE on top of
        # two controls that have nothing to do with either.
        from ogr_slip2d.interslice import MAX_PASSES as _BRANCH_PASSES
        self.spn_iter.setToolTip(tr(
            "The same number bounds a different loop in each family of "
            "methods.\n\n"
            "Bishop, Janbu simplified and Janbu corrected: the iteration on "
            "the factor of safety, exactly as set.\n"
            "Lowe-Karafiath and Corps of Engineers #1 and #2: the same "
            "iteration, except that a value below 60 is raised to 60.\n"
            "Ordinary/Fellenius: nothing, because it has no iteration to "
            "run.\n"
            "Spencer and GLE/Morgenstern-Price: the search for the "
            "inter-slice inclination, and above %d also the budget of the "
            "fixed point solved inside every sample of that search, which "
            "keeps its %d passes at or below %d.")
            % (_BRANCH_PASSES, _BRANCH_PASSES, _BRANCH_PASSES)
            # v0.1.464 (D357) -- a sentence of its own, so the one above
            # keeps its translation
            + "\n" + tr("Sarma (non-vertical slices): nothing; it has its own "
                        "iterations, in its group below.")
            # v0.1.586 (D501)
            + "\n" + tr("Janbu Generalized: the iterations of its line of "
                        "thrust, at least 50; each one solves the force "
                        "balance as Lowe-Karafiath does."))
        form.addRow(tr("Number of slices:"), self.spn_slices)
        form.addRow(tr("Tolerance:"), self.dsp_tol)
        form.addRow(tr("Maximum iterations (scope differs by method):"),
                    self.spn_iter)

        # v0.1.74 — the interslice force function. GLE / Morgenstern-Price
        # has accepted one since it was written and nothing had ever
        # passed a different one, so the half sine was not a default but
        # the only reachable choice. The reference gates the control on
        # GLE being enabled, which is also the only method that reads it.
        self.cbo_f = QComboBox()
        for label, value in (
            (tr("Half Sine"), "half_sine"),
            (tr("Constant"), "constant"),
            (tr("Trapezoidal"), "trapezoidal"),
            (tr("Clipped Sine"), "clipped_sine"),
            # v0.1.571 (D481) -- f(x) through the points of the table below
            (tr("Defined by Points"), "points"),
        ):
            self.cbo_f.addItem(label, value)
        # v0.1.522 (D462): a value this version does not list is kept
        select_stored_value(self.cbo_f, getattr(
            s.methods, "interslice_function", "half_sine"))
        self.cbo_f.setToolTip(tr(
            "Shape of the interslice force function used by GLE / "
            "Morgenstern-Price. Constant makes GLE equivalent to "
            "Spencer. x runs from 0 at the LEFT end of the surface to 1 "
            "at the right, whatever the failure direction."))
        form.addRow(tr("Interslice force function:"), self.cbo_f)
        form.addRow(self._interslice_points_box(s))

        # v0.1.98 — read only by the three methods that PRESCRIBE the
        # inter-slice inclination, so it is gated on one of them being
        # enabled, exactly like the function above is gated on GLE. An
        # option that cannot change the result of the analysis you have
        # configured is worse than no option (rule 7).
        self.cbo_zf = QComboBox()
        for label, value in (
            (tr("Effective (water thrust separated)"), "effective"),
            (tr("Total (water thrust included)"), "total"),
        ):
            self.cbo_zf.addItem(label, value)
        select_stored_value(self.cbo_zf, getattr(
            s.methods, "interslice_forces", "total"))
        # v0.1.144 — the tooltip says which one to pick, not only what
        # they are. An option whose two values are both defensible and
        # whose consequences are nowhere written is an option the user
        # cannot use.
        self.cbo_zf.setToolTip(tr(
            "Whether the interslice resultant whose inclination is "
            "prescribed represents the effective force between slices, "
            "with the water pressure on the vertical faces applied "
            "separately, or the total force including it. USACE EM "
            "1110-2-1902 treats both as valid and states that the factor "
            "of safety differs between them. Total is the default and the "
            "convention the published values of these methods are in. "
            "Choose Effective for a slope with water standing over it, "
            "where the total-force assumption makes the factor of safety "
            "depend on the depth of the water. Read by Lowe-Karafiath, "
            "Corps of Engineers #1 and #2 and Janbu Generalized."))
        form.addRow(tr("Interslice forces:"), self.cbo_zf)
        self._p11d_rows(form, s)
        root.addWidget(conv)
        # v0.1.566 (D536) -- the floor of a base in tension. The setting
        # lives in ``settings.advanced`` (OGR-Core 0.2.27: the core reads
        # ``methods`` with ``MethodsSettings(**data)``, and an unknown key
        # there would stop a file opening in an older program), but it is
        # a rule of the methods, so it is shown with them.
        base_grp = QGroupBox(tr("Slice base strength"))
        base_box = QVBoxLayout(base_grp)
        self.chk_tension_floor = QCheckBox(
            tr("Zero shear strength for a base in tension"))
        self.chk_tension_floor.setChecked(bool(getattr(
            s.advanced, "zero_strength_in_tension", True)))
        self.chk_tension_floor.setToolTip(tr(
            "A slice base in tension whose strength c + σ′·tan φ′ would be "
            "negative resists nothing: τ = max(0, c + σ′·tan φ′). The "
            "cohesion is kept while that sum stays positive. Off, the base "
            "resists with the negative strength the straight envelope gives "
            "below σ′ = 0, which pulls the mass down the slope. Read by "
            "every method except Sarma's; the reference program applies the "
            "same rule by default."))
        base_box.addWidget(self.chk_tension_floor)
        root.addWidget(base_grp)
        # v0.1.464 (D357) -- Sarma's own settings (``settings.sarma``),
        # greyed out while the method is not ticked; the given c and phi,
        # also while the face strength is not «given».
        root.addWidget(self._sarma_group(s))

        gle = self.checkboxes.get(LEM.GLE_MORGENSTERN_PRICE.value)
        if gle is not None:
            gle.toggled.connect(self._refresh_interslice)
        for mid in self._PRESCRIBED_THETA:
            cb = self.checkboxes.get(mid)
            if cb is not None:
                cb.toggled.connect(self._refresh_interslice)
        self._refresh_interslice()
        for mid, cb in self.checkboxes.items():
            if mid != LEM.SARMA.value:
                cb.toggled.connect(self._refresh_tension_floor)
        self._refresh_tension_floor()

    def _p11d_rows(self, form, s: ProjectSettings) -> None:
        """v0.1.584 (D544, D500, D501; OGR-Core 0.2.32) -- three settings of
        single methods, each greyed out while its method is not ticked, as
        the interslice function is (rule 7). A value from a file outside the
        range the core's rule accepts is shown as it is, never clamped: the
        analysis refuses it with the core's reason (D473, D546)."""
        adv = s.advanced
        # Corps of Engineers #1: the chord, or one angle for every surface
        angle = getattr(adv, "corps1_interslice_angle_deg", None)
        self.chk_corps1_angle = QCheckBox(
            tr("Corps of Engineers #1: user-defined interslice angle"))
        self.chk_corps1_angle.setChecked(angle is not None)
        self.chk_corps1_angle.setToolTip(tr(
            "Corps of Engineers #1 inclines the interslice forces at the "
            "chord from the entry to the exit of each surface. With this "
            "on, at the angle below for every surface instead: the average "
            "embankment slope of USACE EM 1110-2-1902 (19.4 degrees in its "
            "Appendix G example). Positive, mirrored with the direction of "
            "failure."))
        self.dsp_corps1_angle = NumberBox()
        self.dsp_corps1_angle.setDecimals(2)
        shown = 0.0 if angle is None else float(angle)
        self.dsp_corps1_angle.setRange(-89.99, 89.99)
        self.dsp_corps1_angle.setSuffix(" °")
        keep_value(self.dsp_corps1_angle, shown)
        form.addRow(self.chk_corps1_angle, self.dsp_corps1_angle)
        # Ordinary / Fellenius: the form of the pore-water force
        self.cbo_ordinary_water = QComboBox()
        for label, value in (
            (tr("Turnbull-Hvorslev (u·l·cos²α)"), "turnbull_hvorslev"),
            (tr("Water thrusts on the slice sides"), "side_water_thrusts"),
        ):
            self.cbo_ordinary_water.addItem(label, value)
        select_stored_value(self.cbo_ordinary_water, getattr(
            adv, "ordinary_pore_force", "turnbull_hvorslev"))
        self.cbo_ordinary_water.setToolTip(tr(
            "How Ordinary / Fellenius takes the pore water. "
            "Turnbull-Hvorslev: N′ = W cos α − u·l·cos²α, no force on the "
            "sides of the slice (the default). Water thrusts on the sides: "
            "N′ = W cos α − u·l + (U_L − U_R) sin α, the equilibrium normal "
            "to the base with every water force on the slice and only the "
            "effective interslice forces neglected. The two coincide under "
            "a horizontal water table."))
        form.addRow(tr("Ordinary / Fellenius pore water:"),
                    self.cbo_ordinary_water)
        # Janbu Generalized: the line of thrust
        ratio = float(getattr(adv, "janbu_gps_thrust_ratio", 1.0 / 3.0))
        self.dsp_janbu_ratio = NumberBox()
        self.dsp_janbu_ratio.setDecimals(3)
        self.dsp_janbu_ratio.setSingleStep(0.05)
        self.dsp_janbu_ratio.setRange(0.001, 0.999)
        keep_value(self.dsp_janbu_ratio, ratio)
        self.dsp_janbu_ratio.setToolTip(tr(
            "Height of the line of thrust of Janbu's generalized procedure "
            "above the base of each slice side, as a fraction of the side's "
            "height. 1/3 is the value of the sources."))
        form.addRow(tr("Janbu Generalized line of thrust:"),
                    self.dsp_janbu_ratio)
        for mid in (LEM.CORPS_OF_ENGINEERS_1.value,
                    LEM.ORDINARY_FELLENIUS.value,
                    LEM.JANBU_GENERALIZED.value):
            cb = self.checkboxes.get(mid)
            if cb is not None:
                cb.toggled.connect(self._refresh_p11d)
        self.chk_corps1_angle.toggled.connect(self._refresh_p11d)
        self._refresh_p11d()

    def _refresh_p11d(self, *_args) -> None:
        def ticked(mid):
            cb = self.checkboxes.get(mid)
            return bool(cb is not None and cb.isChecked() and cb.isEnabled())
        corps1 = ticked(LEM.CORPS_OF_ENGINEERS_1.value)
        self.chk_corps1_angle.setEnabled(corps1)
        self.dsp_corps1_angle.setEnabled(
            corps1 and self.chk_corps1_angle.isChecked())
        self.cbo_ordinary_water.setEnabled(
            ticked(LEM.ORDINARY_FELLENIUS.value))
        self.dsp_janbu_ratio.setEnabled(ticked(LEM.JANBU_GENERALIZED.value))

    def _sarma_group(self, s: ProjectSettings) -> QWidget:
        sa = s.sarma
        grp = QGroupBox(tr('Sarma (non-vertical slices)'))
        form = QFormLayout(grp)
        self.spn_sarma_n = QSpinBox()
        self.spn_sarma_n.setRange(1, 500)
        keep_value(self.spn_sarma_n, sa.num_slices)
        self.spn_sarma_n.setToolTip(tr('The number of wedges asked for. The boundaries are the vertices of the surface, its crossings with the water table and with the material contacts, and uniform divisions up to this number, so a surface can have more wedges than asked. A division whose face would cross a neighbour or not reach the ground is dropped on a straight stretch of one Mohr-Coulomb material, so a surface can also have fewer: there more wedges do not change the factor of safety (the wedges of a straight base add up to the one they split). Elsewhere, on the chords of a circle say, that face is made vertical and the count is kept. On a circle, whose bases are chords, and where the strength of a base depends on its stress, more wedges do change the factor.'))
        form.addRow(tr('Number of wedges asked for:'), self.spn_sarma_n)
        # v0.1.593 (D507) -- written as it is stored (1e-09): with 8 decimals
        # and a floor of 1e-8, accepting the dialog rewrote 1e-9 as 1e-8
        self.dsp_sarma_tol = PreciseNumberBox()
        self.dsp_sarma_tol.setRange(1e-12, 1.0)
        keep_value(self.dsp_sarma_tol, sa.tolerance)
        self.dsp_sarma_tol.setToolTip(tr("Tolerance of the root of Kc(F) = kh on the factor of safety. The global tolerance does not reach Sarma's method."))
        form.addRow(tr('Tolerance on F:'), self.dsp_sarma_tol)
        self.spn_sarma_iter = QSpinBox()
        self.spn_sarma_iter.setRange(1, 1000)
        keep_value(self.spn_sarma_iter, sa.max_iterations)
        self.spn_sarma_iter.setToolTip(tr("Iterations of the root of Kc(F) = kh; past them, no factor. The global maximum does not reach Sarma's method."))
        form.addRow(tr('Iterations:'), self.spn_sarma_iter)
        self.cbo_sarma_angles = QComboBox()
        for label, value in ((tr('Bisector'), "bisector"),
                             (tr('Mean normal'), "mean_normal"),
                             (tr('Vertical faces'), "vertical"),
                             # v0.1.471 (D357)
                             (tr('Optimised, global minimum'),
                              "optimized_global"),
                             (tr('Optimised, all surfaces'),
                              "optimized_all")):
            self.cbo_sarma_angles.addItem(label, value)
        select_stored_value(self.cbo_sarma_angles, sa.slice_angles)
        self.cbo_sarma_angles.setToolTip(tr("The angle of the faces no vertex gives one. Bisector: the bisector of the two bases that meet; mean normal: their normals weighted by the lengths of the bases; vertical: the vertical methods' slices. A face that would cross a neighbour or not reach the ground is dropped with its boundary where it is a uniform division on a straight stretch of one Mohr-Coulomb material, and made vertical elsewhere: at a vertex, a contact, a water-table cut or on the chords of a circle.") + "\n" + tr("Optimised: the angles that make the factor least, from the best of the three, by steps of 10° down to 0.3125° (a step counts when it lowers the factor by more than the tolerance on F); the faces given at vertices stay. Global minimum: every surface with the bisector, then the critical one optimised; all surfaces: every surface optimised, much slower (from seconds to a minute a surface with 25 wedges).")
            # v0.1.523 (D460): why no face is tried parallel to weak planes
            + "\n" + tr("No face is tried parallel to the planes of an anisotropic material: with the strength from the materials a face that crosses one is refused, and with a given strength the orientation of a face does not change its strength."))
        form.addRow(tr('Face angles:'), self.cbo_sarma_angles)
        self.cbo_sarma_strength = QComboBox()
        for label, value in ((tr('From the materials'), "materials"),
                             (tr('Given c and φ'), "given"),
                             (tr('No face strength'), "none")):
            self.cbo_sarma_strength.addItem(label, value)
        select_stored_value(self.cbo_sarma_strength, sa.interslice_strength)
        self.cbo_sarma_strength.setToolTip(tr("The shear strength of the faces between wedges, which F divides as it divides the bases'. Materials: the mean of the Mohr-Coulomb materials each face crosses, by length; given: the cohesion and friction angle below, divided by the design standard's material factors; none: the faces carry no shear."))
        form.addRow(tr('Face strength:'), self.cbo_sarma_strength)
        self.dsp_sarma_c = NumberBox()
        self.dsp_sarma_c.setDecimals(3)
        self.dsp_sarma_c.setRange(0.0, 1e6)
        keep_value(self.dsp_sarma_c, sa.interslice_cohesion)
        self.dsp_sarma_c.setToolTip(tr('Used only with a given face strength.'))
        form.addRow(tr('Face cohesion [kPa]:'), self.dsp_sarma_c)
        self.dsp_sarma_phi = NumberBox()
        self.dsp_sarma_phi.setDecimals(3)
        self.dsp_sarma_phi.setRange(0.0, 89.9)
        keep_value(self.dsp_sarma_phi, sa.interslice_phi)
        self.dsp_sarma_phi.setToolTip(tr('Used only with a given face strength.'))
        form.addRow(tr('Face friction angle [°]:'), self.dsp_sarma_phi)
        self.chk_sarma_contacts = QCheckBox(tr('Boundaries at material contacts'))
        self.chk_sarma_contacts.setChecked(sa.boundaries_at_materials)
        self.chk_sarma_contacts.setToolTip(tr('A boundary between wedges where the slip surface crosses a material contact, so that each base lies in one material.'))
        form.addRow(self.chk_sarma_contacts)
        self.cbo_sarma_sense = QComboBox()
        for label, value in ((tr('Fixed: the upper wedge moves down'), "fixed"),
                             (tr("Kinematic: the rigid wedges' own"), "kinematic")):
            self.cbo_sarma_sense.addItem(label, value)
        select_stored_value(self.cbo_sarma_sense, sa.shear_sense)
        self.cbo_sarma_sense.setToolTip(tr('Fixed: the upper wedge moves down relative to the lower one on every face. Kinematic: the sense the motion of the rigid wedges gives; they differ where a base is less steep than the one below it.'))
        form.addRow(tr('Sense of the face shear:'), self.cbo_sarma_sense)
        self._sarma_widgets = (
            self.spn_sarma_n, self.dsp_sarma_tol, self.spn_sarma_iter,
            self.cbo_sarma_angles, self.cbo_sarma_strength,
            self.chk_sarma_contacts, self.cbo_sarma_sense)
        cb = self.checkboxes.get(LEM.SARMA.value)
        if cb is not None:
            cb.toggled.connect(self._refresh_sarma)
        self.cbo_sarma_strength.currentIndexChanged.connect(
            self._refresh_sarma)
        self._refresh_sarma()
        return grp

    def _refresh_sarma(self, *_args) -> None:
        cb = self.checkboxes.get(LEM.SARMA.value)
        on = bool(cb is not None and cb.isChecked() and cb.isEnabled())
        for w in self._sarma_widgets:
            w.setEnabled(on)
        given = on and self.cbo_sarma_strength.currentData() == "given"
        self.dsp_sarma_c.setEnabled(given)
        self.dsp_sarma_phi.setEnabled(given)

    def _refresh_tension_floor(self, *_args) -> None:
        """The floor of a base in tension is read by every method but
        Sarma's: with none of them ticked it would move nothing (rule 7)."""
        self.chk_tension_floor.setEnabled(any(
            cb.isChecked() and cb.isEnabled()
            for mid, cb in self.checkboxes.items()
            if mid != LEM.SARMA.value))

    # ------------------------------------------------------------------
    # v0.1.571 (D481) -- the interslice function defined by points
    def _interslice_points_box(self, s) -> QWidget:
        """The points (x, f) of the function defined by points: a table,
        two buttons and a line that says whether they define one.

        Read only with «Defined by Points» chosen and GLE ticked, and greyed
        out otherwise with its reason, never hidden. The stored points are
        shown as they are; with none, the table starts empty (no shape is
        invented for the user)."""
        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        self.tbl_f = QTableWidget(0, 2)
        number_columns(self.tbl_f, 0, 1)
        self.tbl_f.setHorizontalHeaderLabels(
            [tr("x (0 = left end)"), tr("Value f(x)")])
        self.tbl_f.horizontalHeader().setStretchLastSection(True)
        self.tbl_f.verticalHeader().setVisible(False)
        self.tbl_f.setMinimumHeight(110)
        stored = getattr(s.methods, "interslice_points", None)
        for row in (stored if isinstance(stored, (list, tuple)) else ()):
            cells = list(row) if isinstance(row, (list, tuple)) else [row]
            self._add_point_row(*(cells + ["", ""])[:2])
        btns = QHBoxLayout()
        self.btn_f_add = QPushButton(tr("Add Point"))
        self.btn_f_del = QPushButton(tr("Remove Point"))
        self.btn_f_add.clicked.connect(lambda: self._add_point_row("", ""))
        self.btn_f_del.clicked.connect(self._remove_point_row)
        btns.addWidget(self.btn_f_add)
        btns.addWidget(self.btn_f_del)
        btns.addStretch(1)
        self.lbl_f = QLabel()
        self.lbl_f.setWordWrap(True)
        lay.addWidget(self.tbl_f)
        lay.addLayout(btns)
        lay.addWidget(self.lbl_f)
        box.setToolTip(tr(
            "Points (x, f) of the interslice force function, x from 0 at "
            "the LEFT end of the surface to 1 at the right, whatever the "
            "failure direction; f is interpolated linearly between them."))
        self.tbl_f.itemChanged.connect(self._refresh_points_status)
        self.cbo_f.currentIndexChanged.connect(self._refresh_interslice)
        self._refresh_points_status()
        return box

    def _add_point_row(self, x, f) -> None:
        r = self.tbl_f.rowCount()
        self.tbl_f.insertRow(r)
        for c, v in enumerate((x, f)):
            text = v if isinstance(v, str) else (
                exact_text(v) if isinstance(v, (int, float)) else str(v))
            self.tbl_f.setItem(r, c, QTableWidgetItem(text))
        self._refresh_points_status()

    def _remove_point_row(self) -> None:
        r = self.tbl_f.currentRow()
        if r < 0:
            r = self.tbl_f.rowCount() - 1
        if r >= 0:
            self.tbl_f.removeRow(r)
        self._refresh_points_status()

    def points_from_table(self) -> list:
        """The table as ``[[x, f], ...]``: a cell that is a number (comma
        or point) as a float, any other as its text, so that the run says
        which (``method.gle_bad_points``) instead of the dialog dropping a
        row in silence."""
        out = []
        for r in range(self.tbl_f.rowCount()):
            row = []
            for c in range(2):
                item = self.tbl_f.item(r, c)
                text = (item.text() if item is not None else "").strip()
                try:
                    row.append(float(text.replace(",", ".")))
                except ValueError:
                    row.append(text)
            out.append(row)
        return out

    def _refresh_points_status(self, *_args) -> None:
        if not hasattr(self, "lbl_f"):
            return
        from ogr_slip2d.methods.gle import (POINTS_PROBLEMS,
                                            interslice_points_problem)
        why = interslice_points_problem(self.points_from_table())
        if why is None:
            self.lbl_f.setText(tr("The points define the function."))
        else:
            self.lbl_f.setText(tr("The points do not define a function: "
                                  "%s.") % tr(POINTS_PROBLEMS[why]))

    def _refresh_interslice(self, *_args) -> None:
        gle = self.checkboxes.get(LEM.GLE_MORGENSTERN_PRICE.value)
        gle_on = bool(gle is not None and gle.isChecked())
        self.cbo_f.setEnabled(gle_on)
        if hasattr(self, "tbl_f"):
            points_on = gle_on and self.cbo_f.currentData() == "points"
            for w in (self.tbl_f, self.btn_f_add, self.btn_f_del,
                      self.lbl_f):
                w.setEnabled(points_on)
            self.tbl_f.setToolTip("" if points_on else tr(
                "Read only by GLE / Morgenstern-Price with the interslice "
                "force function «Defined by Points»."))
        prescribed = [self.checkboxes.get(mid)
                      for mid in self._PRESCRIBED_THETA]
        self.cbo_zf.setEnabled(
            any(cb is not None and cb.isChecked() for cb in prescribed))

    def apply(self) -> None:
        self.s.methods.enabled_methods = [
            k for k, cb in self.checkboxes.items() if cb.isChecked()
        ]
        self.s.methods.num_slices = kept_value(self.spn_slices)
        self.s.methods.tolerance = kept_value(self.dsp_tol)
        self.s.methods.max_iterations = kept_value(self.spn_iter)
        self.s.methods.interslice_function = self.cbo_f.currentData()
        # v0.1.571 (D481) -- the table is written when the function is the
        # one defined by points; with another, the stored points stay, so
        # trying another shape does not throw the user's points away.
        if self.cbo_f.currentData() == "points":
            self.s.methods.interslice_points = self.points_from_table()
        self.s.methods.interslice_forces = self.cbo_zf.currentData()
        # v0.1.566 (D536) -- in ``advanced``; see where the box is built.
        self.s.advanced.zero_strength_in_tension = (
            self.chk_tension_floor.isChecked())
        # v0.1.584 (D544, D500, D501) -- see ``_p11d_rows``
        # A box rounds what it shows (1/3 is 0.333): a value left untouched
        # keeps the stored one, so opening and accepting the dialog does not
        # rewrite the file nor make the results stale.
        self.s.advanced.corps1_interslice_angle_deg = (
            kept_value(self.dsp_corps1_angle)
            if self.chk_corps1_angle.isChecked() else None)
        self.s.advanced.ordinary_pore_force = (
            self.cbo_ordinary_water.currentData())
        self.s.advanced.janbu_gps_thrust_ratio = kept_value(
            self.dsp_janbu_ratio)
        # v0.1.464 (D357)
        sa = self.s.sarma
        sa.num_slices = kept_value(self.spn_sarma_n)
        sa.tolerance = kept_value(self.dsp_sarma_tol)
        sa.max_iterations = kept_value(self.spn_sarma_iter)
        sa.slice_angles = self.cbo_sarma_angles.currentData()
        sa.interslice_strength = self.cbo_sarma_strength.currentData()
        sa.interslice_cohesion = kept_value(self.dsp_sarma_c)
        sa.interslice_phi = kept_value(self.dsp_sarma_phi)
        sa.boundaries_at_materials = self.chk_sarma_contacts.isChecked()
        sa.shear_sense = self.cbo_sarma_sense.currentData()


# ----------------------------------------------------------------------
class _GroundwaterPage(QWidget):
    def __init__(self, s: ProjectSettings) -> None:
        super().__init__()
        self.s = s
        from PySide6.QtWidgets import QCheckBox, QGroupBox, QVBoxLayout

        root = QVBoxLayout(self)
        # Basic
        basic = QGroupBox(tr("Basic"))
        form = QFormLayout(basic)

        self.cbo_method = QComboBox()
        for m in GroundwaterMethod:
            # v0.1.321 (D300) — the combo showed the stored identifier
            # (``grid_total_head``) in every language.
            self.cbo_method.addItem(groundwater_method_label(m), m.value)
        select_stored_value(self.cbo_method, s.groundwater.method)

        self.dsp_gamma = NumberBox()
        self.dsp_gamma.setRange(0.1, 50.0); self.dsp_gamma.setDecimals(3)
        keep_value(self.dsp_gamma, s.groundwater.pore_fluid_unit_weight)
        self.dsp_gamma.setSuffix(" kN/m³")

        self.dsp_hu = NumberBox()
        self.dsp_hu.setRange(0.0, 1.0); self.dsp_hu.setDecimals(3)
        keep_value(self.dsp_hu, s.groundwater.default_hu)
        self.dsp_hu.setToolTip(
            tr("Default Hu coefficient (0..1) — multiplies the vertical "
            "distance to a Water Surface to obtain the pressure head.")
        )

        self.cb_auto_hu = QCheckBox(tr("Auto Hu (compute from water-surface slope)"))
        self.cb_auto_hu.setChecked(s.groundwater.auto_hu)
        self.cb_auto_hu.setToolTip(
            tr("Hu = cos²(α), where α is the inclination of the water "
            "surface above the slice. For a horizontal water table "
            "α=0 and Hu=1.")
        )

        # v0.1.125 — the cap on matric suction. Off by default, which is
        # both the reference default and what this program did before it
        # existed; when it is off there is NO upper limit on the negative
        # pore pressure that reaches the strength calculation, and a
        # long-drained slope can be handed a suction cohesion nothing
        # measured.
        cut = s.groundwater.negative_pore_pressure_cutoff
        self.cb_ucut = QCheckBox(tr("Negative pore pressure cutoff"))
        self.cb_ucut.setChecked(cut is not None)
        self.cb_ucut.setToolTip(tr(
            "Caps the matric suction used in the shear strength. It bites "
            "wherever a material declares Unsaturated Shear Strength "
            "parameters — EITHER of them: with phi_b it bounds the extra "
            "cohesion, and with an air entry value it bounds the negative "
            "pore pressure itself. Only a material with both at zero is "
            "unaffected."
        ))
        self.dsp_ucut = NumberBox()
        self.dsp_ucut.setRange(0.0, 1e6)
        self.dsp_ucut.setDecimals(3)
        self.dsp_ucut.setSuffix(" kPa")
        keep_value(self.dsp_ucut, 100.0 if cut is None else cut,
                   None if cut is None else abs(cut))
        self.dsp_ucut.setEnabled(cut is not None)
        self.cb_ucut.toggled.connect(self.dsp_ucut.setEnabled)

        form.addRow(tr("Method:"), self.cbo_method)
        form.addRow(tr("Pore Fluid Unit Weight:"), self.dsp_gamma)
        form.addRow(tr("Default Hu:"), self.dsp_hu)
        form.addRow("", self.cb_auto_hu)
        form.addRow("", self.cb_ucut)
        form.addRow(tr("Cutoff value:"), self.dsp_ucut)
        root.addWidget(basic)

        # Advanced (Rapid Drawdown / Excess Pore Pressure)
        adv = QGroupBox(tr("Advanced"))
        af = QFormLayout(adv)

        # v0.1.74 — radio buttons, not checkboxes. The model has declared
        # the three advanced options mutually exclusive since v0.1.68
        # (``set_advanced_option``), but the interface offered two
        # independent checkboxes on this page and a third on the
        # Transient page, so the user could tick two and ``apply`` would
        # silently drop one. Radios make the exclusivity visible instead
        # of enforcing it behind the user's back.
        from PySide6.QtWidgets import QButtonGroup, QRadioButton
        self.rb_adv_none = QRadioButton(tr("None"))
        self.rb_transient = QRadioButton(tr("Transient groundwater"))
        self._adv_group = QButtonGroup(self)
        self.cb_excess = QRadioButton(
            tr("Calculate Excess Pore Pressure (B-bar method)"))
        self.cb_excess.setToolTip(tr(
            "Excess pore pressure from loading, on materials marked as "
            "undrained. This is a separate analysis from Rapid Drawdown, "
            "not a prerequisite for it: the two are mutually exclusive."
        ))

        self.cb_rapid = QRadioButton(tr("Rapid Drawdown analysis"))
        self.cb_rapid.setToolTip(tr(
            "Enables the Drawdown Line tool and computes the factor of "
            "safety after the drawdown. The water table is the INITIAL "
            "level and the drawdown line the final, lower one."
        ))

        # v0.1.68 — the four labels and the tooltips below used to bypass
        # tr() entirely (rule 2). The wording follows the usual naming of
        # each procedure so it stays searchable against the literature.
        self.cbo_drawdown = QComboBox()
        # v0.1.433 (D411) -- the names live in ogr_gui.labels, where the
        # coded notes read them too (they printed the identifiers)
        from ogr_gui.labels import DRAWDOWN_PROCEDURE, drawdown_procedure_label
        for val in DRAWDOWN_PROCEDURE:
            self.cbo_drawdown.addItem(drawdown_procedure_label(val), val)
        # v0.1.69 — B-bar used to be exempt from both requirements and
        # from the convention, which is what let it return the factor of
        # safety from before the drawdown. All four now share them.
        self.cbo_drawdown.setToolTip(tr(
            "All four procedures require the groundwater method to be "
            "Water Surfaces and at least one material marked as "
            "undrained. The three multi-stage ones also need an R or "
            "Kc=1 envelope on it; B-bar needs its B-bar coefficient."))
        select_stored_value(self.cbo_drawdown,
                            s.groundwater.rapid_drawdown_method)

        # The transient option lives here too, next to the two it is
        # exclusive with. Its solver parameters stay on the Transient
        # page; what moved is the CHOICE, which is what was being made
        # in two places and applied in page order.
        self.rb_transient.setToolTip(tr(
            "Staged transient seepage. Its solver options are on the "
            "Transient page, which this switch enables."))
        for button in (self.rb_adv_none, self.rb_transient,
                       self.cb_excess, self.cb_rapid):
            self._adv_group.addButton(button)
        option = s.groundwater.advanced_option()
        {
            None: self.rb_adv_none,
            "transient": self.rb_transient,
            "excess_pore_pressure": self.cb_excess,
            "rapid_drawdown": self.cb_rapid,
        }[option].setChecked(True)

        af.addRow("", self.rb_adv_none)
        af.addRow("", self.rb_transient)
        af.addRow("", self.cb_excess)
        af.addRow("", self.cb_rapid)
        af.addRow(tr("Drawdown method:"), self.cbo_drawdown)
        root.addWidget(adv)

        self.cb_rapid.toggled.connect(self._refresh_advanced)
        self._refresh_advanced()

    def _refresh_advanced(self) -> None:
        self.cbo_drawdown.setEnabled(self.cb_rapid.isChecked())

    def apply(self) -> None:
        self.s.groundwater.method = self.cbo_method.currentData()
        self.s.groundwater.pore_fluid_unit_weight = kept_value(self.dsp_gamma)
        self.s.groundwater.default_hu = kept_value(self.dsp_hu)
        self.s.groundwater.auto_hu = self.cb_auto_hu.isChecked()
        self.s.groundwater.negative_pore_pressure_cutoff = (
            kept_value(self.dsp_ucut) if self.cb_ucut.isChecked() else None)
        # v0.1.68 — go through set_advanced_option instead of writing the
        # three flags by hand. v0.1.74 — and read it from a radio group,
        # so "which of the three" has exactly one answer coming from
        # exactly one widget. The Transient page no longer decides this;
        # it only shows the solver options for the choice made here,
        # which is what stopped it from overwriting this page's decision
        # by virtue of being applied after it.
        for button, option in ((self.cb_rapid, "rapid_drawdown"),
                               (self.cb_excess, "excess_pore_pressure"),
                               (self.rb_transient, "transient")):
            if button.isChecked():
                self.s.groundwater.set_advanced_option(option)
                break
        else:
            self.s.groundwater.set_advanced_option(None)
        self.s.groundwater.rapid_drawdown_method = self.cbo_drawdown.currentData()


# ----------------------------------------------------------------------
class _SummaryPage(QWidget):
    def __init__(self, s: ProjectSettings) -> None:
        super().__init__()
        self.s = s
        form = QFormLayout(self)
        self.ed_title = QLineEdit(s.summary.title)
        self.ed_author = QLineEdit(s.summary.author)
        self.ed_company = QLineEdit(s.summary.company)
        self.ed_analysis = QLineEdit(s.summary.analysis)
        self.ed_comments = QPlainTextEdit("\n".join(s.summary.comments))
        form.addRow(tr("Project Title:"), self.ed_title)
        form.addRow(tr("Author:"), self.ed_author)
        form.addRow(tr("Company:"), self.ed_company)
        form.addRow(tr("Analysis:"), self.ed_analysis)
        form.addRow(tr("Comments:"), self.ed_comments)

    def apply(self) -> None:
        self.s.summary.title = self.ed_title.text()
        self.s.summary.author = self.ed_author.text()
        self.s.summary.company = self.ed_company.text()
        self.s.summary.analysis = self.ed_analysis.text()
        txt = self.ed_comments.toPlainText().splitlines()
        self.s.summary.comments = [l for l in txt if l.strip()]


# ----------------------------------------------------------------------
class ProjectSettingsDialog(QDialog):
    """Tree-navigated project settings editor.

    Apply writes into the settings it was given at once. v0.1.305 (D306)
    — and says so (``settings_applied``); the window runs the dialog inside
    one undo step, so its Cancel puts back what Apply wrote.

    v0.1.310 (D309) — Restore Defaults writes nothing: it puts the values
    the pages show back to their defaults, and Apply or OK writes them.
    """

    settings_applied = Signal()

    def __init__(self, settings: ProjectSettings, parent=None,
                 project=None) -> None:
        super().__init__(parent)
        # v0.1.421 (D363) -- the window's name, not the menu entry's «...»
        self.setWindowTitle(tr("Project Settings"))
        self.settings = settings
        # v0.1.127 — optional, and only the Seismic page reads it: the
        # seismic records are project data and not settings, so the page
        # that chooses one has to see the list. Optional because six
        # callers construct this dialog with settings alone, and none of
        # them should have to change to go on working.
        self.project = project
        # v0.1.310 (D309) — what the pages edit: the settings themselves,
        # until Restore Defaults; from then on a copy of them, which Apply
        # writes into the settings field by field.
        self._edited = settings

        layout = QHBoxLayout(self)

        # v0.1.326 (D320) — as wide as its longest page name (``_fit_nav``):
        # a maximum of 180 px, the only part of the dialog that could give
        # way, cut «Agua subterránea» to «Agua sub» and narrower still in
        # the dark theme.
        self.nav = QListWidget()
        self.nav.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        layout.addWidget(self.nav)

        self.stack = QStackedWidget()

        self.pages: list[QWidget] = []
        self._build_pages()

        self.nav.currentRowChanged.connect(self.stack.setCurrentIndex)
        self.nav.setCurrentRow(0)

        buttons = QDialogButtonBox(
            QDialogButtonBox.Ok
            | QDialogButtonBox.Apply
            | QDialogButtonBox.Cancel
            | QDialogButtonBox.RestoreDefaults
        )
        buttons.accepted.connect(self._ok)
        buttons.rejected.connect(self.reject)
        buttons.button(QDialogButtonBox.Apply).clicked.connect(self._apply)
        restore = buttons.button(QDialogButtonBox.RestoreDefaults)
        restore.clicked.connect(self._defaults)
        restore.setToolTip(tr(
            "Puts the values shown on these pages back to their defaults. "
            "Nothing is written until Apply or OK; settings edited "
            "elsewhere (the search grid, the slope limits, back analysis, "
            "the transient stages) are kept."))
        # v0.1.326 (D320) — the stack and the buttons in one column; the
        # layout it replaced added both, took them out again and left an
        # empty layout behind.
        container = QWidget()
        vbox = QVBoxLayout(container)
        vbox.addWidget(self.stack)
        vbox.addWidget(buttons)
        layout.addWidget(container, 1)
        open_at_content_size(self, QSize(720, 480))

    # ------------------------------------------------------------------
    # v0.1.74 — the nine pages, in one list. ``_defaults`` used to
    # rebuild them from a SECOND, shorter hand-written sequence, so
    # pressing Restore Defaults deleted five of the nine until the dialog
    # was closed and reopened. Two lists of the same thing is one list
    # too many.
    _PAGES = (
        # v0.1.9 — Surface Search is NOT here: it lives in
        # Surfaces → Surface Options, following the reference. v0.1.310
        # (D309) — and the _SearchPage class this module kept unused since
        # then is gone: it read as if this dialog showed five search fields.
        ("General", "_GeneralPage"),
        ("Methods", "_MethodsPage"),
        ("Groundwater", "_GroundwaterPage"),
        ("Transient", "_TransientPage"),
        ("Statistics", "_StatisticsPage"),
        ("Random Numbers", "_RandomNumbersPage"),
        ("Design Standard", "_DesignStandardPage"),
        ("Advanced", "_AdvancedPage"),
        ("Seismic", "_SeismicPage"),
        ("Project Summary", "_SummaryPage"),
    )

    def _make_page(self, cls_name: str, settings: ProjectSettings) -> QWidget:
        cls = globals()[cls_name]
        return (cls(settings, self.project) if cls_name == "_SeismicPage"
                else cls(settings))

    def _build_pages(self) -> None:
        for label, cls_name in self._PAGES:
            self._add_page(label, self._make_page(cls_name, self._edited))
        self._refresh_page_gates()

    def _add_page(self, label: str, widget: QWidget) -> None:
        # v0.1.321 (D300) — the English label stays the page's identity
        # (``_refresh_page_gates`` compares it); only the shown text is
        # translated.
        self.nav.addItem(tr(label))
        # v0.1.326 (D320) — every page scrolls up and down when it is taller
        # than the dialog, instead of squeezing its last note out of sight
        # (Design Standard cut its footer); ``pages`` keeps the page itself.
        scroll = VerticalScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(widget)
        self.stack.addWidget(scroll)
        self.pages.append(widget)
        self._fit_nav()

    def _fit_nav(self) -> None:
        """The page list as wide as its widest name, in this language and
        this theme (the stylesheet's padding is in ``sizeHintForColumn``)."""
        self.nav.setFixedWidth(list_width(self.nav))

    def _refresh_page_gates(self) -> None:
        """Grey out the pages whose analysis is switched off.

        The reference disables its Transient page until the transient
        groundwater option is on, and says so on the page itself. Ours
        offered a solver tolerance for an analysis that was not going to
        run.
        """
        on = bool(self._edited.groundwater.transient)
        for row, (label, _) in enumerate(self._PAGES):
            if label == "Transient":
                item = self.nav.item(row)
                if item is not None:
                    item.setFlags(
                        item.flags() | Qt.ItemIsEnabled if on
                        else item.flags() & ~Qt.ItemIsEnabled)
                # The whole page, label included: since v0.1.74 it holds
                # only solver options, and the switch that enables them
                # lives on the Groundwater page.
                page = self.pages[row]
                for child in page.findChildren(QWidget):
                    child.setEnabled(on)

    def _apply(self) -> None:
        for p in self.pages:
            if hasattr(p, "apply"):
                p.apply()
        if self._edited is not self.settings:
            _copy_fields(self._edited, self.settings)
        self._refresh_page_gates()
        self.settings_applied.emit()

    def _ok(self) -> None:
        self._apply()
        self.accept()

    def _defaults(self) -> None:
        """Put the values the pages show back to their defaults.

        v0.1.310 (D309) — it replaced the whole settings with a fresh
        ``ProjectSettings``, at once, and the 80 of 152 fields that no page
        shows went with them: every search option (the grid, the slope
        limits, the axis), the back analysis, the stages and the initial
        state of a transient, the seed, the date the project was created.
        Now each page is built on a fresh ``ProjectSettings``, so it shows
        the defaults, and applies itself to a COPY of the settings: what
        goes back is what its own ``apply`` writes, with no second list of
        fields to drift from the pages (the fault v0.1.74 took out of this
        method). Nothing reaches the settings until Apply or OK, as in
        Surface Options.
        """
        fresh = ProjectSettings()
        edited = copy.deepcopy(self.settings)
        for _label, cls_name in self._PAGES:
            page = self._make_page(cls_name, fresh)
            page.s = _part_of(edited, fresh, page.s)
            page.apply()
            page.deleteLater()
        self._edited = edited
        # Rebuild pages (cheap) — all of them, from the one list.
        self.nav.clear()
        while self.stack.count():
            w = self.stack.widget(0)
            self.stack.removeWidget(w)
            w.deleteLater()
        self.pages.clear()
        self._build_pages()
        self.nav.setCurrentRow(0)


# ======================================================================
# v0.1.52 (phase M2) — the five pages the specification describes and the
# dialog lacked. The data already existed in the model and was reachable
# from other dialogs; what was missing was the central place to see and
# change it.
# ======================================================================
class _TransientPage(QWidget):
    """Staged transient groundwater analysis.

    Editing the stage TABLE stays in the Groundwater menu, where the
    boundary conditions it depends on also live; this page holds the
    solver options and reports how many stages are defined, so the user
    can see at a glance whether a transient run is configured at all.
    """

    def __init__(self, settings) -> None:
        super().__init__()
        self.s = settings.groundwater
        form = QFormLayout(self)

        # v0.1.74 — a read-only statement, not a second switch. This page
        # and the Groundwater page both used to write the advanced
        # option, and ``_apply`` runs the pages in order, so whichever
        # came later won: choosing Rapid Drawdown on Groundwater and
        # leaving this ticked silently gave you Transient. The choice now
        # has one home, and this is a label pointing at it.
        self.lbl_enabled = QLabel("")
        form.addRow(tr("Transient groundwater:"), self.lbl_enabled)
        self._refresh_enabled_label()

        self.lbl_stages = QLabel("")
        self._refresh_stage_label()
        form.addRow(tr("Stages defined:"), self.lbl_stages)

        self.sp_tol = NumberBox()
        self.sp_tol.setDecimals(9)
        self.sp_tol.setRange(1e-9, 1.0)
        keep_value(self.sp_tol, self.s.transient_tolerance)
        form.addRow(tr("Tolerance:"), self.sp_tol)

        self.sp_iter = QSpinBox()
        self.sp_iter.setRange(1, 1000)
        keep_value(self.sp_iter, self.s.transient_max_iterations)
        form.addRow(tr("Maximum iterations:"), self.sp_iter)

        self.sp_steps = QSpinBox()
        self.sp_steps.setRange(0, 100000)
        keep_value(self.sp_steps, self.s.transient_time_steps)
        self.sp_steps.setSpecialValueText(tr("Auto"))
        self.sp_steps.setToolTip(tr(
            "Number of time steps per stage. Auto derives it from the "
            "element size and the storage, so the water front cannot "
            "cross more than about one element per step."))
        form.addRow(tr("Number of time steps:"), self.sp_steps)

        note = QLabel(tr(
            "Stage times and the per-stage 'Calculate SF' flags are "
            "edited in Groundwater → Transient Groundwater, next to the "
            "boundary conditions they depend on."))
        note.setWordWrap(True)
        form.addRow("", note)

    def _refresh_stage_label(self) -> None:
        n = len(self.s.transient_stages or [])
        sf = len([x for x in (self.s.transient_stages or [])
                  if x.get("calculate_sf")])
        self.lbl_stages.setText(
            tr("%d stage(s), %d with a factor of safety") % (n, sf))

    def _refresh_enabled_label(self) -> None:
        self.lbl_enabled.setText(
            tr("On") if self.s.transient else
            tr("Off — switch it on under Groundwater → Advanced"))

    def apply(self) -> None:
        self._refresh_enabled_label()
        self.s.transient_tolerance = kept_value(self.sp_tol)
        self.s.transient_max_iterations = kept_value(self.sp_iter)
        self.s.transient_time_steps = kept_value(self.sp_steps)


class _SeismicPage(QWidget):
    """Seismic analysis: critical coefficient and Newmark displacement.

    Both are switches that change WHAT THE RUN REPORTS, and not merely how
    it is presented: with either on, the critical surface becomes the one
    with the lowest critical seismic coefficient instead of the one with
    the lowest factor of safety. The page says so out loud, because a
    control that changes the answer quietly is the fault this program
    keeps finding.

    v0.1.127.
    """

    def __init__(self, settings, project=None) -> None:
        super().__init__()
        self.s = settings.seismic
        self.project = project
        form = QFormLayout(self)

        self.cb_ky = QCheckBox(tr("Compute Ky for all surfaces"))
        self.cb_ky.setChecked(self.s.compute_ky)
        self.cb_ky.setToolTip(tr(
            "Report the horizontal seismic coefficient that brings each "
            "surface to the target factor of safety, and rank the "
            "surfaces by it."))
        form.addRow(tr("Critical acceleration:"), self.cb_ky)

        self.sp_target = NumberBox()
        self.sp_target.setDecimals(3)
        self.sp_target.setRange(0.001, 100.0)
        self.sp_target.setSingleStep(0.05)
        keep_value(self.sp_target, self.s.ky_target_fos)
        form.addRow(tr("Target factor of safety:"), self.sp_target)

        self.cb_newmark = QCheckBox(tr("Newmark displacements"))
        self.cb_newmark.setChecked(self.s.newmark)
        self.cb_newmark.setToolTip(tr(
            "Permanent displacement of a rigid sliding block, integrated "
            "from a seismic record above the critical acceleration."))
        form.addRow(tr("Permanent displacement:"), self.cb_newmark)

        self.cmb_record = QComboBox()
        self._fill_records()
        form.addRow(tr("Seismic record:"), self.cmb_record)

        self.cmb_polarity = QComboBox()
        self._polarities = (
            ("maximum", tr("Maximum of both polarities")),
            ("direct", tr("Direct polarity")),
            ("inverse", tr("Inverse polarity")),
            ("average", tr("Average of both polarities")),
        )
        for _value, label in self._polarities:
            self.cmb_polarity.addItem(label)
        values = [v for v, _ in self._polarities]
        if self.s.polarity in values:
            self.cmb_polarity.setCurrentIndex(values.index(self.s.polarity))
        form.addRow(tr("Displacements computed using:"), self.cmb_polarity)

        self.cb_upslope = QCheckBox(tr("Allow upslope displacement"))
        self.cb_upslope.setChecked(self.s.allow_upslope)
        self.cb_upslope.setToolTip(tr(
            "Off is the usual assumption: the resistance to upslope "
            "movement is taken as infinite, so the block moves only "
            "downslope."))
        form.addRow(tr("Direction:"), self.cb_upslope)

        self.sp_scale = NumberBox()
        self.sp_scale.setDecimals(4)
        self.sp_scale.setRange(0.0001, 1000.0)
        self.sp_scale.setSingleStep(0.1)
        keep_value(self.sp_scale, self.s.scale)
        self.sp_scale.setToolTip(tr(
            "Multiplies the accelerations of the record. Leave it at 1 to "
            "use the record as it was measured."))
        form.addRow(tr("Scale record by a factor of:"), self.sp_scale)

        # v0.1.499 (D437) -- and with upslope sliding allowed, the one that
        # moves the most: the net displacement does not fall with the Ky
        note = QLabel(tr(
            "With either option on, the critical surface reported is the "
            "one with the LOWEST Ky, which is not in general the one with "
            "the lowest factor of safety; with Newmark and upslope "
            "displacement allowed, it is the one with the largest net "
            "displacement. Records are defined under Loading."))
        note.setWordWrap(True)
        form.addRow("", note)

        self.cb_ky.toggled.connect(self._gate)
        self.cb_newmark.toggled.connect(self._gate)
        self._gate()

    # ------------------------------------------------------------------
    def _fill_records(self) -> None:
        self.cmb_record.clear()
        self._record_ids = [""]
        self.cmb_record.addItem(tr("(none)"))
        # v0.1.436 (D415) -- «Record» in the reader's language
        from ogr_gui.labels import record_label
        for rec in getattr(self.project, "seismic_records", None) or []:
            self.cmb_record.addItem(
                "%s %s %.3f g, %.1f s" % (record_label(rec.name), DASH,
                                          rec.pga, rec.duration))
            self._record_ids.append(rec.id)
        if self.s.record_id in self._record_ids:
            self.cmb_record.setCurrentIndex(
                self._record_ids.index(self.s.record_id))

    def _gate(self) -> None:
        """Grey out what the chosen analysis does not read.

        The reference gates its own page the same way, and the reason is
        rule 7 in miniature: a polarity no analysis reads is a control
        that does nothing.
        """
        self.sp_target.setEnabled(self.cb_ky.isChecked()
                                  or self.cb_newmark.isChecked())
        on = self.cb_newmark.isChecked()
        for widget in (self.cmb_record, self.cmb_polarity, self.cb_upslope,
                       self.sp_scale):
            widget.setEnabled(on)

    def apply(self) -> None:
        self.s.compute_ky = self.cb_ky.isChecked()
        self.s.ky_target_fos = kept_value(self.sp_target)
        self.s.newmark = self.cb_newmark.isChecked()
        index = max(0, self.cmb_record.currentIndex())
        ids = getattr(self, "_record_ids", [""])
        self.s.record_id = ids[index] if index < len(ids) else ""
        self.s.polarity = self._polarities[
            max(0, self.cmb_polarity.currentIndex())][0]
        self.s.allow_upslope = self.cb_upslope.isChecked()
        self.s.scale = kept_value(self.sp_scale)


class _StatisticsPage(QWidget):
    """Probabilistic and sensitivity analysis."""

    def __init__(self, settings) -> None:
        super().__init__()
        self.s = settings.statistics
        form = QFormLayout(self)

        self.chk_prob = QCheckBox(tr("Probabilistic analysis"))
        self.chk_prob.setChecked(bool(self.s.probabilistic_analysis))
        form.addRow("", self.chk_prob)
        self.chk_sens = QCheckBox(tr("Sensitivity analysis"))
        self.chk_sens.setChecked(bool(self.s.sensitivity_analysis))
        form.addRow("", self.chk_sens)

        self.cbo_type = QComboBox()
        for value, label in (("global_minimum", tr("Global Minimum")),
                             ("overall_slope", tr("Overall Slope"))):
            self.cbo_type.addItem(label, value)
        select_stored_value(self.cbo_type, self.s.analysis_type)
        self.cbo_type.setToolTip(tr(
            "Global Minimum reuses the deterministic critical surface for "
            "every sample. Overall Slope repeats the WHOLE search per "
            "sample: more rational, substantially slower."))
        form.addRow(tr("Analysis type:"), self.cbo_type)

        self.cbo_sampling = QComboBox()
        for value, label in (("monte_carlo", tr("Monte Carlo")),
                             ("latin_hypercube", tr("Latin Hypercube"))):
            self.cbo_sampling.addItem(label, value)
        select_stored_value(self.cbo_sampling, self.s.sampling_method)
        self.cbo_sampling.setToolTip(tr(
            "Latin Hypercube converges markedly faster: around 1000 of "
            "its samples match some 5000 Monte Carlo ones."))
        form.addRow(tr("Sampling method:"), self.cbo_sampling)

        self.sp_samples = QSpinBox()
        self.sp_samples.setRange(1, 1000000)
        keep_value(self.sp_samples, self.s.num_samples)
        form.addRow(tr("Number of samples:"), self.sp_samples)

        self.sp_intervals = QSpinBox()
        self.sp_intervals.setRange(2, 500)
        keep_value(self.sp_intervals, self.s.sensitivity_intervals)
        self.sp_intervals.setToolTip(tr(
            "Number of equal intervals each variable range is divided "
            "into for the sensitivity sweep."))
        form.addRow(tr("Sensitivity intervals:"), self.sp_intervals)

        note = QLabel(tr(
            "Random variables are defined in Statistics → Random "
            "Variables."))
        note.setWordWrap(True)
        form.addRow("", note)

    def apply(self) -> None:
        self.s.probabilistic_analysis = self.chk_prob.isChecked()
        self.s.sensitivity_analysis = self.chk_sens.isChecked()
        self.s.analysis_type = self.cbo_type.currentData()
        self.s.sampling_method = self.cbo_sampling.currentData()
        self.s.num_samples = kept_value(self.sp_samples)
        self.s.sensitivity_intervals = kept_value(self.sp_intervals)


class _RandomNumbersPage(QWidget):
    """Seed and generator for the probabilistic analysis."""

    def __init__(self, settings) -> None:
        super().__init__()
        self.s = settings.random_numbers
        form = QFormLayout(self)

        self.cbo_method = QComboBox()
        for value, label in (("pseudo_random", tr("Pseudo-random")),
                             ("random", tr("Random"))):
            self.cbo_method.addItem(label, value)
        select_stored_value(self.cbo_method, self.s.method)
        self.cbo_method.currentIndexChanged.connect(self._on_method)
        form.addRow(tr("Generation:"), self.cbo_method)

        self.sp_seed = QSpinBox()
        self.sp_seed.setRange(0, 2147483647)
        keep_value(self.sp_seed, int(self.s.seed))
        form.addRow(tr("Seed:"), self.sp_seed)

        # v0.1.74 — the Latin Hypercube stratification switch, which the
        # model has carried since the page was written and nothing read.
        self.chk_lhs = QCheckBox(
            tr("Share one Latin Hypercube stratification across variables"))
        self.chk_lhs.setChecked(bool(self.s.lhs_correlate))
        self.chk_lhs.setToolTip(tr(
            "Sample i then sits in the same stratum of every variable, so "
            "they move together. It answers a different question from the "
            "independent case and usually widens the spread. No effect on "
            "Monte Carlo, which has no strata to share."))
        form.addRow("", self.chk_lhs)

        note = QLabel(tr(
            "A pseudo-random stream is reproducible: the same seed gives "
            "the same answer, which is what makes a probabilistic result "
            "defensible in a report and comparable between runs. A random "
            "stream is seeded from the clock, so successive runs explore "
            "differently — useful to check that a conclusion is not an "
            "artefact of one seed."))
        note.setWordWrap(True)
        form.addRow("", note)

        # v0.1.74 — this page is now the one that decides. Until this
        # version the model held TWO seeds: this one, which had a whole
        # page and which nothing read, and one under Statistics with no
        # widget at all, which is the one the analysis actually used.
        scope = QLabel(tr(
            "Applies to the probabilistic and sensitivity analyses and "
            "to the random surface searches (Slope, Block, Path and "
            "Simulated Annealing). Grid and Auto Refine enumerate their "
            "surfaces, so nothing there is drawn at random."))
        scope.setWordWrap(True)
        form.addRow("", scope)
        self._on_method()

    def _on_method(self, *_a) -> None:
        # The seed is meaningless for a clock-seeded run, so it is
        # disabled rather than left to look effective.
        self.sp_seed.setEnabled(
            self.cbo_method.currentData() == "pseudo_random")

    def apply(self) -> None:
        self.s.method = self.cbo_method.currentData()
        self.s.seed = kept_value(self.sp_seed)
        self.s.lhs_correlate = self.chk_lhs.isChecked()


class _DesignStandardPage(QWidget):
    """Partial factors on actions and material properties."""

    def __init__(self, settings) -> None:
        super().__init__()
        self.s = settings.design_standard
        form = QFormLayout(self)

        self.chk_enabled = QCheckBox(tr("Apply partial factors"))
        self.chk_enabled.setChecked(bool(self.s.enabled))
        self.chk_enabled.toggled.connect(self._on_enabled)
        form.addRow("", self.chk_enabled)

        self.cbo_std = QComboBox()
        # v0.1.434 (D412) -- the names of ``labels.DESIGN_STANDARD``, the
        # table the notes and the report name a standard by («Custom
        # standard» / «Norma personalizada», the owner's decision). «none»
        # keeps its own key: v0.1.325 (D318) -- «Norma de diseño: Ninguna»,
        # where the generic «None» read «Ninguno»
        from ogr_gui.labels import DESIGN_STANDARD
        for value in DESIGN_STANDARD:
            label = (tr("No standard") if value == "none"
                     else tr(DESIGN_STANDARD[value]))
            self.cbo_std.addItem(label, value)
        select_stored_value(self.cbo_std, self.s.standard)
        self.cbo_std.currentIndexChanged.connect(self._on_standard)
        form.addRow(tr("Design standard:"), self.cbo_std)

        self.factors = {}
        # v0.1.225 (D224) — the four material categories of the reference
        # (c', tan φ', cu and the shear strength of the other models), and
        # the resistance factor, which divides all four.
        # v0.1.242 (D226a) — the permanent action splits in two: the
        # weight of a slice whose base drives the sliding takes the
        # unfavourable factor, that of one whose base resists it the
        # favourable one. Their ranges are the bound the analysis checks
        # (``rules.design_action_factors_refusal``), so the page cannot
        # hold a pair the run would refuse.
        lo, hi = 0.1, 10.0
        bound = PERMANENT_ACTION_FACTOR_BOUND
        for attr, label, (a, b) in (
            ("factor_permanent", tr("Permanent actions, unfavourable:"),
             (bound, hi)),
            ("factor_permanent_favourable",
             tr("Permanent actions, favourable:"), (lo, bound)),
            # v0.1.243 (D226b) — and the variable action, whose favourable
            # factor is 0 in the Eurocode: a load that would help is left
            # out.
            ("factor_variable", tr("Variable actions, unfavourable:"),
             (bound, hi)),
            ("factor_variable_favourable",
             tr("Variable actions, favourable:"), (0.0, bound)),
            ("factor_cohesion", tr("Cohesion:"), (lo, hi)),
            ("factor_friction", tr("tan(friction angle):"), (lo, hi)),
            ("factor_undrained", tr("Undrained strength cu:"), (lo, hi)),
            ("factor_shear_strength", tr("Shear strength (other models):"),
             (lo, hi)),
            ("factor_unit_weight", tr("Unit weight:"), (lo, hi)),
            ("factor_resistance", tr("Resistance:"), (lo, hi)),
            # v0.1.245 (D226d) — on kh and kv, 1 in every preset.
            ("factor_seismic", tr("Seismic coefficients:"), (lo, hi)),
        ):
            sp = NumberBox()
            sp.setDecimals(3)
            sp.setRange(a, b)
            sp.setSingleStep(0.05)
            keep_value(sp, float(getattr(self.s, attr, 1.0)))
            self.factors[attr] = sp
            form.addRow(label, sp)

        # v0.1.242 (D226a) — the soil above a surface is one action from
        # one source (Bond et al. 2013), so by default every slice takes
        # the unfavourable factor. Off, the dip of each slice's base
        # decides, and the favourable factor starts to be read.
        # v0.1.326 (D320) — this and the anchors option wrap: on one line
        # they set the minimum width of the whole dialog (740 px in Spanish)
        self.chk_single_source = WrappingCheckBox(tr(
            "Single source: the unfavourable factor on the weight of every "
            "slice"))
        self.chk_single_source.setChecked(
            bool(getattr(self.s, "single_source_weight", True)))
        self.chk_single_source.setToolTip(tr(
            "The weight of the soil above the surface is one permanent "
            "action: with this on, every slice takes the unfavourable "
            "factor. Off, a slice whose base drives the sliding takes the "
            "unfavourable factor, and one whose base climbs against it the "
            "favourable one.") + "\n" + tr(
            # v0.1.524 (D461): the jump of Sarma's inclined faces
            "Off, with Sarma and Ru, the face between a wedge that drives "
            "and one that resists takes the factor of the wedge it leans "
            "over, so the factor of safety jumps as that face crosses the "
            "vertical: -0.6 % with Ru 0.3 and 6 wedges, -2 % with Ru 0.6, "
            "on a test circle. On, there is no jump."))
        self.chk_single_source.toggled.connect(
            lambda _on: self._on_enabled(self.chk_enabled.isChecked()))
        form.addRow("", self.chk_single_source)

        # v0.1.245 (D226d) — what the two remaining action-side choices of
        # the reference say, here: γγ divides like every material factor,
        # and γG reaches the stress a support's bond reads only on request.
        self.factors["factor_unit_weight"].setToolTip(tr(
            "Divides the unit weights, as every material factor divides its "
            "property."))
        self.chk_anchor = WrappingCheckBox(tr(
            "Anchors: the permanent-action factor on the effective stress of "
            "the bond"))
        self.chk_anchor.setChecked(
            bool(getattr(self.s, "anchor_permanent_factor", False)))
        self.chk_anchor.setToolTip(tr(
            "Off by default: a heavier column above a support makes a "
            "stronger anchor, so the factor that makes the driving side "
            "heavier would make the anchor stronger too. On, it multiplies "
            "the soil and the permanent loads above the bond; the variable "
            "loads never."))
        form.addRow("", self.chk_anchor)

        # v0.1.434 (review) -- the entry by the name the combo gives it,
        # which the owner's decision changed («Custom standard»)
        from ogr_gui.labels import DESIGN_STANDARD
        note = QLabel(tr(
            "Off by default: applying partial factors silently would "
            "change every factor of safety previously compared against, "
            "so it has to be an explicit choice. Selecting a standard "
            "loads its factors; choose {0} to enter your own.").format(
                tr(DESIGN_STANDARD["custom"])))
        note.setWordWrap(True)
        form.addRow("", note)
        self._on_enabled(self.chk_enabled.isChecked())

    def _on_enabled(self, on: bool) -> None:
        self.cbo_std.setEnabled(bool(on))
        custom = self.cbo_std.currentData() == "custom"
        for sp in self.factors.values():
            sp.setEnabled(bool(on) and custom)
        # Not a factor of the standard but how the permanent ones are laid
        # on the slices, so it is open for a named standard too; and with
        # it on the favourable factor is read by nothing (rule 7).
        self.chk_single_source.setEnabled(bool(on))
        self.chk_anchor.setEnabled(bool(on))
        if self.chk_single_source.isChecked():
            self.factors["factor_permanent_favourable"].setEnabled(False)

    def _on_standard(self, *_a) -> None:
        name = self.cbo_std.currentData()
        probe = type(self.s)()
        if probe.apply_preset(name):
            for attr, sp in self.factors.items():
                keep_value(sp, float(getattr(probe, attr, 1.0)))
        self._on_enabled(self.chk_enabled.isChecked())

    def apply(self) -> None:
        self.s.enabled = self.chk_enabled.isChecked()
        self.s.standard = self.cbo_std.currentData()
        for attr, sp in self.factors.items():
            setattr(self.s, attr, kept_value(sp))
        self.s.single_source_weight = self.chk_single_source.isChecked()
        self.s.anchor_permanent_factor = self.chk_anchor.isChecked()


class _AdvancedPage(QWidget):
    """Convergence and admissibility options."""

    def __init__(self, settings) -> None:
        super().__init__()
        self.s = settings.advanced
        # v0.1.540 (D137) -- the search the project runs, for the processes
        # label: only the Grid Search shares its surfaces out, and the label
        # promised N processes whatever the search was.
        self._search_method = getattr(getattr(settings, "search", None),
                                      "search_method", "grid")
        form = QFormLayout(self)

        self.chk_tensile = QCheckBox(tr("Tensile stress check"))
        self.chk_tensile.setChecked(bool(self.s.check_tensile_stresses))
        self.chk_tensile.setToolTip(tr(
            "Rejects a surface with tension on a slice base. Applied "
            "AFTER the factor of safety converges, over a percentage of "
            "slices measured from the toe."))
        form.addRow("", self.chk_tensile)

        # v0.1.74 — the companion the page never had. The engine has
        # accepted it since v0.1.32; without a control the 95 % default
        # was the only reachable value.
        self.sp_tensile_pct = NumberBox()
        self.sp_tensile_pct.setDecimals(1)
        self.sp_tensile_pct.setRange(1.0, 100.0)
        self.sp_tensile_pct.setSuffix(" %")
        keep_value(self.sp_tensile_pct, self.s.tensile_percent)
        self.sp_tensile_pct.setToolTip(tr(
            "Percentage of slices, counted from the toe, over which the "
            "tensile check applies."))
        form.addRow(tr("Percentage of slices:"), self.sp_tensile_pct)
        self.chk_tensile.toggled.connect(self._refresh)

        # v0.1.126 — the swarm's own switch, where the reference puts it.
        self.chk_pso_enhanced = QCheckBox(
            tr("Use enhanced particle swarm algorithm"))
        self.chk_pso_enhanced.setChecked(bool(
            getattr(self.s, "pso_enhanced", True)))
        self.chk_pso_enhanced.setToolTip(tr(
            "At the end of each iteration the particles sitting on the "
            "highest factors are scattered again. It keeps a swarm that "
            "has collapsed onto one region still looking elsewhere."))
        form.addRow("", self.chk_pso_enhanced)

        # v0.1.174 (D115) — the label says the scope because the switch
        # does not have one scope. Six of the nine methods store it and
        # never consult it, and until now the only place that said so was
        # a changelog. The old tooltip is REPLACED and not extended: its
        # "7 passes instead of 19" was measured on Bishop and written as
        # a property of the SETTING, which is the same promise the file
        # was making.
        #
        # Nothing here is interpolated, unlike the Maximum iterations
        # tooltip next to it, and that is a difference and not an
        # oversight: that one quotes MAX_PASSES, an engine constant that
        # can move, while 7 and 19 are a MEASUREMENT on one circle, pinned
        # by ``test_project_settings_wiring_v174`` where it was taken. A
        # ``% (7, 19)`` here would be ceremony dressed as a guard.
        self.chk_steffensen = QCheckBox(
            tr("Accelerate convergence (Steffensen, scope differs by "
               "method)"))
        self.chk_steffensen.setChecked(bool(self.s.iterate_steffensen))
        self.chk_steffensen.setToolTip(tr(
            "Aitken extrapolation of the iteration on the factor of "
            "safety. Not every method has one to accelerate, and the "
            "setting is stored for all of them either way.\n\n"
            "Bishop simplified: yes, on circular surfaces. Its "
            "non-circular branch relaxes at 50 % instead.\n"
            "Janbu simplified and Janbu corrected: yes.\n"
            "Lowe-Karafiath and Corps of Engineers #1 and #2: no. They "
            "iterate on the factor of safety but are not wired to it.\n"
            "Ordinary/Fellenius: no, it has no iteration to accelerate.\n"
            "Spencer and GLE/Morgenstern-Price: no. They solve for the "
            "factor and the inter-slice force together, and extrapolating "
            "the factor alone leaves the force behind — measured, it "
            "costs passes and can lose the branch.\n\n"
            "Where it applies it converges to the same root: on the "
            "reference-validated circle both agree to 1e-11, in 7 passes "
            "instead of 19.")
            # v0.1.464 (D357) -- a sentence of its own
            + "\n\n" + tr("Sarma (non-vertical slices): no. It brackets the "
                          "factor of safety and closes on it by Brent's "
                          "method, which has no iteration to extrapolate.")
            # v0.1.586 (D501)
            + "\n" + tr("Janbu Generalized: no. Each pass of its line of "
                        "thrust solves the force balance as Lowe-Karafiath "
                        "does."))
        form.addRow("", self.chk_steffensen)

        # v0.1.97 — parallel search. Two controls and not one, because
        # "use the machine" and "use HOW MUCH of the machine" are
        # different questions: a run that takes every core makes the
        # computer unusable for anything else while it lasts.
        self.chk_parallel = QCheckBox(
            tr("Search surfaces in parallel"))
        self.chk_parallel.setChecked(bool(
            getattr(self.s, "parallel_search", True)))
        # v0.1.540 (D137) -- both tooltips said «a search» and «the
        # search», and seven of the eight searches never read either
        # setting: they run in one process.
        self.chk_parallel.setToolTip(tr(
            "Splits the circles of a Grid Search across several processes. "
            "The circles are independent, so the result is identical to "
            "the last bit; only the clock changes. The other searches run "
            "in one process: they draw their surfaces in sequence, each "
            "depending on the ones before."))
        form.addRow("", self.chk_parallel)

        self.sp_cpu_pct = QSpinBox()
        self.sp_cpu_pct.setRange(1, 100)
        self.sp_cpu_pct.setSingleStep(5)
        self.sp_cpu_pct.setSuffix(" %")
        keep_value(self.sp_cpu_pct, int(
            getattr(self.s, "parallel_cpu_percent", 50)))
        self.sp_cpu_pct.setToolTip(tr(
            "Share of the processors a Grid Search may occupy. Measured on "
            "the reference grid, the speed-up is flat from two processes "
            "upwards, so taking the whole machine buys nothing and "
            "freezes everything else you have open. The other searches use "
            "one process whatever this says."))
        form.addRow(tr("Processors to use:"), self.sp_cpu_pct)
        self.lbl_cpu = QLabel("")
        # v0.1.540 (D137): with a search that is not a Grid Search the label
        # carries a sentence, and in Spanish it would widen the page.
        self.lbl_cpu.setWordWrap(True)
        form.addRow("", self.lbl_cpu)
        self.chk_parallel.toggled.connect(self._refresh)
        self.sp_cpu_pct.valueChanged.connect(self._refresh)

        self.sp_initial = NumberBox()
        self.sp_initial.setDecimals(3)
        self.sp_initial.setRange(0.001, 100.0)
        keep_value(self.sp_initial, self.s.initial_fos)
        self.sp_initial.setToolTip(tr(
            "First trial value of the factor of safety. A starting "
            "point, not a floor."))
        form.addRow(tr("Initial factor of safety:"), self.sp_initial)

        self.sp_lmin = NumberBox()
        self.sp_lmin.setDecimals(3)
        # v0.1.543 (D473) -- the λ search never goes below the floor of its
        # calibrated grid, so a lower minimum changed nothing; the core's
        # rule refuses it (``lambda_range_refusal``). A file that already
        # carries a lower value shows it as it is, never clamped: the
        # analysis refuses it with the reason, and the user decides (a
        # clamp would rewrite a stored value in silence, D182 and D470).
        self.sp_lmin.setRange(min(MIN_LAMBDA_FLOOR, self.s.min_lambda), 10.0)
        keep_value(self.sp_lmin, self.s.min_lambda)
        self.sp_lmin.setToolTip(tr(
            "Lower end of the lambda range of Spencer and GLE / "
            "Morgenstern-Price. Their search starts at {0:g}, the low end "
            "of its calibrated grid, so a lower value would change "
            "nothing and the analysis refuses it.").format(MIN_LAMBDA_FLOOR))
        form.addRow(tr("Minimum lambda:"), self.sp_lmin)

        self.sp_lmax = NumberBox()
        self.sp_lmax.setDecimals(3)
        self.sp_lmax.setRange(-10.0, 10.0)
        keep_value(self.sp_lmax, self.s.max_lambda)
        self.sp_lmax.setToolTip(tr(
            "Search range for the interslice force scaling factor used by "
            "Spencer and GLE / Morgenstern-Price. It clips a calibrated "
            "grid rather than replacing it; narrowing it below 1.5 can "
            "exclude the solution, as the reference circle of the "
            "validation case needs lambda = 1.49."))
        form.addRow(tr("Maximum lambda:"), self.sp_lmax)

        # v0.1.121 — the ceiling on how steeply a slice base may turn.
        # Offered here rather than left in the file because a setting with
        # no editor is the defect D08 was spent on: thirteen fields, twelve
        # of them unreachable, all of them saved.
        self.sp_base_angle = NumberBox()
        self.sp_base_angle.setDecimals(1)
        self.sp_base_angle.setRange(1.0, 90.0)
        self.sp_base_angle.setSuffix(" °")
        keep_value(self.sp_base_angle,
            float(getattr(self.s, "max_base_angle_deg", 80.0)))
        # v0.1.190, defect D110 — the label and the tooltip now say WHAT
        # THIS REACHES, because there are two ceilings on a base angle and
        # this is the one that reaches less. The field name in the .ogr is
        # unchanged (compatibility); only what the user is told changed.
        self.sp_base_angle.setToolTip(tr(
            "A slice base steeper than this is not a shear plane, and the "
            "limit-equilibrium equations lose their conditioning against "
            "it. It applies ONLY to surfaces a weak layer has clipped, "
            "where a layer that simply stops leaves a near-vertical step. "
            "Every other surface is capped instead by the m-alpha check, "
            "which in purely cohesive soil is a ceiling of 78.5 deg on "
            "the base angle."))
        form.addRow(tr("Maximum base angle on weak-layer clips:"),
                    self.sp_base_angle)
        # v0.1.158, defect D106 — the range this spin box offers ends at
        # the one value that switches the ceiling OFF, because the engine
        # reads it as ``0 < limit < 90``. The range is deliberately NOT
        # narrowed to 89.9: a project already saved with 90 would then be
        # shown clamped, and pressing OK would write 89.9 over it, turning
        # "no ceiling" into "a ceiling" in the user's own file without
        # anyone asking for it. Saying what the value does is the change
        # that costs nothing.
        self.lbl_base_angle = QLabel("")
        self.lbl_base_angle.setWordWrap(True)
        form.addRow("", self.lbl_base_angle)
        self.sp_base_angle.valueChanged.connect(self._refresh)

        # v0.1.74 — offered, so it is reachable, but OFF by default. The
        # v0.1.84 — the note below used to explain why this diverged from
        # the reference's default. It does not diverge: the reference
        # screens with m-alpha by default and counts the rejects as error
        # -112. The note now says what the check DOES to the results,
        # which is what a user needs at the moment they read it.
        self.chk_m_alpha = QCheckBox(tr("Check m-alpha < 0.2"))
        self.chk_m_alpha.setChecked(bool(self.s.check_m_alpha))
        self.chk_m_alpha.setToolTip(tr(
            "Rejects surfaces whose base normal denominator falls below "
            "0.2 (Whitman and Bailey, 1967). In purely cohesive soil that "
            "denominator is the cosine of the base angle exactly, so the "
            "check becomes a ceiling of 78.5 deg on it. Applied to Bishop "
            "simplified, both Janbu, Spencer and GLE / Morgenstern-Price; "
            "the other methods are not screened by it."))
        form.addRow("", self.chk_m_alpha)

        # v0.1.418 (D355) -- without the reference's error code, which the
        # note handed the reader as if it were a word of the program
        note = QLabel(tr(
            "The m-alpha check is ON by default, as in the reference, "
            "which screens surfaces with it. Surfaces it rejects are "
            "marked inadmissible: they keep their factor of safety and "
            "stay in the results; they are only barred from being the "
            "critical surface, unless the next box says otherwise."))
        note.setWordWrap(True)
        form.addRow("", note)

        # v0.1.634 (D492, the owner's decision of 2026-12-13; OGR-Core
        # 0.2.39) -- which surface is published as the critical one. Off, the
        # lowest admissible: what the program always did.
        self.chk_any_critical = QCheckBox(tr(
            "Let an inadmissible surface be the critical one"))
        self.chk_any_critical.setChecked(
            bool(self.s.critical_includes_inadmissible))
        self.chk_any_critical.setToolTip(tr(
            "Off, the critical surface is the lowest of the admissible ones, "
            "and the analysis notes say when a lower inadmissible surface was "
            "passed over. On, it is the lowest of all the valid ones, "
            "whichever check rejects it (m-alpha, tension on the bases or "
            "between slices), and the notes say so and give the critical one "
            "among the admissible, if any. The statistics, the sensitivity and the back analysis "
            "follow it. Optimize Surfaces still walks through admissible "
            "surfaces only."))
        form.addRow("", self.chk_any_critical)
        self._refresh()

    def _refresh(self) -> None:
        """The percentage decides nothing with the check switched off."""
        self.sp_tensile_pct.setEnabled(self.chk_tensile.isChecked())
        on = self.chk_parallel.isChecked()
        self.sp_cpu_pct.setEnabled(on)
        # Say how many processes the percentage actually buys on THIS
        # machine: a share is not a number the user can act on, and the
        # rounding is downward, so 30 % of four processors is one.
        #
        # v0.1.540 (D137) -- by the engine's own rule (`workers_for_share`),
        # not a copy of it, and for the search the project runs: with any
        # other than the Grid Search the answer is one, and the label says
        # why rather than promising processes nobody starts.
        import os as _os
        from ogr_slip2d.search import PARALLEL_SEARCH_METHODS, workers_for_share
        total = _os.cpu_count() or 1
        method = getattr(self._search_method, "value", self._search_method)
        n = (workers_for_share(self.sp_cpu_pct.value(), method, total)
             if on else 1)
        text = "%s %d %s %d" % (tr("On this computer:"), n, tr("of"), total)
        if on and method not in PARALLEL_SEARCH_METHODS:
            from ogr_gui.labels import search_method_label
            text += " — " + tr(
                "{search} runs in one process; only the Grid Search splits "
                "its surfaces").format(search=search_method_label(method))
        self.lbl_cpu.setText(text)
        # And what the base-angle value in the box actually does. Only
        # the open interval applies a ceiling at all; both ends remove it.
        #
        # v0.1.190 (D110) — three branches and not two, because between
        # the m-alpha ceiling and 90 this setting is looser than what is
        # already in force, so it never bites there. The threshold is
        # COMPUTED from the limit and not typed: move M_ALPHA_LIMIT and
        # this label moves with it.
        import math as _math

        from ogr_slip2d.checks import M_ALPHA_LIMIT as _MAL
        ceiling = _math.degrees(_math.acos(_MAL))
        v = self.sp_base_angle.value()
        if not (0.0 < v < 90.0):
            txt = tr("At 90 deg this ceiling is switched off: no surface a "
                     "weak layer clips is discarded for the steepness of "
                     "its base. The m-alpha check still caps every "
                     "screened surface at 78.5 deg where phi = 0.")
        elif v >= ceiling:
            txt = tr("Applies only to surfaces a weak layer has clipped. "
                     "Where phi = 0 the m-alpha check caps the base at "
                     "78.5 deg, which is tighter than this value, so this "
                     "one never bites there.")
        else:
            txt = tr("Applies only to surfaces a weak layer has clipped, "
                     "and there it is the tighter of the two ceilings. "
                     "Every other surface is capped at 78.5 deg by the "
                     "m-alpha check where phi = 0.")
        self.lbl_base_angle.setText(txt)

    def apply(self) -> None:
        self.s.parallel_search = self.chk_parallel.isChecked()
        self.s.parallel_cpu_percent = int(kept_value(self.sp_cpu_pct))
        self.s.check_tensile_stresses = self.chk_tensile.isChecked()
        self.s.tensile_percent = kept_value(self.sp_tensile_pct)
        self.s.check_m_alpha = self.chk_m_alpha.isChecked()
        self.s.iterate_steffensen = self.chk_steffensen.isChecked()
        self.s.initial_fos = kept_value(self.sp_initial)
        self.s.min_lambda = kept_value(self.sp_lmin)
        self.s.max_lambda = kept_value(self.sp_lmax)
        self.s.max_base_angle_deg = kept_value(self.sp_base_angle)
        self.s.pso_enhanced = self.chk_pso_enhanced.isChecked()
        self.s.critical_includes_inadmissible = (
            self.chk_any_critical.isChecked())
