# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.547 — the program has its icon, in every size it was drawn at.

The invariant
-------------
Until 0.1.546 OGR Slip2D set no application icon: the window, its dialogs
and the taskbar showed Qt's or Python's. The suite's icon set (the same the
website and OGR Data use) now travels inside ``ogr_gui/resources/app/``:
one PNG per drawn size, the Windows ``.ico`` and the SVG master.

The small sizes are pixel-fitted masters, not reductions, so what matters
is that each file is the size its name says (a 256 px drawing saved as
``-16.png`` would be shrunk by Qt into a blur, silently) and that the icon
is built from all of them. The external reference is the file itself:
its pixel size, read back from disk.

Checked here:

* every PNG of ``SIZES`` exists and is exactly ``size × size``;
* the ``.ico`` and the ``.svg`` exist and load;
* ``app_icon()`` offers every drawn size;
* a ``MainWindow`` carries the icon even when built without ``main()``;
* ``pyproject.toml`` declares the three kinds of file as package data, so
  a wheel or an installer carries them.

``set_windows_app_id`` is deliberately not called: it changes the identity
of the test process for the rest of its life, which nothing could restore.
"""
from __future__ import annotations

from pathlib import Path

from ogr_gui.resources import app_icon as mod

REPO = Path(__file__).resolve().parent.parent


def _app():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


class TestAppIcon:

    def test_every_png_is_the_size_its_name_says(self):
        _app()
        from PySide6.QtGui import QImage
        for size in mod.SIZES:
            path = mod.icon_file(size)
            assert path.is_file(), path
            image = QImage(str(path))
            assert not image.isNull(), path
            assert (image.width(), image.height()) == (size, size), (path, image.size())


    def test_ico_and_svg_load(self):
        _app()
        from PySide6.QtGui import QIcon, QImage
        assert mod.ICO_FILE.is_file()
        assert not QImage(str(mod.ICO_FILE)).isNull()
        assert mod.SVG_FILE.is_file()
        assert not QIcon(str(mod.SVG_FILE)).isNull()


    def test_app_icon_offers_every_drawn_size(self):
        _app()
        icon = mod.app_icon()
        assert not icon.isNull()
        sizes = {(s.width(), s.height()) for s in icon.availableSizes()}
        assert sizes == {(s, s) for s in mod.SIZES}


    def test_main_window_carries_the_icon(self):
        _app()
        from ogr_gui.main_window import MainWindow
        win = MainWindow()
        try:
            assert not win.windowIcon().isNull()
            sizes = {s.width() for s in win.windowIcon().availableSizes()}
            assert set(mod.SIZES) <= sizes
        finally:
            win.close()
            win.deleteLater()


    def test_package_data_declares_the_icon_files(self):
        text = (REPO / "pyproject.toml").read_text(encoding="utf-8")
        for pattern in ("resources/app/*.png", "resources/app/*.ico", "resources/app/*.svg"):
            assert pattern in text, pattern
