# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""The OGR Slip2D program icon: window, dialogs and taskbar (v0.1.547).

The icon set is the suite's (OpenGeoRock icons, November 2026), copied
unchanged from the website's working folder. The 16, 24 and 32 px files are
pixel-fitted masters of their own, not reductions of the large drawing, so
the icon is built from every PNG and Qt picks the closest size instead of
shrinking the 256 px drawing into a blur. ``ogr-slip2d.ico`` (Windows) and
``ogr-slip2d.svg`` (the master) travel with them for packaging.

Same arrangement as OGR Data (its spec 036), so that the programs of the
suite look alike on the taskbar.
"""
from __future__ import annotations

import sys
from pathlib import Path

ICON_DIR = Path(__file__).parent / "app"
SIZES = (16, 20, 24, 32, 40, 48, 64, 96, 128, 256, 512)
ICO_FILE = ICON_DIR / "ogr-slip2d.ico"
SVG_FILE = ICON_DIR / "ogr-slip2d.svg"

#: Windows groups taskbar buttons by this id; without one, the window is
#: shown as python.exe, with Python's icon instead of ours.
APP_USER_MODEL_ID = "OpenGeoRock.OGRSlip2D"


def icon_file(size: int) -> Path:
    return ICON_DIR / f"ogr-slip2d-{size}.png"


def app_icon():
    """The program icon, with one pixmap per drawn size."""
    from PySide6.QtCore import QSize
    from PySide6.QtGui import QIcon

    icon = QIcon()
    for size in SIZES:
        icon.addFile(str(icon_file(size)), QSize(size, size))
    return icon


def set_windows_app_id() -> bool:
    """Give the process its own taskbar identity on Windows (no-op elsewhere).

    Returns whether it was set. A failure only leaves Python's taskbar
    icon, so it never stops the program from starting. It must run before
    the first window is shown: Windows reads the id when the button is made.
    """
    if sys.platform != "win32":
        return False
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
    except (AttributeError, OSError):
        return False
    return True
