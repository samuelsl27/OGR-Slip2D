# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
A table cell that sorts by its number and shows its text.

v0.1.605 (D522). ``QTableWidgetItem`` compares what it shows, so a factor of
100.0 came before one of 12.0 and before one of 2.5. The number was already
kept in ``Qt.UserRole``, where the comparison does not look.

Author: Samuel Sáez López (UPCT)
"""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QTableWidgetItem


def _rank(value) -> tuple:
    """The numbers in order, then what is not one: an empty cell, a NaN
    (which compares false with everything and would leave no order)."""
    if (not isinstance(value, (int, float)) or isinstance(value, bool)
            or value != value):
        return (1, 0.0)
    return (0, value)


class NumberItem(QTableWidgetItem):
    """``text`` on the screen, ``value`` for the order; ``value`` None for
    an empty cell of a column of numbers."""

    def __init__(self, text: str, value: Optional[float]) -> None:
        super().__init__(text)
        self.setData(Qt.ItemDataRole.UserRole, value)

    def __lt__(self, other) -> bool:
        return (_rank(self.data(Qt.ItemDataRole.UserRole))
                < _rank(other.data(Qt.ItemDataRole.UserRole)))
