# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
QGraphicsScene items that render the geotechnical model.

Each class corresponds to a domain object (Boundary, Material region,
DistributedLoad, SupportInstance, ...) and is responsible only for its
own rendering + hover tooltip. All items operate in *model coordinates*
(not pixels); the Y axis is flipped at the view level so that positive
Y points upward (engineering convention).

Author: Samuel Sáez López
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QFont, QFontMetricsF, QPainter,
                           QPainterPath, QPainterPathStroker, QPen, QPolygonF,
                           QTransform)
from PySide6.QtWidgets import (
    QGraphicsEllipseItem,
    QGraphicsItem,
    QGraphicsPathItem,
    QGraphicsSimpleTextItem,
)

from ogr_core.geometry import Boundary, BoundaryType
from ogr_core.loads import DistributedLoad, LineLoad
from ogr_core.materials import Material
from ogr_core.support import SupportInstance
from ogr_api import model_marks
from ogr_gui.canvas.inks import Inked, InkedPath
from ogr_gui.i18n import tr
from ogr_gui.labels import (force_application_label, force_orientation_label,
                            load_distribution_label, load_orientation_label,
                            param_label, pore_pressure_label)


# ----------------------------------------------------------------------
# The hover tooltips of the domain objects. v0.1.321 (D300) — they were the
# domain's ``tooltip_html()``, which ogr_core writes in English for every
# caller; the interface builds the same rows here, through tr(), and leaves
# ``tooltip_html()`` to the API.
# ----------------------------------------------------------------------
def material_tooltip(material) -> str:
    swatch = ('<span style="display:inline-block;width:12px;height:12px;'
              'background:%s;border:1px solid #000;"></span>'
              % material.color)
    rows = ["<b>%s&nbsp;%s</b>" % (swatch, material.name),
            "<i>%s</i>" % tr(material.strength.DISPLAY_NAME),
            "<hr>",
            "γ = %g kN/m³" % material.unit_weight]
    # Only when it can affect the analysis, as the core's tooltip does.
    if material.use_sat_unit_weight:
        rows.append("γ<sub>sat</sub> = %g kN/m³" % material.sat_unit_weight)
    for key, value in material.strength.params.items():
        unit = material.strength.PARAMETERS[key][1]
        rows.append("%s = %g %s" % (param_label(key), value, unit))
    rows.append(tr("u-model: {0}").format(
        pore_pressure_label(material.pore_pressure)))
    return "<br>".join(rows)


def distributed_load_tooltip(load) -> str:
    mag = "%g" % load.magnitude_1
    if load.magnitude_2 is not None and load.magnitude_2 != load.magnitude_1:
        mag = "%g → %g" % (load.magnitude_1, load.magnitude_2)
    return tr("<b>Distributed Load</b><br>Magnitude: {0} kN/m²<br>"
              "Orientation: {1}<br>Distribution: {2}").format(
        mag, load_orientation_label(load.orientation),
        load_distribution_label(load.distribution))


def line_load_tooltip(load) -> str:
    return tr("<b>Line Load</b><br>Magnitude: {0} kN/m<br>"
              "Orientation: {1}").format(
        "%g" % load.magnitude, load_orientation_label(load.orientation))


# ----------------------------------------------------------------------
# Base: every item stores a back-reference to its domain object. Hover
# produces rich tooltips (the functions above).
# ----------------------------------------------------------------------
class DomainItem(QGraphicsPathItem):
    """Base class for graphics items that represent a domain object."""

    def __init__(self, parent: QGraphicsItem | None = None) -> None:
        super().__init__(parent)
        self.setAcceptHoverEvents(True)
        self.setFlag(QGraphicsItem.ItemIsSelectable, True)
        self._hover = False

    def hoverEnterEvent(self, ev) -> None:  # noqa: N802
        self._hover = True
        self.update()
        super().hoverEnterEvent(ev)

    def hoverLeaveEvent(self, ev) -> None:  # noqa: N802
        self._hover = False
        self.update()
        super().hoverLeaveEvent(ev)


# ======================================================================
class BoundaryItem(DomainItem, Inked):
    """Rendering of a :class:`Boundary`."""

    _edged = False

    #: How near its line, in screen pixels, a boundary takes the pointer.
    #: The canvas converts it to model units at each zoom
    #: (``set_pick_tolerance``), so it is as easy to hit at every scale.
    PICK_PX = 4.0

    def __init__(self, boundary: Boundary, parent: QGraphicsItem | None = None) -> None:
        super().__init__(parent)
        self.boundary = boundary
        self._pick = 0.0
        # v0.1.432 (D399) -- a boundary that keeps its default name (the
        # type's English name) is shown by its type alone, in the interface's
        # language: «<b>Material Boundary</b><br>Contorno de material» read in
        # two languages at once
        from ogr_gui.labels import boundary_has_given_name, boundary_type_label
        kind = boundary_type_label(boundary.btype)
        from ogr_gui.labels import boundary_name
        self.setToolTip("<b>%s</b><br>%s" % (boundary_name(boundary), kind)
                        if boundary_has_given_name(boundary)
                        else "<b>%s</b>" % kind)
        self.setZValue(self._z_for_type(boundary.btype))
        self.refresh()

    # ------------------------------------------------------------------
    def refresh(self) -> None:
        path = QPainterPath()
        verts = self.boundary.polyline.vertices
        if len(verts) == 1:
            # v0.1.232 (D109) — a Block Search Point is one vertex, which as
            # a path draws nothing at all. A ringed cross of fixed SCREEN
            # size, so it reads the same at every zoom: the item ignores the
            # view's transformation (scale and y flip) and sits at the point,
            # and the marker is symmetric, so the flip it ignores is moot.
            self.setFlag(QGraphicsItem.ItemIgnoresTransformations, True)
            self.setPos(verts[0].x, verts[0].y)
            r = 5.0
            path.addEllipse(QPointF(0.0, 0.0), r, r)
            path.moveTo(-2.0 * r, 0.0)
            path.lineTo(2.0 * r, 0.0)
            path.moveTo(0.0, -2.0 * r)
            path.lineTo(0.0, 2.0 * r)
        elif verts:
            path.moveTo(verts[0].x, verts[0].y)
            for v in verts[1:]:
                path.lineTo(v.x, v.y)
            if self.boundary.polyline.closed:
                path.closeSubpath()
        self.setPath(path)

        color = QColor(self.boundary.color or "#000000")
        pen = QPen(color, self.boundary.line_width)
        pen.setCosmetic(True)  # width in pixels, independent of zoom
        self.setPen(pen)

        # v0.1.6 — boundary items draw LINES only; region fill is handled
        # separately by resolve_regions() → _region_to_item(). Doing both
        # would double-paint and confuse the user.
        self.setBrush(Qt.NoBrush)

    # ------------------------------------------------------------------
    # v0.1.327 (D322) — the pointer is the line's, not the interior's. The
    # shape of a closed QGraphicsPathItem is its whole interior, brush or
    # none, and the external boundary sits above the regions: it took every
    # hover and click inside the slope, so the tooltip of a region never
    # showed and a click inside selected the external boundary.
    def _is_marker(self) -> bool:
        """The Block Search point, drawn in screen units (``refresh``)."""
        return bool(self.flags() & QGraphicsItem.ItemIgnoresTransformations)

    def set_pick_tolerance(self, tolerance: float) -> None:
        """How near the line, in MODEL units, the item takes the pointer:
        ``PICK_PX`` converted at the view's current scale."""
        tolerance = max(float(tolerance), 0.0)
        if tolerance != self._pick and not self._is_marker():
            self.prepareGeometryChange()
            self._pick = tolerance

    def shape(self) -> QPainterPath:  # noqa: D102
        if self._is_marker():
            return super().shape()
        stroker = QPainterPathStroker()
        # Qt turns a width of zero or less into ONE unit, a metre-wide band
        # here: before the canvas sets the tolerance, the line alone
        stroker.setWidth(max(2.0 * self._pick, 1e-12))
        return stroker.createStroke(self.path())

    def boundingRect(self) -> QRectF:  # noqa: D102
        if self._is_marker() or self._pick <= 0.0:
            return super().boundingRect()
        p = self._pick
        return self.path().controlPointRect().adjusted(-p, -p, p, p)

    # ------------------------------------------------------------------
    def paint(self, painter: QPainter, option, widget=None) -> None:  # noqa: N802
        super().paint(painter, option, widget)
        if self._hover:
            # Highlight: draw a thin halo around the path
            halo = QPen(QColor(255, 200, 0, 200), 3)
            halo.setCosmetic(True)
            painter.setPen(halo)
            painter.setBrush(Qt.NoBrush)
            painter.drawPath(self.path())

    # ------------------------------------------------------------------
    @staticmethod
    def _z_for_type(btype: BoundaryType) -> float:
        return {
            BoundaryType.EXTERNAL: 1.0,
            BoundaryType.MATERIAL: 2.0,
            BoundaryType.WATER_TABLE: 5.0,
            BoundaryType.PIEZOMETRIC: 5.0,
            BoundaryType.DRAWDOWN: 4.0,
            BoundaryType.TENSION_CRACK: 6.0,
            BoundaryType.BLOCK_SEARCH_OBJECT: 7.0,
            # Above the material boundaries it crosses, below the water
            # surfaces: a joint is a line the surface follows, and the
            # thing a user needs to see is where it runs relative to the
            # layers, not relative to the piezometric line.
            BoundaryType.WEAK_LAYER: 3.0,
            # Above everything: it is not geometry, it is an
            # annotation about geometry, and it has to stay readable
            # over the material it belongs to.
            BoundaryType.ANISOTROPIC_SURFACE: 6.5,
        }.get(btype, 1.0)


# ======================================================================
class VertexHandleItem(QGraphicsEllipseItem):
    """Draggable vertex handle. Small coloured dot sitting on a vertex."""

    RADIUS_PX = 4.0

    def __init__(
        self,
        x: float,
        y: float,
        parent: QGraphicsItem | None = None,
    ) -> None:
        r = self.RADIUS_PX
        super().__init__(-r, -r, 2 * r, 2 * r, parent)
        self.setPos(x, y)
        self.setBrush(QBrush(QColor("#ffffff")))
        pen = QPen(QColor("#1e6fc5"), 1.2)
        pen.setCosmetic(True)
        self.setPen(pen)
        # v0.1.7 — vertex handles must NOT be Qt-movable. The canvas
        # controls all vertex drags via the MOVE_VERTEX tool, which
        # routes through the CommandStack so changes are undoable and
        # persisted. If we leave ItemIsMovable=True, Qt drags the
        # handle visually in SELECT mode without notifying the model,
        # which is the bug Samuel reported in v0.1.6.
        self.setFlag(QGraphicsItem.ItemIsMovable, False)
        self.setFlag(QGraphicsItem.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.ItemIgnoresTransformations, True)
        self.setAcceptHoverEvents(True)
        self.setZValue(10.0)
        self.setToolTip(tr('Vertex ({0:.3f}, {1:.3f})').format(x, y))

    def hoverEnterEvent(self, ev) -> None:  # noqa: N802
        self.setBrush(QBrush(QColor("#ffcc33")))
        super().hoverEnterEvent(ev)

    def hoverLeaveEvent(self, ev) -> None:  # noqa: N802
        self.setBrush(QBrush(QColor("#ffffff")))
        super().hoverLeaveEvent(ev)


# ======================================================================
class FocusItem(QGraphicsPathItem):
    """A focus object where it filters the search (v0.1.604, D514).

    What is drawn is what ``FocusObject.accepts_circle`` measures: the
    window's polygon; the line's segment; a point with the circle its
    tolerance captures; a tangent with the band of its tolerance on either
    side. One that is disabled filters nothing, and is drawn grey and
    dashed. One item per object, whatever it takes to draw it."""

    COLOUR = model_marks.FOCUS_COLOUR
    DISABLED = model_marks.FOCUS_DISABLED

    def __init__(self, focus, pick: float = 0.0,
                 parent: QGraphicsItem | None = None) -> None:
        super().__init__(parent)
        self.focus = focus
        self._pick = pick
        kind = focus.kind.value
        # v0.1.641 (D565) -- where it goes is ``model_marks``', which the
        # picture of an agent asks too
        #: ``_zone``: the tolerance of a tangent, drawn thinner.
        path, self._zone = QPainterPath(), QPainterPath()
        for strokes, into in zip(model_marks.focus_strokes(focus),
                                 (path, self._zone)):
            for pts, closed in strokes:
                into.addPolygon(QPolygonF([QPointF(*p) for p in pts]))
                if closed:
                    into.closeSubpath()
        if kind == "point":
            path.addEllipse(QPointF(*map(float, focus.points[0])),
                            focus.tolerance, focus.tolerance)
        self.setPath(path)
        pen = QPen(QColor(self.COLOUR if focus.enabled else self.DISABLED),
                   2.0)
        pen.setCosmetic(True)
        if not focus.enabled:
            pen.setStyle(Qt.DashLine)
        self.setPen(pen)
        self.setBrush(Qt.NoBrush)
        self.setZValue(9.0)
        self.setAcceptedMouseButtons(Qt.MouseButton.NoButton)

        from ogr_gui.labels import focus_kind_label
        tip = "<b>%s</b>" % focus_kind_label(focus.kind)
        if kind in ("point", "tangent"):
            tip += "<br>%s %.4g" % (tr("Capture tolerance:"),
                                    focus.tolerance)
        if not focus.enabled:
            tip += "<br>" + tr("  [disabled]").strip()
        self.setToolTip(tip)

    def set_pick_tolerance(self, tolerance: float) -> None:
        """How near the line the item takes the pointer, in MODEL units, as
        the boundaries (D322): the canvas sets it on every zoom."""
        tolerance = max(float(tolerance), 0.0)
        if tolerance != self._pick:
            self.prepareGeometryChange()
            self._pick = tolerance

    def boundingRect(self) -> QRectF:  # noqa: D102
        # v0.1.609 -- with the reach of the pointer NOW: Qt's own rectangle
        # is as wide as the pen, and a horizontal line outside it was found
        # by nobody after zooming out
        p = self._pick
        rect = self.path().controlPointRect().adjusted(-p, -p, p, p)
        if self._zone.isEmpty():
            return rect
        return rect.united(self._zone.controlPointRect())

    def shape(self) -> QPainterPath:  # noqa: D102
        """The line, not the inside of a window: that belongs to what is
        under it, as with the external boundary (D322)."""
        stroker = QPainterPathStroker()
        stroker.setWidth(max(2.0 * self._pick, 1e-12))
        return stroker.createStroke(self.path())

    def paint(self, painter: QPainter, option, widget=None) -> None:  # noqa: N802
        super().paint(painter, option, widget)
        if not self._zone.isEmpty():
            thin = QPen(self.pen())
            thin.setWidthF(1.0)
            thin.setStyle(Qt.DotLine)
            painter.setPen(thin)
            painter.drawPath(self._zone)
        if self.focus.kind.value == "point":
            # a cross of fixed size: the circle of a small tolerance is a
            # dot at the zoom of the whole model
            x, y = self.focus.points[0]
            at = painter.worldTransform().map(QPointF(x, y))
            painter.save()
            painter.resetTransform()
            painter.setPen(self.pen())
            arm = 7.0
            painter.drawLine(at - QPointF(arm, 0), at + QPointF(arm, 0))
            painter.drawLine(at - QPointF(0, arm), at + QPointF(0, arm))
            painter.restore()


# ======================================================================
def _magnitude_font() -> QFont:
    font = QFont()
    font.setPointSize(9)
    return font


def _magnitude_rect(to_screen: QTransform, at: QPointF, offset: QPointF,
                    text: str) -> QRectF:
    """Where :func:`_paint_magnitude` writes, in pixels, under the
    transformation ``to_screen``: outside the item's own rectangle, so a
    figure has to ask for it to leave it room (v0.1.603, D512)."""
    # by the advance and the height, not ``boundingRect``: without a font
    # (a session with no screen) that one answers 100000 pixels to the right
    m = QFontMetricsF(_magnitude_font())
    return QRectF(0.0, -m.ascent(), m.horizontalAdvance(text), m.height()
                  ).translated(to_screen.map(at) + offset)


def _paint_magnitude(painter: QPainter, at: QPointF, offset: QPointF,
                     text: str) -> None:
    """The magnitude of a load, at the model point ``at`` and ``offset``
    pixels from it, in a size the zoom does not change.

    v0.1.602 (D518) -- the point is mapped to the screen BEFORE the
    painter's transformation is reset. Both loads mapped it after, through
    the identity, so a load at (12, 25) metres wrote its magnitude 12 and 25
    pixels from the corner of the view and it stayed there on a pan."""
    screen_pt = painter.worldTransform().map(at)
    painter.save()
    painter.resetTransform()
    painter.setFont(_magnitude_font())
    painter.setPen(QColor("#d35400"))
    painter.drawText(screen_pt + offset, text)
    painter.restore()


# ======================================================================
class DistributedLoadItem(DomainItem):
    """Distributed pressure load drawn as a row of arrows with the
    magnitude annotated midway along the segment."""

    ARROW_LENGTH_PX = 18.0

    def __init__(
        self, load: DistributedLoad, parent: QGraphicsItem | None = None
    ) -> None:
        super().__init__(parent)
        self.load = load
        #: Length of the arrows, in model units (``refresh``).
        self._arrow = 0.0
        self.setToolTip(distributed_load_tooltip(load))
        self.setZValue(8.0)
        pen = QPen(QColor("#d35400"), 1.8)
        pen.setCosmetic(True)
        self.setPen(pen)
        self.setBrush(QBrush(QColor("#d35400")))
        self.refresh()

    # ------------------------------------------------------------------
    def refresh(self) -> None:
        path = QPainterPath()
        p1 = QPointF(self.load.start.x, self.load.start.y)
        p2 = QPointF(self.load.end.x, self.load.end.y)
        # Base line
        path.moveTo(p1)
        path.lineTo(p2)

        # Arrows: use cosmetic length in world units ≈ px / scale
        # Item-level coordinates are world → we rely on ItemIgnoresTransformations
        # via cosmetic pen. For arrow length we choose a world value that scales
        # with segment length.
        seg_len = math.hypot(p2.x() - p1.x(), p2.y() - p1.y())
        if seg_len < 1e-6:
            self.setPath(path)
            return

        dx, dy = self.load.direction_vector()
        L = self._arrow = max(0.08 * seg_len, 0.5)
        n_arrows = max(3, int(seg_len / max(0.15 * seg_len, 0.8)))
        for i in range(n_arrows + 1):
            t = i / n_arrows
            tx = p1.x() + t * (p2.x() - p1.x())
            ty = p1.y() + t * (p2.y() - p1.y())
            # Arrow shaft: from (tx,ty) - L*(dx,dy) to (tx,ty)
            sx = tx - L * dx
            sy = ty - L * dy
            path.moveTo(sx, sy)
            path.lineTo(tx, ty)
            # Arrow head (small triangle)
            # Perpendicular to (dx, dy):
            px_, py_ = -dy, dx
            hw = 0.25 * L
            hl = 0.4 * L
            h1x, h1y = tx - hl * dx + hw * px_, ty - hl * dy + hw * py_
            h2x, h2y = tx - hl * dx - hw * px_, ty - hl * dy - hw * py_
            path.moveTo(tx, ty)
            path.lineTo(h1x, h1y)
            path.moveTo(tx, ty)
            path.lineTo(h2x, h2y)

        self.setPath(path)

    # ------------------------------------------------------------------
    def paint(self, painter: QPainter, option, widget=None) -> None:  # noqa: N802
        super().paint(painter, option, widget)
        _paint_magnitude(painter, *self._magnitude())

    def magnitude_rect(self, to_screen: QTransform) -> QRectF:
        """Where the magnitude goes, in pixels (``_magnitude_rect``)."""
        return _magnitude_rect(to_screen, *self._magnitude())

    def _magnitude(self) -> tuple:
        """Its model point, its offset in pixels and its text, by the
        midpoint of the load."""
        p1 = self.load.start
        p2 = self.load.end
        mx = 0.5 * (p1.x + p2.x)
        my = 0.5 * (p1.y + p2.y)
        label = f"{self.load.magnitude_1:.1f} kN/m²"
        if self.load.magnitude_2 is not None and self.load.magnitude_2 != self.load.magnitude_1:
            label = f"{self.load.magnitude_1:.1f} → {self.load.magnitude_2:.1f} kN/m²"

        # v0.1.602 (D518) -- off the tails of the arrows, not over them
        dx, dy = self.load.direction_vector()
        tail = QPointF(mx - self._arrow * dx, my - self._arrow * dy)
        if dx > abs(dy):
            # v0.1.609 -- pushing towards +x, the tail is on the left: the
            # text ends there, or it is written over the arrows
            wide = QFontMetricsF(_magnitude_font()).horizontalAdvance(label)
            return (tail, QPointF(-6.0 - wide, 4.0), label)
        return (tail, QPointF(6, 16) if dy > 0 else QPointF(6, -6), label)


# ======================================================================
class LineLoadItem(DomainItem):
    """Single-arrow line load with a magnitude label."""

    def __init__(self, load: LineLoad, parent: QGraphicsItem | None = None,
                 ground=None) -> None:
        super().__init__(parent)
        self.load = load
        self.ground = ground
        self.setToolTip(line_load_tooltip(load))
        self.setZValue(8.0)
        pen = QPen(QColor("#d35400"), 2.0)
        pen.setCosmetic(True)
        self.setPen(pen)
        self.refresh()

    def refresh(self) -> None:
        path = QPainterPath()
        try:
            dx, dy = self.load.direction_vector(ground=self.ground)
        except ValueError:
            # Boundary-relative but off the ground: the analysis refuses
            # it and says why; here it is drawn plainly, not hidden.
            dx, dy = 0.0, -1.0
        L = max(abs(self.load.magnitude) / 20.0, 1.0)
        x0 = self.load.point.x - L * dx
        y0 = self.load.point.y - L * dy
        x1 = self.load.point.x
        y1 = self.load.point.y
        path.moveTo(x0, y0)
        path.lineTo(x1, y1)
        # Head
        px_, py_ = -dy, dx
        hw, hl = 0.25 * L, 0.35 * L
        path.moveTo(x1, y1)
        path.lineTo(x1 - hl * dx + hw * px_, y1 - hl * dy + hw * py_)
        path.moveTo(x1, y1)
        path.lineTo(x1 - hl * dx - hw * px_, y1 - hl * dy - hw * py_)
        self.setPath(path)

    def paint(self, painter: QPainter, option, widget=None) -> None:  # noqa: N802
        super().paint(painter, option, widget)
        _paint_magnitude(painter, *self._magnitude())

    def magnitude_rect(self, to_screen: QTransform) -> QRectF:
        """Where the magnitude goes, in pixels (``_magnitude_rect``)."""
        return _magnitude_rect(to_screen, *self._magnitude())

    def _magnitude(self) -> tuple:
        return (QPointF(self.load.point.x, self.load.point.y),
                QPointF(8, -2), f"{self.load.magnitude:.1f} kN/m")


# ======================================================================
class SupportItem(DomainItem):
    """Reinforcement (nail, tieback, anchor) drawn from head to tail.

    v0.1.14 — full rendering with:
        - Color-coded per support type (the reference's convention)
        - Arrowhead at the tail to indicate the bolt direction
        - Length & angle annotation shown on hover
        - Rich HTML tooltip showing all key properties
    """

    # Colors per support type, as the reference draws them
    _TYPE_COLORS = {
        "end_anchored": "#1f77b4",            # blue
        "grouted_tieback": "#ff7f0e",         # orange
        "grouted_tieback_friction": "#d62728",  # red
        "soil_nail": "#2ca02c",               # green
        "pile_micropile": "#9467bd",          # purple
        "geosynthetic": "#8c564b",            # brown
        "user_defined": "#7f7f7f",            # grey
        "retaining_wall_efp": "#17becf",      # teal
        "helical_anchor": "#e377c2",          # pink
    }

    def __init__(
        self,
        support: SupportInstance,
        support_type_display: str = "",
        support_type_obj=None,
        parent: QGraphicsItem | None = None,
        project=None,
        plates: bool = True,
    ) -> None:
        super().__init__(parent)
        self.support = support
        #: v0.1.640 (D566) -- the plate at the head and the tip at the tail
        self._plates = plates
        self.support_type_obj = support_type_obj
        # Use the support's saved color, or fall back to the type default
        color = support.color
        if color in ("#4b0082", "", None):
            color = self._TYPE_COLORS.get(support.type_id, "#4b0082")
        self._draw_color = color

        # Rich tooltip. v0.1.433 (D411) -- a support that keeps its set's
        # default name (the class's English name) is named in the interface's
        # language
        from ogr_gui.labels import support_name
        tooltip = (
            tr('<b>{0}</b><br><i>Type:</i> {1}<br><i>Length:</i> {2:.2f} m<br><i>Axis:</i> {3:.1f}°<br><i>Application:</i> {4}<br><i>Orientation:</i> {5}').format(support_name(support, support_type_obj) or support_type_display, support_type_display, support.length(), support.axis_angle_deg(), force_application_label(support.force_application), force_orientation_label(support.orientation))
        )
        if support_type_obj is not None:
            # v0.1.116 — the two stress-dependent pullout laws need
            # the interface strength sampled along the bolt, so the
            # tooltip builds one instead of falling back to the
            # zero-stress envelope. Without it a geosynthetic in
            # coefficient or friction-factor mode reads 0 kN/m here
            # while the analysis uses a real number, and the two
            # disagreeing is worse than either.
            #
            # v0.1.163, defect D95 — built in a ``try`` of its own, and
            # the failure is NAMED. It used to share the blanket handler
            # below, so a profile that would not build left the tooltip
            # showing the zero-stress envelope with nothing to mark it:
            # the same silence the analysis has stopped keeping, in the
            # one place the user looks first.
            bond = None
            bond_failed = None
            # v0.1.231 (D227) -- a support the model DECLARES unpriceable
            # (the soil around it cannot be read) is left out of the
            # analysis: the tooltip says that, with the reason, instead of
            # the zero-stress sentence meant for a type with a bug.
            bond_refused = None
            if project is not None and getattr(
                    support_type_obj, "NEEDS_BOND_PROFILE", False):
                from ogr_core.support import (SupportEvaluationError,
                                              build_bond_profile)
                try:
                    bond = build_bond_profile(
                        project, support, support_type_obj)
                except SupportEvaluationError as exc:
                    bond_refused = exc.reason or type(exc).__name__
                except Exception as exc:  # noqa: BLE001
                    bond_failed = type(exc).__name__
            try:
                # v0.1.254 (D97) — read from the end the analysis reads it
                # from (``crest_reading``): a pile drawn bottom to top
                # integrated the LOWER half for its midpoint, and a level
                # support the analysis leaves out was given numbers.
                from ogr_core.support import crest_reading
                length = support.length()
                reading = crest_reading(support, support_type_obj, bond)
                if reading is None:
                    tooltip += "<br><i>" + tr(
                        "This support is level and its type is measured "
                        "from the crest: it has no crest, and the analysis "
                        "leaves it out.") + "</i>"
                # v0.1.122 — "force at head" is a lie for a type whose
                # profile is INTEGRATED from the crest: there the integral
                # is zero by definition, and reporting it as a capacity
                # reads as "this support does nothing".
                elif getattr(support_type_obj, "MEASURED_FROM_TOP", False):
                    Fmid = support_type_obj.force_at(
                        0.5 * length, length, reading.bond)
                    Fend = support_type_obj.force_at(
                        length, length, reading.bond)
                    tooltip += (
                        tr('<br><i>Force at midpoint:</i> {0:.1f} kN/m<br><i>Force at the foot:</i> {1:.1f} kN/m').format(Fmid, Fend)
                    )
                else:
                    F0 = support_type_obj.force_at(0, length, bond)
                    Fmid = support_type_obj.force_at(
                        0.5 * length, length, bond
                    )
                    tooltip += (
                        tr('<br><i>Force at head:</i> {0:.1f} kN/m<br><i>Force at midpoint:</i> {1:.1f} kN/m').format(F0, Fmid)
                    )
            except Exception:  # noqa: BLE001
                pass
            if bond_refused is not None:
                import html as _html
                tooltip += "<br><i>" + tr(
                    "This support cannot be priced (%s): the analysis "
                    "leaves it out.") % (_html.escape(bond_refused),) \
                    + "</i>"
            if bond_failed is not None:
                tooltip += "<br><i>" + tr(
                    "Bond profile could not be built (%s): the forces "
                    "above are the envelope at zero effective stress.") % (
                        bond_failed,) + "</i>"
        self.setToolTip(tooltip)

        self.setZValue(7.0)
        pen = QPen(QColor(self._draw_color), 2.5)
        pen.setCosmetic(True)
        self.setPen(pen)
        self.refresh()

    def refresh(self) -> None:
        import math as _m
        path = QPainterPath()
        h = self.support.head
        t = self.support.tail
        # Bolt body
        path.moveTo(h.x, h.y)
        path.lineTo(t.x, t.y)
        if not self._plates:
            self.setPath(path)
            return
        dx = t.x - h.x
        dy = t.y - h.y
        L = _m.hypot(dx, dy) or 1.0
        ux, uy = dx / L, dy / L
        nx, ny = -uy, ux

        # Face plate at head (perpendicular tick of length 6% of bolt L)
        plate = max(0.04 * L, 0.3)
        path.moveTo(h.x + plate * nx, h.y + plate * ny)
        path.lineTo(h.x - plate * nx, h.y - plate * ny)

        # Arrowhead at tail (small triangle pointing along the bolt axis)
        ah = max(0.05 * L, 0.4)  # arrowhead size
        # Tip is at the tail; barbs at 35° from the bolt direction
        cos_b = _m.cos(_m.radians(150))
        sin_b = _m.sin(_m.radians(150))
        # Rotate (ux, uy) by ±150° to get the two barbs
        bx1 = ux * cos_b - uy * sin_b
        by1 = ux * sin_b + uy * cos_b
        bx2 = ux * cos_b + uy * sin_b
        by2 = -ux * sin_b + uy * cos_b
        # Move pen to the tail, draw the two barbs
        path.moveTo(t.x, t.y)
        path.lineTo(t.x + ah * bx1, t.y + ah * by1)
        path.moveTo(t.x, t.y)
        path.lineTo(t.x + ah * bx2, t.y + ah * by2)
        self.setPath(path)


# ======================================================================
class SupportForceArrow(QGraphicsPathItem):
    """v0.1.15 — overlay arrow showing the force vector applied by a
    support on the critical slip surface.

    Drawn from the intersection point of the support with the slip
    surface, in the direction the force is applied (resolved by the
    LEM solver). Includes a magnitude label.

    The arrow length is scaled so that ``max_force`` maps to a
    pixel length of ``screen_max_px`` (passed externally).
    """

    def __init__(
        self,
        intersection_x: float,
        intersection_y: float,
        force_angle_rad: float,
        force_magnitude: float,
        is_active: bool = True,
        scene_unit_per_force: float = 0.05,
        parent: QGraphicsItem | None = None,
    ) -> None:
        super().__init__(parent)
        import math as _m
        # Arrow geometry
        L_arrow = max(force_magnitude * scene_unit_per_force, 0.5)
        dx = L_arrow * _m.cos(force_angle_rad)
        dy = L_arrow * _m.sin(force_angle_rad)
        path = QPainterPath()
        path.moveTo(intersection_x, intersection_y)
        path.lineTo(intersection_x + dx, intersection_y + dy)
        # Arrowhead
        ah = max(0.15 * L_arrow, 0.2)
        cos_b = _m.cos(_m.radians(150))
        sin_b = _m.sin(_m.radians(150))
        ux = dx / L_arrow if L_arrow > 0 else 1.0
        uy = dy / L_arrow if L_arrow > 0 else 0.0
        bx1 = ux * cos_b - uy * sin_b
        by1 = ux * sin_b + uy * cos_b
        bx2 = ux * cos_b + uy * sin_b
        by2 = -ux * sin_b + uy * cos_b
        tip_x = intersection_x + dx
        tip_y = intersection_y + dy
        path.moveTo(tip_x, tip_y)
        path.lineTo(tip_x + ah * bx1, tip_y + ah * by1)
        path.moveTo(tip_x, tip_y)
        path.lineTo(tip_x + ah * bx2, tip_y + ah * by2)
        self.setPath(path)

        color = QColor("#d62728") if is_active else QColor("#1f77b4")
        pen = QPen(color, 2.5)
        pen.setCosmetic(True)
        self.setPen(pen)
        self.setZValue(8.5)
        self.setToolTip(
            tr('<b>Support force</b><br>Magnitude: {0:.1f} kN/m<br>Angle: {1:.1f}°<br>Mode: {2}').format(force_magnitude, _m.degrees(force_angle_rad), tr('Active') if is_active else tr('Passive'))
        )


# ======================================================================
class SlipSurfaceItem(InkedPath):
    """Slip circle / non-circular surface with its FoS label.

    v0.1.12 — supports both ``type='circle'`` (SlipCircle) and
    ``type='polyline'`` (SlipSurface) representations. The polyline
    case is drawn directly from its ``vertices`` list.

    Visual states:
        - Critical (lowest FoS in the result set): bold red
        - Selected (clicked in the surface list): bold purple
        - Queried (v0.1.82): black, as in the reference; the ink of the
          theme over the dark paper (v0.1.644, D578), as the hover-preview
        - Hover-preview: dashed grey (lower z-order, transient)
        - Default: the legend colour of its factor of safety, or faint
          green when no colour function is supplied
    """

    def __init__(
        self,
        surface_dict: dict,
        fos: float,
        is_critical: bool = False,
        is_selected: bool = False,
        is_hover: bool = False,
        parent: QGraphicsItem | None = None,
        colour_fn=None,
        is_query: bool = False,
        colour_value=None,
    ) -> None:
        super().__init__(parent)
        self.surface_dict = surface_dict
        self.fos = fos
        self.is_critical = is_critical
        self.is_selected = is_selected
        self.is_hover = is_hover
        self.is_query = is_query

        path = QPainterPath()
        stype = surface_dict.get("type", "circle")
        if stype == "circle":
            xc = surface_dict["centre_x"]
            yc = surface_dict["centre_y"]
            r = surface_dict["radius"]
            xl = surface_dict.get("x_left")
            xr = surface_dict.get("x_right")
            # v0.1.82 — reverse-curvature tension cracks. The arc is cut
            # at the point of vertical tangency and a vertical segment
            # rises from there to the ground surface; drawing only the arc
            # left the surface visibly "stopping halfway" up the slope.
            cracks = {round(float(c[0]), 9): (float(c[1]), float(c[2]))
                      for c in surface_dict.get("tension_cracks", [])}
            if xl is not None and xr is not None:
                left_crack = cracks.get(round(float(xl), 9))
                if left_crack is not None:
                    path.moveTo(xl, left_crack[1])
                    path.lineTo(xl, left_crack[0])
                # v0.1.368 (D347) — the arc is asked of the core, whose rule
                # takes an end a few ulps outside the circle as ON it: a
                # circle centred at the crest's elevation meets the crest
                # with a vertical tangent, and its x_left lands just past R.
                # This loop skipped that first point (``disc < 0``), and the
                # path then started with a lineTo — which a QPainterPath
                # draws from (0, 0): the straight segment from the origin of
                # the demo slope to (20, 21) of the fifth interface test.
                from ogr_core.geometry.slip_circle import SlipCircle
                arc = SlipCircle(centre_x=xc, centre_y=yc, radius=r)
                started = left_crack is not None
                n = 60
                for i in range(n + 1):
                    x = xl + (xr - xl) * i / n
                    y = arc.base_y_at(x)
                    if y is None:
                        continue
                    if not started:
                        path.moveTo(x, y)
                        started = True
                    else:
                        path.lineTo(x, y)
                right_crack = cracks.get(round(float(xr), 9))
                if right_crack is not None:
                    path.lineTo(xr, right_crack[1])
        elif stype in ("polyline", "composite", "weak_layer"):
            # v0.1.12 — non-circular surface (SlipSurface).
            # to_dict() returns {"type": "polyline", "polyline": {...}}
            # where polyline is itself a Polyline.to_dict() with "vertices".
            #
            # v0.1.111 — and Composite Surfaces, which shares this branch
            # rather than the circular one above ON PURPOSE. A composite
            # carries a centre and a radius, so drawing it as an arc would
            # succeed and would be wrong: the arc is the surface only down
            # to the floor of the model, and below that the analysed
            # surface runs along the boundary. Its ``vertices`` are that
            # analysed surface, and this is the one place where the picture
            # and the number are made to agree.
            #
            # v0.1.252 (D251) — and a WEAK-LAYER surface, for the
            # composite's reason: its ``vertices`` are the surface as
            # analysed, base and joint stretches with every break. It fell
            # through every branch since v0.1.121 and was drawn as an empty
            # path, so the critical surface of a model with a weak layer
            # was not on the screen at all.
            verts = surface_dict.get("vertices")
            if not verts:
                pl = surface_dict.get("polyline", {})
                verts = pl.get("vertices", [])
            if len(verts) >= 2:
                # v0.1.109 — a tension crack truncates a non-circular
                # surface too, and the polyline it leaves ends ON the
                # crack line. Without the vertical wall the drawing stops
                # in mid-air, metres below the ground it came from, which
                # is exactly the mismatch between picture and number that
                # the circular branch above was given its own crack list
                # to avoid.
                cracks = {round(float(c[0]), 9): (float(c[1]), float(c[2]))
                          for c in surface_dict.get("tension_cracks", [])}
                first = True
                x = y = None
                for v in verts:
                    if isinstance(v, dict):
                        x, y = v["x"], v["y"]
                    elif isinstance(v, (list, tuple)):
                        x, y = v[0], v[1]
                    else:
                        x, y = v.x, v.y
                    if first:
                        crack = cracks.get(round(float(x), 9))
                        if crack is not None:
                            path.moveTo(x, crack[1])
                            path.lineTo(x, crack[0])
                        else:
                            path.moveTo(x, y)
                        first = False
                    else:
                        path.lineTo(x, y)
                if x is not None:
                    crack = cracks.get(round(float(x), 9))
                    if crack is not None:
                        path.lineTo(x, crack[1])
        self.setPath(path)

        # Pen selection by visual state.
        #
        # v0.1.82 — an ordinary surface is now drawn in the colour its
        # FACTOR OF SAFETY has in the legend, not a fixed green. Without
        # that, a screen full of Minimum Surfaces said only "here are some
        # surfaces"; with it, the reader can see which parts of the slope
        # the low factors of safety come from — which is the whole reason
        # the mode exists. Critical, queried and selected keep their own
        # identifying colours: those are answers to "which one is it?",
        # a different question from "how bad is it?".
        if is_critical:
            pen = QPen(QColor("#e63946"), 2.5)
        elif is_selected:
            pen = QPen(QColor("#9d4edd"), 2.5)  # purple per Samuel's request
        elif is_query:
            pen = QPen(QColor("#000000"), 2.0)
        elif is_hover:
            pen = QPen(QColor(80, 80, 80, 200), 1.6)
            pen.setStyle(Qt.PenStyle.DashLine)
        elif colour_fn is not None:
            try:
                # v0.1.500 (D438) -- on a Ky or Newmark run the colour is
                # the run's number (``colour_value``), the one the scale and
                # the centre map are drawn in; the factor otherwise
                colour = QColor(colour_fn(
                    fos if colour_value is None else colour_value))
            except Exception:  # noqa: BLE001
                colour = QColor(0, 150, 0, 120)
            pen = QPen(colour, 1.2)
        else:
            pen = QPen(QColor(0, 150, 0, 120), 1.2)
        pen.setCosmetic(True)
        self.setPen(pen)
        if (is_query or is_hover) and not (is_critical or is_selected):
            self.use_ink()
        # Z-order: hover < default < critical < query < selected (top)
        if is_selected:
            self.setZValue(9.5)
        elif is_query:
            self.setZValue(9.2)
        elif is_critical:
            self.setZValue(9.0)
        elif is_hover:
            self.setZValue(7.5)
        else:
            self.setZValue(8.5)
        # v0.1.152 (D56) — the invalid-surfaces overlay draws surfaces that
        # have NO factor of safety, and ``fos`` is None for them. The caller
        # overwrites this tooltip with the reason in that case; this is what
        # it says until then, and it must not be a formatted None.
        self.setToolTip(
            tr("Slip surface — FoS = %.3f") % fos if fos is not None
            else tr("Slip surface — no factor of safety"))


# ======================================================================
class SlipRadiiItem(InkedPath):
    """The two radial lines joining a slip centre to the surface ends.

    v0.1.82 — the reference draws these for the Global Minimum and for
    every Query, and they are not decoration: they are the handle. They
    show where the centre of rotation is relative to the mass, and they
    are the part of a Query the user can click on when the arc itself is
    buried under a hundred other surfaces.
    """

    def __init__(self, surface_dict: dict, colour: str = "#e63946",
                 width: float = 1.0, parent: QGraphicsItem | None = None,
                 ink: bool = False):
        super().__init__(parent)
        self.surface_dict = surface_dict
        path = QPainterPath()
        # v0.1.111 — a COMPOSITE too: it is a circular surface that was
        # clipped, it has the same centre of rotation, and the two radii to
        # its endpoints are drawn from the same arc. Its moment axis IS
        # this point, so leaving it undrawn would hide exactly what the
        # reader needs to judge the mechanism.
        #
        # v0.1.252 (D251) — and a weak-layer surface clipped from a circle
        # or a composite, for the same reason: its moment axis is its
        # base's (``WeakLayerSurface.moment_axis`` delegates), and its ends
        # are its base's ends. The circle is read from the base.
        circle = surface_dict
        if surface_dict.get("type") == "weak_layer":
            circle = surface_dict.get("base") or {}
        if circle.get("type", "circle") in ("circle", "composite") and all(
                circle.get(k) is not None
                for k in ("centre_x", "centre_y", "radius")):
            xc = circle["centre_x"]
            yc = circle["centre_y"]
            r = circle["radius"]
            # v0.1.368 (D347) — the core's rule for the arc, as in
            # SlipSurfaceItem: with ``disc < 0`` the radius to an end a few
            # ulps outside the circle (vertical tangent at the crest) was
            # not drawn at all
            from ogr_core.geometry.slip_circle import SlipCircle
            arc = SlipCircle(centre_x=xc, centre_y=yc, radius=r)
            for key in ("x_left", "x_right"):
                x = surface_dict.get(key)
                if x is None:
                    continue
                y = arc.base_y_at(x)
                if y is None:
                    continue
                path.moveTo(xc, yc)
                path.lineTo(x, y)
        self.setPath(path)
        pen = QPen(QColor(colour), width)
        pen.setCosmetic(True)
        self.setPen(pen)
        if ink:
            self.use_ink()
        self.setZValue(8.8)
