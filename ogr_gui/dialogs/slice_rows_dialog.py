# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
Which rows the Slice Data panel shows (spec 012, RF-3).

One box per datum, under the panel's own headings, and All / None. Not modal
and with nothing to accept: each box moves the panel at once, so the reader
sees what is left while choosing. What is hidden is hidden from the copy too.

Author: Samuel Sáez López
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QHBoxLayout,
                               QListWidget, QListWidgetItem, QPushButton,
                               QVBoxLayout)

from ogr_gui.i18n import tr


class SliceRowsDialog(QDialog):
    """``rows``: ``(label, is_heading)`` of every row, in order; ``hidden``:
    the labels of the ones not shown."""

    #: the set of hidden labels, on every change
    changed = Signal(object)

    def __init__(self, rows, hidden, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Rows of the slice table"))
        self.resize(340, 460)
        vbox = QVBoxLayout(self)
        self.list = QListWidget()
        for label, heading in rows:
            item = QListWidgetItem(tr(label))
            if heading:
                font = item.font()
                font.setBold(True)
                item.setFont(font)
                item.setFlags(Qt.ItemIsEnabled)
            else:
                item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable
                              | Qt.ItemIsSelectable)
                item.setCheckState(Qt.Unchecked if label in hidden
                                   else Qt.Checked)
                item.setData(Qt.UserRole, label)
            self.list.addItem(item)
        self.list.itemChanged.connect(self._emit)
        vbox.addWidget(self.list)
        row = QHBoxLayout()
        self.btn_all = QPushButton(tr("All"))
        self.btn_all.clicked.connect(lambda: self._set_all(True))
        self.btn_none = QPushButton(tr("None"))
        self.btn_none.clicked.connect(lambda: self._set_all(False))
        row.addWidget(self.btn_all)
        row.addWidget(self.btn_none)
        row.addStretch(1)
        vbox.addLayout(row)
        box = QDialogButtonBox(QDialogButtonBox.Close)
        box.rejected.connect(self.close)
        vbox.addWidget(box)

    def _items(self):
        for i in range(self.list.count()):
            item = self.list.item(i)
            if item.data(Qt.UserRole) is not None:
                yield item

    def hidden(self) -> set:
        return {item.data(Qt.UserRole) for item in self._items()
                if item.checkState() == Qt.Unchecked}

    def set_shown(self, label: str, on: bool) -> None:
        for item in self._items():
            if item.data(Qt.UserRole) == label:
                item.setCheckState(Qt.Checked if on else Qt.Unchecked)

    def set_hidden(self, labels) -> None:
        """Follow the table when something else shows or hides its rows."""
        self.list.blockSignals(True)
        for item in self._items():
            item.setCheckState(Qt.Unchecked if item.data(Qt.UserRole)
                               in labels else Qt.Checked)
        self.list.blockSignals(False)

    def _set_all(self, on: bool) -> None:
        self.list.blockSignals(True)
        for item in self._items():
            item.setCheckState(Qt.Checked if on else Qt.Unchecked)
        self.list.blockSignals(False)
        self._emit()

    def _emit(self, *_args) -> None:
        self.changed.emit(self.hidden())
