# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
Dialogs for boundary editing operations (v0.1.2).

Contains:
    - EditCoordinatesDialog (spreadsheet-style (X,Y) editor)
    - ScaleDialog / RotateDialog / ExpandShrinkDialog
    - ChangeSlopeAngleDialog
    - ConvertBoundaryDialog
    - SimplifyBoundaryDialog
    - GeometryCleanupDialog
    - SelectionFilterDialog
    - AssignMaterialDialog

All dialogs are modal and produce a new Boundary (or a parameter tuple)
that the MainWindow wraps in a Command and pushes onto the undo stack.

Author: Samuel Sáez López
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QDoubleValidator
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QButtonGroup,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ogr_core.geometry import (
    Boundary,
    BoundaryType,
    Polyline,
    Vertex,
    offset_polygon,
    rotate as g_rotate,
    scale as g_scale,
    simplify_rdp,
)
from ogr_gui.i18n import tr  # noqa: E402
from ogr_ui.dialog_size import hold_wrapped_height
from ogr_gui.widgets.number_item import file_cell
from ogr_ui.widgets.number_box import NumberBox, cell_number, number_columns


# ======================================================================
class EditCoordinatesDialog(QDialog):
    """Spreadsheet-style editor for (X, Y) of each vertex of a boundary."""

    def __init__(self, boundary: Boundary, parent=None) -> None:
        super().__init__(parent)
        # v0.1.432 (D399) -- by the label rule, not the stored English name
        from ogr_gui.labels import boundary_label
        self.setWindowTitle(
            tr('Edit Coordinates — {0}').format(boundary_label(boundary)))
        self.resize(360, 460)
        self._result_boundary: Optional[Boundary] = None
        self._source_boundary = boundary

        root = QVBoxLayout(self)
        from ogr_gui.labels import boundary_type_label
        shape = (tr("closed polygon") if boundary.polyline.closed
                 else tr("open polyline"))
        heading = "<b>%s</b> — %s" % (boundary_type_label(boundary.btype),
                                      shape)
        info = QLabel(heading)
        root.addWidget(info)

        self.table = QTableWidget(len(boundary.vertices), 2)
        number_columns(self.table, 0, 1)
        self.table.setHorizontalHeaderLabels(["X", "Y"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        for r, v in enumerate(boundary.vertices):
            # v0.1.617 (D559) -- shown with four decimals, kept whole
            self.table.setItem(r, 0, file_cell(v.x, f"{v.x:.4f}"))
            self.table.setItem(r, 1, file_cell(v.y, f"{v.y:.4f}"))
        root.addWidget(self.table, 1)

        # Row controls
        row_btns = QHBoxLayout()
        btn_add = QPushButton(tr("Add Row"))
        btn_add.clicked.connect(self._add_row)
        btn_del = QPushButton(tr("Delete Row"))
        btn_del.clicked.connect(self._del_row)
        btn_up = QPushButton(tr("Move Up"))
        btn_up.clicked.connect(lambda: self._move_row(-1))
        btn_dn = QPushButton(tr("Move Down"))
        btn_dn.clicked.connect(lambda: self._move_row(+1))
        for b in (btn_add, btn_del, btn_up, btn_dn):
            row_btns.addWidget(b)
        row_btns.addStretch(1)
        root.addLayout(row_btns)

        # v0.1.622 (D526) -- why OK did not close it, with the table intact
        self.lbl_refused = QLabel()
        self.lbl_refused.setWordWrap(True)
        from ogr_ui.themes import theme_color
        self.lbl_refused.setStyleSheet(f"color: {theme_color('error')};")
        self.lbl_refused.hide()
        root.addWidget(self.lbl_refused)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    # --- row actions --------------------------------------------------
    def _add_row(self) -> None:
        r = self.table.currentRow()
        if r < 0:
            r = self.table.rowCount()
        self.table.insertRow(r + 1)
        self.table.setItem(r + 1, 0, QTableWidgetItem("0.0000"))
        self.table.setItem(r + 1, 1, QTableWidgetItem("0.0000"))

    def _del_row(self) -> None:
        r = self.table.currentRow()
        if r >= 0 and self.table.rowCount() > 2:
            self.table.removeRow(r)

    def _move_row(self, delta: int) -> None:
        r = self.table.currentRow()
        new_r = r + delta
        if r < 0 or new_r < 0 or new_r >= self.table.rowCount():
            return
        # Swap the cells, each with the number it holds (v0.1.617, D559)
        for col in (0, 1):
            a = self.table.takeItem(r, col)
            b = self.table.takeItem(new_r, col)
            self.table.setItem(r, col, b)
            self.table.setItem(new_r, col, a)
        self.table.setCurrentCell(new_r, 0)

    # --- result -------------------------------------------------------
    def _accept(self) -> None:
        verts: list[Vertex] = []
        for r in range(self.table.rowCount()):
            try:
                x = cell_number(self.table.item(r, 0))
                y = cell_number(self.table.item(r, 1))
            except ValueError:
                continue
            verts.append(Vertex(x, y))
        # v0.1.232 (D109) — a Block Search Point is the one boundary made of
        # a single vertex; editing its coordinates must not need a second.
        src = self._source_boundary
        need = (1 if src.btype == BoundaryType.BLOCK_SEARCH_OBJECT
                and len(src.polyline.vertices) == 1 else 2)
        if len(verts) < need:
            return
        new_b = deepcopy(self._source_boundary)
        new_b.polyline.vertices = verts
        if new_b.polyline.closed and len(verts) >= 3:
            try:
                new_b.polyline.ensure_ccw()
            except Exception:  # noqa: BLE001
                pass
        from ogr_api.self_contact import edit_refusal, refusal_text
        why = edit_refusal(src, new_b)
        if why is not None:
            self.lbl_refused.setText(refusal_text(why, tr))
            self.lbl_refused.show()
            return
        self._result_boundary = new_b
        self.accept()

    def result_boundary(self) -> Optional[Boundary]:
        return self._result_boundary


# ======================================================================
def _pivot_note() -> QLabel:
    """The note under the pivot of Scale and Rotate, the same in both.

    v0.1.415 (D353) — only Scale had it, and both dialogs open with the
    pivot clicked on the canvas filled in.
    """
    # v0.1.336 (D142b) — it said "Pivot defaults to (0, 0). Use the
    # boundary centroid by leaving it at zero…", and (0, 0) was never the
    # centroid
    note = QLabel(tr("<i>The pivot is the point clicked on the canvas; "
                     "type another one here if you need to.</i>"))
    note.setWordWrap(True)
    return note


class ScaleDialog(QDialog):
    """Scale factor input dialog.

    v0.1.336 (D142b) — ``pivot`` is the point clicked on the canvas (or the
    boundary's centroid), shown in the two fields, which stay editable: the
    way to type another one."""

    def __init__(self, parent=None, pivot=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Scale Boundary"))
        self.resize(320, 200)
        # v0.1.326 (D321) — the wrapped note about the pivot took the height
        # of the boxes, which opened 13 px tall of 25: Qt does not add the
        # height a wrapped label needs to a window's minimum
        hold_wrapped_height(self)

        root = QVBoxLayout(self)
        form = QFormLayout()
        self.spn_sx = NumberBox()
        self.spn_sx.setRange(0.01, 100.0)
        self.spn_sx.setDecimals(4)
        self.spn_sx.setSingleStep(0.1)
        self.spn_sx.setValue(1.0)

        self.spn_sy = NumberBox()
        self.spn_sy.setRange(0.01, 100.0)
        self.spn_sy.setDecimals(4)
        self.spn_sy.setSingleStep(0.1)
        self.spn_sy.setValue(1.0)

        self.chk_uniform = QCheckBox(tr("Uniform scaling"))
        self.chk_uniform.setChecked(True)
        self.chk_uniform.toggled.connect(self._on_uniform_toggled)

        self.spn_px = NumberBox()
        self.spn_px.setRange(-1e6, 1e6)
        self.spn_px.setDecimals(3)
        self.spn_px.setValue(0.0)

        self.spn_py = NumberBox()
        self.spn_py.setRange(-1e6, 1e6)
        self.spn_py.setDecimals(3)
        self.spn_py.setValue(0.0)
        if pivot is not None:
            self.spn_px.setValue(float(pivot[0]))
            self.spn_py.setValue(float(pivot[1]))

        form.addRow(self.chk_uniform)
        form.addRow(tr("Sx:"), self.spn_sx)
        form.addRow(tr("Sy:"), self.spn_sy)
        form.addRow(tr("Pivot X:"), self.spn_px)
        form.addRow(tr("Pivot Y:"), self.spn_py)
        root.addLayout(form)
        root.addWidget(_pivot_note())

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

        self._on_uniform_toggled(True)

    def _on_uniform_toggled(self, on: bool) -> None:
        self.spn_sy.setEnabled(not on)
        if on:
            self.spn_sx.valueChanged.connect(self.spn_sy.setValue)
        else:
            try:
                self.spn_sx.valueChanged.disconnect(self.spn_sy.setValue)
            except (TypeError, RuntimeError):
                pass

    def parameters(self) -> tuple[float, float, Vertex]:
        sx = self.spn_sx.value()
        sy = self.spn_sx.value() if self.chk_uniform.isChecked() else self.spn_sy.value()
        return sx, sy, Vertex(self.spn_px.value(), self.spn_py.value())


# ======================================================================
class RotateDialog(QDialog):
    """Rotation angle + pivot input (the pivot as ``ScaleDialog``'s)."""

    def __init__(self, parent=None, pivot=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Rotate Boundary"))
        self.resize(320, 180)
        # the wrapped note, as in ScaleDialog (D321)
        hold_wrapped_height(self)
        root = QVBoxLayout(self)
        form = QFormLayout()
        self.spn_angle = NumberBox()
        self.spn_angle.setRange(-360.0, 360.0)
        self.spn_angle.setDecimals(2)
        self.spn_angle.setSuffix(" °")
        self.spn_angle.setValue(0.0)
        self.spn_px = NumberBox(); self.spn_px.setRange(-1e6, 1e6); self.spn_px.setDecimals(3)
        self.spn_py = NumberBox(); self.spn_py.setRange(-1e6, 1e6); self.spn_py.setDecimals(3)
        if pivot is not None:
            self.spn_px.setValue(float(pivot[0]))
            self.spn_py.setValue(float(pivot[1]))

        form.addRow(tr("Angle (CCW):"), self.spn_angle)
        form.addRow(tr("Pivot X:"), self.spn_px)
        form.addRow(tr("Pivot Y:"), self.spn_py)
        root.addLayout(form)
        root.addWidget(_pivot_note())

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def parameters(self) -> tuple[float, Vertex]:
        return self.spn_angle.value(), Vertex(self.spn_px.value(), self.spn_py.value())


# ======================================================================
class ExpandShrinkDialog(QDialog):
    """Polygon offset distance input."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Expand / Shrink External Boundary"))
        self.resize(320, 140)
        # v0.1.326 (D321) — a wrapped note asks for more height the
        # narrower the window is, which Qt does not add to its minimum
        hold_wrapped_height(self)
        root = QVBoxLayout(self)
        form = QFormLayout()
        self.spn_d = NumberBox()
        self.spn_d.setRange(-10000.0, 10000.0)
        self.spn_d.setDecimals(3)
        self.spn_d.setSuffix(" m")
        self.spn_d.setValue(1.0)
        form.addRow(tr("Offset distance:"), self.spn_d)
        root.addLayout(form)
        note = QLabel(tr("<i>Positive = expand outward. Negative = shrink inward.</i>"))
        note.setWordWrap(True)
        root.addWidget(note)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def distance(self) -> float:
        return self.spn_d.value()


# ======================================================================
class ChangeSlopeAngleDialog(QDialog):
    """How to change the overall slope angle between a toe and a crest.

    v0.1.198 — rewritten with the feature (``ogr_core.geometry.slope_angle``):
    the toe and the crest are picked on the canvas BEFORE this opens, and
    this asks only the change, its sense and how the face vertices move.
    The old dialog asked for a target angle and a pivot and fed a function
    that rotated the whole External boundary.
    """

    def __init__(self, current_angle: float, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Change Slope Angle"))
        self.resize(420, 320)
        self._current = float(current_angle)
        root = QVBoxLayout(self)

        form = QFormLayout()
        self.lbl_current = QLabel(tr("Current overall angle: %.2f°")
                                  % self._current)
        form.addRow(self.lbl_current)
        self.spn_change = NumberBox()
        self.spn_change.setRange(0.01, 89.99)
        self.spn_change.setDecimals(2)
        self.spn_change.setSuffix(" °")
        self.spn_change.setValue(5.0)
        form.addRow(tr("Angle change:"), self.spn_change)
        root.addLayout(form)

        self.rb_increase = QRadioButton(tr("Increase the angle (steeper)"))
        self.rb_decrease = QRadioButton(tr("Decrease the angle (flatter)"))
        self.rb_decrease.setChecked(True)
        sense = QButtonGroup(self)
        sense.addButton(self.rb_increase)
        sense.addButton(self.rb_decrease)
        root.addWidget(self.rb_increase)
        root.addWidget(self.rb_decrease)

        grp = QGroupBox(tr("Vertex rotation type"))
        gl = QVBoxLayout(grp)
        self.rb_horizontal = QRadioButton(tr("Project horizontally"))
        self.rb_vertical = QRadioButton(tr("Project vertically"))
        self.rb_rotate = QRadioButton(tr("Rotate"))
        self.rb_horizontal.setChecked(True)
        kind = QButtonGroup(self)
        for rb in (self.rb_horizontal, self.rb_vertical, self.rb_rotate):
            kind.addButton(rb)
            gl.addWidget(rb)
        self.chk_benches = QCheckBox(tr(
            "Project only the crest and move each vertex relative to it "
            "(keeps bench widths)"))
        self.chk_benches.setChecked(True)
        gl.addWidget(self.chk_benches)
        root.addWidget(grp)

        self.lbl_new = QLabel()
        root.addWidget(self.lbl_new)
        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok
                                        | QDialogButtonBox.Cancel)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        root.addWidget(self.buttons)

        # The bench option is only read by the two projections (rule 7):
        # greyed out, not silently ignored, when the face is rotated.
        self.rb_rotate.toggled.connect(
            lambda on: self.chk_benches.setEnabled(not on))
        for w in (self.spn_change.valueChanged, self.rb_increase.toggled):
            w.connect(self._refresh)
        self._refresh()

    def _signed_change(self) -> float:
        v = self.spn_change.value()
        return v if self.rb_increase.isChecked() else -v

    def _refresh(self, *_args) -> None:
        new = self._current + self._signed_change()
        ok = 0.0 < new < 90.0
        self.lbl_new.setText(
            tr("New overall angle: %.2f°") % new if ok
            else tr("The new overall angle must be between 0° and 90°."))
        self.buttons.button(QDialogButtonBox.Ok).setEnabled(ok)

    def parameters(self) -> dict:
        """Keyword arguments for ``slope_angle.change_slope_angle``."""
        mode = ("rotate" if self.rb_rotate.isChecked() else
                "vertical" if self.rb_vertical.isChecked() else
                "horizontal")
        return {"change_deg": self._signed_change(), "mode": mode,
                "keep_benches": (None if mode == "rotate"
                                 else self.chk_benches.isChecked())}


# ======================================================================
class ConvertBoundaryDialog(QDialog):
    """Pick a new BoundaryType to convert a boundary to."""

    def __init__(self, current_type: BoundaryType, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Convert Boundary"))
        self.resize(320, 140)
        root = QVBoxLayout(self)
        form = QFormLayout()
        self.cbo = QComboBox()
        from ogr_gui.labels import boundary_type_label
        for bt in BoundaryType:
            self.cbo.addItem(boundary_type_label(bt), bt)
        idx = self.cbo.findData(current_type)
        # D470: N -- a BoundaryType, and every member is listed above.
        self.cbo.setCurrentIndex(max(0, idx))
        form.addRow(tr("New type:"), self.cbo)
        root.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def new_type(self) -> BoundaryType:
        return self.cbo.currentData()


# ======================================================================
class BlockObjectDialog(QDialog):
    """What a Block Search object is (v0.1.232, D109).

    Its kind — Window, Line, Point or Polyline — and, for a Polyline, how
    each of its two points is generated, with the reference's three
    choices per side: anywhere along the polyline, anywhere on its end
    segment on that side, or at its end vertex on that side.

    The kind is SHOWN, not edited: it is how the object was drawn, and a
    two-vertex Line turned into a Polyline by a combo box would be exactly
    the silent reinterpretation that storing the kind exists to prevent.
    The side options are enabled only for a Polyline, and «Line Segment» is
    disabled on a polyline of one segment, where the rule refuses it.

    NOT modal, unlike the rest of this module: the main window opens it
    with ``show()`` and reads :meth:`spec` when it is accepted, and a test
    drives it the same way, without ``exec()``.

    v0.1.233 (D99) — and the object's Group ID, which the reference assigns
    here. It is enabled only when ``multiple_groups`` says the model has
    Multiple Groups on, because it does nothing otherwise; disabled, it
    still shows — and keeps — the id the object stores, so turning the box
    off and on again does not lose anything.
    """

    def __init__(self, boundary: Boundary, parent=None,
                 multiple_groups: bool = False) -> None:
        super().__init__(parent)
        from ogr_core.geometry import (BlockObjectKind, PolylinePointMode,
                                       block_spec_of)

        self.setWindowTitle(tr("Block Search Object"))
        self._boundary_id = boundary.id
        spec = block_spec_of(boundary)
        self._kind = spec.kind if spec is not None else None
        names = {
            BlockObjectKind.WINDOW: tr("Window"),
            BlockObjectKind.LINE: tr("Line"),
            BlockObjectKind.POINT: tr("Point"),
            BlockObjectKind.POLYLINE: tr("Polyline"),
        }
        root = QVBoxLayout(self)
        form = QFormLayout()
        self.lbl_kind = QLabel(names.get(self._kind, "-"))
        form.addRow(tr("Kind:"), self.lbl_kind)

        is_polyline = self._kind is BlockObjectKind.POLYLINE
        one_segment = len(boundary.polyline.vertices) < 3
        self.cbo_left = QComboBox()
        self.cbo_left.addItem(tr("Any Line Segment"), PolylinePointMode.ANY)
        self.cbo_left.addItem(tr("Left Line Segment"),
                              PolylinePointMode.SEGMENT)
        self.cbo_left.addItem(tr("Left End Point"),
                              PolylinePointMode.END_POINT)
        self.cbo_right = QComboBox()
        self.cbo_right.addItem(tr("Any Line Segment"), PolylinePointMode.ANY)
        self.cbo_right.addItem(tr("Right Line Segment"),
                               PolylinePointMode.SEGMENT)
        self.cbo_right.addItem(tr("Right End Point"),
                               PolylinePointMode.END_POINT)
        for cbo, mode in ((self.cbo_left,
                           spec.left_point if spec else None),
                          (self.cbo_right,
                           spec.right_point if spec else None)):
            # D470: N -- PolylinePointMode (@enum_fields) refuses others.
            cbo.setCurrentIndex(max(0, cbo.findData(mode)))
            cbo.setEnabled(is_polyline)
            if one_segment:
                cbo.model().item(1).setEnabled(False)
        form.addRow(tr("Left point:"), self.cbo_left)
        form.addRow(tr("Right point:"), self.cbo_right)
        self.spn_group = QSpinBox()
        self.spn_group.setRange(0, 999)
        self.spn_group.setValue(int(getattr(spec, "group_id", 0) or 0)
                                if spec is not None else 0)
        self.spn_group.setEnabled(bool(multiple_groups))
        self.spn_group.setToolTip(tr(
            "Objects with the same Group ID are searched together, and each "
            "Group ID on its own, with Number of Surfaces divided between "
            "them. Only used when Multiple Groups is on in Surface Options."))
        form.addRow(tr("Group ID:"), self.spn_group)
        root.addLayout(form)

        note = QLabel(
            tr("A Block Search Polyline gives every trial surface two "
               "points and the stretch of polyline between them; these "
               "options say where each point is generated.")
            if is_polyline else
            tr("Only a Block Search Polyline has point options."))
        note.setWordWrap(True)
        root.addWidget(note)
        if not multiple_groups:
            group_note = QLabel(tr(
                "Turn Multiple Groups on in Surface Options to search the "
                "Group IDs separately."))
            group_note.setWordWrap(True)
            root.addWidget(group_note)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def boundary_id(self) -> str:
        return self._boundary_id

    def spec(self):
        """The spec the dialog stands for, or None for an object without
        vertices (which has no kind)."""
        from ogr_core.geometry import BlockObjectSpec
        if self._kind is None:
            return None
        return BlockObjectSpec(kind=self._kind,
                               left_point=self.cbo_left.currentData(),
                               right_point=self.cbo_right.currentData(),
                               group_id=int(self.spn_group.value()))


# ======================================================================
class SimplifyBoundaryDialog(QDialog):
    """RDP simplification tolerance."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Simplify Boundary"))
        self.resize(320, 160)
        # v0.1.326 (D321) — a wrapped note asks for more height the
        # narrower the window is, which Qt does not add to its minimum
        hold_wrapped_height(self)
        root = QVBoxLayout(self)
        form = QFormLayout()
        self.spn_tol = NumberBox()
        self.spn_tol.setRange(1e-6, 1e4)
        self.spn_tol.setDecimals(4)
        self.spn_tol.setSingleStep(0.1)
        self.spn_tol.setSuffix(" m")
        self.spn_tol.setValue(0.5)
        form.addRow(tr("Tolerance (ε):"), self.spn_tol)
        root.addLayout(form)
        note = QLabel(tr("<i>Vertices whose deviation from the simplified line "
                      "is below ε will be removed (Ramer-Douglas-Peucker).</i>"))
        note.setWordWrap(True)
        root.addWidget(note)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def tolerance(self) -> float:
        return self.spn_tol.value()


# ======================================================================
class GeometryCleanupDialog(QDialog):
    """Report-style dialog showing cleanup output."""

    def __init__(self, report: str, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Geometry Cleanup"))
        self.resize(600, 400)
        root = QVBoxLayout(self)
        text = QTextEdit()
        text.setReadOnly(True)
        text.setPlainText(report)
        root.addWidget(text, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        root.addWidget(buttons)


# ======================================================================
@dataclass
class SelectionFilterState:
    boundaries: bool = True
    vertices: bool = True
    materials: bool = True
    supports: bool = True
    loads: bool = True
    surfaces: bool = True


class SelectionFilterDialog(QDialog):
    """Toggle which entity types are selectable by the cursor."""

    def __init__(self, state: SelectionFilterState, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Selection Filter (Ctrl+F)"))
        self.resize(320, 320)
        self._state = state

        root = QVBoxLayout(self)
        grp = QGroupBox(tr("Selectable entity types"))
        lay = QVBoxLayout(grp)
        self.chk_bnd = QCheckBox(tr("Boundaries")); self.chk_bnd.setChecked(state.boundaries)
        self.chk_vert = QCheckBox(tr("Vertices (Nodes)")); self.chk_vert.setChecked(state.vertices)
        self.chk_mat = QCheckBox(tr("Materials")); self.chk_mat.setChecked(state.materials)
        self.chk_sup = QCheckBox(tr("Supports")); self.chk_sup.setChecked(state.supports)
        self.chk_load = QCheckBox(tr("Loads")); self.chk_load.setChecked(state.loads)
        self.chk_surf = QCheckBox(tr("Slip surfaces")); self.chk_surf.setChecked(state.surfaces)
        for c in (self.chk_bnd, self.chk_vert, self.chk_mat, self.chk_sup,
                  self.chk_load, self.chk_surf):
            lay.addWidget(c)
        root.addWidget(grp)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._ok)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def _ok(self) -> None:
        self._state.boundaries = self.chk_bnd.isChecked()
        self._state.vertices = self.chk_vert.isChecked()
        self._state.materials = self.chk_mat.isChecked()
        self._state.supports = self.chk_sup.isChecked()
        self._state.loads = self.chk_load.isChecked()
        self._state.surfaces = self.chk_surf.isChecked()
        self.accept()

    def state(self) -> SelectionFilterState:
        return self._state


# ======================================================================
class AssignMaterialDialog(QDialog):
    """Quick picker to assign a material to a material boundary."""

    def __init__(self, materials: list, current_id: Optional[str], parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Assign Material"))
        self.resize(340, 160)
        root = QVBoxLayout(self)
        form = QFormLayout()
        self.cbo = QComboBox()
        self.cbo.addItem(tr("(none)"), None)
        for m in materials:
            self.cbo.addItem(m.name, m.id)
        if current_id is not None:
            idx = self.cbo.findData(current_id)
            if idx >= 0:
                self.cbo.setCurrentIndex(idx)
        form.addRow(tr("Material:"), self.cbo)
        root.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def material_id(self) -> Optional[str]:
        return self.cbo.currentData()
