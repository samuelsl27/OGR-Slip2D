# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
Printing an Interpret figure with its scale and its title block (spec 012,
RF-6).

INVARIANT.

* The scale said is the scale printed: measured on the page of the PDF, a
  line of 50 m at 1:500 is 100 mm, whatever the area chosen.
* Without one asked for, it is the largest ROUND scale at which everything
  fits; one that does not fit is kept, and said.
* The title block carries the project's data and the run's; a field without
  a value is not printed, label included, and no name takes its place.
* Results of an earlier model say so on the page.
* The preview's every choice moves the page (rule 7).
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from PySide6.QtCore import QBuffer, QIODevice, QSize  # noqa: E402
from PySide6.QtGui import QImage, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import numpy as np  # noqa: E402

_DPI = 200


def _windows(lang="en", prepare=None):
    """``prepare(project)`` runs before the results."""
    from test_interpret_annotations_v1624 import _Windows
    return _Windows(lang, prepare)


def _pdf(i, options):
    """``(what paint_sheet said, the page at _DPI, its text)``."""
    from ogr_gui.printing import new_printer
    from PySide6.QtPdf import QPdfDocument
    from PySide6.QtPrintSupport import QPrinter
    with tempfile.TemporaryDirectory(prefix="ogr_test_rf6_") as folder:
        path = os.path.join(folder, "p.pdf")
        printer = new_printer(landscape=True)
        printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
        printer.setOutputFileName(path)
        printed = i._paint_sheet(printer, options)
        # read into memory: the document keeps the file open
        data = QBuffer()
        data.setData(Path(path).read_bytes())
        data.open(QIODevice.OpenModeFlag.ReadOnly)
        doc = QPdfDocument()
        doc.load(data)
        size = doc.pagePointSize(0)
        drawn = doc.render(0, QSize(round(size.width() * _DPI / 72.0),
                                    round(size.height() * _DPI / 72.0)))
        text = doc.getAllText(0).text()
        doc.close()
    page = QImage(drawn.size(), QImage.Format_RGB32)
    page.fill(0xFFFFFFFF)
    painter = QPainter(page)
    painter.drawImage(0, 0, drawn)
    painter.end()
    # in capitals: the only ones the font of the offscreen platform has
    return printed, page, " ".join(text.split()).upper()


def _mark(project, colour="#ff00ff"):
    """A line of 50 m of a colour nothing else has."""
    from ogr_core.annotations import Annotation, AnnotationKind
    a = Annotation(kind=AnnotationKind.LINE, points=[(0.0, 5.0), (50.0, 5.0)])
    a.style.colour = colour
    project.annotations.add(a)


def _millimetres(page) -> float:
    """The length on the paper of that line, on the row that has most of it.

    By its hue and not by its purest colour: where it falls between two rows
    of dots it is drawn paler over both, and where it falls depends on how
    many rows the title block has.
    """
    rgb = np.frombuffer(page.constBits(), np.uint8).reshape(
        page.height(), page.bytesPerLine() // 4, 4).astype(int)
    blue, green, red = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    line = (red > green + 40) & (blue > green + 20)
    row = line[int(line.sum(1).argmax())]
    assert row.sum() > 100, "the line is not on the page"
    xs = np.nonzero(row)[0]
    return (xs.max() - xs.min() + 1) * 25.4 / _DPI


class TestTheScale:
    def test_measured_on_the_paper(self):
        for prepare in (_filled, _bare):
            self._measured(prepare)

    def _measured(self, prepare):
        from ogr_gui.printing import VIEW, PrintOptions
        with _windows(prepare=prepare) as t:
            _mark(t.project)
            t.interpret.canvas.redraw_annotations()
            for area in (None, VIEW):
                options = PrintOptions(denominator=500.0,
                                       **({"area": area} if area else {}))
                printed, page, text = _pdf(t.interpret, options)
                assert printed.denominator == 500.0
                assert abs(_millimetres(page) - 100.0) < 0.6
                assert "1:500" in text

    def test_the_round_one_that_fits(self):
        from ogr_gui.printing import PrintOptions
        with _windows() as t:
            printed, _page, text = _pdf(t.interpret, PrintOptions())
            assert printed.fits
            n = printed.denominator
            assert "1:%g" % n in text
            # it is the largest: the round scale before it does not fit
            smaller = {100: 50, 200: 100, 250: 200, 500: 250, 1000: 500}[n]
            tight, _p, _t = _pdf(t.interpret,
                                 PrintOptions(denominator=float(smaller)))
            assert not tight.fits and tight.denominator == smaller

    def test_round_denominators(self):
        from ogr_gui.printing import round_denominator
        for least, n in ((237.0, 250.0), (250.0, 250.0), (250.0000000001, 250),
                         (251.0, 500.0), (1.0, 1.0), (99.0, 100.0),
                         (1001.0, 2000.0), (0.3, 0.5)):
            assert abs(round_denominator(least) - n) < 1e-9 * n, least


def _filled(p):
    s = p.settings.summary
    s.title, s.analysis = "Dam toe", "Long term"
    s.author, s.company = "A. Author", "The Company"


def _bare(p):
    s = p.settings.summary
    s.author = s.company = s.analysis = ""


class TestTheTitleBlock:
    def test_each_field_with_its_value(self):
        from ogr_gui import __version__
        from ogr_gui.printing import PrintOptions
        with _windows(prepare=_filled) as t:
            t.project.file_path = Path("C:/x/dam.ogr")
            _printed, _page, text = _pdf(
                t.interpret, PrintOptions(figure_number="F-7"))
            crit = t.interpret.search_result.critical.fos
            for value in ("Dam toe", "Long term", "A. Author", "The Company",
                          "F-7", "Bishop", "%.3f" % crit, "Grid Search",
                          "dam.ogr", "OGR Slip2D v" + __version__):
                assert value.upper() in text, (value, text)
            assert "NOTICE" not in text

    def test_an_empty_field_is_not_printed(self):
        from ogr_gui.printing import PrintOptions
        with _windows(prepare=_bare) as t:
            t.project.file_path = None
            labels = [label for row in t.interpret.title_block("", "1:500")
                      for label, _value, _share in row]
            assert labels == ["Project", "Method", "Critical result",
                              "Search", "Scale", "Printed", "Program"], (
                                  labels)
            _printed, _page, text = _pdf(t.interpret, PrintOptions())
            for label in ("Author", "Company", "Analysis", "Figure No.",
                          "File", "—"):
                assert label.upper() not in text, (label, text)

    def test_the_programs_title_is_not_the_projects(self):
        from ogr_core.project.settings import DEFAULT_SUMMARY_TITLE
        with _windows() as t:
            t.project.settings.summary.title = DEFAULT_SUMMARY_TITLE
            t.project.name = "My slope"
            assert t.interpret.title_block()[0][0][1] == "My slope"

    def test_results_of_an_earlier_model_say_so(self):
        with _windows() as t:
            def notice():
                return [v for row in t.interpret.title_block()
                        for label, v, _s in row if label == "Notice"]
            # D564: filling the block in is not another model
            _filled(t.project)
            assert notice() == []
            t.project.materials[0].unit_weight += 1.0
            assert notice() and "earlier" in notice()[0]

    def test_a_value_too_long_is_set_smaller_and_then_cut(self):
        from ogr_gui.printing import _fitted, new_printer
        from PySide6.QtGui import QFont, QFontMetricsF
        QApplication.instance() or QApplication([])
        printer, font = new_printer(), QFont()
        font.setPointSizeF(8.5)
        whole = QFontMetricsF(font, printer).horizontalAdvance("a" * 40)
        assert _fitted(font, "a" * 40, whole, printer) == (font, "a" * 40)
        small, text = _fitted(font, "a" * 40, whole * 0.85, printer)
        assert text == "a" * 40 and small.pointSizeF() < 8.5
        _small, text = _fitted(font, "a" * 40, whole * 0.3, printer)
        assert text.endswith("…") and len(text) < 40


class TestThePreview:
    def test_every_choice_moves_the_page(self):
        with _windows() as t:
            i, asked = t.interpret, []
            i._print_preview()
            d = i._print_dialog
            real = d._paint
            d._paint = lambda pr, o: asked.append(o) or real(pr, o)

            def last():
                QApplication.processEvents()
                return asked[-1]
            d.refresh()
            assert last().denominator is None
            assert not d.spn_scale.isEnabled()
            # the round scale found is shown, and is where the chosen starts
            found = d.spn_scale.value()
            assert found >= 100.0 and d.lbl_note.text() == ""
            d.cbo_scale.setCurrentIndex(1)
            assert last().denominator == found and d.spn_scale.isEnabled()
            d.spn_scale.setValue(20.0)
            assert last().denominator == 20.0
            assert "does not fit" in d.lbl_note.text()
            d.cbo_area.setCurrentIndex(1)
            assert last().area == "view"
            d.txt_figure.setText("12")
            d.txt_figure.editingFinished.emit()
            assert last().figure_number == "12"
            d.chk_block.setChecked(False)
            assert last().title_block is False
            assert not d.txt_figure.isEnabled()
            # it is kept: asked again, the same with what was chosen
            i._print_preview()
            assert i._print_dialog is d and d.spn_scale.value() == 20.0

    def test_no_title_block_no_text_of_it(self):
        from ogr_gui.printing import PrintOptions
        with _windows() as t:
            with_it = _pdf(t.interpret, PrintOptions())[2]
            without = _pdf(t.interpret, PrintOptions(title_block=False))[2]
            assert "OGR SLIP2D V" in with_it
            assert "OGR SLIP2D V" not in without

    def test_a_page_that_cannot_be_drawn_says_why(self):
        from ogr_gui.dialogs.print_dialog import PrintFigureDialog
        from ogr_gui.printing import new_printer
        QApplication.instance() or QApplication([])

        def fail(_printer, _options):
            raise RuntimeError("no page")
        printer = new_printer()
        d = PrintFigureDialog(printer, fail)
        try:
            d._paint_page(printer)
            assert "no page" in d.lbl_note.text()
        finally:
            d.close()
            d.deleteLater()

    def test_in_spanish(self):
        with _windows("es") as t:
            labels = [label for row in t.interpret.title_block("3", "1:500")
                      for label, _v, _s in row]
            assert "Proyecto" in labels and "Escala" in labels
            assert "Figura n.º" in labels
