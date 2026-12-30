# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
The options of the PDF report (v0.1.339, D336).

*Generate Report* asks these before the file name: whether the report
carries one figure per method, how the figures are framed and whether they
draw the annotation layer. The same three are the parameters of the
``report_generate`` operation, so a script and the window ask for the same
report.

An option that cannot change the report is greyed and says why (rule 7):
the search-area frame without a grid of slip centres, the annotations
without a visible one.

v0.1.624 (spec 012, RF-6) -- and the views kept from *Interpret*, each with
its caption, which is changed here. One of an earlier computation starts
unticked: its numbers are not the ones of the report.

v0.1.635 (D533) -- and the surfaces whose slices the report prints besides
each critical surface's: the ones the user drew, and the ones kept from
*Interpret*, which can be removed.

Author: Samuel Sáez López
"""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QImage, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QButtonGroup,
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QGroupBox,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
)

from ogr_gui.i18n import tr


class ReportDialog(QDialog):
    """Choose the figures of the PDF report."""

    def __init__(self, project, results, parent=None, views=(),
                 surfaces=(), factor_report=None, current_model=True):
        super().__init__(parent)
        from ogr_api.report_figures import has_centres
        from ogr_core.dxf.annotation_export import visible_annotations

        self.setWindowTitle(tr("Generate Report"))
        v = QVBoxLayout(self)

        self.chk_figures = QCheckBox(tr("Critical surface of each method"))
        self.chk_figures.setChecked(True)
        # v0.1.450 (D423) -- on a seismic run the contours are of its own
        # number, and the tooltip said "factor of safety" of them
        self.chk_figures.setToolTip(tr(
            "One figure per method: the model, that method's critical "
            "surface and, with a grid of slip centres, the contours at each "
            "centre of the number the run reports: the minimum factor of "
            "safety or, on a Ky or a Newmark run, the minimum Ky or the "
            "maximum Newmark displacement."))
        v.addWidget(self.chk_figures)

        self.gb_framing = QGroupBox(tr("Framing"))
        fv = QVBoxLayout(self.gb_framing)
        self.rb_model = QRadioButton(tr("Model"))
        self.rb_search_area = QRadioButton(tr("Model and search area"))
        self.rb_search_area.setToolTip(tr(
            "The model and every slip centre the search evaluated, the same "
            "frame in every figure so that they compare."))
        self.rb_model.setChecked(True)
        self._framing = QButtonGroup(self)
        for rb in (self.rb_model, self.rb_search_area):
            self._framing.addButton(rb)
            fv.addWidget(rb)
        v.addWidget(self.gb_framing)

        self.chk_annotations = QCheckBox(tr("Annotations"))
        self.chk_annotations.setChecked(True)
        self.chk_annotations.setToolTip(tr(
            "The lines, texts, dimensions, axes and images drawn with the "
            "Tools menu."))
        v.addWidget(self.chk_annotations)

        # Availability reflects the run and the model, so nothing offered
        # leaves the report unchanged
        if not has_centres(results):
            self.rb_search_area.setEnabled(False)
            self.rb_search_area.setToolTip(tr(
                "No search of this run has a grid of slip centres."))
        self._has_annotations = bool(visible_annotations(project))
        if not self._has_annotations:
            self.chk_annotations.setEnabled(False)
            self.chk_annotations.setChecked(False)
            self.chk_annotations.setToolTip(tr(
                "The model has no visible annotation."))
        self.chk_figures.toggled.connect(self._figures_toggled)
        v.addWidget(self._views_group(results, list(views)))
        v.addWidget(self._surfaces_group(project, results, list(surfaces),
                                         factor_report, current_model))
        if views and self._surfaces:
            # the two lists full made the dialog 750 px high in Spanish, over
            # the 728 of a 1366×768 screen
            for lst in (self.lst_views, self.lst_surfaces):
                lst.setMaximumHeight(120)
        v.addStretch(1)

        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText(tr("Generate"))
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)

    # ------------------------------------------------------------------
    def _views_group(self, results, views) -> QGroupBox:
        self.gb_views = QGroupBox(tr("Views from Interpret"))
        box = QVBoxLayout(self.gb_views)
        self.lst_views = QListWidget()
        self.lst_views.setIconSize(QSize(96, 64))
        self.lst_views.setMinimumWidth(420)
        self.lst_views.setMaximumHeight(220)
        self.lst_views.setWordWrap(True)
        self.lst_views.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self._views = {}
        old = False
        for n, view in enumerate(views):
            thumb = QImage.fromData(view.png).scaled(
                self.lst_views.iconSize(), Qt.KeepAspectRatio,
                Qt.SmoothTransformation)
            item = QListWidgetItem(QIcon(QPixmap.fromImage(thumb)),
                                   view.caption)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable
                          | Qt.ItemIsEditable)
            current = view.is_of(results)
            old = old or not current
            item.setCheckState(Qt.Checked if current else Qt.Unchecked)
            item.setData(Qt.UserRole, n)
            self._views[n] = view
            self.lst_views.addItem(item)
        self.lbl_views = QLabel(
            tr("Double-click a caption to change it.") if views else
            tr("In Interpret, File > Print Preview > Add to Report keeps the "
               "view here."))
        if old:
            self.lbl_views.setText(self.lbl_views.text() + "\n" + tr(
                "The unticked ones are of an earlier computation."))
        self.lbl_views.setWordWrap(True)
        self.btn_remove = QPushButton(tr("Remove"))
        self.btn_remove.setAutoDefault(False)
        self.btn_remove.clicked.connect(self._remove_views)
        self.lst_views.itemSelectionChanged.connect(self._gate_remove)
        self.lst_views.setVisible(bool(views))
        self.btn_remove.setVisible(bool(views))
        self._gate_remove()
        box.addWidget(self.lbl_views)
        box.addWidget(self.lst_views)
        box.addWidget(self.btn_remove, 0, Qt.AlignLeft)
        return self.gb_views

    def _gate_remove(self) -> None:
        self.btn_remove.setEnabled(bool(self.lst_views.selectedItems()))

    def _remove_views(self, _checked=False) -> None:
        for item in self.lst_views.selectedItems():
            self.lst_views.takeItem(self.lst_views.row(item))

    def _items(self) -> list:
        return [self.lst_views.item(i) for i in range(self.lst_views.count())]

    def accept(self) -> None:
        for item in self._items():
            self._views[item.data(Qt.UserRole)].caption = item.text().strip()
        super().accept()

    def kept_views(self) -> list:
        """The views not removed, in their order."""
        return [self._views[i.data(Qt.UserRole)] for i in self._items()]

    def chosen_views(self) -> list:
        """The ticked ones: what the report prints."""
        return [self._views[i.data(Qt.UserRole)] for i in self._items()
                if i.checkState() == Qt.Checked]

    # ------------------------------------------------------------------
    def _surfaces_group(self, project, results, kept,
                        factor_report, current_model) -> QGroupBox:
        from ogr_api.report_surfaces import (captioned, user_surfaces,
                                             without_slices)
        from ogr_gui.core_messages import note_text
        from ogr_gui.labels import method_name

        gb = QGroupBox(tr("Slice Tables"))
        box = QVBoxLayout(gb)
        self.lst_surfaces = QListWidget()
        self.lst_surfaces.setMinimumWidth(420)
        self.lst_surfaces.setMaximumHeight(140)
        self.lst_surfaces.setWordWrap(True)
        self.lst_surfaces.setSelectionMode(QAbstractItemView.ExtendedSelection)
        # Each row's ``(caption, evaluation, what Interpret kept or None)``
        self._surfaces = [
            (caption, ev, None) for caption, ev in captioned(
                project, results, user_surfaces(results),
                factor_report=factor_report, translate=note_text,
                method_name=method_name)]
        self._surfaces += [(k.caption(results), k.evaluation, k)
                           for k in kept]
        old = False
        for n, (caption, _ev, k) in enumerate(self._surfaces):
            item = QListWidgetItem(caption)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            current = k is None or k.is_of(results)
            old = old or not current
            item.setCheckState(Qt.Checked if current else Qt.Unchecked)
            item.setData(Qt.UserRole, n)
            self.lst_surfaces.addItem(item)
        text = tr("Besides the critical surface of each method, which is "
                  "always there. In Interpret, Data > Add Slice Table to "
                  "Report keeps a surface here.")
        missing = without_slices(project, results) if current_model else []
        if missing:
            text += "\n" + tr(
                "Surfaces defined by the user that could not be divided into "
                "slices: {0}. The analysis notes say why.").format(", ".join(
                    "%s (%d)" % (method_name(m), n) for m, n in missing))
        if old:
            text += "\n" + tr("The unticked ones are of an earlier "
                              "computation.")
        self.lbl_surfaces = QLabel(text)
        self.lbl_surfaces.setWordWrap(True)
        self.btn_remove_surface = QPushButton(tr("Remove"))
        self.btn_remove_surface.setAutoDefault(False)
        self.btn_remove_surface.clicked.connect(self._remove_surfaces)
        self.lst_surfaces.itemSelectionChanged.connect(
            self._gate_remove_surface)
        self.lst_surfaces.setVisible(bool(self._surfaces))
        # only what Interpret kept can be taken away: a surface the user
        # drew is of the model
        self.btn_remove_surface.setVisible(bool(kept))
        self._gate_remove_surface()
        box.addWidget(self.lbl_surfaces)
        box.addWidget(self.lst_surfaces)
        box.addWidget(self.btn_remove_surface, 0, Qt.AlignLeft)
        return gb

    def _surface_items(self) -> list:
        return [self.lst_surfaces.item(i)
                for i in range(self.lst_surfaces.count())]

    def _removable(self) -> list:
        return [i for i in self.lst_surfaces.selectedItems()
                if self._surfaces[i.data(Qt.UserRole)][2] is not None]

    def _gate_remove_surface(self) -> None:
        self.btn_remove_surface.setEnabled(bool(self._removable()))

    def _remove_surfaces(self, _checked=False) -> None:
        for item in self._removable():
            self.lst_surfaces.takeItem(self.lst_surfaces.row(item))

    def kept_surfaces(self) -> list:
        """What Interpret kept and was not removed, in its order."""
        rows = [self._surfaces[i.data(Qt.UserRole)]
                for i in self._surface_items()]
        return [k for _c, _ev, k in rows if k is not None]

    def chosen_surfaces(self) -> list:
        """The ticked ones, as ``generate_report`` takes them."""
        return [self._surfaces[i.data(Qt.UserRole)][:2]
                for i in self._surface_items()
                if i.checkState() == Qt.Checked]

    def _figures_toggled(self, on: bool) -> None:
        self.gb_framing.setEnabled(on)
        self.chk_annotations.setEnabled(on and self._has_annotations)

    @property
    def options(self) -> dict:
        """The keyword arguments of ``method_figures`` and of the
        ``report_generate`` operation."""
        return {
            "figures": self.chk_figures.isChecked(),
            "framing": ("search_area" if self.rb_search_area.isChecked()
                        else "model"),
            "annotations": (self.chk_annotations.isChecked()
                            and self.chk_annotations.isEnabled()),
        }
