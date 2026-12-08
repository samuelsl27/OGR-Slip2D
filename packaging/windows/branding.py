# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""The OGR Slip2D icon in the installer wizards (spec 011 RF-3; OGR Data's spec 045).

Drawn on every build from the program icon (v0.1.547), so they never fall
behind it, with Qt's QImage and QPainter: images only, no text, so no
QApplication is needed. Sizes are the ones each wizard expects:

* WiX: ``WixUIBannerBmp`` 493x58 (top strip of the inner pages, the page
  title written on its left) and ``WixUIDialogBmp`` 493x312 (welcome and
  last pages, their text on the right of the first 164 px);
* Inno Setup: ``WizardSmallImageFile`` 55x55 and ``WizardImageFile``
  164x314, each at 100, 125, 150, 200 and 250 % (RF-4): Inno picks the one
  of the screen's scale.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ICON = ROOT / "ogr_gui" / "resources" / "app" / "ogr-slip2d-256.png"
GREEN = "#277A66"  # the green of the icon
TINT = 0.12  # the side strip: that green at 12 % over white
SCALES = (1.0, 1.25, 1.5, 2.0, 2.5)
SMALL = 55  # Inno's small image at 100 %
SIDE = (164, 314)  # Inno's side image at 100 %; also the strip of WiX's dialog image
SIDE_ICON = 152  # the icon on the side strip, at 100 % (its drawing has wide transparent margins)


def _px(value: float) -> int:
    """Half up (82.5 -> 83), not Python's round-half-to-even."""

    return int(value + 0.5)


def _qt():
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QColor, QImage, QPainter

    return Qt, QColor, QImage, QPainter


def _icon(size: int):
    Qt, _, QImage, _ = _qt()
    image = QImage(str(ICON))
    if image.isNull():
        raise FileNotFoundError(ICON)
    return image.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)


def _canvas(width: int, height: int):
    _, QColor, QImage, _ = _qt()
    image = QImage(width, height, QImage.Format.Format_RGB32)
    image.fill(QColor("white"))
    return image


def _tint():
    _, QColor, _, _ = _qt()
    green = QColor(GREEN)
    mix = [round(255 + (c - 255) * TINT) for c in (green.red(), green.green(), green.blue())]
    return QColor(*mix)


def _paint(image, draw) -> None:
    _, _, _, QPainter = _qt()
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    try:
        draw(painter)
    finally:
        painter.end()


def _side_strip(painter, width: int, height: int, icon_size: int) -> None:
    """The light green strip with the icon in its middle and a green line on its right edge."""

    _, QColor, _, _ = _qt()
    painter.fillRect(0, 0, width, height, _tint())
    line = max(1, round(width / SIDE[0]))
    painter.fillRect(width - line, 0, line, height, QColor(GREEN))
    painter.drawImage((width - icon_size) // 2, (height - icon_size) // 2, _icon(icon_size))


def msi_banner():
    image = _canvas(493, 58)
    _paint(image, lambda p: p.drawImage(493 - 48 - 5, 5, _icon(48)))
    return image


def msi_dialog():
    image = _canvas(493, 312)
    _paint(image, lambda p: _side_strip(p, SIDE[0], 312, SIDE_ICON))
    return image


def inno_small(scale: float):
    n = _px(SMALL * scale)
    image = _canvas(n, n)
    _paint(image, lambda p: p.drawImage(0, 0, _icon(n)))
    return image


def inno_side(scale: float):
    width, height = _px(SIDE[0] * scale), _px(SIDE[1] * scale)
    image = _canvas(width, height)
    _paint(image, lambda p: _side_strip(p, width, height, _px(SIDE_ICON * scale)))
    return image


def make_images(folder: Path) -> dict:
    """Write every image to ``folder`` as 24-bit BMP; their paths by use."""

    folder.mkdir(parents=True, exist_ok=True)

    def save(image, name: str) -> Path:
        path = folder / name
        if not image.convertToFormat(image.Format.Format_RGB888).save(str(path), "BMP"):
            raise OSError(f"could not write {path}")
        return path

    return {
        "msi_banner": save(msi_banner(), "msi-banner.bmp"),
        "msi_dialog": save(msi_dialog(), "msi-dialog.bmp"),
        "inno_small": [save(inno_small(s), f"inno-small-{round(s * 100)}.bmp") for s in SCALES],
        "inno_side": [save(inno_side(s), f"inno-side-{round(s * 100)}.bmp") for s in SCALES],
    }
