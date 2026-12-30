# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
Print preview of an Interpret figure (spec 012, RF-6): the page as it will
come out, with its scale and its title block, and what one chooses of it.

Not modal: the view it prints can be zoomed, annotated or moved while it is
open, and *Refresh* takes it again.

Author: Samuel Sáez López
"""
from __future__ import annotations

from PySide6.QtCore import QEvent
from PySide6.QtPrintSupport import (QPageSetupDialog, QPrintDialog,
                                    QPrintPreviewWidget)
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog,
                               QDialogButtonBox, QFormLayout, QHBoxLayout,
                               QLabel, QLineEdit, QPushButton, QSizePolicy,
                               QVBoxLayout, QWidget)

from ogr_gui.i18n import tr
from ogr_gui.printing import (VIEW, WHOLE, PrintOptions, no_printer_text,
                              printed_text)
from ogr_gui.widgets.number_box import NumberBox


class PrintFigureDialog(QDialog):
    """``paint(printer, options)`` draws the page and returns its
    :class:`~ogr_gui.printing.Printed`, or None when there is nothing.
    ``add(options)`` keeps the figure for the PDF report and returns what to
    say of it; without it there is no such button."""

    def __init__(self, printer, paint, options=None, parent=None,
                 add=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Print Preview"))
        self.resize(1000, 640)
        self._printer, self._paint, self._add = printer, paint, add
        options = options or PrintOptions()

        form = QFormLayout()
        self.cbo_area = QComboBox()
        self.cbo_area.addItem(tr("Everything drawn"), WHOLE)
        self.cbo_area.addItem(tr("What the view shows"), VIEW)
        self.cbo_scale = QComboBox()
        self.cbo_scale.addItem(tr("Round, to fit"), False)
        self.cbo_scale.addItem(tr("This one:"), True)
        self.spn_scale = NumberBox()
        self.spn_scale.setPrefix("1:")
        self.spn_scale.setDecimals(0)
        self.spn_scale.setRange(1.0, 1.0e7)
        self.spn_scale.setValue(options.denominator or 100.0)
        # the page is drawn again when the number is typed whole
        self.spn_scale.setKeyboardTracking(False)
        self.txt_figure = QLineEdit(options.figure_number)
        self.chk_block = QCheckBox(tr("Title block"))
        self.chk_block.setChecked(options.title_block)
        self.cbo_area.setCurrentIndex(self.cbo_area.findData(options.area))
        self.cbo_scale.setCurrentIndex(
            self.cbo_scale.findData(options.denominator is not None))
        form.addRow(tr("Area:"), self.cbo_area)
        form.addRow(tr("Scale:"), self.cbo_scale)
        form.addRow("", self.spn_scale)
        form.addRow(self.chk_block)
        form.addRow(tr("Figure No.:"), self.txt_figure)
        self.lbl_note = QLabel()
        self.lbl_note.setWordWrap(True)

        side = QWidget()
        # as wide as its longest choice, in either language
        side.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Preferred)
        column = QVBoxLayout(side)
        column.setContentsMargins(0, 0, 0, 0)
        column.addLayout(form)
        column.addWidget(self.lbl_note)
        column.addStretch(1)

        self.preview = QPrintPreviewWidget(printer, self)
        self.preview.paintRequested.connect(self._paint_page)
        middle = QHBoxLayout()
        middle.addWidget(side)
        middle.addWidget(self.preview, 1)

        box = QDialogButtonBox(QDialogButtonBox.Close)
        self.btn_print = QPushButton(tr("Print..."))
        self.btn_setup = QPushButton(tr("Page Setup..."))
        self.btn_refresh = QPushButton(tr("Refresh"))
        self.btn_report = QPushButton(tr("Add to Report"))
        self.btn_report.setToolTip(tr(
            "Keeps this figure, without its title block and its scale, for "
            "File > Generate Report of the main window."))
        buttons = [(self.btn_refresh, self.refresh),
                   (self.btn_setup, self._page_setup),
                   (self.btn_print, self._print)]
        if add is not None:
            buttons.append((self.btn_report, self._add_to_report))
        for button, slot in buttons:
            box.addButton(button, QDialogButtonBox.ActionRole)
            button.clicked.connect(slot)
            button.setAutoDefault(False)
        box.rejected.connect(self.close)
        vbox = QVBoxLayout(self)
        vbox.addLayout(middle, 1)
        # what was added to the report, on its own line: the note above is
        # of the page, and is written again each time the page is drawn
        self.lbl_added = QLabel()
        self.lbl_added.setWordWrap(True)
        self.lbl_added.hide()
        vbox.addWidget(self.lbl_added)
        vbox.addWidget(box)

        self._gate()
        self.cbo_area.currentIndexChanged.connect(self.refresh)
        self.cbo_scale.currentIndexChanged.connect(self.refresh)
        self.spn_scale.valueChanged.connect(self.refresh)
        self.chk_block.toggled.connect(self.refresh)
        self.txt_figure.editingFinished.connect(self.refresh)

    def options(self) -> PrintOptions:
        return PrintOptions(
            denominator=(self.spn_scale.value()
                         if self.cbo_scale.currentData() else None),
            area=self.cbo_area.currentData(),
            figure_number=self.txt_figure.text().strip(),
            title_block=self.chk_block.isChecked())

    def _gate(self) -> None:
        self.spn_scale.setEnabled(bool(self.cbo_scale.currentData()))
        self.txt_figure.setEnabled(self.chk_block.isChecked())

    def changeEvent(self, event) -> None:  # noqa: N802
        """Back from the drawing: the page is of what it shows now, which is
        what Print... would print."""
        super().changeEvent(event)
        if (event.type() == QEvent.ActivationChange
                and self.isActiveWindow() and self.isVisible()):
            self.refresh()

    def refresh(self, *_args) -> None:
        self._gate()
        self.preview.updatePreview()

    def _paint_page(self, printer) -> bool:
        """Whether the page was drawn. One that cannot be says why: Qt calls
        this from a signal, and an exception here would go nowhere (D513)."""
        import traceback
        try:
            printed = self._paint(printer, self.options())
        except Exception as exc:  # noqa: BLE001 - said, never silent
            traceback.print_exc()
            from ogr_gui.core_messages import error_text
            self.lbl_note.setText(
                tr("The page could not be drawn: {0}").format(
                    f"{type(exc).__name__}: {error_text(exc)}"))
            return False
        if printed is None:
            self.lbl_note.setText(tr("The view shows nothing to print."))
            return False
        self.lbl_note.setText(
            "" if printed.fits else
            tr("At this scale the area does not fit on the page: only its "
               "middle is printed."))
        if not self.cbo_scale.currentData():
            self.spn_scale.blockSignals(True)
            self.spn_scale.setValue(printed.denominator)
            self.spn_scale.blockSignals(False)
        return True

    def _add_to_report(self, _checked=False) -> None:
        self.lbl_added.setText(self._add(self.options()))
        self.lbl_added.show()

    def _page_setup(self, _checked=False) -> None:
        if QPageSetupDialog(self._printer, self).exec():
            self.refresh()

    def _print(self, _checked=False) -> None:
        # v0.1.637 (D561) -- as the modeller's Print
        why = no_printer_text()
        if why:
            self.lbl_note.setText(why)
        elif (QPrintDialog(self._printer, self).exec()
                and self._paint_page(self._printer)):
            self.lbl_note.setText(" ".join(
                t for t in (printed_text(self._printer),
                            self.lbl_note.text()) if t))
