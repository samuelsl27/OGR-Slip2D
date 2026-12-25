# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
The number box of every dialog (v0.1.592, D511), and the cell editor of the
tables whose numbers are typed as text.

A ``QDoubleSpinBox`` follows the locale of the MACHINE, not the language of
the program: configured for Spain it took the point for a thousands
separator, and a scale factor typed «1.2» scaled the slope by 12 with no
warning; with an English locale «1,2» did the same.

The rule is the one the owner set for the suite on 2026-11-28 (spec 005 of
OGR-GUI, whose ``NumberBox`` this is a twin of while this program does not
depend on ``ogr_ui``): the decimal mark is always the point, shown and typed,
on any machine and in any language, and a comma does not go in.

What this one adds (the owner's decision of 2026-12-23): it SAYS so. A comma
that is swallowed leaves «12» of a typed «1,2», the very number of D511, so a
refused comma shows a tip on the box naming the decimal mark.

Author: Samuel Sáez López (UPCT)
"""
from __future__ import annotations

import re
import weakref

from PySide6.QtCore import QEvent, QLocale, QObject, QPoint, Qt, Signal
from PySide6.QtGui import QValidator
from PySide6.QtWidgets import (
    QApplication,
    QDoubleSpinBox,
    QInputDialog,
    QLineEdit,
    QStyledItemDelegate,
    QTableWidgetItem,
    QToolTip,
)

from ogr_gui.i18n import tr

#: What a box takes while it is being written: a sign, figures, one point
#: and an exponent, each perhaps not finished yet.
_WRITING = re.compile(r"[-+]?\d*(?:\.\d*)?(?:[eE][-+]?\d*)?")
#: A finished number. No comma, no thousands separator, no nan or inf.
_NUMBER = re.compile(r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?")


def exact_text(value: float) -> str:
    """The shortest text that reads back as exactly ``value``.

    ``repr`` of a float is that text by definition; the trailing ``.0`` of a
    whole number is dropped because it adds nothing a reader needs.
    """
    text = repr(float(value))
    return text[:-2] if text.endswith(".0") else text


def read_number(text: str) -> float:
    """The number ``text`` writes with a decimal point, or ``ValueError``."""
    body = str(text).strip()
    if not _NUMBER.fullmatch(body):
        raise ValueError(f"not a number written with a decimal point: {text!r}")
    return float(body)


def _c_locale() -> QLocale:
    loc = QLocale.c()
    loc.setNumberOptions(QLocale.NumberOption.OmitGroupSeparator
                         | QLocale.NumberOption.RejectGroupSeparator)
    return loc


def say_decimal_point(widget) -> None:
    """The tip of a refused comma, just under ``widget``."""
    if widget.isVisible():
        QToolTip.showText(
            widget.mapToGlobal(QPoint(0, widget.height())),
            tr("The decimal mark is the point: write 1.2, not 1,2."), widget)


def say_range(box) -> None:
    """The tip of a figure refused because the number would leave the range
    of ``box`` (v0.1.597)."""
    if box.isVisible():
        QToolTip.showText(
            box.mapToGlobal(QPoint(0, box.height())),
            tr("The value goes from {0} to {1}.").format(
                exact_text(box.minimum()), exact_text(box.maximum())), box)


class NumberBox(QDoubleSpinBox):
    """A ``QDoubleSpinBox`` that shows and takes a decimal point, and only a
    point, and says so when a comma is typed or pasted.

    v0.1.597 — what is shown is what is used. Qt refuses the figure that
    takes a number out of the range or past the decimals; without that, a
    box up to 100 showed «150» and held 15, the last text it had accepted,
    and one of three decimals held a 0.0004 it showed as «0.000».
    """

    #: a comma was refused (typed or pasted)
    comma_refused = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        # its own locale, never the application's default one
        self.setLocale(_c_locale())
        self.setGroupSeparatorShown(False)
        self.comma_refused.connect(lambda: say_decimal_point(self))

    def _bare(self, text: str) -> str:
        """``text`` without prefix, suffix and surrounding spaces."""
        prefix, suffix = self.prefix(), self.suffix()
        if prefix and text.startswith(prefix):
            text = text[len(prefix):]
        if suffix and text.endswith(suffix):
            text = text[:-len(suffix)]
        return text.strip()

    def _is_special(self, text: str) -> bool:
        special = self.specialValueText()
        return bool(special) and text == special

    def valueFromText(self, text: str) -> float:           # noqa: N802
        if self._is_special(text):
            return self.minimum()
        try:
            return read_number(self._bare(text))
        except ValueError:
            return self.value()

    def validate(self, text: str, pos: int):
        if self._is_special(text):
            return QValidator.State.Acceptable, text, pos
        body = self._bare(text)
        if not _WRITING.fullmatch(body):
            if "," in body:
                self.comma_refused.emit()
            return QValidator.State.Invalid, text, pos
        try:
            value = read_number(body)
        except ValueError:
            # "", "-", "1e", "1e-" ... are on the way to a number.
            return QValidator.State.Intermediate, text, pos
        if self.minimum() <= value <= self.maximum():
            return ((QValidator.State.Acceptable
                     if self._holds_the_decimals(value)
                     else QValidator.State.Invalid), text, pos)
        if self._past_the_end(value, body):
            say_range(self)
            return QValidator.State.Invalid, text, pos
        return QValidator.State.Intermediate, text, pos

    def _past_the_end(self, value: float, body: str) -> bool:
        """Whether no more figures can bring ``value`` into the range: they
        only take it further from zero (Qt's own rule). The sign is the one
        written: «-0» is on its way to -0.02 (v0.1.599)."""
        return (value < self.minimum() if body.startswith("-")
                else value > self.maximum())

    def _holds_the_decimals(self, value: float) -> bool:
        # Exact: ``round`` gives the float that the shown text reads as. A
        # tolerance relative to the value let decimals through in a large
        # number (v0.1.599)
        return round(value, self.decimals()) == value

    def fixup(self, text: str) -> str:
        # Qt's own takes group separators out; there are none to take
        return text

    def keyPressEvent(self, event) -> None:                # noqa: N802
        # Enter on a number that is not finished, or out of the range, puts
        # it right and stays: the dialog was accepted with a number the user
        # had not seen
        if (event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
                and not self.lineEdit().hasAcceptableInput()):
            self.interpretText()
            self.selectAll()
            event.accept()
            return
        super().keyPressEvent(event)


class PreciseNumberBox(NumberBox):
    """A number box that keeps the number it is given, to the last bit.

    v0.1.192 (D181) — the strength-parameter editors were plain spin boxes
    with four decimals, and ``QDoubleSpinBox.setValue`` ROUNDS to its
    decimals. The dialog rebuilds the strength from its editors whenever a
    material is stored, so opening it and pressing OK without touching
    anything rewrote every parameter at four decimals: the Hoek-Brown ``s``
    of a GSI-10 rock mass, 4.54e-5, came back 0.0 — and with it the tensile
    strength s*sigci/mb that v0.1.191 grants rock (5.65 kPa -> 0). Every
    GSI up to 13 was lost entirely, and GSI 20 lost 29 % of its ``s``.

    The fix is not "more decimals": any fixed count loses the small values
    of some parameter. The box stores at Qt's maximum precision, so
    ``setValue`` no longer rounds anything a double can hold, and shows the
    shortest text that reads back exactly (``exact_text``) — so even a box
    that re-reads its own text on losing focus gets the same number back.
    Typed input accepts scientific notation (``4.54e-5``), which a
    fixed-decimal box cannot show at all.

    v0.1.592 — moved here from the material dialog, on top of
    :class:`NumberBox`.

    v0.1.597 — a number out of the range can still be on the way to one
    inside it (the «4.54» of 4.54e-5, with a maximum of 1), so it goes in;
    left like that, it becomes the nearest end of the range, and not the
    last text that was inside it («15» of a typed «150»).
    """

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        # Qt caps decimals at DBL_MAX_10_EXP + DBL_DIG = 323, which is
        # enough for its internal round() to return every double as is.
        self.setDecimals(323)

    def textFromValue(self, value: float) -> str:          # noqa: N802
        return exact_text(value)

    def _past_the_end(self, value: float, body: str) -> bool:
        return False

    def _holds_the_decimals(self, value: float) -> bool:
        return True

    def fixup(self, text: str) -> str:
        try:
            value = read_number(self._bare(text))
        except ValueError:
            return text
        inside = min(max(value, self.minimum()), self.maximum())
        if inside == value:
            return text
        say_range(self)
        return self.prefix() + exact_text(inside) + self.suffix()


class _CommaWatch(QObject):
    """Says a comma pressed in a Qt number box this module did not build."""

    def eventFilter(self, obj, event) -> bool:             # noqa: N802
        if (event.type() == QEvent.Type.KeyPress and event.text() == ","
                and isinstance(obj, QLineEdit)
                and isinstance(obj.parent(), QDoubleSpinBox)):
            say_decimal_point(obj.parent())
        return False


def ask_number(parent, title, label, *args):
    """``QInputDialog.getDouble`` with the rule of :class:`NumberBox`
    (v0.1.594): the box inside it is Qt's own, takes the default locale as
    it is built, and read «1.2» as 12 like the others. The locale is put
    back when the prompt closes."""
    app, watch, before = QApplication.instance(), _CommaWatch(), QLocale()
    QLocale.setDefault(_c_locale())
    if app is not None:
        app.installEventFilter(watch)
    try:
        return QInputDialog.getDouble(parent, title, label, *args)
    finally:
        if app is not None:
            app.removeEventFilter(watch)
        QLocale.setDefault(before)


def keep_value(box, stored, shown=None) -> None:
    """Load ``stored`` into a spin box (of numbers or of integers) so that
    :func:`kept_value` can give it back exactly (v0.1.593, D507).

    A box rounds to its decimals and clips to its range, and a dialog writes
    every box on OK: opening the project settings and accepting them rewrote
    a tolerance of 1e-9 as 1e-8. The range is widened to take the value in,
    so what the file says is what is shown (to the decimals of the box), and
    never a clipped number nobody wrote. ``shown`` is for a box that shows
    something else than what is stored (a magnitude).
    """
    v = stored if shown is None else shown
    if v < box.minimum():
        box.setMinimum(v)
    if v > box.maximum():
        box.setMaximum(v)
    box.setValue(v)
    box._kept_value = (box.value(), stored)
    # v0.1.597 -- a number the user writes is the user's, also when it is the
    # one shown: 9.807 typed over a stored 9.80665 was taken for untouched
    if not getattr(box, "_kept_watched", False):
        box._kept_watched = True
        ref = weakref.ref(box)

        def written(_text) -> None:
            it = ref()
            if it is not None:
                it._kept_value = (None, None)
        box.lineEdit().textEdited.connect(written)


def kept_value(box):
    """What the box holds, or the value :func:`keep_value` loaded while the
    box still shows it."""
    as_shown, stored = getattr(box, "_kept_value", (None, None))
    now = box.value()
    return stored if as_shown is not None and now == as_shown else now


#: What :func:`number_cell` keeps in a cell: the number, and the text it was
#: shown with.
_EXACT = Qt.ItemDataRole.UserRole
_SHOWN = Qt.ItemDataRole.UserRole + 1


def number_cell(value, text: str) -> QTableWidgetItem:
    """A cell that shows ``text`` and holds ``value``, whole (v0.1.617,
    D559): :func:`keep_value` for the tables.

    The tables show a number with four decimals or six figures and were read
    back from that text, so accepting one with nothing touched rewrote every
    row: 1/3 as 0.333333, and an elevation of 4171234.5 as 4171230.
    """
    item = QTableWidgetItem(text)
    item.setData(_SHOWN, text)
    item.setData(_EXACT, float(value))
    return item


def _held(data):
    """The number a cell holds, given its ``data``: None when it was not
    made by :func:`number_cell`, or its text is another one since."""
    exact = data(_EXACT)
    if exact is None or data(Qt.ItemDataRole.EditRole) != data(_SHOWN):
        return None
    return exact


def cell_number(item) -> float:
    """The number of a cell: the one :func:`number_cell` put in it while
    nobody writes there, else the one its text says. ``ValueError`` with no
    cell, an empty one, or a text that is not a number."""
    if item is None:
        raise ValueError("no cell")
    exact = _held(item.data)
    return (read_number(item.text().replace(",", "."))
            if exact is None else exact)


class _CellValidator(QValidator):
    """The rule of :class:`NumberBox` for the text editor of a cell.

    An empty cell is a finished one (v0.1.597): Qt does not commit an editor
    whose text is not acceptable, so a cell could not be emptied any more,
    and in the table of Sarma's faces empty is «no datum».
    """

    def __init__(self, edit: QLineEdit) -> None:
        super().__init__(edit)
        self._edit = edit

    def validate(self, text: str, pos: int):
        body = text.strip()
        if not _WRITING.fullmatch(body):
            if "," in body:
                say_decimal_point(self._edit)
            return QValidator.State.Invalid, text, pos
        return ((QValidator.State.Acceptable
                 if not body or _NUMBER.fullmatch(body)
                 else QValidator.State.Intermediate), text, pos)


class NumberCellDelegate(QStyledItemDelegate):
    """Cell editor for a column of numbers kept as text.

    The tables of coordinates read each row with ``float`` and skip the ones
    that do not read: a vertex typed «2,5» VANISHED from the boundary on
    accepting, with no word. With this delegate the comma does not go in.

    v0.1.617 (D559) -- a cell of :func:`number_cell` is written with its
    whole number in the editor, so that changing one figure does not lose
    the ones the table does not show; and what the user writes is the
    user's, also when it is the text that was shown (as in
    :func:`keep_value`). Opened and left, a cell is not touched.
    """

    def createEditor(self, parent, option, index):         # noqa: N802
        edit = QLineEdit(parent)
        edit.setValidator(_CellValidator(edit))
        return edit

    def setEditorData(self, editor, index) -> None:       # noqa: N802
        exact = _held(index.data)
        text = (exact_text(exact) if exact is not None
                else str(index.data(Qt.ItemDataRole.EditRole) or ""))
        editor.setText(text)
        editor._given = text

    def setModelData(self, editor, model, index) -> None:  # noqa: N802
        text = editor.text()
        if (not editor.isModified()
                and text == getattr(editor, "_given", None)):
            return
        # the text first: each change reloads the open editor
        model.setData(index, text, Qt.ItemDataRole.EditRole)
        model.setData(index, None, _EXACT)


def number_columns(table, *columns: int) -> None:
    """Give ``columns`` of ``table`` the number editor (the table owns it)."""
    delegate = NumberCellDelegate(table)
    for col in columns:
        table.setItemDelegateForColumn(col, delegate)


__all__ = ["NumberBox", "PreciseNumberBox", "NumberCellDelegate", "ask_number",
           "cell_number", "exact_text", "keep_value", "kept_value", "number_cell",
           "number_columns", "read_number",
           "say_decimal_point", "say_range"]
