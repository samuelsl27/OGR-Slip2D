# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
Printing the model view (v0.1.624, spec 012 RF-6): the one place that makes
the printer, the figure at a SCALE, and the title block under it.

A figure in a report is measured with a rule, so its scale is one the page
keeps: the largest round one that fits (1:250, not 1:237), or the one asked
for, even if it does not fit; then the sheet shows its middle and says so.
The model is in metres whatever units the interface shows, so a scale needs
no unit.

The title block prints what is known. A field without a value is left out:
a dash, or a name nobody wrote, reads as data on a drawing (D529).

Author: Samuel Sáez López
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QPageLayout,
                           QPageSize, QPainter, QPen)
from PySide6.QtPrintSupport import QPrinter, QPrinterInfo

from ogr_gui.i18n import tr

from .canvas.figure import SCREEN_DPI, figure_image, fitting_scale

#: Resolution the figure is drawn at on the paper.
FIGURE_DPI = 300
_MM = 1.0 / 25.4                    # inches in a millimetre

#: Which part of the drawing goes on the page.
WHOLE, VIEW = "whole", "view"

#: The steps of a round scale, in each decade: 1:100, 1:200, 1:250, 1:500.
_ROUND = (1.0, 2.0, 2.5, 5.0, 10.0)


@dataclass(frozen=True)
class PrintOptions:
    """What the preview asks for."""

    #: N of 1:N, or None for the largest round scale that fits
    denominator: Optional[float] = None
    area: str = WHOLE
    figure_number: str = ""
    title_block: bool = True


@dataclass(frozen=True)
class Printed:
    """What came out: the scale used, and whether all of the area fits."""

    denominator: float
    fits: bool


def new_printer(landscape: bool = False) -> QPrinter:
    """A printer of A4; Page Setup and the print dialog change it."""
    printer = QPrinter(QPrinter.PrinterMode.HighResolution)
    if landscape:
        printer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
        printer.setPageOrientation(QPageLayout.Orientation.Landscape)
    return printer


def no_printer_text() -> str:
    """What to do where nothing can be printed, or '' where it can.

    v0.1.637 (D561) -- only on Windows, whose print dialog is of the printers
    installed: elsewhere it can write a PDF without any."""
    import sys
    if sys.platform != "win32" or QPrinterInfo.availablePrinterNames():
        return ""
    return tr("There is no printer installed. Export Image writes the view "
              "to a file.")


def printed_text(printer) -> str:
    """Where what has just been printed went."""
    path = printer.outputFileName()
    if path:
        return tr("Printed to the file {0}").format(path)
    return tr("Sent to the printer {0}").format(printer.printerName())


def begin_page(painter, printer) -> None:
    """Start ``painter`` on ``printer``, or say that it did not start (a file
    that cannot be written, or the dialog of a PDF printer cancelled): Qt
    says it with a False, and every order after it draws nothing."""
    if not painter.begin(printer):
        raise OSError(tr("the printer did not start the page"))


def round_denominator(least: float) -> float:
    """The smallest N of a round scale 1:N not below ``least``."""
    if not least > 0.0 or not math.isfinite(least):
        return 1.0
    decade = 10.0 ** math.floor(math.log10(least))
    # a hair under, or 250.00000000001 would go to 1:500
    return next(k * decade for k in _ROUND if k * decade >= least * (1 - 1e-9))


def scale_text(denominator: float) -> str:
    return "1:%g" % round(denominator, 6)


def paint_figure(painter, printer, canvas, room: QRectF) -> None:
    """The figure as large as fits ``room`` (in the printer's dots), centred
    on its width: the page of the modeller's Print Preview.

    As an image of ``FIGURE_DPI``, laid out at the pixels of a screen:
    painted on a 1200 dpi page as it is, a letter of 14 points and a vertex
    of 8 pixels are too small to see."""
    dpi = min(FIGURE_DPI, printer.resolution())
    dots = printer.resolution() / dpi
    image = figure_image(canvas, int(room.width() / dots),
                         int(room.height() / dots), ratio=dpi / SCREEN_DPI)
    if image is not None:
        width = image.width() * dots
        _draw(painter, image, dots,
              QPointF(room.left() + (room.width() - width) / 2.0, room.top()))


def _draw(painter, image, dots: float, corner: QPointF) -> None:
    painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
    painter.drawImage(QRectF(corner.x(), corner.y(), image.width() * dots,
                             image.height() * dots), image)


def paint_figure_at_scale(painter, printer, canvas, room: QRectF,
                          options: PrintOptions) -> Optional[Printed]:
    """The figure on ``room`` at a scale the page keeps; None when the
    canvas shows nothing."""
    dpi = min(FIGURE_DPI, printer.resolution())
    dots = printer.resolution() / dpi
    width, height = int(room.width() / dots), int(room.height() / dots)
    ratio = dpi / SCREEN_DPI
    view = None
    if options.area == VIEW:
        view = canvas.mapToScene(
            canvas.viewport().rect()).boundingRect()
    # pixels of the layout per metre of the model, at 1:1
    full = SCREEN_DPI / 0.0254
    most = fitting_scale(canvas, width, height, ratio, view)
    if most is None:
        return None
    least = full / most
    n = options.denominator or round_denominator(least)
    image = figure_image(canvas, width, height, ratio, scale=full / n,
                         centre=None if view is None else view.center())
    _draw(painter, image, dots, room.topLeft())
    return Printed(n, n >= least * (1 - 1e-9))


# ----------------------------------------------------------------------
# The title block
# ----------------------------------------------------------------------
def title_block_rows(*, title="", analysis="", author="", company="",
                     figure_number="", method="", factor="", search="",
                     scale="", date="", file="", program="",
                     note="") -> list:
    """The rows of the title block: ``[(label, value, share of the width)]``
    each, without the fields that have no value and without the rows that
    are left empty."""
    rows = [
        [(tr("Project"), title, 3), (tr("Analysis"), analysis, 2),
         (tr("Figure No."), figure_number, 1)],
        [(tr("Author"), author, 1), (tr("Company"), company, 1)],
        [(tr("Method"), method, 2), (tr("Critical result"), factor, 2),
         (tr("Search"), search, 2)],
        [(tr("Notice"), note, 1)],
        [(tr("Scale"), scale, 1), (tr("Printed"), date, 1),
         (tr("File"), file, 2), (tr("Program"), program, 1)],
    ]
    kept = []
    for row in rows:
        row = [(label, str(value).strip(), share)
               for label, value, share in row if str(value or "").strip()]
        if row:
            kept.append(row)
    return kept


_ROW_MM = 8.5


def title_block_height(printer, rows) -> float:
    return len(rows) * _ROW_MM * _MM * printer.resolution()


def paint_title_block(painter, printer, rows, box: QRectF) -> None:
    """``rows`` in ``box``, a cell for each field: its name small, its value
    under it. A value too long for its cell is set smaller, down to two
    thirds, and only then cut, with «…»."""
    dpi = printer.resolution()
    pad = 1.2 * _MM * dpi
    small, plain = QFont(), QFont()
    small.setPointSizeF(5.5)
    plain.setPointSizeF(8.5)
    painter.save()
    line = QPen(QColor("#202020"))
    line.setWidthF(0.2 * _MM * dpi)
    height = box.height() / max(len(rows), 1)
    for k, row in enumerate(rows):
        left = box.left()
        shares = sum(share for _l, _v, share in row)
        for label, value, share in row:
            cell = QRectF(left, box.top() + k * height,
                          box.width() * share / shares, height)
            left = cell.right()
            painter.setPen(line)
            painter.drawRect(cell)
            inner = cell.adjusted(pad, pad * 0.5, -pad, -pad * 0.5)
            painter.setPen(QColor("#606060"))
            painter.setFont(small)
            painter.drawText(inner, Qt.AlignLeft | Qt.AlignTop, label)
            font, text = _fitted(plain, value, inner.width(), printer)
            painter.setPen(QColor("#000000"))
            painter.setFont(font)
            painter.drawText(inner, Qt.AlignLeft | Qt.AlignBottom
                             | Qt.TextSingleLine, text)
    painter.restore()


def _fitted(font, text: str, width: float, device) -> tuple:
    size = font.pointSizeF()
    for part in (1.0, 0.9, 0.8, 0.667):
        fitted = QFont(font)
        fitted.setPointSizeF(size * part)
        metrics = QFontMetricsF(fitted, device)
        if metrics.horizontalAdvance(text) <= width:
            return fitted, text
    return fitted, metrics.elidedText(text, Qt.ElideRight, width)


def paint_legend(painter, printer, legend, room: QRectF) -> None:
    """The legend that stands over a corner of the view, over the same one
    of ``room`` (v0.1.625, spec 012 RF-12). One in its panel is not of the
    figure."""
    corner = legend.corner()
    if corner is None or legend.isHidden():
        return
    dpi = min(FIGURE_DPI, printer.resolution())
    dots = printer.resolution() / dpi
    image = legend.paper_image(dpi / SCREEN_DPI)
    _draw(painter, image, dots, _in_corner(
        corner, room, image.width() * dots, image.height() * dots))


def _in_corner(corner: str, room: QRectF, width: float,
               height: float) -> QPointF:
    return QPointF(
        room.left() if corner.endswith("left") else room.right() - width,
        room.top() if corner.startswith("top") else room.bottom() - height)


#: The width of a view for the report, in pixels: 17 cm, the frame of its
#: page, at ``FIGURE_DPI``.
VIEW_WIDTH = 2000


def view_image(canvas, legend=None, area: str = WHOLE):
    """The figure for a page of text, ``VIEW_WIDTH`` wide, with the legend
    that stands over a corner; None when the canvas shows nothing.

    The report sets it to the width of its page, so it has no scale to
    keep: it is drawn as large as fits."""
    ratio = FIGURE_DPI / SCREEN_DPI
    corner = legend.corner() if legend is not None else None
    over = (legend.paper_image(ratio)
            if corner is not None and not legend.isHidden() else None)
    if area == VIEW:
        shown = canvas.viewport().rect()
        view = canvas.mapToScene(shown).boundingRect()
        height = max(1, round(VIEW_WIDTH * shown.height()
                              / max(shown.width(), 1)))
    else:
        view = None
        image = figure_image(canvas, VIEW_WIDTH, ratio=ratio)
        if image is None:
            return None
        height = max(image.height(), over.height() if over is not None else 0)
    if view is not None or height > image.height():
        scale = fitting_scale(canvas, VIEW_WIDTH, height, ratio, view)
        if scale is None:
            return None
        image = figure_image(canvas, VIEW_WIDTH, height, ratio, scale=scale,
                             centre=None if view is None else view.center())
    if over is not None:
        painter = QPainter(image)
        room = QRectF(0.0, 0.0, image.width() / ratio, image.height() / ratio)
        painter.drawImage(_in_corner(corner, room, over.width() / ratio,
                                     over.height() / ratio), over)
        painter.end()
    return image


def paint_sheet(printer, canvas, options: PrintOptions,
                block, legend=None) -> Optional[Printed]:
    """One page: the figure, and under it ``block(scale text)``, the rows of
    the title block. The figure gets what the block leaves."""
    page = QRectF(printer.pageRect(QPrinter.Unit.DevicePixel))
    page.moveTo(0.0, 0.0)               # the painter starts at the margins
    painter = QPainter()
    begin_page(painter, printer)
    try:
        # as many rows whatever the scale, which is not known yet
        rows = block(scale_text(1.0)) if options.title_block else []
        height = title_block_height(printer, rows)
        gap = 2.0 * _MM * printer.resolution() if rows else 0.0
        room = page.adjusted(0.0, 0.0, 0.0, -(height + gap))
        printed = paint_figure_at_scale(painter, printer, canvas, room,
                                        options)
        if printed and legend is not None:
            paint_legend(painter, printer, legend, room)
        if rows:
            paint_title_block(
                painter, printer,
                block(scale_text(printed.denominator) if printed else ""),
                QRectF(page.left(), page.bottom() - height, page.width(),
                       height))
        return printed
    finally:
        painter.end()
