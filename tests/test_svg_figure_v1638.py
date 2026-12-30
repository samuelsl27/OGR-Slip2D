# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
v0.1.638 (D562) — Picture Format > Vector (SVG) copies an SVG, and Export
Image writes one.

WHAT INVARIANT THIS PROTECTS.

The menu stored the choice, the bar promised vector data, and Copy Image
placed the same bitmap whatever was chosen, since 0.1.56; its test looked at
the attribute.

1. **Vector places an SVG and a bitmap** on the clipboard; Bitmap, only the
   bitmap, and it is still what a new window does.
2. **It is an SVG of lines:** the boundary is there as a trace with its
   colour and no image is embedded. A bitmap wrapped in an SVG would be read
   by every program, and would blur as the bitmap does.
3. **It is the same drawing:** read back, the crest is at the top; Copy is
   the view on the screen, Export the whole model.
"""
from __future__ import annotations

import contextlib
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).parent))

from test_figure_upright_v1603 import _answers, _assert_upright  # noqa: E402

_SVG = "image/svg+xml"


@contextlib.contextmanager
def _window():
    from PySide6.QtWidgets import QApplication
    from ogr_gui.main_window import MainWindow
    QApplication.instance() or QApplication([])
    w = MainWindow()
    try:
        w.act_load_demo()
        w.resize(1200, 800)
        w.show()
        QApplication.processEvents()
        w.canvas.zoom_all()
        yield w
    finally:
        QApplication.clipboard().clear()
        w.project.is_dirty = False
        w.close()
        w.deleteLater()


def _copied(w):
    """``(formats, svg)`` after Copy Image."""
    from PySide6.QtWidgets import QApplication
    w._actions["copy_img"].trigger()
    data = QApplication.clipboard().mimeData()
    return set(data.formats()), bytes(data.data(_SVG))


def _drawn(svg: bytes):
    """The SVG as an image, on white, a pixel for each unit of its box."""
    from PySide6.QtCore import QByteArray
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer
    reader = QSvgRenderer(QByteArray(svg))
    assert reader.isValid()
    image = QImage(reader.viewBox().size(), QImage.Format_RGB32)
    image.fill(0xFFFFFFFF)
    painter = QPainter(image)
    reader.render(painter)
    painter.end()
    return image


def _assert_in_lines(svg: bytes):
    from ogr_gui.canvas import DisplayOptions
    text = svg.decode("utf-8")
    assert "<image" not in text
    assert 'stroke="%s"' % DisplayOptions().color_external in text
    assert "<path" in text


class TestCopyImage:

    def test_vector_places_an_svg_and_a_bitmap(self):
        from PySide6.QtWidgets import QApplication
        with _window() as w:
            w._actions["pic_vector"].trigger()
            formats, svg = _copied(w)
            assert _SVG in formats
            assert QApplication.clipboard().mimeData().hasImage()
            _assert_in_lines(svg)
            image = _drawn(svg)
            _assert_upright(image)
            assert image.size() == w.canvas.viewport().size()
            assert "SVG" in w.ogr_status.currentMessage()

    def test_it_is_the_view_with_its_zoom_and_its_ruler(self):
        with _window() as w:
            w._pic_vector()
            whole = _copied(w)[1]
            w.canvas.scale(3.0, 3.0)
            assert _drawn(_copied(w)[1]) != _drawn(whole)
            w.canvas.set_ruler_visible(False)
            assert _copied(w)[1].count(b"<text") < whole.count(b"<text")

    def test_bitmap_is_what_it_was(self):
        with _window() as w:
            formats, svg = _copied(w)
            assert _SVG not in formats and svg == b""
            w._pic_vector()
            assert _SVG in _copied(w)[0]
            w._pic_bitmap()
            assert _copied(w)[0] == formats


class TestExportImage:

    def _export(self, w, name, chosen=""):
        from PySide6.QtWidgets import QFileDialog
        folder = Path(tempfile.mkdtemp(prefix="ogr_test_d562_"))
        with _answers(str(folder / name)):
            QFileDialog.getSaveFileName = staticmethod(
                lambda *a, **k: (str(folder / name), chosen))
            w._export_image()
        return sorted(folder.iterdir())

    def test_an_svg_of_the_whole_model(self):
        with _window() as w:
            w.canvas.scale(4.0, 4.0)        # the zoom is not the figure's
            (path,) = self._export(w, "a.svg")
            svg = path.read_bytes()
            _assert_in_lines(svg)
            _assert_upright(_drawn(svg))
            assert str(path) in w.ogr_status.currentMessage()

    def test_the_type_chosen_gives_the_name_its_end(self):
        with _window() as w:
            assert [p.name for p in self._export(w, "a", "SVG (*.svg)")] \
                == ["a.svg"]
            assert [p.name for p in self._export(w, "a", "PNG (*.png)")] \
                == ["a.png"]

    def test_nothing_drawn_writes_nothing(self):
        from ogr_gui.canvas import CanvasView
        from ogr_gui.canvas.figure import figure_svg
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])
        assert figure_svg(CanvasView()) is None
