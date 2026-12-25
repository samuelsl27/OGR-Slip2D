# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
D519 (v0.1.613) — the whole reason of a grey menu entry can be read at any
window width.

The invariant
-------------
The reason goes to the status bar, which cuts it with «…» where its indicators
begin (D325, D355). The bar keeps the whole text as its tooltip, but the
message goes away when the pointer leaves the entry to reach it, and no menu
showed a tooltip: on a window of 1366 px the reason of *Add Drawdown Line*
could be read nowhere. What is protected:

* resting the pointer on a grey entry shows its whole reason beside it, at
  1366 and at 1024 px, in both windows' menus (one filter serves both), and
  the text can break its lines;
* an enabled entry shows nothing, as before.

Cost: one MainWindow, no analysis.
"""
from __future__ import annotations

import os
from html import unescape

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent  # noqa: E402
from PySide6.QtGui import QHelpEvent  # noqa: E402
from PySide6.QtWidgets import (QApplication, QMenu, QStatusBar,  # noqa: E402
                               QToolTip)

_W: list = []


def _window(width):
    if not _W:
        QApplication.instance() or QApplication([])
        from ogr_gui.main_window import MainWindow
        _W.append(MainWindow())
    w = _W[0]
    w.resize(width, 700)
    w.show()
    w.refresh_action_availability()
    QApplication.processEvents()
    return w


def _rest_on(w, act):
    """The tooltip Qt would leave with the pointer resting on ``act``."""
    menu = next(o for o in act.associatedObjects() if isinstance(o, QMenu))
    menu.popup(w.mapToGlobal(w.rect().center()))
    QApplication.processEvents()
    QToolTip.hideText()
    try:
        pos = menu.actionGeometry(act).center()
        QApplication.sendEvent(menu, QHelpEvent(
            QEvent.Type.ToolTip, pos, menu.mapToGlobal(pos)))
        return QToolTip.text() if QToolTip.isVisible() else ""
    finally:
        QToolTip.hideText()
        menu.hide()


class TestTheWholeReason:

    def test_a_grey_entry_shows_it_at_any_width(self):
        for width in (1366, 1024):
            w = _window(width)
            try:
                act = w._actions["add_drawdown"]
                reason = act.statusTip()
                assert not act.isEnabled() and len(reason) > 60
                # the premise: the bar cannot hold it
                w.ogr_status.showMessage(reason, 1000)
                assert QStatusBar.currentMessage(w.ogr_status) != reason, width
                shown = _rest_on(w, act)
                assert shown.startswith("<qt>"), (width, shown)
                assert unescape(shown[4:-5]) == reason, (width, shown)
            finally:
                w.ogr_status.clearMessage()
                w.hide()

    def test_every_grey_entry_of_the_bar_has_the_filter(self):
        """Submenus included: the filter is what shows the reason."""
        w = _window(1366)
        try:
            grey = [a for a in w._actions.values()
                    if not a.isEnabled() and a.statusTip()
                    and any(isinstance(o, QMenu)
                            for o in a.associatedObjects())]
            assert len(grey) > 5
            silent = [a.text() for a in grey if not _rest_on(w, a)]
            assert not silent, silent
        finally:
            w.hide()

    def test_an_enabled_entry_shows_nothing(self):
        w = _window(1366)
        try:
            act = w._actions["add_wt"]
            assert act.isEnabled() and act.toolTip()
            assert _rest_on(w, act) == ""
        finally:
            w.hide()
