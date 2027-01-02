# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
Layouts that are emptied and filled again.

It was in ``dialog_size``, which is ``ogr_ui``'s since v0.1.655 (spec 014,
step 2); this one is of this program only.
"""
from __future__ import annotations


def clear_layout(layout) -> None:
    """Empty ``layout``, nested layouts too, for an editor that is rebuilt.

    v0.1.614 (D523) -- each widget is HIDDEN before ``deleteLater()``: Qt
    deletes it when control returns to the event loop that was running when
    it was asked, and a dialog rebuilds its editors before its own ``exec()``.
    Until the dialog closed, the old editors stayed on screen over the good
    one: Define Materials opened on a Generalized Anisotropic material showed
    three tables. Not ``setParent(None)``: an editor can be rebuilt from the
    signal of one of its own combos, which Python would then destroy while
    it is still emitting.
    """
    while layout.count():
        item = layout.takeAt(0)
        widget, inner = item.widget(), item.layout()
        if widget is not None:
            widget.hide()
            widget.deleteLater()
        elif inner is not None:
            clear_layout(inner)
