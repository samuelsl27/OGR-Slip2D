# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
CanvasView — the interactive 2D viewport (v0.2.0).

Interactive features:
    - Middle-mouse-button pan (always on, regardless of active tool)
    - Tool-mode system: SELECT, PAN (hand cursor drag), ZOOM_WINDOW
      (rubber-band rectangle), ZOOM_MOUSE (click-to-zoom centred on cursor)
    - Wheel zoom centred on cursor
    - Full set of display-option flags that control per-layer rendering

The Y axis is flipped (``scale(1, -1)``) so that positive Y points up,
matching the engineering convention.

Author: Samuel Sáez López
"""
from __future__ import annotations

import math
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Optional

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QCursor,
    QFont,
    QMouseEvent,
    QPainter,
    QPen,
    QTransform,
    QWheelEvent,
)
from PySide6.QtWidgets import (
    QGraphicsItem,
    QGraphicsRectItem,
    QGraphicsScene,
    QGraphicsView,
)

from ogr_core.geometry import BoundaryType, Vertex
from ogr_core.project import Project

from .graphics_items import (
    BoundaryItem,
    DistributedLoadItem,
    FocusItem,
    LineLoadItem,
    SlipRadiiItem,
    SlipSurfaceItem,
    SupportItem,
    VertexHandleItem,
)
from .snap_engine import SnapEngine, SnapSettings, nice_step
from ogr_gui.widgets.number_box import (
    cell_number,
    number_cell,
    number_columns,
)
from .tool_mode import ToolMode
from ogr_gui.i18n import tr  # noqa: E402

#: v0.1.503 (D442) -- the critical probabilistic surface of Interpret. An
#: orange, apart from the red of the critical surface, the purple of the
#: selected one, the black of a minimum and the blue of the water.
PROBABILISTIC_SURFACE_COLOUR = "#f77f00"

# The sheet the canvas shows with nothing open. One definition, because
# Zoom All and the scene rect both need it and they must not drift apart.
EMPTY_VIEW_RECT = QRectF(-5, -5, 60, 40)

# v0.1.168 (D101) — how far off the line through the first two points the
# third click must fall before three points count as a circle. In PIXELS
# and converted to model units at use, so the rule does not change meaning
# with the zoom (AGENTS.md: screen tolerances go in pixels). Two, because
# clicks are quantised to whole device pixels and the only value below one
# pixel is zero — the user would have no way to express anything in
# between; and because two is strictly below every hit tolerance in this
# file (8, 10 and 12 px), so a refused click can never be one the same
# canvas would have treated as a deliberate pick of something else.
_MIN_PERP_PX = 2.0


# ----------------------------------------------------------------------
# Helper — module-level distance function used by the hit-test methods
# ----------------------------------------------------------------------
def _point_segment_distance(
    px: float, py: float, ax: float, ay: float, bx: float, by: float
) -> float:
    """Shortest distance from (px, py) to segment [(ax, ay)-(bx, by)]."""
    dx, dy = bx - ax, by - ay
    if dx == 0 and dy == 0:
        return math.hypot(px - ax, py - ay)
    t = ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)
    t = max(0.0, min(1.0, t))
    cx, cy = ax + t * dx, ay + t * dy
    return math.hypot(px - cx, py - cy)


# ----------------------------------------------------------------------
def _region_to_item(region, material, number: int = 1):
    """Turn a :class:`MaterialRegion` into a QGraphicsPathItem; ``number``
    is the region's, from 1, in ``resolve_regions()``'s order."""
    from PySide6.QtGui import QPainterPath, QPolygonF
    from PySide6.QtWidgets import QGraphicsPathItem

    verts = region.polygon.vertices
    if len(verts) < 3:
        return None
    poly = QPolygonF([QPointF(v.x, v.y) for v in verts])
    path = QPainterPath()
    path.addPolygon(poly)
    path.closeSubpath()
    # v0.1.197 — a region around a lens has the lens as a HOLE; with the
    # odd-even rule each hole subpath is left unpainted, so the lens shows
    # its own colour instead of the surrounding region's laid over it.
    for hole in getattr(region, "holes", None) or ():
        if len(hole.vertices) >= 3:
            path.addPolygon(QPolygonF([QPointF(v.x, v.y)
                                       for v in hole.vertices]))
            path.closeSubpath()
    path.setFillRule(Qt.OddEvenFill)
    item = QGraphicsPathItem(path)
    if material is not None:
        color = QColor(material.color) if hasattr(material, "color") else QColor("#d4a373")
        color.setAlphaF(0.55)
        item.setBrush(QBrush(color))
        pen = QPen(color.darker(130), 0.6)
    else:
        grey = QColor(220, 220, 220, 110)
        item.setBrush(QBrush(grey))
        pen = QPen(QColor(170, 170, 170), 0.5)
    pen.setCosmetic(True)
    item.setPen(pen)
    item.setZValue(-1)
    # v0.1.418 (D355) -- the head of the data tip, so the two tips of one
    # region read alike: it was «Region / Material: … / Area: …» here
    from ogr_gui.data_tips import region_heading
    item.setToolTip(region_heading(material, number) + "\n"
                    + tr("area: {0:.2f} m²").format(region.area))
    return item


# ======================================================================

def _bg(grayscale: bool) -> str:
    """The canvas background of the active theme (v0.1.316, D301): it was
    #fafafa (#e8e8e8 in grayscale) whatever the theme."""
    from ogr_gui.themes import theme_color
    return theme_color("canvas_bg_gray" if grayscale else "canvas_bg")


def user_surface_refusal_text(exc) -> str:
    """Why a hand-drawn polyline is not a slip surface, in the user's
    language (v0.1.427, D357).

    ``exc`` is the ``NotASurface`` of the model's rule (``checked_points``);
    its ``kind`` says which rule failed, so the sentence is the true one and
    is translated, not the engine's English. The canvas says it before it
    lets a drawing go, and the window again for one that reaches it another
    way.
    """
    kind = getattr(exc, "kind", "not_advancing")
    if kind == "bad_vertex_data":
        return _vertex_data_refusal_text(exc)
    if kind in ("not_points", "not_finite"):
        return tr("Every vertex of a non-circular slip surface needs two "
                  "finite coordinates.")
    if kind == "too_few":
        return tr("A non-circular slip surface needs at least two vertices.")
    return tr("A non-circular slip surface has to advance in x from one end "
              "to the other, always in the same direction: no step back and "
              "no vertical segment.")


def _vertex_data_refusal_text(exc) -> str:
    """Why a datum of Sarma's method per vertex is refused, in the user's
    language (v0.1.465, D357): the ``reason`` and ``where`` of the core's
    ``NotASurface`` (``checked_vertex_data``), not its English sentence."""
    reason = getattr(exc, "reason", None)
    where = getattr(exc, "where", None)
    x, y = where if where is not None else (float("nan"), float("nan"))
    if reason == "not_a_vertex":
        return tr("({x:.6g}, {y:.6g}) is not an interior vertex of the "
                  "surface.").format(x=x, y=y)
    if reason == "twice":
        return tr("Two data for the vertex ({x:.6g}, {y:.6g}).").format(
            x=x, y=y)
    if reason == "angle":
        return tr("The angle at ({x:.6g}, {y:.6g}) must be a finite number "
                  "and not horizontal.").format(x=x, y=y)
    if reason == "pair":
        return tr("The face cohesion and friction angle at ({x:.6g}, "
                  "{y:.6g}) go together.").format(x=x, y=y)
    if reason == "strength":
        return tr("The face strength at ({x:.6g}, {y:.6g}) needs numbers "
                  "with c >= 0 and 0 <= φ < 90.").format(x=x, y=y)
    return tr("The per-vertex data are not a list of rows with the x and y "
              "of a vertex.")


@dataclass
class DisplayOptions:
    """Per-layer visibility and styling flags, bound to the Display
    Options dialog. Toggling an attribute triggers a canvas re-render.

    v0.1.640 (D566) -- every field is read by the canvas and has its control
    in the dialog, but ``show_supports`` and ``show_loads``: tests/
    test_display_options_v1640.py checks both. Ten controls did nothing."""

    # Boundaries
    show_external: bool = True
    show_material: bool = True
    show_water_table: bool = True
    show_fem_mesh: bool = True
    show_piezometric: bool = True
    show_tension_crack: bool = True
    show_weak_layer: bool = True
    show_anisotropic_surface: bool = True
    show_boundary_vertices: bool = True
    line_width: float = 1.5

    color_external: str = "#2c2c2c"
    color_material: str = "#8b4513"
    color_water_table: str = "#1e90ff"
    color_piezometric: str = "#4169e1"
    color_tension_crack: str = "#dc143c"
    color_weak_layer: str = "#6a5acd"
    color_anisotropic_surface: str = "#c71585"

    # Miscellaneous
    show_ruler: bool = True
    show_grid: bool = True
    grayscale: bool = False
    show_support_face_plates: bool = True
    show_coordinates_last_vertex: bool = False
    # v0.1.15 — visibility toggles for non-boundary entity types. Without a
    # control on purpose: a load or a support moves the factor of safety, and
    # a model that hides one reads as a model without it. They are for who
    # draws with this canvas from code.
    show_supports: bool = True
    show_loads: bool = True

    # Finite-element mesh (``show_fem_mesh`` is its edges)
    show_node_numbers: bool = False
    show_element_numbers: bool = False

    # Water / hydraulic overlays
    show_water_pressure_grid: bool = True       # its values, not its points
    show_ponded_water: bool = True
    ponded_water_fill: bool = False
    ponded_water_hatch: bool = True

    # Boundary conditions (FEM)
    show_boundary_conditions: bool = False
    show_boundary_condition_values: bool = False


# ======================================================================
#: The contours of a nodal field (v0.1.626, D570).
FIELD_Z = -0.5


class CanvasView(QGraphicsView):
    """Interactive 2D view over the geotechnical model."""

    cursor_moved = Signal(float, float)
    status_message = Signal(str)
    tool_mode_changed = Signal(object)

    # v0.1.2 — interactive editing signals
    boundary_drawn = Signal(object)
    boundary_clicked = Signal(int)
    vertex_moved = Signal(int, int, float, float)
    vertex_inserted = Signal(int, int, float, float)
    vertex_deleted = Signal(int, int)
    point_picked = Signal(float, float)
    # v0.1.8 — emitted after the user clicks two points (distributed loads)
    segment_picked = Signal(float, float, float, float)
    # v0.1.168 (D101) — emitted after the user clicks three points. Third
    # member of the family above: one click, two clicks, three. Six floats
    # and not a list, because every Signal(object) in this class carries a
    # single domain object and never a mutable container — a list crossing
    # a signal boundary would alias the very accumulator it came from. The
    # name is geometric on purpose: the canvas must not be named after
    # SlipCircle, which lives in ogr_slip2d and which this package has
    # never imported.
    three_points_picked = Signal(float, float, float, float, float, float)
    # v0.1.335 (D142a) — Add Surface (centre and radius): the centre and the
    # point on the circle, as coordinates, for the reason given above.
    centre_radius_picked = Signal(float, float, float, float)
    # ...and Enter instead of the second click: the centre already clicked,
    # or None, for whatever was not clicked to be typed.
    centre_radius_typed = Signal(object)
    # v0.1.198 — Change Slope Angle: (toe, crest) as INDICES of External
    # vertices, not coordinates: the feature works on the boundary's own
    # vertices, and an index cannot be a point that is not one.
    slope_vertices_picked = Signal(int, int)
    # v0.1.336 (D142b) — Scale and Rotate Boundary: the boundary clicked
    # first, as an index, and the pivot clicked after it
    boundary_base_picked = Signal(int, float, float)
    # v0.1.336 (D334) — the polyline Expand / Shrink draws: a Polyline, not
    # a Boundary, because it is not one (``boundary_drawn`` carried it only
    # when a reroute was in place, and none ever reached it)
    expand_shrink_drawn = Signal(object)
    # v0.1.427 (D357) -- a non-circular slip surface drawn by hand: a
    # Polyline, for the reason above; the window makes it a user surface
    user_surface_drawn = Signal(object)
    # v0.1.469 (D357) -- Sarma's face angles: (surface id, x, y, θ°) picked
    # with the mouse, (id, x, y) to be typed, (id, x, y) taken away, and the
    # actions of a user surface's vertex menu (action, id, x, y)
    # (object ids: a hand-edited file's id may be no string, and a Signal of
    # str refused it; the review of v0.1.469)
    sarma_angle_picked = Signal(object, float, float, float)
    sarma_angle_typed = Signal(object, float, float)
    sarma_angle_removed = Signal(object, float, float)
    user_vertex_action_requested = Signal(str, object, float, float)
    # v0.1.416 (D354) — an annotation drawn with clicks: its kind and its
    # points; the window stores it (an annotation is not a boundary)
    annotation_drawn = Signal(object, object)
    # v0.1.431 (D398) — the scene was cleared and drawn again
    # (``refresh_scene``). Every item kept outside the scene's own lists is
    # gone with it; whoever keeps one (Interpret's thrust line) draws it again
    # here instead of touching a dead wrapper later.
    scene_rebuilt = Signal()
    #: v0.1.624 (spec 012, RF-5) -- a note box of Interpret is being dragged:
    #: its key (``figure_notes``) and where its middle is, in the model
    #: v0.1.624 -- the scene is about to be read for paper, or no longer
    paper_changed = Signal(bool)
    note_dragged = Signal(object, float, float)
    #: v0.1.624 -- "snap", "ortho" or "osnap", ticked in the menu of a
    #: drawing: the word on the status bar said what it had said before
    snap_flag_changed = Signal(str, bool)
    #: v0.1.624 (spec 012, RF-4) -- the scale of the view changed, for what
    #: a window draws in metres with a size asked in pixels
    view_scaled = Signal()
    # v0.1.8 — load right-click action (action, kind, index)
    load_action_requested = Signal(str, str, int)
    # v0.1.9 — emitted on Move Boundary drag release (boundary_idx, dx, dy)
    boundary_dragged = Signal(int, float, float)
    # v0.1.9 — right-click on empty area / region (x, y, global_pos for menu)
    canvas_right_click_xy = Signal(float, float, object)
    # v0.1.9 — right-click context menu actions (action_name, target_idx)
    boundary_action_requested = Signal(str, int)
    vertex_action_requested = Signal(str, int, int)  # action, b_idx, v_idx
    # v0.1.14 — emitted when a support is left-clicked (Delete Support)
    support_clicked = Signal(int)        # index in project.supports
    # v0.1.14 — right-click on a support (action, support_idx)
    support_action_requested = Signal(str, int)
    # v0.1.513 (D456) — Support Force Diagram from a support's menu, on a
    # canvas without the model's edit menus (Interpret's): support_idx
    support_diagram_requested = Signal(int)

    # v0.1.12 — generic scene-coordinate signals for the Interpret window
    # (Query Slice Data, hover preview of slip surfaces over a grid).
    # These fire on every left click / mouse move when the canvas is in
    # SELECT mode and Interpret has connected to them.
    scene_clicked = Signal(float, float)
    scene_hovered = Signal(float, float)
    #: v0.1.420 (D360) -- an Esc that had nothing of the canvas's own to
    #: cancel. The canvas takes Esc whenever it has the focus, so a window
    #: whose own pick modes Esc should leave hears of it here.
    escape_pressed = Signal()

    # v0.1.3 — snap / drawing signals
    snap_changed = Signal(object)           # emits SnapResult
    drawing_state_changed = Signal(bool)    # True while a draw is in progress
    vertex_drag_finished = Signal(int, object)  # (boundary_idx, Boundary snapshot BEFORE drag)

    # v0.1.4 — raw canvas click (scene coords) emitted in ASSIGN_MATERIAL mode,
    # except on a weak layer, which goes by ``boundary_clicked`` (v0.1.630)
    canvas_click_xy = Signal(float, float)

    # ------------------------------------------------------------------
    def __init__(self, project: Project | None = None, parent=None) -> None:
        super().__init__(parent)
        self.setScene(QGraphicsScene(self))
        self.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        self.setDragMode(QGraphicsView.RubberBandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setMouseTracking(True)
        self.setBackgroundBrush(QBrush(QColor(_bg(False))))
        # v0.1.85 — the ruler is painted in viewport coordinates on top of
        # everything else. With the default MinimalViewportUpdate Qt
        # scrolls the already-painted pixels and repaints only the newly
        # exposed strip, so viewport-space text travels with the content
        # and the old copies stay: the axis labels ended up in stacked,
        # shifted columns across the middle of the drawing. Repainting the
        # whole viewport is what makes an overlay an overlay.
        self.setViewportUpdateMode(QGraphicsView.FullViewportUpdate)

        # Flip Y so positive Y is up (engineering convention)
        t = QTransform()
        t.scale(1.0, -1.0)
        self.setTransform(t)

        # State
        self.project: Project | None = None
        self._snap_settings = SnapSettings()
        self.snap_engine = SnapEngine(self._snap_settings)
        self.display_options = DisplayOptions()
        # v0.1.639 (D563) -- Interpret's Hide Geometry: of everything this
        # view knows how to draw, one slip surface (``alone``, an evaluation
        # or None) and what the window puts over it. Asked where the drawing
        # starts and not by each thing drawn, so one added tomorrow is
        # hidden too: the list of options it was turned off by left loads,
        # limits, focus objects, notes and the map of centres in the capture
        self.result_only = False
        self.alone = None
        #: v0.1.640 (D566) -- the numbers of the mesh drawn now
        self._mesh_numbers: list = []
        self._result_items: list = []
        #: v0.1.625 (spec 012, RF-9) -- the evaluations drawn
        self.drawn_surfaces: list = []
        # v0.1.327 (D322) — the boundary items of the scene, whose pointer
        # tolerance follows the zoom (``_view_scaled``)
        self._boundary_items: list = []
        self._focus_items: list = []
        # v0.1.327 (D323) — the result last drawn, and with what, to draw
        # it again when the model is redrawn. ``result_is_current`` is the
        # owner's word on whether it is still of this model: the main
        # window sets it; without it a redraw leaves the result off, as it
        # always did (Interpret redraws its own).
        self._shown_result = None
        self.result_is_current = None
        # v0.1.404 (D389) — the listener this canvas put on its project, to
        # take it off again (``set_project``, ``detach_project``)
        self._project_listener = None
        # v0.1.331 (D329a) — annotations drawn on THIS canvas only and never
        # stored: the dimensions Interpret leaves, which go with its window
        self.overlay_annotations: list = []
        self._dragged_note = None
        # v0.1.413 (D350) — the annotation items of the scene, built again
        # alone when the theme changes or a figure goes on white paper
        # (``_draw_annotations``), and whether they are drawn for paper
        self._annotation_items: list = []
        self._annotations_on_paper = False
        # v0.1.626 (D570) -- a nodal field contoured over the mesh: a
        # function that gives its shapes (``field_contours``), or None; and
        # whether the map of slip centres is painted, which it is not while
        # the colours on screen are of another quantity
        self.scalar_field_shapes = None
        self.centre_map_shown = True

        # Tool-mode / interaction
        self._tool_mode = ToolMode.SELECT
        self._panning = False
        self._pan_last_pos = QPointF()
        self._zw_rubber: Optional[QGraphicsRectItem] = None
        self._zw_start_scene: Optional[QPointF] = None

        # v0.1.2 — interactive drawing state
        self._draw_points: list[tuple[float, float]] = []
        # v0.1.198 — the toe picked by the first click of Change Slope
        # Angle; only trusted while ``_draw_points`` still holds its dot.
        self._slope_toe_idx: Optional[int] = None
        # v0.1.469 (D357) -- the vertex Set Sarma Face Angles picked, as
        # ``(surface id, x, y)``: never the object, which an undo replaces
        self._sarma_pick: Optional[tuple] = None
        self._sarma_ray = None
        self._sarma_context = None
        # Whether this canvas offers the vertex menu of a user surface: the
        # main window's, which connects ``user_vertex_action_requested``.
        # Interpret's canvas is a CanvasView too and listens to none of it
        # (the review of v0.1.469: its actions did nothing there).
        self.user_surface_menu = False
        # v0.1.513 (D456) -- and whether its context menus over a vertex, a
        # boundary, a support and a load offer the actions that EDIT the
        # model: the main window's, which connects their four signals. On
        # Interpret's canvas they opened, enabled, and did nothing (10
        # actions on the demo slope): a read-only view of results that may
        # be of an earlier model (D419) cannot edit it. Off, each menu keeps
        # its heading and offers only what reads: the vertex's coordinates
        # to the clipboard, a support's force diagram.
        self.model_edit_menus = False
        # v0.1.624 (D528) -- no tooltip of any kind over the canvas
        self.tips_off = False
        #: ``f(x, y)`` that sets the data tip of a point, asked when Qt asks
        #: for a tooltip and not on every move (v0.1.624); or None
        self.tip_source = None
        # v0.1.336 (D142b) — Scale / Rotate: the boundary clicked first and
        # its dashed ghost, until the pivot is clicked
        self._transform_target: Optional[int] = None
        # v0.1.431 (D398) — and the id of the boundary it pointed at: the
        # index alone is a guess once the model changed
        self._transform_target_id = None
        self._transform_ghost = None
        self._draw_preview_items: list = []
        # Vertex dragging
        self._dragging_vertex: Optional[tuple[int, int]] = None  # (boundary_idx, vertex_idx)
        # v0.1.9 — interactive boundary drag (click + hold + release)
        self._dragging_boundary: Optional[int] = None  # boundary index
        self._drag_boundary_origin: Optional[tuple[float, float]] = None
        # v0.1.312 (D307) — the preview of a boundary drag: a dashed copy
        # of the boundary that follows the mouse. The model is written
        # once, on release.
        self._drag_ghost = None
        self._drag_ghost_base = QPointF()
        self._vertex_drag_start_boundary = None  # pre-drag snapshot for undo

        # v0.1.3 — snap state for visual overlay
        self._last_snap = None
        self._last_cursor_scene: Optional[QPointF] = None

        # v0.1.4 — selection filter (set by MainWindow when changed)
        self.selection_filter = None

        if project is not None:
            self.set_project(project)

        # v0.1.15 — flag so the first real showEvent re-runs zoom_all
        # once the widget has a valid size (avoids the start-up render
        # glitch where fitInView ran against a 0×0 viewport).
        self._did_initial_fit = False

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        # The first time the canvas is actually shown it finally has a
        # real viewport size. Re-fit so the grid/ruler use a sane scale.
        if not getattr(self, "_did_initial_fit", False):
            self._did_initial_fit = True
            self.zoom_all()
            self.viewport().update()
        self._grow_scene_rect()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._grow_scene_rect()

    # ------------------------------------------------------------------
    # v0.1.85 — an unbounded canvas
    #
    # Panning moves the scroll bars, and the scroll bars can only travel
    # inside the scene rect. The scene rect was the model bounding box
    # plus half of itself, so at the zoom level that fits the model — the
    # one the program opens at — both scroll ranges were exhausted and the
    # drawing simply would not move. With no file open at all the rect was
    # a fixed (-5, -5, 60, 40) box and both ranges were literally zero, so
    # the very first thing a user does on a blank canvas, scroll to where
    # they want to start drawing, did nothing.
    #
    # The fix is not a bigger constant. The scene rect grows to keep a
    # full viewport of slack beyond the visible area in every direction,
    # so there is always somewhere to scroll to and the reachable area is
    # unbounded in practice. It only ever grows during navigation; Zoom
    # All resets it, which is what keeps the scroll bars meaningful.
    # ------------------------------------------------------------------
    def _visible_scene_rect(self) -> QRectF:
        """What the viewport currently shows, in scene coordinates."""
        vp = self.viewport().rect()
        if not vp.isValid() or vp.width() < 2 or vp.height() < 2:
            return QRectF()
        return self.mapToScene(vp).boundingRect()

    def _base_scene_rect(self) -> QRectF:
        """The scene rect to start from: the model, generously padded.

        With nothing open it is the same sheet Zoom All frames, so the two
        cannot drift apart.
        """
        if self.project is not None and self.project.boundaries:
            try:
                xmin, ymin, xmax, ymax = self.project.bounding_box()
                pad = max((xmax - xmin) * 0.5, (ymax - ymin) * 0.5, 10.0)
                return QRectF(xmin - pad, ymin - pad,
                              (xmax - xmin) + 2 * pad,
                              (ymax - ymin) + 2 * pad)
            except Exception:  # noqa: BLE001
                pass
        return QRectF(EMPTY_VIEW_RECT)

    # Both the scene rect and Zoom All use this when no project is open.
    # It is a starting view, not a fence: _grow_scene_rect extends past it
    # the moment the user scrolls.

    def _grow_scene_rect(self) -> None:
        """Keep a viewport of slack around what is on screen.

        Sets the rect on the VIEW, not on the scene. The two are different
        things and mixing them is a trap: once a view has its own scene
        rect it ignores the scene's, so a later ``scene().setSceneRect``
        looks like it works and changes nothing. That is exactly what made
        the first version of this code refuse to shrink back on Zoom All.
        """
        vis = self._visible_scene_rect()
        if vis.isEmpty():
            return
        need = vis.adjusted(-vis.width(), -vis.height(),
                            vis.width(), vis.height())
        cur = self.sceneRect()
        if cur.isEmpty():
            self.setSceneRect(need)
        elif not cur.contains(need):
            self.setSceneRect(cur.united(need))

    def _reset_scene_rect(self) -> None:
        """Shrink back to the model. Only Zoom All and a reload do this."""
        self.setSceneRect(self._base_scene_rect())
        self._grow_scene_rect()

    # ==================================================================
    # Public API
    # ==================================================================
    def set_project(self, project: Project) -> None:
        # v0.1.404 (D389) — off the previous project first: a canvas listened
        # to every project it was ever given, and the same one twice
        # refreshed it twice
        self._stop_listening()
        replaced = project is not self.project
        self.project = project
        # v0.1.327 (D323) — nothing of the previous project is drawn again:
        # not its result, and not the snap marker, which outlived File > New
        self._shown_result = None
        self._last_snap = None
        # v0.1.431 (D398) — nor what was half done on it: since this version
        # a drawing survives a redraw, and File > New, Open or an agent's
        # project_new would have carried it into the new project. The same
        # project handed again (a DXF import, Convert to Boundary) keeps it,
        # as a redraw does.
        if replaced:
            self._forget_interaction()
        self._project_listener = lambda evt: self.refresh_scene()
        project.add_listener(self._project_listener)
        self.refresh_scene()
        self.zoom_all()

    def detach_project(self) -> None:
        """Stop listening to the project and forget the result drawn
        (v0.1.404, D389): what a view that is closing calls. The project
        held the canvas of every Interpret window ever opened, and with it
        the result it showed, for the rest of the session."""
        self._stop_listening()
        self.alone = None
        self.display_search_result(None)

    def _stop_listening(self) -> None:
        cb, self._project_listener = self._project_listener, None
        project = getattr(self, "project", None)
        if cb is not None and project is not None:
            project.remove_listener(cb)

    def refresh(self) -> None:
        """Alias for :meth:`refresh_scene`.

        v0.1.17 — several MainWindow flows (material assignment, load
        editing, …) call ``canvas.refresh()``; without this alias those
        calls raised ``AttributeError`` inside Qt slots, silently
        aborting the rest of the handler (status messages, etc.).
        """
        self.refresh_scene()

    @property
    def snap_settings(self) -> SnapSettings:
        return self._snap_settings

    def set_display_options(self, opts: DisplayOptions) -> None:
        self.display_options = opts
        self.refresh_scene()

    # ----- Tool mode management ---------------------------------------
    @property
    def tool_mode(self) -> ToolMode:
        return self._tool_mode

    def set_tool_mode(self, mode: ToolMode) -> None:
        # Cancel any active rubber-band
        if self._zw_rubber is not None:
            self.scene().removeItem(self._zw_rubber)
            self._zw_rubber = None
            self._zw_start_scene = None

        # v0.1.312 (D307) — a boundary drag does not survive a change of
        # tool: it wrote nothing, so there is nothing to put back.
        self._cancel_boundary_drag()

        previous = self._tool_mode
        self._tool_mode = mode
        # v0.1.336 (D142b) — nor does the boundary a Scale / Rotate picked
        if mode is not previous:
            self._clear_transform_target()

        # v0.1.168 (D101) — a pending click does not survive a change of
        # tool. ``_draw_points`` is shared by every picking mode and
        # nothing used to empty it on the way out, so a single click left
        # over from Add Support or Pick Grid Rectangle became the FIRST of
        # the three points of a circle the user never placed. Guarded on
        # the mode actually changing: Pick Grid Rectangle can be re-armed
        # from a dialog that is still open, and a same-mode re-entry must
        # not become a hidden cancel.
        if mode is not previous and self._draw_points:
            self._draw_points = []
            self._clear_draw_preview()
        # v0.1.469 (D357) -- nor the vertex of Set Sarma Face Angles
        if mode is not previous and self._sarma_pick is not None:
            self._release_sarma_pick()
        # v0.1.327 (D323) — the snap marker belongs to the mode that snapped:
        # it stayed where a vertex had been dropped after the mode was left
        if mode is not previous and self._last_snap is not None:
            self._last_snap = None
            self.viewport().update()

        self.setDragMode(
            QGraphicsView.RubberBandDrag if mode == ToolMode.SELECT
            else QGraphicsView.NoDrag
        )
        shape = getattr(Qt, mode.cursor_name, Qt.ArrowCursor)
        self.viewport().setCursor(QCursor(shape))

        hint = mode.status_message
        if hint:
            # v0.1.168 (D101) — the hints reach the status bar untranslated
            # until here. ``tr`` takes a variable, so the AST scanner of
            # test_i18n_coverage_v141 cannot see these keys: the census
            # that keeps them honest lives in this version's test file.
            self.status_message.emit(tr(hint))
        self.tool_mode_changed.emit(mode)

    # ==================================================================
    # Scene refresh
    # ==================================================================
    def refresh_scene(self) -> None:
        """Redraw the model and, while it is still of this model, the result
        on it (v0.1.327, D323).

        A redraw clears the scene, results included. Every project event
        redraws, so undoing an edit gave back a result the panel showed as
        current and the canvas no longer drew; Display Options and the
        annotations, which leave the result current, cleared it too.
        """
        self._draw_model()
        shown, current = self._shown_result, self.result_is_current
        if shown is not None and current is not None and current():
            result, options = shown
            self.display_search_result(result, **options)
        # v0.1.431 (D398) — a drawing in progress survives the redraw: its
        # points were never touched, and its preview is drawn again
        if self._draw_points:
            self._update_draw_preview()
        # v0.1.469 -- the vertex Set Sarma Face Angles picked, while it is
        # still a vertex of its surface
        if self._sarma_pick is not None:
            if self._sarma_vertex_holds(self._sarma_pick):
                self._update_sarma_preview()
            else:
                self._release_sarma_pick()
        # and so does the boundary Scale / Rotate picked, with its ghost,
        # while it is still the boundary that was picked
        if self._transform_target is not None:
            if self._transform_target_holds():
                self._transform_ghost = self._make_drag_ghost(
                    self.project.boundaries[self._transform_target])
            else:
                self._clear_transform_target()
                self.status_message.emit(tr(
                    "The boundaries changed after the boundary was picked; "
                    "click it again, then the pivot."))
        self.scene_rebuilt.emit()

    def _draw_model(self) -> None:
        scene = self.scene()
        scene.clear()
        self._result_items.clear()
        self.drawn_surfaces = []
        self._boundary_items.clear()
        self._mesh_numbers = []
        self._focus_items.clear()
        self._annotation_items.clear()
        # v0.1.312 (D307) — cleared with the scene; a drag in progress
        # draws it again on its next move
        self._drag_ghost = None
        # v0.1.431 (D398) — and so are the preview of a drawing in progress
        # and the rubber band of a Zoom Window. Their Python wrappers outlived
        # the items, and the next move, click or change of tool touched one
        # and raised RuntimeError ("Internal C++ object already deleted"):
        # the list was never emptied, because emptying it raised first, so
        # every drawing tool raised for the rest of the session and the
        # drawing was lost. Any project event redraws (an agent's edit, an
        # undo), and so does Display Options. The drawing's points stay and
        # ``refresh_scene`` draws its preview again; a Zoom Window drag is
        # cancelled, as a change of tool cancels it.
        self._draw_preview_items.clear()
        self._zw_rubber = None
        self._zw_start_scene = None
        # the ghost of Scale / Rotate died too; ``refresh_scene`` draws it
        # again while its boundary is the one picked
        self._transform_ghost = None
        if self.project is None:
            return

        # v0.1.85 — the model rect is the FLOOR, not the ceiling: whatever
        # the user has panned to stays reachable, so a redraw does not
        # yank the view back over the model. Set on the VIEW; see
        # _grow_scene_rect for why that distinction matters.
        base = self._base_scene_rect()
        cur = self.sceneRect()
        self.setSceneRect(base if cur.isEmpty() else base.united(cur))
        self._grow_scene_rect()

        opts = self.display_options
        lw = opts.line_width

        # Background grayscale. v0.1.316 (D301) — and the theme: the model
        # keeps its colours, the paper under it follows the window
        self.setBackgroundBrush(QBrush(QColor(_bg(opts.grayscale))))

        if self.result_only:
            self.viewport().update()
            return

        # v0.1.6 — Material regions.
        # Regions emerge from the planar subdivision of
        # External ∪ Material Boundaries. Water Table, Piezometric Lines,
        # Tension Crack and Drawdown do NOT split regions — they are
        # overlays drawn on top. Material assignment is resolved from
        # the user's click history, with the first material of the
        # project as the default, which is what the reference does.
        if opts.show_material:
            try:
                regions = self.project.resolve_regions()
            except Exception:  # noqa: BLE001
                regions = []
            for number, region in enumerate(regions, start=1):
                mid = getattr(region, "material_id", None)
                mat = self.project.material_by_id(mid) if mid else None
                item = _region_to_item(region, mat, number)
                if item is not None:
                    scene.addItem(item)

        # v0.1.626 (D570) -- the field, over the materials (z -1) and under
        # everything that is drawn as a line
        if self.scalar_field_shapes is not None:
            from ..field_contours import shape_item
            for shape in self.scalar_field_shapes() or ():
                item = shape_item(shape)
                item.setZValue(FIELD_Z)
                scene.addItem(item)

        # Boundary outlines, with per-type visibility & colour override
        for b in self.project.boundaries:
            if not b.visible:
                continue
            if not self._type_visible(b.btype):
                continue
            override = self._color_for_type(b.btype)
            item = BoundaryItem(b)
            if override:
                pen = QPen(QColor(override), lw)
                pen.setCosmetic(True)
                item.setPen(pen)
            item.set_pick_tolerance(self._boundary_pick_tolerance())
            self._boundary_items.append(item)
            scene.addItem(item)
            if opts.show_boundary_vertices:
                for v in b.vertices:
                    scene.addItem(VertexHandleItem(v.x, v.y))

        # v0.1.7 — Tension Crack zone (vertical-line pattern, blue/gray)
        for tc in self.project.boundaries:
            if tc.btype != BoundaryType.TENSION_CRACK:
                continue
            if not self._type_visible(tc.btype):
                continue
            self._draw_tension_crack_pattern(scene, tc)

        # v0.1.61 — ponded water: the region between the ground and a
        # water surface drawn ABOVE it. The three display flags below have
        # existed since v0.1.23 and were read by nobody, so the checkbox
        # in Display Options did nothing at all.
        if getattr(opts, "show_ponded_water", True):
            self._draw_ponded_water(scene, opts)

        # v0.1.9 — letters W / P / D on water surfaces
        for b in self.project.boundaries:
            if not b.visible or not self._type_visible(b.btype):
                continue
            if b.btype == BoundaryType.WATER_TABLE:
                self._draw_water_surface_label(scene, b, "W", QColor("#0a72d4"))
            elif b.btype == BoundaryType.PIEZOMETRIC:
                self._draw_water_surface_label(scene, b, "P", QColor("#0a72d4"))
            elif b.btype == BoundaryType.DRAWDOWN:
                self._draw_water_surface_label(scene, b, "D", QColor("#0a72d4"))

        # v0.1.25 — FE mesh (seepage analysis): element edges drawn
        # thin and grey beneath everything else, so the model geometry
        # stays readable on top of the mesh.
        fem = getattr(self.project, "fem_mesh", None)
        if fem is not None and getattr(opts, "show_fem_mesh", True) \
                and fem.element_count:
            mpen = QPen(QColor(120, 140, 160, 170), 0)
            mpen.setCosmetic(True)
            drawn = set()
            for e in fem.elements:
                a, b, c = e.nodes
                for u, v in ((a, b), (b, c), (c, a)):
                    key = (u, v) if u < v else (v, u)
                    if key in drawn:
                        continue
                    drawn.add(key)
                    n1, n2 = fem.nodes[u], fem.nodes[v]
                    it = scene.addLine(n1.x, n1.y, n2.x, n2.y, mpen)
                    it.setZValue(-5)
        # v0.1.640 (D566) -- its numbers and the boundary conditions
        self._draw_mesh_labels(scene, fem, opts)

        # v0.1.23 — Water Pressure Grid points (blue markers + value)
        wpg = getattr(self.project, "water_pressure_grid", None)
        if wpg is not None and wpg.points:
            from PySide6.QtGui import QPolygonF
            pen = QPen(QColor("#0a72d4"), 0)
            pen.setCosmetic(True)
            brush = QBrush(QColor(30, 120, 220, 120))
            for (px, py, val) in wpg.points:
                tri = QPolygonF([
                    QPointF(px - 0.8, py + 0.9),
                    QPointF(px + 0.8, py + 0.9),
                    QPointF(px, py - 0.4),
                ])
                it = scene.addPolygon(tri, pen, brush)
                it.setZValue(18)
                if not opts.show_water_pressure_grid:
                    continue
                # v0.1.640 (D566) -- in pixels: in metres, the number of a
                # model of 5 m was larger than the model
                lbl = self._pixel_label(f"{val:g}", px, py, "#0a72d4")
                lbl.setZValue(18)
                scene.addItem(lbl)

        # v0.1.8 — Slip-circle search grid (user-defined or auto)
        self._draw_slip_search_grid(scene)

        # v0.1.146 — the Slope Limits (defect D50)
        self._draw_slope_limits(scene)

        # v0.1.157 — the slip surfaces the user defined by hand (defect D58)
        self._draw_user_surfaces(scene)

        # v0.1.604 — the focus objects that narrow the search (defect D514)
        self._draw_focus_objects(scene)

        # Loads. v0.1.639 (D563) -- ``show_loads`` was read by nobody
        distributed = self.project.distributed_loads if opts.show_loads else ()
        line_loads = self.project.line_loads if opts.show_loads else ()
        for load in distributed:
            scene.addItem(DistributedLoadItem(load))
        # v0.1.199 — a line load normal (or at an angle) to the boundary
        # points along the ground surface's frame, so the item is handed
        # the profile once per redraw.
        _ground = None
        _ext = self.project.external_boundary()
        if _ext is not None and line_loads:
            from ogr_core.geometry.ground import ground_surface
            _ground = ground_surface(_ext)
        for load in line_loads:
            scene.addItem(LineLoadItem(load, ground=_ground))

        # Supports — v0.1.15 honours DisplayOptions.show_supports
        if self.display_options.show_supports:
            from ogr_core.support import resolve_support_type
            for s in self.project.supports:
                # v0.1.149 — the set the ANALYSIS will use, resolved by
                # identity, labelled with the name the user gave it. A
                # ``{TYPE_ID: type}`` dictionary lived here and put the
                # last set of each class in every tooltip (D66).
                type_obj = resolve_support_type(self.project, s)
                from ogr_gui.labels import support_type_label
                display = (support_type_label(type_obj) if type_obj
                           is not None else s.type_id)
                scene.addItem(SupportItem(
                    s, display, support_type_obj=type_obj,
                    project=self.project,
                    plates=opts.show_support_face_plates))

        # v0.1.330 (D332) — the annotation layer, over the model: it was
        # stored, edited and shown or hidden, and drawn by nothing
        self._draw_annotations()

        self.viewport().update()

    # ------------------------------------------------------------------
    # v0.1.640 (D566) -- what Display Options offered and nothing drew
    @staticmethod
    def _pixel_label(text: str, x: float, y: float, colour: str):
        """``text`` beside a point of the model, in a size the zoom does not
        change."""
        from PySide6.QtGui import QFont
        from PySide6.QtWidgets import QGraphicsSimpleTextItem
        item = QGraphicsSimpleTextItem(text)
        font = QFont()
        font.setPointSizeF(8.0)
        item.setFont(font)
        item.setBrush(QBrush(QColor(colour)))
        item.setFlag(item.GraphicsItemFlag.ItemIgnoresTransformations, True)
        item.setTransform(QTransform.fromTranslate(
            6.0, -item.boundingRect().height() - 2.0))
        item.setPos(x, y)
        return item

    def _draw_mesh_labels(self, scene, mesh, opts) -> None:
        if mesh is None or not mesh.element_count:
            return
        from . import mesh_items as M
        if opts.show_node_numbers:
            self._mesh_numbers.append(M.node_numbers(mesh))
        if opts.show_element_numbers:
            self._mesh_numbers.append(M.element_numbers(mesh))
        for item in self._mesh_numbers:
            item.setZValue(16)
            scene.addItem(item)
        if opts.show_boundary_conditions or opts.show_boundary_condition_values:
            for item in M.condition_items(
                    self.project, marks=opts.show_boundary_conditions,
                    values=opts.show_boundary_condition_values):
                item.setZValue(17)
                scene.addItem(item)

    def mesh_numbers_note(self) -> Optional[str]:
        """What to say when none of the mesh numbers asked for has room at
        this zoom; None otherwise."""
        from .mesh_items import numbers_note
        return numbers_note(self._mesh_numbers, self._pixels_per_unit())

    def redraw_annotations(self) -> None:
        """The annotation layer again, on another window's word that it
        changed (v0.1.624, spec 012 RF-5)."""
        self._draw_annotations()

    def _draw_annotations(self) -> None:
        """Draw the annotation layer and this canvas's overlays again, and
        nothing else (v0.1.413, D350: a change of theme, and a figure on
        white paper, recolour them without redrawing the model)."""
        scene = self.scene()
        for item in self._annotation_items:
            try:
                if item.scene() is scene:
                    scene.removeItem(item)
            except RuntimeError:     # the scene was rebuilt: the item is gone
                pass
        self._annotation_items.clear()
        if self.project is None or self.result_only:
            return
        from .annotation_items import annotation_items
        for annotation in (list(self.project.annotations.ordered())
                           + list(self.overlay_annotations)):
            for item in annotation_items(
                    annotation, on_paper=self._annotations_on_paper):
                scene.addItem(item)
                self._annotation_items.append(item)

    @contextmanager
    def on_paper(self):
        """Draw the annotations with their stored colours for the block.

        v0.1.413 (D350) — Export Image and Print render the scene on white
        paper, so the ink the dark theme gives a default-coloured annotation
        would vanish there; the paper gets what the DXF and the PNG get.
        ``paper_changed`` is for who draws over this canvas in the colours
        of the theme (v0.1.624).
        """
        self._annotations_on_paper = True
        self._draw_annotations()
        self.paper_changed.emit(True)
        try:
            yield
        finally:
            self._annotations_on_paper = False
            self._draw_annotations()
            self.paper_changed.emit(False)

    def _type_visible(self, btype: BoundaryType) -> bool:
        opts = self.display_options
        return {
            BoundaryType.EXTERNAL: opts.show_external,
            BoundaryType.MATERIAL: opts.show_material,
            BoundaryType.WATER_TABLE: opts.show_water_table,
            BoundaryType.PIEZOMETRIC: opts.show_piezometric,
            BoundaryType.DRAWDOWN: True,
            BoundaryType.TENSION_CRACK: opts.show_tension_crack,
            BoundaryType.WEAK_LAYER: opts.show_weak_layer,
            BoundaryType.ANISOTROPIC_SURFACE:
                opts.show_anisotropic_surface,
        }.get(btype, True)

    def _color_for_type(self, btype: BoundaryType) -> Optional[str]:
        opts = self.display_options
        return {
            BoundaryType.EXTERNAL: opts.color_external,
            BoundaryType.MATERIAL: opts.color_material,
            BoundaryType.WATER_TABLE: opts.color_water_table,
            BoundaryType.PIEZOMETRIC: opts.color_piezometric,
            BoundaryType.TENSION_CRACK: opts.color_tension_crack,
            BoundaryType.WEAK_LAYER: opts.color_weak_layer,
            BoundaryType.ANISOTROPIC_SURFACE:
                opts.color_anisotropic_surface,
        }.get(btype)

    # ------------------------------------------------------------------
    def display_search_result(
        self,
        search_result,
        selected_id: str | None = None,
        hover_id: str | None = None,
        hover_surface_dict: dict | None = None,
        surface_mode: str = "minimum",
        fos_filter: tuple | None = None,
        query_ids=None,
        error_filter: str | None = None,
        invalid_reason_fn=None,
        extra_surface_dicts=None,
        probabilistic_surface_dict=None,
    ) -> None:
        """Render the search result on the canvas.

        v0.1.12 — supports selection and hover highlights:
            - ``selected_id``  → surface drawn in PURPLE (clicked in list)
            - ``hover_id``     → surface drawn dashed grey (transient)
            - ``hover_surface_dict`` → render an arbitrary surface for
              hover (used when previewing a grid centre's slip-circle
              that is not yet in top_n)
            - ``critical``     → drawn in RED (lowest FoS overall)

        v0.1.20 — ``surface_mode`` selects how many surfaces are drawn,
        mirroring the Interpret "Data" menu:
            - ``"global_min"`` → heatmap + the critical surface only
            - ``"minimum"``    → heatmap + the lowest-FoS surface AT EACH
                                 slip-centre grid point
            - ``"all"``        → heatmap + every valid surface

        v0.1.82 — three corrections, all of them to what the modes mean:

        * *Minimum Surfaces* used to be ``top_n(30)``, the thirty lowest
          factors of safety in the whole result. Those thirty come from a
          handful of neighbouring centres, so the picture said nothing
          about the rest of the grid. The documented meaning is one
          surface per grid centre — the minimum AT that centre — which is
          also what makes the surfaces and the contoured grid two views of
          the same numbers.
        * *All Surfaces* drew the lowest factors of safety FIRST, so every
          later, higher-FoS surface painted over them: the one thing the
          reader needs to see ended up underneath. Drawing runs from the
          highest factor of safety down, so the lowest are drawn last and
          stay visible.
        * Surfaces are coloured by their factor of safety through
          ``colour_fn`` instead of a single green, so the cloud carries
          information rather than just extent.

        ``fos_filter`` is the Filter Surfaces state: ``(lo, hi, limit)``,
        applied to *minimum* and *all*. The critical surface is never
        filtered away — losing the global minimum because a filter is
        active is how a reader ends up reading the wrong number.
        """
        # v0.1.327 (D323) — remembered, to be drawn again by refresh_scene
        self._shown_result = None if search_result is None else (
            search_result, dict(
                selected_id=selected_id, hover_id=hover_id,
                hover_surface_dict=hover_surface_dict,
                surface_mode=surface_mode, fos_filter=fos_filter,
                query_ids=query_ids, error_filter=error_filter,
                invalid_reason_fn=invalid_reason_fn,
                extra_surface_dicts=extra_surface_dicts,
                probabilistic_surface_dict=probabilistic_surface_dict))
        scene = self.scene()
        for item in self._result_items:
            if item.scene() is scene:
                scene.removeItem(item)
        self._result_items.clear()
        self.drawn_surfaces = []

        if search_result is None:
            return

        # v0.1.500 (D438) -- what the run reports, asked once for the whole
        # picture: the centre map, Minimum Surfaces and the colour of every
        # line are drawn in it (the Ky, the Newmark displacement, or the
        # factor), and asking it per surface walks ``critical`` each time
        from ogr_slip2d.reported import KY, NEWMARK, reported_caption
        caption = reported_caption(search_result)
        seismic = caption in (KY, NEWMARK)

        only = self.result_only
        if only:
            # v0.1.639 (D563) -- one surface, whatever the view was of
            error_filter = hover_surface_dict = None
            extra_surface_dicts = probabilistic_surface_dict = None

        # FoS heat-map of the centres grid, as the reference draws it
        if self.centre_map_shown and not only:
            self._draw_fos_heatmap(scene, search_result, caption)

        critical_id = None
        if search_result.critical:
            critical_id = search_result.critical.surface.to_dict().get("id")
        colour_fn = getattr(self, "_contour_colour_fn", None)

        # "Surfaces With Error Code" — a view of its own, not a filter on
        # top of the normal one: the reference shows ONLY the invalid
        # surfaces of the chosen kind, in purple, with the valid ones
        # hidden, because the question being asked is "what failed here",
        # not "how does this compare".
        if error_filter is not None and invalid_reason_fn is not None:
            self._draw_invalid_surfaces(scene, search_result, error_filter,
                                        invalid_reason_fn)
            self.viewport().update()
            return

        # Choose the set of surfaces to render according to the mode.
        if only:
            surfaces, surface_mode = [self.alone] if self.alone else [], ""
        elif surface_mode == "global_min":
            surfaces = [search_result.critical] if search_result.critical else []
        elif surface_mode == "all":
            surfaces = list(search_result.valid())
        else:  # "minimum" (default)
            surfaces = self._minimum_per_centre(search_result, caption)

        if surface_mode in ("minimum", "all"):
            surfaces = self._apply_fos_filter(surfaces, fos_filter,
                                              critical_id)

        # A Query is something the user deliberately singled out, so it
        # survives the display mode and the filter alike. Without this,
        # switching to Global Minimum silently erased it.
        query_ids = set(query_ids or ())
        if query_ids and not only:
            shown = {r.surface.to_dict().get("id") for r in surfaces}
            surfaces = surfaces + [
                r for r in search_result.valid()
                if r.surface.to_dict().get("id") in query_ids - shown]

        # Highest factor of safety first, so the lowest are drawn LAST and
        # remain visible under everything else.
        # v0.1.500 (D438) -- on a seismic run, in the run's order: the most
        # critical (the lowest Ky, the largest displacement) drawn last
        value_of = {}
        if seismic:
            from ogr_gui.reported_quantity import centre_value
            project = getattr(self, "project", None)
            for r in surfaces:
                value_of[id(r)] = centre_value(project, search_result, r,
                                               caption)
            sign = -1.0 if caption == KY else 1.0

            def _order(r):
                v = value_of.get(id(r))
                return (-math.inf if v is None else sign * v)
            surfaces = sorted(surfaces, key=_order)
        elif not only:          # an invalid one has no factor to sort by
            surfaces = sorted(surfaces, key=lambda r: -r.fos)
        self.last_surface_count = len(surfaces)
        self.drawn_surfaces = list(surfaces)

        faint = (surface_mode == "all")
        for r in surfaces:
            sd = r.surface.to_dict()
            sid = sd.get("id")
            is_crit = (sid == critical_id)
            is_sel = (selected_id is not None and sid == selected_id)
            is_qry = (sid in query_ids)
            is_hov = (
                hover_id is not None
                and sid == hover_id
                and not is_crit
                and not is_sel
            )
            item = SlipSurfaceItem(
                sd, r.fos,
                is_critical=is_crit,
                is_selected=is_sel,
                is_hover=is_hov,
                is_query=is_qry,
                colour_fn=colour_fn,
                colour_value=value_of.get(id(r)),
            )
            # In "all" mode the cloud is context, so it is drawn thin and
            # translucent — but it keeps its FoS colour, which is the
            # information the mode exists to show.
            if faint and not (is_crit or is_sel or is_qry):
                item.setOpacity(0.45)
                item.setZValue(1.0)
            scene.addItem(item)
            self._result_items.append(item)

        # Radial lines: the reference draws them for the Global Minimum
        # and for every Query. They locate the centre of rotation and give
        # a Query something clickable when the arc is buried.
        radii_for = [] if only else list(query_ids)
        if (search_result.critical is not None and critical_id is not None
                and not only):
            radii_for.append(critical_id)
        for r in surfaces:
            sd = r.surface.to_dict()
            if sd.get("id") not in radii_for:
                continue
            colour = "#e63946" if sd.get("id") == critical_id else "#000000"
            radii = SlipRadiiItem(sd, colour=colour)
            scene.addItem(radii)
            self._result_items.append(radii)

        # Hover preview for an arbitrary surface (e.g. a grid centre
        # whose circle is NOT among those drawn)
        # v0.1.126 — surfaces the window wants drawn that are not part of
        # the ordinary population: the several minima of a multimodal
        # search, and the per-sample global minima of an Overall Slope
        # run. They survive the display mode and the filter, like a
        # query, because the user asked for them by name.
        for sd in (extra_surface_dicts or ()):
            if not sd:
                continue
            item = SlipSurfaceItem(
                sd, sd.get("_fos", float("inf")),
                is_critical=False, is_selected=False, is_query=True,
            )
            scene.addItem(item)
            self._result_items.append(item)

        # v0.1.503 (D442) -- the critical probabilistic surface, which the
        # Interpret toggle only reported on the status bar since v0.1.37.
        # The stroke of the minima above (the owner's decision), in a colour
        # of its own: red is the critical surface, purple the selected one
        # and black a minimum or a query, and this is none of those.
        if probabilistic_surface_dict:
            item = SlipSurfaceItem(
                probabilistic_surface_dict, float("inf"),
                is_critical=False, is_selected=False, is_query=True,
            )
            pen = item.pen()
            pen.setColor(QColor(PROBABILISTIC_SURFACE_COLOUR))
            item.setPen(pen)
            item.setToolTip(tr("Critical probabilistic surface"))
            scene.addItem(item)
            self._result_items.append(item)

        if hover_surface_dict is not None:
            fos_h = hover_surface_dict.get("_hover_fos", float("inf"))
            preview = SlipSurfaceItem(
                hover_surface_dict, fos_h,
                is_critical=False, is_selected=False, is_hover=True,
            )
            scene.addItem(preview)
            self._result_items.append(preview)
            radii = SlipRadiiItem(hover_surface_dict, colour="#505050")
            scene.addItem(radii)
            self._result_items.append(radii)

        self.viewport().update()

    # ------------------------------------------------------------------
    def _draw_invalid_surfaces(self, scene, search_result, reason,
                               invalid_reason_fn) -> None:
        """Draw the invalid surfaces of one error code, in purple."""
        from ..core_messages import invalid_text
        drawn = 0
        for ev in search_result.evaluations:
            if invalid_reason_fn(ev) != reason:
                continue
            sd = ev.surface.to_dict()
            # A surface rejected before it was ever sliced has no
            # endpoints, so there is nothing to draw for it.
            if (sd.get("type") in ("circle", "composite")
                    and (sd.get("x_left") is None
                         or sd.get("x_right") is None)):
                continue
            # v0.1.152 (D56) — these are the INVALID surfaces, so most of
            # them have no factor of safety at all and ``ev.fos`` is None.
            # The item only stores it; what this overlay says is the
            # ``reason``, which goes on the tooltip below.
            item = SlipSurfaceItem(sd, ev.fos)
            pen = item.pen()
            pen.setColor(QColor("#7d3c98"))
            pen.setWidthF(1.4)
            item.setPen(pen)
            # v0.1.333 (D314) -- the surface's OWN reason, in the reader's
            # language; ``reason`` is the label of the group it is drawn in
            item.setToolTip(invalid_text(ev))
            scene.addItem(item)
            self._result_items.append(item)
            self.drawn_surfaces.append(ev)
            drawn += 1
        self.last_surface_count = drawn

    @staticmethod
    def _minimum_per_centre(search_result, caption=None) -> list:
        """The lowest-FoS surface at each slip-centre grid point.

        v0.1.500 (D438) -- or, on a Ky or Newmark run, the surface of each
        centre under what the run reports
        (``interpretation.critical_per_centre``: the lowest Ky, the largest
        displacement), as the report's figure draws it since D423. On a run
        of factors it is ``minimum_per_centre``, bit for bit.

        Non-circular results have no centres grid, so they fall back to
        every valid surface — which is what the reference does too: the
        Minimum Surfaces option is documented as applying to a circular
        Grid Search only.
        """
        # v0.1.201 — ``interpretation.minimum_per_centre``, which the agent
        # asks too.
        from ogr_slip2d.interpretation import critical_per_centre
        return critical_per_centre(search_result, caption)

    @staticmethod
    def _apply_fos_filter(surfaces: list, fos_filter, critical_id) -> list:
        """Filter by factor-of-safety range and/or by lowest-N.

        The critical surface always survives: a filter is a way of looking
        at the result, not a way of hiding its answer.
        """
        if not fos_filter:
            return surfaces
        lo, hi, limit = fos_filter
        kept = [r for r in surfaces
                if (lo is None or r.fos >= lo)
                and (hi is None or r.fos <= hi)]
        if limit:
            kept = sorted(kept, key=lambda r: r.fos)[:int(limit)]
        if critical_id is not None and not any(
                r.surface.to_dict().get("id") == critical_id for r in kept):
            crit = next((r for r in surfaces
                         if r.surface.to_dict().get("id") == critical_id),
                        None)
            if crit is not None:
                kept.append(crit)
        return kept

    # ==================================================================
    # v0.1.8 — FoS heatmap on the search grid
    # ==================================================================
    def _draw_fos_heatmap(self, scene, search_result, caption=None) -> None:
        """Draw a coloured grid showing min-FoS per grid centre.

        v0.1.500 (D438) -- on a Ky or Newmark run, the run's number of each
        centre instead (``critical_per_centre`` and ``centre_value``: the
        lowest Ky, the largest displacement in the project's unit), in the
        colours of the window's scale for that number. The fixed bands below
        are of a factor and mean nothing for a Ky: without the window's
        colour function (contours off) a seismic map is not painted.

        Colour scheme, as the reference draws it:
            FoS ≤ 1.0   → red
            1.0 < FoS ≤ 1.5 → orange
            1.5 < FoS ≤ 2.0 → yellow
            2.0 < FoS ≤ 3.0 → light green
            3.0 < FoS       → dark grey
        """
        from PySide6.QtGui import QBrush, QPen
        from PySide6.QtWidgets import QGraphicsRectItem

        valid = search_result.valid()
        if not valid:
            return

        from ogr_slip2d.reported import KY, NEWMARK, reported_caption
        if caption is None:
            caption = reported_caption(search_result)
        seismic = caption in (KY, NEWMARK)
        fn = getattr(self, "_contour_colour_fn", None)
        if seismic and fn is None:
            return

        # Group by (round(xc, 3), round(yc, 3)) → keep min FoS
        from collections import defaultdict
        bucket: dict[tuple[float, float], float] = defaultdict(
            lambda: float("inf")
        )
        if seismic:
            from ogr_gui.reported_quantity import centre_value
            from ogr_slip2d.interpretation import (critical_per_centre,
                                                   slip_centre)
            project = getattr(self, "project", None)
            for r in critical_per_centre(search_result, caption):
                centre = slip_centre(r.surface.to_dict())
                value = centre_value(project, search_result, r, caption)
                if centre is None or value is None:
                    continue
                bucket[(round(centre[0], 3), round(centre[1], 3))] = value
            valid = ()
        for r in valid:
            sd = r.surface.to_dict()
            cx = sd.get("centre_x") or sd.get("center_x")
            cy = sd.get("centre_y") or sd.get("center_y")
            if cx is None or cy is None:
                continue
            key = (round(cx, 3), round(cy, 3))
            if r.fos < bucket[key]:
                bucket[key] = r.fos

        if not bucket:
            return

        # Determine grid spacing from sorted unique x's and y's
        xs = sorted({k[0] for k in bucket.keys()})
        ys = sorted({k[1] for k in bucket.keys()})
        if len(xs) < 2 or len(ys) < 2:
            return
        # Use the median spacing for cell size (robust to gaps)
        def _med_diff(arr):
            diffs = [arr[i + 1] - arr[i] for i in range(len(arr) - 1) if arr[i + 1] > arr[i]]
            if not diffs:
                return 1.0
            diffs.sort()
            return diffs[len(diffs) // 2]
        cell_w = _med_diff(xs)
        cell_h = _med_diff(ys)

        # Paint each cell
        no_pen = QPen(Qt.NoPen)
        for (xc, yc), fos in bucket.items():
            # v0.1.50 — the colour function can be overridden by the
            # contour settings; falling back to the built-in convention
            # keeps every other caller working unchanged.
            fn = getattr(self, "_contour_colour_fn", None)
            color = QColor(fn(fos)) if fn is not None \
                else self._fos_to_color(fos)
            color.setAlpha(200)  # semi-transparent so the model shows
            rect = QGraphicsRectItem(
                xc - cell_w / 2,
                yc - cell_h / 2,
                cell_w,
                cell_h,
            )
            rect.setPen(no_pen)
            rect.setBrush(QBrush(color))
            rect.setZValue(0.5)  # behind the slip surface lines
            if caption == KY:
                tip = tr('Centre ({0:.2f}, {1:.2f}) — Ky = {2:.4f}').format(
                    xc, yc, fos)
            elif caption == NEWMARK:
                from ogr_gui.reported_quantity import centre_scale_title
                tip = tr('Centre ({0:.2f}, {1:.2f}) — {2} = {3:.3f}').format(
                    xc, yc, centre_scale_title(
                        getattr(self, "project", None), caption), fos)
            else:
                tip = tr('Centre ({0:.2f}, {1:.2f}) — FoS = {2:.3f}').format(
                    xc, yc, fos)
            rect.setToolTip(tip)
            scene.addItem(rect)
            self._result_items.append(rect)

    def set_contour_colour_fn(self, fn) -> None:
        """Override the value-to-colour mapping of the result heatmap.

        Set to None to restore the built-in convention.
        """
        self._contour_colour_fn = fn

    @staticmethod
    def _fos_to_color(fos: float):
        """Map an FoS to a colour using the reference's convention."""
        if fos <= 1.0:
            return QColor(220, 30, 30)        # red
        if fos <= 1.25:
            return QColor(240, 100, 40)       # red-orange
        if fos <= 1.5:
            return QColor(245, 160, 60)       # orange
        if fos <= 1.75:
            return QColor(245, 215, 80)       # yellow
        if fos <= 2.0:
            return QColor(200, 220, 100)      # yellow-green
        if fos <= 2.5:
            return QColor(140, 200, 100)      # green
        if fos <= 3.0:
            return QColor(100, 160, 100)      # dark green
        return QColor(110, 110, 120)          # dark gray (very stable)


    # ==================================================================
    # v0.1.469 (D357) -- the face angles of Sarma's method, by the mouse
    # ==================================================================
    def _user_polyline_points(self, up):
        """The checked points of a stored user surface, or None for one the
        rule refuses (a hand-edited file): it has no vertex to pick."""
        from ogr_core.geometry.user_polyline import checked_points
        try:
            return checked_points(up.points)
        except ValueError:
            return None

    def _pick_user_polyline_vertex(self, x: float, y: float,
                                   tolerance_px: float = 10.0):
        """``(surface id, vx, vy)`` of the INTERIOR vertex of a stored
        non-circular user surface nearest (x, y), within a tolerance in
        PIXELS (AGENTS.md), or None. An end has no face. The id and the
        coordinates, never the object: an undo puts copies in its place.

        Two surfaces sharing the vertex: the first in the list (the lowest
        number), which the status bar names; the vertex's menu has a part
        for each (the owner's decision, the review of v0.1.469).

        Honours the Selection Filter's «Slip surfaces», which nothing read
        before this version (the review of v0.1.469: a setting that did
        nothing)."""
        filt = self.selection_filter
        if filt is not None and not getattr(filt, "surfaces", True):
            return None
        polylines = getattr(self.project, "user_polylines", None) or ()
        px_per_unit = abs(self.transform().m11()) or 1.0
        tol = tolerance_px / px_per_unit
        best, best_d = None, float("inf")
        for up in polylines:
            pts = self._user_polyline_points(up)
            if pts is None:
                continue
            for vx, vy in pts[1:-1]:
                d = math.hypot(vx - x, vy - y)
                if d < best_d:
                    best, best_d = (up.id, vx, vy), d
        return best if best_d <= tol else None

    def _user_surfaces_at(self, x: float, y: float) -> list:
        """``[(surface id, vx, vy)]`` of every stored user surface with an
        interior vertex at (x, y), each matched as the rule matches (a
        billionth of that surface's width), in the list's order."""
        out = []
        for up in getattr(self.project, "user_polylines", None) or ():
            pts = self._user_polyline_points(up)
            if not pts:
                continue
            xs = [p[0] for p in pts]
            tol = 1e-9 * max(max(xs) - min(xs), 1e-300)
            for vx, vy in pts[1:-1]:
                if abs(vx - x) <= tol and abs(vy - y) <= tol:
                    out.append((up.id, vx, vy))
                    break
        return out

    def surface_number(self, pid) -> int:
        """The number a user surface is named by (1 for the first), or 0."""
        return next((i + 1 for i, up in enumerate(
            getattr(self.project, "user_polylines", None) or ())
            if up.id == pid), 0)

    def _vertex_datum_refusal(self, pid, x: float, y: float):
        """The rule's refusal of the datum stored at the vertex (x, y) of the
        surface ``pid`` (a hand-edited file, a script), or None."""
        from ogr_core.geometry.user_polyline import split_vertex_data
        up = self._user_polyline_by_id(pid)
        pts = self._user_polyline_points(up) if up is not None else None
        if not pts:
            return None
        _good, refused = split_vertex_data(pts, getattr(up, "vertex_data",
                                                        None))
        xs = [p[0] for p in pts]
        tol = 1e-9 * max(max(xs) - min(xs), 1e-300)
        for exc in refused:
            where = getattr(exc, "where", None)
            if where and abs(where[0] - x) <= tol and abs(where[1] - y) <= tol:
                return exc
        return None
    def _user_polyline_by_id(self, pid):
        return next((up for up in getattr(self.project, "user_polylines",
                                           None) or () if up.id == pid), None)

    def _sarma_vertex_holds(self, pick) -> bool:
        """Whether the vertex ``(id, x, y)`` is still an interior vertex of
        its surface: an edit, an undo or an agent between the two clicks can
        move it or take the surface away (D398's rule)."""
        if pick is None:
            return False
        pid, x, y = pick
        up = self._user_polyline_by_id(pid)
        pts = self._user_polyline_points(up) if up is not None else None
        if not pts:
            return False
        xs = [p[0] for p in pts]
        tol = 1e-9 * max(max(xs) - min(xs), 1e-300)
        return any(abs(vx - x) <= tol and abs(vy - y) <= tol
                   for vx, vy in pts[1:-1])

    def vertex_face_angle(self, pid, x: float, y: float):
        """The face angle given at the vertex ``(x, y)`` of the surface
        ``pid``, as the rule reads it (``split_vertex_data``), or None."""
        from ogr_core.geometry.user_polyline import split_vertex_data
        up = self._user_polyline_by_id(pid)
        pts = self._user_polyline_points(up) if up is not None else None
        if not pts:
            return None
        good, _bad = split_vertex_data(pts, getattr(up, "vertex_data", None))
        xs = [p[0] for p in pts]
        tol = 1e-9 * max(max(xs) - min(xs), 1e-300)
        for (vx, vy), datum in good.items():
            if abs(vx - x) <= tol and abs(vy - y) <= tol:
                return datum.get("angle")
        return None

    def begin_sarma_angle(self, pid, x: float, y: float) -> None:
        """Set Sarma Face Angles with the vertex ``(x, y)`` of the surface
        ``pid`` already picked: the vertex's context menu enters it so."""
        self.set_tool_mode(ToolMode.SET_SARMA_ANGLE)
        if self._sarma_vertex_holds((pid, x, y)):
            self._sarma_pick = (pid, x, y)
            self._update_sarma_preview()
            self.status_message.emit(self._picked_message(pid))

    def _picked_message(self, pid) -> str:
        return tr("Vertex picked on non-circular surface {0}: click the "
                  "direction of its face, or press Enter to type the angle; "
                  "Esc to let it go.").format(self.surface_number(pid))
    def _release_sarma_pick(self) -> None:
        self._sarma_pick = None
        self._clear_draw_preview()

    def _sarma_angle_toward(self, sx: float, sy: float):
        """θ in (0°, 180°), to a tenth of a degree, of the face from the
        picked vertex through the scene point (sx, sy), or None."""
        from ogr_slip2d.sarma.angles import upward_degrees
        if self._sarma_pick is None:
            return None
        _pid, x, y = self._sarma_pick
        return upward_degrees(sx - x, sy - y)

    def _update_sarma_preview(self, cursor=None) -> None:
        """The picked vertex as a dot and, with ``cursor``, the face it would
        get, dashed, up to where the method cuts it (``vertex_face``).

        Two PATH items (fewer items, fewer setter calls; D395 is excluded
        in ``pyproject.toml`` since v0.1.483, a path item does not avoid
        it), made with their pens when the vertex is
        picked or the scene redrawn; a move of the pointer only gives the
        ray its new path (the review of v0.1.469: the dot was made again,
        with its pen, on every move), on the ground the pick read once
        (``face_context``). Returns ``(θ, top)`` of the live face, or
        ``(None, None)``."""
        from PySide6.QtGui import QPainterPath
        from PySide6.QtWidgets import QGraphicsPathItem
        from ogr_slip2d.sarma.wedges import face_context, vertex_face
        if self._sarma_pick is None:
            self._clear_draw_preview()
            return None, None
        _pid, x, y = self._sarma_pick
        if cursor is None or not self._sarma_preview_alive():
            self._clear_draw_preview()
            scene = self.scene()
            r = 4.0 / (abs(self.transform().m11()) or 1.0)
            ring = QPainterPath()
            ring.addEllipse(QPointF(x, y), r, r)
            dot = QGraphicsPathItem(ring)
            dot.setPen(QPen(QColor("#c0392b"), 0, Qt.NoPen))
            dot.setBrush(QBrush(QColor("#c0392b")))
            dot.setZValue(10)
            scene.addItem(dot)
            ray = QGraphicsPathItem(QPainterPath())
            pen = QPen(QColor("#1e6fc5"), 1.5, Qt.DashLine)
            pen.setCosmetic(True)
            ray.setPen(pen)
            ray.setZValue(9)
            scene.addItem(ray)
            self._draw_preview_items.extend((dot, ray))
            self._sarma_ray = ray
            self._sarma_context = face_context(self.project)
        if cursor is None:
            return None, None
        theta = self._sarma_angle_toward(*cursor)
        if theta is None:
            self._sarma_ray.setPath(QPainterPath())
            return None, None
        _t, top = vertex_face(self.project, x, y, theta,
                              context=self._sarma_context)
        if top is None:
            # the face goes nowhere the method could cut: drawn to the
            # pointer's distance, so the user sees the direction refused
            reach = math.hypot(cursor[0] - x, cursor[1] - y)
            rad = math.radians(theta)
            end = (x + reach * math.cos(rad), y + reach * math.sin(rad))
        else:
            end = top
        path = QPainterPath()
        path.moveTo(x, y)
        path.lineTo(*end)
        self._sarma_ray.setPath(path)
        return theta, top

    def _sarma_preview_alive(self) -> bool:
        ray = getattr(self, "_sarma_ray", None)
        if ray is None or ray not in self._draw_preview_items:
            return False
        try:
            return ray.scene() is self.scene()
        except RuntimeError:     # the scene was rebuilt: the item is gone
            return False
    def _sarma_live_message(self, theta, top) -> str:
        if theta is None:
            return tr("A horizontal line is no face: point above or below "
                      "the vertex.")
        if top is None:
            return tr("Face angle {0:.1f}°: the face does not leave the "
                      "ground there, and the method would refuse the "
                      "surface.").format(theta)
        return tr("Face angle {0:.1f}°: click to set it, Enter to type it, "
                  "Esc to let the vertex go.").format(theta)

    def _sarma_press(self, event) -> None:
        """A left click in Set or Remove Sarma Face Angles."""
        scene_pt = self.mapToScene(event.position().toPoint())
        sx, sy = scene_pt.x(), scene_pt.y()
        mode = self._tool_mode
        if mode == ToolMode.REMOVE_SARMA_ANGLE:
            hit = self._pick_user_polyline_vertex(sx, sy)
            if hit is None:
                self.status_message.emit(tr(
                    "Click an interior vertex of a non-circular surface."))
                return
            if self.vertex_face_angle(*hit) is None:
                # a datum the rule refuses (a hand-edited file) is not "no
                # angle": its reason, and where to correct it
                why = self._vertex_datum_refusal(*hit)
                if why is not None:
                    self.status_message.emit(
                        user_surface_refusal_text(why) + " " + tr(
                            "Correct it in Surfaces -> Sarma Data per "
                            "Vertex..."))
                else:
                    self.status_message.emit(tr(
                        "That vertex has no face angle to remove."))
                return
            self.sarma_angle_removed.emit(*hit)
            return
        # Set: the vertex first
        if self._sarma_pick is None:
            hit = self._pick_user_polyline_vertex(sx, sy)
            if hit is None:
                self.status_message.emit(tr(
                    "Click an interior vertex of a non-circular surface."))
                return
            self._sarma_pick = hit
            self._update_sarma_preview()
            self.status_message.emit(self._picked_message(hit[0]))
            return
        # ... then the direction, the vertex being still where it was
        if not self._sarma_vertex_holds(self._sarma_pick):
            self._release_sarma_pick()
            self.status_message.emit(tr(
                "The surface changed after its vertex was picked; click the "
                "vertex again."))
            return
        theta = self._sarma_angle_toward(sx, sy)
        if theta is None:
            self.status_message.emit(self._sarma_live_message(None, None))
            return
        pid, x, y = self._sarma_pick
        # cleared BEFORE emitting, as the other pick modes do: the slot
        # rebuilds the scene
        self._release_sarma_pick()
        self.sarma_angle_picked.emit(pid, x, y, theta)
    def _show_user_vertex_context_menu(self, global_pos, hit) -> None:
        """Popup menu over an interior vertex of a non-circular user
        surface, where no boundary vertex is (v0.1.469)."""
        from PySide6.QtWidgets import QMenu
        menu = QMenu(self)
        self._add_user_vertex_actions(menu, hit)
        menu.exec(global_pos)

    def _add_user_vertex_actions(self, menu, hit) -> None:
        """The part of a vertex's menu that belongs to the non-circular user
        surfaces with an interior vertex there: for each, its header and
        four actions, on ``user_vertex_action_requested(action, id, x, y)``.
        One part per surface (the owner's decision, the review of v0.1.469:
        two candidate surfaces through problem 4's kink reached only the
        first)."""
        from PySide6.QtGui import QAction
        _pid, x, y = hit
        # what the Surfaces menu's actions ask (``refresh_action_
        # availability``): the data of Sarma's method belong to a
        # non-circular run
        try:
            from ogr_core.project.settings import SurfaceType
            circular = (self.project.settings.search.surface_type
                        == SurfaceType.CIRCULAR.value)
        except Exception:  # noqa: BLE001
            circular = True
        parts = self._user_surfaces_at(x, y) or [hit]
        for k, (pid, vx, vy) in enumerate(parts):
            if k:
                menu.addSeparator()
            info = QAction(tr("Vertex ({0:.3f}, {1:.3f}) of non-circular "
                              "surface {2}").format(
                                  vx, vy, self.surface_number(pid)), self)
            info.setEnabled(False)
            menu.addAction(info)
            menu.addSeparator()
            if circular:
                why = QAction(tr("Only available with Surface Options -> "
                                 "Surface Type = Non-Circular."), self)
                why.setEnabled(False)
                menu.addAction(why)
            has_angle = self.vertex_face_angle(pid, vx, vy) is not None
            for label, action_id in (
                ("Set Face Angle", "sarma_set"),
                ("Type Face Angle…", "sarma_type"),
                ("Remove Face Angle", "sarma_remove"),
                ("Sarma Data per Vertex...", "sarma_table"),
            ):
                a = QAction(tr(label), self)
                a.setEnabled(not circular and (has_angle
                                               or action_id != "sarma_remove"))
                a.triggered.connect(
                    lambda _checked=False, aid=action_id, p=pid, px=vx, py=vy:
                    self.user_vertex_action_requested.emit(aid, p, px, py)
                )
                menu.addAction(a)
    # ==================================================================
    # v0.1.9 — Vertex right-click context menu
    # ==================================================================
    def _show_vertex_context_menu(self, global_pos, hit,
                                  user_hit=None) -> None:
        """Popup menu over a vertex: Move / Insert before / Delete.

        v0.1.469 (D357, the owner's decision) -- with ``user_hit``, a vertex
        of a non-circular user surface at the same point (problem 4's kink
        is a vertex of the material contact too), its actions follow,
        after a separator: one menu with both parts."""
        from PySide6.QtWidgets import QMenu
        from PySide6.QtGui import QAction
        bi, vi = hit
        if not (0 <= bi < len(self.project.boundaries)):
            return
        b = self.project.boundaries[bi]
        if not (0 <= vi < len(b.polyline.vertices)):
            return
        v = b.polyline.vertices[vi]

        menu = QMenu(self)
        info = QAction(
            tr('Vertex {0}/{1} — ({2:.3f}, {3:.3f})').format(vi + 1, len(b.polyline.vertices), v.x, v.y), self,
        )
        info.setEnabled(False)
        menu.addAction(info)
        menu.addSeparator()

        # v0.1.513 (D456) -- without the edit menus, only what reads
        if not self.model_edit_menus:
            a = QAction(tr("Copy Coordinates"), self)
            a.triggered.connect(
                lambda _checked=False, x=v.x, y=v.y:
                self._copy_coordinates(x, y))
            menu.addAction(a)
            menu.exec(global_pos)
            return

        # v0.1.321 (D300) — the labels of the context menus below are
        # English in their tables and go through tr() where shown.
        for label, action_id in (
            ("Move Vertex", "move"),
            ("Insert Vertex (after)", "insert"),
            ("Edit Coordinates…", "edit_coords"),
            ("Delete Vertex", "delete"),
        ):
            a = QAction(tr(label), self)
            a.triggered.connect(
                lambda _checked=False, aid=action_id:
                self.vertex_action_requested.emit(aid, bi, vi)
            )
            menu.addAction(a)
        if user_hit is not None:
            menu.addSeparator()
            self._add_user_vertex_actions(menu, user_hit)
        menu.exec(global_pos)

    def _copy_coordinates(self, x: float, y: float) -> None:
        """v0.1.513 (D456) -- ``x<TAB>y`` to the clipboard, at full precision
        (``repr`` is the shortest text that reads back the same double: the
        heading's three decimals would lose what a coordinate carries), so
        that a spreadsheet takes it as two cells."""
        from PySide6.QtWidgets import QApplication
        clipboard = QApplication.clipboard()
        if clipboard is None:
            return
        clipboard.setText(f"{x!r}\t{y!r}")
        self.status_message.emit(
            tr("Coordinates copied: ({0}, {1}).").format(repr(x), repr(y)))

    # ==================================================================
    # v0.1.9 — Boundary (line) right-click context menu
    # ==================================================================
    def _show_boundary_context_menu(self, global_pos, bidx: int) -> None:
        """Popup menu over a boundary line."""
        from PySide6.QtWidgets import QMenu
        from PySide6.QtGui import QAction
        if not (0 <= bidx < len(self.project.boundaries)):
            return
        b = self.project.boundaries[bidx]

        menu = QMenu(self)
        # v0.1.432 (D399) -- the name after the type only when the user gave
        # one: the default is the type's English name
        from ogr_gui.labels import boundary_heading
        info = QAction(boundary_heading(b), self)
        info.setEnabled(False)
        menu.addAction(info)
        # v0.1.513 (D456) -- without the edit menus, the heading alone: every
        # action below edits the model
        if not self.model_edit_menus:
            menu.exec(global_pos)
            return
        menu.addSeparator()

        # Common actions
        common_actions = [
            ("Move Boundary", "move_boundary"),
            ("Edit Coordinates…", "edit_coords"),
            ("Convert Boundary…", "convert"),
            ("Delete Boundary", "delete"),
        ]
        for label, aid in common_actions:
            a = QAction(tr(label), self)
            a.triggered.connect(
                lambda _c=False, aid=aid: self.boundary_action_requested.emit(aid, bidx)
            )
            menu.addAction(a)

        # Type-specific extras
        if b.btype == BoundaryType.TENSION_CRACK:
            menu.addSeparator()
            a = QAction(tr("Define Tension Crack…"), self)
            a.triggered.connect(
                lambda _c=False: self.boundary_action_requested.emit(
                    "define_tension_crack", bidx,
                )
            )
            menu.addAction(a)
        elif b.btype == BoundaryType.BLOCK_SEARCH_OBJECT:
            # v0.1.232 (D109) — its kind, and for a Polyline how its two
            # points are generated.
            menu.addSeparator()
            a = QAction(tr("Block Search Object..."), self)
            a.triggered.connect(
                lambda _c=False: self.boundary_action_requested.emit(
                    "block_object_props", bidx,
                )
            )
            menu.addAction(a)
        elif b.btype == BoundaryType.EXTERNAL:
            menu.addSeparator()
            for label, aid in (
                ("Expand / Shrink…", "expand_shrink"),
                ("Change Slope Angle…", "change_slope"),
            ):
                a = QAction(tr(label), self)
                a.triggered.connect(
                    lambda _c=False, aid=aid: self.boundary_action_requested.emit(aid, bidx)
                )
                menu.addAction(a)

        menu.exec(global_pos)

    # ==================================================================
    # v0.1.15 — Support right-click context menu
    # ==================================================================
    def _show_support_context_menu(self, global_pos, sidx: int) -> None:
        """Popup over a support: Properties / Stretch / Convert / Delete."""
        from PySide6.QtWidgets import QMenu
        from PySide6.QtGui import QAction

        if sidx < 0 or sidx >= len(self.project.supports):
            return
        s = self.project.supports[sidx]
        menu = QMenu(self)
        from ogr_core.support import resolve_support_type
        st = resolve_support_type(self.project, s)
        from ogr_gui.labels import support_type_label
        type_name = support_type_label(st) if st is not None else s.type_id

        # v0.1.433 (D411) -- a default name in the interface's language
        from ogr_gui.labels import support_name
        info = QAction(tr('Support — {0}').format(
            support_name(s, st) or type_name), self)
        info.setEnabled(False)
        menu.addAction(info)
        menu.addSeparator()

        # v0.1.513 (D456) -- without the edit menus, the diagram that reads
        # this support (Interpret's Support Force Diagram, on this one)
        if not self.model_edit_menus:
            a = QAction(tr("Support Force Diagram..."), self)
            a.triggered.connect(
                lambda _c=False: self.support_diagram_requested.emit(sidx))
            menu.addAction(a)
            menu.exec(global_pos)
            return

        for label, aid in (
            ("Properties…", "support_properties"),
            ("Stretch", "support_stretch"),
            ("Modify Pattern…", "support_modify_pattern"),
            ("Delete", "support_delete"),
        ):
            a = QAction(tr(label), self)
            a.triggered.connect(
                lambda _c=False, aid=aid: self.support_action_requested.emit(
                    aid, sidx,
                )
            )
            menu.addAction(a)

        menu.exec(global_pos)

    # ==================================================================
    # v0.1.8 — Load right-click context menu
    # ==================================================================
    def _show_load_context_menu(self, global_pos, hit) -> None:
        """Popup menu over a load (Modify / Delete)."""
        from PySide6.QtWidgets import QMenu
        from PySide6.QtGui import QAction

        kind, idx = hit
        menu = QMenu(self)
        if kind == "distributed":
            load = self.project.distributed_loads[idx]
            # v0.1.436 (D415, the owner's decision in its review) -- a load
            # that varies along it by its two ends
            from ogr_core.naming import load_end_magnitude
            end = load_end_magnitude(load)
            label = (tr('Distributed Load — {0:.1f} kN/m²').format(
                load.magnitude_1) if end is None else
                tr('Distributed Load — {0:.1f}–{1:.1f} kN/m²').format(
                    load.magnitude_1, end))
        else:
            load = self.project.line_loads[idx]
            label = tr('Line Load — {0:.1f} kN/m').format(load.magnitude)

        info = QAction(label, self)
        info.setEnabled(False)
        menu.addAction(info)
        # v0.1.513 (D456) -- without the edit menus, the heading alone
        if not self.model_edit_menus:
            menu.exec(global_pos)
            return
        menu.addSeparator()

        act_modify = QAction(tr("Modify…"), self)
        act_modify.triggered.connect(
            lambda: self.load_action_requested.emit("modify", kind, idx)
        )
        menu.addAction(act_modify)

        act_delete = QAction(tr("Delete"), self)
        act_delete.triggered.connect(
            lambda: self.load_action_requested.emit("delete", kind, idx)
        )
        menu.addAction(act_delete)
        menu.exec(global_pos)

    # ==================================================================
    # v0.1.4 — Right-click drawing context menu
    # ==================================================================
    def _show_drawing_context_menu(self, global_pos) -> None:
        """Popup menu shown while the user is drawing a boundary."""
        from PySide6.QtWidgets import QMenu
        from PySide6.QtGui import QAction

        menu = QMenu(self)
        mode = self._tool_mode
        can_close = (
            mode.draws_closed_polygon and len(self._draw_points) >= 3
        )
        can_finish = len(self._draw_points) >= 2
        can_undo = bool(self._draw_points)

        act_done = QAction(tr("Done"), self)
        act_done.setEnabled(can_finish)
        act_done.triggered.connect(lambda: self._finish_drawing())
        menu.addAction(act_done)

        act_close = QAction(tr("Close Boundary"), self)
        act_close.setEnabled(can_close)
        act_close.triggered.connect(
            lambda: self._finish_drawing(force_close=True)
        )
        menu.addAction(act_close)

        act_undo = QAction(tr("Undo last vertex"), self)
        act_undo.setEnabled(can_undo)
        act_undo.triggered.connect(self._undo_last_point)
        menu.addAction(act_undo)

        menu.addSeparator()

        # Snap toggles (show tick if active)
        s = self.snap_settings
        for label, attr in [("Snap", "snap"), ("Ortho", "ortho"),
                            ("OSnap", "osnap")]:
            a = QAction(tr(label), self)
            a.setCheckable(True)
            a.setChecked(getattr(s, attr))

            def _toggler(checked: bool, name=attr) -> None:
                setattr(self.snap_settings, name, checked)
                self.snap_flag_changed.emit(name, checked)
                self.viewport().update()

            a.toggled.connect(_toggler)
            menu.addAction(a)

        menu.addSeparator()

        act_coords = QAction(tr("Coordinate Table..."), self)
        act_coords.triggered.connect(self._show_coord_table_dialog)
        menu.addAction(act_coords)

        menu.addSeparator()

        act_cancel = QAction(tr("Cancel"), self)
        act_cancel.triggered.connect(self._cancel_drawing)
        menu.addAction(act_cancel)

        menu.exec(global_pos)

    def _undo_last_point(self) -> None:
        if self._draw_points:
            self._draw_points.pop()
            self._update_draw_preview(
                live_cursor=(self._last_cursor_scene.x(),
                              self._last_cursor_scene.y())
                if self._last_cursor_scene is not None else None
            )
            self.viewport().update()

    def _show_coord_table_dialog(self) -> None:
        """Open the spreadsheet coord editor against the in-progress draw."""
        from PySide6.QtWidgets import (
            QDialog, QDialogButtonBox, QHBoxLayout, QHeaderView,
            QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout,
        )

        dlg = QDialog(self)
        dlg.setWindowTitle(tr("Vertex Coordinate Table"))
        dlg.resize(340, 400)
        root = QVBoxLayout(dlg)

        table = QTableWidget(len(self._draw_points), 2)
        number_columns(table, 0, 1)
        table.setHorizontalHeaderLabels(["X", "Y"])
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        for r, (x, y) in enumerate(self._draw_points):
            # v0.1.617 (D559) -- kept whole: a point snapped to a vertex
            # came back up to 5e-5 away from it
            table.setItem(r, 0, number_cell(x, f"{x:.4f}"))
            table.setItem(r, 1, number_cell(y, f"{y:.4f}"))
        root.addWidget(table, 1)

        row_btns = QHBoxLayout()
        btn_add = QPushButton(tr("Add Row"))
        btn_del = QPushButton(tr("Delete Row"))
        def _add():
            r = table.currentRow()
            r = r + 1 if r >= 0 else table.rowCount()
            table.insertRow(r)
            table.setItem(r, 0, QTableWidgetItem("0.0000"))
            table.setItem(r, 1, QTableWidgetItem("0.0000"))
        def _del():
            r = table.currentRow()
            if r >= 0:
                table.removeRow(r)
        btn_add.clicked.connect(_add)
        btn_del.clicked.connect(_del)
        row_btns.addWidget(btn_add)
        row_btns.addWidget(btn_del)
        row_btns.addStretch(1)
        root.addLayout(row_btns)

        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.accepted.connect(dlg.accept)
        btns.rejected.connect(dlg.reject)
        root.addWidget(btns)

        if dlg.exec() != QDialog.Accepted:
            return
        new_pts: list[tuple[float, float]] = []
        for r in range(table.rowCount()):
            try:
                x = cell_number(table.item(r, 0))
                y = cell_number(table.item(r, 1))
            except ValueError:
                continue
            new_pts.append((x, y))
        self._draw_points = new_pts
        self._update_draw_preview()
        self.viewport().update()

    # ==================================================================
    # v0.1.3 — Public API for manual-coordinate input
    # ==================================================================
    def add_manual_point(self, x: float, y: float) -> bool:
        """Add (x, y) to the in-progress drawing, or no-op.

        Called by the status-bar coordinate input field. Returns True
        if the point was added (a drawing mode was active), else False.
        """
        if not self._tool_mode.collects_points:
            return False
        self._draw_points.append((x, y))
        self._update_draw_preview()
        self._finish_if_complete()
        return True

    def _finish_if_complete(self) -> None:
        """Finish a drawing that is complete by definition.

        v0.1.232 (D109) — a Block Search Point after one click and a Block
        Search Line after two: waiting for Enter would only let the user
        draw an object that is not one.
        """
        need = self._tool_mode.points_to_finish
        if need and len(self._draw_points) >= need:
            self._finish_drawing()

    def is_drawing(self) -> bool:
        return bool(self._draw_points) and self._tool_mode.collects_points

    # ==================================================================
    # v0.1.2 — interactive drawing / picking helpers
    # ==================================================================
    def _snap_point(self, scene_pt: QPointF):
        """Resolve the cursor through the full snap engine.

        Returns a (QPointF, SnapResult) tuple. The engine already handles
        vertex / line / grid / ortho / osnap. We also cache the snap
        result so that :meth:`drawForeground` can render the glyph.

        v0.1.4: the in-progress polyline (``_draw_points``) is also
        passed as a pseudo-boundary so the user can snap to their own
        vertices while drawing — critical for closing polygons exactly.
        """
        from PySide6.QtCore import QPointF as _QP
        from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex

        # Set the reference point for ortho
        if self._draw_points and self._tool_mode.collects_points:
            lx, ly = self._draw_points[-1]
            self.snap_engine.set_reference(Vertex(lx, ly))
        else:
            self.snap_engine.set_reference(None)

        # Keep grid spacing aligned with what the user sees
        ppu = self._pixels_per_unit()
        if ppu > 0:
            step = nice_step(60.0 / ppu)
            self.snap_engine.settings.grid_h = step
            self.snap_engine.settings.grid_v = step

        cursor_v = Vertex(scene_pt.x(), scene_pt.y())
        boundaries = list(self.project.boundaries) if self.project else []

        # v0.1.4 — include in-progress draw points as a pseudo-boundary
        if self._draw_points:
            draft_verts = [Vertex(x, y) for (x, y) in self._draw_points]
            draft_pline = Polyline(vertices=draft_verts, closed=False)
            draft_b = Boundary(polyline=draft_pline,
                                btype=BoundaryType.EXTERNAL)
            boundaries = boundaries + [draft_b]

        result = self.snap_engine.resolve(cursor_v, boundaries, ppu)
        self._last_snap = result
        self.snap_changed.emit(result)

        return _QP(result.point.x, result.point.y), result

    def _snap_xy(self, scene_pt: QPointF) -> QPointF:
        """Convenience wrapper that returns only the snapped QPointF."""
        p, _ = self._snap_point(scene_pt)
        return p

    def _finish_drawing(self, *, force_close: bool = False) -> None:
        """Build a Boundary from the collected draw points and emit.

        When ``force_close=True`` or the drawing mode requires a closed
        polygon (External / Material), the first and last point are
        ensured to be distinct and the polyline is flagged closed.
        """
        mode = self._tool_mode
        # v0.1.416 (D354) — an annotation is delivered on its own signal and
        # the mode is left, as the Expand / Shrink polyline is. Too few
        # points to be one: said, and the drawing stays.
        kind = mode.annotation_kind_drawn
        if kind is not None:
            need = mode.annotation_min_points
            if not self._draw_points:
                self._cancel_drawing()
                return
            if len(self._draw_points) < need:
                self.status_message.emit(
                    tr("This shape needs %d point(s).") % need)
                return
            points = list(self._draw_points)
            self._draw_points = []
            self._clear_draw_preview()
            self._last_snap = None
            self.set_tool_mode(ToolMode.SELECT)
            self.viewport().update()
            self.annotation_drawn.emit(kind, points)
            return
        # v0.1.232 (D109) — a Block Search Point is the one boundary made of
        # a single vertex; everything else needs two.
        if len(self._draw_points) < (1 if mode.points_to_finish == 1 else 2):
            self._cancel_drawing()
            return
        btype = mode.boundary_type_drawn
        # v0.1.336 (D334) — the Expand / Shrink polyline is not a boundary of
        # any type, so it fell into the cancel below and nothing came out:
        # the draw mode had never delivered a polyline, since v0.1.59. It is
        # delivered on its own signal, and the mode is left.
        if mode == ToolMode.DRAW_EXPAND_SHRINK:
            from ogr_core.geometry import Polyline, Vertex
            drawn = Polyline(vertices=[Vertex(x, y)
                                       for (x, y) in self._draw_points],
                             closed=False)
            self._draw_points = []
            self._clear_draw_preview()
            self.set_tool_mode(ToolMode.SELECT)
            self.expand_shrink_drawn.emit(drawn)
            return
        # v0.1.427 (D357) -- the user's non-circular slip surface, the same
        # way: not a boundary, so on a signal of its own, and the mode is
        # left. But only once it IS a surface, by the model's one rule
        # (``checked_points``): refused, the reason is said and the drawing
        # stays, for Undo last vertex, as an annotation with too few points
        # stays above.
        if mode == ToolMode.DRAW_USER_SURFACE:
            from ogr_core.geometry import Polyline, Vertex
            from ogr_core.geometry.user_polyline import checked_points
            try:
                checked_points(self._draw_points)
            except ValueError as exc:
                self.status_message.emit(
                    user_surface_refusal_text(exc) + " " + tr(
                        "Use Undo last vertex (right-click) or press Esc "
                        "to cancel."))
                return
            drawn = Polyline(vertices=[Vertex(x, y)
                                       for (x, y) in self._draw_points],
                             closed=False)
            self._draw_points = []
            self._clear_draw_preview()
            self._last_snap = None
            self.set_tool_mode(ToolMode.SELECT)
            self.viewport().update()
            self.user_surface_drawn.emit(drawn)
            return
        if btype is None:
            self._cancel_drawing()
            return

        from ogr_core.geometry import Boundary, Polyline, Vertex

        closed = mode.draws_closed_polygon or force_close
        pts = list(self._draw_points)
        # v0.1.622 (D526) -- a contact that ends on its own first vertex is a
        # lens, which the model keeps as a CLOSED material boundary. It was
        # stored open, and the region builder extended its two ends as a cut:
        # the soil around the lens came out in two regions (910 and 30 m2 of
        # 940). An open line that returns to its start is refused below.
        if (btype == BoundaryType.MATERIAL and len(pts) >= 4
                and abs(pts[-1][0] - pts[0][0]) < 1e-9
                and abs(pts[-1][1] - pts[0][1]) < 1e-9):
            closed = True

        # If closed and the last point is the same as the first, drop
        # the duplicate — the Polyline "closed" flag handles the seam.
        if closed and len(pts) >= 3:
            x0, y0 = pts[0]
            xN, yN = pts[-1]
            if abs(xN - x0) < 1e-9 and abs(yN - y0) < 1e-9:
                pts = pts[:-1]

        if closed and len(pts) < 3:
            # v0.1.432 (D399) -- through tr(), like every other text of the
            # status bar: it showed in English with the interface in Spanish
            self.status_message.emit(
                tr("Need at least 3 distinct points to close a boundary.")
            )
            # Don't clear — let the user keep drawing
            return

        vertices = [Vertex(x, y) for (x, y) in pts]
        pline = Polyline(vertices=vertices, closed=closed)
        if closed:
            try:
                pline.ensure_ccw()
            except Exception:  # noqa: BLE001
                pass
        # v0.1.622 (D526) -- the core's rule of the geometry, which the agent
        # asks: a boundary that crosses, touches or folds back on itself is
        # not one. As the user surface above: it says where, and the drawing
        # stays, to take back the vertex that does it.
        from ogr_api.self_contact import contact_of, contact_text
        contact = contact_of(pline)
        if contact is not None:
            from ogr_gui.labels import boundary_type_label
            self.status_message.emit(
                contact_text(contact, boundary_type_label(btype), tr) + " "
                + tr("Use Undo last vertex (right-click) or press Esc to "
                     "cancel."))
            return
        boundary = Boundary(polyline=pline, btype=btype)
        # v0.1.232 (D109) — the kind of a Block Search object is stored, not
        # inferred: a two-click Line and a two-click Polyline have the same
        # vertices and are different objects.
        if mode.block_kind_drawn is not None:
            from ogr_core.geometry import BlockObjectSpec
            boundary.block_object = BlockObjectSpec(kind=mode.block_kind_drawn)
        self._clear_draw_preview()
        self._draw_points = []
        self._last_snap = None
        self.boundary_drawn.emit(boundary)
        self.set_tool_mode(ToolMode.SELECT)
        self.viewport().update()

    def _make_drag_ghost(self, boundary):
        """The dashed copy of ``boundary`` a drag moves (v0.1.312, D307).

        Drawn from the boundary as it is and never written back. Its base
        position is kept because a one-vertex Block Search Point already
        sits at its vertex.
        """
        ghost = BoundaryItem(boundary)
        pen = QPen(ghost.pen())
        pen.setStyle(Qt.DashLine)
        ghost.setPen(pen)
        ghost.setToolTip("")
        ghost.setAcceptHoverEvents(False)
        ghost.setFlag(QGraphicsItem.ItemIsSelectable, False)
        ghost.setZValue(50)
        self.scene().addItem(ghost)
        self._drag_ghost_base = QPointF(ghost.pos())
        return ghost

    def _set_transform_target(self, idx: int) -> None:
        """Scale / Rotate (v0.1.336, D142b): ``idx`` is the boundary the
        pivot will be asked for, shown by a dashed ghost."""
        self._clear_transform_target()
        if self.project is None or not (0 <= idx < len(self.project.boundaries)):
            return
        self._transform_target = idx
        self._transform_target_id = getattr(self.project.boundaries[idx],
                                            "id", None)
        self._transform_ghost = self._make_drag_ghost(
            self.project.boundaries[idx])

    def _transform_target_holds(self) -> bool:
        """Whether the boundary Scale / Rotate picked is still at its index
        (v0.1.431, D398): an undo or an agent's edit between the boundary
        click and the pivot click can renumber the boundaries, and the old
        index then scaled or rotated another one."""
        idx = self._transform_target
        if idx is None or self.project is None:
            return False
        bs = self.project.boundaries
        return (0 <= idx < len(bs)
                and getattr(bs[idx], "id", None) == self._transform_target_id)

    def _clear_transform_target(self) -> None:
        """Forget the boundary of a Scale / Rotate in progress, and its
        ghost.

        v0.1.415 (D353) — and the snap marker of the pivot: the pivot click
        resolves the snap, the mode never moves it again (``mouseMoveEvent``
        does not snap in it), and the orange circle stayed on the pivot after
        the dialog — the pattern of D323.
        """
        if self._last_snap is not None:
            self._last_snap = None
            self.viewport().update()
        ghost = self._transform_ghost
        self._transform_ghost = None
        self._transform_target = None
        self._transform_target_id = None
        if ghost is None:
            return
        try:
            if ghost.scene() is self.scene():
                self.scene().removeItem(ghost)
        except RuntimeError:     # the scene was rebuilt: the item is gone
            pass

    def _cancel_boundary_drag(self) -> None:
        """Drop a boundary drag in progress (v0.1.312, D307): the ghost
        goes, and the model was never touched."""
        ghost = self._drag_ghost
        self._drag_ghost = None
        self._dragging_boundary = None
        self._drag_boundary_origin = None
        if ghost is not None and ghost.scene() is self.scene():
            self.scene().removeItem(ghost)

    def _forget_interaction(self) -> None:
        """Drop whatever was half done on the canvas, without a word: a
        drawing and its preview, the toe of Change Slope Angle, the boundary
        of Scale / Rotate, a boundary drag and a Zoom Window drag
        (v0.1.431, D398). For a project that is replaced, not for a redraw:
        a redraw keeps a drawing on purpose."""
        self._draw_points = []
        self._clear_draw_preview()
        self._slope_toe_idx = None
        # v0.1.469 -- and the vertex of Set Sarma Face Angles (the review of
        # v0.1.469: reopening the file kept it, and the next click wrote)
        self._sarma_pick = None
        self._clear_transform_target()
        self._cancel_boundary_drag()
        if self._zw_rubber is not None:
            try:
                if self._zw_rubber.scene() is self.scene():
                    self.scene().removeItem(self._zw_rubber)
            except RuntimeError:     # the scene was rebuilt: the item is gone
                pass
        self._zw_rubber = None
        self._zw_start_scene = None

    def _cancel_drawing(self) -> None:
        self._draw_points = []
        self._clear_draw_preview()
        # v0.1.415 (D353) — the snap marker goes with the drawing, as when it
        # finishes (``_finish_drawing``)
        if self._last_snap is not None:
            self._last_snap = None
            self.viewport().update()
        self.status_message.emit(tr("Drawing cancelled."))  # v0.1.432 (D399)

    def _clear_draw_preview(self) -> None:
        scene = self.scene()
        for it in self._draw_preview_items:
            try:
                if it.scene() is scene:
                    scene.removeItem(it)
            except RuntimeError:     # the scene was rebuilt: the item is gone
                pass
        self._draw_preview_items.clear()

    def _update_draw_preview(self, live_cursor: Optional[tuple[float, float]] = None) -> None:
        """Redraw the in-progress polyline + a preview segment to the cursor."""
        from PySide6.QtCore import QLineF
        from PySide6.QtWidgets import QGraphicsEllipseItem, QGraphicsLineItem

        scene = self.scene()
        self._clear_draw_preview()
        if not self._draw_points:
            return

        pen_solid = QPen(QColor("#e63946"), 1.8, Qt.SolidLine)
        pen_solid.setCosmetic(True)
        pen_dashed = QPen(QColor("#1e6fc5"), 1.5, Qt.DashLine)
        pen_dashed.setCosmetic(True)

        # Committed segments
        for i in range(len(self._draw_points) - 1):
            x1, y1 = self._draw_points[i]
            x2, y2 = self._draw_points[i + 1]
            ln = QGraphicsLineItem(x1, y1, x2, y2)
            ln.setPen(pen_solid)
            ln.setZValue(9)
            scene.addItem(ln)
            self._draw_preview_items.append(ln)

        # Committed vertex dots
        for x, y in self._draw_points:
            dot = QGraphicsEllipseItem(x - 0.3, y - 0.3, 0.6, 0.6)
            dot.setPen(QPen(QColor("#c0392b"), 0, Qt.NoPen))
            dot.setBrush(QBrush(QColor("#c0392b")))
            dot.setZValue(10)
            scene.addItem(dot)
            self._draw_preview_items.append(dot)

        # v0.1.640 (D566) -- the coordinates of the last one, if asked for
        if self.display_options.show_coordinates_last_vertex:
            x, y = self._draw_points[-1]
            label = self._pixel_label("(%.3f, %.3f)" % (x, y), x, y,
                                      "#c0392b")
            label.setZValue(11)
            scene.addItem(label)
            self._draw_preview_items.append(label)

        # Rubber-band preview to cursor
        if live_cursor is not None:
            x1, y1 = self._draw_points[-1]
            x2, y2 = live_cursor
            ln = QGraphicsLineItem(x1, y1, x2, y2)
            ln.setPen(pen_dashed)
            ln.setZValue(9)
            scene.addItem(ln)
            self._draw_preview_items.append(ln)
            # v0.1.416 (D354) — a rectangle, a circle or a polygon in the
            # making is previewed as the shape it will be, from the same
            # ``outline`` the drawing and the exports use
            kind = self._tool_mode.annotation_kind_drawn
            from ogr_core.annotations import AnnotationKind as _AK
            if kind in (_AK.RECTANGLE, _AK.CIRCLE, _AK.POLYGON):
                from PySide6.QtGui import QPainterPath
                from PySide6.QtWidgets import QGraphicsPathItem
                from ogr_core.annotations import Annotation
                outline = Annotation(
                    kind=kind,
                    points=list(self._draw_points) + [live_cursor]).outline()
                if len(outline) >= 2:
                    path = QPainterPath()
                    path.moveTo(*outline[0])
                    for q in outline[1:]:
                        path.lineTo(*q)
                    shape = QGraphicsPathItem(path)
                    shape.setPen(pen_dashed)
                    shape.setZValue(9)
                    scene.addItem(shape)
                    self._draw_preview_items.append(shape)
            # v0.1.335 (D142a) — centre and radius: the circle itself, its
            # radius being the dashed line just drawn
            if self._tool_mode == ToolMode.ADD_SURFACE_CR:
                cx, cy = self._draw_points[0]
                r = math.hypot(x2 - cx, y2 - cy)
                ring = QGraphicsEllipseItem(cx - r, cy - r, 2 * r, 2 * r)
                ring.setPen(pen_dashed)
                ring.setZValue(9)
                scene.addItem(ring)
                self._draw_preview_items.append(ring)

    # ----- Hit testing --------------------------------------------------
    def _pick_boundary(self, x: float, y: float, tolerance_px: float = 8.0,
                       only: Optional[BoundaryType] = None) -> int:
        """Return the index of the nearest boundary within tolerance, or -1.

        Respects :attr:`selection_filter`: boundaries whose type is
        disabled are skipped. ``only`` looks at one type: a weak layer often
        runs along a contact, and at the same distance the first of the list
        would win.
        """
        if self.project is None:
            return -1
        filt = self.selection_filter
        if filt is not None and not filt.boundaries:
            return -1
        px_per_unit = abs(self.transform().m11()) or 1.0
        tol = tolerance_px / px_per_unit

        best_idx = -1
        best_dist = float("inf")
        for i, b in enumerate(self.project.boundaries):
            if only is not None and b.btype is not only:
                continue
            verts = b.polyline.vertices
            n = len(verts)
            if n == 1:
                # v0.1.232 (D109) — a Block Search Point: without this it
                # could be drawn but never picked, so never deleted nor
                # edited from its context menu.
                d = math.hypot(x - verts[0].x, y - verts[0].y)
                if d < best_dist:
                    best_dist = d
                    best_idx = i
                continue
            if n < 2:
                continue
            segs = n if b.polyline.closed else n - 1
            for j in range(segs):
                a = verts[j]
                c = verts[(j + 1) % n]
                d = _point_segment_distance(x, y, a.x, a.y, c.x, c.y)
                if d < best_dist:
                    best_dist = d
                    best_idx = i
        return best_idx if best_dist <= tol else -1

    # v0.1.8 — pick a load (distributed or line) under the cursor.
    # Returns ('distributed', index) | ('line', index) | None.
    def _pick_load(self, x: float, y: float, tolerance_px: float = 10.0):
        try:
            px_per_unit = abs(self.transform().m11()) or 1.0
        except Exception:
            px_per_unit = 1.0
        tol = tolerance_px / max(px_per_unit, 1e-9)
        # Distributed loads: distance to the load segment
        for i, load in enumerate(self.project.distributed_loads):
            d = _dist_point_to_segment(
                x, y,
                load.start.x, load.start.y,
                load.end.x, load.end.y,
            )
            if d <= tol:
                return ("distributed", i)
        # Line loads: distance to the point
        for i, load in enumerate(self.project.line_loads):
            d = math.hypot(x - load.point.x, y - load.point.y)
            if d <= tol:
                return ("line", i)
        return None

    def _pick_vertex(self, x: float, y: float, tolerance_px: float = 8.0):
        """Return (boundary_idx, vertex_idx) of the closest vertex, or None."""
        if self.project is None:
            return None
        filt = self.selection_filter
        if filt is not None and not filt.vertices:
            return None
        px_per_unit = abs(self.transform().m11()) or 1.0
        tol = tolerance_px / px_per_unit

        best = None
        best_dist = float("inf")
        for i, b in enumerate(self.project.boundaries):
            for k, v in enumerate(b.polyline.vertices):
                d = math.hypot(v.x - x, v.y - y)
                if d < best_dist:
                    best_dist = d
                    best = (i, k)
        return best if best_dist <= tol else None

    def _pick_support(self, x: float, y: float, tolerance_px: float = 8.0) -> int:
        """Return index of the support whose body is closest to (x, y),
        or -1 if none is within tolerance. v0.1.14.

        v0.1.15 — honours the Selection Filter ``supports`` flag.
        """
        if self.project is None or not getattr(self.project, "supports", None):
            return -1
        filt = self.selection_filter
        if filt is not None and not filt.supports:
            return -1
        px_per_unit = abs(self.transform().m11()) or 1.0
        tol = tolerance_px / px_per_unit
        best = -1
        best_d = float("inf")
        for i, s in enumerate(self.project.supports):
            # Distance from (x, y) to segment head→tail
            hx, hy = s.head.x, s.head.y
            tx, ty = s.tail.x, s.tail.y
            dx = tx - hx
            dy = ty - hy
            L2 = dx * dx + dy * dy
            if L2 < 1e-12:
                d = math.hypot(x - hx, y - hy)
            else:
                t = max(0.0, min(1.0, ((x - hx) * dx + (y - hy) * dy) / L2))
                qx = hx + t * dx
                qy = hy + t * dy
                d = math.hypot(x - qx, y - qy)
            if d < best_d:
                best_d = d
                best = i
        return best if best_d <= tol else -1

    def _is_degenerate_triangle(self, ax: float, ay: float,
                                bx: float, by: float,
                                cx: float, cy: float) -> bool:
        """True when (a, b, c) are too aligned to define a circle the user
        can be said to have aimed at. v0.1.168 (D101).

        This is a rule about SCREEN RESOLUTION, not about geometry quality:
        it does not certify that the resulting radius is sensible, and a
        large radius is a perfectly legitimate near-planar failure. What it
        refuses is what the pointing device cannot express.
        ``mousePressEvent`` rounds to whole device pixels, so the set of
        perpendicular offsets a user can produce is quantised; below a
        couple of pixels the radius swings by orders of magnitude between
        one pixel and the next, and the number stops being the user's.

        The measure is the perpendicular to the INFINITE line through a and
        b, not ``_point_segment_distance``: that one clamps the projection
        to the segment, so for a=(0,0), b=(10,0), c=(20,0) — exactly
        collinear — it answers 10 while the true perpendicular is 0, and
        would wave the trio through.

        There is deliberately no minimum separation between clicks:
        measured, a=(0,0), b=(1e-8,0), c=(10,10) gives a perfectly
        conditioned circle of radius 10 about (0,10). Degeneracy is
        governed by alignment, not by proximity. Only ``a == b`` needs
        handling, and it is refused because there is no line to be far
        from.
        """
        abx, aby = bx - ax, by - ay
        den = math.hypot(abx, aby)
        if den == 0.0:
            return True
        perp = abs(abx * (cy - ay) - aby * (cx - ax)) / den
        px_per_unit = abs(self.transform().m11()) or 1.0
        return perp < _MIN_PERP_PX / px_per_unit

    def _pick_support_endpoint(
        self, x: float, y: float, tolerance_px: float = 10.0,
    ):
        """Return (support_idx, 'head'|'tail') of the closest support
        endpoint, or None. v0.1.14."""
        if self.project is None or not getattr(self.project, "supports", None):
            return None
        px_per_unit = abs(self.transform().m11()) or 1.0
        tol = tolerance_px / px_per_unit
        best = None
        best_d = float("inf")
        for i, s in enumerate(self.project.supports):
            for end_name, p in (("head", s.head), ("tail", s.tail)):
                d = math.hypot(p.x - x, p.y - y)
                if d < best_d:
                    best_d = d
                    best = (i, end_name)
        return best if best_d <= tol else None

    def _pick_external_vertex(self, x: float, y: float,
                              tolerance_px: float = 10.0) -> Optional[int]:
        """Index of the External vertex nearest (x, y), within a tolerance
        in PIXELS (AGENTS.md: screen tolerances do not depend on the zoom),
        or None. v0.1.198, for Change Slope Angle."""
        ext = self.project.external_boundary() if self.project else None
        if ext is None:
            return None
        px_per_unit = abs(self.transform().m11()) or 1.0
        tol = tolerance_px / px_per_unit
        best, best_d = None, float("inf")
        for i, v in enumerate(ext.polyline.vertices):
            d = math.hypot(v.x - x, v.y - y)
            if d < best_d:
                best, best_d = i, d
        return best if best_d <= tol else None

    # v0.1.198 — this ``def`` line was missing: the body below sat after
    # the ``return`` of ``_pick_support_endpoint`` as dead code, and every
    # click in Insert Vertex mode raised AttributeError. It was already so
    # in the first public release (v0.1.59).
    def _pick_edge(self, x: float, y: float, tolerance_px: float = 8.0):
        """Return (boundary_idx, edge_start_vertex_idx) for the nearest edge."""
        if self.project is None:
            return None
        px_per_unit = abs(self.transform().m11()) or 1.0
        tol = tolerance_px / px_per_unit

        best = None
        best_dist = float("inf")
        for i, b in enumerate(self.project.boundaries):
            verts = b.polyline.vertices
            n = len(verts)
            if n < 2:
                continue
            segs = n if b.polyline.closed else n - 1
            for j in range(segs):
                a = verts[j]
                c = verts[(j + 1) % n]
                d = _point_segment_distance(x, y, a.x, a.y, c.x, c.y)
                if d < best_dist:
                    best_dist = d
                    best = (i, j)
        return best if best_dist <= tol else None

    # ==================================================================
    # Zoom & pan
    # ==================================================================
    # v0.1.327 (D322) — every change of scale passes through these four, so
    # the boundaries learn their pointer tolerance in one place. They are
    # the view's own methods; ``fitInView`` scales through C++ and is not
    # seen by the ``scale`` above it, hence the four.
    def setTransform(self, *args, **kwargs) -> None:  # noqa: N802
        super().setTransform(*args, **kwargs)
        self._view_scaled()

    def scale(self, *args, **kwargs) -> None:  # noqa: D102
        super().scale(*args, **kwargs)
        self._view_scaled()

    def fitInView(self, *args, **kwargs) -> None:  # noqa: N802
        super().fitInView(*args, **kwargs)
        self._view_scaled()

    def resetTransform(self) -> None:  # noqa: N802
        super().resetTransform()
        self._view_scaled()

    def _boundary_pick_tolerance(self) -> float:
        """``BoundaryItem.PICK_PX`` in model units at the current scale."""
        ppu = self._pixels_per_unit()
        return BoundaryItem.PICK_PX / ppu if ppu > 0 else 0.0

    def _view_scaled(self) -> None:
        self.view_scaled.emit()
        # the constructor sets the y flip before this list exists
        items = (getattr(self, "_boundary_items", [])
                 + getattr(self, "_focus_items", []))
        if not items:
            return
        tolerance = self._boundary_pick_tolerance()
        for item in items:
            item.set_pick_tolerance(tolerance)

    def zoom_all(self) -> None:
        if self.project is None or not self.project.boundaries:
            # v0.1.5: on empty project, zoom to a sensible default
            # area (0..50, 0..30) so the grid is visible and the user
            # has somewhere to click.
            self.resetTransform()
            t = QTransform()
            t.scale(1.0, -1.0)
            self.setTransform(t)
            default_rect = QRectF(EMPTY_VIEW_RECT)
            self.fitInView(default_rect, Qt.KeepAspectRatio)
            tt = self.transform()
            if tt.m22() > 0:
                tt.scale(1.0, -1.0)
                self.setTransform(tt)
            # v0.1.85 — the default area says where to LOOK; it must not
            # say how far you may go. Without this the blank canvas the
            # program opens on could not be scrolled at all, so a point at
            # y = 200 could only be reached by typing coordinates.
            self._reset_scene_rect()
            return
        xmin, ymin, xmax, ymax = self.project.bounding_box()
        pad = max((xmax - xmin) * 0.1, (ymax - ymin) * 0.1, 1.0)
        rect = QRectF(xmin - pad, ymin - pad,
                      (xmax - xmin) + 2 * pad, (ymax - ymin) + 2 * pad)
        self.fitInView(rect, Qt.KeepAspectRatio)
        t = self.transform()
        if t.m22() > 0:
            t.scale(1.0, -1.0)
            self.setTransform(t)
        # Zoom All is also the way BACK: it is the one action that shrinks
        # the scene rect to the model again, so the scroll bars stop
        # describing wherever the user wandered to.
        self._reset_scene_rect()

    def zoom_to_point(self, x: float, y: float,
                      half_width: Optional[float] = None) -> None:
        """Centre the view on a model coordinate, zooming in.

        Added for the DXF problem report (v0.1.47): a listed problem is
        only actionable if the user can get to it, and a gap of a few
        millimetres in a hundred-metre model is impossible to find by
        panning. ``half_width`` defaults to a small fraction of the model
        so the surroundings stay recognisable instead of filling the view
        with a single vertex.

        The vertical flip of the canvas transform is preserved: the model
        has y upwards, and letting ``fitInView`` reset that would turn the
        drawing upside down.
        """
        if half_width is None:
            if self.project is not None and self.project.boundaries:
                xmin, ymin, xmax, ymax = self.project.bounding_box()
                span = max(xmax - xmin, ymax - ymin, 1.0)
            else:
                span = 10.0
            half_width = span * 0.05
        half_width = max(float(half_width), 1e-6)
        rect = QRectF(x - half_width, y - half_width,
                      2 * half_width, 2 * half_width)
        self.fitInView(rect, Qt.KeepAspectRatio)
        t = self.transform()
        if t.m22() > 0:
            t.scale(1.0, -1.0)
            self.setTransform(t)
        self.centerOn(QPointF(x, y))

    def zoom_by(self, factor: float, center_scene: Optional[QPointF] = None) -> None:
        if center_scene is None:
            self.scale(factor, factor)
            return
        anchor_view = self.mapFromScene(center_scene)
        self.scale(factor, factor)
        new_scene = self.mapToScene(anchor_view)
        delta = new_scene - center_scene
        self.translate(delta.x(), delta.y())

    def set_view_limits(self, xmin: float, ymin: float, xmax: float, ymax: float) -> None:
        rect = QRectF(xmin, ymin, xmax - xmin, ymax - ymin)
        self.fitInView(rect, Qt.KeepAspectRatio)
        t = self.transform()
        if t.m22() > 0:
            t.scale(1.0, -1.0)
            self.setTransform(t)

    # ==================================================================
    # Event handling
    # ==================================================================
    def viewportEvent(self, event) -> bool:  # noqa: N802
        """v0.1.327 (D331) — the data tip wins over the items' own tooltips.

        The window puts the data tip (``data_tips.tip_at``) in the view's own
        tooltip, and Qt shows the tooltip of the item under the pointer
        first, falling back to the view's only where there is no item: the
        regions, loads and supports cover the model, so the setting changed
        nothing that could be seen. Off, or with nothing to say, the items
        speak as before, unless the window says no tip at all (``tips_off``,
        v0.1.624: Interpret's None).
        """
        if event.type() == QEvent.ToolTip:
            if self.tips_off:
                return True
            if self.tip_source is not None:
                at = self.mapToScene(event.pos())
                self.tip_source(at.x(), at.y())
            text = self._data_tip_for(event.pos())
            if text:
                from PySide6.QtWidgets import QToolTip
                QToolTip.showText(event.globalPos(), text, self.viewport())
                return True
        return super().viewportEvent(event)

    def _data_tip_for(self, pos) -> str:
        """The data tip to show at viewport position ``pos``, or "".

        Not on a boundary's line: ``tip_at`` knows no boundaries, and by its
        own rule the precisely placed thing goes before the material, which
        is everywhere. Not outside Select either: the window refreshes the
        data tip only while hovering in Select (``scene_hovered``), so in
        any other mode it would be the last one, from elsewhere.
        """
        text = self.toolTip()
        if not text or self._tool_mode != ToolMode.SELECT:
            return ""
        for item in self.items(pos):
            if item.toolTip():
                return ("" if isinstance(item, (BoundaryItem, FocusItem))
                        else text)
        return text

    def wheelEvent(self, event: QWheelEvent) -> None:  # noqa: N802
        angle = event.angleDelta().y()
        factor = 1.15 if angle > 0 else (1 / 1.15)
        scene_pt = self.mapToScene(event.position().toPoint())
        self.zoom_by(factor, center_scene=scene_pt)
        # Zooming out shows more scene than the rect covers; grow so the
        # next drag still has somewhere to go.
        self._grow_scene_rect()
        event.accept()

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        # Middle button always pans
        if event.button() == Qt.MiddleButton:
            self._start_pan(event.position())
            event.accept()
            return

        mode = self._tool_mode

        # v0.1.469 (D357) -- Set / Remove Sarma Face Angles: a right click
        # lets the picked vertex go, or leaves the tool when none is
        if mode in (ToolMode.SET_SARMA_ANGLE, ToolMode.REMOVE_SARMA_ANGLE):
            if event.button() == Qt.RightButton:
                if self._sarma_pick is not None:
                    self._release_sarma_pick()
                    self.status_message.emit(tr("Vertex let go."))
                else:
                    self.set_tool_mode(ToolMode.SELECT)
                event.accept()
                return
            if event.button() == Qt.LeftButton:
                self._sarma_press(event)
                event.accept()
                return

        # v0.1.4 — Right-click during a drawing: open context menu with
        # Done / Close / Undo / Snap / Ortho / OSnap / Coord Table / Cancel
        if event.button() == Qt.RightButton and mode.collects_points:
            self._show_drawing_context_menu(event.globalPosition().toPoint())
            event.accept()
            return

        # v0.1.8 — Right-click in SELECT mode over a load → context menu
        if event.button() == Qt.RightButton and mode == ToolMode.SELECT:
            scene_pt = self.mapToScene(event.position().toPoint())

            # Priority order: vertex (with a user surface's vertex at the
            # same point) → load → support → user surface's vertex →
            # boundary → region → background
            vhit = self._pick_vertex(scene_pt.x(), scene_pt.y())
            # v0.1.469 (D357) -- the vertex of a user surface, on the main
            # window's canvas: with a boundary vertex at the same point, one
            # menu with both parts (the owner's decision); after loads and
            # supports, whose menus it hid (the review of v0.1.469)
            uhit = (self._pick_user_polyline_vertex(scene_pt.x(),
                                                    scene_pt.y())
                    if self.user_surface_menu else None)
            if vhit is not None:
                self._show_vertex_context_menu(
                    event.globalPosition().toPoint(), vhit, user_hit=uhit,
                )
                event.accept()
                return

            lhit = self._pick_load(scene_pt.x(), scene_pt.y())
            if lhit is not None:
                self._show_load_context_menu(
                    event.globalPosition().toPoint(), lhit,
                )
                event.accept()
                return

            # v0.1.15 — right-click on a support
            sidx = self._pick_support(scene_pt.x(), scene_pt.y())
            if sidx >= 0:
                self._show_support_context_menu(
                    event.globalPosition().toPoint(), sidx,
                )
                event.accept()
                return

            if uhit is not None:
                self._show_user_vertex_context_menu(
                    event.globalPosition().toPoint(), uhit)
                event.accept()
                return

            bidx = self._pick_boundary(scene_pt.x(), scene_pt.y())
            if bidx >= 0:
                self._show_boundary_context_menu(
                    event.globalPosition().toPoint(), bidx,
                )
                event.accept()
                return

            # Background / region click — emit so MainWindow can show
            # "Assign Material" menu with the click coords
            self.canvas_right_click_xy.emit(scene_pt.x(), scene_pt.y(),
                                             event.globalPosition().toPoint())
            event.accept()
            return

        # ============ v0.1.2 INTERACTIVE TOOLS ============
        if event.button() == Qt.LeftButton:
            # Boundary drawing (click-click-click)
            if mode.collects_points:
                scene_pt = self.mapToScene(event.position().toPoint())
                snapped = self._snap_xy(scene_pt)
                # v0.1.4 — auto-close detection: if this click lands
                # on the first vertex (within 1e-6), treat it as
                # "close polygon". Only when ≥ 3 points already placed.
                if (mode.draws_closed_polygon
                        and len(self._draw_points) >= 3):
                    x0, y0 = self._draw_points[0]
                    if (abs(snapped.x() - x0) < 1e-6
                            and abs(snapped.y() - y0) < 1e-6):
                        self._finish_drawing(force_close=True)
                        event.accept()
                        return
                self._draw_points.append((snapped.x(), snapped.y()))
                self._update_draw_preview()
                self._finish_if_complete()
                event.accept()
                return

            # Delete / Copy / Convert / Scale / Rotate / Expand-Shrink / Slope —
            # v0.1.14 — Delete Support: one-click on the support body
            if mode == ToolMode.DELETE_SUPPORT:
                scene_pt = self.mapToScene(event.position().toPoint())
                idx = self._pick_support(scene_pt.x(), scene_pt.y())
                if idx >= 0:
                    self.support_clicked.emit(idx)
                event.accept()
                return

            # v0.1.198 — Change Slope Angle: the toe, then the crest, each
            # a VERTEX of the External boundary (not a free point, not a
            # vertex of another boundary). A click near none is refused and
            # keeps the mode; a repeat of the toe is ignored.
            if mode == ToolMode.CHANGE_SLOPE_ANGLE:
                scene_pt = self.mapToScene(event.position().toPoint())
                vi = self._pick_external_vertex(scene_pt.x(), scene_pt.y())
                if vi is None:
                    self.status_message.emit(tr(
                        "Click a vertex of the External boundary."))
                    event.accept()
                    return
                v = self.project.external_boundary().polyline.vertices[vi]
                if not self._draw_points or self._slope_toe_idx is None:
                    self._slope_toe_idx = vi
                    self._draw_points = [(v.x, v.y)]
                    self._update_draw_preview()
                    self.status_message.emit(tr(
                        "Toe picked; now click the crest vertex."))
                    event.accept()
                    return
                toe = self._slope_toe_idx
                # v0.1.431 (D398) — the toe is an INDEX into the External
                # boundary, and since this version the pick survives a
                # redraw. An edit, an undo or an agent between the two clicks
                # can renumber or shorten the ring: the old index then edited
                # another face, or raised IndexError. Only a toe still where
                # it was clicked is trusted; otherwise it is asked again.
                # Checked before the repeat of the toe below: an edit that
                # put the crest at the toe's old index had the click ignored
                # without a word.
                ring = self.project.external_boundary().polyline.vertices
                tx, ty = self._draw_points[0]
                tol = 1e-9 * max(self.sceneRect().width(),
                                 self.sceneRect().height(), 1.0)
                if not (0 <= toe < len(ring)) \
                        or abs(ring[toe].x - tx) > tol \
                        or abs(ring[toe].y - ty) > tol:
                    self._slope_toe_idx = None
                    self._draw_points = []
                    self._update_draw_preview()
                    self.status_message.emit(tr(
                        "The External boundary changed after the toe was "
                        "picked; click the toe vertex again."))
                    event.accept()
                    return
                if vi == toe:
                    event.accept()
                    return
                # Clear BEFORE emitting, as the other pick modes do: the
                # slot rebuilds the scene.
                self._slope_toe_idx = None
                self._draw_points.clear()
                self._update_draw_preview()
                self.slope_vertices_picked.emit(toe, vi)
                event.accept()
                return

            # v0.1.336 (D142b) — Scale and Rotate Boundary, as the reference
            # does them: the boundary, then the pivot, and the dialog asks
            # for the factor or the angle with that pivot filled in. They
            # were in the one-click tuple below with a pivot nobody clicked,
            # and nothing ever entered their modes (D142).
            if mode in (ToolMode.SCALE_BOUNDARY, ToolMode.ROTATE_BOUNDARY):
                scene_pt = self.mapToScene(event.position().toPoint())
                if self._transform_target is None:
                    idx = self._pick_boundary(scene_pt.x(), scene_pt.y())
                    if idx < 0:
                        self.status_message.emit(tr(
                            "Click a boundary first, then the pivot."))
                    else:
                        self._set_transform_target(idx)
                        self.status_message.emit(tr(
                            "Now click the pivot, Esc to choose another "
                            "boundary."))
                    event.accept()
                    return
                # v0.1.431 (D398) — only the boundary that was picked, at
                # its index; an edit without a redraw is caught here too
                if not self._transform_target_holds():
                    self._clear_transform_target()
                    self.status_message.emit(tr(
                        "The boundaries changed after the boundary was "
                        "picked; click it again, then the pivot."))
                    event.accept()
                    return
                snapped = self._snap_xy(scene_pt)
                idx = self._transform_target
                # Cleared BEFORE emitting, as the other pick modes do: the
                # slot opens a dialog and redraws the scene.
                self._clear_transform_target()
                self.boundary_base_picked.emit(idx, snapped.x(), snapped.y())
                event.accept()
                return

            # one-click hit-test
            if mode in (ToolMode.DELETE_BOUNDARY, ToolMode.COPY_BOUNDARY,
                        ToolMode.CONVERT_BOUNDARY):
                scene_pt = self.mapToScene(event.position().toPoint())
                idx = self._pick_boundary(scene_pt.x(), scene_pt.y())
                if idx >= 0:
                    self.boundary_clicked.emit(idx)
                event.accept()
                return

            # v0.1.9 — Move Boundary: click + hold + drag (like Move Vertex)
            if mode == ToolMode.MOVE_BOUNDARY:
                scene_pt = self.mapToScene(event.position().toPoint())
                idx = self._pick_boundary(scene_pt.x(), scene_pt.y())
                if idx >= 0:
                    self._dragging_boundary = idx
                    self._drag_boundary_origin = (scene_pt.x(), scene_pt.y())
                event.accept()
                return

            # v0.1.4 — Assign material: emit RAW xy, MainWindow uses
            # shapely region_at_point to pick the region under the cursor.
            # v0.1.630 (D516) — a weak layer first, when it is drawn: the
            # status bar sends here whoever left one with no material, and
            # the click painted the region under it instead.
            if mode == ToolMode.ASSIGN_MATERIAL:
                scene_pt = self.mapToScene(event.position().toPoint())
                idx = -1
                if self._type_visible(BoundaryType.WEAK_LAYER):
                    idx = self._pick_boundary(scene_pt.x(), scene_pt.y(),
                                              only=BoundaryType.WEAK_LAYER)
                if idx >= 0:
                    self.boundary_clicked.emit(idx)
                else:
                    self.canvas_click_xy.emit(scene_pt.x(), scene_pt.y())
                event.accept()
                return

            # v0.1.8 — Loadings (interactive picking)
            if mode == ToolMode.ADD_LINE_LOAD:
                scene_pt = self.mapToScene(event.position().toPoint())
                snapped = self._snap_xy(scene_pt)
                self.point_picked.emit(snapped.x(), snapped.y())
                event.accept()
                return
            # v0.1.10 — Pick grid rectangle (also 2 clicks)
            # v0.1.14 — Add Support (head→tail), Add Support Pattern
            # (2 points along a boundary), Stretch Support (click on
            # endpoint, then new position) all reuse the 2-click flow
            # v0.1.331 (D329a) — Measure too: the
            # mode existed with its cursor and its hint, and nothing read it
            if mode in (
                ToolMode.ADD_DISTRIBUTED_LOAD,
                ToolMode.PICK_GRID_RECT,
                ToolMode.ADD_SUPPORT,
                ToolMode.ADD_SUPPORT_PATTERN,
                ToolMode.STRETCH_SUPPORT,
                ToolMode.MEASURE,
            ):
                scene_pt = self.mapToScene(event.position().toPoint())
                snapped = self._snap_xy(scene_pt)
                # First click → store; second click → emit segment
                if not self._draw_points:
                    self._draw_points.append((snapped.x(), snapped.y()))
                    self._update_draw_preview()
                else:
                    x0, y0 = self._draw_points[0]
                    self._draw_points.clear()
                    self._update_draw_preview()
                    self.segment_picked.emit(x0, y0, snapped.x(), snapped.y())
                event.accept()
                return

            # v0.1.168 (D101) — Add Surface (three points). Its own branch
            # and not a click-count parameter on the block above: that one
            # serves five modes which feed the search grid and the support
            # population, and generalising it to N clicks would run all of
            # them through new code for no gain. This flow also has a step
            # none of them has — a conditional REFUSAL that keeps the
            # pending points. One branch per click count is the shape this
            # method already uses; ADD_LINE_LOAD has its own at one click.
            if mode == ToolMode.ADD_SURFACE_3PT:
                scene_pt = self.mapToScene(event.position().toPoint())
                snapped = self._snap_xy(scene_pt)
                x, y = snapped.x(), snapped.y()

                if len(self._draw_points) < 2:
                    # A repeat of the previous point gives no line, and so
                    # no circle. This is not hypothetical: _snap_point
                    # feeds _draw_points back to the snap engine as a
                    # pseudo-boundary for ANY mode, so with snapping on —
                    # the default — a second click within the vertex
                    # tolerance lands exactly on the first. Ignoring it is
                    # what this method already does with a click that hits
                    # nothing; refusing it would be a dead end, since with
                    # a == b stored every later click is refused too.
                    if self._draw_points and (x, y) == self._draw_points[-1]:
                        event.accept()
                        return
                    self._draw_points.append((x, y))
                    self._update_draw_preview()
                    event.accept()
                    return

                (ax, ay), (bx, by) = self._draw_points[0], self._draw_points[1]
                if self._is_degenerate_triangle(ax, ay, bx, by, x, y):
                    # Refuse the third click and KEEP the first two: two
                    # good clicks are already invested, and the red dots on
                    # screen make the correction directly actionable. Same
                    # answer _finish_drawing gives a too-short polygon.
                    self.status_message.emit(tr(
                        "Those three points are too close to a straight "
                        "line to define a circle. Click a third point "
                        "further from the line through the first two."))
                    event.accept()
                    return

                # Clear BEFORE emitting, exactly as the 2-click block does:
                # the slot calls refresh_scene(), which clears the scene,
                # and a preview item still held here would be a dead C++
                # wrapper by the time anything touched it again.
                self._draw_points.clear()
                self._update_draw_preview()
                self.three_points_picked.emit(ax, ay, bx, by, x, y)
                event.accept()
                return

            # v0.1.335 (D142a) — Add Surface (centre and radius), as the
            # reference draws it: the centre, then a point on the circle.
            # ``ToolMode.ADD_SURFACE_CR`` had its cursor and its hint since
            # v0.1.3 and nothing entered it (D142). Its own branch for the
            # reason the three-point one has its own: a click it ignores
            # keeps the pending centre.
            if mode == ToolMode.ADD_SURFACE_CR:
                scene_pt = self.mapToScene(event.position().toPoint())
                snapped = self._snap_xy(scene_pt)
                x, y = snapped.x(), snapped.y()
                if not self._draw_points:
                    self._draw_points.append((x, y))
                    self._update_draw_preview()
                    event.accept()
                    return
                cx, cy = self._draw_points[0]
                # A second click on the centre gives no radius. With snapping
                # on it is the likely one (``_snap_point`` feeds the pending
                # point back as a pseudo-boundary), so it is ignored, as the
                # three-point flow ignores a repeat; the distance in PIXELS.
                if (math.hypot(x - cx, y - cy) * self._pixels_per_unit()
                        < _MIN_PERP_PX):
                    event.accept()
                    return
                # Cleared BEFORE emitting, as the flows above do: the slot
                # redraws the scene.
                self._draw_points.clear()
                self._update_draw_preview()
                self.centre_radius_picked.emit(cx, cy, x, y)
                event.accept()
                return

            # Move / Delete vertex — hit-test vertex
            if mode in (ToolMode.MOVE_VERTEX, ToolMode.DELETE_VERTEX):
                scene_pt = self.mapToScene(event.position().toPoint())
                hit = self._pick_vertex(scene_pt.x(), scene_pt.y())
                if hit is not None:
                    bi, vi = hit
                    if mode == ToolMode.MOVE_VERTEX:
                        self._dragging_vertex = hit
                        # Snapshot boundary for undo at release
                        from copy import deepcopy
                        if 0 <= bi < len(self.project.boundaries):
                            self._vertex_drag_start_boundary = deepcopy(
                                self.project.boundaries[bi]
                            )
                        self.viewport().setCursor(QCursor(Qt.ClosedHandCursor))
                    elif mode == ToolMode.DELETE_VERTEX:
                        self.vertex_deleted.emit(bi, vi)
                event.accept()
                return

            # Insert vertex — pick closest edge, emit with world coords
            if mode == ToolMode.INSERT_VERTEX:
                scene_pt = self.mapToScene(event.position().toPoint())
                hit = self._pick_edge(scene_pt.x(), scene_pt.y())
                if hit is not None:
                    bi, vi = hit
                    snapped = self._snap_xy(scene_pt)
                    self.vertex_inserted.emit(bi, vi, snapped.x(), snapped.y())
                event.accept()
                return

        # ============ existing navigation tools ============
        if event.button() == Qt.LeftButton:
            if mode == ToolMode.PAN:
                self._start_pan(event.position())
                event.accept()
                return

            if mode == ToolMode.ZOOM_WINDOW:
                self._zw_start_scene = self.mapToScene(event.position().toPoint())
                self._zw_rubber = QGraphicsRectItem(
                    QRectF(self._zw_start_scene, self._zw_start_scene)
                )
                pen = QPen(QColor("#1e6fc5"), 1.2, Qt.DashLine)
                pen.setCosmetic(True)
                self._zw_rubber.setPen(pen)
                self._zw_rubber.setBrush(QBrush(QColor(30, 111, 197, 40)))
                self.scene().addItem(self._zw_rubber)
                event.accept()
                return

            if mode == ToolMode.ZOOM_MOUSE:
                scene_pt = self.mapToScene(event.position().toPoint())
                self.zoom_by(1.5, center_scene=scene_pt)
                event.accept()
                return

            if event.modifiers() & Qt.ShiftModifier:
                self._start_pan(event.position())
                event.accept()
                return

        if event.button() == Qt.RightButton and mode == ToolMode.ZOOM_MOUSE:
            scene_pt = self.mapToScene(event.position().toPoint())
            self.zoom_by(1 / 1.5, center_scene=scene_pt)
            event.accept()
            return

        # v0.1.624 (spec 012, RF-5) -- a press on a note box of Interpret
        # drags it; it is not a click on the surface under it
        if (event.button() == Qt.LeftButton and mode == ToolMode.SELECT
                and self._press_note(event)):
            return

        # v0.1.12 — generic scene_clicked emission for Interpret tools
        # (Add Query, the Query Slice Data picker). Plain left-click in
        # SELECT mode, and only if no other handler has consumed the
        # event.
        #
        # v0.1.86 — the guard used to include ``not event.isAccepted()``,
        # and a QMouseEvent for a button press arrives ALREADY ACCEPTED.
        # The condition was therefore never true and this signal was never
        # emitted, in any build, since v0.1.12. Everything downstream of
        # it was dead: the click that turns the previewed surface into a
        # Query, and the click that picks a slice for the Slice Data
        # panel. Both looked implemented and neither could fire.
        #
        # Reaching this line already means no handler consumed the event —
        # every branch above ends in ``event.accept(); return``. So the
        # position in the method IS the guard, and there is nothing left
        # to test.
        #
        # The test that covered this called the slot directly instead of
        # dispatching a mouse event, which is why it stayed green for
        # seventy-four versions. The new one sends a real QMouseEvent.
        if event.button() == Qt.LeftButton and mode == ToolMode.SELECT:
            scene_pt = self.mapToScene(event.position().toPoint())
            self.scene_clicked.emit(scene_pt.x(), scene_pt.y())

        super().mousePressEvent(event)

    def _press_note(self, event) -> bool:
        """Whether the press took a note box, which Qt then drags."""
        pos = event.position().toPoint()
        for item in self.items(pos):
            if getattr(item, "_is_note_box", False):
                self._dragged_note = item
                super().mousePressEvent(event)
                return True
        return False

    def _drag_note(self) -> None:
        """Say where the note box being dragged is; let it go if it is no
        longer drawn (the scene was rebuilt under the drag)."""
        item = self._dragged_note
        try:
            if item is not None and item.scene() is self.scene():
                self.note_dragged.emit(item._note_key, item.pos().x(),
                                       item.pos().y())
                return
        except RuntimeError:            # its C++ side is gone
            pass
        self._dragged_note = None

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        # v0.1.624 -- before anything else: the hover of Interpret draws the
        # result again, and would take away the box being dragged
        if self._dragged_note is not None:
            super().mouseMoveEvent(event)
            self._drag_note()
            return
        pt = self.mapToScene(event.position().toPoint())
        self.cursor_moved.emit(pt.x(), pt.y())
        self._last_cursor_scene = pt
        # v0.1.12 — generic scene_hovered for Interpret hover preview
        # (slip-surface preview when the cursor is over a grid centre).
        if self._tool_mode == ToolMode.SELECT:
            self.scene_hovered.emit(pt.x(), pt.y())

        # v0.1.3 — when a drawing tool is active, always resolve the
        # snap so glyphs (circle/X/dot) and ortho projection are shown
        # live — even if no vertex has been placed yet.
        if self._tool_mode.collects_points or self._tool_mode in (
            ToolMode.MOVE_VERTEX,
            ToolMode.INSERT_VERTEX,
            # v0.1.335 (D142a) — the circle the next click would add
            ToolMode.ADD_SURFACE_CR,
        ):
            snapped, _ = self._snap_point(pt)
            live_pt = (snapped.x(), snapped.y())
            if self._draw_points:
                self._update_draw_preview(live_cursor=live_pt)
            # Trigger a foreground repaint so the snap glyph updates
            self.viewport().update()

        # v0.1.469 (D357) -- the face the picked vertex would get, live
        if (self._tool_mode == ToolMode.SET_SARMA_ANGLE
                and self._sarma_pick is not None):
            theta, top = self._update_sarma_preview((pt.x(), pt.y()))
            self.status_message.emit(self._sarma_live_message(theta, top))

        # v0.1.2 — Drag vertex live
        if self._dragging_vertex is not None:
            bi, vi = self._dragging_vertex
            snapped = self._snap_xy(pt)
            self.vertex_moved.emit(bi, vi, snapped.x(), snapped.y())
            event.accept()
            return

        # v0.1.9 — Drag entire boundary live. v0.1.312 (D307) — as a
        # ghost. This branch assigned ``v.x`` on the project's own vertices,
        # which are frozen, so the first move raised, the boundary never
        # moved and no undo step was left; and it rebuilt the whole scene,
        # regions included, on every move. The ghost moves alone, and the
        # model is written once, on release.
        if (self._dragging_boundary is not None
                and self._drag_boundary_origin is not None):
            ox, oy = self._drag_boundary_origin
            bi = self._dragging_boundary
            if (self._drag_ghost is None
                    and 0 <= bi < len(self.project.boundaries)):
                self._drag_ghost = self._make_drag_ghost(
                    self.project.boundaries[bi])
            if self._drag_ghost is not None:
                self._drag_ghost.setPos(
                    self._drag_ghost_base + QPointF(pt.x() - ox, pt.y() - oy))
            event.accept()
            return

        if self._panning:
            delta = event.position() - self._pan_last_pos
            self._pan_last_pos = event.position()
            # v0.1.85 — make room BEFORE asking the scroll bars to move.
            # They cannot travel outside the scene rect, so without this
            # the drag stops dead at the edge of the model instead of
            # carrying on, which is the whole complaint.
            self._grow_scene_rect()
            self.horizontalScrollBar().setValue(
                self.horizontalScrollBar().value() - int(delta.x())
            )
            self.verticalScrollBar().setValue(
                self.verticalScrollBar().value() - int(delta.y())
            )
            event.accept()
            return

        if self._zw_rubber is not None and self._zw_start_scene is not None:
            scene_pt = self.mapToScene(event.position().toPoint())
            rect = QRectF(self._zw_start_scene, scene_pt).normalized()
            self._zw_rubber.setRect(rect)
            event.accept()
            return

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._dragged_note is not None:
            super().mouseReleaseEvent(event)
            if event.button() == Qt.LeftButton:
                self._drag_note()
                self._dragged_note = None
            return
        # v0.1.2 — finish vertex drag
        if self._dragging_vertex is not None and event.button() == Qt.LeftButton:
            bi, _ = self._dragging_vertex
            snapshot = self._vertex_drag_start_boundary
            self._dragging_vertex = None
            self._vertex_drag_start_boundary = None
            # v0.1.327 (D323) — the drop point's marker goes with the drag;
            # the next move draws it again if the mode still snaps
            self._last_snap = None
            self.viewport().update()
            shape = getattr(Qt, self._tool_mode.cursor_name, Qt.ArrowCursor)
            self.viewport().setCursor(QCursor(shape))
            # Emit so MainWindow can wrap the whole drag in a single
            # undoable command
            if snapshot is not None:
                self.vertex_drag_finished.emit(bi, snapshot)
            event.accept()
            return

        # v0.1.9 — finish boundary drag. v0.1.312 (D307) — the drag moved
        # only the ghost, so there is nothing to restore: MainWindow turns
        # the displacement into one undo step.
        if (self._dragging_boundary is not None
                and event.button() == Qt.LeftButton):
            bi = self._dragging_boundary
            origin = self._drag_boundary_origin
            self._cancel_boundary_drag()
            if (origin is not None
                    and 0 <= bi < len(self.project.boundaries)):
                pt = self.mapToScene(event.position().toPoint())
                dx = pt.x() - origin[0]
                dy = pt.y() - origin[1]
                if abs(dx) > 1e-9 or abs(dy) > 1e-9:
                    self.boundary_dragged.emit(bi, dx, dy)
            event.accept()
            return

        if self._panning and event.button() in (Qt.MiddleButton, Qt.LeftButton):
            self._end_pan()
            event.accept()
            return

        if (
            self._zw_rubber is not None
            and self._zw_start_scene is not None
            and event.button() == Qt.LeftButton
        ):
            rect = self._zw_rubber.rect()
            self.scene().removeItem(self._zw_rubber)
            self._zw_rubber = None
            start = self._zw_start_scene
            self._zw_start_scene = None

            if rect.width() > 1e-3 and rect.height() > 1e-3:
                self.fitInView(rect, Qt.KeepAspectRatio)
                t = self.transform()
                if t.m22() > 0:
                    t.scale(1.0, -1.0)
                    self.setTransform(t)
            else:
                self.zoom_by(1.5, center_scene=start)
            event.accept()
            return

        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        # v0.1.3: Drawing is now finished with right-click.
        # Double-click has no special behaviour for boundary drawing.
        super().mouseDoubleClickEvent(event)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        # v0.1.335 (D142a) — Enter in Add Surface (centre and radius) types
        # what was not clicked: the radius after a centre, or both.
        if (event.key() in (Qt.Key_Return, Qt.Key_Enter)
                and self._tool_mode == ToolMode.ADD_SURFACE_CR):
            centre = self._draw_points[0] if self._draw_points else None
            self._draw_points.clear()
            self._update_draw_preview()
            self.centre_radius_typed.emit(centre)
            event.accept()
            return
        # v0.1.469 (D357) -- Enter in Set Sarma Face Angles types the angle
        # of the picked vertex
        if (event.key() in (Qt.Key_Return, Qt.Key_Enter)
                and self._tool_mode == ToolMode.SET_SARMA_ANGLE):
            pick = self._sarma_pick
            if pick is not None and self._sarma_vertex_holds(pick):
                self._release_sarma_pick()
                self.sarma_angle_typed.emit(*pick)
            elif pick is None:
                self.status_message.emit(tr(
                    "Click an interior vertex of a non-circular surface."))
            else:
                self._release_sarma_pick()
                self.status_message.emit(tr(
                    "The surface changed after its vertex was picked; click "
                    "the vertex again."))
            event.accept()
            return
        # v0.1.4 — Enter closes External/Material polygons;
        # otherwise finishes as an open polyline.
        if (event.key() in (Qt.Key_Return, Qt.Key_Enter)
                and self._tool_mode.collects_points
                and len(self._draw_points) >= 2):
            self._finish_drawing(
                force_close=self._tool_mode.draws_closed_polygon
            )
            event.accept()
            return
        if event.key() == Qt.Key_Escape:
            # v0.1.312 (D307) — a boundary drag in progress first, as a
            # drawing: the tool stays, and a second Esc leaves it
            if self._dragging_boundary is not None:
                self._cancel_boundary_drag()
                event.accept()
                return
            # v0.1.336 (D142b) — a Scale / Rotate with its boundary picked:
            # the boundary is let go and the tool stays, as a drawing's points
            if self._transform_target is not None:
                self._clear_transform_target()
                event.accept()
                return
            # Cancel any drawing in progress first
            if self._draw_points:
                self._cancel_drawing()
                event.accept()
                return
            # v0.1.469 (D357) -- the vertex of Set Sarma Face Angles, as a
            # drawing's points: the tool stays, and a second Esc leaves it
            if self._sarma_pick is not None:
                self._release_sarma_pick()
                self.status_message.emit(tr("Vertex let go."))
                event.accept()
                return
            self.set_tool_mode(ToolMode.SELECT)
            self.escape_pressed.emit()
            event.accept()
            return
        super().keyPressEvent(event)

    # ==================================================================
    # Pan helpers
    # ==================================================================
    def _start_pan(self, pos: QPointF) -> None:
        self._panning = True
        self._pan_last_pos = pos
        self.viewport().setCursor(QCursor(Qt.ClosedHandCursor))

    def _end_pan(self) -> None:
        self._panning = False
        shape = getattr(Qt, self._tool_mode.cursor_name, Qt.ArrowCursor)
        self.viewport().setCursor(QCursor(shape))

    # ==================================================================
    # Background
    # ==================================================================
    def _pixels_per_unit(self) -> float:
        return abs(self.transform().m11())

    # ==================================================================
    # v0.1.9 — W/P/D labels on water surfaces, as the reference draws them
    # ==================================================================
    def _draw_water_surface_label(self, scene, boundary, letter: str, color) -> None:
        """Draw a small letter label centred above a water-surface polyline.

        The reference's convention: W on a Water Table, P on a Piezometric
        Line, D on a Drawdown Line. The label sits at the midpoint of the
        polyline, slightly above, and uses ItemIgnoresTransformations
        so it stays a fixed size regardless of zoom.
        """
        from PySide6.QtGui import QFont
        # v0.1.61 — QGraphicsItem was used below without ever being
        # imported, in this module or any other, so drawing the W / P / D
        # letter raised NameError and took the whole canvas repaint down
        # with it. Any project with a water surface hit it; it survived
        # because no test drew one.
        from PySide6.QtWidgets import (QGraphicsEllipseItem, QGraphicsItem,
                                       QGraphicsTextItem)
        verts = boundary.polyline.vertices
        if len(verts) < 2:
            return

        # Midpoint along the polyline (by total length)
        total = 0.0
        for i in range(len(verts) - 1):
            total += math.hypot(
                verts[i + 1].x - verts[i].x,
                verts[i + 1].y - verts[i].y,
            )
        if total < 1e-9:
            return
        target = total / 2.0
        acc = 0.0
        mx, my = verts[0].x, verts[0].y
        for i in range(len(verts) - 1):
            seg = math.hypot(
                verts[i + 1].x - verts[i].x,
                verts[i + 1].y - verts[i].y,
            )
            if acc + seg >= target:
                t = (target - acc) / seg
                mx = verts[i].x + t * (verts[i + 1].x - verts[i].x)
                my = verts[i].y + t * (verts[i + 1].y - verts[i].y)
                break
            acc += seg

        # Background circle anchored at the midpoint, in scene coords
        # so it scales with zoom. Diameter ~2% of bbox short side, with
        # min 0.5 m and max 5 m (heuristic for typical slope models).
        try:
            xmin, ymin, xmax, ymax = self.project.bounding_box()
            bbox_min = min(xmax - xmin, ymax - ymin)
            R = max(0.5, min(5.0, bbox_min * 0.015))
        except Exception:
            R = 1.0

        bg = QGraphicsEllipseItem(mx - R, my - R, 2 * R, 2 * R)
        bg.setBrush(QBrush(QColor(255, 255, 255, 230)))
        pen = QPen(color, 0)
        pen.setCosmetic(True)
        pen.setWidthF(1.5)
        bg.setPen(pen)
        bg.setZValue(20.0)
        scene.addItem(bg)

        # Letter, centred. QGraphicsTextItem uses HTML for colour.
        # We use boundingRect.center() to centre the glyph in the disc.
        text = QGraphicsTextItem()
        text.setHtml(
            f'<div style="color:{color.name()}; '
            f'font-family:Arial; font-weight:bold; '
            f'font-size:14pt;">{letter}</div>'
        )
        text.setFlag(QGraphicsItem.ItemIgnoresTransformations, True)
        text.setZValue(21.0)
        # v0.1.601 (D521) -- at the midpoint, and centred on it by the item's
        # OWN transformation, which is in pixels because the item ignores
        # the view's. The offset was added to the position, in metres, and
        # divided by ``max(1, m22)`` with an ``m22`` the y flip makes
        # negative: the letter went half its height in pixels down as metres.
        text.setPos(mx, my)
        br = text.boundingRect()
        text.setTransform(QTransform.fromTranslate(
            -br.center().x(), -br.center().y()))
        scene.addItem(text)

    # ==================================================================
    # v0.1.8 — Slip-circle search grid visualisation
    # ==================================================================
    def _draw_sarma_rays(self, scene, polyline, length,
                         context=None) -> None:
        """v0.1.465 (D357) -- the face angles given at the vertices of a
        user's polyline, as dotted rays of ``length`` from each vertex up
        into the mass, all in ONE path item (one pen per surface; D395 is
        handled in ``pyproject.toml``, not by the kind of item).

        v0.1.469 (the owner's decision) -- each ray reaches where the face
        leaves the ground, by the method's own rule (``vertex_face``): what
        is drawn is the face the method will cut. ``length`` is kept for a
        face that does not leave the ground, which the method refuses.
        ``context`` is the ground ``face_context`` read once for the whole
        drawing (the review of v0.1.469: 16 ms per ray with 5000 vertices
        of ground, read again for each)."""
        import math as _m
        from PySide6.QtGui import QPainterPath
        from ogr_slip2d.sarma.wedges import vertex_face
        from ogr_core.geometry.user_polyline import (checked_points,
                                                     split_vertex_data)
        # only what the rule accepts: an angle "abc" in a hand-edited file
        # broke the drawing of the whole scene (the review of v0.1.465)
        try:
            data, _bad = split_vertex_data(
                checked_points(polyline.points),
                getattr(polyline, "vertex_data", None))
        except ValueError:
            return
        path = None
        for (x, y), datum in data.items():
            angle = datum.get("angle")
            if angle is None:
                continue
            t = _m.radians(float(angle) % 180.0)
            _theta, top = vertex_face(self.project, x, y, float(angle),
                                      context=context)
            if path is None:
                path = QPainterPath()
            path.moveTo(x, y)
            if top is not None:
                path.lineTo(*top)
            else:
                path.lineTo(x + length * _m.cos(t), y + length * _m.sin(t))
        if path is None:
            return
        from PySide6.QtWidgets import QGraphicsPathItem
        item = QGraphicsPathItem(path)
        pen = QPen(QColor("#7b2cbf"), 1.0, Qt.PenStyle.DotLine)
        pen.setCosmetic(True)
        item.setPen(pen)
        item.setZValue(8.0)
        scene.addItem(item)

    def _draw_user_surfaces(self, scene) -> None:
        """Draw the slip surfaces the user defined by hand (D58).

        The WHOLE circle plus a mark at the centre, which is what the
        reference shows while one is being defined, and it is not the same
        picture as the analysed arc: the arc is bounded by where it meets
        the ground, and those endpoints are a RESULT. Before a run there is
        nothing to bound it with, and inventing the bound here would mean
        two places deciding where a surface starts.

        So the split is: model view draws the circle, result view draws the
        analysed arc — the latter through the ordinary population, since
        v0.1.157 puts the user's surfaces in ``SearchResult.valid()``.

        ``SlipSurfaceItem`` cannot be reused for this. Its circular branch
        is guarded by ``x_left is not None and x_right is not None``, so a
        circle without endpoints yields an EMPTY path — it would draw
        nothing at all, which is how this action spent its whole life.
        """
        from PySide6.QtGui import QPainterPath
        from PySide6.QtWidgets import (QGraphicsEllipseItem, QGraphicsLineItem,
                                       QGraphicsPathItem)

        surfaces = getattr(self.project, "user_surfaces", None) or ()
        polylines = getattr(self.project, "user_polylines", None) or ()
        colour = QColor("#7b2cbf")
        # v0.1.469 -- the ground the stored rays reach, read once
        context = None
        if any(getattr(up, "vertex_data", None) for up in polylines):
            from ogr_slip2d.sarma.wedges import face_context
            context = face_context(self.project)
        # v0.1.427 (D357) -- the polylines, dashed in the same colour, as they
        # were given: their ends are put on the External Boundary when they
        # are analysed, not here, for the reason the circles are drawn whole.
        # One path item per surface, not one line item per segment. That
        # does NOT avoid D395: v0.1.428 wrote here that a path item's
        # ``setPen`` loses nothing on Python 3.11 with PySide6 6.12.0, but
        # the probe of 739885e had aborted after its first two candidates on
        # 3.11 and never measured it. Each candidate in its own process
        # (v0.1.483, run 45127694244, tag archivo/dev-d395-medida): on Linux
        # nearly every QGraphicsItem setter loses one, the path item's too.
        # What protects the user is the exclusion of 6.12.0 below 3.12 in
        # ``pyproject.toml`` (tests/test_pyside_none_refcount_v1483.py).
        # A stored polyline that is not a surface (a hand-edited file) is
        # drawn as given, so the user sees what the run refuses; one with
        # fewer than two points, or a coordinate that is not a finite
        # number, has nothing to draw.
        for up in polylines:
            try:
                drawable = len(up.points) >= 2 and all(
                    math.isfinite(float(c)) for pt in up.points
                    for c in (pt[0], pt[1]))
            except (TypeError, ValueError, IndexError):
                drawable = False
            if not drawable:
                continue
            path = QPainterPath()
            path.moveTo(*up.points[0])
            for x, y in up.points[1:]:
                path.lineTo(x, y)
            pen = QPen(colour, self.display_options.line_width)
            pen.setCosmetic(True)
            pen.setStyle(Qt.DashLine)
            item = QGraphicsPathItem(path)
            item.setPen(pen)
            item.setZValue(8.0)
            scene.addItem(item)
            # v0.1.465 (D357) -- its given face angles, dotted, a fifth of
            # its width long
            xs = [float(pt[0]) for pt in up.points]
            self._draw_sarma_rays(scene, up, 0.2 * (max(xs) - min(xs)),
                                  context)
        if not surfaces:
            return
        for c in surfaces:
            pen = QPen(colour, self.display_options.line_width)
            pen.setCosmetic(True)
            pen.setStyle(Qt.DashLine)
            item = QGraphicsEllipseItem(QRectF(
                c.centre_x - c.radius, c.centre_y - c.radius,
                2.0 * c.radius, 2.0 * c.radius))
            item.setPen(pen)
            item.setZValue(8.0)
            scene.addItem(item)
            # The centre, as a small cross in model units scaled to the
            # circle, so it stays visible at any zoom without a fixed size
            # in pixels pretending to be a length.
            arm = max(c.radius * 0.02, 1e-9)
            solid = QPen(colour, self.display_options.line_width)
            solid.setCosmetic(True)
            for x1, y1, x2, y2 in (
                    (c.centre_x - arm, c.centre_y, c.centre_x + arm, c.centre_y),
                    (c.centre_x, c.centre_y - arm, c.centre_x, c.centre_y + arm)):
                mark = QGraphicsLineItem(x1, y1, x2, y2)
                mark.setPen(solid)
                mark.setZValue(8.0)
                scene.addItem(mark)

    def _draw_focus_objects(self, scene) -> None:
        """Draw each focus object of the search where it is.

        v0.1.604 (D514) -- they were stored, listed and applied, and drawn
        nowhere: the user could not see what was narrowing the search. One
        the engine does not read (``valid``), or with a coordinate that is
        not a finite number, has nothing to draw."""
        pick = self._boundary_pick_tolerance()
        for focus in getattr(self.project, "focus_objects", None) or ():
            try:
                drawable = focus.valid and all(
                    len(pt) == 2 and all(math.isfinite(float(c))
                                         for c in (*pt, focus.tolerance))
                    for pt in focus.points)
            except (AttributeError, KeyError, TypeError, ValueError):
                drawable = False
            if drawable:
                item = FocusItem(focus, pick)
                scene.addItem(item)
                self._focus_items.append(item)

    def _draw_slope_limits(self, scene) -> None:
        """Draw the Slope Limit markers on the ground profile.

        v0.1.146 — until now the Slope Limits were invisible: they were
        editable, saved, and applied by every search, and nothing on the
        canvas said where they were. A model narrowed to a window near the
        toe looked exactly like one that was not.

        Only EXPLICIT limits are drawn. Automatic ones sit at the ends of
        the ground profile, where a marker would say nothing that the
        profile does not already say, and would suggest a restriction the
        model has not made. Defect D50 added the second window, so there
        may be two markers or four.
        """
        from PySide6.QtGui import QPen, QPolygonF
        from PySide6.QtCore import QPointF
        from PySide6.QtWidgets import QGraphicsPolygonItem

        s = self.project.settings.search
        if s.slope_limit_left is None or s.slope_limit_right is None:
            return
        xs = [s.slope_limit_left, s.slope_limit_right]
        if s.slope_limit_left_2 is not None and s.slope_limit_right_2 is not None:
            xs += [s.slope_limit_left_2, s.slope_limit_right_2]

        try:
            from ogr_core.geometry.ground import ground_surface
            from ogr_core.geometry import BoundaryType
            ext = None
            for b in self.project.boundaries:
                if b.btype == BoundaryType.EXTERNAL:
                    ext = b
                    break
            if ext is None:
                return
            # ``ground_surface`` returns a Polyline; the vertices are what
            # the interpolation below walks.
            top = list(ground_surface(ext).vertices)
        except Exception:  # noqa: BLE001
            return
        if not top or len(top) < 2:
            return

        # Marker half-width in PIXELS converted to model units, not a
        # fraction of the scene rect: the scene grows as the user pans,
        # and a marker derived from it would swell with it. Same reasoning
        # (and the same v0.1.85 lesson) as the search-grid crosses above.
        half = 1.0
        try:
            ppu = self._pixels_per_unit()
            if ppu > 0:
                half = max(0.4, 5.0 / ppu)
        except Exception:  # noqa: BLE001
            pass

        pen = QPen(QColor(30, 140, 60), 0.9)
        pen.setCosmetic(True)
        brush = QBrush(QColor(60, 190, 90, 200))
        for x in xs:
            y = self._ground_y_at(top, x)
            if y is None:
                continue
            # A triangle sitting ON the profile, apex down at the limit.
            tri = QPolygonF([QPointF(x - half, y + 2.2 * half),
                             QPointF(x + half, y + 2.2 * half),
                             QPointF(x, y)])
            item = QGraphicsPolygonItem(tri)
            item.setPen(pen)
            item.setBrush(brush)
            item.setZValue(12)
            item.setToolTip(tr("Slope limit at x = %.4f") % x)
            scene.addItem(item)

    @staticmethod
    def _ground_y_at(top, x: float):
        """Elevation of the ground profile at ``x``, or None if off it."""
        if x < top[0].x or x > top[-1].x:
            return None
        for a, b in zip(top, top[1:]):
            if a.x <= x <= b.x:
                if abs(b.x - a.x) < 1e-12:
                    return max(a.y, b.y)
                t = (x - a.x) / (b.x - a.x)
                return a.y + t * (b.y - a.y)
        return None

    def _draw_slip_search_grid(self, scene) -> None:
        """Draw the rectangular search grid as small × markers.

        If the user has defined a grid (Add Grid), uses those bounds.
        Otherwise falls back to the auto-computed grid (above the slope).
        """
        from PySide6.QtGui import QPen
        from PySide6.QtWidgets import QGraphicsLineItem, QGraphicsRectItem

        s = self.project.settings.search
        if s.grid_x_min is None or s.grid_x_max is None:
            # Auto grid — derive from bbox
            try:
                xmin, ymin, xmax, ymax = self.project.bounding_box()
            except Exception:
                return
            dx, dy = xmax - xmin, ymax - ymin
            gx = (xmin + 0.2 * dx, xmax - 0.2 * dx)
            gy = (ymax, ymax + 0.8 * dy)
            is_auto = True
        else:
            gx = (s.grid_x_min, s.grid_x_max)
            gy = (s.grid_y_min, s.grid_y_max)
            is_auto = False

        nx = max(2, s.grid_nx)
        ny = max(2, s.grid_ny)

        # Outline rectangle
        rect_pen = QPen(
            QColor(120, 120, 220, 180) if not is_auto else QColor(160, 160, 160, 120),
            0.8,
        )
        rect_pen.setCosmetic(True)
        rect_pen.setStyle(Qt.DashLine)
        rect = QGraphicsRectItem(
            gx[0], gy[0], gx[1] - gx[0], gy[1] - gy[0],
        )
        rect.setPen(rect_pen)
        rect.setZValue(1)
        scene.addItem(rect)

        # Cross markers at each centre
        cross_pen = QPen(
            QColor(80, 80, 200) if not is_auto else QColor(140, 140, 140),
            0.7,
        )
        cross_pen.setCosmetic(True)
        # Cross half-size: a constant number of PIXELS, expressed in scene
        # units. v0.1.85 — this used to be derived from the scene rect,
        # which is now allowed to grow as the user pans; the crosses would
        # have swollen with it. Pixels per unit is the quantity that was
        # meant all along, and it does not depend on how far anyone has
        # scrolled.
        sz = 0.8
        try:
            ppu = self._pixels_per_unit()
            if ppu > 0:
                sz = max(0.5, 4.0 / ppu)
        except Exception:  # noqa: BLE001
            pass

        # v0.1.17 — grid_nx/grid_ny are the number of INTERVALS (the
        # reference's convention), so there are (nx+1)·(ny+1) centre points.
        nxp = nx + 1
        nyp = ny + 1
        for i in range(nxp):
            for j in range(nyp):
                xc = gx[0] + (gx[1] - gx[0]) * i / (nxp - 1)
                yc = gy[0] + (gy[1] - gy[0]) * j / (nyp - 1)
                line1 = QGraphicsLineItem(xc - sz, yc, xc + sz, yc)
                line2 = QGraphicsLineItem(xc, yc - sz, xc, yc + sz)
                line1.setPen(cross_pen)
                line2.setPen(cross_pen)
                line1.setZValue(2)
                line2.setZValue(2)
                scene.addItem(line1)
                scene.addItem(line2)

    # ==================================================================
    # v0.1.7 — Tension Crack zone visualisation
    # ==================================================================
    def _ground_polyline(self):
        """Upper envelope of the external boundary, or None.

        v0.1.84 — delegates to :func:`ogr_core.geometry.ground_surface`,
        the same function the slicer and the searches use. What was here
        kept the vertices with ``y >= (y_min + y_max) / 2``, which on the
        Ej_2 reference model discards every vertex of the lower half of
        the profile and returns only its right-hand quarter — so the
        tension-crack zone was being drawn against a ground surface that
        stopped short of most of the slope.
        """
        external = self.project.external_boundary()
        if external is None:
            return None
        if not external.polyline.vertices:
            return None
        from ogr_core.geometry import ground_surface
        return ground_surface(external)

    def _draw_ponded_water(self, scene, opts) -> None:
        """Fill and/or hatch the ponded-water region.

        Ponded water is what a water table (or a drawdown line) defines
        when it is drawn above the external boundary — the body of still
        water resting on the slope. It is NOT created by a piezometric
        line, which is why this only looks at the ponding boundary types.
        """
        from PySide6.QtGui import QBrush, QPen, QPolygonF
        from PySide6.QtCore import QPointF
        from PySide6.QtWidgets import QGraphicsLineItem, QGraphicsPolygonItem

        from ogr_core.hydraulic.ponded_water import (
            PONDING_BOUNDARY_TYPES,
            _FEA_METHODS,
            _fea_level_at,
        )
        from ogr_core.geometry import envelope_y_at
        from ogr_core.hydraulic.pore_pressure import _interp_y_on_polyline

        ground = self._ground_polyline()
        if ground is None:
            return
        surfaces = [b for b in self.project.boundaries
                    if b.btype in PONDING_BOUNDARY_TYPES
                    and b.visible and self._type_visible(b.btype)]
        # v0.1.65 — a seepage analysis prescribes its reservoir through the
        # boundary conditions instead of a drawn polyline. It loads the
        # slope exactly like a drawn one, so it has to be visible like one:
        # a load the user cannot see is a load the user cannot check.
        levels = [(lambda x, wb=wb: _interp_y_on_polyline(wb.polyline, x))
                  for wb in surfaces]
        if self.project.settings.groundwater.method in _FEA_METHODS:
            from ogr_core.hydraulic.ponded_water import _fea_ponding_polyline
            if _fea_ponding_polyline(self.project):
                levels.append(lambda x: _fea_level_at(self.project, x))
        if not levels:
            return

        gx = [v.x for v in ground.vertices]
        x_min, x_max = min(gx), max(gx)
        if x_max <= x_min:
            return

        blue = QColor(60, 130, 220)
        pen = QPen(blue, 0.8)
        pen.setCosmetic(True)
        # Sample densely enough that the region outline follows both the
        # ground breaks and the water surface.
        n = max(60, int((x_max - x_min) / 1.0))
        step = (x_max - x_min) / n

        for level_at in levels:
            # Walk the sampled columns, collecting maximal runs where the
            # water surface is above the ground; each run is one pond.
            run: list[tuple[float, float, float]] = []
            for i in range(n + 1):
                x = x_min + step * i
                # v0.1.114 — el perfil escalona en una cara vertical,
                # y ahi interpolar el primer tramo da la rama que toque.
                y_g = envelope_y_at(ground, x)
                y_w = level_at(x)
                wet = (y_g is not None and y_w is not None and y_w > y_g)
                if wet:
                    run.append((x, y_g, y_w))
                    continue
                self._emit_pond_run(scene, run, opts, blue, pen,
                                    QPolygonF, QPointF, QBrush,
                                    QGraphicsPolygonItem, QGraphicsLineItem)
                run = []
            self._emit_pond_run(scene, run, opts, blue, pen,
                                QPolygonF, QPointF, QBrush,
                                QGraphicsPolygonItem, QGraphicsLineItem)

    @staticmethod
    def _emit_pond_run(scene, run, opts, blue, pen, QPolygonF, QPointF,
                       QBrush, QGraphicsPolygonItem, QGraphicsLineItem):
        """Render one contiguous ponded stretch."""
        if len(run) < 2:
            return
        if getattr(opts, "ponded_water_fill", False):
            poly = QPolygonF([QPointF(x, yw) for x, _, yw in run]
                             + [QPointF(x, yg) for x, yg, _ in reversed(run)])
            item = QGraphicsPolygonItem(poly)
            fill = QColor(blue)
            fill.setAlpha(60)
            item.setBrush(QBrush(fill))
            item.setPen(QPen(Qt.NoPen))
            item.setZValue(1)
            scene.addItem(item)
        if getattr(opts, "ponded_water_hatch", True):
            # Same vertical-line idiom as the tension-crack pattern, so
            # the two water regions read alike.
            span = run[-1][0] - run[0][0]
            n_lines = max(4, int(span / 2.0))
            for k in range(n_lines + 1):
                t = k / n_lines
                idx = min(len(run) - 1, int(t * (len(run) - 1)))
                x, y_g, y_w = run[idx]
                line = QGraphicsLineItem(x, y_g, x, y_w)
                line.setPen(pen)
                line.setZValue(2)
                scene.addItem(line)

    def _draw_tension_crack_pattern(self, scene, tc_boundary) -> None:
        """Draw the vertical-line pattern of the Tension Crack zone.

        Blue lines = water-filled portion. Gray lines = dry portion.
        The pattern density is 1 line per ~2 m of horizontal extent
        (auto-scaled to the bbox of the crack).
        """
        from PySide6.QtGui import QPen
        from PySide6.QtCore import QPointF
        from PySide6.QtWidgets import QGraphicsLineItem
        from ogr_core.geometry import envelope_y_at
        from ogr_core.hydraulic.pore_pressure import _interp_y_on_polyline

        external = self.project.external_boundary()
        if external is None:
            return
        # Build the ground surface polyline from the External upper edge
        ground_verts = []
        ext_verts = list(external.polyline.vertices)
        if not ext_verts:
            return
        # Approximate "upper" surface: vertices sorted by y descending
        # then taking those above the horizontal midpoint of bbox
        ymin = min(v.y for v in ext_verts)
        ymax = max(v.y for v in ext_verts)
        y_mid = 0.5 * (ymin + ymax)
        ground_verts = sorted(
            [v for v in ext_verts if v.y >= y_mid],
            key=lambda v: v.x,
        )
        if len(ground_verts) < 2:
            ground_verts = sorted(ext_verts, key=lambda v: v.x)
        from ogr_core.geometry import Polyline as _PL
        ground = _PL(vertices=ground_verts, closed=False)

        tc_verts = tc_boundary.polyline.vertices
        if len(tc_verts) < 2:
            return
        x_min = min(v.x for v in tc_verts)
        x_max = max(v.x for v in tc_verts)
        if x_max <= x_min:
            return

        # Resolve water level inside the crack (using project tc props)
        wt = next(
            (b for b in self.project.boundaries
             if b.btype == BoundaryType.WATER_TABLE),
            None,
        )
        piezos = {
            b.id: b for b in self.project.boundaries
            if b.btype == BoundaryType.PIEZOMETRIC
        }
        props = self.project.tension_crack_properties

        # Draw vertical lines spaced ~2 m apart
        n_lines = max(5, int((x_max - x_min) / 2.0))
        blue_pen = QPen(QColor(60, 130, 220), 0.8)
        blue_pen.setCosmetic(True)
        gray_pen = QPen(QColor(140, 140, 140), 0.8)
        gray_pen.setCosmetic(True)

        for i in range(n_lines + 1):
            x = x_min + (x_max - x_min) * i / n_lines
            y_top = envelope_y_at(ground, x)
            y_bot = _interp_y_on_polyline(tc_boundary.polyline, x)
            if y_top is None or y_bot is None or y_top <= y_bot:
                continue
            water_y = props.water_level_at(
                x=x,
                crack_top_y=y_top,
                crack_bottom_y=y_bot,
                water_table=wt,
                piezos=piezos,
            )
            water_y = max(y_bot, min(y_top, water_y))
            # Lower part (water): blue
            if water_y > y_bot:
                line_blue = QGraphicsLineItem(x, y_bot, x, water_y)
                line_blue.setPen(blue_pen)
                line_blue.setZValue(2)
                scene.addItem(line_blue)
            # Upper part (dry/air): gray
            if y_top > water_y:
                line_gray = QGraphicsLineItem(x, water_y, x, y_top)
                line_gray.setPen(gray_pen)
                line_gray.setZValue(2)
                scene.addItem(line_gray)

    def drawBackground(self, painter: QPainter, rect: QRectF) -> None:  # noqa: N802
        super().drawBackground(painter, rect)
        if self.display_options.show_grid and not self.result_only:
            self._draw_grid(painter, rect)

    @property
    def ruler_shown(self) -> bool:
        """Whether the ruler is over the drawing."""
        return self.display_options.show_ruler and not self.result_only

    def paintEvent(self, event) -> None:  # noqa: N802
        """Scene first, then the ruler on top of it, in viewport space.

        v0.1.85 — the ruler used to be drawn from ``drawBackground``, which
        paints into the SCENE layer. It reset the transform and wrote its
        labels at viewport coordinates, so the text belonged to the window
        but lived in the layer Qt scrolls: pan the drawing and the labels
        travelled with it, while the newly exposed strip got a fresh set
        painted at the right place. The result was several shifted columns
        of numbers stacked across the middle of the model — the
        "coordinates doing strange things" of the report.

        An overlay has to be painted after the scene, over the whole
        viewport, every time. Hence here, and hence FullViewportUpdate in
        the constructor.
        """
        super().paintEvent(event)
        if not self.ruler_shown:
            return
        painter = QPainter(self.viewport())
        try:
            self._draw_ruler(painter)
        finally:
            painter.end()

    def paint_view(self, painter: QPainter) -> None:
        """What is on the screen, on another device (v0.1.638, D562): the
        view, and the ruler, which ``render`` does not know."""
        self.render(painter)
        if self.ruler_shown:
            self._draw_ruler(painter)

    # v0.1.3 — overlay: snap glyphs and OSNAP extension lines
    def drawForeground(self, painter: QPainter, rect: QRectF) -> None:  # noqa: N802
        super().drawForeground(painter, rect)
        from .snap_engine import SnapKind
        snap = self._last_snap
        if snap is None or snap.kind == SnapKind.NONE:
            # No active snap — nothing to draw
            if snap is None or not snap.extension_lines:
                return

        ppu = self._pixels_per_unit() or 1.0

        # Save and reset transform so glyphs are screen-space (constant size)
        painter.save()

        # 1. Extension lines (dashed red) — scene-space so they follow the axes
        if snap is not None and snap.extension_lines:
            pen = QPen(QColor(220, 40, 40, 180), 0.8, Qt.DashLine)
            pen.setCosmetic(True)
            painter.setPen(pen)
            # Clip to the visible rect so infinite lines don't crash rendering
            vr = rect
            for a, b in snap.extension_lines:
                # Clip the (effectively infinite) line to ``rect``
                p1 = QPointF(max(vr.left(), min(vr.right(), a.x)),
                             max(vr.top(), min(vr.bottom(), a.y)))
                p2 = QPointF(max(vr.left(), min(vr.right(), b.x)),
                             max(vr.top(), min(vr.bottom(), b.y)))
                # Horizontal vs vertical detection
                if abs(a.y - b.y) < 1e-9:
                    y = a.y
                    if vr.top() <= y <= vr.bottom():
                        painter.drawLine(
                            QPointF(vr.left(), y), QPointF(vr.right(), y)
                        )
                elif abs(a.x - b.x) < 1e-9:
                    x = a.x
                    if vr.left() <= x <= vr.right():
                        painter.drawLine(
                            QPointF(x, vr.top()), QPointF(x, vr.bottom())
                        )

        # 2. Snap glyph at the snapped point — screen-space so it doesn't
        #    zoom with the model
        if snap is not None and snap.kind != SnapKind.NONE:
            sx, sy = snap.point.x, snap.point.y
            painter.resetTransform()
            # v0.1.631 — a QPointF from here on: mapFromScene gives a QPoint,
            # and adding the QPointF offsets below to one raises in PySide6
            # 6.12.0, so four of the glyphs were never painted
            screen_pt = QPointF(self.mapFromScene(QPointF(sx, sy)))
            pen = QPen(QColor("#ffa500"), 2.0)
            pen.setCosmetic(False)
            painter.setPen(pen)

            if snap.kind == SnapKind.VERTEX:
                # Circle around vertex
                r = 8
                painter.drawEllipse(screen_pt, r, r)
            elif snap.kind == SnapKind.LINE:
                # Draw an X
                r = 7
                painter.drawLine(
                    screen_pt + QPointF(-r, -r), screen_pt + QPointF(r, r)
                )
                painter.drawLine(
                    screen_pt + QPointF(-r, r), screen_pt + QPointF(r, -r)
                )
            elif snap.kind == SnapKind.GRID:
                # Small square
                r = 4
                painter.drawRect(
                    screen_pt.x() - r, screen_pt.y() - r, 2 * r, 2 * r
                )
            elif snap.kind == SnapKind.ENDPOINT:
                # Filled square
                r = 5
                painter.setBrush(QBrush(QColor("#ffa500")))
                painter.drawRect(
                    screen_pt.x() - r, screen_pt.y() - r, 2 * r, 2 * r
                )
                painter.setBrush(QBrush(Qt.NoBrush))
            elif snap.kind == SnapKind.EXTENSION:
                # Small diamond
                r = 5
                pts = [
                    screen_pt + QPointF(0, -r), screen_pt + QPointF(r, 0),
                    screen_pt + QPointF(0, r), screen_pt + QPointF(-r, 0),
                ]
                painter.drawPolyline(pts + [pts[0]])
            elif snap.kind in (SnapKind.ORTHO_H, SnapKind.ORTHO_V):
                # Right-angle glyph
                r = 8
                painter.drawLine(
                    screen_pt + QPointF(-r, 0), screen_pt + QPointF(0, 0)
                )
                painter.drawLine(
                    screen_pt + QPointF(0, 0), screen_pt + QPointF(0, -r)
                )

        painter.restore()

    def _draw_grid(self, painter: QPainter, rect: QRectF) -> None:
        scale = self._pixels_per_unit()
        if scale <= 0:
            return
        # v0.1.15 fix — guard against the start-up glitch. When the
        # widget is first constructed the viewport has no real size yet,
        # so fitInView produces an absurd scale → step ≈ 0 → thousands of
        # grid lines pile up at the origin and render as a dense pixel
        # block. Skip drawing until the view is sized and the number of
        # grid lines within the visible rect is reasonable.
        if (not self.viewport().rect().isValid()
                or self.viewport().width() < 2
                or self.viewport().height() < 2):
            return
        step = nice_step(60.0 / scale)
        if step <= 0:
            return
        # If the step would produce an unreasonable number of lines in
        # the visible rect (scale blew up before the first real layout),
        # bail out rather than drawing the dense block.
        if rect.width() / step > 2000 or rect.height() / step > 2000:
            return

        from ogr_gui.themes import theme_color
        pen_minor = QPen(QColor(theme_color("grid_minor")))
        pen_minor.setCosmetic(True)
        pen_major = QPen(QColor(theme_color("grid_major")))
        pen_major.setCosmetic(True)

        x0 = math.floor(rect.left() / step) * step
        x1 = math.ceil(rect.right() / step) * step
        y0 = math.floor(rect.top() / step) * step
        y1 = math.ceil(rect.bottom() / step) * step

        x = x0
        while x <= x1:
            is_major = abs(round(x / (step * 5)) * (step * 5) - x) < 1e-9
            painter.setPen(pen_major if is_major else pen_minor)
            painter.drawLine(QPointF(x, rect.top()), QPointF(x, rect.bottom()))
            x += step
        y = y0
        while y <= y1:
            is_major = abs(round(y / (step * 5)) * (step * 5) - y) < 1e-9
            painter.setPen(pen_major if is_major else pen_minor)
            painter.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
            y += step

    #: What the labels of the ruler take of the left and the bottom edges
    #: (v0.1.625, spec 012 RF-12), for who stands over the view
    RULER_PX = (36, 16)

    def _draw_ruler(self, painter: QPainter) -> None:
        """Axis labels along the bottom and left edges of the viewport.

        Painted in viewport coordinates by :meth:`paintEvent`. It takes no
        scene rect on purpose: the labels belong to the window, not to the
        drawing, and passing one invited the mistake this used to make.
        """
        scale = self._pixels_per_unit()
        if scale <= 0:
            return
        vr = self.viewport().rect()
        if not vr.isValid() or vr.width() < 2 or vr.height() < 2:
            return
        step = nice_step(120.0 / scale)
        if step <= 0:
            return

        painter.save()
        font = QFont(); font.setPointSize(8)
        painter.setFont(font)
        from ogr_gui.themes import theme_color
        painter.setPen(QColor(theme_color("ruler_text")))

        xmin_scene = self.mapToScene(vr.bottomLeft()).x()
        xmax_scene = self.mapToScene(vr.bottomRight()).x()
        # A label every ``step`` model units, but never so many that they
        # overlap into a smear: the guard is what kept the start-up
        # glitch (viewport not yet sized, scale absurd) off the screen.
        if (xmax_scene - xmin_scene) / step <= 2000:
            x = math.ceil(xmin_scene / step) * step
            while x <= xmax_scene:
                px = self.mapFromScene(QPointF(x, 0)).x()
                painter.drawText(QPointF(px + 2, vr.bottom() - 2), f"{x:g}")
                x += step

        ymin_scene = self.mapToScene(vr.bottomLeft()).y()
        ymax_scene = self.mapToScene(vr.topLeft()).y()
        ylo, yhi = min(ymin_scene, ymax_scene), max(ymin_scene, ymax_scene)
        if (yhi - ylo) / step <= 2000:
            y = math.ceil(ylo / step) * step
            while y <= yhi:
                py = self.mapFromScene(QPointF(0, y)).y()
                painter.drawText(QPointF(4, py - 2), f"{y:g}")
                y += step
        painter.restore()

    # Backwards-compat helpers -----------------------------------------
    def set_grid_visible(self, on: bool) -> None:
        self.display_options.show_grid = on
        self.viewport().update()

    def set_ruler_visible(self, on: bool) -> None:
        self.display_options.show_ruler = on
        self.viewport().update()

    def set_grayscale(self, on: bool) -> None:
        self.display_options.grayscale = on
        self.setBackgroundBrush(QBrush(QColor(_bg(on))))
        self.viewport().update()

    def retheme(self) -> None:
        """The paper, the grid and the ruler of the active theme (v0.1.316,
        D301). What is drawn on them keeps its colours — except an
        annotation with the default colour, which is the theme's ink
        (v0.1.413, D350)."""
        self.setBackgroundBrush(
            QBrush(QColor(_bg(self.display_options.grayscale))))
        self._draw_annotations()
        self.viewport().update()


# ----------------------------------------------------------------------
def _dist_point_to_segment(
    px: float, py: float,
    ax: float, ay: float, bx: float, by: float,
) -> float:
    """Euclidean distance from point (px, py) to segment (a, b)."""
    dx, dy = bx - ax, by - ay
    L2 = dx * dx + dy * dy
    if L2 < 1e-18:
        return math.hypot(px - ax, py - ay)
    t = ((px - ax) * dx + (py - ay) * dy) / L2
    t = max(0.0, min(1.0, t))
    cx = ax + t * dx
    cy = ay + t * dy
    return math.hypot(px - cx, py - cy)
