# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
Tool modes for the interactive canvas.

A tool mode is the current interactive state of the canvas — navigating,
drawing a boundary, picking a vertex, applying a transformation. Exactly
one mode is active at any moment; it dictates how mouse events are
interpreted by :class:`CanvasView`.

Author: Samuel Sáez López
"""
from __future__ import annotations

from enum import Enum


class ToolMode(Enum):
    """The currently active interaction tool."""

    # ----- Default / navigation -----
    SELECT = "select"
    PAN = "pan"
    ZOOM_WINDOW = "zoom_window"
    ZOOM_MOUSE = "zoom_mouse"
    MEASURE = "measure"

    # ----- Boundary drawing (click-click-click) -----
    DRAW_EXTERNAL = "draw_external"
    DRAW_MATERIAL = "draw_material"
    DRAW_WATER_TABLE = "draw_water_table"
    DRAW_DRAWDOWN = "draw_drawdown"
    DRAW_PIEZOMETRIC = "draw_piezometric"
    DRAW_TENSION_CRACK = "draw_tension_crack"
    DRAW_WEAK_LAYER = "draw_weak_layer"       # v0.1.121
    DRAW_ANISOTROPIC_SURFACE = "draw_anisotropic_surface"   # v0.1.126
    DRAW_BLOCK_SEARCH = "draw_block_search"       # the Window
    # v0.1.232 (D109) — the other three Block Search objects
    DRAW_BLOCK_LINE = "draw_block_line"
    DRAW_BLOCK_POINT = "draw_block_point"
    DRAW_BLOCK_POLYLINE = "draw_block_polyline"

    # ----- Boundary CRUD -----
    DELETE_BOUNDARY = "delete_boundary"
    MOVE_BOUNDARY = "move_boundary"
    COPY_BOUNDARY = "copy_boundary"
    ASSIGN_MATERIAL = "assign_material"
    CONVERT_BOUNDARY = "convert_boundary"

    # ----- Vertex-level edits -----
    MOVE_VERTEX = "move_vertex"
    INSERT_VERTEX = "insert_vertex"
    DELETE_VERTEX = "delete_vertex"

    # ----- Transformations (click pivot point) -----
    SCALE_BOUNDARY = "scale_boundary"
    ROTATE_BOUNDARY = "rotate_boundary"
    DRAW_EXPAND_SHRINK = "draw_expand_shrink"      # interactive draw mode
    CHANGE_SLOPE_ANGLE = "change_slope_angle"

    # ----- Loads / supports / surfaces (placeholders for v0.1.3+) -----
    ADD_DISTRIBUTED_LOAD = "add_distributed_load"
    ADD_LINE_LOAD = "add_line_load"
    # v0.1.10 — pick a rectangle (2 corners) for the slip-circle search grid
    PICK_GRID_RECT = "pick_grid_rect"
    ADD_SUPPORT = "add_support"
    ADD_SUPPORT_PATTERN = "add_support_pattern"   # v0.1.14
    DELETE_SUPPORT = "delete_support"             # v0.1.14
    STRETCH_SUPPORT = "stretch_support"           # v0.1.14
    ADD_SURFACE_3PT = "add_surface_3pt"
    ADD_SURFACE_CR = "add_surface_cr"
    # v0.1.427 (D357) -- a non-circular slip surface, clicked vertex by
    # vertex with the boundaries' machinery and delivered on a signal of its
    # own, as the Expand / Shrink polyline is: it is not a boundary
    DRAW_USER_SURFACE = "draw_user_surface"
    # v0.1.469 (D357) -- the face angle of Sarma's method at a vertex of a
    # non-circular user surface: the vertex, then the direction of its face
    # (or Enter to type it); and taking one away. They pick a vertex and do
    # not collect points: neither inherits the drawing's click, Enter or menu
    SET_SARMA_ANGLE = "set_sarma_angle"
    REMOVE_SARMA_ANGLE = "remove_sarma_angle"

    # ----- Annotations (v0.1.416, D354): clicked, like a boundary -----
    # Tools -> Draw, Dimensions and Add Axes asked for their points in a
    # typed dialog. They draw with the boundaries' machinery now: snapping,
    # the preview, Enter / Done, Esc, the right-click menu with the
    # Coordinate Table and the status bar's X,Y box for an exact point.
    DRAW_ANN_LINE = "draw_annotation_line"
    DRAW_ANN_ARROW = "draw_annotation_arrow"
    DRAW_ANN_POLYLINE = "draw_annotation_polyline"
    DRAW_ANN_POLYGON = "draw_annotation_polygon"
    DRAW_ANN_RECTANGLE = "draw_annotation_rectangle"
    DRAW_ANN_CIRCLE = "draw_annotation_circle"
    DRAW_ANN_TEXT = "draw_annotation_text"
    DRAW_ANN_DIM_LENGTH = "draw_annotation_dimension_length"
    DRAW_ANN_DIM_ANGLE = "draw_annotation_dimension_angle"
    DRAW_ANN_DIM_X = "draw_annotation_dimension_x"
    DRAW_ANN_DIM_Y = "draw_annotation_dimension_y"
    DRAW_ANN_AXES = "draw_annotation_axes"
    # v0.1.624 (spec 012, RF-5) -- the water level symbol of the drawings
    DRAW_ANN_WATER_LEVEL = "draw_annotation_water_level"

    # ==================================================================
    @property
    def is_drawing_boundary(self) -> bool:
        """True if this is a multi-click boundary-drawing mode."""
        return self in {
            ToolMode.DRAW_EXTERNAL,
            ToolMode.DRAW_MATERIAL,
            ToolMode.DRAW_WATER_TABLE,
            ToolMode.DRAW_DRAWDOWN,
            ToolMode.DRAW_PIEZOMETRIC,
            ToolMode.DRAW_TENSION_CRACK,
            ToolMode.DRAW_WEAK_LAYER,
            ToolMode.DRAW_ANISOTROPIC_SURFACE,
            ToolMode.DRAW_BLOCK_SEARCH,
            ToolMode.DRAW_BLOCK_LINE,
            ToolMode.DRAW_BLOCK_POINT,
            ToolMode.DRAW_BLOCK_POLYLINE,
            ToolMode.DRAW_EXPAND_SHRINK,
            ToolMode.DRAW_USER_SURFACE,
        }

    @property
    def collects_points(self) -> bool:
        """True if clicks add points to a drawing: a boundary's or an
        annotation's (v0.1.416, D354)."""
        return self.is_drawing_boundary or self.is_drawing_annotation

    @property
    def is_drawing_annotation(self) -> bool:
        """True if this mode draws an annotation (v0.1.416, D354)."""
        return self.annotation_kind_drawn is not None

    @property
    def annotation_kind_drawn(self):
        """The :class:`AnnotationKind` this mode draws, or None."""
        from ogr_core.annotations import AnnotationKind as K
        return {
            ToolMode.DRAW_ANN_LINE: K.LINE,
            ToolMode.DRAW_ANN_ARROW: K.ARROW,
            ToolMode.DRAW_ANN_POLYLINE: K.POLYLINE,
            ToolMode.DRAW_ANN_POLYGON: K.POLYGON,
            ToolMode.DRAW_ANN_RECTANGLE: K.RECTANGLE,
            ToolMode.DRAW_ANN_CIRCLE: K.CIRCLE,
            ToolMode.DRAW_ANN_TEXT: K.TEXT,
            ToolMode.DRAW_ANN_DIM_LENGTH: K.DIMENSION_LENGTH,
            ToolMode.DRAW_ANN_DIM_ANGLE: K.DIMENSION_ANGLE,
            ToolMode.DRAW_ANN_DIM_X: K.DIMENSION_X,
            ToolMode.DRAW_ANN_DIM_Y: K.DIMENSION_Y,
            ToolMode.DRAW_ANN_AXES: K.AXES,
            # None with a core before 0.2.37, which has no such kind: its
            # menu entry is disabled then, saying so
            ToolMode.DRAW_ANN_WATER_LEVEL: getattr(K, "WATER_LEVEL", None),
        }.get(self)

    @property
    def annotation_min_points(self) -> int:
        """The fewest points the annotation this mode draws is made of:
        the rules of ``Annotation.outline`` and ``measured_value`` (a text
        and a water level are one point, an angle three — the vertex the middle one —, a
        polygon three, everything else two)."""
        return {ToolMode.DRAW_ANN_TEXT: 1,
                ToolMode.DRAW_ANN_WATER_LEVEL: 1,
                ToolMode.DRAW_ANN_DIM_ANGLE: 3,
                ToolMode.DRAW_ANN_POLYGON: 3}.get(
                    self, 2 if self.is_drawing_annotation else 0)

    @property
    def points_to_finish(self) -> int:
        """Clicks after which the drawing finishes by itself, or 0.

        v0.1.232 (D109) — a Block Search Point is one click and a Block
        Search Line two, by definition; every other drawing finishes when
        the user says so.

        v0.1.416 (D354) — and an annotation of a fixed number of points
        finishes at its last one: a polyline or a polygon at Enter or Done.
        """
        fixed = {ToolMode.DRAW_BLOCK_POINT: 1,
                 ToolMode.DRAW_BLOCK_LINE: 2}.get(self)
        if fixed is not None:
            return fixed
        if self in (ToolMode.DRAW_ANN_POLYLINE, ToolMode.DRAW_ANN_POLYGON):
            return 0
        return self.annotation_min_points

    @property
    def block_kind_drawn(self):
        """The kind of Block Search object this mode draws, or None.

        v0.1.232 (D109) — stored on the object, because a two-vertex Line
        and a two-vertex Polyline cannot be told apart by their vertices.
        """
        from ogr_core.geometry import BlockObjectKind
        return {
            ToolMode.DRAW_BLOCK_SEARCH: BlockObjectKind.WINDOW,
            ToolMode.DRAW_BLOCK_LINE: BlockObjectKind.LINE,
            ToolMode.DRAW_BLOCK_POINT: BlockObjectKind.POINT,
            ToolMode.DRAW_BLOCK_POLYLINE: BlockObjectKind.POLYLINE,
        }.get(self)

    @property
    def draws_closed_polygon(self) -> bool:
        """Only the External Boundary auto-closes (the reference's convention).

        Material Boundaries are OPEN polylines: regions emerge from their
        intersection with the External Boundary and with each other, via
        planar subdivision — not by closing each Material boundary into
        its own polygon, which is what the reference documents for
        material boundaries.
        """
        return self in (ToolMode.DRAW_EXTERNAL, ToolMode.DRAW_BLOCK_SEARCH)

    @property
    def boundary_type_drawn(self):
        """Maps drawing modes to their :class:`BoundaryType`."""
        from ogr_core.geometry import BoundaryType
        return {
            ToolMode.DRAW_EXTERNAL: BoundaryType.EXTERNAL,
            ToolMode.DRAW_MATERIAL: BoundaryType.MATERIAL,
            ToolMode.DRAW_WATER_TABLE: BoundaryType.WATER_TABLE,
            ToolMode.DRAW_DRAWDOWN: BoundaryType.DRAWDOWN,
            ToolMode.DRAW_PIEZOMETRIC: BoundaryType.PIEZOMETRIC,
            ToolMode.DRAW_TENSION_CRACK: BoundaryType.TENSION_CRACK,
            ToolMode.DRAW_WEAK_LAYER: BoundaryType.WEAK_LAYER,
            ToolMode.DRAW_ANISOTROPIC_SURFACE:
                BoundaryType.ANISOTROPIC_SURFACE,
            ToolMode.DRAW_BLOCK_SEARCH: BoundaryType.BLOCK_SEARCH_OBJECT,
            ToolMode.DRAW_BLOCK_LINE: BoundaryType.BLOCK_SEARCH_OBJECT,
            ToolMode.DRAW_BLOCK_POINT: BoundaryType.BLOCK_SEARCH_OBJECT,
            ToolMode.DRAW_BLOCK_POLYLINE: BoundaryType.BLOCK_SEARCH_OBJECT,
        }.get(self)

    # ------------------------------------------------------------------
    @property
    def cursor_name(self) -> str:
        return {
            ToolMode.SELECT: "ArrowCursor",
            ToolMode.PAN: "OpenHandCursor",
            ToolMode.ZOOM_WINDOW: "CrossCursor",
            ToolMode.ZOOM_MOUSE: "CrossCursor",
            ToolMode.MEASURE: "CrossCursor",
            ToolMode.DRAW_EXTERNAL: "CrossCursor",
            ToolMode.DRAW_MATERIAL: "CrossCursor",
            ToolMode.DRAW_WATER_TABLE: "CrossCursor",
            ToolMode.DRAW_DRAWDOWN: "CrossCursor",
            ToolMode.DRAW_PIEZOMETRIC: "CrossCursor",
            ToolMode.DRAW_TENSION_CRACK: "CrossCursor",
            ToolMode.DRAW_WEAK_LAYER: "CrossCursor",
            ToolMode.DRAW_ANISOTROPIC_SURFACE: "CrossCursor",
            ToolMode.DRAW_BLOCK_SEARCH: "CrossCursor",
            ToolMode.DRAW_BLOCK_LINE: "CrossCursor",
            ToolMode.DRAW_BLOCK_POINT: "CrossCursor",
            ToolMode.DRAW_BLOCK_POLYLINE: "CrossCursor",
            ToolMode.DELETE_BOUNDARY: "PointingHandCursor",
            ToolMode.MOVE_BOUNDARY: "SizeAllCursor",
            ToolMode.COPY_BOUNDARY: "PointingHandCursor",
            ToolMode.ASSIGN_MATERIAL: "PointingHandCursor",
            ToolMode.CONVERT_BOUNDARY: "PointingHandCursor",
            ToolMode.MOVE_VERTEX: "SizeAllCursor",
            ToolMode.INSERT_VERTEX: "CrossCursor",
            ToolMode.DELETE_VERTEX: "PointingHandCursor",
            ToolMode.SCALE_BOUNDARY: "CrossCursor",
            ToolMode.ROTATE_BOUNDARY: "CrossCursor",
            ToolMode.DRAW_EXPAND_SHRINK: "CrossCursor",
            ToolMode.CHANGE_SLOPE_ANGLE: "CrossCursor",
            ToolMode.ADD_DISTRIBUTED_LOAD: "CrossCursor",
            ToolMode.ADD_LINE_LOAD: "CrossCursor",
            ToolMode.PICK_GRID_RECT: "CrossCursor",
            ToolMode.ADD_SUPPORT: "CrossCursor",
            ToolMode.ADD_SUPPORT_PATTERN: "CrossCursor",
            ToolMode.DELETE_SUPPORT: "PointingHandCursor",
            ToolMode.STRETCH_SUPPORT: "PointingHandCursor",
            ToolMode.ADD_SURFACE_3PT: "CrossCursor",
            ToolMode.ADD_SURFACE_CR: "CrossCursor",
            ToolMode.DRAW_USER_SURFACE: "CrossCursor",
            ToolMode.SET_SARMA_ANGLE: "CrossCursor",
            ToolMode.REMOVE_SARMA_ANGLE: "PointingHandCursor",
        }.get(self, "CrossCursor" if self.is_drawing_annotation
              else "ArrowCursor")

    @property
    def status_message(self) -> str:
        return {
            ToolMode.SELECT: "",
            ToolMode.PAN: "Pan: drag to move the view, Esc to exit",
            ToolMode.ZOOM_WINDOW: "Zoom Window: drag a rectangle, Esc to cancel",
            ToolMode.ZOOM_MOUSE: "Zoom Mouse: left-click zooms in, right-click zooms out, Esc to exit",
            ToolMode.MEASURE: "Measure: click two points, Esc to finish",
            ToolMode.DRAW_EXTERNAL: "Draw External Boundary: click to add vertices, Enter or right-click to close, Esc to cancel",
            ToolMode.DRAW_MATERIAL: "Draw Material Boundary: click to add vertices, Enter or right-click to close, Esc to cancel",
            ToolMode.DRAW_WATER_TABLE: "Draw Water Table: click to add vertices, Enter or right-click to finish, Esc to cancel",
            ToolMode.DRAW_DRAWDOWN: "Draw Drawdown Line: click to add vertices, Enter or right-click to finish, Esc to cancel",
            ToolMode.DRAW_PIEZOMETRIC: "Draw Piezometric Line: click to add vertices, Enter or right-click to finish, Esc to cancel",
            ToolMode.DRAW_TENSION_CRACK: "Draw Tension Crack: click to add vertices, Enter or right-click to finish, Esc to cancel",
            ToolMode.DRAW_WEAK_LAYER: "Draw Weak Layer: click to add vertices, Enter or right-click to finish, Esc to cancel",
            ToolMode.DRAW_ANISOTROPIC_SURFACE: "Draw Anisotropic Surface: click to add vertices IN ORDER (the order decides the angle at a kink), Enter or right-click to finish, Esc to cancel",
            ToolMode.DRAW_EXPAND_SHRINK: "Expand/Shrink External: FIRST point must be ON the External (green cross). Intermediate points go OUTSIDE (expand) or INSIDE (shrink). LAST point must be ON the External. Esc to cancel.",
            ToolMode.DELETE_BOUNDARY: "Click a boundary to delete it, Esc to exit",
            ToolMode.MOVE_BOUNDARY: "Click a boundary and drag to move it, Esc to exit",
            ToolMode.COPY_BOUNDARY: "Click a boundary to duplicate it, Esc to exit",
            ToolMode.ASSIGN_MATERIAL: "Click a material boundary to assign the current material, Esc to exit",
            ToolMode.CONVERT_BOUNDARY: "Click a boundary to convert its type, Esc to exit",
            ToolMode.MOVE_VERTEX: "Click a vertex and drag to move it, Esc to exit",
            ToolMode.INSERT_VERTEX: "Click on an edge to insert a new vertex, Esc to exit",
            ToolMode.DELETE_VERTEX: "Click a vertex to delete it, Esc to exit",
            # v0.1.336 (D142b) — the boundary, then the pivot, as the canvas
            # now takes them; EXPAND_SHRINK is gone (nothing entered it, and
            # the drawn polyline is DRAW_EXPAND_SHRINK's)
            ToolMode.SCALE_BOUNDARY: "Scale Boundary: click a boundary, then the pivot, Esc to exit",
            ToolMode.ROTATE_BOUNDARY: "Rotate Boundary: click a boundary, then the pivot, Esc to exit",
            ToolMode.CHANGE_SLOPE_ANGLE: "Click the toe vertex, then the crest vertex of the External boundary. Esc to cancel.",
            ToolMode.ADD_DISTRIBUTED_LOAD: "Click start and end points on a boundary",
            ToolMode.ADD_LINE_LOAD: "Click a point to place the line load",
            ToolMode.PICK_GRID_RECT: "Click two opposite corners of the slip-circle search grid",
            ToolMode.ADD_SUPPORT: "Click head, then tail of the support",
            ToolMode.ADD_SUPPORT_PATTERN: (
                "Click two points along a boundary to define the "
                "pattern segment; supports will be generated at the "
                "configured spacing."
            ),
            ToolMode.DELETE_SUPPORT: (
                "Click a support to delete it. Esc to exit."
            ),
            ToolMode.STRETCH_SUPPORT: (
                "Click near the head or tail end of a support to grab "
                "it, then click the new position. Esc to cancel."
            ),
            ToolMode.ADD_SURFACE_3PT: "Click three points to define a circular surface",
            ToolMode.ADD_SURFACE_CR: "Click the centre, then a point on the circle",
            ToolMode.DRAW_USER_SURFACE: "Add Non-Circular Surface: click its vertices from one end on the ground to the other, Enter or right-click to finish, Esc to cancel",
            # v0.1.469 (D357)
            ToolMode.SET_SARMA_ANGLE: "Set Sarma Face Angles: click an interior vertex of a non-circular surface, then the direction of its face, or Enter to type it; Esc to exit",
            ToolMode.REMOVE_SARMA_ANGLE: "Remove Sarma Face Angles: click a vertex whose face angle is given; Esc to exit",
            # v0.1.416 (D354) — the annotations, by clicks
            ToolMode.DRAW_ANN_LINE: "Draw Line: click its two ends, Esc to cancel",
            ToolMode.DRAW_ANN_ARROW: "Draw Arrow: click the tail, then the head, Esc to cancel",
            ToolMode.DRAW_ANN_POLYLINE: "Draw Polyline: click to add vertices, Enter or right-click to finish, Esc to cancel",
            ToolMode.DRAW_ANN_POLYGON: "Draw Polygon: click to add vertices, Enter or right-click to finish, Esc to cancel",
            ToolMode.DRAW_ANN_RECTANGLE: "Draw Rectangle: click two opposite corners, Esc to cancel",
            ToolMode.DRAW_ANN_CIRCLE: "Draw Circle: click the centre, then a point on the circle, Esc to cancel",
            ToolMode.DRAW_ANN_TEXT: "Add Text: click where the text goes, Esc to cancel",
            ToolMode.DRAW_ANN_DIM_LENGTH: "Dimension Length: click the two ends, Esc to cancel",
            ToolMode.DRAW_ANN_DIM_ANGLE: "Dimension Angle: click a point on one side, the vertex, then a point on the other side, Esc to cancel",
            ToolMode.DRAW_ANN_DIM_X: "Dimension X: click the two points, Esc to cancel",
            ToolMode.DRAW_ANN_DIM_Y: "Dimension Y: click the two points, Esc to cancel",
            ToolMode.DRAW_ANN_AXES: "Add Axes: click two opposite corners, Esc to cancel",
            ToolMode.DRAW_ANN_WATER_LEVEL: "Water Level Symbol: click where its tip goes, Esc to cancel. It is only drawn: the analysis does not read it",
        }.get(self, "")
