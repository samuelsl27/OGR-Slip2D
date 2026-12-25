# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
Define Support Properties dialog, as the reference lays it out.

Lets the user maintain a list of named "Support Types" — concrete
parameter sets bound to one of the 7 built-in SupportType classes
(End Anchored, Grouted Tieback, Soil Nail, etc.). Each named slot is
stored in :attr:`Project.support_types`.

UI layout:

    ┌─────────────────────┬───────────────────────────────────────┐
    │ Support Types  [+]  │ Name:        [Type 1               ]  │
    │                     │ Type:        [Grouted Tieback     ▼]  │
    │  Type 1             │ Application: [Active              ▼]  │
    │  Type 2             │ Orientation: [Parallel to bolt    ▼]  │
    │  ...                │ Description: <type-specific text>     │
    │                     │ ─────────────────────────────────────  │
    │                     │  (parameter form with tabs if needed)  │
    │                     │                                       │
    │                     │  spacing:       [  2.0 m       ]      │
    │                     │  tensile_cap.:  [600.0 kN      ]      │
    │                     │  ...                                  │
    │                     │                                       │
    │ [Add] [Dup] [Del]   │      [OK]  [Cancel]                   │
    └─────────────────────┴───────────────────────────────────────┘

Author: Samuel Sáez López — UPCT
"""
from __future__ import annotations

from typing import Optional
from uuid import uuid4

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ogr_core.naming import copy_name, first_free_set_name
from ogr_core.support import (
    ForceApplication,
    ForceOrientation,
    SupportType,
    UserDefined,
    support_registry,
)
from ogr_gui.i18n import tr  # noqa: E402
from ogr_gui.combo_values import select_stored_value  # noqa: E402
from ogr_gui.dialog_size import (clear_layout, hold_wrapped_height,
                                 list_width)
from ogr_gui.labels import (force_application_label,
                            force_orientation_label,
                            support_type_label)  # noqa: E402
from ogr_gui.themes import theme_color


# ----------------------------------------------------------------------
# Choice lists for the string-valued support parameters. Kept here rather
# than in ``PARAMETERS`` because a label is user-visible text and belongs
# on the GUI side of the line, where ``tr()`` can reach it; the stored
# value is the ASCII token the .ogr file carries.
#
# v0.1.116 — ``pullout_mode`` used to be the only one, hard-coded inline
# and NOT wrapped in ``tr()``, so its three labels were the only part of
# this dialog a Spanish user still read in English.
# v0.1.433 (D411) -- the lists live in ogr_gui.labels (SUPPORT_CHOICES),
# where the Support Properties Table reads them too
from ogr_gui.labels import SUPPORT_CHOICES as _CHOICES  # noqa: E402
from ogr_gui.widgets.number_box import (
    NumberBox,
    cell_number,
    keep_value,
    kept_value,
    number_cell,
    number_columns,
)


# ----------------------------------------------------------------------
class _SupportParamPanel(QWidget):
    """Parameter editor for the currently-selected SupportType class.

    Builds itself dynamically from ``SupportType.PARAMETERS`` and
    optionally groups parameters into tabs declared in
    ``SupportType.PARAMETER_TABS``.
    """

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._editors: dict[str, QWidget] = {}
        self._type_cls: Optional[type[SupportType]] = None
        self._user_table: Optional[QTableWidget] = None
        self._table_group: Optional[QGroupBox] = None
        self._table_field: Optional[str] = None
        self._mode_field: Optional[str] = None

    def _clear(self) -> None:
        # Remove all widgets from layout
        clear_layout(self._layout)
        self._editors.clear()
        self._user_table = None
        self._table_group = None
        self._table_field = None
        self._mode_field = None

    def set_type(
        self,
        type_cls: type[SupportType],
        current_values: Optional[dict] = None,
    ) -> None:
        """Rebuild the editor for ``type_cls``. ``current_values`` is a
        dict of param_name → value to seed the editors."""
        self._clear()
        self._type_cls = type_cls
        current_values = current_values or {}

        params = type_cls.PARAMETERS or {}
        tabs_spec = type_cls.PARAMETER_TABS or {}

        if tabs_spec:
            # Build a tabbed editor
            tabs = QTabWidget()
            for tab_name, param_names in tabs_spec.items():
                page = QWidget()
                form = QFormLayout(page)
                for name in param_names:
                    if name not in params:
                        continue
                    default, unit, desc = params[name]
                    val = current_values.get(name, default)
                    editor = self._build_editor_for_param(
                        name, default, unit, desc, val,
                    )
                    label = QLabel(tr(self._pretty_name(name)))
                    label.setToolTip(tr(desc))
                    form.addRow(label, editor)
                tabs.addTab(page, tr(tab_name))
            self._layout.addWidget(tabs)
        else:
            # Flat form
            form_widget = QWidget()
            form = QFormLayout(form_widget)
            for name, (default, unit, desc) in params.items():
                val = current_values.get(name, default)
                editor = self._build_editor_for_param(
                    name, default, unit, desc, val,
                )
                label = QLabel(tr(self._pretty_name(name)))
                label.setToolTip(tr(desc))
                form.addRow(label, editor)
            self._layout.addWidget(form_widget)

        # A table-edited field, declared by the class. Until v0.1.122 this
        # was ``if type_cls.TYPE_ID == "user_defined"``, and a second type
        # needing a table would have meant a second hard-wired branch.
        self._table_field = getattr(type_cls, "TABLE_FIELD", None) or (
            "points" if type_cls.TYPE_ID == "user_defined" else None)
        if self._table_field:
            self._build_user_table(type_cls, current_values)

        # v0.1.122 — a shape combo that decides which of the other fields
        # mean anything. Without this the editor shows every field for
        # every shape and two or three of them do nothing, which is the
        # same defect as an inert setting and harder to notice.
        # v0.1.123 — WHICH combo governs is declared by the class. Until
        # this version it was hard-wired to "profile_type", so a second
        # type declaring PARAMETER_USED_BY got a combo that changed
        # nothing and four fields that were all editable in both modes —
        # the very defect this block exists to prevent. It did not show
        # because only one type declared it.
        self._mode_field = getattr(type_cls, "MODE_FIELD", None)
        if getattr(type_cls, "PARAMETER_USED_BY", None) and self._mode_field:
            combo = self._editors.get(self._mode_field)
            if combo is not None:
                combo.currentIndexChanged.connect(self._sync_used_fields)
            self._sync_used_fields()

        # v0.1.124 - and the same job done by a NUMBER rather than a combo:
        # a helical anchor with one plate has nothing to space, and the
        # reference hides the input below two for that reason. Same defect
        # if it were left editable, one level up from an inert setting.
        for gate in (getattr(type_cls, "PARAMETER_ENABLED_WHEN", None)
                     or {}).values():
            ed = self._editors.get(gate[0])
            if ed is not None and hasattr(ed, "valueChanged"):
                ed.valueChanged.connect(self._sync_enabled_fields)
        self._sync_enabled_fields()

    def _sync_enabled_fields(self) -> None:
        """Grey out fields whose enabling threshold is not met."""
        spec = getattr(self._type_cls, "PARAMETER_ENABLED_WHEN", None) or {}
        for name, (other, minimum) in spec.items():
            ed = self._editors.get(name)
            src = self._editors.get(other)
            if ed is None or src is None or not hasattr(src, "value"):
                continue
            ed.setEnabled(float(src.value()) >= float(minimum))

    def _sync_used_fields(self) -> None:
        """Grey out the parameters the chosen mode does not read."""
        spec = getattr(self._type_cls, "PARAMETER_USED_BY", None) or {}
        if not self._mode_field:
            return
        combo = self._editors.get(self._mode_field)
        if combo is None:
            return
        used = set(spec.get(combo.currentData(), ()))
        governed = set()
        for names in spec.values():
            governed.update(names)
        for name in governed:
            ed = self._editors.get(name)
            if ed is not None:
                ed.setEnabled(name in used)
        if self._table_group is not None:
            shown_for = getattr(self._type_cls, "TABLE_SHOWN_FOR", ())
            self._table_group.setEnabled(
                self._table_field is not None
                and combo.currentData() in shown_for)

    def _pretty_name(self, name: str) -> str:
        """The row label, in English: the key in title case, which is what
        the row has always said. v0.1.322 (D300) — the caller passes it
        through tr(), and each key has its Spanish."""
        return name.replace("_", " ").title() + ":"

    def _build_editor_for_param(
        self, name: str, default, unit: str, desc: str, value,
    ) -> QWidget:
        # String fields (choice lists declared in _CHOICES below)
        if isinstance(default, str):
            editor = QComboBox()
            choices = _CHOICES.get(name)
            if choices:
                for label, data in choices:
                    editor.addItem(tr(label), data)
                # v0.1.544 (D470) -- a value this version does not know is
                # shown and kept. It used to fall to the first option
                # ("none", "shear", ...), which OK wrote back untouched;
                # measured on a file and on an assigned value, with a
                # Geosynthetic's anchorage and a pile's failure mode.
                select_stored_value(editor, value)
            else:
                editor.addItem(str(value), value)
            editor.setToolTip(tr(desc))
            self._editors[name] = editor
            return editor
        # A COUNT is an integer, and offering 2.5 helices in a spin box
        # with four decimals is offering something the model cannot mean.
        # v0.1.124: no parameter declared an int default before this one,
        # so no existing type changes editor.
        if isinstance(default, int) and not isinstance(default, bool):
            counter = QSpinBox()
            counter.setRange(1, 1000)
            keep_value(counter, int(round(float(value))))
            counter.setToolTip(tr(desc))
            self._editors[name] = counter
            return counter
        # Numeric
        spin = NumberBox()
        spin.setRange(-1e9, 1e9)
        spin.setDecimals(4)
        if unit and unit != "-":
            # v0.1.433 (D411) -- «°» where the core writes «deg»
            from ogr_gui.labels import unit_symbol
            spin.setSuffix(f" {unit_symbol(unit)}")
        # v0.1.617 (D559) -- shown with four decimals, kept whole
        keep_value(spin, value)
        spin.setToolTip(tr(desc))
        self._editors[name] = spin
        return spin

    def _build_user_table(self, type_cls, current_values: dict) -> None:
        """Table editor for a support type's table-valued field.

        v0.1.122 — the column headers and the default rows come from the
        class instead of being written here: a retaining wall's table is
        (relative distance, pressure), not (metres, kN), and printing the
        wrong unit over the right number is worse than printing none.
        """
        cols = getattr(type_cls, "TABLE_COLUMNS", None) or (
            ("Distance (m)", -1e9, 1e9), ("Force (kN)", -1e9, 1e9))
        title = getattr(type_cls, "TABLE_TITLE", None) or (
            "Capacity vs Distance from Head (points)")
        gb = QGroupBox(tr(title))
        v = QVBoxLayout(gb)
        tbl = QTableWidget(0, 2)
        number_columns(tbl, 0, 1)
        tbl.setHorizontalHeaderLabels([tr(c[0]) for c in cols])
        tbl.horizontalHeader().setStretchLastSection(True)
        field = getattr(type_cls, "TABLE_FIELD", None) or "points"
        # v0.1.620 (D568) — the default rows only where there is no table: one
        # the user emptied came back with them on returning to its row
        pts = current_values.get(field)
        if pts is None:
            pts = list(getattr(type_cls(), field, None) or [])
        tbl.setRowCount(len(pts))
        for i, (x, f) in enumerate(pts):
            tbl.setItem(i, 0, number_cell(x, f"{x:.3f}"))
            tbl.setItem(i, 1, number_cell(f, f"{f:.3f}"))
        v.addWidget(tbl)
        btns = QHBoxLayout()
        b_add = QPushButton(tr("+ Add row"))
        b_del = QPushButton(tr("− Remove row"))

        def _add():
            r = tbl.rowCount()
            tbl.insertRow(r)
            tbl.setItem(r, 0, QTableWidgetItem("0.0"))
            tbl.setItem(r, 1, QTableWidgetItem("0.0"))

        def _del():
            cur = tbl.currentRow()
            if cur >= 0:
                tbl.removeRow(cur)
        b_add.clicked.connect(_add)
        b_del.clicked.connect(_del)
        btns.addWidget(b_add); btns.addWidget(b_del); btns.addStretch()
        v.addLayout(btns)
        self._layout.addWidget(gb)
        self._user_table = tbl
        self._table_group = gb

    def get_values(self) -> dict:
        """Return the current values as a dict ready for the
        constructor of the SupportType subclass."""
        out: dict = {}
        for name, editor in self._editors.items():
            if isinstance(editor, QSpinBox):
                out[name] = kept_value(editor)
            elif isinstance(editor, QDoubleSpinBox):
                out[name] = kept_value(editor)
            elif isinstance(editor, QComboBox):
                out[name] = editor.currentData()
        # The table-valued field, under the name the class declares.
        if self._user_table is not None:
            cols = getattr(self._type_cls, "TABLE_COLUMNS", None) or (
                ("", -1e9, 1e9), ("", -1e9, 1e9))
            pts = []
            for r in range(self._user_table.rowCount()):
                try:
                    x = cell_number(self._user_table.item(r, 0))
                    f = cell_number(self._user_table.item(r, 1))
                except ValueError:
                    continue
                # Clamped, not dropped: a relative distance typed as 1.5
                # is a slip of the finger, and silently discarding the row
                # would change the profile without saying so.
                x = min(cols[0][2], max(cols[0][1], x))
                f = min(cols[1][2], max(cols[1][1], f))
                pts.append((x, f))
            out[self._table_field or "points"] = pts
        return out


# ----------------------------------------------------------------------
class _SupportRow:
    """A single Support Type slot — wraps a SupportType instance with a
    user-chosen name and color."""
    def __init__(
        self, name: str, support: SupportType,
        force_application: ForceApplication = ForceApplication.ACTIVE,
        orientation: ForceOrientation = ForceOrientation.TANGENT_TO_SLIP,
        user_angle_deg: float = 0.0,
        color: str = "#4b0082",
        set_id: Optional[str] = None,
    ) -> None:
        self.name = name
        self.support = support
        self.force_application = force_application
        self.orientation = orientation
        self.user_angle_deg = user_angle_deg
        self.color = color
        # v0.1.149 — the identity survives every rebuild of ``support``
        # this editor does (a parameter edited, the class changed): the
        # placed instances refer to THIS, not to the object (D66).
        self.id = set_id or getattr(support, "id", None) or str(uuid4())
        support.id = self.id


# ----------------------------------------------------------------------
class DefineSupportDialog(QDialog):
    """Define Support Properties dialog, as the reference lays it out."""

    def __init__(
        self,
        project,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Define Support Properties"))
        self.resize(820, 540)
        # v0.1.326 (D321) — a wrapped note asks for more height the
        # narrower the window is, which Qt does not add to its minimum
        hold_wrapped_height(self)
        self.project = project

        # Load existing support types (or seed one default if empty)
        self._rows: list[_SupportRow] = []
        for st in getattr(project, "support_types", []) or []:
            self._rows.append(_SupportRow(
                name=getattr(st, "_display_name", st.DISPLAY_NAME),
                support=st,
                force_application=getattr(
                    st, "_force_application", ForceApplication.ACTIVE,
                ),
                orientation=getattr(
                    st, "_orientation", st.DEFAULT_ORIENTATION,
                ),
                user_angle_deg=getattr(st, "_user_angle_deg", 0.0),
                color=getattr(st, "_color", "#4b0082"),
            ))
        if not self._rows:
            self._rows.append(self._make_default_row())

        # v0.1.620 (D568) — the row the editor on the right holds: the list
        # says it has moved when it already has
        self._current_row = -1

        self._build_ui()
        self.list_widget.setCurrentRow(0)

    # ---- UI build -----------------------------------------------
    def _build_ui(self) -> None:
        root = QHBoxLayout(self)

        # LEFT — list of support types
        left = QVBoxLayout()
        left.addWidget(QLabel(tr("Support Types")))
        self.list_widget = QListWidget()
        for r in self._rows:
            self.list_widget.addItem(self._row_label(r))
        self.list_widget.currentRowChanged.connect(self._on_row_changed)
        left.addWidget(self.list_widget, stretch=1)

        btn_row = QHBoxLayout()
        b_add = QPushButton(tr("+ Add"))
        b_dup = QPushButton(tr("Duplicate"))
        b_del = QPushButton(tr("− Remove"))
        b_add.clicked.connect(self._add_row)
        b_dup.clicked.connect(self._duplicate_row)
        b_del.clicked.connect(self._delete_row)
        btn_row.addWidget(b_add); btn_row.addWidget(b_dup); btn_row.addWidget(b_del)
        left.addLayout(btn_row)
        left_w = QWidget(); left_w.setLayout(left)
        self._left = left_w
        self._fit_list()

        # RIGHT — editor for the selected row
        right = QVBoxLayout()
        # Name
        nrow = QFormLayout()
        self.ed_name = QLineEdit()
        self.ed_name.editingFinished.connect(self._on_name_edited)
        nrow.addRow(tr("Name:"), self.ed_name)
        # Support type combobox
        self.cbo_type = QComboBox()
        for tid, cls in support_registry().items():
            # v0.1.433 (D411) -- the class's name as the list shows it
            self.cbo_type.addItem(support_type_label(cls), tid)
        self.cbo_type.currentIndexChanged.connect(self._on_type_changed)
        nrow.addRow(tr("Support Type:"), self.cbo_type)
        # Force application
        self.cbo_app = QComboBox()
        for fa in ForceApplication:
            self.cbo_app.addItem(force_application_label(fa), fa)
        self.cbo_app.currentIndexChanged.connect(self._on_app_changed)
        nrow.addRow(tr("Force Application:"), self.cbo_app)
        # Orientation
        self.cbo_ori = QComboBox()
        for fo in ForceOrientation:
            self.cbo_ori.addItem(self._pretty_orientation(fo), fo)
        self.cbo_ori.currentIndexChanged.connect(self._on_ori_changed)
        nrow.addRow(tr("Force Orientation:"), self.cbo_ori)
        # User angle (only enabled when orientation = USER_DEFINED)
        self.spn_user_angle = NumberBox()
        self.spn_user_angle.setRange(-360.0, 360.0)
        self.spn_user_angle.setSuffix(" °")
        self.spn_user_angle.valueChanged.connect(self._on_user_angle_changed)
        nrow.addRow(tr("User Angle (from horizontal):"), self.spn_user_angle)
        right.addLayout(nrow)

        # Description label
        self.lbl_desc = QLabel()
        self.lbl_desc.setWordWrap(True)
        self.lbl_desc.setStyleSheet(
            f"color: {theme_color('muted')}; font-style: italic; padding: 8px;"
            f"background: {theme_color('note_bg')}; border-radius: 4px;"
        )
        right.addWidget(self.lbl_desc)

        # Parameter panel (built dynamically)
        self.param_panel = _SupportParamPanel()
        right.addWidget(self.param_panel, stretch=1)

        # Dialog buttons
        bb = QDialogButtonBox(
            QDialogButtonBox.Ok | QDialogButtonBox.Cancel
        )
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        right.addWidget(bb)
        right_w = QWidget(); right_w.setLayout(right)

        root.addWidget(left_w)
        root.addWidget(right_w, stretch=1)

    # ---- helpers ------------------------------------------------
    def _pretty_orientation(self, fo: ForceOrientation) -> str:
        # v0.1.322 (D300) — the table moved to ogr_gui.labels, which the
        # other three support dialogs now share.
        return force_orientation_label(fo)

    def _fit_list(self) -> None:
        """The list as wide as the labels the program writes, and its
        column never narrower than its row of buttons.

        v0.1.315 (D293) kept the column at most 220 px, or its buttons'
        width; v0.1.326 (D321) — that cut the label of the default set
        («Type 1  [Anclado en el extremo]», 311 of its 324 px). A name the
        user types is not refitted, or the dialog would widen at every key:
        each item carries its whole label as its tooltip.
        """
        lw = self.list_widget
        for i in range(lw.count()):
            lw.item(i).setToolTip(lw.item(i).text())
        lw.setMinimumWidth(list_width(lw))
        self._left.setMaximumWidth(
            max(220, self._left.minimumSizeHint().width()))

    def _row_label(self, row: _SupportRow) -> str:
        # the set's name is data; the class name is shown translated.
        # v0.1.433 (D411) -- a set that keeps the name it was born with (its
        # class's English name) is shown by the class's name alone: it read
        # «End Anchored  [Anclado en el extremo]»
        # v0.1.436 (D415) -- every name the program gives («Type 3», «X
        # (copy)») in the reader's language; the class in brackets when the
        # name does not say it. The edit field shows the stored name.
        from ogr_gui.labels import (set_name_names_its_class, support_name,
                                    support_set_name, support_type_label)
        cls = type(row.support)
        if set_name_names_its_class(row.name):
            # by the row's current class: the type combo keeps the name
            return support_name(row, cls)
        return "%s  [%s]" % (support_set_name(row.name, cls.DISPLAY_NAME),
                             support_type_label(cls))

    def _make_default_row(self, name=None) -> _SupportRow:
        cls = list(support_registry().values())[0]  # End Anchored
        return _SupportRow(
            name=name or first_free_set_name(()), support=cls(),
            force_application=cls.DEFAULT_APPLICATION,
            orientation=cls.DEFAULT_ORIENTATION,
        )

    # ---- slots --------------------------------------------------
    def _on_row_changed(self, row_idx: int) -> None:
        """Commit the row being left, then show the new one.

        v0.1.620 (D568) — the commit half was missing, as it was in Define
        Materials until v0.1.60: what was edited in a type was discarded by
        looking at another one, with no word.
        """
        if self._current_row != row_idx:
            self._commit_row(self._current_row)
        self._current_row = row_idx if 0 <= row_idx < len(self._rows) else -1
        if self._current_row < 0:
            return
        row = self._rows[row_idx]
        self.ed_name.blockSignals(True)
        self.ed_name.setText(row.name)
        self.ed_name.blockSignals(False)

        # Combo for type
        self.cbo_type.blockSignals(True)
        idx = self.cbo_type.findData(row.support.TYPE_ID)
        if idx >= 0:
            self.cbo_type.setCurrentIndex(idx)
        self.cbo_type.blockSignals(False)
        self.lbl_desc.setText(tr(type(row.support).DESCRIPTION))

        # Application
        self.cbo_app.blockSignals(True)
        idx = self.cbo_app.findData(row.force_application)
        if idx >= 0:
            self.cbo_app.setCurrentIndex(idx)
        self.cbo_app.blockSignals(False)
        # Orientation
        self.cbo_ori.blockSignals(True)
        idx = self.cbo_ori.findData(row.orientation)
        if idx >= 0:
            self.cbo_ori.setCurrentIndex(idx)
        self.cbo_ori.blockSignals(False)
        self.spn_user_angle.blockSignals(True)
        self.spn_user_angle.setValue(row.user_angle_deg)
        self.spn_user_angle.setEnabled(
            row.orientation == ForceOrientation.USER_DEFINED
        )
        self.spn_user_angle.blockSignals(False)

        # Build the parameter editor
        self.param_panel.set_type(
            type(row.support),
            current_values=row.support.__dict__,
        )

    def _on_name_edited(self) -> None:
        row_idx = self.list_widget.currentRow()
        if row_idx < 0:
            return
        self._commit_row(row_idx)
        self._rows[row_idx].name = self.ed_name.text()
        item = self.list_widget.item(row_idx)
        item.setText(self._row_label(self._rows[row_idx]))
        item.setToolTip(item.text())

    def _on_type_changed(self, _idx: int) -> None:
        row_idx = self.list_widget.currentRow()
        if row_idx < 0:
            return
        # Save what's there and instantiate new type
        tid = self.cbo_type.currentData()
        cls = support_registry().get(tid)
        if cls is None:
            return
        row = self._rows[row_idx]
        row.support = cls()
        row.support.id = row.id   # v0.1.149 — same set, new class
        row.orientation = cls.DEFAULT_ORIENTATION
        row.force_application = cls.DEFAULT_APPLICATION
        self.lbl_desc.setText(tr(cls.DESCRIPTION))
        item = self.list_widget.item(row_idx)
        item.setText(self._row_label(row))
        self._fit_list()
        # Rebuild editor
        self.param_panel.set_type(cls, current_values=row.support.__dict__)
        # Sync the application / orientation combos
        self.cbo_app.blockSignals(True)
        idx = self.cbo_app.findData(row.force_application)
        if idx >= 0:
            self.cbo_app.setCurrentIndex(idx)
        self.cbo_app.blockSignals(False)
        self.cbo_ori.blockSignals(True)
        idx = self.cbo_ori.findData(row.orientation)
        if idx >= 0:
            self.cbo_ori.setCurrentIndex(idx)
        self.cbo_ori.blockSignals(False)

    def _on_app_changed(self, _idx: int) -> None:
        row_idx = self.list_widget.currentRow()
        if row_idx < 0:
            return
        self._rows[row_idx].force_application = self.cbo_app.currentData()

    def _on_ori_changed(self, _idx: int) -> None:
        row_idx = self.list_widget.currentRow()
        if row_idx < 0:
            return
        ori = self.cbo_ori.currentData()
        self._rows[row_idx].orientation = ori
        self.spn_user_angle.setEnabled(ori == ForceOrientation.USER_DEFINED)

    def _on_user_angle_changed(self, val: float) -> None:
        row_idx = self.list_widget.currentRow()
        if row_idx < 0:
            return
        self._rows[row_idx].user_angle_deg = val

    def _add_row(self) -> None:
        # Commit current row first
        cur = self.list_widget.currentRow()
        if cur >= 0:
            self._commit_row(cur)
        # v0.1.436 (D415) -- the first «Type N» no row has: it counted the
        # rows, and deleting the second of three and adding gave two «Type 3»
        row = self._make_default_row(first_free_set_name(
            r.name for r in self._rows))
        self._rows.append(row)
        self.list_widget.addItem(self._row_label(row))
        self._fit_list()
        self.list_widget.setCurrentRow(len(self._rows) - 1)

    def _duplicate_row(self) -> None:
        cur = self.list_widget.currentRow()
        if cur < 0:
            return
        self._commit_row(cur)
        src = self._rows[cur]
        cls = type(src.support)
        # v0.1.122 — through ``to_dict``/``from_dict`` and not through
        # ``__dict__``. A table-valued field is a LIST, and handing the same
        # list object to the copy meant editing one row edited the other; it
        # was latent for the user-defined type and would have been reachable
        # for the retaining wall.
        try:
            new_support = cls.from_dict(src.support.to_dict())
        except Exception:                                       # noqa: BLE001
            new_support = cls(**{k: (list(v) if isinstance(v, list) else v)
                                 for k, v in src.support.__dict__.items()
                                 if not k.startswith("_")})
        new_row = _SupportRow(
            # v0.1.436 (D415) -- numbered when taken: twice gave two «X
            # (copy)», which the agent could not tell apart by name
            name=copy_name(src.name, (r.name for r in self._rows)),
            support=new_support,
            force_application=src.force_application,
            orientation=src.orientation,
            user_angle_deg=src.user_angle_deg,
            color=src.color,
            # v0.1.149 — ``to_dict`` copies the id too, and a copy is a
            # NEW set, not the same one twice.
            set_id=str(uuid4()),
        )
        self._rows.append(new_row)
        self.list_widget.addItem(self._row_label(new_row))
        self._fit_list()
        self.list_widget.setCurrentRow(len(self._rows) - 1)

    def _delete_row(self) -> None:
        cur = self.list_widget.currentRow()
        if cur < 0 or len(self._rows) <= 1:
            return
        # v0.1.620 (D568) — the row that goes is not committed, and the
        # editor is loaded once the list has settled. ``takeItem`` moves the
        # current row BEFORE taking the item out, so with the row already
        # gone from ``_rows`` the editor showed the one after the next, and
        # OK wrote its values into the next: deleting the first of 10, 20
        # and 30 kN left 30 and 30.
        self._current_row = -1
        del self._rows[cur]
        new_cur = min(cur, len(self._rows) - 1)
        self.list_widget.blockSignals(True)
        try:
            self.list_widget.takeItem(cur)
            self.list_widget.setCurrentRow(new_cur)
        finally:
            self.list_widget.blockSignals(False)
        self._on_row_changed(new_cur)

    # ---- commit & save ------------------------------------------
    def _commit_row(self, row_idx: int) -> None:
        """Apply current editor values into the corresponding _rows entry."""
        if row_idx < 0 or row_idx >= len(self._rows):
            return
        row = self._rows[row_idx]
        # Rebuild the support instance with current panel values
        if self.param_panel._type_cls is None:
            return
        cls = self.param_panel._type_cls
        values = self.param_panel.get_values()
        try:
            row.support = cls(**values)
        except TypeError:
            # Some types like UserDefined have ``points`` only
            row.support = cls(**{k: v for k, v in values.items()
                                  if k in cls.__init__.__code__.co_varnames})
        # v0.1.149 — a rebuilt object, the same set.
        row.support.id = row.id

    def accept(self) -> None:
        # Commit the active row
        cur = self.list_widget.currentRow()
        if cur >= 0:
            self._commit_row(cur)
        # Push to project.support_types
        out = []
        for row in self._rows:
            st = row.support
            st.id = row.id
            # Stash extra metadata as private attrs (UI-only fields)
            st._display_name = row.name
            st._force_application = row.force_application
            st._orientation = row.orientation
            st._user_angle_deg = row.user_angle_deg
            st._color = row.color
            out.append(st)
        self.project.support_types = out
        # v0.1.149 — the instances follow their set. A set whose class
        # was changed here leaves ``type_id`` stale on the supports that
        # name it, and a deleted set leaves them naming nothing: both
        # are put right NOW, where the change was made, rather than
        # guessed at analysis time. The fallback by class stays for
        # files edited outside this editor, and the analysis notes say
        # when it fired.
        # v0.1.196 — moved to ``ogr_core.support.reconcile_support_refs``,
        # which an agent editing the sets calls too.
        from ogr_core.support.support import reconcile_support_refs
        reconcile_support_refs(self.project)
        self.project.is_dirty = True
        if hasattr(self.project, "_notify"):
            self.project._notify("support_types_changed")
            self.project._notify("supports_changed")
        super().accept()
