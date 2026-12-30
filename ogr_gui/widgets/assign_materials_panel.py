# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
Floating "Assign Materials" panel.

Workflow:
    1. User opens Properties → Assign Materials
    2. A floating panel appears with a list of all project materials,
       each with its colour swatch.
    3. User selects a material in the list → that material becomes
       the "active paint".
    4. Canvas enters ASSIGN_MATERIAL mode. Every click on a material
       region (or a closed material boundary) paints it with the
       active material; one on a weak layer asks for the layer's own.
       With "(None)" active, the click takes the region's material off.

Closing the panel returns the canvas to SELECT mode. Esc, or any other
tool, leaves the panel open and paused (v0.1.632): it says so, and a
click on a material goes back to painting.

While it is open the list follows the materials of the model (v0.1.633):
the window hands them over with :meth:`AssignMaterialsPanel.set_materials`.

Author: Samuel Sáez López
"""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QSignalBlocker, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPixmap
from PySide6.QtWidgets import (
    QDockWidget,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from ogr_gui.i18n import tr  # noqa: E402
from ogr_gui.themes import theme_color


# ======================================================================
class AssignMaterialsPanel(QDockWidget):
    """Floating dock listing materials + paint picker."""

    #: material_id, or an empty string for the "(None)" row
    material_selected = Signal(str)
    closed_by_user = Signal()

    def __init__(self, materials: list, parent=None) -> None:
        super().__init__(tr("Assign Materials"), parent)
        self._painting = True
        self._shown: Optional[list] = None
        self.setObjectName("AssignMaterialsDock")
        self.setAllowedAreas(
            Qt.RightDockWidgetArea | Qt.LeftDockWidgetArea | Qt.BottomDockWidgetArea
        )
        self.setFeatures(
            QDockWidget.DockWidgetFloatable
            | QDockWidget.DockWidgetMovable
            | QDockWidget.DockWidgetClosable
        )

        container = QWidget()
        vbox = QVBoxLayout(container)
        vbox.setContentsMargins(6, 6, 6, 6)

        hint = QLabel(
            tr("Pick a material below, then click on a region of the canvas\n"
            "to paint it.  Close this panel to exit."))
        hint.setWordWrap(True)
        hint.setStyleSheet(f"color: {theme_color('muted')}; font-size: 9pt; padding: 2px;")
        vbox.addWidget(hint)

        self.list = QListWidget()
        self.list.setIconSize(self.list.iconSize() * 1.2)
        self._fill(materials)
        if self.list.count() > 1:
            self.list.setCurrentRow(1)  # first material by default
        self.list.itemSelectionChanged.connect(self.announce_selection)
        # the row already marked changes no selection, and it is the one a
        # paused panel is resumed with: by click, or by Enter
        self.list.itemClicked.connect(self.announce_selection)
        self.list.itemActivated.connect(self._pick)
        vbox.addWidget(self.list, 1)

        btn_row = QHBoxLayout()
        self.status = QLabel(tr("<i>No material selected</i>"))
        self.status.setStyleSheet(f"color: {theme_color('muted')}; font-size: 9pt;")
        self.status.setWordWrap(True)
        btn_row.addWidget(self.status, 1)
        btn_close = QPushButton(tr("Close"))
        btn_close.clicked.connect(lambda: (self.closed_by_user.emit(),
                                             self.close()))
        btn_row.addWidget(btn_close)
        vbox.addLayout(btn_row)

        self.setWidget(container)
        self.announce_selection()

    def _fill(self, materials) -> bool:
        """Write the rows again; False, touching nothing, when they already
        say the same: most of the edits of a model are of something else,
        and a row written again loses the scroll and the focus."""
        rows = [(m.id, m.name, getattr(m, "color", "#d4a373"))
                for m in materials]
        if rows == self._shown:
            return False
        self._shown = rows
        self.list.clear()
        # "(None)" entry at the top for unassigning
        none_item = QListWidgetItem(tr("(None — unassign)"))
        none_item.setData(Qt.UserRole, "")
        self.list.addItem(none_item)
        for mid, name, color in rows:
            item = QListWidgetItem(name)
            item.setData(Qt.UserRole, mid)
            # Colour swatch
            swatch = QPixmap(16, 16)
            swatch.fill(QColor(color))
            item.setIcon(QIcon(swatch))
            self.list.addItem(item)
        return True

    def set_materials(self, materials, marked: Optional[str]) -> None:
        """The materials of the model now, and the row the window paints
        with: a material id, or "" for "(None)" (v0.1.633).

        A material that is gone leaves NO row marked, not the first one: the
        next click would paint with something nobody picked. And nothing is
        announced: the window already knows, and an announcement is a pick,
        which would take the tool."""
        with QSignalBlocker(self.list):
            if not self._fill(materials):
                return
            for i in range(self.list.count()):
                if self.list.item(i).data(Qt.UserRole) == marked:
                    self.list.setCurrentRow(i)
                    break
        self._show_status()

    def _marked(self) -> Optional[QListWidgetItem]:
        """The row marked, or None. Not ``currentItem``: Qt gives a list
        with no current row its first one as soon as it takes the focus,
        without marking it."""
        items = self.list.selectedItems()
        return items[0] if items else None

    def _pick(self, item) -> None:
        """Enter on a row, which may be the current one and not marked."""
        self.list.setCurrentItem(item)
        self.announce_selection()

    def set_painting(self, on: bool) -> None:
        """Whether a click on the canvas paints now. The window says it when
        the tool changes (v0.1.632): after Esc the panel went on saying
        which material was active, and the click did nothing."""
        self._painting = on
        self._show_status()

    def _show_status(self) -> None:
        item = self._marked()
        if not self._painting:
            self.status.setText(
                tr("Paused: click a material to go on painting."))
        elif item is None:
            self.status.setText(tr("<i>No material selected</i>"))
        else:
            self.status.setText(
                tr('Active: <b>{0}</b>').format(item.text()))

    def announce_selection(self, _item=None) -> None:
        """Say which material is active, in the panel and by the signal.

        The constructor calls it for the text alone: nobody can be connected
        yet. Whoever opens the panel calls it again once connected
        (v0.1.631), or the panel shows a material the window does not have.
        """
        item = self._marked()
        if item is None:
            return
        self._show_status()
        self.material_selected.emit(item.data(Qt.UserRole) or "")

    def closeEvent(self, event) -> None:  # noqa: N802
        self.closed_by_user.emit()
        super().closeEvent(event)
