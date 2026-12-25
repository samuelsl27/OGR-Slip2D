# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
D523 and D524 (v0.1.614) — the strength editor of Define Materials is one, and
it fits its dialog.

The invariants
--------------
* **D523.** An editor that is rebuilt leaves nothing on screen of the one
  before. The panel is built three times while the dialog opens on a
  Generalized Anisotropic material, and ``deleteLater()`` asked before
  ``exec()`` waits for the dialog to close: three tables were visible, two of
  them dead, over the good one. The same rule empties the editor of Define
  Support.
* **D524.** With the dialog open at its own size, choosing any strength type
  leaves every control of its editor inside the visible column, in both
  languages. The labels of Snowden were whole sentences and pushed its five
  angles out; the census found SHANSEP, the undrained models by depth and
  Hoek-Brown (whose GSI button widened the column) cut too. What the short
  labels left out is in the tooltip.

Cost: one dialog per strength type and language, no analysis.
"""
from __future__ import annotations

import os
from contextlib import contextmanager

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QPoint  # noqa: E402
from PySide6.QtWidgets import (QApplication, QLabel, QPushButton,  # noqa: E402
                               QTableWidget, QWidget)


@contextmanager
def _language(code):
    from ogr_gui.i18n import current_language, set_language
    before = current_language()
    set_language(code)
    try:
        yield
    finally:
        set_language(before)


@contextmanager
def _real_font():
    """A real font, the one matplotlib brings: on Windows the offscreen
    platform has none and Qt gives every letter 12 px, so a width measured
    there is nobody's."""
    from pathlib import Path

    import matplotlib
    from PySide6.QtGui import QFont, QFontDatabase
    app = QApplication.instance() or QApplication([])
    before = QFont(app.font())
    loaded = QFontDatabase.addApplicationFont(str(
        Path(matplotlib.get_data_path()) / "fonts" / "ttf" / "DejaVuSans.ttf"))
    assert loaded >= 0
    app.setFont(QFont("DejaVu Sans", 9))
    try:
        yield
    finally:
        app.setFont(before)
        QFontDatabase.removeApplicationFont(loaded)


def _settle():
    """Layouts only, as inside a modal dialog: what ``deleteLater`` asked
    before it opened is not deleted while it is open."""
    app = QApplication.instance()
    for _ in range(3):
        app.sendPostedEvents(None, QEvent.Type.LayoutRequest)
        app.processEvents()


def _dialog(*strengths):
    from ogr_core.materials import Material
    from ogr_gui.dialogs.material_properties_dialog import (
        MaterialPropertiesDialog)
    QApplication.instance() or QApplication([])
    dlg = MaterialPropertiesDialog(
        [Material(name=f"M{i}", unit_weight=20.0, strength=s)
         for i, s in enumerate(strengths)])
    return dlg


def _ranges():
    from ogr_core.materials.strength_model import StrengthModel
    clay = {"model_id": "mohr_coulomb",
            "params": {"cohesion": 5.0, "friction_angle": 15.0}}
    return StrengthModel.from_dict({
        "model_id": "generalized_anisotropic", "params": {},
        "rules": [{"angle_min": -90.0, "angle_max": -20.0, "model": clay},
                  {"angle_min": -20.0, "angle_max": 90.0, "model": clay}]})


def _seen(owner, kind):
    return [w for w in owner.findChildren(kind) if w.isVisible()]


class TestOneEditor:

    def test_the_dialog_opens_with_one(self):
        from ogr_core.materials import MohrCoulomb
        dlg = _dialog(_ranges(), MohrCoulomb())
        dlg.show()
        _settle()
        try:
            tables = _seen(dlg, QTableWidget)
            assert [t.rowCount() for t in tables] == [2], len(tables)
            assert len([b for b in _seen(dlg, QPushButton)
                        if b.text() == "+ Row"]) == 1
            dlg.list.setCurrentRow(1)
            _settle()
            assert _seen(dlg, QTableWidget) == []
        finally:
            dlg.close()

    def test_snowden_too(self):
        from ogr_core.materials.builtin_models import (
            SnowdenModifiedAnisotropicLinear)
        dlg = _dialog(SnowdenModifiedAnisotropicLinear())
        dlg.show()
        _settle()
        try:
            texts = [b.text() for b in _seen(dlg.param_panel, QPushButton)]
            assert len(texts) == len(set(texts)) == 2, texts
        finally:
            dlg.close()

    def test_the_support_editor(self):
        from ogr_core.support import UserDefined
        from ogr_gui.dialogs import define_support_dialog as dsd
        QApplication.instance() or QApplication([])
        editor = dsd._SupportParamPanel()
        editor.set_type(UserDefined)
        editor.set_type(UserDefined)
        editor.show()
        _settle()
        try:
            assert len(_seen(editor, QTableWidget)) == 1
        finally:
            editor.close()


class TestItFits:

    def test_every_strength_type_in_both_languages(self):
        from ogr_core.materials import MohrCoulomb
        from ogr_gui.dialogs.material_properties_dialog import REGISTRY
        cut = []
        for code in ("en", "es"):
            with _language(code), _real_font():
                for mid in REGISTRY.all():
                    dlg = _dialog(MohrCoulomb(), MohrCoulomb())
                    dlg.show()
                    _settle()
                    opened = dlg.width()
                    dlg.cbo_strength.setCurrentIndex(
                        dlg.cbo_strength.findData(mid))
                    _settle()
                    port = dlg.scroll.viewport()
                    out = max([w.mapTo(port, QPoint(w.width(), 0)).x()
                               - port.width()
                               for w in dlg.param_panel.findChildren(QWidget)
                               if w.parent() is dlg.param_panel
                               and w.isVisible()] or [0])
                    if out > 0 or dlg.width() != opened:
                        cut.append((code, mid, out, dlg.width() - opened))
                    dlg.close()
        assert not cut, cut

    def test_the_whole_sentence_is_in_the_tooltip(self):
        from html import unescape
        from ogr_core.materials.builtin_models import (
            SnowdenModifiedAnisotropicLinear as Snowden)
        from ogr_gui.i18n import tr
        with _language("es"):
            dlg = _dialog(Snowden())
            for name, (_d, _u, text) in Snowden.PARAMETERS.items():
                box = dlg.param_panel._editors[name]
                label = next(
                    la for la in dlg.param_panel.findChildren(QLabel)
                    if la.buddy() is box or la is
                    dlg.param_panel._form.labelForField(box))
                assert tr(text) != text
                for w in (box, label):
                    assert tr(text) in unescape(w.toolTip()), name
                    assert name in w.toolTip()
                assert len(label.text()) < len(tr(text))
