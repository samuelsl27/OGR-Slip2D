# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""What leaves the canvas as a picture is the right way up (v0.1.603, D512
and D513).

Invariants:

* Export Image and the printed page have the crest above the toe, as the
  screen; they rendered the scene without the flip of the view;
* the printed page is not blank, and a failure drawing it is said: it asked
  the printer for a name PySide6 does not have, inside a signal, where the
  exception is lost;
* the figure is of the model: the texts and marks of fixed size take the
  pixels they need, not as many metres, and none is cut;
* making the figure leaves the canvas as it was: PySide6 6.12 takes an item
  out of its scene when it is asked for a parent it does not have, and the
  first version of the figure emptied the canvas that way;
* Copy Image and the export of Interpret, which capture the view, were
  upright already and stay so.

The slope of the demo tells up from down by itself: its ground is 50 m wide
at the base and 25 m at the crest.
"""
from __future__ import annotations

import os
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).parent))

from PySide6.QtCore import QSize  # noqa: E402
from PySide6.QtGui import QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

_WINDOW: list = []


def _window():
    """One main window on the demo for the whole file."""
    if not _WINDOW:
        QApplication.instance() or QApplication([])
        from ogr_gui.main_window import MainWindow
        w = MainWindow()
        w.act_load_demo()
        w.resize(1200, 800)
        w.show()
        QApplication.processEvents()
        w.canvas.zoom_all()
        _WINDOW.append(w)
    w = _WINDOW[0]
    w.project.is_dirty = False
    return w


def _soil_rows(image: QImage) -> list:
    """``(y, how many pixels of soil)`` of the rows that have any: the fill
    of the region is the one pale brown of the drawing."""
    rows = []
    for y in range(0, image.height(), 3):
        n = 0
        for x in range(0, image.width(), 3):
            c = image.pixelColor(x, y)
            n += (c.red() - c.blue() > 35 and c.red() > 200
                  and c.green() > 170)
        if n > 5:
            rows.append((y, n))
    return rows


def _assert_upright(image: QImage) -> None:
    rows = _soil_rows(image)
    assert len(rows) > 20, len(rows)
    top, bottom = rows[len(rows) // 8][1], rows[-len(rows) // 8][1]
    assert bottom > 1.6 * top, (top, bottom)


@contextmanager
def _answers(path, width=1000):
    from PySide6.QtWidgets import QFileDialog, QInputDialog

    from _last_folder import last_folder_kept
    raw = (QFileDialog.__dict__.get("getSaveFileName"),
           QInputDialog.__dict__.get("getInt"))
    QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (path, ""))
    QInputDialog.getInt = staticmethod(lambda *a, **k: (width, True))
    try:
        with last_folder_kept():
            yield
    finally:
        for cls, name, old in ((QFileDialog, "getSaveFileName", raw[0]),
                               (QInputDialog, "getInt", raw[1])):
            if old is None:
                delattr(cls, name)
            else:
                setattr(cls, name, old)


def _pdf_page(w) -> QImage:
    """The page ``_render_to_printer`` leaves, on white."""
    from PySide6.QtPdf import QPdfDocument
    from PySide6.QtPrintSupport import QPrinter
    path = os.path.join(tempfile.mkdtemp(prefix="ogr_test_d513_"), "p.pdf")
    printer = QPrinter(QPrinter.PrinterMode.HighResolution)
    printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
    printer.setOutputFileName(path)
    w._render_to_printer(printer)
    doc = QPdfDocument()
    doc.load(path)
    size = doc.pagePointSize(0)
    drawn = doc.render(0, QSize(int(size.width()), int(size.height())))
    page = QImage(drawn.size(), QImage.Format_RGB32)
    page.fill(0xFFFFFFFF)
    painter = QPainter(page)
    painter.drawImage(0, 0, drawn)
    painter.end()
    doc.close()
    return page


class TestTheFigureIsUpright:

    def test_export_image(self):
        w = _window()
        path = os.path.join(tempfile.mkdtemp(prefix="ogr_test_d512_"),
                            "a.png")
        with _answers(path, 1000):
            w._export_image()
        image = QImage(path)
        assert image.width() == 1000, image.width()
        _assert_upright(image)

    def test_the_printed_page(self):
        _assert_upright(_pdf_page(_window()))

    def test_copy_image_and_interpret(self):
        from ogr_gui.interpret_window import InterpretWindow
        w = _window()
        clipboard = QApplication.clipboard()
        w.act_copy_image()
        _assert_upright(clipboard.pixmap().toImage())
        clipboard.clear()
        win = InterpretWindow(w.project, {}, w)
        try:
            win.resize(1200, 800)
            win.show()
            QApplication.processEvents()
            win.canvas.zoom_all()
            path = os.path.join(tempfile.mkdtemp(prefix="ogr_test_d512_"),
                                "b.png")
            with _answers(path):
                win._export_image()
            _assert_upright(QImage(path))
        finally:
            win.close()


class TestAFailureIsSaid:

    def test_a_page_that_cannot_be_drawn(self):
        w = _window()

        def fail(_printer):
            raise RuntimeError("no page")
        w._paint_page = fail
        try:
            w._render_to_printer(object())
        finally:
            del w._paint_page
        assert "no page" in w.ogr_status.currentMessage()


class TestTheFigureIsOfTheModel:

    def _view(self, annotate=False):
        from ogr_core.annotations import Annotation, AnnotationKind
        from ogr_core.project.demo import build_demo_project
        from ogr_gui.canvas.canvas_view import CanvasView
        QApplication.instance() or QApplication([])
        p = build_demo_project()
        if annotate:
            p.annotations.add(Annotation(
                kind=AnnotationKind.TEXT, points=[(49.0, 12.0)],
                text="A long text that starts at the right end"))
        view = CanvasView()
        view.set_project(p)
        return view

    def test_the_letter_of_the_water_table_adds_no_metres(self):
        """The demo ends 25 m under its crest and nothing is drawn below its
        base: the soil reaches the bottom margin. With the letter's 30 pixels
        read as metres, a seventh of the figure was empty under it."""
        from ogr_gui.canvas.figure import figure_image
        image = figure_image(self._view(), 1000)
        last = _soil_rows(image)[-1][0]
        assert image.height() - last < 25, (image.height(), last)

    def test_a_text_past_the_model_is_not_cut(self):
        from ogr_gui.canvas.figure import figure_image
        image = figure_image(self._view(annotate=True), 1000)
        assert image.width() == 1000
        # nothing touches the right border, and the text is there
        dark = [x for x in range(image.width()) for y in range(image.height())
                if image.pixelColor(x, y).lightness() < 110]
        assert 700 < max(dark) < image.width() - 3, max(dark)

    def test_a_figure_that_must_fit_a_page_fits_it(self):
        from ogr_gui.canvas.figure import figure_image
        for width, height in ((2000, 300), (300, 2000), (900, 900)):
            image = figure_image(self._view(), width, height, ratio=2.0)
            assert image.width() <= width and image.height() <= height
            assert (image.width() > 0.98 * width
                    or image.height() > 0.98 * height), image.size()

    def test_the_canvas_keeps_everything_it_shows(self):
        from ogr_gui.canvas.figure import figure_image
        view = self._view(annotate=True)
        before = len(view.scene().items())
        first = figure_image(view, 700)
        assert len(view.scene().items()) == before > 10
        assert figure_image(view, 700) == first

    def test_an_empty_canvas_has_no_figure(self):
        from ogr_gui.canvas.canvas_view import CanvasView
        from ogr_gui.canvas.figure import figure_image
        QApplication.instance() or QApplication([])
        assert figure_image(CanvasView(), 500) is None
