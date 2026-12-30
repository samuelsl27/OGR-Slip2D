# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
v0.1.637 (D561) — File > Print prints.

WHAT INVARIANT THIS PROTECTS.

*File > Print...*, Ctrl+P and its toolbar button opened a box that said
«Print planned for v0.2.0.», with Print Preview working beside it.

1. **It prints the page of Print Preview:** the same drawing, the right way
   up, on the printer Page Setup and the preview share, and the bar says
   where it went.
2. **Cancelled, it does nothing** and says nothing.
3. **What cannot be printed is said:** no printer installed, a printer that
   does not start the page (never «sent»), nothing drawn.
4. **No text announces a version to come.**

``QPrintDialog`` is replaced: its ``exec`` would block the suite (AGENTS.md).
"""
from __future__ import annotations

import contextlib
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).parent))

from test_figure_upright_v1603 import _assert_upright  # noqa: E402

_ROOT = Path(__file__).resolve().parent.parent


@contextlib.contextmanager
def _window(demo=True):
    from PySide6.QtWidgets import QApplication
    from ogr_gui.main_window import MainWindow
    QApplication.instance() or QApplication([])
    w = MainWindow()
    try:
        if demo:
            w.act_load_demo()
        yield w
    finally:
        w.project.is_dirty = False
        w.close()
        w.deleteLater()


@contextlib.contextmanager
def _dialog(accepts, asked, printers=("A printer",)):
    """The print dialog answers ``accepts``, and Windows has ``printers``."""
    from PySide6 import QtPrintSupport
    import ogr_gui.dialogs.print_dialog as pd
    import ogr_gui.printing as printing

    class Dialog:
        def __init__(self, printer, _parent=None):
            asked.append(printer)

        def exec(self):
            return accepts

    class Info:
        @staticmethod
        def availablePrinterNames():
            return list(printers)
    real = (QtPrintSupport.QPrintDialog, pd.QPrintDialog,
            printing.QPrinterInfo)
    QtPrintSupport.QPrintDialog = pd.QPrintDialog = Dialog
    printing.QPrinterInfo = Info
    try:
        yield
    finally:
        (QtPrintSupport.QPrintDialog, pd.QPrintDialog,
         printing.QPrinterInfo) = real


def _pdf(printer, path):
    from PySide6.QtPrintSupport import QPrinter
    printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
    printer.setOutputFileName(str(path))


def _page(path):
    from PySide6.QtCore import QSize
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtPdf import QPdfDocument
    doc = QPdfDocument()
    doc.load(str(path))
    try:
        assert doc.pageCount() == 1
        size = doc.pagePointSize(0)
        drawn = doc.render(0, QSize(int(size.width()), int(size.height())))
    finally:
        doc.close()
    page = QImage(drawn.size(), QImage.Format_RGB32)
    page.fill(0xFFFFFFFF)
    painter = QPainter(page)
    painter.drawImage(0, 0, drawn)
    painter.end()
    return page


class TestItPrints:

    def test_the_page_and_where_it_went(self):
        asked = []
        with tempfile.TemporaryDirectory() as tmp, _window() as w:
            path = Path(tmp) / "page.pdf"
            _pdf(w._printer_of_this_window(), path)
            with _dialog(1, asked):
                w._actions["print"].trigger()
            assert asked == [w._printer], "not the printer of Page Setup"
            _assert_upright(_page(path))
            assert str(path) in w.ogr_status.currentMessage()

    def test_cancelled(self):
        asked = []
        with tempfile.TemporaryDirectory() as tmp, _window() as w:
            path = Path(tmp) / "page.pdf"
            _pdf(w._printer_of_this_window(), path)
            w.ogr_status.showMessage("as it was")
            with _dialog(0, asked):
                w._actions["print"].trigger()
            assert len(asked) == 1 and not path.exists()
            assert w.ogr_status.currentMessage() == "as it was"


class TestWhatCannotBePrintedIsSaid:

    def test_a_printer_that_does_not_start(self):
        with tempfile.TemporaryDirectory() as tmp, _window() as w:
            _pdf(w._printer_of_this_window(), Path(tmp) / "no" / "page.pdf")
            with _dialog(1, []):
                w._actions["print"].trigger()
            assert "did not start" in w.ogr_status.currentMessage()

    def test_no_printer_installed(self):
        asked, real = [], sys.platform
        with _window() as w, _dialog(1, asked, printers=()):
            sys.platform = "win32"
            try:
                w._actions["print"].trigger()
            finally:
                sys.platform = real
            assert asked == []
            assert "Export Image" in w.ogr_status.currentMessage()

    def test_nothing_drawn(self):
        with _window(demo=False) as w:
            w.refresh_action_availability()
            for key in ("print", "print_preview"):
                assert not w._actions[key].isEnabled(), key
                assert "nothing to print" in w._actions[key].statusTip()
            w.act_load_demo()
            for key in ("print", "print_preview"):
                assert w._actions[key].isEnabled(), key


class TestTheOneOfInterpret:
    """The dialog of 0.1.624 says it too."""

    def _dialog_of(self, printer, paint):
        from ogr_gui.dialogs.print_dialog import PrintFigureDialog
        return PrintFigureDialog(printer, paint)

    def test_sent_or_not(self):
        from PySide6.QtWidgets import QApplication
        from ogr_gui.printing import Printed, new_printer
        QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            printer = new_printer()
            _pdf(printer, Path(tmp) / "a.pdf")
            for painted, said in ((Printed(100.0, True), True),
                                  (None, False)):
                dlg = self._dialog_of(printer, lambda p, o, r=painted: r)
                try:
                    with _dialog(1, []):
                        dlg._print()
                    assert ("a.pdf" in dlg.lbl_note.text()) is said
                finally:
                    dlg.deleteLater()


def test_no_text_announces_a_version():
    found = [str(p.relative_to(_ROOT))
             for p in (_ROOT / "ogr_gui").rglob("*.py")
             if "planned for v" in p.read_text(encoding="utf-8")]
    assert found == []
