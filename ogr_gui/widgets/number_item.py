# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
The cells of this program's tables that ``ogr_ui`` has no twin of: one that
sorts by its number and shows its text, and one for a number out of a file.

v0.1.605 (D522). ``QTableWidgetItem`` compares what it shows, so a factor of
100.0 came before one of 12.0 and before one of 2.5. The number was already
kept in ``Qt.UserRole``, where the comparison does not look.

v0.1.656 (spec 014). ``number_cell`` of ``ogr_ui`` refuses a number that is
not finite, and a project file can carry one: Edit Coordinates, which is where
a broken vertex is put right, did not open.

Author: Samuel Sáez López
"""
from __future__ import annotations

import math
from typing import Union

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QTableWidgetItem

from ogr_ui.widgets.number_box import number_cell


def _rank(value) -> tuple:
    """The numbers in order, then what is not one: an empty cell, a NaN
    (which compares false with everything and would leave no order). Plain
    floats: NumPy's answer a comparison with a type Qt does not take. A
    point (v0.1.609) goes by its x and then by its y."""
    if isinstance(value, (list, tuple)):
        return (0, *(float(v) for v in value))
    if (not isinstance(value, (int, float)) or isinstance(value, bool)
            or value != value):
        return (1, 0.0)
    return (0, float(value))


class NumberItem(QTableWidgetItem):
    """``text`` on the screen, ``value`` for the order: a number, a point,
    or None for an empty cell of a column of them."""

    def __init__(self, text: str,
                 value: Union[float, tuple, None]) -> None:
        super().__init__(text)
        self.setData(Qt.ItemDataRole.UserRole, value)

    def __lt__(self, other) -> bool:
        return (_rank(self.data(Qt.ItemDataRole.UserRole))
                < _rank(other.data(Qt.ItemDataRole.UserRole)))


def file_cell(value: float, text: str) -> QTableWidgetItem:
    """``number_cell`` for a number that comes from a project: one that is
    not finite is shown as it reads («nan») and is no number of the table."""
    return (number_cell(value, text) if math.isfinite(value)
            else QTableWidgetItem(text))
