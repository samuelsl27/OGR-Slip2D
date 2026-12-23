# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""A number typed in a dialog is the number used, on any machine (v0.1.592,
D511).

Invariant: the decimal mark is the point whatever the locale of the machine,
a comma never goes in, and a refused comma is SAID. ``QDoubleSpinBox`` reads
with the machine's locale: with es_ES a scale factor typed «1.2» was 12, with
en_US «1,2» was 12, and neither said a word.

On 0.1.591 every test here fails: the box did not exist, the Scale dialog
gave 12, and a vertex typed with a comma disappeared from its boundary.
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import pytest  # noqa: E402
from PySide6.QtCore import QLocale  # noqa: E402
from PySide6.QtGui import QValidator  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import (QApplication, QLineEdit,  # noqa: E402
                               QStyleOptionViewItem)

_GUI = Path(__file__).resolve().parent.parent / "ogr_gui"


def _on_machine(name, fn):
    """``fn()`` with the machine's locale as ``name``, put back after."""
    QApplication.instance() or QApplication([])
    before = QLocale()
    try:
        QLocale.setDefault(QLocale(name))
        return fn()
    finally:
        QLocale.setDefault(before)


def _type(box, text):
    box.lineEdit().selectAll()
    QTest.keyClicks(box.lineEdit(), text)
    box.interpretText()
    return box.value()


class TestTheBox:

    def _box(self):
        from ogr_gui.widgets.number_box import NumberBox
        box = NumberBox()
        box.setDecimals(4)
        box.setRange(0.0, 1000.0)
        box.said = []
        box.comma_refused.connect(lambda: box.said.append(1))
        return box

    def test_a_point_is_the_decimal_mark(self):
        for loc in ("es_ES", "en_US", "de_DE"):
            def run():
                box = self._box()
                assert _type(box, "1.2") == 1.2, loc
                assert box.text() == "1.2000", (loc, box.text())
                assert _type(box, "1.000") == 1.0, loc
                assert not box.said
            _on_machine(loc, run)

    def test_a_comma_does_not_go_in_and_is_said(self):
        for loc in ("es_ES", "en_US"):
            def run():
                box = self._box()
                _type(box, "1,2")
                assert "," not in box.lineEdit().text()
                assert box.said, loc
                assert box.validate("1,2", 3)[0] == QValidator.State.Invalid
            _on_machine(loc, run)

    def test_the_tip_names_the_point_in_both_languages(self):
        from ogr_gui import i18n
        key = "The decimal mark is the point: write 1.2, not 1,2."
        before = i18n.current_language()
        try:
            i18n.set_language("es")
            assert "punto" in i18n.tr(key)
        finally:
            i18n.set_language(before)

    def test_prefix_suffix_and_special_text(self):
        box = self._box()
        box.setSuffix(" kPa")
        assert box.valueFromText("2.5 kPa") == 2.5
        box.setSpecialValueText("auto")
        assert box.valueFromText("auto") == box.minimum()

    def test_the_locale_of_the_application_is_left_alone(self):
        def run():
            self._box()
            assert QLocale().name() == "es_ES"
        _on_machine("es_ES", run)

    def test_the_precise_one_follows_the_same_rule(self):
        def run():
            from ogr_gui.widgets.number_box import PreciseNumberBox
            box = PreciseNumberBox()
            box.setRange(-1e12, 1e12)
            assert _type(box, "4.54e-5") == 4.54e-5
            assert box.validate("4,54", 4)[0] == QValidator.State.Invalid
            assert box.text() == "4.54e-05", box.text()
        _on_machine("es_ES", run)


class TestWhatIsShownIsWhatIsUsed:
    """v0.1.597 -- the review: the box let in what Qt refuses, and kept the
    last text it had accepted under the one it showed."""

    def _box(self, cls="NumberBox", lo=0.0, hi=100.0, decimals=3):
        import ogr_gui.widgets.number_box as M
        QApplication.instance() or QApplication([])
        box = getattr(M, cls)()
        if cls == "NumberBox":
            box.setDecimals(decimals)
        box.setRange(lo, hi)
        return box

    def _typed(self, box, text):
        """The text and the value after the keys, before leaving the box."""
        box.lineEdit().selectAll()
        QTest.keyClicks(box.lineEdit(), text)
        return box.lineEdit().text(), box.value()

    def test_a_number_out_of_the_range_does_not_go_in(self):
        assert self._typed(self._box(), "150") == ("15", 15.0)
        assert self._typed(self._box(lo=-90, hi=90), "-120") == ("-12", -12.0)
        # below the minimum it can still get there
        assert self._typed(self._box(lo=5), "20") == ("20", 20.0)

    def test_nor_a_decimal_it_does_not_show(self):
        assert self._typed(self._box(), "1.23456") == ("1.234", 1.234)
        assert self._typed(self._box(), "0.0004") == ("0.000", 0.0)

    def test_a_range_below_zero_can_be_typed(self):
        """v0.1.599 -- «-0» is on its way to -0.02. The sign was read from
        the value, and -0.0 >= 0: the 0 was refused and «-0.02» ended as
        -0.2."""
        box = self._box(lo=-0.5, hi=-0.01, decimals=2)
        assert self._typed(box, "-0.02") == ("-0.02", -0.02)
        box = self._box(lo=-0.5, hi=-0.01, decimals=2)
        assert self._typed(box, "-0.7")[1] >= -0.5

    def test_a_decimal_too_many_is_refused_in_a_large_number_too(self):
        """v0.1.599 -- the tolerance was relative to the number."""
        box = self._box(hi=1e12)
        text, value = self._typed(box, "123456789.0001")
        assert float(text) == value == 123456789.0

    def test_the_precise_box_takes_the_nearest_end(self):
        box = self._box("PreciseNumberBox", 0.0, 1.0)
        assert _type(box, "4.54e-5") == 4.54e-5
        box = self._box("PreciseNumberBox", 0.0, 90.0)
        assert _type(box, "150") == 90.0 and box.text() == "90"

    def test_enter_on_such_a_number_does_not_accept_the_dialog(self):
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QDialog, QDialogButtonBox, QVBoxLayout
        dlg = QDialog()
        box = self._box("PreciseNumberBox", 0.0, 90.0)
        lay = QVBoxLayout(dlg)
        lay.addWidget(box)
        bb = QDialogButtonBox(QDialogButtonBox.Ok)
        bb.accepted.connect(dlg.accept)
        lay.addWidget(bb)
        done = []
        dlg.accepted.connect(lambda: done.append(box.value()))
        dlg.show()
        self._typed(box, "150")
        QTest.keyClick(box, Qt.Key.Key_Return)
        assert not done and box.text() == "90"
        QTest.keyClick(box, Qt.Key.Key_Return)
        assert done == [90.0]
        dlg.close()

    def test_a_cell_can_be_emptied(self):
        from PySide6.QtWidgets import QTableWidget
        from ogr_gui.widgets.number_box import number_columns
        QApplication.instance() or QApplication([])
        t = QTableWidget(1, 1)
        number_columns(t, 0)
        ed = t.itemDelegateForColumn(0).createEditor(
            t, QStyleOptionViewItem(), t.model().index(0, 0))
        ed.setText("80")
        ed.clear()
        assert ed.hasAcceptableInput()


class TestTheScaleDialog:
    """The case of the record: Scale Boundary with Sx = «1.2»."""

    def test_it_scales_by_what_is_written(self):
        def run():
            from ogr_gui.dialogs.boundary_dialogs import ScaleDialog
            from PySide6.QtWidgets import QDoubleSpinBox
            dlg = ScaleDialog(None, pivot=(0.0, 0.0))
            boxes = [b for b in dlg.findChildren(QDoubleSpinBox)
                     if b.value() == 1.0]
            assert boxes
            for b in boxes:
                assert _type(b, "1.2") == pytest.approx(1.2)
        _on_machine("es_ES", run)


class TestEveryDialog:

    def test_no_dialog_builds_a_plain_double_spin_box(self):
        """One rule in one place: a new field cannot bring the locale of
        the machine back."""
        found = []
        for f in _GUI.rglob("*.py"):
            for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
                if (isinstance(n, ast.Call)
                        and getattr(n.func, "id",
                                    getattr(n.func, "attr", None))
                        == "QDoubleSpinBox"):
                    found.append("%s:%d" % (f.name, n.lineno))
        assert not found, found


class TestTheTablesOfNumbers:
    """Their cells are text read with ``float``: a row with a comma was
    skipped without a word, and the vertex was gone."""

    def test_the_editor_of_a_cell_refuses_the_comma(self):
        from PySide6.QtWidgets import QTableWidget, QTableWidgetItem
        from ogr_gui.widgets.number_box import number_columns
        QApplication.instance() or QApplication([])
        t = QTableWidget(1, 2)
        t.setItem(0, 0, QTableWidgetItem("0"))
        number_columns(t, 0)
        d = t.itemDelegateForColumn(0)
        ed = d.createEditor(t, QStyleOptionViewItem(), t.model().index(0, 0))
        assert isinstance(ed, QLineEdit)
        QTest.keyClicks(ed, "2,5")
        assert "," not in ed.text()
        ed.clear()
        QTest.keyClicks(ed, "-2.5e1")
        assert ed.text() == "-2.5e1" and ed.hasAcceptableInput()

    def test_the_vertex_table_has_it(self):
        from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
        from ogr_gui.dialogs.boundary_dialogs import EditCoordinatesDialog
        from ogr_gui.widgets.number_box import NumberCellDelegate
        QApplication.instance() or QApplication([])
        b = Boundary(polyline=Polyline([Vertex(0, 0), Vertex(1, 0)]),
                     btype=BoundaryType.MATERIAL)
        dlg = EditCoordinatesDialog(b)
        for col in (0, 1):
            assert isinstance(dlg.table.itemDelegateForColumn(col),
                              NumberCellDelegate)


class TestTheNumberPrompts:
    """v0.1.594 — ``QInputDialog.getDouble`` builds its own spin box, with
    the machine's locale: thirteen prompts of the two windows."""

    def test_the_prompt_is_built_with_the_point(self):
        from PySide6.QtWidgets import QDoubleSpinBox, QInputDialog
        from ogr_gui.widgets.number_box import ask_number
        raw = QInputDialog.__dict__.get("getDouble")
        seen = []

        def fake(*_a):
            box = QDoubleSpinBox()
            seen.append((box.valueFromText("1.2"),
                         box.validate("1,2", 3)[0]))
            return 1.2, True

        def run():
            QInputDialog.getDouble = staticmethod(fake)
            try:
                assert ask_number(None, "t", "l", 1.0, 0.0, 9.0, 3) \
                    == (1.2, True)
            finally:
                if raw is None:
                    del QInputDialog.getDouble
                else:
                    QInputDialog.getDouble = raw
            assert QLocale().name() == "es_ES"
        _on_machine("es_ES", run)
        assert seen == [(1.2, QValidator.State.Invalid)], seen

    def test_no_window_asks_past_it(self):
        found = [f.name for f in _GUI.rglob("*.py")
                 if ".getDouble(" in f.read_text(encoding="utf-8")]
        assert found == ["number_box.py"], found
