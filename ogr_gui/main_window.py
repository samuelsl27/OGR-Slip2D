# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
MainWindow — central application window of OGR Slip2D (v0.1.1).

v0.1.1 changes over v0.1.0:
    - Pan, Zoom Window, Zoom Mouse now switch the canvas into a proper
      ToolMode with cursor feedback and interactive behaviour.
    - Display Options dialog fully wired up (toggle a checkbox → canvas
      re-renders).
    - Surface Options dialog under Surfaces menu (the spec position).
    - Spencer and GLE/Morgenstern-Price included in the compute pipeline.
    - Window → Terminal exposes an embedded Python REPL with access to
      the live project, canvas, and OGR API.
    - Analysis → Interpret opens a separate InterpretWindow with its
      own File/Data/Query/Groundwater/Statistics/Tools menus.

Author: Samuel Sáez López
"""
from __future__ import annotations

import functools
import inspect
import math
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QEvent, QObject, QSize, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QMenu,
    QMessageBox,
    QSizePolicy,
    QToolBar,
)

from ogr_core.geometry import (
    Boundary,
    BoundaryType,
    Polyline,
    Vertex,
    cleanup_boundaries,
    find_intersections,
    offset_polygon,
    remove_duplicate_vertices,
    rotate as g_rotate,
    scale as g_scale,
    simplify_rdp,
    convert_boundary,
)
from ogr_core.materials import Material, MohrCoulomb
from ogr_core.naming import default_load_name
from ogr_core.project import Project
from ogr_core.project.commands import (
    AddBoundaryCommand,
    AssignMaterialCommand,
    HEAVY_ATTRS,
    LIGHT_ATTRS,
    PaintRegionCommand,
    CommandStack,
    MacroCommand,
    RemoveBoundaryCommand,
    ReplaceBoundaryCommand,
)
from ogr_ui.dialogs.number_prompt import ask_number
from ogr_ui.widgets.number_box import NumberBox

#: v0.1.303 (D292) — what a step of the finite-element mesh or of the
#: computed field captures: the model and the mesh and fields, as the API's
#: ``mesh_generate`` and ``groundwater_run`` do (the owner's decision: they
#: are undo steps, 2026-10-12).
_WITH_FIELDS = LIGHT_ATTRS + HEAVY_ATTRS
# v0.1.77 — the method classes and the search classes are no longer
# imported here. The window does not build an analysis any more; it asks
# ``ogr_slip2d.analysis_runner`` for one, which is what lets the CLI ask
# for the same one.

from ogr_ui.resources import icon
from ogr_ui.themes import apply_theme
from ogr_ui.widgets.status_bar import OgrStatusBar

from .canvas import CanvasView, DisplayOptions, ToolMode
from ogr_ui.file_folders import (get_open_file_name, get_save_file_name,
                                 remember_folder)
from .dialogs import (
    AboutDialog,
    AssignMaterialDialog,
    ChangeSlopeAngleDialog,
    ConvertBoundaryDialog,
    DisplayOptionsDialog,
    EditCoordinatesDialog,
    ExpandShrinkDialog,
    GeometryCleanupDialog,
    MaterialPropertiesDialog,
    PreferencesDialog,
    ProjectSettingsDialog,
    RotateDialog,
    ScaleDialog,
    SelectionFilterDialog,
    SelectionFilterState,
    SimplifyBoundaryDialog,
    SurfaceOptionsDialog,
)
from .i18n import set_language, tr
from .interpret_window import InterpretWindow
from .widgets import AssignMaterialsPanel, ResultsDock, TerminalDock
from ogr_gui.i18n import tr  # noqa: E402
from ogr_gui.labels import method_name  # noqa: E402
from ogr_gui.reported_quantity import fos_label  # noqa: E402


# ======================================================================
class _ComputeWorker(QThread):
    finished_result = Signal(object)
    progress = Signal(int, int)
    failed = Signal(str)

    def __init__(self, project: Project, method_ids: list) -> None:
        # v0.1.77 — the design-factor substitution, the method table, the
        # rapid-drawdown wrapper and the six-way search dispatch all moved
        # to ``ogr_slip2d.analysis_runner``, which contains no Qt. That is
        # the point: the command line can now run a project exactly as
        # configured instead of rebuilding a different analysis out of its
        # own defaults, which is what it had been doing since v0.1.59.
        # What is left in this class is the thread and the signals.
        super().__init__()
        self.project = project
        self.method_ids = (list(method_ids) if method_ids
                           else ["bishop_simplified"])
        self.results: dict = {}
        self.warnings: list[str] = []
        self.factor_report = None

    def build_search(self, method_id: str):
        """The configured search object for one method.

        v0.1.38 — exposed so the Overall Slope probabilistic analysis can
        rebuild EXACTLY the same search (same method, same search
        settings) once per sample, instead of duplicating this dispatch.
        v0.1.77 — kept as a delegate: the dispatch it used to capture by
        running a throwaway worker now lives in the shared runner, and
        callers can reach it without constructing a QThread.
        """
        from ogr_slip2d.analysis_runner import build_search
        try:
            return build_search(self.project, method_id)
        except Exception:  # noqa: BLE001
            return None

    def compute(self, progress_cb=None) -> dict:
        """The analysis, on whichever thread calls it; the results are kept
        on the instance and returned.

        v0.1.366 (D362) — apart from :meth:`run`, so *Compute* runs it
        through ``ogr_ui.background.run_task``, the door that can stop it;
        ``run`` stays for the callers that drive the worker themselves.
        """
        from ogr_slip2d.analysis_runner import run_analysis
        outcome = run_analysis(self.project, self.method_ids,
                               progress_cb=progress_cb)
        # v0.1.31 — keep the results on the instance so the same
        # search-building logic can be reused synchronously (the
        # per-stage transient factors of safety do exactly that).
        self.results = outcome.results
        self.warnings = outcome.warnings
        self.factor_report = outcome.factor_report
        return outcome.results

    def run(self) -> None:
        try:
            results = self.compute(
                lambda done, total: self.progress.emit(done, total))
            self.finished_result.emit(results)
        except Exception as e:  # noqa: BLE001
            # v0.1.74 found what this blanket handler costs: it catches a
            # TypeError from a programming mistake exactly as it catches a
            # bad model, so a broken call signature reads as "analysis
            # failed". The type name is included for that reason — it is
            # the only thing that distinguishes the two on screen.
            from .core_messages import error_text
            self.failed.emit(f"{type(e).__name__}: {error_text(e)}")


# ======================================================================
class _DrawdownSweepWorker(QThread):
    """The drawdown level sweep, off the GUI thread.

    v0.1.70 — a sweep is N full searches, so it cannot run the way
    ``_compute_statistics`` did, synchronously on the GUI thread with no
    progress: on a real model the window would simply stop responding for
    minutes. It reuses ``_ComputeWorker.build_search`` so the sweep
    honours exactly the search the user configured. (v0.1.365, D348: the
    statistics, the groundwater, the back analysis and the optimisation
    have a thread too now, ``ogr_ui.background.run_task``.)
    """

    finished_result = Signal(object)
    progress = Signal(int, int)
    failed = Signal(str)

    def __init__(self, project: Project, method_ids: list,
                 n_levels: int, include_total: bool) -> None:
        super().__init__()
        self.project = project
        self.method_ids = list(method_ids)
        self.n_levels = int(n_levels)
        self.include_total = bool(include_total)
        self.result = None
        # v0.1.363 (D340) — kept, as ``_ComputeWorker`` keeps its own: the
        # window reads them when the sweep is done
        self.warnings: list = []
        # v0.1.435 (D413) -- and the design factors it ran with, which it
        # dropped: under a standard each factor it charts is an over-design
        # factor, and the chart and the status bar said FS
        self.factor_report = None

    def compute(self, progress_cb=None):
        """The sweep, on whichever thread calls it (v0.1.366, D362: apart
        from :meth:`run`, as ``_ComputeWorker.compute``). Raises
        ``AnalysisNotConfigured`` when the project cannot be swept."""
        # v0.1.200 — through ``run_configured_drawdown_sweep``, the door
        # ``run_analysis`` uses: the design-factored copy, the settings
        # checks and warnings. This searched the raw project, so with a
        # design standard on it answered a different model from Compute.
        from ogr_slip2d.analysis_runner import run_configured_drawdown_sweep
        self.result, self.factor_report, self.warnings = (
            run_configured_drawdown_sweep(
                self.project, self.method_ids, n_levels=self.n_levels,
                include_total=self.include_total, progress_cb=progress_cb))
        return self.result

    def run(self) -> None:                       # noqa: D102
        try:
            from ogr_slip2d.analysis_runner import AnalysisNotConfigured
            try:
                self.compute(lambda d, t: self.progress.emit(d, t))
            except AnalysisNotConfigured as exc:
                # v0.1.350 (D335) -- each refusal in the reader's language
                from .core_messages import note_text
                # v0.1.436 (D415) -- against the project, which names a
                # load or a support the program named (review of 0.1.436)
                self.failed.emit("  ".join(
                    note_text(p, project=self.project)
                    for p in exc.problems))
                return
            self.finished_result.emit(self.result)
        except Exception as e:  # noqa: BLE001
            from .core_messages import error_text
            self.failed.emit(f"{type(e).__name__}: {error_text(e)}")


# ======================================================================
# v0.1.328 (D324) — DisabledReasonFilter lives in ogr_ui/disabled_reasons.py,
# so the Interpret window installs it too; the name stays importable here.
from ogr_ui.disabled_reasons import DisabledReasonFilter, gate  # noqa: E402,F401


def install_progress() -> None:
    """Tell ``ogr_ui.background`` where the calculations of this program
    report from: the core's checkpoints and phase (v0.1.655, spec 014).
    Without it a Cancel would be read only on a counted step, and the bar
    that starts again over the optimisation would not say why (D362)."""
    from ogr_core.progress import OPTIMIZE, phase, watching
    from ogr_ui import background
    background.install_progress(watching, phase, {
        OPTIMIZE: "Optimizing the critical surface..."})   # tr() is the bar's


# ======================================================================
#: v0.1.301 (D292, D306) — what the function of a step returns when its
#: dialog was cancelled: whatever the dialog wrote while it was open is put
#: back, and no step is left (``MainWindow._model_step``).
STEP_CANCELLED = object()


def undo_step(description: str, attrs=None):
    """Make a whole ``MainWindow`` method ONE undo step named
    ``description`` (v0.1.301, D292): the method runs inside
    ``_model_step``, its dialog's ``exec()`` included.

    Qt passes a slot every argument of the signal it can take, and
    ``triggered`` carries ``checked``: a wrapper taking ``*args`` would hand
    it to a method that has no parameter for it. The method's own
    positional parameters decide how many arrive.
    """
    def wrap(method):
        params = list(inspect.signature(method).parameters.values())[1:]
        if any(p.kind is p.VAR_POSITIONAL for p in params):
            n_pos = None
        else:
            n_pos = sum(p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)
                        for p in params)

        @functools.wraps(method)
        def run(self, *args, **kwargs):
            if n_pos is not None:
                args = args[:n_pos]
            return self._model_step(
                description, lambda: method(self, *args, **kwargs), attrs)
        return run
    return wrap


def optimisation_task_notes(rep, warnings=()) -> list:
    """The notes panel's lines for one run of *Optimize Surfaces...*: the
    run's warnings, then the report's notes that are sentences.

    v0.1.363 (D340) gave the panel the warnings and the failed snap; v0.1.532
    (D472) adds the walk that did not evaluate a single trial, which said
    nothing anywhere.
    """
    from ogr_slip2d.optimize import NO_TRIAL_EVALUATED
    return list(warnings or []) + [
        n for n in (rep.notes.get("snap"), rep.notes.get(NO_TRIAL_EVALUATED))
        if n]


def no_improvement_text(rep) -> str:
    """What the status bar says when the walk did not lower the factor.

    v0.1.532 (D472) -- "No improvement found" alone read as "the surface was
    already optimal" also when the walk had not evaluated a single trial;
    that walk now says so, and why, in the same line.
    """
    from ogr_slip2d.optimize import NO_TRIAL_EVALUATED

    from .core_messages import note_text
    text = tr("No improvement found: %s") % note_text(rep.summary())
    walk = rep.notes.get(NO_TRIAL_EVALUATED)
    if walk:
        # v0.1.651 (D574) -- two sentences; the summary, which the agent
        # reads too, does not end in a full stop
        text = text.rstrip(". ") + ". " + note_text(walk)
    return text


class _ReshapeRefused(ValueError):
    """The External would cross or touch itself: undoes the step it is
    raised in (v0.1.622, D526). The caller says why."""


class MainWindow(QMainWindow):
    VERSION = "0.1.658"

    def __init__(self) -> None:
        super().__init__()
        # v0.1.285 (D286) — before any widget is polished: the wheel steps
        # a number box or a drop-down only when it has the focus.
        from ogr_ui.wheel_guard import install as _install_wheel_guard
        _install_wheel_guard()
        install_progress()
        # v0.1.655 (spec 014, P4) — the folder last used outlives the session
        from ogr_ui.file_folders import attach as _attach_folders
        from .user_prefs import PREFERENCES
        _attach_folders(self, PREFERENCES)
        self.setWindowTitle(f"OGR Slip2D v{self.VERSION} — OpenGeoRock Suite")
        # v0.1.547 — its own icon too, not only the application's: a window
        # built without ``main()`` (a test, a script, the agent) still has it
        from .resources.app_icon import app_icon
        self.setWindowIcon(app_icon())
        self.register_session()
        self.resize(1400, 900)

        self.project: Project = self._new_project()
        self.command_stack = CommandStack()
        # v0.1.301 (D292) — the description of the undo step being run, while
        # one is (``_model_step``); an agent's edit answers Busy meanwhile.
        self._open_step: Optional[str] = None
        # v0.1.289 (D290) — the theme the program started with
        # (``apply_saved_preferences``); "light" when none was saved, and in
        # the tests, which build the window directly.
        self.active_theme = PREFERENCES.saved_theme() or "light"
        self.last_search_result = None
        self.last_search_results: dict = {}
        # v0.1.624 (spec 012, RF-6) -- the views Interpret keeps for the
        # PDF report (``report_views.ReportView``)
        self.report_views: list = []
        #: v0.1.635 (D533) -- and the surfaces whose slices it prints
        #: (``report_views.ReportSurface``)
        self.report_surfaces: list = []
        # v0.1.155 — the notes of the last run, kept beside its results
        # because they belong to the same run and are cleared with it.
        self.last_compute_warnings: list[str] = []
        # v0.1.164 (D91) — the statistics notes live in their OWN list and
        # are not merged into the one above: that one is rewritten by every
        # deterministic compute, and Compute Statistics runs one of those
        # to get its critical surfaces, so merging would have the run erase
        # its own note.
        self.last_statistics_notes: list[str] = []
        # v0.1.434 (D412, review) -- the random variables of the run that
        # wrote those notes: a note names a variable by its key, and the
        # one it names may be deleted since (``notes_scope``)
        self.last_statistics_variables: list = []
        # v0.1.363 (D340) — the notes of the calculations that are not
        # Compute (back analysis, optimisation, drawdown sweep, transient),
        # one entry each, ``[(subtitle or None, notes)]``. Every one of them
        # returned its warnings to this window, which threw them away.
        self.last_task_notes: dict = {}
        # v0.1.437 (D414) -- the notes of each import, with its undo step
        self._import_entries: list = []
        # v0.1.165 (D96) — the design-standard report of the last run, kept
        # here for the same reason and cleared in the same three places: it
        # describes THAT run. Read from the settings instead and the caption
        # would change the moment the user opened the settings dialog, while
        # the number on screen still came from the old run.
        self.last_factor_report = None
        # v0.1.236 (D93) — and the report of the last STATISTICS run, kept
        # apart for the reason the two note lists are: Compute Statistics
        # runs its own deterministic analysis, and the two runs need not
        # share a standard if the settings changed in between.
        self.last_statistics_factor_report = None
        self.interpret_windows: list[InterpretWindow] = []
        # v0.1.297 (D304) — the fingerprint of the model the results panel's
        # result was computed on (ogr_api.snapshot.model_hash, the one the
        # API marks a stale result with), and a deferred check of it: the
        # hash is 0.3 ms without a mesh and 23 ms with 8000 elements, too
        # much for every event of a vertex drag, so it runs once the edits
        # pause.
        self._results_model_hash = None
        # v0.1.608 (D517) — the same of the last Compute Statistics, and the
        # statistics windows open, each with the fingerprint of its run
        self._statistics_model_hash = None
        self._stats_windows: list = []
        self._stale_timer = QTimer(self)
        self._stale_timer.setSingleShot(True)
        self._stale_timer.setInterval(300)
        self._stale_timer.timeout.connect(self._check_results_stale)
        # v0.1.511 (D449) -- the contacts the region builder's weld joins,
        # said once the edits of the boundaries pause (rule C of OGR Core
        # 0.2.14: building the regions is not free on every event)
        self._welds_said: tuple = ()
        self._weld_timer = QTimer(self)
        self._weld_timer.setSingleShot(True)
        self._weld_timer.setInterval(400)
        self._weld_timer.timeout.connect(self._say_welded_contacts)
        # v0.1.302 (D310) — garbage the cyclic collector finds on the compute
        # thread or a process pool's threads is held, not freed there (where
        # shiboken would queue its Qt objects for a deferred deletion that
        # aborted the test suite), and freed here, on this thread.
        from ogr_ui import gc_guard
        gc_guard.install()
        self._gc_release_timer = QTimer(self)
        self._gc_release_timer.setInterval(2000)
        self._gc_release_timer.timeout.connect(gc_guard.release)
        self._gc_release_timer.start()
        # v0.1.400 (D385) — the thread writing a Compute's results file
        self._results_writer = None

        # v0.1.2 — selection filter state
        self.selection_filter = SelectionFilterState()

        # v0.1.4 — assign materials floating panel state
        self.assign_panel: Optional[AssignMaterialsPanel] = None
        # the id, "" for the panel's «(None — unassign)», None with no panel
        self._assign_active_material_id: Optional[str] = None
        #: Edit > Picture Format: what Copy Image places, "bitmap" or "vector"
        self.picture_format = "bitmap"

        # Central canvas
        self.canvas = CanvasView(self.project, self)
        self.canvas.selection_filter = self.selection_filter
        # v0.1.327 (D323) — the canvas draws the result again after a redraw
        # of the model only while it is still of this model
        self.canvas.result_is_current = self._results_are_current
        self.setCentralWidget(self.canvas)
        self.canvas.tool_mode_changed.connect(self._sync_tool_actions)
        # v0.1.311 (D308) — what an action armed for its next pick goes
        # when its mode does
        self.canvas.tool_mode_changed.connect(self._forget_pending_picks)
        self.canvas.tool_mode_changed.connect(self._sync_assign_panel)
        # v0.1.2 — interactive editing signals
        self.canvas.boundary_drawn.connect(self._on_boundary_drawn)
        self.canvas.boundary_clicked.connect(self._on_boundary_clicked)
        self.canvas.vertex_moved.connect(self._on_vertex_moved)
        self.canvas.vertex_inserted.connect(self._on_vertex_inserted)
        self.canvas.vertex_deleted.connect(self._on_vertex_deleted)
        # v0.1.168 (D101) — connected once here: it belongs to a single
        # mode and has nothing to collide with.
        self.canvas.three_points_picked.connect(self._on_surface_3pt_picked)
        # v0.1.336 (D142b, D334) — Scale / Rotate by clicks, and the polyline
        # of Expand / Shrink, each on a signal of its own, connected once
        self.canvas.boundary_base_picked.connect(
            self._on_boundary_base_picked)
        self.canvas.annotation_drawn.connect(self._on_annotation_drawn)
        self.canvas.expand_shrink_drawn.connect(
            self._on_expand_shrink_polyline_drawn)
        # v0.1.427 (D357) — a non-circular user surface, drawn on the canvas
        self.canvas.user_surface_drawn.connect(self._on_user_surface_drawn)
        # v0.1.469 (D357) -- Sarma's face angles on the canvas, and the
        # context menu of a user surface's vertex, which only this canvas
        # offers (Interpret's listens to none of it)
        self.canvas.user_surface_menu = True
        # v0.1.513 (D456) -- and the edit actions of the vertex, boundary,
        # support and load menus, whose four signals are connected below
        self.canvas.model_edit_menus = True
        self.canvas.sarma_angle_picked.connect(self._on_sarma_angle_picked)
        self.canvas.sarma_angle_typed.connect(self._on_sarma_angle_typed)
        self.canvas.sarma_angle_removed.connect(self._on_sarma_angle_removed)
        self.canvas.user_vertex_action_requested.connect(
            self._on_user_vertex_action_requested)
        # v0.1.335 (D142a) — Add Surface (centre and radius) on the canvas
        self.canvas.centre_radius_picked.connect(self._on_surface_cr_picked)
        self.canvas.centre_radius_typed.connect(
            self._type_surface_centre_radius)
        # v0.1.311 (D308) — ``segment_picked`` is shared by five two-click
        # modes, and each used to connect its own handler around a pick and
        # disconnect only its own: Add Support reconnected itself after
        # every support, nothing disconnected on Esc, and two clicks of a
        # distributed load placed a support as well. Now it has one owner,
        # connected once, which hands the pick to the mode both clicks
        # were made in (a pending click does not survive a change of mode,
        # D101).
        self.canvas.segment_picked.connect(self._on_segment_picked)
        # v0.1.198 — Change Slope Angle's toe and crest, once, like the
        # three-point surface: a single mode, nothing to collide with.
        self.canvas.slope_vertices_picked.connect(
            self._on_slope_vertices_picked)
        # v0.1.8 — right-click delete/modify on loads
        self.canvas.load_action_requested.connect(self._on_load_action)
        # v0.1.9 — drag-to-move boundary
        self.canvas.boundary_dragged.connect(self._on_boundary_dragged)
        # v0.1.9 — right-click context menu actions
        self.canvas.boundary_action_requested.connect(
            self._on_boundary_action_requested
        )
        self.canvas.vertex_action_requested.connect(
            self._on_vertex_action_requested
        )
        # v0.1.15 — right-click on a support
        self.canvas.support_action_requested.connect(
            self._on_support_action_requested
        )
        self.canvas.canvas_right_click_xy.connect(
            self._on_canvas_right_click_xy
        )
        self.canvas.vertex_drag_finished.connect(self._on_vertex_drag_finished)
        self.canvas.canvas_click_xy.connect(self._on_canvas_assign_click)

        # Results dock
        self.results_dock = ResultsDock(self)
        self.addDockWidget(Qt.BottomDockWidgetArea, self.results_dock)

        # Terminal dock (hidden by default)
        self.terminal_dock = TerminalDock(self)
        self.addDockWidget(Qt.BottomDockWidgetArea, self.terminal_dock)
        self.terminal_dock.attach_context(self.project, self.canvas, self)
        # v0.1.305 (D292) — every command that changes the model is one undo
        # step, as python_exec is for an agent (the owner's decision)
        self.terminal_dock.terminal.step_runner = (
            lambda run: self._model_step("Python script", run))
        self.terminal_dock.hide()

        # v0.1.7 — listen to project changes to update conditional UI
        # availability (Drawdown / Pressure Grid only when settings allow,
        # Tension Crack 1-only rule, etc.)
        self.project.add_listener(self._on_project_event)

        # Status bar
        self.ogr_status = OgrStatusBar(self)
        self.setStatusBar(self.ogr_status)
        # v0.1.656 (spec 014) -- the box of a typed point shows the three ways
        # of writing one, and its fixed width took the narrowest window from
        # 861 to 1043 pixels: it did not fit in half of a 1920 screen any
        # more. It gives way when there is no room.
        box = self.ogr_status.coord_input
        box.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
        box.setMinimumWidth(60)
        self.canvas.cursor_moved.connect(self.ogr_status.update_coords)
        self.canvas.status_message.connect(lambda m: self.ogr_status.showMessage(m, 3000))
        self.ogr_status.snap_toggled.connect(self._on_snap_toggle)
        self.ogr_status.grid_toggled.connect(self._on_grid_toggle)
        self.ogr_status.ortho_toggled.connect(self._on_ortho_toggle)
        self.ogr_status.osnap_toggled.connect(self._on_osnap_toggle)
        self.canvas.snap_flag_changed.connect(
            lambda attr, on: getattr(self.ogr_status, attr).setChecked(on))
        # v0.1.656 (spec 014) -- what a typed «@dx, dy» is measured from
        self.canvas.draw_reference_changed.connect(
            self.ogr_status.set_point_reference)
        # v0.1.3 — manual coord input forwards to the canvas' drawing state
        self.ogr_status.manual_coords_submitted.connect(self._on_manual_coords)

        # Menus & toolbar
        self._actions: dict[str, QAction] = {}
        self._build_actions()
        self._build_menus()
        self._build_toolbar()
        # v0.1.301 (D292) — Undo and Redo say what they would undo. The
        # stack is never replaced (New and Open clear it), so once is enough.
        self.command_stack.on_changed(self._refresh_undo_actions)
        self._refresh_undo_actions()
        # v0.1.437 (D414) -- the notes of an import follow its step
        self.command_stack.on_changed(self._refresh_import_notes)
        # v0.1.29 — apply the Groundwater dependency rules from the start
        self._update_groundwater_actions()
        self._update_statistics_actions()

        # v0.1.51 (phase M1) — data tips, plus a dialog and keyboard
        # shortcuts for the snap engine that ALREADY existed in the
        # canvas (ogr_ui/canvas/snap_engine.py). The audit wrongly
        # listed snapping as missing: the engine and the status-bar
        # toggles were there, only the configuration dialog, the F3/F8/F9
        # keys and the data tips were not.
        from ogr_ui.data_tip_mode import DataTipMode
        self.data_tip_mode = DataTipMode.MAXIMUM
        self._build_m1_extras()

        # v0.1.5: start with an EMPTY project. User can load demo via
        # File → Load Demo Slope.
        self.ogr_status.showMessage(self._startup_message(), 6000)
        # v0.1.7 — first availability refresh
        self.refresh_action_availability()

    # ==================================================================
    def _mk(self, key: str, text: str, slot, icon_key: Optional[str] = None,
            shortcut: Optional[str] = None, checkable: bool = False) -> QAction:
        act = QAction(tr(text), self)
        if icon_key:
            act.setIcon(icon(icon_key))
            # v0.1.316 (D301) — to build it again under another theme
            act.setProperty("ogr_icon_key", icon_key)
        if shortcut:
            act.setShortcut(QKeySequence(shortcut))
        if checkable:
            act.setCheckable(True)
        act.triggered.connect(slot)
        self._actions[key] = act
        return act

    def _build_actions(self) -> None:
        # File
        self._mk("new", "New Project", self.act_new, "new_project", "Ctrl+N")
        self._mk("load_demo", "Load Demo Slope", self.act_load_demo, None)
        self._mk("open", "Open Project...", self.act_open, "open_project", "Ctrl+O")
        self._mk("save", "Save", self.act_save, "save", "Ctrl+S")
        self._mk("save_as", "Save As...", self.act_save_as, "save_as", "Ctrl+Shift+S")
        self._mk("import_dxf", "Import DXF...", self.act_import_dxf, "import_dxf")
        self._mk("export_dxf", "Export DXF...", self.act_export_dxf, "export_dxf")
        self._mk("generate_report", "Generate Report...", self.act_generate_report, "print")
        self._mk("print", "Print...", self.act_print, "print", "Ctrl+P")
        self._mk("prefs", "Preferences...", self.act_preferences, "preferences")
        self._mk("exit", "Exit", self.close, None, "Ctrl+Q")

        # Edit
        self._mk("undo", "Undo", self.act_undo, "undo", "Ctrl+Z")
        self._mk("redo", "Redo", self.act_redo, "redo", "Ctrl+Y")
        self._mk("copy_img", "Copy Image", self.act_copy_image, "copy")

        # View / navigation (checkable for the tool-mode actions)
        self._mk("zoom_all", "Zoom All", self.canvas.zoom_all, "zoom_all", "F2")
        self._mk("zoom_in", "Zoom In",
                 lambda: self.canvas.zoom_by(1.25), "zoom_in", "F5")
        self._mk("zoom_out", "Zoom Out",
                 lambda: self.canvas.zoom_by(1 / 1.25), "zoom_out", "F4")

        self._mk("pan", "Pan",
                 lambda: self._set_tool(ToolMode.PAN),
                 "pan", "F10", checkable=True)
        self._mk("zoom_window", "Zoom Window",
                 lambda: self._set_tool(ToolMode.ZOOM_WINDOW),
                 "zoom_window", None, checkable=True)
        self._mk("zoom_mouse", "Zoom Mouse",
                 lambda: self._set_tool(ToolMode.ZOOM_MOUSE),
                 None, None, checkable=True)
        self._mk("select", "Select",
                 lambda: self._set_tool(ToolMode.SELECT),
                 None, "Escape", checkable=True)
        self._actions["select"].setChecked(True)

        self._mk("grid_toggle", "Grid", self._toggle_grid, "grid", "F7", checkable=True)
        # v0.1.51 — Snap dialog (the F3 / F8 / F9 keys are bound directly)
        self._mk("snap_opts", "Snap...", self._snap_options, None,
                 shortcut="Ctrl+Shift+S")
        self._actions["grid_toggle"].setChecked(True)
        self._mk("ruler_toggle", "Ruler", self._toggle_ruler, "ruler", None, checkable=True)
        self._actions["ruler_toggle"].setChecked(True)
        self._mk("grayscale", "Grayscale", self._toggle_grayscale, None, None, checkable=True)
        self._mk("display_opts", "Display Options...", self.act_display_options, "display_options", "Ctrl+D")

        # Analysis
        self._mk("project_settings", "Project Settings...", self.act_project_settings, "project_settings", "Ctrl+J")
        self._mk("compute", "Compute", self.act_compute, "compute", "Ctrl+T")
        self._mk("interpret", "Interpret", self.act_interpret, "interpret")
        self._mk("analysis_notes", "Analysis Notes...",
                 self.act_analysis_notes)
        self._mk("info_viewer", "Info Viewer", self.act_info_viewer, "info_viewer", "Ctrl+I")

        # Boundaries — v0.1.2 interactive tools
        self._mk("add_ext", "Add External Boundary",
                 lambda: self._set_tool(ToolMode.DRAW_EXTERNAL), "ext_boundary", "Ctrl+1")
        self._mk("add_mat", "Add Material Boundary",
                 lambda: self._set_tool(ToolMode.DRAW_MATERIAL), "mat_boundary", "Ctrl+2")
        self._mk("add_wt", "Add Water Table",
                 lambda: self._set_tool(ToolMode.DRAW_WATER_TABLE), "water_table", "Ctrl+3")
        self._mk("add_drawdown", "Add Drawdown Line",
                 lambda: self._set_tool(ToolMode.DRAW_DRAWDOWN), "piezo_line", "Ctrl+4")
        self._mk("add_piezo", "Add Piezometric Line",
                 lambda: self._set_tool(ToolMode.DRAW_PIEZOMETRIC), "piezo_line", "Ctrl+5")
        self._mk("add_crack", "Add Tension Crack",
                 lambda: self._set_tool(ToolMode.DRAW_TENSION_CRACK), "tension_crack", "Ctrl+6")
        # v0.1.121 — a polyline with a strength of its own. It sits with the
        # other boundary-creation actions because that is what it is to the
        # user, even though the engine never treats it as model geometry.
        self._mk("add_weak_layer", "Add Weak Layer",
                 lambda: self._set_tool(ToolMode.DRAW_WEAK_LAYER), None, "Ctrl+7")
        self._mk("add_aniso_surface", "Add Anisotropic Surface",
                 lambda: self._set_tool(ToolMode.DRAW_ANISOTROPIC_SURFACE),
                 None, "Ctrl+8")
        # v0.1.23 — Water Pressure Grid editor (Phase 0 groundwater)
        self._mk("wp_grid", "Water Pressure Grid...",
                 self._edit_water_pressure_grid, "water_table")
        # v0.1.29 — Groundwater mode (Phase 5). Ordered by the real
        # workflow, which is sequential and has hard dependencies.
        # v0.1.38 — Statistics (Phase P5 of the probabilistic plan)
        self._mk("back_analysis", "Back Analysis of Support Force...",
                 self._back_analysis, None)
        self._mk("stat_vars", "Random Variables...",
                 self._edit_random_variables, None)
        self._mk("stat_compute", "Compute Statistics",
                 self._compute_statistics, None)
        self._mk("stat_show", "Show Statistics",
                 self._show_statistics, None)
        self._mk("gw_hydraulic", "Define Hydraulic Properties...",
                 self._define_hydraulic_properties, None)
        self._mk("gen_mesh", "Generate FE Mesh...",
                 self._generate_fem_mesh, None)
        self._mk("reset_mesh", "Reset FE Mesh",
                 self._reset_fem_mesh, None)
        self._mk("gw_bcs", "Set Boundary Conditions...",
                 self._set_boundary_conditions, None)
        self._mk("gw_transient", "Transient Groundwater...",
                 self._edit_transient_stages, None)
        self._mk("gw_compute", "Compute Groundwater",
                 self._compute_groundwater, None)
        self._mk("gw_interpret", "Interpret Groundwater",
                 self._interpret_groundwater, None)
        # v0.1.70 — the drawdown level that is critical is not always the
        # total one, and nothing in the interface used to suggest looking.
        self._mk("drawdown_sweep", "Drawdown Level Sweep...",
                 self._drawdown_sweep, None)

        self._mk("del_boundary", "Delete Boundary",
                 lambda: self._set_tool(ToolMode.DELETE_BOUNDARY), "boundary_delete")
        self._mk("move_boundary", "Move Boundary",
                 lambda: self._set_tool(ToolMode.MOVE_BOUNDARY), None)
        self._mk("copy_boundary", "Copy Boundary",
                 lambda: self._set_tool(ToolMode.COPY_BOUNDARY), "copy")

        self._mk("scale_boundary", "Scale Boundary...",
                 self.act_scale_boundary, None)
        self._mk("rotate_boundary", "Rotate Boundary...",
                 self.act_rotate_boundary, None)
        self._mk("expand_shrink", "Expand / Shrink External...",
                 self.act_expand_shrink, None)
        self._mk("change_slope", "Change Slope Angle...",
                 self.act_change_slope_angle, None)
        self._mk("convert_boundary", "Convert Boundary...",
                 lambda: self._set_tool(ToolMode.CONVERT_BOUNDARY), None)
        self._mk("simplify_boundary", "Simplify Boundary...",
                 self.act_simplify_boundary, None)
        self._mk("geometry_cleanup", "Geometry Cleanup...",
                 self.act_geometry_cleanup, None)
        self._mk("edit_coordinates", "Edit Coordinates...",
                 self.act_edit_coordinates, None)

        self._mk("move_vertex", "Move Vertex",
                 lambda: self._set_tool(ToolMode.MOVE_VERTEX), "move_vertex")
        self._mk("insert_vertex", "Insert Vertex",
                 lambda: self._set_tool(ToolMode.INSERT_VERTEX), "insert_vertex")
        self._mk("delete_vertex", "Delete Vertex",
                 lambda: self._set_tool(ToolMode.DELETE_VERTEX), "delete_vertex")

        # v0.1.418 (D355) -- the two entries of Properties say which is
        # which: this one is the canvas mode alone, the other opens the panel
        self._mk("assign_material", "Assign Material by Clicking",
                 lambda: self._set_tool(ToolMode.ASSIGN_MATERIAL),
                 "assign_by_click")

        self._mk("selection_filter", "Selection Filter...",
                 self.act_selection_filter, None, "Ctrl+F")

        # Loading
        self._mk("add_dist", "Add Distributed Load...", self.act_add_distributed_load, "distributed_load")
        self._mk("add_line", "Add Line Load...", self.act_add_line_load, "line_load")
        self._mk("seismic", "Seismic Load...", self.act_seismic_load, "seismic_load")
        self._mk("seismic_records", "Seismic Records...",
                 self.act_seismic_records, "seismic_load")
        self._mk("del_load", "Delete Load", self.act_delete_load, "delete_load")

        # Support
        self._mk("add_support", "Add Support",
                 self.act_add_support, "add_support")
        self._mk("support_pattern", "Add Support Pattern...",
                 self.act_add_support_pattern, "support_pattern")
        self._mk("del_support", "Delete Support",
                 self.act_delete_support_mode, "delete_support")
        self._mk("stretch_support", "Stretch Support",
                 self.act_stretch_support_mode, "stretch_support")

        # Surfaces — Surface Options is HERE (as per spec)
        self._mk("surface_opts", "Surface Options...",
                 self.act_surface_options, "surface_options")
        self._mk("auto_grid", "Auto Grid", self.act_auto_grid, "auto_grid")
        self._mk("add_grid", "Add Grid...", self.act_add_grid, "auto_grid")
        # v0.1.166 (D102) - the label, the key and the icon all used to say
        # "surface": the action draws a Block Search object and adds no
        # surface at all. No ellipsis, because every draw-mode action in
        # this window goes without one; "..." is reserved for a dialog.
        # v0.1.232 (D109) - it is the WINDOW now, by name: the reference
        # has four Block Search objects, and a label saying "Object" for
        # the one that draws a window would read as all of them. The key
        # stays, so nothing that finds the action by key has to move.
        self._mk("block_object", "Add Block Search Window",
                 self.act_add_block_search_object, "block_object")
        self._mk("block_line", "Add Block Search Line",
                 self.act_add_block_search_line, "block_line")
        self._mk("block_point", "Add Block Search Point",
                 self.act_add_block_search_point, "block_point")
        self._mk("block_polyline", "Add Block Search Polyline",
                 self.act_add_block_search_polyline, "block_polyline")
        # v0.1.55 (phase M4) — focus objects, optimisation and the
        # remaining surface entries.
        from ogr_slip2d.focus import FocusKind as _FK
        for key, label, kind in (
            ("focus_window", "Add Focus Window...", _FK.WINDOW),
            ("focus_line", "Add Focus Line...", _FK.LINE),
            ("focus_point", "Add Focus Point...", _FK.POINT),
            ("focus_tangent", "Add Focus Tangent...", _FK.TANGENT),
        ):
            self._mk(key, label,
                     lambda _c=False, k=kind: self._add_focus(k), None)
        self._mk("focus_manage", "Manage Focus Objects...",
                 self._manage_focus, None)
        self._mk("optimize_surfaces", "Optimize Surfaces...",
                 self._optimize_surfaces, None)
        self._mk("surf_centre_radius", "Add Surface (centre and radius)",
                 self._add_surface_centre_radius, None)
        # v0.1.168 (D101) — the second way the reference documents to add a
        # circular surface. No ellipsis: it enters a draw mode and opens no
        # dialog, and every draw-mode action in this window goes without
        # one. No icon either, like its sibling above — and the key the old
        # scaffolding used, ``surface_3pts``, stays out of the catalogue:
        # v0.1.166 removed it and a test pins its absence.
        self._mk("surf_three_points", "Add Surface (three points)",
                 self._add_surface_three_points, None)
        # v0.1.157 (D58) — adding without removing would be a one-way door.
        self._mk("surf_manage", "Manage Surfaces...",
                 self._manage_user_surfaces, None)
        # v0.1.427 (D357) — the non-circular surfaces drawn by hand, with
        # actions of their own: the circle actions stay as they were, tied
        # to a circular run, and these are tied to a non-circular one. No
        # ellipsis on the first: it enters a draw mode (the convention of
        # D102).
        self._mk("surf_polyline_add", "Add Non-Circular Surface",
                 self._add_user_polyline, None)
        self._mk("surf_polyline_manage", "Manage Non-Circular Surfaces...",
                 self._manage_user_polylines, None)
        # v0.1.465 (D357)
        self._mk("surf_polyline_sarma", "Sarma Data per Vertex...",
                 self._edit_user_polyline_sarma, None)
        # v0.1.469 (D357) -- the angle tool; no ellipsis: they enter a
        # canvas mode (D102)
        self._mk("surf_polyline_sarma_set", "Set Sarma Face Angles",
                 self._set_sarma_angles, None)
        self._mk("surf_polyline_sarma_remove", "Remove Sarma Face Angles",
                 self._remove_sarma_angles, None)
        self._mk("slope_limits_move", "Move Slope Limits...",
                 self._move_slope_limits, None)
        self._mk("slope_limits_reset", "Reset Slope Limits",
                 self._reset_slope_limits, None)
        # v0.1.56 — was a placeholder message; the limits now exist on
        # SearchSettings and reach the engine (v0.1.55), so Define is
        # simply Move with the same dialog.
        self._mk("slope_limits", "Define Limits...",
                 self._move_slope_limits, "slope_limits")
        # v0.1.92 — the moment axis for non-circular surfaces. A moment
        # method has to take moments about something, and a polyline offers
        # no natural point; leaving it out meant the automatic axis could
        # never be overridden. Reachable from the menu (rule 3).
        self._mk("moment_axis", "Define Moment Axis...",
                 self._define_moment_axis, None)
        self._mk("moment_axis_reset", "Reset Moment Axis",
                 self._reset_moment_axis, None)

        # Properties
        self._mk("def_materials", "Define Materials...", self.act_define_materials, "define_materials")
        self._mk("def_support", "Define Support...",
                 self.act_define_support, "define_support")
        self._mk("assign", "Assign Materials Panel...",
                 self.act_open_assign_panel, "assign")
        # v0.1.7
        self._mk("def_tension_crack", "Define Tension Crack...",
                 self.act_define_tension_crack, None)
        # v0.1.62
        self._mk("assign_water_surface", "Assign Water Surface...",
                 self.act_assign_water_surface, None)

        # Tools
        # v0.1.56 (phase M5) — the remaining minor-menu entries.
        self._mk("import_props", "Import Properties...",
                 self._import_properties, None)
        self._mk("export_image", "Export Image...", self._export_image,
                 None)
        self._mk("page_setup", "Page Setup...", self._page_setup, None)
        self._mk("print_preview", "Print Preview...",
                 self._print_preview, None)
        self._mk("modify_load", "Modify Load...", self._modify_load,
                 None)
        self._mk("modify_support", "Modify Support...",
                 self._modify_support, None)
        self._mk("move_support", "Move Support...", self._move_support,
                 None)
        self._mk("ungroup_pattern", "Ungroup Support Pattern",
                 self._ungroup_pattern, None)
        self._mk("check_updates", "Check for Updates...",
                 self._check_updates, None)
        self._mk("pic_bitmap", "Bitmap", self._pic_bitmap, None,
                 checkable=True)
        self._mk("pic_vector", "Vector (SVG)", self._pic_vector, None,
                 checkable=True)
        self._actions["pic_bitmap"].setChecked(True)

        # v0.1.56 — these three were placeholders; they now write to the
        # annotation layer built in v0.1.54 instead of showing a message.
        # v0.1.416 (D354) — each tool enters its canvas mode, named here so
        # the census of entered modes reads it (``mode=``)
        self._mk("add_text", "Add Text",
                 lambda: self._start_annotation(mode=ToolMode.DRAW_ANN_TEXT),
                 "add_text")
        # v0.1.331 (D329a) — two clicks on the canvas, the distance on the
        # status bar, nothing in the model: it was the typed-coordinates
        # Dimension Length below, and stored a dimension like it
        self._mk("measure", "Measure",
                 lambda: self.canvas.set_tool_mode(ToolMode.MEASURE),
                 "measure")
        self._mk("dim_len", "Dimension Length",
                 lambda: self._start_annotation(
                     mode=ToolMode.DRAW_ANN_DIM_LENGTH),
                 "dim_length")
        self._mk("dim_ang", "Dimension Angle",
                 lambda: self._start_annotation(
                     mode=ToolMode.DRAW_ANN_DIM_ANGLE),
                 "dim_angle")
        self._mk("mat_tab", "Material Properties Table",
                 lambda: self._properties_table("materials"),
                 "material_table")
        # v0.1.54 (phase M3) — drawing primitives, property tables and
        # object management. Primitives write to the ANNOTATION layer,
        # which the solver never reads.
        self._mk("draw_line", "Line", lambda: self._start_annotation(
            mode=ToolMode.DRAW_ANN_LINE), None)
        self._mk("draw_arrow", "Arrow", lambda: self._start_annotation(
            mode=ToolMode.DRAW_ANN_ARROW), None)
        self._mk("draw_polyline", "Polyline", lambda: self._start_annotation(
            mode=ToolMode.DRAW_ANN_POLYLINE), None)
        self._mk("draw_polygon", "Polygon", lambda: self._start_annotation(
            mode=ToolMode.DRAW_ANN_POLYGON), None)
        self._mk("draw_rect", "Rectangle", lambda: self._start_annotation(
            mode=ToolMode.DRAW_ANN_RECTANGLE), None)
        self._mk("draw_circle", "Circle", lambda: self._start_annotation(
            mode=ToolMode.DRAW_ANN_CIRCLE), None)
        self._mk("sup_tab", "Support Properties Table",
                 lambda: self._properties_table("supports"), None)
        self._mk("hyd_tab", "Hydraulic Properties Table",
                 lambda: self._properties_table("hydraulic"), None)
        self._mk("dim_x", "Dimension X", lambda: self._start_annotation(
            mode=ToolMode.DRAW_ANN_DIM_X), None)
        self._mk("dim_y", "Dimension Y", lambda: self._start_annotation(
            mode=ToolMode.DRAW_ANN_DIM_Y), None)
        self._mk("add_axes", "Add Axes", lambda: self._start_annotation(
            mode=ToolMode.DRAW_ANN_AXES), None)
        self._mk("add_image", "Add Image...", self._add_image, None)
        # v0.1.624 (spec 012, RF-5) -- one more annotation: a symbol, and
        # not a water table
        self._mk("add_water_level", "Water Level Symbol",
                 lambda: self._start_annotation(
                     mode=ToolMode.DRAW_ANN_WATER_LEVEL), None)
        self._mk("convert_tool", "Convert Tool to Boundary...",
                 self._convert_tool_to_boundary, None)
        self._mk("ann_show_all", "Show All Annotations",
                 lambda: self._set_annotations_visible(True), None)
        self._mk("ann_hide_all", "Hide All Annotations",
                 lambda: self._set_annotations_visible(False), None)
        self._mk("ann_delete_all", "Delete All Annotations",
                 self._delete_all_annotations, None)
        self._mk("ann_manage", "Manage Annotations...",
                 self._manage_annotations, None)

        # Window
        self._mk("terminal", "Terminal", self.act_terminal, None, "Ctrl+`", checkable=True)
        # v0.1.203 (spec 008, F4) — the live bridge an agent drives this
        # window through (``ogr_gui.agent_bridge``).
        self._mk("agent_bridge", "Agent bridge (MCP)",
                 self._toggle_agent_bridge, None, None, checkable=True)
        self._actions["agent_bridge"].setToolTip(tr(
            "Let an AI agent drive this window: start the MCP server with "
            "'ogr-slip2d-mcp --attach'. Local connections only, with a "
            "token."))

        # Help
        self._mk("help", "Help Topics", self.act_help, "help", "F1")
        self._mk("about", "About OGR Slip2D", self.act_about, "about")

    # ==================================================================
    def _build_menus(self) -> None:
        mb = self.menuBar()

        m_file = mb.addMenu(tr("File"))
        for k in ["new", "open", "save", "save_as"]:
            m_file.addAction(self._actions[k])
        m_file.addSeparator()
        m_file.addAction(self._actions["load_demo"])
        m_file.addSeparator()
        m_file.addAction(self._actions["import_props"])
        m_file.addAction(self._actions["import_dxf"])
        m_file.addAction(self._actions["export_dxf"])
        m_file.addSeparator()
        m_file.addAction(self._actions["generate_report"])
        m_file.addAction(self._actions["export_image"])
        m_file.addSeparator()
        m_file.addAction(self._actions["page_setup"])
        m_file.addAction(self._actions["print_preview"])
        m_file.addAction(self._actions["print"])
        m_file.addSeparator()
        m_file.addAction(self._actions["prefs"])
        m_file.addSeparator()
        m_file.addAction(self._actions["exit"])

        m_edit = mb.addMenu(tr("Edit"))
        m_edit.addAction(self._actions["undo"])
        m_edit.addAction(self._actions["redo"])
        m_edit.addSeparator()
        m_edit.addAction(self._actions["copy_img"])
        # v0.1.56 — the format Copy Image puts on the clipboard. Bitmap
        # pastes anywhere; vector stays sharp when a figure is enlarged
        # in a report, which is what a printed section usually needs.
        m_pic = m_edit.addMenu(tr("Picture Format"))
        for k in ["pic_bitmap", "pic_vector"]:
            m_pic.addAction(self._actions[k])

        m_view = mb.addMenu(tr("View"))
        # Zoom submenu
        zoom_menu = m_view.addMenu(tr("Zoom"))
        for k in ["zoom_all", "zoom_in", "zoom_out"]:
            zoom_menu.addAction(self._actions[k])
        zoom_menu.addSeparator()
        zoom_menu.addAction(self._actions["zoom_window"])
        zoom_menu.addAction(self._actions["zoom_mouse"])
        zoom_menu.addAction(self._actions["pan"])
        zoom_menu.addAction(self._actions["select"])

        m_view.addSeparator()
        m_view.addAction(self._actions["grid_toggle"])
        m_view.addAction(self._actions["snap_opts"])
        m_view.addAction(self._actions["ruler_toggle"])
        m_view.addAction(self._actions["grayscale"])
        m_view.addSeparator()
        m_view.addAction(self._actions["display_opts"])

        m_ana = mb.addMenu(tr("Analysis"))
        m_ana.addAction(self._actions["project_settings"])
        m_ana.addAction(self._actions["info_viewer"])
        m_ana.addSeparator()
        m_ana.addAction(self._actions["compute"])
        m_ana.addAction(self._actions["interpret"])
        m_ana.addAction(self._actions["analysis_notes"])

        m_bnd = mb.addMenu(tr("Boundaries"))
        # Creation
        for k in ["add_ext", "add_mat", "add_wt", "add_drawdown", "add_piezo",
                  "add_crack", "add_weak_layer", "add_aniso_surface"]:
            m_bnd.addAction(self._actions[k])
        m_bnd.addSeparator()
        # Advanced geometry
        for k in ["expand_shrink", "change_slope"]:
            m_bnd.addAction(self._actions[k])
        m_bnd.addSeparator()
        # Edit submenu
        m_edit_bnd = m_bnd.addMenu(tr("Edit"))
        for k in ["del_boundary", "move_boundary", "copy_boundary",
                  "scale_boundary", "rotate_boundary"]:
            m_edit_bnd.addAction(self._actions[k])
        m_edit_bnd.addSeparator()
        for k in ["insert_vertex", "move_vertex", "delete_vertex"]:
            m_edit_bnd.addAction(self._actions[k])
        m_bnd.addSeparator()
        # Maintenance
        for k in ["convert_boundary", "simplify_boundary",
                  "geometry_cleanup", "edit_coordinates"]:
            m_bnd.addAction(self._actions[k])
        m_bnd.addSeparator()
        m_bnd.addAction(self._actions["selection_filter"])

        m_load = mb.addMenu(tr("Loading"))
        for k in ["add_dist", "add_line", "seismic", "seismic_records",
                  "modify_load", "del_load"]:
            m_load.addAction(self._actions[k])

        m_sup = mb.addMenu(tr("Support"))
        for k in ["add_support", "support_pattern", "modify_support",
                  "move_support", "stretch_support", "ungroup_pattern",
                  "del_support"]:
            m_sup.addAction(self._actions[k])
        m_sup.addSeparator()
        # The reference places Back Analysis in the Support menu
        m_sup.addAction(self._actions["back_analysis"])

        m_surf = mb.addMenu(tr("Surfaces"))
        m_surf.addAction(self._actions["surface_opts"])
        m_surf.addSeparator()
        m_surf.addAction(self._actions["auto_grid"])
        m_surf.addAction(self._actions["add_grid"])
        m_surf.addAction(self._actions["block_object"])
        m_surf.addAction(self._actions["block_line"])
        m_surf.addAction(self._actions["block_point"])
        m_surf.addAction(self._actions["block_polyline"])
        m_surf.addAction(self._actions["surf_centre_radius"])
        m_surf.addAction(self._actions["surf_three_points"])
        m_surf.addAction(self._actions["surf_manage"])
        m_surf.addAction(self._actions["surf_polyline_add"])
        m_surf.addAction(self._actions["surf_polyline_manage"])
        m_surf.addAction(self._actions["surf_polyline_sarma"])
        m_surf.addAction(self._actions["surf_polyline_sarma_set"])
        m_surf.addAction(self._actions["surf_polyline_sarma_remove"])
        m_surf.addSeparator()
        m_focus = m_surf.addMenu(tr("Focus Search"))
        for k in ["focus_window", "focus_line", "focus_point",
                  "focus_tangent"]:
            m_focus.addAction(self._actions[k])
        m_focus.addSeparator()
        m_focus.addAction(self._actions["focus_manage"])
        m_surf.addAction(self._actions["optimize_surfaces"])
        m_surf.addSeparator()
        m_limits = m_surf.addMenu(tr("Slope Limits"))
        for k in ["slope_limits", "slope_limits_move",
                  "slope_limits_reset"]:
            m_limits.addAction(self._actions[k])
        m_limits.addSeparator()
        for k in ["moment_axis", "moment_axis_reset"]:
            m_limits.addAction(self._actions[k])

        m_prop = mb.addMenu(tr("Properties"))
        for k in ["def_materials", "def_support", "assign",
                  # v0.1.42 — the click-to-assign canvas tool was also
                  # unreachable from any menu, like the groundwater ones.
                  "assign_material", "def_tension_crack",
                  # v0.1.62 — bulk assignment of a water surface.
                  "assign_water_surface"]:
            m_prop.addAction(self._actions[k])

        # v0.1.42 — Groundwater and Statistics menus.
        #
        # The actions for the groundwater module (v0.1.23-v0.1.31), the
        # probabilistic module (v0.1.33-v0.1.38) and the support back
        # analysis (v0.1.40) were being REGISTERED but never added to any
        # menu, so none of them was reachable from the menu bar: the
        # dialogs and interpret windows existed but the user had no way
        # in. They are grouped here following the reference layout, where
        # groundwater is its own top-level menu ordered by the real
        # workflow (properties -> mesh -> boundary conditions -> compute
        # -> interpret).
        m_gw = mb.addMenu(tr("Groundwater"))
        m_gw.addAction(self._actions["gw_hydraulic"])
        m_gw.addSeparator()
        m_gw.addAction(self._actions["wp_grid"])
        m_gw.addSeparator()
        m_gw_mesh = m_gw.addMenu(tr("Mesh"))
        m_gw_mesh.addAction(self._actions["gen_mesh"])
        m_gw_mesh.addAction(self._actions["reset_mesh"])
        m_gw.addAction(self._actions["gw_bcs"])
        m_gw.addSeparator()
        m_gw.addAction(self._actions["gw_transient"])
        m_gw.addSeparator()
        m_gw.addAction(self._actions["drawdown_sweep"])
        m_gw.addSeparator()
        m_gw.addAction(self._actions["gw_compute"])
        m_gw.addAction(self._actions["gw_interpret"])

        m_stat = mb.addMenu(tr("Statistics"))
        m_stat.addAction(self._actions["stat_vars"])
        m_stat.addSeparator()
        m_stat.addAction(self._actions["stat_compute"])
        m_stat.addAction(self._actions["stat_show"])

        m_tools = mb.addMenu(tr("Tools"))
        m_draw = m_tools.addMenu(tr("Draw"))
        for k in ["draw_line", "draw_arrow", "draw_polyline",
                  "draw_polygon", "draw_rect", "draw_circle", "add_text",
                  "add_water_level"]:
            m_draw.addAction(self._actions[k])
        m_dim = m_tools.addMenu(tr("Dimensions"))
        for k in ["dim_len", "dim_ang", "dim_x", "dim_y"]:
            m_dim.addAction(self._actions[k])
        m_tools.addAction(self._actions["add_axes"])
        m_tools.addAction(self._actions["add_image"])
        m_tools.addAction(self._actions["measure"])
        m_tools.addSeparator()
        m_tab = m_tools.addMenu(tr("Property Tables"))
        for k in ["mat_tab", "sup_tab", "hyd_tab"]:
            m_tab.addAction(self._actions[k])
        m_tools.addSeparator()
        # The single, explicit bridge from annotation to model geometry
        m_tools.addAction(self._actions["convert_tool"])
        m_tools.addSeparator()
        m_tools.addAction(self._actions["agent_bridge"])
        m_tools.addSeparator()
        m_ann = m_tools.addMenu(tr("Annotations"))
        for k in ["ann_manage", "ann_show_all", "ann_hide_all",
                  "ann_delete_all"]:
            m_ann.addAction(self._actions[k])

        # v0.1.57 (phase M6) — a live session registry. The menu was
        # three inert lambdas; it now lists the open windows, marks the
        # active one and flags unsaved changes with an asterisk, and is
        # rebuilt each time it opens so it cannot go stale.
        m_win = mb.addMenu(tr("Window"))
        self._window_menu = m_win
        m_win.aboutToShow.connect(self._rebuild_window_menu)
        self._rebuild_window_menu()

        m_help = mb.addMenu(tr("Help"))
        m_help.addAction(self._actions["help"])
        m_help.addAction(self._actions["check_updates"])
        m_help.addSeparator()
        m_help.addAction(self._actions["about"])

        # v0.1.288 (D289) — a disabled entry says why on the status bar.
        self._disabled_reason = DisabledReasonFilter(self)
        for menu in mb.findChildren(QMenu):
            menu.installEventFilter(self._disabled_reason)

    # ==================================================================
    def _build_toolbar(self) -> None:
        tb = QToolBar(tr("Main"), self)
        tb.setMovable(False)
        self.addToolBar(Qt.TopToolBarArea, tb)

        groups = [
            ["new", "open", "save", "save_as", "print"],
            ["undo", "redo"],
            ["project_settings", "compute", "interpret"],
            ["zoom_all", "zoom_in", "zoom_out", "zoom_window", "zoom_mouse", "pan", "select"],
            ["display_opts"],
            ["add_ext", "add_mat", "add_wt", "add_drawdown", "add_piezo", "add_crack",
             "expand_shrink", "change_slope", "del_boundary"],
            ["move_vertex", "insert_vertex", "delete_vertex"],
            ["add_dist", "add_line", "seismic", "del_load"],
            ["add_support", "support_pattern", "stretch_support",
             "del_support"],
            ["auto_grid", "block_object", "surface_opts", "slope_limits"],
            ["def_materials", "def_support", "assign"],
            ["add_text", "measure", "dim_len", "dim_ang", "mat_tab"],
            ["help", "about"],
        ]
        for group in groups:
            for k in group:
                if k in self._actions:
                    tb.addAction(self._actions[k])
            tb.addSeparator()

    # ==================================================================
    # Tool-mode handling
    # ==================================================================
    def _set_tool(self, mode: ToolMode) -> None:
        self.canvas.set_tool_mode(mode)

    def _on_segment_picked(self, x0: float, y0: float,
                           x1: float, y1: float) -> None:
        """The one owner of ``canvas.segment_picked`` (v0.1.311, D308).

        Hands the two clicks to the mode they were made in; any other mode
        is not waiting for a segment, and the pick goes nowhere.
        """
        handler = {
            ToolMode.ADD_DISTRIBUTED_LOAD: self._on_dist_load_segment_picked,
            ToolMode.PICK_GRID_RECT: self._on_grid_picked,
            ToolMode.ADD_SUPPORT: self._on_add_support_picked,
            ToolMode.ADD_SUPPORT_PATTERN: self._on_pattern_picked,
            ToolMode.STRETCH_SUPPORT: self._on_stretch_support_picked,
            ToolMode.MEASURE: self._on_measured,
        }.get(self.canvas.tool_mode)
        if handler is not None:
            handler(x0, y0, x1, y1)

    def _on_measured(self, x0: float, y0: float,
                     x1: float, y1: float) -> None:
        """Measure: the two points' distance on the status bar (v0.1.331,
        D329a). The mode stays, for the next pair, until Esc."""
        from ogr_gui.labels import measurement_text
        self.ogr_status.showMessage(measurement_text(x0, y0, x1, y1), 15000)

    def _forget_pending_picks(self, mode) -> None:
        """Drop what an action armed for a mode that is no longer active.

        v0.1.311 (D308) — the load of Add Distributed Load and the pattern
        of Add Support Pattern outlived Esc and a change of tool. A grid
        pick needs nothing here: it is armed by its mode alone.
        """
        if mode is not ToolMode.ADD_DISTRIBUTED_LOAD:
            self._pending_dist_load = None
        if mode is not ToolMode.ADD_SUPPORT_PATTERN:
            self._active_pattern = None

    def _sync_tool_actions(self, mode) -> None:
        """Keep the toggled state of Pan / Zoom Window / Zoom Mouse /
        Select in sync with the canvas' current mode."""
        mapping = {
            ToolMode.PAN: "pan",
            ToolMode.ZOOM_WINDOW: "zoom_window",
            ToolMode.ZOOM_MOUSE: "zoom_mouse",
            ToolMode.SELECT: "select",
        }
        for m, key in mapping.items():
            if key in self._actions:
                self._actions[key].setChecked(m == mode)

    # ==================================================================
    # File actions
    # ==================================================================
    def _tool_msg(self, name: str) -> None:
        self.ogr_status.showMessage(
            tr('Tool: {0} — interactive placement scheduled for next '
               'release').format(name), 4000
        )

    def _ask_unsaved(self, title: str, text: str) -> str:
        """Save / Discard / Cancel about the unsaved changes of the project:
        ``"save"``, ``"discard"`` or ``"cancel"`` (v0.1.296, D283 — one
        question for New and for closing the window).

        Without a screen — the ``offscreen`` platform the tests run on —
        nobody can answer, and a modal box would block for ever (AGENTS.md):
        ``"discard"``, without opening anything."""
        if QApplication.platformName() == "offscreen":
            return "discard"
        r = QMessageBox.question(
            self, title, text,
            QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
        if r == QMessageBox.Save:
            return "save"
        if r == QMessageBox.Discard:
            return "discard"
        return "cancel"

    @staticmethod
    def _new_project() -> Project:
        """An empty project signed as Preferences says (v0.1.623, D529)."""
        from .user_prefs import sign_new_project
        project = Project("Untitled")
        sign_new_project(project)
        return project

    def act_new(self) -> None:
        # v0.1.407 (D392) — the rule Open follows: Save went on to the new
        # project whether or not it saved, so Save As cancelled (or a write
        # that failed) lost the changes the user had just asked to keep.
        if not self._may_replace_project(tr("New Project")):
            return
        self._attach_project(self._new_project())
        self.terminal_dock.attach_context(self.project, self.canvas, self)
        self.command_stack.clear()
        # v0.1.433 (D411) -- the default name in the interface's language
        from .labels import project_label
        self.setWindowTitle(
            f"OGR Slip2D v{self.VERSION} — {project_label(self.project)}")

    @staticmethod
    def _dxf_counts(created: dict) -> str:
        """What a DXF import created, kind by kind, in the interface's
        language and in the order of the kinds. v0.1.433 (D411): the keys
        are the stored ones («EXTERNAL», «WATER_TABLE»), which the agent
        keeps reading; the status bar printed them."""
        from ogr_core.geometry import BoundaryType
        from .labels import boundary_type_label
        order = {t.name: i for i, t in enumerate(BoundaryType)}

        def kind(key):
            try:
                return boundary_type_label(BoundaryType[key])
            except KeyError:
                return key
        return ", ".join(
            "%s: %d" % (kind(k), v) for k, v in
            sorted(created.items(), key=lambda kv: (order.get(kv[0], 99),
                                                    kv[0])))

    @staticmethod
    def _startup_message() -> str:
        """What the status bar says when the window opens. v0.1.433 (D411):
        the menu path by its own entries' names; «File → Load Demo Slope»
        was English after «Listo»."""
        return tr("Ready — {0} → {1} to start with a sample model.").format(
            tr("File"), tr("Load Demo Slope"))

    def _may_replace_project(self, title: str) -> bool:
        """Whether the project may be replaced: yes when it has nothing
        unsaved; otherwise the question of New and of closing the window
        (``_ask_unsaved``), and yes only to Discard, or to Save when the
        save did save (v0.1.406, D391). Save As cancelled, or a save that
        failed, leaves the changes unsaved, and the project stays."""
        if not self.project.is_dirty:
            return True
        answer = self._ask_unsaved(
            title, tr("Current project has unsaved changes. Save first?"))
        if answer == "save":
            self.act_save()
            return not self.project.is_dirty
        return answer == "discard"

    def act_open(self) -> None:
        # v0.1.406 (D391) — Open replaced a project with unsaved changes
        # without a word, where New and closing the window ask (D283): the
        # interface test of 0.1.402 lost its edits that way three times.
        # Asked before the file dialog, as New asks before anything.
        if not self._may_replace_project(tr("Open Project...")):
            return
        path, _ = get_open_file_name(
            self, tr("Open Project..."),
            tr("OGR Project (*.ogr *.json);;All Files (*)"),
        )
        if not path:
            return
        try:
            self._open_path(path)
        except Exception as e:  # noqa: BLE001
            from .core_messages import error_text
            QMessageBox.critical(self, tr("Error"), tr(
                'Could not open project:\n{0}').format(error_text(e)))

    def open_from_command_line(self, path) -> bool:
        """Open the project the program was started with, or that macOS
        sent to it (v0.1.549, spec 011 RF-7, RF-8): a double click on a
        ``.ogr``. A path that does not exist leaves the new project and
        says so in the status bar; one that cannot be read is said as
        Open says it. Unsaved changes are asked about first, as Open asks
        (the Finder can send a file to a program already working)."""
        if not Path(path).is_file():
            self.statusBar().showMessage(tr(
                "{0} not found: a new project is open instead.").format(
                    Path(path).name), 15000)
            return False
        if not self._may_replace_project(tr("Open Project...")):
            return False
        try:
            self._open_path(path)
        except Exception as e:  # noqa: BLE001
            from .core_messages import error_text
            QMessageBox.critical(self, tr("Error"), tr(
                'Could not open project:\n{0}').format(error_text(e)))
            return False
        # v0.1.655 — no dialog picked it, and the next session starts there
        remember_folder(self, path)
        return True

    def _open_path(self, path) -> None:
        """Open the ``.ogr`` at ``path`` into this window and say what its
        reading found: the step after the file dialog of Open (v0.1.509,
        split from ``act_open`` so it runs without one). Raises what
        ``Project.load`` raises; ``act_open`` says it."""
        self._attach_project(Project.load(Path(path)))
        self.terminal_dock.attach_context(self.project, self.canvas, self)
        self.command_stack.clear()
        self.setWindowTitle(f"OGR Slip2D v{self.VERSION} — {Path(path).name}")
        self.ogr_status.showMessage(tr('Loaded {0}').format(path), 3000)
        # v0.1.298 (D298) — a file saved before D287 can carry a region
        # whose material was deleted: said on opening, not modal.
        # v0.1.509 (D445) -- and what the reading itself noted
        # (``Project.read_notes``, OGR Core 0.2.14): ids the file repeats,
        # and the polyline ids it renewed. Never a refusal: an old file has
        # to open.
        # v0.1.622 (D526) -- first, a boundary that meets itself: no door
        # lets one in, but an older file can have it
        contacts = self._self_contact_notes()
        said = [t for t in (*contacts, self._read_notes_text(),
                            self._orphan_region_text().replace("\n", "  "))
                if t]
        if said:
            self.statusBar().showMessage("  ".join(said), 20000)
        # v0.1.511 (D449) -- and the contacts its regions weld or extend
        # (v0.1.611, D520), unless the reading already took the bar (they are
        # said at the next edit)
        self._welds_said = tuple(contacts)
        if not said:
            self._say_welded_contacts()

    def _read_notes_text(self) -> str:
        """The notes the reading of the open file left
        (``Project.read_notes``), in the reader's language, one after the
        other; empty when there is none (v0.1.509, D445)."""
        from .core_messages import note_text
        return "  ".join(note_text(n, project=self.project)
                         for n in getattr(self.project, "read_notes", []))

    def act_save(self) -> None:
        if self.project.file_path is None:
            self.act_save_as()
            return
        try:
            self.project.save()
            self.ogr_status.showMessage(tr('Saved {0}').format(self.project.file_path.name), 2000)
        except Exception as e:  # noqa: BLE001
            # v0.1.434 (D412) -- the system's text inside a translated frame,
            # as Open says it: it was shown alone
            from .core_messages import error_text
            QMessageBox.critical(self, tr("Error"), tr(
                "Could not save project:\n{0}").format(error_text(e)))

    def act_save_as(self) -> None:
        path, _ = get_save_file_name(
            self, tr("Save As..."),
            tr("OGR Project (*.ogr);;All Files (*)"),
        )
        if not path:
            return
        if not path.endswith(".ogr"):
            path += ".ogr"
        try:
            self.project.save(Path(path))
            self.setWindowTitle(f"OGR Slip2D v{self.VERSION} — {Path(path).name}")
            self.ogr_status.showMessage(tr('Saved {0}').format(path), 2000)
        except Exception as e:  # noqa: BLE001
            from .core_messages import error_text
            QMessageBox.critical(self, tr("Error"), tr(
                "Could not save project:\n{0}").format(error_text(e)))

    @undo_step("Import DXF")
    def act_import_dxf(self) -> None:
        """v0.1.46 — import geometry from a DXF drawing (Phase D2)."""

        from ogr_core.dxf import apply_to_project

        from .dialogs.dxf_import_dialog import DxfImportDialog

        path, _flt = get_open_file_name(
            self, tr("Import DXF..."),
            tr("DXF drawings (*.dxf);;All files (*)"))
        if not path:
            return
        dlg = DxfImportDialog(path, self)
        if not dlg.exec():
            return
        pv = dlg.result_preview
        if pv is None or not pv.ok:
            # v0.1.433 (D411) -- the preview's error as the dialog says it,
            # in the reader's language: the core's English came out here
            from .core_messages import preview_error_text
            self._info((preview_error_text(pv) if pv is not None else "")
                       or tr("The drawing could not be read."))
            return
        self._apply_dxf_import(pv, dlg.options)

    def _apply_dxf_import(self, pv, options) -> bool:
        """Write the DXF preview ``pv`` into the model with ``options``, or
        say why not; whether it was written.

        v0.1.508 (D444) -- first the core's rule (``import_refusal``, OGR
        Core 0.2.14), which the agent asks too: an import that leaves two
        External boundaries, or two water tables, tension cracks or drawdown
        lines, is refused WHOLE (the owner's decision) and nothing is
        written. Until now the window wrote it: without Replace, a second
        External that the region builder never reads."""
        from ogr_core.dxf import apply_to_project
        from ogr_core.project.rules import import_refusal
        refusal = import_refusal(self.project, pv, options)
        if refusal is not None:
            self.statusBar().showMessage(
                self._import_refusal_text(refusal), 20000)
            return False
        created = apply_to_project(self.project, pv, options)
        self.canvas.set_project(self.project)
        self.canvas.refresh_scene()
        self.canvas.zoom_all() if hasattr(self.canvas, "zoom_all") else None

        counts = self._dxf_counts(created)
        msg = tr("Imported %s") % (counts or tr("nothing"))
        if pv.report is not None:
            msg += "   |   " + tr("%d region(s)") % pv.regions
            if pv.external_area > 0 and not pv.area_matches:
                msg += "   |   " + tr(
                    "WARNING: region areas do not match the external "
                    "boundary; some region did not close.")
            if pv.report.problems:
                msg += "   |   " + tr("%d problem(s) reported") % len(
                    pv.report.problems)
        # v0.1.622 (D526) -- and what is wrong with the boundaries it
        # brought, here: said a moment later, it would take the bar from the
        # count above
        for note in self._new_geometry_notes():
            msg += "   |   " + note
        self.statusBar().showMessage(msg, 20000)

        # v0.1.47 (Phase D3) — open the problem report when anything was
        # left unresolved. Listing a count in the status bar is not
        # actionable: a gap of a few millimetres in a hundred-metre model
        # cannot be found by panning, so the panel locates each one.
        needs_panel = bool(
            (pv.report is not None and pv.report.problems)
            or (pv.external_area > 0 and not pv.area_matches))
        if needs_panel:
            self._show_dxf_problems(pv)
        return True

    @staticmethod
    def _import_refusal_text(refusal) -> str:
        """Why the DXF import is refused, in the reader's language, with the
        window's advice: the core's names the agent's arguments
        (``replace_model``, ``layer_kinds``), the window its own controls
        (v0.1.508, D444)."""
        from ogr_core.project.rules import IMPORT_TWO
        from .labels import boundary_type_label
        btype = next((k for k, v in IMPORT_TWO.items()
                      if v == refusal.message), None)
        if btype is None:
            from .core_messages import note_text
            return note_text(refusal.message)
        return " ".join([
            tr(refusal.message),
            tr("Nothing was imported. Tick «Replace existing boundaries of "
               "the imported types», or map only one layer to {0}.").format(
                   boundary_type_label(btype))])

    def _show_dxf_problems(self, pv) -> None:
        """Open (or refresh) the non-modal DXF problem report."""
        from .dialogs.dxf_problems_panel import DxfProblemsPanel

        panel = getattr(self, "_dxf_problems_panel", None)
        if panel is not None and panel.isVisible():
            panel.populate(pv)
            panel.raise_()
            return
        panel = DxfProblemsPanel(pv, self.canvas, self)
        panel.show()
        self._dxf_problems_panel = panel

    def act_export_dxf(self) -> None:
        """v0.1.48 — write the model to a DXF drawing."""

        from ogr_core.dxf import export_dxf

        from .dialogs.dxf_export_dialog import DxfExportDialog

        results = getattr(self, "last_search_results", None)
        dlg = DxfExportDialog(self.project, bool(results), self)
        if not dlg.exec():
            return
        path, _flt = get_save_file_name(
            self, tr("Export DXF..."),
            tr("DXF drawings (*.dxf);;All files (*)"))
        if not path:
            return
        if not path.lower().endswith(".dxf"):
            path += ".dxf"
        from ogr_slip2d.interpretation import critical_drawings
        rep = export_dxf(self.project, path, dlg.options,
                         critical_drawings(results or {}))
        # v0.1.354 (D335) -- what the export says, through its codes
        from .core_messages import note_text
        if not rep.ok:
            self._info(note_text(rep.error) if rep.error
                       else tr("The drawing could not be written."))
            return
        msg = tr("Exported to %s   |   %s") % (path, note_text(rep.summary()))
        if rep.skipped:
            msg += "   |   " + tr("skipped: %s") % ", ".join(
                note_text(s) for s in sorted(set(rep.skipped)))
        self.statusBar().showMessage(msg, 20000)

    def act_generate_report(self) -> None:
        """Generate a PDF analysis report from the last
        Compute run (all enabled methods)."""
        results = getattr(self, "last_search_results", None)
        if not results:
            QMessageBox.warning(
                self, tr("Generate Report"),
                tr("No analysis results available. Run Compute first."))
            return
        # v0.1.339 (D336) — the figures of the report, asked before the file
        from .dialogs.report_dialog import ReportDialog
        views = self.report_views
        factor_report = getattr(self, "last_factor_report", None)
        dlg = ReportDialog(self.project, results, self, views=views,
                           surfaces=self.report_surfaces,
                           factor_report=factor_report,
                           current_model=self._results_are_current())
        if not dlg.exec():
            return
        options = dlg.options
        self.report_surfaces = dlg.kept_surfaces()
        surfaces = dlg.chosen_surfaces()
        # v0.1.624 (spec 012, RF-6) -- the views of Interpret, those ticked
        if views:
            self.report_views, views = dlg.kept_views(), dlg.chosen_views()
        # v0.1.370 (D344) -- the proposed name and the filters in the
        # interface's language ("Demo slope_report.pdf" in Spanish).
        # v0.1.433 (D411) -- and a default project name translated
        from .labels import project_label
        # v0.1.418 (D355) -- inside the dialogs' folder: a bare name was
        # resolved against the program's working folder
        path, _ = get_save_file_name(
            self, tr("Generate Report"), tr("PDF Files (*.pdf)"),
            tr("{0}_report.pdf").format(project_label(self.project)
                                        or tr("analysis")))
        if not path:
            return
        if not path.lower().endswith(".pdf"):
            path += ".pdf"
        # v0.1.355 (D335) -- the report in the interface's language: its
        # fixed texts and its coded messages through ``note_text``, the
        # methods by their names; the API writes it in English
        from .core_messages import error_text, note_text
        from .labels import (design_standard_label, load_name_label,
                             method_name)
        try:
            from ogr_core.report import generate_report
            figures = None
            if options["figures"]:
                from ogr_api.report_figures import method_figures
                figures = method_figures(
                    self.project, results, framing=options["framing"],
                    annotations=options["annotations"],
                    factored=bool(getattr(factor_report, "applied", False)),
                    translate=note_text)
            summary = self.project.settings.summary
            generate_report(
                self.project, results, path,
                author=summary.author or None,
                company=summary.company or None,
                title=summary.title or None,
                factor_report=factor_report, figures=figures,
                translate=note_text, method_name=method_name,
                extra_figures=[(v.caption, v.png) for v in views] or None,
                surfaces=surfaces or None,
                # v0.1.434 (D412) -- the standard by its name
                standard_name=design_standard_label,
                # v0.1.436 (D415) -- an unnamed load by the run's magnitude
                load_name=load_name_label)
        except ImportError:
            QMessageBox.critical(
                self, tr("Generate Report"),
                tr("The 'reportlab' package is required for PDF reports.\n"
                   "Install it with:  pip install reportlab"))
            return
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(
                self, tr("Generate Report"),
                tr('Failed to generate report:\n{0}').format(
                    error_text(exc)))
            return
        self.ogr_status.showMessage(tr('Report saved to {0}').format(path), 6000)
        QMessageBox.information(
            self, tr("Generate Report"),
            tr('Report generated successfully:\n{0}').format(path))

    def act_print(self) -> None:
        """The page of Print Preview, on the printer one chooses (v0.1.637,
        D561: it said that printing was planned)."""
        from PySide6.QtPrintSupport import QPrintDialog

        from .printing import no_printer_text
        why = no_printer_text()
        if why:
            self.ogr_status.showMessage(why, 15000)
            return
        printer = self._printer_of_this_window()
        if QPrintDialog(printer, self).exec():
            self._print_on(printer)

    def _print_on(self, printer) -> None:
        """Print, and say where it went; a failure has been said already."""
        from .printing import printed_text
        if self._render_to_printer(printer):
            self.ogr_status.showMessage(printed_text(printer), 10000)

    def act_preferences(self) -> None:
        dlg = PreferencesDialog(self, active_theme=self.active_theme)
        dlg.language_changed.connect(self._apply_language)
        dlg.theme_changed.connect(self._apply_theme)
        dlg.exec()

    # ==================================================================
    # Edit
    # ==================================================================
    def act_undo(self) -> None:
        """Undo the last step, the window's or an agent's: they share the
        stack (``handle.stack = window.command_stack``).

        v0.1.301 (D292) — Ctrl+Z undid an agent's boundary condition after
        the user had deleted a material in a dialog, because no dialog left
        a step. Every edit of the model made by this window goes through
        ``_model_step`` (or a typed command); ``tests/test_window_undo_v1301.py``
        walks the methods and fails on one that does not, and its
        ``EXCEPTIONS`` give the reason for each that stays out. Since
        v0.1.305 they are the two halves of a vertex drag:
        ``_on_vertex_moved`` writes a draft on every mouse move, and
        ``_on_vertex_drag_finished`` rewinds it and records the whole drag
        as one ``ReplaceBoundaryCommand``. Back Analysis writes nothing (the
        owner's decision, as ``back_analysis_run``).
        """
        if self._open_step is not None:
            self.ogr_status.showMessage(
                tr("Finish the edit in progress first."), 4000)
            return
        self._report_history_step(self.command_stack.undo(self.project),
                                  tr("Undone: {0}"))

    def act_redo(self) -> None:
        if self._open_step is not None:
            self.ogr_status.showMessage(
                tr("Finish the edit in progress first."), 4000)
            return
        self._report_history_step(self.command_stack.redo(self.project),
                                  tr("Redone: {0}"))

    @staticmethod
    def _step_name(cmd) -> str:
        """The name of a step as the agent reads it in project_history, with
        its code when it has one (v0.1.434, D412: the core's one rule)."""
        from ogr_core.project.commands import step_description
        return step_description(cmd)

    def _step_label(self, cmd) -> str:
        """A step's name as the user reads it (v0.1.434, D412): through its
        code when it has one (a name built from values), through its key
        otherwise, and against the random variables the step captured, so a
        variable deleted since is still named by its label."""
        from ogr_gui.labels import step_scope
        from .core_messages import note_text
        return note_text(self._step_name(cmd),
                         project=step_scope(self.project, cmd))

    def _report_history_step(self, cmd, template: str) -> None:
        if cmd is None:
            return
        # v0.1.600 (D510) -- the step left the stack, but the core did not
        # find what it had to take away: it was said as «Undone»
        if getattr(cmd, "missing", False):
            template = tr("{0}: what it had to take away was not in the "
                          "model.")
        msg = template.format(self._step_label(cmd))
        # SnapshotCommand._restore_where: what another hand changed after
        # this step is left as it is, and said. v0.1.434 (D412) -- by the
        # parts' names, not the attributes' («materials, settings»)
        kept = getattr(cmd, "kept", None)
        if kept:
            from ogr_gui.labels import project_part_label
            msg += "  " + tr("(kept, changed since: {0})").format(
                ", ".join(project_part_label(a) for a in kept))
        self.ogr_status.showMessage(msg, 5000)
        # v0.1.624 (spec 012, RF-5) -- Interpret has the same Undo and Redo
        for win in self.interpret_windows:
            if win.isActiveWindow():
                win.statusBar().showMessage(msg, 5000)

    def _refresh_undo_actions(self) -> None:
        """v0.1.301 (D292) — Undo and Redo name the step they would undo or
        redo, and are disabled, saying why, when there is none."""
        acts = getattr(self, "_actions", None)
        if not acts or "undo" not in acts:
            return
        stack = self.command_stack
        for act, cmd, empty in (
                (acts["undo"], stack.peek_undo(), tr("Nothing to undo.")),
                (acts["redo"], stack.peek_redo(), tr("Nothing to redo."))):
            if cmd is not None:
                # D288 — a "&" in a name would become a mnemonic.
                # v0.1.434 (D412) -- the name through its code
                name = self._step_label(cmd).replace("&", "&&")
                act.setText(tr("Undo {0}").format(name) if act is acts["undo"]
                            else tr("Redo {0}").format(name))
                act.setEnabled(True)
                act.setStatusTip("")
            else:
                act.setText(tr("Undo") if act is acts["undo"] else tr("Redo"))
                act.setEnabled(False)
                act.setStatusTip(empty)

    def _model_step(self, description: str, fn, attrs=None):
        """Run ``fn()`` as ONE undo step named ``description``.

        v0.1.301 (D292) — the pattern of ``Workspace.mutate``: the edit runs
        inside a ``SnapshotCommand`` and is recorded only if it changed the
        model, so a dialog accepted without changes, or cancelled, leaves no
        empty step. ``fn`` includes the dialog's ``exec()``: the step starts
        BEFORE the dialog opens, which is what lets Cancel put back what a
        dialog wrote while open (D306) — ``fn`` returns ``STEP_CANCELLED``
        for that.

        * ``attrs`` defaults to ``LIGHT_ATTRS``; the finite-element mesh and
          fields (``HEAVY_ATTRS``) only when the edit says it touches them.
        * Re-entrant, like ``mutate``: a step run inside another one (the
          terminal calling a method of the window) is part of the outer
          step; a cancelled inner one still puts back what it wrote.
        * If ``fn`` raises, ``SnapshotCommand`` restores and re-raises.
        * While a step is open an agent's edit answers Busy
          (``WindowHost.busy``): the bridge serves on this thread, inside a
          dialog's ``exec()`` too, and its edit would land in this step.
        """
        from ogr_core.project.commands import LIGHT_ATTRS, SnapshotCommand

        outer = self._open_step is None
        was_dirty = self.project.is_dirty
        cmd = SnapshotCommand(description, lambda _project: fn(),
                              attrs=attrs or LIGHT_ATTRS)
        if outer:
            self._open_step = description
        try:
            cmd.execute(self.project)
        finally:
            if outer:
                self._open_step = None
        if cmd.result is STEP_CANCELLED:
            cmd.rollback(self.project)
            # the model is as it was, so is whether it needs saving
            self.project.is_dirty = was_dirty
            return None
        if outer and cmd.changed:
            self.command_stack.record(cmd)
            self._after_model_step()
        return cmd.result

    def _after_model_step(self) -> None:
        """What a recorded step leaves behind, as ``WindowHost.after_edit``
        does for an agent's: the model needs saving (an edit of the heavy
        attributes notifies nothing), and the canvas, the menus and the
        stale-result check catch up."""
        self.project.is_dirty = True
        self.canvas.refresh_scene()
        self.redraw_interpret_annotations()
        self._on_project_event("model_step")

    def redraw_interpret_annotations(self) -> None:
        """The annotations again on every open Interpret (v0.1.624, spec 012
        RF-5): the layer notifies nothing when it changes, and what was drawn
        in one window was missing in the other until its next redraw."""
        for win in list(getattr(self, "interpret_windows", []) or []):
            try:
                win.canvas.redraw_annotations()
            except RuntimeError:            # closed, its C++ side gone
                pass

    def act_copy_image(self) -> None:
        """The view, as the Picture Format chosen asks for it."""
        pix = self.canvas.grab()
        if self.picture_format != "vector":
            QApplication.clipboard().setPixmap(pix)
            self.ogr_status.showMessage(
                tr("Canvas image copied to clipboard."), 2000)
            return
        # v0.1.638 (D562) — the SVG AND the bitmap: who pastes takes the one
        # it understands. The choice was stored and nothing read it
        from PySide6.QtCore import QMimeData

        from .canvas.figure import view_svg
        data = QMimeData()
        data.setData("image/svg+xml", view_svg(self.canvas))
        data.setImageData(pix.toImage())
        QApplication.clipboard().setMimeData(data)
        self.ogr_status.showMessage(
            tr("Canvas image copied to clipboard as SVG, and as a bitmap "
               "for the programs that do not paste SVG."), 6000)

    # ==================================================================
    # View
    # ==================================================================
    def _toggle_grid(self, checked: bool) -> None:
        self.canvas.set_grid_visible(checked)
        self.ogr_status.grid.setChecked(checked)

    def _toggle_ruler(self, checked: bool) -> None:
        self.canvas.set_ruler_visible(checked)

    def _toggle_grayscale(self, checked: bool) -> None:
        self.canvas.set_grayscale(checked)

    def act_display_options(self) -> None:
        dlg = DisplayOptionsDialog(self.canvas.display_options, self)
        dlg.options_applied.connect(self._on_display_options_applied)
        dlg.exec()

    def _on_display_options_applied(self, opts: DisplayOptions) -> None:
        self.canvas.set_display_options(opts)
        # v0.1.640 (D566) -- the grid, the ruler and the greys are in the
        # View menu too, and GRID on the bar: they say what is drawn
        for shown, on in (
                (self._actions["grid_toggle"], opts.show_grid),
                (self.ogr_status.grid, opts.show_grid),
                (self._actions["ruler_toggle"], opts.show_ruler),
                (self._actions["grayscale"], opts.grayscale)):
            shown.blockSignals(True)
            shown.setChecked(on)
            shown.blockSignals(False)
        note = self.canvas.mesh_numbers_note()
        if note:
            self.ogr_status.showMessage(note, 8000)

    # ==================================================================
    # Surfaces
    # ==================================================================
    @undo_step("Change settings")
    def act_surface_options(self):
        # v0.1.9: Surface Options dialog (lives in grid_dialogs)
        dlg = SurfaceOptionsDialog(self.project, self)
        if not dlg.exec():
            # v0.1.305 (D306) — its Optimize Settings wrote when accepted,
            # and Cancel here left that written: it goes too
            return STEP_CANCELLED
        dlg.apply()
        self.project.is_dirty = True
        self.project._notify("settings_changed")
        # v0.1.433 (D411) -- the method by its name, not its identifier
        from .labels import search_method_label
        self.ogr_status.showMessage(
            tr('Surface search configured: {0}').format(search_method_label(
                self.project.settings.search.search_method)), 3000,
        )
        return None

    def act_add_block_search_object(self, *, mode=None, prompt=None) -> None:
        """Add a Block Search object on the canvas; the Window by default.

        Block Search uses one or more user-drawn search objects to
        generate slip-surface vertices. This enters a draw mode where
        the user clicks the corners of a search window (a closed
        polygon); the resulting boundary is stored as a
        BLOCK_SEARCH_OBJECT of kind Window and used by the Block Search.

        v0.1.232 (D109) — the Line, Point and Polyline actions call this one
        with their own draw mode and prompt, because the four objects share
        its precondition and therefore its guard (and the closure of D103
        reads that guard here, by name). ``mode`` and ``prompt`` are
        keyword-only so that ``QAction.triggered``, which hands its
        ``checked`` flag to a slot that takes a positional argument, has
        nowhere to put it.
        """
        s = self.project.settings.search
        if s.search_method != "block":
            # v0.1.167 (D103) - NOT modal, and with the same words as the
            # tooltip. Two reasons, in this order:
            #
            #  * the box was reachable. The QAction is disabled outside
            #    Block Search, so no mouse ever opened it - but View >
            #    Terminal (Ctrl+`) hands `mainwindow` to the embedded
            #    interpreter (widgets/terminal.py:256), and a direct call
            #    walked straight in. Without a screen a modal never comes
            #    back, which is what AGENTS.md forbids and what v0.1.125
            #    already answered this way for the groundwater
            #    diagnostic (see _compute_groundwater);
            #  * one precondition, one text. The tooltip of the disabled
            #    branch explains THIS same condition and is already
            #    translated; a second sentence for one rule is how a
            #    tooltip ends up contradicting what it describes, which
            #    is the defect D102 repaired one step above. The key is
            #    shared on purpose, and a test fixes that it stays shared.
            # v0.1.232 (D109) - and shared by the four objects now, which is
            # why it no longer names one action: "Add Block Search Object"
            # was the label of the window, and there are four labels.
            self.ogr_status.showMessage(
                tr("Block Search objects are only available with the "
                   "Block Search method. Set Surface Options -> Surface "
                   "Type = Non-Circular, Search Method = Block Search."),
                8000,
            )
            return
        self._set_tool(mode or ToolMode.DRAW_BLOCK_SEARCH)
        self.ogr_status.showMessage(
            prompt or tr("Draw a Block Search window: click the corners, "
                         "right-click or Enter to close."), 5000,
        )

    def act_add_block_search_line(self) -> None:
        """Add a Block Search Line: two clicks (v0.1.232, D109).

        Every trial surface gets ONE vertex at a random place along it and
        does not follow it — which is what a Polyline is for.
        """
        self.act_add_block_search_object(
            mode=ToolMode.DRAW_BLOCK_LINE,
            prompt=tr("Draw a Block Search line: click its two end points."))

    def act_add_block_search_point(self) -> None:
        """Add a Block Search Point: one click (v0.1.232, D109).

        Every trial surface passes through it; no random number is drawn.
        """
        self.act_add_block_search_object(
            mode=ToolMode.DRAW_BLOCK_POINT,
            prompt=tr("Draw a Block Search point: click the point every "
                      "trial surface must pass through."))

    def act_add_block_search_polyline(self) -> None:
        """Add a Block Search Polyline (v0.1.232, D109).

        Every trial surface gets two points on it and follows it between
        them; the options for each point open once it is drawn.
        """
        self.act_add_block_search_object(
            mode=ToolMode.DRAW_BLOCK_POLYLINE,
            prompt=tr("Draw a Block Search polyline: click its vertices from "
                      "one end to the other, right-click or Enter to "
                      "finish."))

    @undo_step("Change settings")
    def act_auto_grid(self) -> None:
        """Reset to Auto Grid (clear user-defined grid bounds)."""
        s = self.project.settings.search
        s.grid_x_min = None
        s.grid_x_max = None
        s.grid_y_min = None
        s.grid_y_max = None
        self.project.is_dirty = True
        self.project._notify("settings_changed")
        self.canvas.refresh()
        self.ogr_status.showMessage(
            tr("Grid set to Auto (computed from model bounding box)"), 3000,
        )

    def act_add_grid(self) -> None:
        """Open the Add Grid dialog as a non-modal floating window.

        v0.1.13 (P9 fix per Samuel's suggestion): the dialog is opened
        non-modal with show() instead of exec(). It stays visible the
        entire time, including during the canvas-pick step. After the
        2 corner clicks, the dialog's spinboxes update via
        ``update_bounds`` and the user clicks OK directly.

        OK / Cancel are wired through ``accepted`` / ``rejected`` Qt
        signals so we can apply the settings asynchronously.
        """
        from .dialogs.grid_dialogs import AddGridDialog

        dlg = getattr(self, "_active_grid_dialog", None)
        if dlg is not None and dlg.isVisible():
            dlg.raise_()
            dlg.activateWindow()
            return

        dlg = AddGridDialog(self.project, self)
        self._active_grid_dialog = dlg
        # Connect signals (only once per dialog instance)
        dlg.pick_started.connect(self._begin_grid_pick)
        dlg.accepted.connect(lambda d=dlg: self._on_grid_dialog_accepted(d))
        dlg.rejected.connect(lambda d=dlg: self._on_grid_dialog_rejected(d))
        # Non-modal floating
        dlg.setModal(False)
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def _on_grid_dialog_accepted(self, dlg) -> None:
        """User pressed OK on the Add Grid dialog: ONE undo step with the
        bounds and the intervals (v0.1.305, D306 — the picked rectangle is
        written here, no longer when picked)."""
        def apply():
            try:
                dlg.apply_to_settings()
            except Exception:  # noqa: BLE001
                pass
            self.project._notify("settings_changed")
        self._model_step("Change settings", apply)
        self.canvas.refresh()
        s = self.project.settings.search
        self.ogr_status.showMessage(
            tr('Grid: {0}×{1} intervals ({2}×{3} centres) in x∈[{4:.1f}, '
               '{5:.1f}], y∈[{6:.1f}, {7:.1f}]').format(
                s.grid_nx, s.grid_ny, s.grid_nx + 1, s.grid_ny + 1,
                s.grid_x_min, s.grid_x_max, s.grid_y_min, s.grid_y_max),
            4000,
        )
        self._active_grid_dialog = None

    def _on_grid_dialog_rejected(self, dlg) -> None:
        self._active_grid_dialog = None
        # v0.1.305 (D306) — a pick still armed would have written the
        # bounds of a dialog already cancelled. v0.1.311 (D308) — leaving
        # the mode disarms it.
        if self.canvas._tool_mode == ToolMode.PICK_GRID_RECT:
            self.canvas.set_tool_mode(ToolMode.SELECT)

    def _begin_grid_pick(self) -> None:
        """Activate canvas pick mode while the dialog stays visible."""
        self.canvas.set_tool_mode(ToolMode.PICK_GRID_RECT)
        self.ogr_status.showMessage(
            tr("Click two opposite corners on the canvas. The dialog will "
               "update with the picked bounds; press OK to apply."),
            12000,
        )

    def _on_grid_picked(
        self, x1: float, y1: float, x2: float, y2: float,
    ) -> None:
        """User clicked two corners — push values to the live dialog."""
        self.canvas.set_tool_mode(ToolMode.SELECT)

        # v0.1.305 (D306) — into the dialog only: it was written into the
        # settings here, before OK, and its Cancel did not put it back. OK
        # writes it (``_on_grid_dialog_accepted``); with no dialog open the
        # pick has nowhere to go.
        dlg = getattr(self, "_active_grid_dialog", None)
        if dlg is not None:
            # Use the new update_bounds method which also brings the
            # dialog to the front.
            try:
                dlg.update_bounds(x1, y1, x2, y2)
            except Exception:  # noqa: BLE001
                pass

    # ==================================================================
    # Analysis
    # ==================================================================
    @undo_step("Change settings")
    def act_project_settings(self):
        """v0.1.305 (D306) — one undo step from opening to closing.

        Apply and Restore Defaults write the settings at once, and Cancel
        afterwards left them written. Cancel now puts back the settings the
        dialog opened with (the owner's decision: Apply included), and
        Apply tells the window, which refreshes what depends on them.
        """
        dlg = ProjectSettingsDialog(self.project.settings, self,
                                    project=self.project)
        dlg.settings_applied.connect(self._on_settings_applied)
        if not dlg.exec():
            return STEP_CANCELLED
        self._on_settings_applied()

    def _on_settings_applied(self) -> None:
        self.project._notify("settings_changed")
        self._update_groundwater_actions()
        self._update_statistics_actions()

    @undo_step("Generate FE mesh", attrs=_WITH_FIELDS)
    def _generate_fem_mesh(self) -> None:
        """v0.1.25 — generate the FE mesh for the seepage analysis."""
        from PySide6.QtWidgets import QInputDialog
        n, ok = QInputDialog.getInt(
            self, tr("Generate FE Mesh"),
            tr("Approximate number of elements:"), 1000, 20, 200000, 100)
        if not ok:
            return
        from ogr_core.fem.generator import generate_mesh_for_project
        try:
            mesh = generate_mesh_for_project(self.project,
                                             target_elements=n)
        except Exception as exc:  # noqa: BLE001
            from .core_messages import error_text
            self._info(tr('Mesh generation failed: {0}').format(
                error_text(exc)))
            return
        if mesh.element_count == 0:
            self._info(tr("No mesh generated. An External boundary with a "
                          "valid closed polygon is required."))
            return
        # v0.1.200 — the rule "a new mesh drops the conditions and the
        # fields of the old one" (v0.1.78 added the transient results to
        # it) lives in ``ogr_core.project.rules.set_fem_mesh``, which an
        # agent's mesh goes through too.
        from ogr_core.project.rules import set_fem_mesh
        dropped = set_fem_mesh(self.project, mesh)
        self._gw_solver = None
        self.project.is_dirty = True
        self.canvas.refresh_scene()
        self._update_groundwater_actions()
        q = mesh.quality_stats()
        # v0.1.293 (D291b) — a template, and the names of what was
        # dropped (English keys from rules.set_fem_mesh) translated here
        msg = tr("FE mesh: {0} elements, {1} nodes, min angle {2:.1f} "
                 "deg").format(q['elements'], q['nodes'], q['min_angle'])
        if dropped:
            # v0.1.200 — say what a new mesh took away: the stage
            # conditions, now among them, are not visible from here.
            msg += "  (" + tr("dropped:") + " " + ", ".join(
                tr(d) for d in dropped) + ")"
        self.statusBar().showMessage(msg, 12000)

    @undo_step("Reset FE mesh", attrs=_WITH_FIELDS)
    def _reset_fem_mesh(self) -> None:
        """v0.1.25 — discard the FE mesh."""
        if getattr(self.project, "fem_mesh", None) is None:
            self.statusBar().showMessage(tr("No FE mesh to reset"), 3000)
            return
        from ogr_core.project.rules import reset_fem_mesh
        reset_fem_mesh(self.project)
        self._gw_solver = None
        self.project.is_dirty = True
        self.canvas.refresh_scene()
        self._update_groundwater_actions()
        self.statusBar().showMessage(tr("FE mesh cleared"), 3000)

    # ==================================================================
    # Groundwater mode (Phase 5)
    # ==================================================================
    # ==================================================================
    # Back analysis of support force
    # ==================================================================
    def _back_analysis(self) -> None:
        """Compute the support force required to reach a target factor of
        safety, and report the surface that needs the most.

        Independent of the main analysis, as the reference specifies: it
        neither uses nor alters the stability results.
        """
        from ogr_slip2d.analysis_runner import (
            AnalysisNotConfigured, run_configured_back_analysis,
        )
        dlg = self._back_analysis_dialog()
        if not dlg.exec():
            return

        values = {"target_fos": dlg.sp_fos.value(),
                  "elevation": dlg.sp_el.value(),
                  "method_id": dlg.cbo_method.currentData()}
        self._back_analysis_last = values

        # v0.1.201 — the analysis door: design factors, the settings
        # checks, the configured search. This searched the raw project.
        # v0.1.365 (D348) — off the window's thread: it is a full search
        from ogr_ui.background import TaskCancelled, run_task
        try:
            res, _report, warnings = run_task(
                self, lambda cb: run_configured_back_analysis(
                    self.project, progress_cb=cb, **values),
                tr("Back Analysis of Support Force"))
        except TaskCancelled:
            # v0.1.366 (D362) — nothing of the run is kept
            self._said_cancelled(tr("Back Analysis of Support Force"))
            return
        except AnalysisNotConfigured as exc:
            # v0.1.363 (D340) -- a refused run has no notes, and the last
            # run's would read as this one's
            self._set_task_notes("back_analysis", [])
            # v0.1.350 (D335) -- through the codes: tr() of a sentence
            # with its values in it found nothing
            from .core_messages import note_text
            self._info("\n".join(note_text(p, project=self.project)
                                 for p in exc.problems))
            return
        self._back_analysis_finished(res, warnings, values)

    def _back_analysis_dialog(self):
        """*Back Analysis of Support Force* as the menu opens it, not yet
        shown: a test reaches the real dialog without ``exec`` (v0.1.544,
        D470, as ``_materials_dialog`` in D287). Its three fields are
        ``sp_fos``, ``sp_el`` and ``cbo_method``."""
        from PySide6.QtWidgets import (
            QDialog, QDialogButtonBox, QFormLayout,
            QComboBox, QVBoxLayout,
        )
        from ogr_slip2d.back_analysis import SUPPORTED_METHODS
        cfg = self.project.settings.back_analysis
        # v0.1.305 (D292) — the settings are not written, as
        # back_analysis_run (the owner's decision): the values go to the run
        # as arguments, and the last ones typed come back next time, for
        # this project, without marking it modified.
        last = getattr(self, "_back_analysis_last", None) or {
            "target_fos": cfg.target_fos, "elevation": cfg.elevation,
            "method_id": cfg.method_id}

        dlg = QDialog(self)
        dlg.setWindowTitle(tr("Back Analysis of Support Force"))
        v = QVBoxLayout(dlg)
        form = QFormLayout()
        sp_fos = NumberBox()
        sp_fos.setDecimals(3)
        sp_fos.setRange(0.001, 100.0)
        sp_fos.setValue(last["target_fos"])
        form.addRow(tr("Target factor of safety:"), sp_fos)
        sp_el = NumberBox()
        sp_el.setDecimals(3)
        sp_el.setRange(-1e6, 1e6)
        sp_el.setValue(last["elevation"])
        # v0.1.441 (D418) — this said the elevation "only affects Bishop".
        # It decides which surfaces are analysed with either method: the
        # force acts where the slope is at this elevation, and a mass it
        # does not touch is left out.
        sp_el.setToolTip(
            tr("Elevation of the horizontal force, on the slope face. A "
               "surface whose sliding mass does not reach the ground at this "
               "elevation is left out. With Bishop it also sets the moment "
               "arm; with Janbu, which uses force equilibrium, the force a "
               "surface needs does not depend on it."))
        form.addRow(tr("Elevation (y):"), sp_el)
        cbo = QComboBox()
        from ogr_gui.labels import method_name
        for mid in SUPPORTED_METHODS:
            cbo.addItem(method_name(mid), mid)
        # v0.1.544 (D470) -- a method this version does not know is shown
        # and kept, so OK takes it to the run, which refuses it with its
        # note. It used to fall to Bishop Simplified: the run then computed
        # with a method nobody chose, and the refusal never showed.
        from ogr_gui.combo_values import select_stored_value
        select_stored_value(cbo, last["method_id"])
        form.addRow(tr("Analysis method:"), cbo)
        v.addLayout(form)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        v.addWidget(bb)
        dlg.sp_fos, dlg.sp_el, dlg.cbo_method = sp_fos, sp_el, cbo
        return dlg

    def _back_analysis_finished(self, res, warnings, values) -> None:
        """What *Back Analysis of Support Force* does with a run that
        finished: keep it, publish its notes and show it."""
        self._back_analysis_result = res
        # v0.1.363 (D340) — the run's warnings, and the two notes of its own
        # (surfaces left out as composite, envelopes that did not settle):
        # the window read ``notes["error"]`` and nothing else
        # v0.1.428 (D396) — and the three the user's surfaces brought: a
        # surface Bishop cannot price, an inadmissible one that needed more,
        # and a governing surface the user drew
        # v0.1.441 (D418) — and the surfaces below the target that the force
        # does not touch, first: they stay below it. (The ones already at
        # the target are a note only when they are why there is no force:
        # ``notes["error"]``, below.)
        # v0.1.516 (D467) — and, with Bishop, the ones below the target
        # whose circle has its centre below the force: they stay below it too
        own = [res.notes[key] for key in ("untouched_skipped",
                                          "above_centre_skipped",
                                          "composite_skipped",
                                          "envelope_not_settled",
                                          "not_circular_skipped",
                                          "inadmissible_governed",
                                          "inadmissible_governs",
                                          "user_governs")
               if res.notes.get(key)]
        # v0.1.616 (D527) — and the result itself, first: the status bar is
        # gone in 15 s and it was kept nowhere else
        said = ([self._back_analysis_text(res, values)]
                if res.critical is not None else [])
        n_notes = self._set_task_notes(
            "back_analysis", [(None, said + list(warnings or []) + own)])
        if res.critical is None:
            # v0.1.352 (D335) -- the reason through its code, and the
            # fallback through tr()
            from .core_messages import note_text
            error = res.notes.get("error")
            # v0.1.428 (D396) -- and the notes that say why, which the panel
            # had and this box did not (Bishop with no circle to price)
            # v0.1.436 (D415) -- against the project, as the notes panel
            why = [note_text(res.notes.get("error")
                             or tr("Back analysis failed."),
                             project=self.notes_scope())]
            why += [note_text(n, project=self.notes_scope())
                    for n in own if n is not error]
            self._info("\n\n".join(why))
            return
        self.statusBar().showMessage(
            self._with_notes_hint(said[0], n_notes), 15000)

    def _back_analysis_text(self, res, values) -> str:
        """The result of a back analysis that found a force, in one line:
        the status bar's and the notes panel's."""
        from ogr_gui.labels import force_per_length, method_name
        c = res.critical
        # v0.1.369 (D343) — the method by its name, and the three forces in
        # the project's units for a force per unit length (they are kN/m,
        # SI, as every force of a 2-D section is): the identifier and a
        # bare number were what the Spanish window showed
        force, unit = force_per_length(self.project)
        return tr(
            'Back analysis ({0}): required force {1:.1f} {7} for FS = '
            '{2:g}  (active {3:.1f} {7}, passive {4:.1f} {7}; surface FoS '
            'without support {5:.4f}, {6} surfaces)').format(
                method_name(values["method_id"]), force(res.required_force),
                values["target_fos"],
                force(c.active_force), force(c.passive_force),
                c.unsupported_fos, res.surfaces_analysed, unit)

    # ==================================================================
    # Drawdown level sweep (v0.1.70)
    # ==================================================================
    def _drawdown_sweep(self) -> None:
        """Search at a range of drawdown levels and report the worst.

        The total drawdown is not always the critical case. The reference
        documents both behaviours — a homogeneous slope is worst emptied
        completely, a zoned dam with a freely draining shell can be worst
        at an intermediate level, because the shell drains to zero pore
        pressure only when the reservoir is gone entirely. On such a dam
        the difference is around 12 % on the unsafe side.
        """
        from PySide6.QtWidgets import (
            QCheckBox, QDialog, QDialogButtonBox, QFormLayout, QSpinBox,
            QVBoxLayout,
        )
        from ogr_core.hydraulic.drawdown_levels import ground_elevation_span
        from ogr_core.statistics import default_levels
        from ogr_slip2d.rapid_drawdown import check_drawdown_settings

        gw = self.project.settings.groundwater
        if not gw.rapid_drawdown:
            QMessageBox.warning(
                self, tr("Drawdown Level Sweep"),
                tr("Enable Rapid Drawdown analysis in Project Settings "
                   "> Groundwater > Advanced first."))
            return
        why = check_drawdown_settings(self.project)
        if why:
            # v0.1.433 (D411) -- a coded note: its Spanish, not its English.
            # Imported here: the function imports note_text further down,
            # which makes the name local to all of it
            from .core_messages import note_text
            QMessageBox.warning(self, tr("Drawdown Level Sweep"),
                                note_text(why))
            return

        dlg = QDialog(self)
        dlg.setWindowTitle(tr("Drawdown Level Sweep"))
        v = QVBoxLayout(dlg)
        form = QFormLayout()
        sp_n = QSpinBox()
        sp_n.setRange(2, 101)
        sp_n.setValue(11)
        sp_n.setToolTip(tr(
            "Reservoir levels between the initial water table and the "
            "lowest ground in the model. Each one is a full search, so "
            "this is the cost of the run."))
        form.addRow(tr("Number of levels:"), sp_n)
        chk_total = QCheckBox(tr("Include total drawdown"))
        chk_total.setChecked(True)
        form.addRow("", chk_total)
        v.addLayout(form)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        v.addWidget(bb)
        if not dlg.exec():
            return

        method_ids = list(
            self.project.settings.methods.enabled_methods) or [
            "bishop_simplified"]
        # v0.1.363 (D340) -- the last sweep's notes go: a refused run brings
        # none of its own, and theirs would read as this one's
        self._set_task_notes("drawdown_sweep", [])
        self.sweep_worker = _DrawdownSweepWorker(
            self.project, method_ids, sp_n.value(), chk_total.isChecked())
        # v0.1.366 (D362) — through the door that can stop it: its Cancel
        # closed the dialog and the sweep went on
        from ogr_slip2d.analysis_runner import AnalysisNotConfigured

        from ogr_ui.background import TaskCancelled, run_task
        try:
            run_task(self, self.sweep_worker.compute,
                     tr("Drawdown Level Sweep"))
        except TaskCancelled:
            self._said_cancelled(tr("Drawdown Level Sweep"))
            return
        except AnalysisNotConfigured as exc:
            # v0.1.350 (D335) -- each refusal in the reader's language
            from .core_messages import note_text
            QMessageBox.critical(self, tr("Error"), "  ".join(
                note_text(p, project=self.project) for p in exc.problems))
            return
        except Exception as e:  # noqa: BLE001 - the worker said it the same way
            # v0.1.434 (D412) -- inside a translated frame, its type kept
            from .core_messages import error_text
            QMessageBox.critical(self, tr("Error"), tr(
                "Unexpected failure: {0}").format(
                    f"{type(e).__name__}: {error_text(e)}"))
            return
        self._on_drawdown_sweep_done(self.sweep_worker.result)

    def _on_drawdown_sweep_done(self, result) -> None:
        """Report the critical level and chart the sweep."""
        self.last_drawdown_sweep = result
        # v0.1.363 (D340) — the sweep's warnings, which its worker received
        # and dropped
        worker = getattr(self, "sweep_worker", None)
        n_notes = self._set_task_notes(
            "drawdown_sweep", [(None, list(getattr(worker, "warnings", None)
                                           or []))])
        if result.notes.get("error"):
            from .core_messages import note_text
            QMessageBox.warning(self, tr("Drawdown Level Sweep"),
                                note_text(result.notes["error"]))
            return
        worst = result.worst()
        if worst is None:
            QMessageBox.warning(
                self, tr("Drawdown Level Sweep"),
                tr("No level produced a valid factor of safety."))
            return
        mid, level, fos = worst
        sweep = result.by_method[mid]
        margin = sweep.unsafe_margin()
        where = (tr("total drawdown") if level is None
                 else "y = {0:.2f}".format(level))
        # v0.1.435 (D413, the owner's decision in its review) -- the factor
        # by its name under a standard, as Interpret's charts
        odf = bool(getattr(getattr(worker, "factor_report", None),
                           "applied", False))
        # v0.1.293 (D291b) — a template
        # v0.1.369 (D343) -- the method by its name, as the rest of the
        # window says it since D315
        msg = (tr("Critical drawdown level ({0}): {1}, ODF = {2:.4f}") if odf
               else tr("Critical drawdown level ({0}): {1}, FS = {2:.4f}")
               ).format(method_name(mid), where, fos)
        if margin is not None and margin > 0.005:
            # v0.1.76 — the lookup stays OUTSIDE the f-string. Splitting an
            # implicitly concatenated literal across lines inside a
            # replacement field is PEP 701, i.e. Python 3.12 and later;
            # on the 3.11 this project supports the literal ends at the
            # line break and the module does not parse at all.
            overstate = tr("the total drawdown alone would overstate it by")
            msg += f"  — {overstate} {100 * margin:.1f} %"
        self.statusBar().showMessage(self._with_notes_hint(msg, n_notes),
                                     20000)

        # Total drawdown has no elevation; it plots at the lowest level
        # swept so the curve stays a curve -- the lowest of every method, so
        # the point is one place for all of them.
        # v0.1.435 (D413, the owner's decision in its review) -- each method
        # against ITS levels: one x was kept, the last method's, so a level
        # one method lost moved every other factor of the other methods to
        # a level it was not computed at (and a count that differed sent the
        # chart to the text fallback)
        lows = [lv for sw in result.by_method.values()
                for lv, _f, _s in sw.valid if lv is not None]
        floor = min(lows) if lows else 0.0
        series = []
        for m_id, sw in result.by_method.items():
            valid = sw.valid
            if not valid:
                continue
            series.append((method_name(m_id),
                           [floor if lv is None else lv for lv, _f, _s in valid],
                           [f for _lv, f, _s in valid]))
        if not series:
            return
        title = (tr("Over-design factor vs drawdown level") if odf
                 else tr("Factor of safety vs drawdown level"))
        try:
            from .dialogs.chart_dialogs import MultiLineDialog
            from ogr_ui.xy_chart import keep_chart
            # v0.1.435 (D413) -- non-modal, as every chart
            keep_chart(self, MultiLineDialog(
                None, series=series,
                xlabel=tr("Drawdown level (y)"),
                title=title,
                parent=self,
            ))
        except Exception:  # noqa: BLE001
            html = f"<b>{title}</b><pre>"
            for m_id, sw in result.by_method.items():
                html += f"<br>{method_name(m_id)}<br>"
                for lv, f, _s in sw.valid:
                    lab = tr("total drawdown") if lv is None else f"{lv:8.2f}"
                    html += f"  {lab}   {f:.4f}<br>"
            html += "</pre>"
            self._info(html)

    # ==================================================================
    # Statistics (Phase P5)
    # ==================================================================
    def _update_statistics_actions(self) -> None:
        """The Statistics options are only meaningful once a
        probabilistic or a sensitivity analysis has been enabled in
        Project Settings, mirroring the reference where the Statistics
        menu appears only then."""
        st = self.project.settings.statistics
        on = bool(st.probabilistic_analysis or st.sensitivity_analysis)
        has_vars = bool(getattr(self.project, "random_variables", []))
        has_res = (getattr(self, "_prob_result", None) is not None
                   or getattr(self, "_sens_result", None) is not None)
        # v0.1.294 (D289b) — and why, while disabled (DisabledReasonFilter
        # puts it on the status bar; these three had no reason at all)
        need_on = tr("Needs a probabilistic or sensitivity analysis: "
                     "enable one in Project Settings > Statistics.")
        need_vars = tr("Needs random variables: Statistics > Random "
                       "Variables.")
        need_res = tr("Needs a statistics result: compute the statistics "
                      "first.")
        for key, enabled, reason in (
                ("stat_vars", on, need_on),
                ("stat_compute", on and has_vars,
                 need_on if not on else need_vars),
                ("stat_show", has_res, need_res)):
            act = self._actions.get(key)
            if act is not None:
                act.setEnabled(bool(enabled))
                act.setStatusTip("" if enabled else reason)
        # v0.1.435 (D413) -- an open Interpret gates its Statistics entries
        # on the results these were computed from: it did once, when its
        # menus were built
        for win in list(getattr(self, "interpret_windows", []) or []):
            try:
                win.refresh_statistics_gates()
            except RuntimeError:            # closed, its C++ side gone
                pass

    @undo_step("Random variables")
    def _edit_random_variables(self) -> None:
        from .dialogs.random_variables_dialog import RandomVariablesDialog
        dlg = RandomVariablesDialog(self.project, self)
        try:
            if dlg.exec():
                n = len(self.project.random_variables)
                self._update_statistics_actions()
                self.statusBar().showMessage(
                    tr('{0} random variable(s) defined').format(n), 5000)
        finally:
            # v0.1.435 (D413) -- freed with its plot windows, as Hydraulic
            # Properties (v0.1.276/277): every opening left one more child
            # of this window alive
            dlg.setParent(None)

    def _compute_statistics(self) -> None:
        """Run the probabilistic and/or sensitivity analysis.

        v0.1.201 — through ``run_configured_statistics``, the analysis
        door, which an agent's run goes through too. This ran the
        deterministic search on the design-factored copy and every sample
        on the raw project, so with a standard on the histogram mixed the
        two; and a refusal of the deterministic run was swallowed and
        reported as "no critical surface".
        """
        from ogr_slip2d.analysis_runner import (AnalysisNotConfigured,
                                                run_configured_statistics)

        from ogr_ui.background import TaskCancelled, run_task
        from ogr_api.snapshot import model_hash
        variables = list(getattr(self.project, "random_variables", None) or [])
        # v0.1.608 (D517) — as the run STARTS, as Compute (D362)
        fingerprint = model_hash(self.project)
        try:
            # v0.1.365 (D348) — off the window's thread, with its progress:
            # the deterministic run and every sample are searches, and
            # fifty samples held the window for about forty seconds
            out = run_task(self, lambda cb: run_configured_statistics(
                self.project, progress_cb=cb), tr("Compute Statistics"))
        except TaskCancelled:
            # v0.1.366 (D362) — the last run's results stay as they were
            self._said_cancelled(tr("Compute Statistics"))
            return
        except AnalysisNotConfigured as exc:
            # v0.1.350 (D335) -- through the codes: tr() of a sentence
            # with its values in it found nothing
            from .core_messages import note_text
            self._info("\n".join(note_text(p, project=self.project)
                                 for p in exc.problems))
            return
        from .core_messages import note_text
        if not out.deterministic:
            # v0.1.353 (D335) -- through the code it carries
            self._info(note_text(out.warnings[-1],
                                 project=self.notes_scope()))
            return

        self._prob_result = None
        self._sens_result = None
        self._statistics_model_hash = fingerprint
        # v0.1.236 (D93) — the report of THIS run, which factored every
        # sample. Until this version ``out.factor_report`` was read by
        # nobody: with a standard on, the window, the notes and the status
        # bar called "FoS" what is an over-design factor.
        from .reported_quantity import sample_label, statistics_factor_lines
        report = out.factor_report
        self.last_statistics_factor_report = report
        # The deterministic run's own warnings are Compute's to show; this
        # channel carries what the statistics say (v0.1.170, D129) -- and,
        # first, what the standard made of every sample (v0.1.236).
        self.last_statistics_notes = []
        self.last_statistics_variables = variables
        self.last_statistics_notes += statistics_factor_lines(report)
        messages = []
        # Nothing is prefixed without a standard: the status bar of such a
        # run reads exactly as it did.
        head = (sample_label(report) + ": "
                if getattr(report, "applied", False) else "")

        res = out.probabilistic
        if res is not None:
            if res.ok:
                self._prob_result = res
                # v0.1.169 (D127) — ``reported`` is the method that has a
                # sample, and ``ok`` is exactly the claim that it exists.
                first = res.reported
                # v0.1.293 (D291b) — a template
                messages.append(head + tr("PF = {0:.2f} %, beta = {1:.3f}").format(
                    first.probability_of_failure * 100,
                    first.reliability_index))
                # v0.1.164 (D91) — a run that sampled only SOME of the
                # declared variables still reports PF, but not as if
                # nothing were missing.
                # v0.1.353 (D335) -- the run's sentences through their
                # codes; the status bar showed them as they came
                warning = res.notes.get("warning")
                if warning:
                    messages.append(note_text(warning, project=self.project))
            else:
                error = res.notes.get("error")
                messages.append(note_text(error, project=self.project) if error
                                else tr("probabilistic run failed"))
            # v0.1.170 (D129) — the panel is fed from ``note_lines`` alone;
            # ``notes`` goes only to the status bar.
            self.last_statistics_notes.extend(
                getattr(res, "note_lines", None) or [])

        res = out.sensitivity
        if res is not None:
            if res.ok:
                self._sens_result = res
                rows = res.ranking()
                if rows:
                    # v0.1.433 (D411) -- the variable as Define Random
                    # Variables names it, not its stored label
                    from .labels import method_name, variable_label
                    name = variable_label(self.project, rows[0][0], rows[0][1])
                    # v0.1.435 (D413) -- the ranking is the run's first
                    # method's: named when the run has more than one
                    if len(res.by_method) > 1:
                        messages.append(tr("most sensitive ({0}): {1}").format(
                            method_name(next(iter(res.by_method))), name))
                    else:
                        messages.append(tr("most sensitive: {0}").format(name))
                warning = res.notes.get("warning")
                if warning:
                    messages.append(note_text(warning, project=self.project))
            else:
                error = res.notes.get("error")
                messages.append(note_text(error, project=self.project) if error
                                else tr("sensitivity run failed"))
            self.last_statistics_notes.extend(
                getattr(res, "note_lines", None) or [])

        self._refresh_notes_panel()

        self._update_statistics_actions()
        if not messages:
            self._info(tr("Enable a probabilistic or sensitivity analysis "
                          "in Project Settings first."))
            return
        self.statusBar().showMessage("   |   ".join(messages), 12000)
        if self._prob_result is not None or self._sens_result is not None:
            self._show_statistics()

    def _show_statistics(self) -> None:
        if (getattr(self, "_prob_result", None) is None
                and getattr(self, "_sens_result", None) is None):
            self._info(tr("Run Compute Statistics first."))
            return
        from .statistics_window import StatisticsWindow
        w = StatisticsWindow(self.project,
                             getattr(self, "_prob_result", None),
                             getattr(self, "_sens_result", None), self,
                             factor_report=getattr(
                                 self, "last_statistics_factor_report", None),
                             fingerprint=self._statistics_model_hash)
        w.show()
        self._stats_window = w
        self._stats_windows = self._open_statistics_windows() + [w]

    def _open_statistics_windows(self) -> list:
        """The statistics windows still on screen (v0.1.608, D517)."""
        import shiboken6
        return [win for win in self._stats_windows
                if shiboken6.isValid(win) and not win.isHidden()]

    # ==================================================================
    # Snap and data tips (phase M1)
    # ==================================================================
    def _build_m1_extras(self) -> None:
        """Keyboard shortcuts and the data-tip hover, on top of the
        existing snap engine.

        The status bar already carried the SNAP / GRID / ORTHO / OSNAP
        words wired to ``canvas.snap_settings``; what was missing was a
        keyboard route. Both routes are made to funnel through the SAME
        status-bar labels, so pressing F9 moves the word and clicking the
        word moves the engine — there is one place holding the state.
        """
        from PySide6.QtGui import QKeySequence, QShortcut

        for key, attr in (("F9", "snap"), ("F8", "ortho"),
                          ("F3", "osnap")):
            sc = QShortcut(QKeySequence(key), self)
            sc.activated.connect(lambda a=attr: self._toggle_snap_flag(a))

        # DATA TIPS was the one indicator the status bar lacked
        self._data_tips_label = self.ogr_status.add_toggle(
            tr("DATA TIPS"), True)
        if self._data_tips_label is not None:
            self._data_tips_label.toggled.connect(
                self._on_data_tips_toggled)

        try:
            self.canvas.scene_hovered.connect(self._on_canvas_hover)
        except Exception:  # noqa: BLE001
            pass

    def _toggle_snap_flag(self, attr: str) -> None:
        """Flip a snap constraint from the keyboard.

        Driven through the status-bar label rather than the engine, so the
        word on screen and the engine can never disagree.
        """
        label = {"snap": self.ogr_status.snap,
                 "ortho": self.ogr_status.ortho,
                 "osnap": self.ogr_status.osnap}.get(attr)
        if label is None:
            return
        label.setChecked(not label.isChecked())
        state = tr("on") if label.isChecked() else tr("off")
        self.statusBar().showMessage(f"{attr.upper()}: {state}", 2000)

    def _on_data_tips_toggled(self, on: bool) -> None:
        from ogr_ui.data_tip_mode import DataTipMode
        self.data_tip_mode = (DataTipMode.MAXIMUM if on
                              else DataTipMode.NONE)

    def _on_canvas_hover(self, x: float, y: float) -> None:
        """The data tip under the cursor.

        Asked for in the opening paragraph of the project brief: hovering
        over a material, a support or a load shows its properties.
        """
        from ogr_gui.data_tips import tip_at
        from ogr_ui.data_tip_mode import DataTipMode
        if self.data_tip_mode == DataTipMode.NONE:
            self.canvas.setToolTip("")
            return
        # A constant number of PIXELS converted to model units, so a tip
        # is equally easy to hit at any zoom.
        scale = abs(self.canvas.transform().m11()) or 1.0
        try:
            text = tip_at(self.project, x, y, self.data_tip_mode,
                          8.0 / scale)
        except Exception:  # noqa: BLE001
            text = ""
        self.canvas.setToolTip(text)

    def _snap_options(self) -> None:
        """Configure the existing snap engine."""
        from ogr_ui.dialogs.snap_dialog import SnapDialog

        dlg = SnapDialog(self.canvas.snap_settings, self.data_tip_mode,
                         self)
        if not dlg.exec():
            return
        self.data_tip_mode = dlg.data_tip_mode
        # Reflect the three constraints back onto the status bar, so the
        # dialog and the words stay in step in both directions.
        for attr, label in (("snap", self.ogr_status.snap),
                            ("ortho", self.ogr_status.ortho),
                            ("osnap", self.ogr_status.osnap)):
            label.setChecked(getattr(self.canvas.snap_settings, attr))
        if self._data_tips_label is not None:
            from ogr_ui.data_tip_mode import DataTipMode
            self._data_tips_label.setChecked(
                self.data_tip_mode != DataTipMode.NONE)


    # ==================================================================
    # Annotation layer and property tables (phase M3)
    # ==================================================================
    def _start_annotation(self, mode: ToolMode) -> None:
        """Begin drawing an annotation: enter its canvas mode.

        v0.1.416 (D354) — the points are clicked, with snapping and a
        preview, as a boundary's; they were typed in a dialog ("Enter 2
        point(s) as x,y  x,y ...") so that a figure could be placed exactly.
        Exactness is kept the way every drawing has it: the status bar's
        X,Y box and the Coordinate Table of the right-click menu. The
        drawing ends in ``_on_annotation_drawn``, which is the undo step.
        """
        self._set_tool(mode)

    # v0.1.624 (spec 012, RF-5) -- Interpret offers the same tools and calls
    # these same methods, so there is one layer and one history. ``window``
    # is who asked: its dialogs and its messages go there.
    @undo_step("Set annotation")
    def _on_annotation_drawn(self, kind, points, *,
                             window=None) -> Optional[object]:
        """Store the annotation the canvas drew; a text asks for its words
        after the click, and Cancel leaves nothing (v0.1.416, D354)."""
        from PySide6.QtWidgets import QInputDialog

        from ogr_core.annotations import Annotation, AnnotationKind

        label = ""
        if kind == AnnotationKind.TEXT:
            label, ok = QInputDialog.getText(window or self, tr("Text"),
                                             tr("Text:"))
            if not ok:
                return STEP_CANCELLED
        ann = self.project.annotations.add(
            Annotation(kind=kind, points=[(float(x), float(y))
                                          for x, y in points], text=label))
        self.project.is_dirty = True
        self.canvas.refresh_scene()
        value = ann.measured_value()
        # v0.1.370 (D344) -- the kind by its name: the enum's value made
        # "Añadido line"
        from .labels import annotation_kind_label
        msg = tr("Added %s") % annotation_kind_label(kind)
        if value is not None:
            msg += tr("   |   measured: %.4f") % value
        (window or self).statusBar().showMessage(msg, 6000)

    @undo_step("Set annotation")
    def _set_annotations_visible(self, visible: bool, *,
                                 window=None) -> None:
        self.project.annotations.set_all_visible(visible)
        self.project.is_dirty = True
        self.canvas.refresh_scene()
        (window or self).statusBar().showMessage(
            tr("%d annotation(s) %s")
            % (len(self.project.annotations),
               tr("shown") if visible else tr("hidden")), 4000)

    @undo_step("Delete annotations")
    def _delete_all_annotations(self, *, window=None) -> None:
        n = len(self.project.annotations)
        if not n:
            self._info(tr("There are no annotations."), window=window)
            return
        from PySide6.QtWidgets import QMessageBox
        # Destructive, so it asks first (and, since v0.1.305, it is an
        # undo step too).
        if QMessageBox.question(
                window or self, tr("Delete All Annotations"),
                tr("Delete all %d annotation(s)? The physical model is "
                   "not affected.") % n) != QMessageBox.Yes:
            return
        self.project.annotations.clear()
        self.project.is_dirty = True
        self.canvas.refresh_scene()
        (window or self).statusBar().showMessage(
            tr("%d annotation(s) deleted") % n, 4000)

    @undo_step("Edit annotations")
    def _manage_annotations(self, *, window=None):
        """v0.1.305 (D306) — the dialog edits the layer as the user clicks;
        it had only OK, and Esc kept every change. Now it has Cancel, and
        Cancel or Esc put the layer back."""
        from .dialogs.annotations_dialog import AnnotationsDialog

        if not len(self.project.annotations):
            self._info(tr("There are no annotations."), window=window)
            return None
        if not AnnotationsDialog(self.project.annotations,
                                 window or self).exec():
            return STEP_CANCELLED
        self.project.is_dirty = True
        self.canvas.refresh_scene()
        return None

    def _convert_tool_to_boundary(self) -> None:
        """The single, explicit bridge from the annotation layer to the
        model.

        Nothing converts itself: a sketch becomes geometry when the
        engineer says so, which is what stops an analysis result from
        changing because someone drew on the drawing.
        """
        from PySide6.QtWidgets import QInputDialog

        from ogr_core.geometry import BoundaryType

        candidates = [a for a in self.project.annotations
                      if a.convertible]
        if not candidates:
            self._info(tr(
                "No annotation can become geometry. Dimensions, text and "
                "axes annotate the model rather than define it; draw a "
                "line, polyline, polygon, rectangle or circle first."))
            return
        from .labels import annotation_kind_label
        labels = [tr("{0}. {1} ({2} pts)").format(
                      i + 1, annotation_kind_label(a.kind), len(a.outline()))
                  for i, a in enumerate(candidates)]
        choice, ok = QInputDialog.getItem(
            self, tr("Convert Tool to Boundary"), tr("Annotation:"),
            labels, 0, False)
        if not ok:
            return
        ann = candidates[labels.index(choice)]

        types = [(BoundaryType.EXTERNAL, tr("External Boundary")),
                 (BoundaryType.MATERIAL, tr("Material Boundary")),
                 (BoundaryType.WATER_TABLE, tr("Water Table")),
                 (BoundaryType.PIEZOMETRIC, tr("Piezometric Line")),
                 (BoundaryType.TENSION_CRACK, tr("Tension Crack"))]
        tlabels = [t[1] for t in types]
        tchoice, ok = QInputDialog.getItem(
            self, tr("Convert Tool to Boundary"), tr("Convert to:"),
            tlabels, 1, False)
        if not ok:
            return
        btype = types[tlabels.index(tchoice)][0]

        self._convert_annotation(ann, btype, tchoice)

    def _convert_annotation(self, ann, btype, label: str) -> bool:
        """Add ``ann`` to the model as a boundary of ``btype`` (``label``,
        its name as the dialog showed it), or say why not; whether it was
        added. The step after the two dialogs of Convert Tool to Boundary.

        v0.1.508 (D444) -- first the rule of its type and of its geometry
        (``boundary_refusal`` with the polyline, OGR Core 0.2.14), as the end
        of a drawing and the agent ask: until now this path added a second
        water table, a second External, an open External or a polyline that
        crosses itself."""
        from ogr_core.annotations import to_boundary_points
        from ogr_core.geometry import Boundary, Polyline, Vertex
        from ogr_core.project.rules import boundary_refusal

        pts = to_boundary_points(ann)
        if not pts:
            self._info(tr("This annotation has no usable geometry."))
            return False
        poly = Polyline(vertices=[Vertex(x, y) for x, y in pts],
                        closed=ann.closed)
        refusal = boundary_refusal(self.project, btype, polyline=poly)
        if refusal is not None:
            self.statusBar().showMessage(
                self._boundary_refusal_text(refusal) + " "
                + tr("The boundary was not added."), 8000)
            return False
        # v0.1.305 (D292) — one undo step, named as boundary_add names it
        # (v0.1.414, D349: by the one rule in ogr_core)
        from ogr_core.project.commands import add_boundary_step_name
        self._model_step(
            add_boundary_step_name(btype),
            lambda: self.project.add_boundary(Boundary(
                btype=btype, polyline=poly)))
        self.canvas.set_project(self.project)
        self.canvas.refresh_scene()
        # The annotation stays: converting copies the shape into the
        # model rather than moving it, so the sketch that documented the
        # intent is not lost.
        self.statusBar().showMessage(
            tr("Converted to %s (%d vertices). The annotation was kept.")
            % (label, len(pts)), 8000)
        return True

    @undo_step("Set annotation")
    def _add_image(self, *, window=None) -> None:

        from ogr_core.annotations import Annotation, AnnotationKind
        path, _f = get_open_file_name(
            window or self, tr("Add Image..."),
            tr("Images (*.png *.jpg *.jpeg *.bmp);;All files (*)"))
        if not path:
            return
        try:
            xmin, ymin, xmax, ymax = self.project.bounding_box()
        except Exception:  # noqa: BLE001
            xmin, ymin, xmax, ymax = 0.0, 0.0, 100.0, 50.0
        self.project.annotations.add(Annotation(
            kind=AnnotationKind.IMAGE,
            points=[(xmin, ymin), (xmax, ymax)], text=path))
        self.project.is_dirty = True
        self.canvas.refresh_scene()
        (window or self).statusBar().showMessage(
            tr("Image placed over the model extent; use Manage "
               "Annotations to reposition it."), 8000)

    def _properties_table(self, what: str) -> None:
        """A read-only table of the model's properties.

        Read-only on purpose: editing happens in the dedicated dialogs,
        where validation lives. A second editing path would be a second
        place for validation to be forgotten.
        """
        from .dialogs.properties_table_dialog import PropertiesTableDialog

        dlg = PropertiesTableDialog(self.project, what, self)
        if dlg.is_empty:
            self._info(dlg.empty_message)
            return
        # v0.1.435 (D413, the owner's decision in its review) -- non-modal,
        # as the Result Table: a table that only shows blocked the model it
        # is read beside
        from ogr_ui.xy_chart import keep_chart
        return keep_chart(self, dlg)


    # ==================================================================
    # Focus objects, optimisation and surface entries (phase M4)
    # ==================================================================
    def _read_points(self, title, count):
        """Ask for ``count`` points as text.

        Typed rather than picked: a focus object placed exactly is more
        useful than one placed approximately, and the canvas picking
        modes belong with the drawing tools.
        """
        from PySide6.QtWidgets import QInputDialog
        text, ok = QInputDialog.getText(
            self, title, tr("Enter %d point(s) as x,y  x,y ...") % count)
        if not ok or not text.strip():
            return None
        pts = []
        for chunk in text.replace(";", " ").split():
            try:
                x, y = (float(v) for v in chunk.split(","))
            except ValueError:
                self._info(tr("Could not read '%s' as x,y") % chunk)
                return None
            pts.append((x, y))
        if len(pts) < count:
            self._info(tr("This needs %d point(s).") % count)
            return None
        return pts

    @undo_step("Set focus object")
    def _add_focus(self, kind) -> None:
        from PySide6.QtWidgets import QInputDialog

        from ogr_slip2d.focus import FocusKind, FocusObject
        need = {FocusKind.WINDOW: 4, FocusKind.LINE: 2,
                FocusKind.POINT: 1, FocusKind.TANGENT: 2}[kind]
        pts = self._read_points(tr("Focus Search"), need)
        if pts is None:
            return
        tol = 0.5
        if kind in (FocusKind.POINT, FocusKind.TANGENT):
            # These two match on a DISTANCE, so without a tolerance they
            # would accept nothing: an exact tangency never occurs in a
            # discretised search.
            tol, ok = ask_number(
                self, tr("Focus Search"), tr("Capture tolerance:"),
                0.5, 0.0001, 1e6, 4)
            if not ok:
                return
        self.project.focus_objects.append(
            FocusObject(kind=kind, points=pts, tolerance=tol))
        self.project.is_dirty = True
        self.canvas.refresh_scene()
        self.statusBar().showMessage(
            tr("%d focus object(s) defined. They narrow the search: a "
               "circle must satisfy every one of them.")
            % len(self.project.focus_objects), 9000)

    def _manage_focus(self) -> None:
        from PySide6.QtWidgets import QInputDialog

        objs = self.project.focus_objects
        if not objs:
            self._info(tr("No focus objects are defined."))
            return
        # v0.1.432 (D399) -- the kind by its label: the stored identifier
        # showed («1: point (…)») in every language; and the singular for a
        # Focus Point, which has one point
        from .labels import focus_kind_label
        items = []
        for i, o in enumerate(objs):
            kind = focus_kind_label(o.kind)
            off = "" if o.enabled else tr("  [disabled]")
            items.append(
                tr("%d: %s (1 point, tolerance %.4g)%s")
                % (i + 1, kind, o.tolerance, off) if len(o.points) == 1 else
                tr("%d: %s (%d points, tolerance %.4g)%s")
                % (i + 1, kind, len(o.points), o.tolerance, off))
        items.append(tr("(delete all)"))
        choice, ok = QInputDialog.getItem(
            self, tr("Manage Focus Objects"),
            tr("Toggle or delete:"), items, 0, False)
        if not ok:
            return
        # v0.1.305 (D292) — one undo step, named by what it does
        if choice == tr("(delete all)"):
            name = "Delete focus objects"

            def edit():
                objs.clear()
        else:
            idx = items.index(choice)
            action, ok = QInputDialog.getItem(
                self, tr("Manage Focus Objects"), tr("Action:"),
                [tr("Enable / disable"), tr("Delete")], 0, False)
            if not ok:
                return
            if action == tr("Delete"):
                name = "Delete focus objects"

                def edit():
                    objs.pop(idx)
            else:
                name = "Set focus object"

                def edit():
                    objs[idx].enabled = not objs[idx].enabled
        self._model_step(name, edit)
        self.project.is_dirty = True
        self.canvas.refresh_scene()
        self.statusBar().showMessage(
            tr("%d focus object(s) defined.") % len(objs), 5000)

    def _edit_user_polyline_sarma(self) -> None:
        """The angle, c and φ of Sarma's method per vertex of a user's
        non-circular surface, in a table (v0.1.465, D357), as ONE undo step.

        With several surfaces, which one is chosen first, named as the
        manager names them. The vertex's own context menu opens the table
        of its surface (v0.1.469, ``_edit_sarma_data_of``).
        """
        from PySide6.QtWidgets import QInputDialog
        polylines = self.project.user_polylines
        if not polylines:
            self._info(tr("No user-defined non-circular surfaces are "
                          "defined."))
            return
        index = 0
        if len(polylines) > 1:
            items = []
            for i, p in enumerate(polylines):
                (x0, y0), (x1, y1) = p.ends()
                items.append(
                    tr("%d: %d vertices, from (%.3f, %.3f) to (%.3f, %.3f)")
                    % (i + 1, p.vertex_count(), x0, y0, x1, y1))
            choice, ok = QInputDialog.getItem(
                self, tr("Sarma Data per Vertex"), tr("Surface:"), items, 0,
                False)
            if not ok:
                return
            index = items.index(choice)
        self._edit_sarma_data_of(polylines[index])

    def _edit_sarma_data_of(self, target) -> None:
        """The table of Sarma's data of the surface ``target``, as ONE undo
        step (v0.1.465; factored out in v0.1.469 for the vertex's context
        menu, which knows its surface)."""
        from ogr_gui.dialogs.sarma_vertex_dialog import SarmaVertexDialog

        def step():
            dlg = SarmaVertexDialog(target, self.project.settings.units, self)
            if dlg.exec() != dlg.DialogCode.Accepted:
                return STEP_CANCELLED
            target.vertex_data = dlg.result_data() or {}
            self.project.is_dirty = True
            self.canvas.refresh_scene()
            return None

        self._model_step("Edit Sarma data per vertex", step)

    # ------------------------------------------------------------------
    # v0.1.469 (D357) -- the face angles of Sarma's method, by the mouse
    # ------------------------------------------------------------------
    def _set_sarma_angles(self) -> None:
        """Surfaces -> Set Sarma Face Angles: the canvas mode (a vertex,
        then the direction of its face, or Enter to type it)."""
        self._set_tool(ToolMode.SET_SARMA_ANGLE)

    def _remove_sarma_angles(self) -> None:
        """Surfaces -> Remove Sarma Face Angles: the canvas mode."""
        self._set_tool(ToolMode.REMOVE_SARMA_ANGLE)

    def _user_polyline(self, pid):
        return next((up for up in self.project.user_polylines
                     if up.id == pid), None)

    def _write_sarma_angle(self, pid, x, y, angle) -> bool:
        """The face angle ``angle`` [degrees] at the vertex ``(x, y)`` of
        the surface ``pid``, or none with None, as ONE undo step («Set» or
        «Remove Sarma face angle»); its c and φ stay (``with_vertex_angle``). A refusal
        of the rule is said on the status bar, in the user's language, and
        leaves no step. True when written."""
        from ogr_core.geometry.user_polyline import (checked_points,
                                                     with_vertex_angle)
        from .canvas.canvas_view import user_surface_refusal_text
        # the gate of the Surfaces menu's actions: a tool left on after the
        # run turned circular, or the last surface deleted, wrote on (the
        # review of v0.1.469); the reason is the action's own
        act = self._actions.get("surf_polyline_sarma_set")
        if act is not None and not act.isEnabled():
            self.ogr_status.showMessage(act.statusTip(), 6000)
            return False
        target = self._user_polyline(pid)
        if target is None:
            self.ogr_status.showMessage(tr(
                "That surface is no longer in the model."), 5000)
            return False
        try:
            new = with_vertex_angle(checked_points(target.points),
                                    target.vertex_data, (x, y), angle)
        except ValueError as exc:
            self.ogr_status.showMessage(user_surface_refusal_text(exc), 8000)
            return False

        def step():
            target.vertex_data = new
            self.project.is_dirty = True
            self.canvas.refresh_scene()
            return None

        # its name a choice of literals, which the census of the step names
        # reads and translates (test_edit_messages_v1434)
        self._model_step("Remove Sarma face angle" if angle is None
                         else "Set Sarma face angle", step)
        return True

    def _on_sarma_angle_picked(self, pid, x, y, theta) -> None:
        """The second click of Set Sarma Face Angles: θ in (0°, 180°), to a
        tenth of a degree, as the canvas showed it."""
        if self._write_sarma_angle(pid, x, y, theta):
            self.ogr_status.showMessage(tr(
                "Face angle {0:.1f}° set at ({1:.3f}, {2:.3f}) of "
                "non-circular surface {3}.").format(
                    theta, x, y, self.canvas.surface_number(pid)), 5000)

    def _on_sarma_angle_typed(self, pid, x, y) -> None:
        """Enter in Set Sarma Face Angles, or Type Face Angle… of the
        vertex's menu: an angle from 0 to 360°, stored as the face that
        rises, θ mod 180 (the owner's decision: 300° is stored as 120°)."""
        from PySide6.QtWidgets import QInputDialog
        from ogr_slip2d.sarma.wedges import vertex_face
        current = self.canvas.vertex_face_angle(pid, x, y)
        # the stored angle as the face that rises: the table and the API take
        # any value (-60 is the face of 120), and the box of 0 to 360 showed
        # -60 as 0, which OK then refused (the review of v0.1.469)
        value, ok = ask_number(
            self, tr("Set Sarma Face Angle"),
            tr("Face angle at ({0:.3f}, {1:.3f}), degrees counter-clockwise "
               "from +x (0 to 360):").format(x, y),
            90.0 if current is None else float(current) % 180.0,
            0.0, 360.0, 4)
        if not ok:
            return
        # to the box's four decimals: 300.1 % 180 is 120.10000000000002
        stored = round(float(value) % 180.0, 4)
        if not self._write_sarma_angle(pid, x, y, stored):
            return
        number = self.canvas.surface_number(pid)
        if vertex_face(self.project, x, y, stored)[1] is None:
            # what the live ray says before a click, said after a typing
            self.ogr_status.showMessage(tr(
                "Face angle {0:.10g}° stored at ({1:.3f}, {2:.3f}): the face "
                "does not leave the ground there, and the method would "
                "refuse the surface.").format(stored, x, y), 8000)
        elif stored != value:
            self.ogr_status.showMessage(tr(
                "{0:.10g}° is the same face as {1:.10g}°, which is "
                "stored.").format(value, stored), 6000)
        else:
            self.ogr_status.showMessage(tr(
                "Face angle {0:.10g}° set at ({1:.3f}, {2:.3f}) of "
                "non-circular surface {3}.").format(stored, x, y, number),
                5000)

    def _on_sarma_angle_removed(self, pid, x, y) -> None:
        """Remove Sarma Face Angles, or Remove Face Angle of the vertex's
        menu: the angle goes, its c and φ stay."""
        if self._write_sarma_angle(pid, x, y, None):
            self.ogr_status.showMessage(tr(
                "Face angle removed at ({0:.3f}, {1:.3f}) of non-circular "
                "surface {2}.").format(x, y, self.canvas.surface_number(pid)),
                5000)

    def _on_user_vertex_action_requested(self, action, pid, x, y) -> None:
        """An action of the context menu of a user surface's vertex."""
        if action == "sarma_set":
            self.canvas.begin_sarma_angle(pid, x, y)
        elif action == "sarma_type":
            self._on_sarma_angle_typed(pid, x, y)
        elif action == "sarma_remove":
            self._on_sarma_angle_removed(pid, x, y)
        elif action == "sarma_table":
            target = self._user_polyline(pid)
            if target is not None:
                self._edit_sarma_data_of(target)

    @undo_step("Delete user surfaces")
    def _manage_user_polylines(self) -> None:
        """List and delete the non-circular slip surfaces drawn by hand.

        v0.1.427 (D357) — the circles' manager below, for the polylines:
        deleting is the only edit offered, for the reason given there, and
        each is named by its ends and its number of vertices, which is what
        tells two of them apart on the canvas.
        """
        from PySide6.QtWidgets import QInputDialog

        polylines = self.project.user_polylines
        if not polylines:
            self._info(tr("No user-defined non-circular surfaces are "
                          "defined."))
            return
        # ``ends`` and ``vertex_count``: a surface a script stored badly is
        # still listed (with NaN ends), so it can be deleted, which is what
        # the run's note about it asks.
        items = []
        for i, p in enumerate(polylines):
            (x0, y0), (x1, y1) = p.ends()
            items.append(
                tr("%d: %d vertices, from (%.3f, %.3f) to (%.3f, %.3f)")
                % (i + 1, p.vertex_count(), x0, y0, x1, y1))
        items.append(tr("(delete all)"))
        choice, ok = QInputDialog.getItem(
            self, tr("Manage Non-Circular Surfaces"), tr("Delete:"), items,
            0, False)
        if not ok:
            return
        if choice == tr("(delete all)"):
            polylines.clear()
        else:
            polylines.pop(items.index(choice))
        self.project.is_dirty = True
        self.canvas.refresh_scene()
        self.statusBar().showMessage(
            tr("%d user-defined non-circular surface(s) defined.")
            % len(polylines), 5000)

    @undo_step("Delete user surfaces")
    def _manage_user_surfaces(self) -> None:
        """List and delete the slip surfaces the user defined by hand.

        v0.1.157 (D58) — deleting is the only edit offered, and that is the
        reference's own choice: its Move and Stretch commands list the
        centre grids and the focus objects, never the individual surfaces.
        A surface placed wrongly is removed and added again.

        Without this the add action would be a one-way door: the surface is
        written to the .ogr and competes for the global minimum, so a
        mis-typed circle could only be undone by editing the file by hand.
        """
        from PySide6.QtWidgets import QInputDialog

        surfaces = self.project.user_surfaces
        if not surfaces:
            self._info(tr("No user-defined surfaces are defined."))
            return
        items = [tr("%d: centre (%.3f, %.3f), radius %.3f")
                 % (i + 1, c.centre_x, c.centre_y, c.radius)
                 for i, c in enumerate(surfaces)]
        items.append(tr("(delete all)"))
        choice, ok = QInputDialog.getItem(
            self, tr("Manage Surfaces"), tr("Delete:"), items, 0, False)
        if not ok:
            return
        if choice == tr("(delete all)"):
            surfaces.clear()
        else:
            surfaces.pop(items.index(choice))
        self.project.is_dirty = True
        self.canvas.refresh_scene()
        self.statusBar().showMessage(
            tr("%d user-defined surface(s) defined.") % len(surfaces), 5000)

    def _optimize_surfaces(self) -> None:
        """Random-walk the critical surface towards a lower factor."""
        from PySide6.QtWidgets import QInputDialog

        import copy

        from ogr_slip2d.analysis_runner import (
            AnalysisNotConfigured, run_configured_optimization)
        results = getattr(self, "last_search_results", None) or {}
        candidates = {mid: sr for mid, sr in results.items()
                      if sr is not None and sr.critical is not None}
        if not candidates:
            self._info(tr(
                "Run an analysis first: optimisation refines an existing "
                "surface, so it needs one to start from."))
            return
        # v0.1.440 (D419, its review; the owner's decision) — not on the
        # result of an earlier model, and said before asking anything. The
        # walk starts from the critical surface of a run, and what it finds
        # joins that run's result: over a model edited since, the surface it
        # starts from and the rest of the population are another model's.
        # And it stamped the whole result with the model of now
        # (``_remember_results_model`` below), every other method's too: the
        # results panel lost its notice, and Interpret took a run made
        # before a nail was added for a run of the model with it.
        if not self._results_model_is_the_runs():
            self._info(tr("Results of an earlier model: compute again."))
            return
        mid = next(iter(candidates))
        if len(candidates) > 1:
            # v0.1.369 (D343) -- the methods by their names; the choice is
            # mapped back to its identifier
            ids = list(candidates)
            names = [method_name(m) for m in ids]
            choice, ok = QInputDialog.getItem(
                self, tr("Optimize Surfaces"), tr("Method:"),
                names, 0, False)
            if not ok:
                return
            mid = ids[names.index(choice)] if choice in names else choice
        # v0.1.634 (D492) — not from an inadmissible one the project
        # publishes: the walk is among the admissible
        from ogr_slip2d.optimize import walk_from
        surface = walk_from(candidates[mid]).surface
        # v0.1.252 (D251) — the engine's one question (``optimisation_
        # refusal``), which tells a weak-layer surface from a circle.
        # v0.1.528 (D260) — a weak-layer surface over a polyline base is
        # walked through that base (``run_configured_optimization`` does
        # it): only one whose base is no polyline is refused.
        from ogr_slip2d.optimize import (OPTIMISE_A_WEAK_LAYER,
                                         optimisation_refusal)
        refusal = optimisation_refusal(surface)
        if refusal == OPTIMISE_A_WEAK_LAYER:
            self._info(tr(
                "Optimisation moves the vertices of a polyline. The critical "
                "surface of this method runs along a weak layer, and the "
                "base it is clipped from is not a polyline either."))
            return
        if refusal is not None:
            self._info(tr(
                "Optimisation applies to NON-CIRCULAR surfaces. The "
                "critical surface of this method is a circle; use a "
                "Block or Path Search first."))
            return

        # v0.1.201 — prefilled from the project's setting (4000 by
        # default), not a hard-coded 400: two doors, one default.
        iters, ok = QInputDialog.getInt(
            self, tr("Optimize Surfaces"), tr("Maximum evaluations:"),
            int(self.project.settings.search.optimize_max_iterations),
            10, 100000)
        if not ok:
            return
        # v0.1.201 — the analysis door, with the project's optimisation
        # settings and seed: this read none of them and had no seed, so
        # two runs of the same model answered differently.
        # v0.1.365 (D348) — off the window's thread; v0.1.366 (D362) with
        # its progress, which can stop it, and the model's fingerprint as
        # the walk starts
        from ogr_api.snapshot import model_hash

        from ogr_ui.background import TaskCancelled, run_task
        fingerprint = model_hash(self.project)
        try:
            best, res, rep, _report, warnings = run_task(
                self, lambda cb: run_configured_optimization(
                    self.project, mid, surface, max_iterations=iters,
                    progress_cb=cb),
                tr("Optimize Surfaces"))
        except TaskCancelled:
            self._said_cancelled(tr("Optimize Surfaces"))
            return
        except AnalysisNotConfigured as exc:
            # v0.1.363 (D340) -- a refused run has no notes
            self._set_task_notes("optimize", [])
            # v0.1.350 (D335) -- through the codes: tr() of a sentence
            # with its values in it found nothing
            from .core_messages import note_text
            self._info("\n".join(note_text(p, project=self.project)
                                 for p in exc.problems))
            return
        # v0.1.363 (D340) — the run's warnings, and the report's note that
        # the snap to the ground failed, neither of which was shown
        n_notes = self._set_task_notes(
            "optimize", [(None, optimisation_task_notes(rep, warnings))])
        # v0.1.349 (D335) -- the report's sentences, in the reader's language
        from .core_messages import note_text
        if "error" in rep.notes:
            self._info(note_text(rep.notes["error"]))
            return
        if not rep.improved:
            self.statusBar().showMessage(self._with_notes_hint(
                no_improvement_text(rep), n_notes), 12000)
            return
        # The optimised surface replaces the critical one in the stored
        # result, so Interpret shows what the optimisation produced
        # rather than the surface it started from.
        # v0.1.152 (D56) — this is the one place in the program that writes
        # over a factor of safety that has already been published, so it is
        # also the one place where the guard in ``LEMResult.__post_init__``
        # cannot run. ``rep.improved`` already implies the optimiser scored
        # this result, which means it passed ``is_valid``; the check is here
        # because "already implies" is exactly the reasoning that let a
        # non-number travel for seventeen versions.
        if not res.is_valid:
            self._info(tr("The optimised surface has no factor of safety; "
                          "the original result is kept."))
            return
        # v0.1.201 — a NEW result, as the search's own optimisation pass
        # stores it (``optimized``, one more evaluation). This overwrote the
        # critical surface, factor and slices in place and left its forces,
        # details and admissibility from the old surface — and every open
        # Interpret window shares that object.
        new = copy.copy(candidates[mid])
        from ogr_slip2d.search import as_published
        res = as_published(res, getattr(new, "includes_inadmissible", False))
        new.evaluations = list(new.evaluations) + [res]
        new.optimized = res
        # v0.1.237 (D87) — a NEW list too: ``copy.copy`` shares the old one.
        new.steered = list(getattr(new, "steered", ()) or ()) + [res]
        new.valid_count = new.valid_count + 1
        self.last_search_results = dict(results)
        self.last_search_results[mid] = new
        if self.last_search_result is candidates[mid]:
            self.last_search_result = new
        self.results_dock.show_result(new, self.last_factor_report)
        self._remember_results_model(fingerprint)
        self.canvas.display_search_result(new)
        self.statusBar().showMessage(self._with_notes_hint(
            tr("Optimised: %s") % note_text(rep.summary()), n_notes), 15000)
        self.save_shown_result(new)

    # v0.1.335 (D142a) — on the canvas, as the reference does it: the
    # centre, then a point on the circle, or Enter to type the radius.
    # ``ToolMode.ADD_SURFACE_CR`` had its cursor and its hint since v0.1.3
    # and nothing entered it; this action typed the centre and the radius
    # into two dialogs, which is what Enter does now in the mode with
    # nothing clicked. The label loses its "...": it no longer opens a
    # dialog (the convention of D102).
    def _add_surface_centre_radius(self) -> None:
        """Enter the centre-and-radius circular-surface mode."""
        self._set_tool(ToolMode.ADD_SURFACE_CR)

    @undo_step("Add user surface")
    def _on_surface_cr_picked(self, cx: float, cy: float,
                              px: float, py: float) -> None:
        """Add the circle of centre (cx, cy) through (px, py)."""
        from ogr_slip2d.surface import SlipCircle
        self._add_user_circle(SlipCircle(
            centre_x=cx, centre_y=cy, radius=math.hypot(px - cx, py - cy)))

    def _circles_refused(self) -> bool:
        """Whether a hand-drawn CIRCLE cannot be added now; if so it has
        left the mode and said why (v0.1.444, D402).

        The Surface Type may have changed while a circle mode was on
        (Surface Options, an agent), and the three ways in added the circle
        all the same: a circle stored under a non-circular type, which
        ``user_surface_add`` refuses and no run analyses. The polylines have
        asked since v0.1.427 (``_on_user_surface_drawn``); this is the one
        check of the circles' three ways in, with the two sentences that
        already existed.
        """
        from ogr_core.project.settings import SurfaceType
        if (self.project.settings.search.surface_type
                == SurfaceType.CIRCULAR.value):
            return False
        self.canvas.set_tool_mode(ToolMode.SELECT)
        self.ogr_status.showMessage(
            tr("Only available with Surface Options -> Surface Type = "
               "Circular.") + " " + tr("The surface was not added."), 8000)
        return True

    @undo_step("Add user surface")
    def _type_surface_centre_radius(self, centre=None) -> None:
        """Enter in the mode: type the radius of a clicked centre, or the
        centre and the radius when none was clicked."""
        from PySide6.QtWidgets import QInputDialog

        from ogr_slip2d.surface import SlipCircle
        # v0.1.444 (D402) -- before asking anything
        if self._circles_refused():
            return
        if centre is None:
            pts = self._read_points(tr("Add Surface"), 1)
            if pts is None:
                return
            centre = pts[0]
        radius, ok = ask_number(
            self, tr("Add Surface"), tr("Radius:"), 20.0, 0.001, 1e6, 4)
        if not ok:
            return
        self._add_user_circle(SlipCircle(centre_x=centre[0],
                                         centre_y=centre[1], radius=radius))

    def _add_user_circle(self, circle) -> None:
        """Add a user circle, leave the mode and say so: what the clicked and
        the typed paths share."""
        # v0.1.444 (D402) -- the check of the clicked way in. The typed one
        # has asked already, before its boxes, and passes here again.
        if self._circles_refused():
            return
        # v0.1.157 (D58) — ``Project`` declares the list now, so the
        # ``hasattr``/``= []`` that used to stand here is gone. It was the
        # whole defect: an attribute invented on the instance, saved by
        # nobody and read by nobody, while the status bar said the circle
        # had been added.
        self.project.user_surfaces.append(circle)
        self.project.is_dirty = True
        # Leave the mode BEFORE redrawing, as the three-point flow does.
        self.canvas.set_tool_mode(ToolMode.SELECT)
        self.canvas.refresh_scene()
        self.statusBar().showMessage(
            tr("Circle added: centre (%.3f, %.3f), radius %.3f")
            % (circle.centre_x, circle.centre_y, circle.radius), 8000)

    # v0.1.427 (D357) — a non-circular slip surface, clicked vertex by vertex
    # with the boundaries' machinery. The canvas delivers what was clicked;
    # whether it is a surface (x advancing) is the model's rule, asked here,
    # and its ends are put on the External Boundary by the engine when it is
    # analysed, as for one given through the operations layer.
    def _add_user_polyline(self) -> None:
        """Enter the non-circular user-surface drawing mode."""
        self._set_tool(ToolMode.DRAW_USER_SURFACE)

    @undo_step("Add user surface")
    def _on_user_surface_drawn(self, polyline) -> None:
        """Keep the drawn polyline as a user surface, or say why not."""
        from ogr_core.project.settings import SurfaceType
        from ogr_slip2d.surface import UserPolylineSurface

        from .canvas.canvas_view import user_surface_refusal_text
        not_added = tr("The surface was not added.")
        # The type may have changed while the mode was on (Surface Options,
        # an agent): the rule ``user_surface_add`` applies, with its words.
        if (self.project.settings.search.surface_type
                == SurfaceType.CIRCULAR.value):
            self.ogr_status.showMessage(
                tr("Only available with Surface Options -> Surface Type = "
                   "Non-Circular.") + " " + not_added, 8000)
            return
        try:
            surface = UserPolylineSurface.from_points(
                [(v.x, v.y) for v in polyline.vertices])
        except ValueError as exc:
            # The canvas asks the same rule before it lets a drawing go; this
            # is for a polyline that reaches the window another way.
            self.ogr_status.showMessage(
                user_surface_refusal_text(exc) + " " + not_added, 8000)
            return
        self.project.user_polylines.append(surface)
        self.project.is_dirty = True
        self.canvas.refresh_scene()
        (x0, y0), (x1, y1) = surface.first, surface.last
        self.statusBar().showMessage(
            tr("Non-circular surface added: %d vertices, from (%.3f, %.3f) "
               "to (%.3f, %.3f)") % (len(surface.points), x0, y0, x1, y1),
            8000)

    # v0.1.168 (D101) — the other way round from the action above: that one
    # types coordinates into a dialog, this one picks them on the canvas.
    # ``ToolMode.ADD_SURFACE_3PT`` had had a cursor and a status text since
    # v0.1.3 and nothing had ever entered it.
    def _add_surface_three_points(self) -> None:
        """Enter the three-point circular-surface drawing mode."""
        # Nothing else: ``set_tool_mode`` already emits the mode's own
        # status text. ``act_add_block_search_object`` has to print its own
        # prompt only because DRAW_BLOCK_SEARCH carries no hint; saying it
        # again here would give the user the same instruction twice.
        self._set_tool(ToolMode.ADD_SURFACE_3PT)

    @undo_step("Add user surface")
    def _on_surface_3pt_picked(self, ax: float, ay: float,
                               bx: float, by: float,
                               cx: float, cy: float) -> None:
        """Add the circle through three canvas-picked points. v0.1.168."""
        from ogr_core.geometry import Vertex
        from ogr_slip2d.surface import SlipCircle
        if self._circles_refused():      # v0.1.444 (D402)
            return
        try:
            circle = SlipCircle.from_three_points(
                Vertex(ax, ay), Vertex(bx, by), Vertex(cx, cy))
        except ValueError:
            # Not unreachable, and that is the point. The canvas refuses a
            # third click closer than _MIN_PERP_PX to the line, but that
            # threshold is RELATIVE to the zoom (pixels / px_per_unit)
            # while the engine's own guard is the ABSOLUTE ``abs(d) <
            # 1e-14``. Zoomed far enough in, the canvas tolerance shrinks
            # below the absolute one and the engine rejects first. Same
            # sentence as the canvas: one precondition, one text.
            self.ogr_status.showMessage(tr(
                "Those three points are too close to a straight line to "
                "define a circle. Click a third point further from the "
                "line through the first two."), 8000)
            return
        self.project.user_surfaces.append(circle)
        self.project.is_dirty = True
        # Leave the mode BEFORE redrawing: refresh_scene() clears the
        # scene, and the tool change is what discards any preview item
        # still pending since v0.1.168.
        self.canvas.set_tool_mode(ToolMode.SELECT)
        self.canvas.refresh_scene()
        self.statusBar().showMessage(
            tr("Circle added: centre (%.3f, %.3f), radius %.3f")
            % (circle.centre_x, circle.centre_y, circle.radius), 8000)

    @undo_step("Change settings")
    def _move_slope_limits(self) -> None:
        """Edit the Slope Limits — one window, or two.

        v0.1.146 — a proper dialog replaces the two chained input boxes
        this used to be. The second window of defect D50 would have made
        them four, with no way to say the second pair is off; and the old
        pair showed automatic limits as ``0.0``, so opening the editor and
        accepting turned "derive them from the ground" into "limit at
        x = 0" without anyone asking for it.
        """
        from ogr_gui.dialogs.slope_limits_dialog import SlopeLimitsDialog
        dlg = SlopeLimitsDialog(self.project, self)
        # v0.1.305 — ``dlg.Accepted`` raised AttributeError with PySide6 6.11
        # (the enum shortcut is on the class, not on an instance): Define
        # Limits failed every time it was accepted, and no test reached it
        if not dlg.exec():
            return
        problem = dlg.validate()
        if problem:
            self._info(problem)
            return
        left, right, left_2, right_2 = dlg.values()
        s = self.project.settings.search
        s.slope_limit_left = left
        s.slope_limit_right = right
        s.slope_limit_left_2 = left_2
        s.slope_limit_right_2 = right_2
        self.project.is_dirty = True
        self.canvas.refresh_scene()
        if left is None:
            self.statusBar().showMessage(
                tr("Slope limits reset to automatic."), 6000)
        elif left_2 is None:
            self.statusBar().showMessage(
                tr("Slope limits: %.3f to %.3f") % (left, right), 6000)
        else:
            self.statusBar().showMessage(
                tr("Slope limits: %.3f to %.3f and %.3f to %.3f")
                % (left, right, left_2, right_2), 6000)

    @undo_step("Change settings")
    def _define_moment_axis(self) -> None:
        """The point non-circular surfaces take moments about.

        Optional: with no axis set, every surface builds its own from its
        entry-exit chord. Setting one applies it to ALL non-circular
        surfaces, which is what the reference does with the same control.
        """
        from PySide6.QtWidgets import QInputDialog
        s = self.project.settings.search
        x, ok = ask_number(
            self, tr("Define Moment Axis"), tr("Axis x:"),
            float(getattr(s, "axis_x", 0.0) or 0.0), -1e9, 1e9, 4)
        if not ok:
            return
        y, ok = ask_number(
            self, tr("Define Moment Axis"), tr("Axis y:"),
            float(getattr(s, "axis_y", 0.0) or 0.0), -1e9, 1e9, 4)
        if not ok:
            return
        # Both or neither: half a point is not a point.
        s.axis_x, s.axis_y = x, y
        self.project.is_dirty = True
        self.canvas.refresh_scene()
        self.statusBar().showMessage(
            tr("Moment axis: (%.3f, %.3f)") % (x, y), 6000)

    @undo_step("Change settings")
    def _reset_moment_axis(self) -> None:
        """Back to automatic: one axis per surface, from its own chord."""
        s = self.project.settings.search
        s.axis_x = None
        s.axis_y = None
        self.project.is_dirty = True
        self.canvas.refresh_scene()
        self.statusBar().showMessage(
            tr("Moment axis: automatic (one per surface)."), 6000)

    @undo_step("Change settings")
    def _reset_slope_limits(self) -> None:
        """Back to automatic, derived from the ground surface.

        v0.1.146 — clears the SECOND set too. Leaving it behind would
        leave a window still narrowing every search from a dialog the user
        had just been told resets them.
        """
        s = self.project.settings.search
        s.slope_limit_left = None
        s.slope_limit_right = None
        s.slope_limit_left_2 = None
        s.slope_limit_right_2 = None
        self.project.is_dirty = True
        self.canvas.refresh_scene()
        self.statusBar().showMessage(
            tr("Slope limits reset to automatic."), 6000)


    # ==================================================================
    # Minor menus (phase M5)
    # ==================================================================


    # ==================================================================
    # Session registry (phase M6)
    # ==================================================================
    #: Every open main window. A class attribute so a new window can find
    #: its siblings without a global registry object.
    _sessions: list = []

    def register_session(self) -> None:
        if self not in MainWindow._sessions:
            MainWindow._sessions.append(self)

    def unregister_session(self) -> None:
        if self in MainWindow._sessions:
            MainWindow._sessions.remove(self)

    def session_label(self) -> str:
        """How this window appears in the Window menu.

        The asterisk marks unsaved changes and the bullet the active
        window — the two things a user needs from such a list, and the
        reason a static menu was useless.
        """
        # v0.1.433 (D411) -- a default name in the interface's language
        from .labels import project_label
        name = project_label(self.project) or tr("Untitled")
        dirty = "*" if getattr(self.project, "is_dirty", False) else ""
        active = "• " if self.isActiveWindow() else "   "
        return f"{active}{name}{dirty}"

    def _rebuild_window_menu(self) -> None:
        """Rebuild on every open, so the list cannot go stale."""
        menu = getattr(self, "_window_menu", None)
        if menu is None:
            return
        menu.clear()
        menu.addAction(tr("New Window"), self._new_window)
        menu.addSeparator()
        if "terminal" in self._actions:
            menu.addAction(self._actions["terminal"])
            menu.addSeparator()
        sessions = [w for w in MainWindow._sessions if w is not None]
        if self not in sessions:
            sessions.append(self)
        for i, win in enumerate(sessions, 1):
            act = menu.addAction(f"{i}. {win.session_label()}")
            act.setCheckable(True)
            act.setChecked(win is self)
            act.triggered.connect(
                lambda _c=False, w=win: self._activate_session(w))
        menu.addSeparator()
        menu.addAction(tr("Close Window"), self.close)

    def closeEvent(self, event) -> None:  # noqa: N802
        """Deregister on close, or the Window menu would list windows
        that no longer exist.

        v0.1.296 (D283) — and FIRST, with unsaved changes, the question New
        asks (the owner's decision): the window closed without a word — by
        its X, by File → Exit and by Ctrl+Q — and the work was lost. Cancel
        keeps it open; Save that does not save (Save As cancelled, an error)
        keeps it open too."""
        if self.project.is_dirty:
            answer = self._ask_unsaved(
                tr("Exit"),
                tr("Current project has unsaved changes. Save first?"))
            if answer == "save":
                self.act_save()
                if self.project.is_dirty:
                    event.ignore()
                    return
            elif answer == "cancel":
                event.ignore()
                return
        # v0.1.400 (D385) — a results file still being written is finished
        self._wait_results_writer()
        self.unregister_session()
        self._stop_agent_bridge()
        super().closeEvent(event)

    # ------------------------------------------------------------------
    # v0.1.203 (spec 008, F4) — the live bridge
    # ------------------------------------------------------------------
    def _toggle_agent_bridge(self, checked: bool) -> None:
        if not checked:
            self._stop_agent_bridge()
            self.statusBar().showMessage(tr("Agent bridge off."), 5000)
            return
        if getattr(self, "_agent_bridge", None) is not None:
            return                      # already on: one bridge per window
        from .agent_bridge import AgentBridge
        try:
            bridge = AgentBridge(self)
            port = bridge.start()
        except Exception as exc:  # noqa: BLE001 - said, not raised
            from .core_messages import error_text
            self._actions["agent_bridge"].setChecked(False)
            self.statusBar().showMessage(
                tr("Agent bridge could not start: %s") % error_text(exc),
                10000)
            return
        self._agent_bridge = bridge
        import os
        self.statusBar().showMessage(
            tr("Agent bridge on (pid %d, port %d): start the agent's "
               "server with 'ogr-slip2d-mcp --attach'.")
            % (os.getpid(), port), 15000)

    def _stop_agent_bridge(self) -> None:
        bridge = getattr(self, "_agent_bridge", None)
        if bridge is not None:
            bridge.stop()
            self._agent_bridge = None
        act = getattr(self, "_actions", {}).get("agent_bridge")
        if act is not None and act.isChecked():
            act.setChecked(False)

    def _new_window(self) -> None:
        """Open a second independent session.

        Independent, not a view of the same model: two windows editing one
        project would let a change in one invalidate results shown in the
        other without any sign of it.
        """
        win = MainWindow()
        win.register_session()
        win.show()
        return win

    def _activate_session(self, window) -> None:
        try:
            window.raise_()
            window.activateWindow()
        except Exception:  # noqa: BLE001
            pass

    def _pic_bitmap(self) -> None:
        """Copy Image will place a bitmap on the clipboard."""
        self.picture_format = "bitmap"
        self._actions["pic_vector"].setChecked(False)
        self._actions["pic_bitmap"].setChecked(True)
        self.statusBar().showMessage(
            tr("Copy Image will use a bitmap."), 4000)

    def _pic_vector(self) -> None:
        """Copy Image will place an SVG on the clipboard, with the bitmap.

        Worth having because a bitmap enlarged in a report goes soft,
        and a section drawing is exactly the kind of figure a reader
        zooms into.
        """
        self.picture_format = "vector"
        self._actions["pic_bitmap"].setChecked(False)
        self._actions["pic_vector"].setChecked(True)
        self.statusBar().showMessage(
            tr("Copy Image will copy an SVG, which stays sharp when "
               "the figure is enlarged."), 6000)

    def _import_properties(self) -> None:
        """Import Properties, and what it said about what it copied.

        v0.1.437 (D414) -- the notes of the core go to Analysis Notes, kept
        with the undo step the import left: they ADD UP over the imports of
        a project, and undoing an import takes its own away (the owner's
        decision in the review of 0.1.437). One import replacing the notes of
        the one before dropped the note of a material still dry, and an
        undone import left notes naming materials no longer there. The step
        itself is :meth:`_import_properties_step`; this half writes nothing
        to the model."""
        before = self.command_stack.peek_undo()
        rep = self._import_properties_step()
        if rep is None:
            return
        after = self.command_stack.peek_undo()
        # an import that changed nothing (none came, at the limit) leaves no
        # step: its notes stay until the project changes
        self._import_entries.append({
            "cmd": after if after is not before else None,
            "notes": list(rep["notes"]), "undone": False})
        self._refresh_import_notes()
        message = tr("Imported %d material(s) and %d support type(s).") % (
            len(rep["materials"]), len(rep["support_types"]))
        # v0.1.439 (D421) -- said only when it happened, and how many: the
        # bar said it always, also while a support type kept the name the
        # model already had. Not «names the model already had»: two sets of
        # one name in the same file are numbered too (the review of 0.1.439)
        numbered = len(rep.get("renamed") or [])
        if numbered:
            message += " " + tr(
                "%d name(s) were numbered so that no two are the same.") % (
                numbered)
        self.statusBar().showMessage(self._with_notes_hint(
            message, len(rep["notes"])), 12000)

    def _refresh_import_notes(self) -> int:
        """The notes of the imports whose step is done, as the Import
        Properties section of Analysis Notes (v0.1.437, D414). Called by the
        stack on every change: an undone import hides its notes, a redone
        one shows them again, and one undone and then discarded by a new
        step forgets them."""
        stack = self.command_stack
        kept, shown = [], []
        for entry in getattr(self, "_import_entries", None) or []:
            # an import that left no step changed nothing: its notes stay
            where = ("undo" if entry["cmd"] is None
                     else stack.holds(entry["cmd"]))
            if where == "redo":
                entry["undone"] = True
                kept.append(entry)
                continue
            if where == "" and entry["undone"]:
                continue
            entry["undone"] = False
            kept.append(entry)
            shown.extend(entry["notes"])
        self._import_entries = kept
        return self._set_task_notes("import_properties", [(None, shown)])

    @undo_step("Import properties")
    def _import_properties_step(self):
        """Bring materials and supports across from another project.

        Names are made unique rather than overwriting: silently replacing
        a material that a region already references would change results
        without the user seeing it happen.
        """
        from PySide6.QtWidgets import QInputDialog

        from ogr_core.project import Project
        path, _f = get_open_file_name(
            self, tr("Import Properties..."),
            tr("OGR projects (*.ogr);;All files (*)"))
        if not path:
            return
        try:
            other = Project.load(path)
        except Exception as exc:  # noqa: BLE001
            from .core_messages import error_text
            self._info(tr("Could not read the project: %s") % error_text(exc))
            return

        what, ok = QInputDialog.getItem(
            self, tr("Import Properties"), tr("Import:"),
            [tr("Materials"), tr("Supports"), tr("Both")], 2, False)
        if not ok:
            return
        # v0.1.196 (spec 008, F2) — moved to
        # ``ogr_core.project.properties_import``, which an agent calls too,
        # and fixed there: fresh material ids, water surfaces of the other
        # project cleared instead of silently dry, the material limit kept.
        from ogr_core.project.properties_import import import_properties
        # v0.1.437 (D414) -- what the core says it changed in what it copied
        # is kept and shown by :meth:`_import_properties` (a material that
        # used the other project's water table arrives dry, which moves the
        # factor of safety; at the limit of materials, why none came)
        renamed = []
        rep = import_properties(
            self.project, other,
            materials=what in (tr("Materials"), tr("Both")),
            support_types=what in (tr("Supports"), tr("Both")),
            renamed=renamed)
        # v0.1.439 (D421) -- the names numbered, for the bar to count
        rep["renamed"] = renamed
        return rep

    def _export_image(self) -> None:
        """The model view as a PNG or, since v0.1.638 (D562), an SVG."""
        from PySide6.QtWidgets import QInputDialog

        from .canvas.figure import figure_image

        path, chosen = get_save_file_name(
            self, tr("Export Image..."),
            tr("PNG (*.png);;SVG (*.svg);;All files (*)"))
        if not path:
            return
        if not path.lower().endswith((".png", ".svg")):
            if "*.svg" in (chosen or ""):
                path += ".svg"
            else:
                path += ".png"
        if path.lower().endswith(".svg"):
            self._export_svg(path)
            return
        width, ok = QInputDialog.getInt(
            self, tr("Export Image"), tr("Width in pixels:"),
            1920, 200, 12000)
        if not ok:
            return
        # v0.1.603 (D512) -- the right way up (``canvas.figure``)
        image = figure_image(self.canvas, width)
        if image is None:
            self._info(tr("There is nothing to export."))
            return
        if not image.save(path):
            self._info(tr("Could not write the image."))
            return
        said = tr("Image exported: %d × %d px to %s") % (
            image.width(), image.height(), path)
        if image.width() < width:
            # v0.1.609 -- a model so tall that the width asked for is beyond
            # what an image can be
            said = tr("Narrower than asked for: the model is too tall. ") + said
        self.statusBar().showMessage(said, 10000)

    def _export_svg(self, path: str) -> None:
        """The figure of Export Image in lines: no width to ask for."""
        from pathlib import Path

        from .canvas.figure import figure_svg
        svg = figure_svg(self.canvas)
        if svg is None:
            self._info(tr("There is nothing to export."))
            return
        try:
            Path(path).write_bytes(svg)
        except OSError:
            self._info(tr("Could not write the image."))
            return
        self.statusBar().showMessage(
            tr("Image exported as SVG to {0}").format(path), 10000)

    def _printer_of_this_window(self):
        """Page Setup, Print Preview and Print share one, kept while the
        window is open."""
        from .printing import new_printer
        if not hasattr(self, "_printer"):
            self._printer = new_printer()
        return self._printer

    def _page_setup(self) -> None:
        from PySide6.QtPrintSupport import QPageSetupDialog
        QPageSetupDialog(self._printer_of_this_window(), self).exec()

    def _print_preview(self) -> None:
        from PySide6.QtPrintSupport import QPrintPreviewDialog
        dlg = QPrintPreviewDialog(self._printer_of_this_window(), self)
        dlg.paintRequested.connect(self._render_to_printer)
        dlg.exec()

    def _render_to_printer(self, printer) -> bool:
        """Draw the model view onto a printer or preview surface, and
        whether it was drawn.

        v0.1.603 (D513) -- it asked the printer for ``DevicePixel``, which
        PySide6 keeps in ``QPrinter.Unit``; Qt calls this from a signal, so
        the exception went nowhere and the page came out blank. One raised
        now is said on the status bar, and written to the error output."""
        import traceback
        try:
            self._paint_page(printer)
            return True
        except Exception as exc:  # noqa: BLE001 - said, never silent
            traceback.print_exc()
            from .core_messages import error_text
            self.ogr_status.showMessage(
                tr("The page could not be drawn: {0}").format(
                    f"{type(exc).__name__}: {error_text(exc)}"), 15000)
            return False

    def _paint_page(self, printer) -> None:
        """The figure of Export Image, centred on the page's width
        (v0.1.624: drawn by ``printing``, with Interpret's)."""
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QPainter
        from PySide6.QtPrintSupport import QPrinter

        from .printing import begin_page, paint_figure
        page = QRectF(printer.pageRect(QPrinter.Unit.DevicePixel))
        painter = QPainter()
        begin_page(painter, printer)
        try:
            paint_figure(painter, printer, self.canvas,
                         QRectF(0.0, 0.0, page.width(), page.height()))
        finally:
            painter.end()

    @undo_step("Set load")
    def _modify_load(self) -> None:
        """Edit an existing load."""
        from PySide6.QtWidgets import QInputDialog

        dist = list(getattr(self.project, "distributed_loads", []))
        line = list(getattr(self.project, "line_loads", []))
        if not dist and not line:
            self._info(tr("There are no loads to modify."))
            return
        labels = []
        for i, ld in enumerate(dist):
            labels.append(tr("Distributed %d: %.3g kPa")
                          % (i + 1, getattr(ld, "magnitude_1", 0.0)
                             or getattr(ld, "magnitude", 0.0) or 0.0))
        for i, ld in enumerate(line):
            labels.append(tr("Line %d: %.3g kN/m")
                          % (i + 1, getattr(ld, "magnitude", 0.0) or 0.0))
        choice, ok = QInputDialog.getItem(
            self, tr("Modify Load"), tr("Load:"), labels, 0, False)
        if not ok:
            return
        idx = labels.index(choice)
        load = dist[idx] if idx < len(dist) else line[idx - len(dist)]
        attr = ("magnitude_1" if hasattr(load, "magnitude_1")
                else "magnitude")
        value, ok = ask_number(
            self, tr("Modify Load"), tr("Magnitude:"),
            float(getattr(load, attr, 0.0) or 0.0), -1e9, 1e9, 4)
        if not ok:
            return
        setattr(load, attr, value)
        if hasattr(load, "magnitude_2") and \
                getattr(load, "magnitude_2", None) is not None:
            second, ok = ask_number(
                self, tr("Modify Load"), tr("Magnitude at the far end:"),
                float(load.magnitude_2), -1e9, 1e9, 4)
            # v0.1.304 (D292) — Cancel cancels the edit: the magnitude
            # written above stayed when the far end was cancelled
            if not ok:
                return STEP_CANCELLED
            load.magnitude_2 = second
        self.project.is_dirty = True
        self.canvas.refresh_scene()
        self.statusBar().showMessage(tr("Load modified."), 5000)

    @undo_step("Set support")
    def _modify_support(self) -> None:
        from PySide6.QtWidgets import QInputDialog

        sups = list(getattr(self.project, "supports", []))
        if not sups:
            self._info(tr("There are no supports to modify."))
            return
        labels = [tr("%d: %s") % (i + 1, self._support_label(s))
                  for i, s in enumerate(sups)]
        choice, ok = QInputDialog.getItem(
            self, tr("Modify Support"), tr("Support:"), labels, 0, False)
        if not ok:
            return
        support = sups[labels.index(choice)]
        types = list(getattr(self.project, "support_types", []))
        if not types:
            self._info(tr("No support types are defined."))
            return
        # v0.1.149 — the user's own names, numbered so two sets of one
        # class are two choices. Until this version the labels were the
        # CLASS names, ``index()`` returned the first of a duplicate,
        # and the choice was written to ``support.support_type`` — an
        # attribute the engine never read. Modify Support could not
        # modify a support (D66).
        from ogr_core.support import resolve_support_type
        tlabels = [tr("%d: %s") % (i + 1, self._type_label(t))
                   for i, t in enumerate(types)]
        current = resolve_support_type(self.project, support)
        start = next((i for i, t in enumerate(types) if t is current), 0)
        tchoice, ok = QInputDialog.getItem(
            self, tr("Modify Support"), tr("Support type:"), tlabels,
            start, False)
        if not ok:
            return
        chosen = types[tlabels.index(tchoice)]
        support.type_ref = chosen.id
        support.type_id = chosen.TYPE_ID
        self.project.is_dirty = True
        self.project._notify("supports_changed")
        self.canvas.refresh_scene()
        self.statusBar().showMessage(tr("Support modified."), 5000)

    @staticmethod
    def _type_label(stype) -> str:
        """The name the user gave a property set, else its class name."""
        from ogr_gui.labels import support_type_label
        return support_type_label(stype) or tr("support")

    def _support_label(self, support) -> str:
        """A placed support's name as the user reads it (Modify Support, Move
        Support): ``labels.support_name``, so a default name is in the
        interface's language. v0.1.433 (D411) -- by the owner's decision on
        the review of 0.1.433: these lists read «1: End Anchored»."""
        from ogr_core.support import resolve_support_type
        from ogr_gui.labels import support_name
        stype = resolve_support_type(self.project, support)
        if stype is None:
            return str(support_name(support) or tr("support"))
        return str(support_name(support, stype) or self._type_label(stype))

    @undo_step("Move support")
    def _move_support(self) -> None:
        """Translate a support without changing its length or angle."""
        from PySide6.QtWidgets import QInputDialog

        sups = list(getattr(self.project, "supports", []))
        if not sups:
            self._info(tr("There are no supports to move."))
            return
        labels = [tr("%d: %s") % (i + 1, self._support_label(s))
                  for i, s in enumerate(sups)]
        choice, ok = QInputDialog.getItem(
            self, tr("Move Support"), tr("Support:"), labels, 0, False)
        if not ok:
            return
        support = sups[labels.index(choice)]
        dx, ok = ask_number(
            self, tr("Move Support"), tr("Displacement in x:"), 0.0,
            -1e9, 1e9, 4)
        if not ok:
            return
        dy, ok = ask_number(
            self, tr("Move Support"), tr("Displacement in y:"), 0.0,
            -1e9, 1e9, 4)
        if not ok:
            return
        # Both ends move by the same vector: a support that changed
        # length or inclination on being moved would silently change the
        # force it contributes.
        # ``Vertex`` is IMMUTABLE, so the ends are replaced rather than
        # mutated in place — an in-place update raised at runtime.
        from ogr_core.geometry import Vertex
        for attr in ("head", "tail"):
            pt = getattr(support, attr, None)
            if pt is not None:
                setattr(support, attr, Vertex(pt.x + dx, pt.y + dy))
        self.project.is_dirty = True
        self.canvas.refresh_scene()
        self.statusBar().showMessage(
            tr("Support moved by (%.3f, %.3f)") % (dx, dy), 5000)

    @undo_step("Ungroup support pattern")
    def _ungroup_pattern(self) -> None:
        """Break a pattern into independent supports.

        The supports themselves already exist individually; ungrouping
        clears the pattern reference so each can be edited or deleted on
        its own without the others following.
        """
        sups = [s for s in getattr(self.project, "supports", [])
                if getattr(s, "pattern_id", None)]
        if not sups:
            self._info(tr(
                "No support belongs to a pattern. Patterns are created "
                "with Add Support Pattern."))
            return
        for s in sups:
            s.pattern_id = None
        self.project.is_dirty = True
        self.canvas.refresh_scene()
        self.statusBar().showMessage(
            tr("%d support(s) ungrouped; each can now be edited on its "
               "own.") % len(sups), 8000)

    def _check_updates(self) -> None:
        """Where to look for a newer version.

        Deliberately does NOT contact a server: a geotechnical tool
        phoning home unannounced is not something to add without asking,
        and an offline machine is a normal place to run this.
        """
        self._info(
            tr("This is OGR Suite %s.") % self.VERSION + "\n\n"
            + tr("Releases are published at opengeorock.org. This "
                 "command does not contact any server: nothing is sent "
                 "from your machine."))

    def _info(self, message: str, title: str = "OGR Slip2D", *,
              window=None) -> None:
        """Modal information message (used by the groundwater actions),
        over ``window`` when another one asked."""
        QMessageBox.information(window or self, tr(title), message)

    def _gw_method_is_fea(self) -> bool:
        """True when Project Settings selects a finite-element
        groundwater method. The reference only exposes the hydraulic
        modelling options in that case, and so do we."""
        m = getattr(self.project.settings.groundwater, "method", "none")
        return str(m) in ("fea_steady", "fea_transient")

    def _update_groundwater_actions(self) -> None:
        """Enforce the reference's hard dependencies:
        hydraulic properties only with an FEA method, and boundary
        conditions / compute only once a mesh exists."""
        fea = self._gw_method_is_fea()
        has_mesh = (getattr(self.project, "fem_mesh", None) is not None
                    and self.project.fem_mesh.element_count > 0)
        has_result = getattr(self.project, "seepage_result", None) is not None
        # v0.1.288 (D289) — and why, while disabled: the status bar says it
        # when the pointer is on the entry (DisabledReasonFilter).
        need_fea = tr("Needs a finite-element groundwater method: choose "
                      "one in Project Settings > Groundwater.")
        need_mesh = tr("Needs the finite-element mesh: Groundwater > Mesh.")
        need_result = tr("Needs a groundwater result: compute the "
                         "groundwater first.")
        for key, enabled, reason in (
            ("gw_hydraulic", fea, need_fea),
            ("gw_transient", fea, need_fea),
            ("gw_bcs", has_mesh, need_mesh),
            ("gw_compute", has_mesh, need_mesh),
            ("gw_interpret", has_result, need_result),
            ("reset_mesh", has_mesh, need_mesh),
        ):
            act = self._actions.get(key)
            if act is not None:
                act.setEnabled(bool(enabled))
                act.setStatusTip("" if enabled else reason)

    @undo_step("Hydraulic properties")
    def _define_hydraulic_properties(self) -> None:
        if not self.project.materials:
            self._info(tr("Define some materials first."))
            return
        from .dialogs.hydraulic_properties_dialog import (
            HydraulicPropertiesDialog,
        )
        dlg = HydraulicPropertiesDialog(self.project, self)
        try:
            if dlg.exec():
                self.statusBar().showMessage(tr("Hydraulic properties updated"),
                                              4000)
        finally:
            # v0.1.276 — freed with its Plot windows: it is a child of this
            # window, and every opening left one more alive (manual test of
            # D191/D271 found two at once). v0.1.277 — by handing it back to
            # Python, which frees it when this returns, and not with
            # deleteLater(): the Linux CI of 0.1.276 passed every test and
            # then crashed at interpreter exit ("shared QObject was deleted
            # directly", segmentation fault), and deferred deletes were the
            # one thing that version added; no event loop is needed now.
            dlg.setParent(None)

    def _seepage_bcs(self):
        """A COPY of the project's boundary conditions, or the documented
        defaults (Unknown on the ground surface, zero nodal flow on the
        sides and bottom) when there are none for this mesh.

        v0.1.200 — a copy, and the defaults are not written: this used to
        return the live object (so the dialog edited the project in place
        and Cancel cancelled nothing) and to store the defaults just by
        being asked. The caller writes back what the user accepted.
        """
        # v0.1.640 (D566) -- the canvas draws the same ones
        from .canvas.mesh_items import seepage_conditions
        return seepage_conditions(self.project)

    @undo_step("Set boundary conditions")
    def _set_boundary_conditions(self) -> None:
        mesh = getattr(self.project, "fem_mesh", None)
        if mesh is None or mesh.element_count == 0:
            self._info(tr("Generate the FE mesh first."))
            return
        from .dialogs.boundary_conditions_dialog import (
            BoundaryConditionsDialog,
        )
        bcs = self._seepage_bcs()                 # a copy: Cancel cancels
        if BoundaryConditionsDialog(mesh, bcs, self).exec():
            self.project.seepage_bcs = bcs
            self.project.is_dirty = True
            self.canvas.refresh_scene()     # they are drawn (D566)
            self.statusBar().showMessage(
                tr('Boundary conditions: {0} nodes, {1} segments').format(
                    len(bcs.nodes), len(bcs.segments)), 5000)

    @undo_step("Transient groundwater")
    def _edit_transient_stages(self) -> None:
        """v0.1.30 — edit the transient stages (Phase 6)."""
        from .dialogs.transient_stages_dialog import TransientStagesDialog
        gw = self.project.settings.groundwater
        if TransientStagesDialog(
                gw, self,
                current_bcs=(self._seepage_bcs()
                             if getattr(self.project, 'fem_mesh', None)
                             else None)).exec():
            self.project.is_dirty = True
            self._update_groundwater_actions()
            n = len(gw.transient_stages)
            self.statusBar().showMessage(
                tr('Transient: {0}, {1} stage(s)').format(
                    tr("on") if gw.transient else tr("off"), n), 5000)

    #: v0.1.365 (D348) — what solving the groundwater writes on the project
    #: (``solve_project_groundwater`` and ``_solve_transient``), all of it.
    _FIELD_ATTRS = ("seepage_result", "transient_results",
                    "transient_initial_result", "_fea_ponding_cache",
                    "_gw_solver")

    def _field_copy(self) -> tuple:
        """A detached copy of the project to solve the groundwater on, and
        what its field attributes held before (v0.1.365, D348)."""
        from ogr_core.project.copies import detached_copy
        work = detached_copy(self.project)
        return work, {a: getattr(work, a, None) for a in self._FIELD_ATTRS}

    def _take_field(self, work: tuple) -> None:
        """Write the field solved on ``work`` back onto the live project.

        All of it or nothing: the solve writes these together, and only a
        solve that ran changes any of them. ``_fea_ponding_cache`` is the
        one that matters most to get right — the solve clears it, and a
        live project that kept its cache would keep the ponding of the
        field it had before.
        """
        copy_, before = work
        if all(getattr(copy_, a, None) is before[a] for a in self._FIELD_ATTRS):
            return
        for a in self._FIELD_ATTRS:
            setattr(self.project, a, getattr(copy_, a, None))

    def _compute_transient(self):
        """Run the staged transient analysis and the per-stage factors.

        v0.1.125 — the whole chain moved to
        ``ogr_slip2d.transient_stability``, which contains no Qt. That is
        the point: a script, the command line and a verification bank can
        now run a drawdown exactly as configured, instead of not being
        able to run one at all. It also fixed what this method got wrong,
        which was to hand each stage its own pore pressures but everyone
        else's reservoir — see ``with_stage_water``. What is left here is
        the window.
        """
        from ogr_slip2d.analysis_runner import AnalysisNotConfigured
        from ogr_slip2d.transient_stability import run_transient_stability

        # v0.1.365 (D348) — off the window's thread, on a copy whose field
        # is taken back here (``_take_field``): each stage's search swaps its
        # water into the project, and a reader of the live model meanwhile
        # (the agent, the stale check) would see another model
        from ogr_ui.background import run_task
        work = self._field_copy()
        try:
            outcome = run_task(self, lambda cb: run_transient_stability(
                work[0], progress_cb=cb), tr("Compute Groundwater"))
        except AnalysisNotConfigured as exc:
            # the field is kept when a stage's search refuses: it was solved
            # and stored before, as it always was
            self._take_field(work)
            # v0.1.125 — ``run_analysis`` refuses a project it cannot
            # honour, and this is a Qt slot: an exception escaping here
            # is not a message, it is a window left half updated with the
            # seepage already solved and stored. Say it and stop.
            # v0.1.350 (D335) -- each refusal in the reader's language
            from .core_messages import note_text
            self._set_task_notes("transient", [])
            self.statusBar().showMessage(
                tr("Cannot compute: %s") % "  ".join(
                    note_text(p, project=self.project) for p in exc.problems), 15000)
            self._gw_solver = getattr(self.project, "_gw_solver", None)
            self._update_groundwater_actions()
            return list(self.project.transient_results or [])
        self._take_field(work)
        # v0.1.363 (D340) — every warning of the run to the panel, a stage's
        # under its stage. Each used to go to the status bar for the moment
        # before the next one replaced it, and the stages' own (what their
        # searches said) were read by nobody.
        parts = [(None, outcome.warnings)]
        if outcome.initial is not None:
            parts.append((tr("0: t = 0 (initial state)"),
                          outcome.initial.warnings))
        for st in outcome.stages:
            caption = tr("Stage {0}: t = {1:g}").format(st.index + 1, st.time)
            if st.label:
                caption += " " + st.label
            parts.append((caption, st.warnings))
        self._set_task_notes("transient", parts)
        notes = [n for _sub, ns in self.last_task_notes.get("transient", [])
                 for n in ns]
        if notes:
            # As Compute says its notes: the first, and how many more there
            # are. Translated at the point of use: the driver has no
            # interface and must not. v0.1.352 (D335): through the code
            # each warning carries.
            from .core_messages import note_line
            # v0.1.436 (D415) -- against the project, as the notes panel
            first = note_line(notes[0], project=self.notes_scope())
            if len(notes) > 1:
                first = tr("%s  [+%d more — Analysis > Analysis Notes]") % (
                    first, len(notes) - 1)
            self.statusBar().showMessage(first, 9000)
        self._gw_solver = getattr(self.project, "_gw_solver", None)
        # v0.1.403 (D388) — the run's own stage results, not the project's:
        # a transient whose initial state failed no longer writes its empty
        # result over the project's stages, and the caller reads that result
        # for the reason. When the run solved, they are the same objects
        # that ``_take_field`` has just put on the project.
        return [st.result for st in outcome.stages]

    # v0.1.303 (D292) — a step with the field, as the API's; and a
    # recorded step marks the project modified, which computing the
    # groundwater never did although the field is saved in the .ogr
    @undo_step("Compute groundwater", attrs=_WITH_FIELDS)
    def _compute_groundwater(self) -> None:
        mesh = getattr(self.project, "fem_mesh", None)
        if mesh is None or mesh.element_count == 0:
            self._info(tr("Generate the FE mesh first."))
            return
        # v0.1.280 (D284): a mesh of another model (an edited geometry, a
        # deleted material) is not computed. NOT modal, like the other
        # refusals of this slot: a test or a script reaches it.
        from ogr_core.project.rules import (mesh_mismatch_reason,
                                            transient_without_stages)
        why = mesh_mismatch_reason(self.project)
        if why:
            self.statusBar().showMessage(
                tr("Cannot compute: %s") % tr(why[0]).format(*why[1]), 15000)
            return
        # v0.1.306 (D294): a transient with no stages is saved as work in
        # progress, and computing it used to solve a steady state in silence
        why = transient_without_stages(self.project)
        if why:
            self.statusBar().showMessage(tr("Cannot compute: %s") % tr(why),
                                         15000)
            return
        from ogr_slip2d.transient_stability import solve_project_groundwater

        # v0.1.295 (D303) — only the materials that elements of the mesh
        # use: every material without hydraulic properties was named,
        # used or not, and a spare one was reported as computed with the
        # default properties when nothing was.
        used = {e.material_id for e in mesh.elements}
        missing = [m.name for m in self.project.materials
                   if m.hydraulic is None and m.id in used]
        transient = bool(self.project.settings.groundwater.transient
                         and self.project.settings.groundwater.transient_stages)
        from ogr_ui.background import TaskCancelled
        if transient:
            try:
                results = self._compute_transient()
            except TaskCancelled:
                # v0.1.366 (D362) — the copy is dropped: the field, the
                # undo history and the notes are those of before
                self._said_cancelled(tr("Compute Groundwater"))
                return
            if not results:
                self._info(tr("Transient analysis produced no results."))
                return
            result = results[-1]
            self._update_groundwater_actions()
            # v0.1.363 (D340) -- the line below replaces the notes' line, so
            # it says where they are
            n_notes = sum(len(ns) for _sub, ns
                          in self.last_task_notes.get("transient", []))
            # v0.1.352 (D341) -- a transient whose initial steady state could
            # not be solved comes back as one result with no field and the
            # solver's reason in its notes: min() of that empty field raised
            # inside this slot, and the reason reached nobody
            if not result.pore_pressure:
                from .core_messages import note_text
                why = (result.notes.get("error")
                       or result.notes.get("warning"))
                self.statusBar().showMessage(self._with_notes_hint(
                    tr("Groundwater analysis: %s") % (
                        note_text(why) if why else tr("did not converge")),
                    n_notes), 15000)
                return
            bad = [i for i, r in enumerate(results) if not r.converged]
            # v0.1.293 (D291b) — templates
            msg = tr("Transient: {0} stage(s) solved; final u from {1:.1f} "
                     "to {2:.1f}").format(len(results),
                                          min(result.pore_pressure),
                                          max(result.pore_pressure))
            if bad:
                msg += tr("  (stages not converged: {0})").format(bad)
            # v0.1.270 (D268) — here and not only in the driver's warnings,
            # which this message replaces on the status bar
            if any(r.notes.get("initial_state_converged") is False
                   for r in results):
                from ogr_slip2d.transient_stability import (
                    INITIAL_STATE_NOT_CONVERGED)

                from .core_messages import note_text
                msg += "  " + note_text(INITIAL_STATE_NOT_CONVERGED)
            self.statusBar().showMessage(self._with_notes_hint(msg, n_notes),
                                         9000)
            return

        # v0.1.125 — one door for the steady solve too, shared with the
        # command line and with any script: what used to be assembled
        # here is now ``solve_project_groundwater``.
        # v0.1.365 (D348) — off the window's thread, on a copy whose field
        # is taken back here, as the API's groundwater_run does
        from ogr_ui.background import run_task
        work = self._field_copy()
        try:
            result = run_task(self, lambda cb: solve_project_groundwater(
                work[0], progress_cb=cb), tr("Compute Groundwater"))
        except TaskCancelled:
            # v0.1.366 (D362) — the copy is dropped
            self._said_cancelled(tr("Compute Groundwater"))
            return
        self._take_field(work)
        # v0.1.363 (D340) -- a steady field replaces the transient one, and
        # with it the notes that described that run (v0.1.366: once it HAS
        # replaced it, so a cancelled solve leaves them)
        self._set_task_notes("transient", [])
        self._gw_solver = getattr(self.project, "_gw_solver", None)
        self._update_groundwater_actions()
        if not result.converged:
            # v0.1.125 — NOT modal. This is a diagnostic about the result
            # that was just computed, not a question and not a
            # precondition the user has to answer, and a modal box in a
            # path an automated run can reach blocks it for ever. The
            # path also became far easier to reach in this version: the
            # seepage face now reports honestly that it never settled
            # instead of freezing its nodes and calling that convergence.
            # v0.1.352 (D335) -- the solver's reason through its code, and
            # the fallback through tr()
            from .core_messages import note_text
            why = result.notes.get("error") or result.notes.get("warning")
            self.statusBar().showMessage(
                tr("Groundwater analysis: %s") % (
                    note_text(why) if why else tr("did not converge")),
                15000)
            return
        note = ""
        if missing:
            # v0.1.293 (D291b) — a template
            note = tr("  (default properties used for: {0})").format(
                ", ".join(missing[:3]))
        self.statusBar().showMessage(
            tr('Groundwater solved in {0} iterations; u from {1:.1f} to '
               '{2:.1f}{3}').format(
                result.iterations, min(result.pore_pressure),
                max(result.pore_pressure), note), 9000)

    def _interpret_groundwater(self) -> None:
        result = getattr(self.project, "seepage_result", None)
        if result is None:
            self._info(tr("Compute the groundwater analysis first."))
            return
        from .interpret_groundwater_window import (
            InterpretGroundwaterWindow,
        )
        # v0.1.200 — a solver built on demand when the one of the last
        # solve is gone (after reopening the project the free surface and
        # the discharge section silently did nothing).
        from ogr_slip2d.transient_stability import groundwater_query_solver
        w = InterpretGroundwaterWindow(
            self.project, result, groundwater_query_solver(self.project),
            self)
        w.show()
        self._gw_interpret_window = w

    @undo_step("Water pressure grid")
    def _edit_water_pressure_grid(self) -> None:
        """v0.1.23 — edit / import the Water Pressure Grid."""
        from .dialogs.water_pressure_grid_dialog import (
            WaterPressureGridDialog,
        )
        dlg = WaterPressureGridDialog(self.project, self)
        if dlg.exec():
            self.canvas.refresh_scene()
            n = (len(self.project.water_pressure_grid.points)
                 if self.project.water_pressure_grid else 0)
            self.statusBar().showMessage(
                tr('Water pressure grid: {0} points').format(n), 4000)

    def act_info_viewer(self) -> None:
        # v0.1.433 (D411) -- the project's default name and the search
        # method by their names in the interface's language
        from .labels import project_label, search_method_label
        p = self.project
        # v0.1.293 (D291b) — a template
        info = tr(
            "<b>Project:</b> {0}<br>"
            "<b>Boundaries:</b> {1}<br>"
            "<b>Materials:</b> {2}<br>"
            "<b>Supports:</b> {3}<br>"
            "<b>Distributed loads:</b> {4}<br>"
            "<b>Line loads:</b> {5}<br>"
            "<b>Bounding box:</b> {6}<br>"
            "<b>Search:</b> {7}<br>"
            "<b>Author:</b> {8}"
        ).format(project_label(p), len(p.boundaries), len(p.materials),
                 len(p.supports), len(p.distributed_loads), len(p.line_loads),
                 p.bounding_box(),
                 search_method_label(p.settings.search.search_method),
                 p.settings.summary.author)
        QMessageBox.information(self, tr("Info Viewer"), info)

    def _orphan_region_text(self) -> str:
        """The warning of every region whose material no longer exists,
        translated, one per line; empty when there is none (D298)."""
        from ogr_core.project.rules import orphan_assignment_reasons
        return "\n".join(tr(t).format(*args)
                         for t, args in orphan_assignment_reasons(self.project))

    def _confirm_orphan_regions(self) -> bool:
        """True to compute. With a region whose material no longer exists,
        the question «compute anyway?» (v0.1.298, D298). Without a screen
        — the offscreen platform of the tests — nobody can answer: it
        computes, as before this version."""
        text = self._orphan_region_text()
        if not text:
            return True
        if QApplication.platformName() == "offscreen":
            return True
        r = QMessageBox.question(
            self, tr("Compute"),
            text + "\n\n" + tr("Compute anyway? Every surface through that "
                                "region will be discarded."),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        return r == QMessageBox.Yes

    def act_compute(self) -> None:
        # v0.1.194 (spec 008) — the two empty-model checks are asked of
        # ``ogr_core.project.rules.compute_blockers``, which every other
        # caller asks too. The ORDER is kept: an empty model is refused
        # before the settings are looked at, missing materials after.
        from ogr_core.project.rules import compute_blockers
        _blockers = {r.code: r for r in compute_blockers(self.project)}
        # v0.1.347 (D335) -- the core's message, in the reader's language
        from .core_messages import note_text
        if "no_boundaries" in _blockers:
            QMessageBox.warning(self, tr("Compute"),
                                note_text(_blockers["no_boundaries"].message))
            return
        # v0.1.68 — a rapid drawdown that cannot run must say so instead
        # of quietly reporting the ordinary factor of safety, which looks
        # exactly like a successful analysis. v0.1.77 — the same guard now
        # covers the finite-element seepage field, for the same reason:
        # without a field, u = 0 everywhere and the result looks like a
        # dry slope. v0.1.78 stores the field in the .ogr, so reopening a
        # solved project no longer trips this; it still catches a project
        # that was never solved, or whose mesh has been regenerated since
        # (which clears the field — see act_generate_mesh/_reset_fem_mesh).
        from ogr_slip2d.analysis_runner import check_analysis_settings
        _why = check_analysis_settings(self.project)
        if _why:
            # v0.1.350 (D335) -- in the reader's language, through the codes
            # v0.1.436 (D415) -- against the project: a line load the program
            # named reads by its magnitude now, never by its id
            QMessageBox.warning(self, tr("Compute"),
                                "\n\n".join(note_text(p, project=self.project)
                                            for p in _why))
            return
        if "no_materials" in _blockers:
            QMessageBox.warning(self, tr("Compute"),
                                note_text(_blockers["no_materials"].message))
            return
        # v0.1.298 (D298) — a region whose material no longer exists: say
        # what is wrong and what to change, and let the user compute anyway
        # (the owner's decision). Computed, every surface through it is
        # refused, and the notes now say why.
        if not self._confirm_orphan_regions():
            return

        # v0.1.9 — pass ALL enabled methods, not just the first.
        method_ids = list(self.project.settings.methods.enabled_methods) or [
            "bishop_simplified",
        ]
        self.worker = _ComputeWorker(self.project, method_ids)
        # v0.1.366 (D362) — the fingerprint of the model the run STARTS from:
        # the result is of that model, and taken when the run ended it
        # stamped as current a result computed on a model edited meanwhile
        from ogr_api.snapshot import model_hash

        from ogr_ui.background import TaskCancelled, run_task
        fingerprint = model_hash(self.project)
        # v0.1.366 (D362) — through the door that can stop it: Cancel closed
        # the dialog and set a flag nothing read, the thread published its
        # result anyway, and a second Compute on top of it aborted the
        # process when the first thread lost its last reference
        try:
            results = run_task(self, self.worker.compute, tr("Compute"))
        except TaskCancelled:
            self._said_cancelled(tr("Compute"))
            return
        except Exception as e:  # noqa: BLE001 - as the worker's failed signal
            from .core_messages import error_text
            QMessageBox.critical(self, tr("Error"), tr(
                "Unexpected failure: {0}").format(
                    f"{type(e).__name__}: {error_text(e)}"))
            return
        self._on_compute_done(results, fingerprint)

    def _said_cancelled(self, what: str) -> None:
        """The status bar after a cancelled calculation (v0.1.366, D362):
        what was cancelled, and that nothing of it was kept."""
        self.statusBar().showMessage(
            tr("{0} cancelled: nothing was changed.").format(what), 10000)

    def _on_compute_done(self, results, fingerprint=None) -> None:
        """Handle the dict {method_id: SearchResult} from the worker.

        v0.1.9: Compute now produces results for every enabled method.
        We store the full dict and display the first method's result
        in the main canvas; the Interpret window has a method selector.
        """
        # v0.1.9: results is a dict {method_id: SearchResult}
        self.last_search_results = results
        # v0.1.77 — a method that could not run, or a setting the chosen
        # search does not read, is now reported. Ticking "Janbu Corrected"
        # used to remove it from the results with no trace of why. Not a
        # dialog: this method runs inside the test suite, where a modal
        # blocks forever without a display.
        worker = getattr(self, "worker", None)
        self.last_factor_report = getattr(worker, "factor_report", None)
        # v0.1.165 (D96) — FIRST, because it does not report what the run
        # decided but what the reported number IS. Every other note qualifies
        # a factor of safety; this one says it is not a factor of safety.
        # v0.1.430 (D405) -- with the results, because what the note says
        # the value IS depends on what was computed (a factor, a Ky, a
        # displacement), not on the report alone
        self.last_compute_warnings = (
            self._factor_report_notes(self.last_factor_report,
                                      list((results or {}).values()))
            + list(getattr(worker, "warnings", []) or []))
        if self.last_compute_warnings:
            # v0.1.155 — still the first note, because the status bar has
            # room for one, but no longer AS IF it were the only one: the
            # count says how many are being withheld and where to read
            # them. Analysis > Analysis Notes shows all of them.
            # v0.1.347 (D335) -- in the reader's language, through its code
            from .core_messages import note_line
            # v0.1.436 (D415) -- against the project, as the notes panel:
            # a support or a load the program named reads as it does there
            first = note_line(self.last_compute_warnings[0],
                              project=self.notes_scope())
            rest = len(self.last_compute_warnings) - 1
            if rest:
                first = tr("%s  [+%d more — Analysis > Analysis Notes]") % (
                    first, rest)
            self.ogr_status.showMessage(first, 15000)
        # v0.1.165 — outside the ``if``. Inside it, a run that produced no
        # notes left the PREVIOUS run's notes on an open panel, even though
        # the list had just been emptied two lines above: the one case where
        # the panel is guaranteed to be wrong is the one it never refreshed.
        self._refresh_notes_panel()
        if not results:
            self.last_search_result = None
            # v0.1.609 -- and the panel too: it kept the previous run's
            self.results_dock.show_result(None)
            self._results_model_hash = None
            self.ogr_status.showMessage(tr("No methods produced results."), 6000)
            return
        # Pick the first enabled method's result for the main canvas
        first_id = next(iter(results))
        first_result = results[first_id]
        self.last_search_result = first_result  # back-compat
        self.results_dock.show_result(
            first_result, self.last_factor_report, results)
        self._remember_results_model(fingerprint)
        self.canvas.display_search_result(first_result)
        critical = first_result.critical
        if critical:
            n_methods = len(results)
            # v0.1.293 (D291b) — a template
            extra = (
                tr("  ({0} methods computed — open Interpret for full "
                   "results)").format(n_methods)
                if n_methods > 1 else ""
            )
            warn = self._ordinary_pore_pressure_warning(results)
            # v0.1.165 (D96) — and it has to be HERE and not only in the
            # note: this message replaces the note above it (a status bar
            # holds one temporary message), so on any run that found a
            # critical surface the caption is the only thing the bar shows.
            self.ogr_status.showMessage(
                # v0.1.324 (D315) — the method's name, not its identifier
                f"{fos_label(self.last_factor_report)} ({method_name(first_id)}): "
                f"{critical.fos:.3f}{extra}{warn}", 10000,
            )
        else:
            # v0.1.607 (D508) — «none found» only when no method found one
            from .reported_quantity import other_methods_line
            others = other_methods_line(
                results, first_result, self.last_factor_report)
            if others:
                self.ogr_status.showMessage(
                    tr("{0}: no critical surface.").format(method_name(first_id))
                    + " " + others, 10000)
            else:
                self.ogr_status.showMessage(
                    tr("No valid failure surface found."), 6000)
        # v0.1.607 (D508) — the file of the method shown, with or without a
        # critical surface: written only with one, a run without it left on
        # disk the file of the previous run beside the new model
        self.save_shown_result(first_result)

    def save_shown_result(self, result) -> None:
        """The results file beside a saved project, of ``result``, which the
        window has just begun to show.

        v0.1.636 (D560) — the one door, for whoever changes the result
        shown: a Compute, an agent's analysis and Optimize Surfaces. Only
        the first wrote it, and the other two left the file of the run
        before. Called after ``_remember_results_model``: the file carries
        the fingerprint of the model as the run started."""
        if self.project.results_path and result is not None:
            self._write_results(self.project.results_path, result)

    def _write_results(self, path, result) -> None:
        """The results file of a Compute, written off this thread
        (v0.1.400, D385; ``results_writer.ResultsWriter``): the result
        is on screen at once, and the window answers while the file is
        written. Without a display it is written here, as before.

        One file at a time: the previous write is waited for first, which is
        also what keeps its thread alive until it has finished. Nothing is
        said when it is written: the bar holds one message, and it is the
        factor of safety's (D96). A failure is said; it used to be silent."""
        from ogr_ui.background import runs_inline

        from .results_writer import ResultsWriter, write_results_file
        self._wait_results_writer()
        if runs_inline(self):
            self._on_results_written(
                write_results_file(path, result, self.project.id,
                                   self._results_model_hash))
            return
        writer = ResultsWriter(path, result, self.project.id,
                               self._results_model_hash)
        writer.written.connect(self._on_results_written)
        self._results_writer = writer
        writer.start()

    def _wait_results_writer(self) -> None:
        """Wait for a results file still being written (v0.1.400, D385):
        before the next one, and before the window closes (the owner's
        decision: wait rather than leave the file unwritten)."""
        writer, self._results_writer = self._results_writer, None
        if writer is not None and writer.isRunning():
            self.ogr_status.showMessage(tr("Saving the results file..."))
            QApplication.setOverrideCursor(Qt.WaitCursor)
            try:
                writer.wait()
            finally:
                QApplication.restoreOverrideCursor()

    def _on_results_written(self, error: str) -> None:
        if error:
            self.ogr_status.showMessage(
                tr("The results file could not be saved: {0}").format(error),
                15000)

    @staticmethod
    def _ordinary_pore_pressure_warning(results) -> str:
        """Warn when Ordinary/Fellenius hit negative effective normals.

        v0.1.62 — not a defect to fix but a property of the method: with
        no interslice forces, a high pore pressure on a steep part of the
        arc drives N' below zero, the clamp discards the deficit and the
        factor of safety comes out low (Whitman and Bailey 1967 measured
        up to 60 %; Bishop 1955 stays under 7 %). Saying so is the only
        honest option — a reported number nobody questions is worse than
        a reported number with its caveat attached.
        """
        res = results.get("ordinary_fellenius") if results else None
        critical = getattr(res, "critical", None) if res else None
        if critical is None:
            return ""
        details = getattr(critical, "details", None) or {}
        n_bad = int(details.get("negative_effective_normal", 0) or 0)
        if n_bad <= 0:
            return ""
        n_tot = int(details.get("num_slices", 0) or 0)
        return "  — " + (
            tr("Ordinary/Fellenius: %d of %d slices had a negative "
               "effective normal force; its FoS is underestimated.")
            % (n_bad, n_tot)
        )

    @staticmethod
    def _factor_report_notes(report, results=()) -> list:
        """What a design standard did, as note lines. Empty when off.

        v0.1.165 (D96) — the command line has said this since v0.1.127 and
        the interface had never said it: ``_ComputeWorker`` stored the
        report and nothing read it.

        ``report.notes`` is carried too, and it is the half that BOTH front
        ends were dropping. It holds the one sentence that catches the
        useless case — a standard switched on with every partial factor left
        at 1.0 — where ``applied`` is true, the caption therefore says
        over-design factor, and the number is an ordinary factor of safety.
        The caption follows the command line so the two never disagree; this
        note is what stops that caption standing alone.

        v0.1.430 (D405) -- the first line says what the numbers ARE, by the
        rule the command line asks too (``ogr_slip2d.reported``), from the
        ``results`` of the run. On a Ky or a Newmark run it says both things
        the window shows: the coefficient (and the displacement), computed
        with the partial factors, which Interpret prints; and the factor of
        the critical surface, which the status bar and the results panel
        print, an over-design factor that must exceed 1. Until this version
        it was the over-design sentence alone, on every run. With no results
        (a caller that only has the report), the over-design one.

        The first line is kept with its code, as the other notes are, so the
        panel says it in the language of the moment, not of the calculation.
        """
        if not bool(getattr(report, "applied", False)):
            return []
        # Every line goes to the panel with its code, which says it in the
        # language of the moment: the frame since v0.1.430 (D405), the
        # summary nested in it, and the core's own notes since v0.1.353
        # (D335); ``str()`` would drop the code. The frame ends with its
        # full stop in both languages (v0.1.418, D355).
        from ogr_slip2d.reported import run_caption, standard_note

        lines = [standard_note(run_caption(results, report), report,
                               shows_factor=True)]
        lines += [n if isinstance(n, str) else str(n)
                  for n in (getattr(report, "notes", None) or [])]
        return lines

    def notes_scope(self):
        """What the notes are said against: the project, and the random
        variables of the last statistical run, so a note names a variable
        deleted since by its label, as an undo step does (v0.1.434, D412,
        review). The notes panel and the statistics window ask it."""
        from .labels import with_variables
        return with_variables(self.project, [
            rv for rv in getattr(self, "last_statistics_variables", ()) or ()
            if rv not in (getattr(self.project, "random_variables", None)
                          or [])])

    def _analysis_notes(self) -> list:
        """Every note of the last run, deterministic and statistical.

        v0.1.164 (D91) — one reader for both lists, because the panel is
        refreshed from two places and either one rebuilding it from its own
        list alone would silently drop the other's notes.
        """
        return (list(getattr(self, "last_compute_warnings", []) or [])
                + list(getattr(self, "last_statistics_notes", []) or []))

    def _task_note_sections(self) -> list:
        """The other calculations' notes, as the panel's sections:
        ``[(title, [(subtitle or None, notes)])]`` (v0.1.363, D340).

        Under the name each calculation has in its menu, so a note can be
        traced back to the action that wrote it."""
        titles = {"back_analysis": tr("Back Analysis of Support Force"),
                  "optimize": tr("Optimize Surfaces"),
                  "drawdown_sweep": tr("Drawdown Level Sweep"),
                  "transient": tr("Transient Groundwater"),
                  # v0.1.437 (D414)
                  "import_properties": tr("Import Properties")}
        kept = getattr(self, "last_task_notes", None) or {}
        return [(titles[key], kept[key]) for key in titles if kept.get(key)]

    def _set_task_notes(self, key: str, parts) -> int:
        """Keep the notes of one calculation's last run in place of its
        previous ones, refresh an open panel, and say how many there are.

        v0.1.363 (D340) — ``parts`` is ``[(subtitle or None, notes)]``; the
        transient is the one that needs subtitles, one per stage."""
        parts = [(sub, list(ns)) for sub, ns in parts if ns]
        if parts:
            self.last_task_notes[key] = parts
        else:
            self.last_task_notes.pop(key, None)
        self._refresh_notes_panel()
        return sum(len(ns) for _sub, ns in parts)

    @staticmethod
    def _with_notes_hint(message: str, n: int) -> str:
        """``message``, plus where to read the ``n`` notes it does not say.

        v0.1.363 (D340) — the status bar holds one line, and on these
        calculations that line is the result; the notes go to the panel and
        this is what says they are there, as Compute's own line does."""
        if not n:
            return message
        return tr("{0}  [{1} note(s) — Analysis > Analysis Notes]").format(
            message, n)

    def _refresh_notes_panel(self) -> None:
        """Rebuild an open Analysis Notes panel from everything kept."""
        panel = getattr(self, "_analysis_notes_panel", None)
        if panel is not None and not panel.isHidden():
            panel.populate(self._analysis_notes(), self._task_note_sections())

    def act_analysis_notes(self) -> None:
        """Open (or refresh) the non-modal panel with the run's notes.

        v0.1.155 — the status bar shows the first note and nothing else,
        so every other thing the run had to say was unreachable: the
        list was kept on the window and read by no one. Reusing the panel
        when it is already open, rather than stacking a second window,
        is the pattern ``_show_dxf_problems`` set.
        """
        from .dialogs.analysis_notes_panel import AnalysisNotesPanel

        notes = self._analysis_notes()
        # v0.1.363 (D340) -- and the other calculations', each under its name
        sections = self._task_note_sections()
        panel = getattr(self, "_analysis_notes_panel", None)
        if panel is not None and not panel.isHidden():
            panel.populate(notes, sections)
            panel.raise_()
            return
        panel = AnalysisNotesPanel(notes, self, sections)
        panel.show()
        # Kept on the window so Python does not collect it.
        self._analysis_notes_panel = panel

    def act_interpret(self) -> None:
        results = getattr(self, "last_search_results", None)
        if not results:
            QMessageBox.information(self, tr("Interpret"),
                                    tr("Run Compute first (Ctrl+T)."))
            return
        # v0.1.9: pass the full dict so the InterpretWindow can offer
        # a method selector
        # v0.1.440 (D419) — with the fingerprint of the model these results
        # are of (D304), so the window knows when the model has moved on:
        # it marked nothing, and its back analysis priced the run's slices
        # against the model of now
        win = InterpretWindow(self.project, results, self,
                              factor_report=self.last_factor_report,
                              model_fingerprint=self._results_model_hash)
        # v0.1.404 (D389) — deleted when closed. As a child of this window it
        # was only hidden, and kept alive with its result until the program
        # closed; its own charts, its children, go with it.
        win.setAttribute(Qt.WA_DeleteOnClose)
        win.closed.connect(lambda: self._forget_interpret(win))
        self.interpret_windows.append(win)
        # v0.1.421 (D363) -- on this window's screen, within it
        from ogr_ui.dialog_size import place_on_screen_of
        place_on_screen_of(win, self, QSize(1200, 800))
        win.show()

    def _forget_interpret(self, win) -> None:
        if win in self.interpret_windows:
            self.interpret_windows.remove(win)

    # ==================================================================
    # Properties
    # ==================================================================
    # v0.1.303 (D292) — the edit H8 of the first GUI test lost: a
    # material removed here was not an undo step
    @undo_step("Define materials")
    def act_define_materials(self) -> None:
        dlg = self._materials_dialog()
        if dlg.exec():
            self.project.materials = dlg.result_materials()
            self.project._notify("materials_changed")
            # v0.1.615 (D525) -- accepting used to look like storing the
            # form the dialog showed, and the analysis went on refusing it
            old = dlg.names_in_old_form()
            if old:
                self.ogr_status.showMessage(tr(
                    "Still in their old form, which the analysis refuses: "
                    "{0}. Adopt or edit them in Define Materials.").format(
                        ", ".join(old)), 12000)

    def _materials_dialog(self) -> "MaterialPropertiesDialog":
        """*Define Materials* as the menu opens it, not yet shown (v0.1.286,
        D287: a test reaches the real dialog without ``exec``)."""
        from ogr_core.project.rules import material_region_uses
        return MaterialPropertiesDialog(
            self.project.materials, self, units_obj=self.project.settings.units,
            gw_method=str(self.project.settings.groundwater.method),
            # v0.1.60 — the saturated unit weight is only offered when a
            # water table exists to separate the two zones.
            has_water_table=bool(
                self.project.boundaries_of(BoundaryType.WATER_TABLE)),
            # v0.1.62 — the assignable water surfaces, already labelled and
            # translated here so ogr_core stays free of the interface.
            water_surfaces=self._water_surface_choices(),
            # v0.1.126 — the anisotropic surfaces, labelled here for the
            # same reason: ogr_core stays free of the interface.
            anisotropic_surfaces=self._anisotropic_surface_choices(),
            rapid_drawdown=bool(
                self.project.settings.groundwater.rapid_drawdown),
            # v0.1.72 — B̄ belongs to the effective-stress procedure and
            # the undrained envelope to the three multi-stage ones, so the
            # dialog needs to know which is configured to show only the
            # one the analysis will actually read.
            drawdown_method=str(
                self.project.settings.groundwater.rapid_drawdown_method),
            # v0.1.75 — the other advanced option, whose material
            # fields waited for their engine.
            excess_pore_pressure=bool(
                self.project.settings.groundwater.excess_pore_pressure),
            # v0.1.286 (D287) — who uses each material, so the dialog
            # refuses to remove one in use, as the API does.
            material_uses=material_region_uses(self.project),
        )

    # ------------------------------------------------------------------
    def _anisotropic_surface_choices(self) -> list[tuple[str, str]]:
        """(boundary id, translated label) for every anisotropic surface.

        Numbered by project order, like the piezometric lines: they carry
        no name of their own and the user needs to tell two apart.
        """
        out = []
        for i, b in enumerate(
                self.project.boundaries_of(
                    BoundaryType.ANISOTROPIC_SURFACE), start=1):
            out.append((b.id, tr("Anisotropic Surface %d") % i))
        return out

    # ------------------------------------------------------------------
    def _water_surface_choices(self) -> list[tuple[str, str]]:
        """(boundary id, translated label) for every assignable surface.

        Piezometric lines are identified by their number, which comes from
        project order — so the label is built here, where ``tr()`` lives,
        rather than in ``ogr_core``.
        """
        from ogr_core.hydraulic import water_surfaces

        # v0.1.432 (D399) -- the label rule lives in ogr_gui.labels, where
        # the tension crack's dialog reads it too
        from .labels import water_surface_label
        return [(b.id, water_surface_label(self.project, b))
                for b in water_surfaces(self.project)]

    #: Whether finishing a water-surface boundary pops the Assign dialog.
    #: The reference does this, and it is how a user ever finds the panel.
    #: It is a class attribute so a test can switch it off: a modal dialog
    #: opened from a signal handler blocks forever without a screen, which
    #: is the one thing the project forbids outright.
    PROMPT_ASSIGN_ON_DRAW = True

    def act_assign_water_surface(self, preselect: str | None = None) -> None:
        """Assign one water surface to several materials at once."""
        from ogr_gui.dialogs.assign_water_surface_dialog import (
            AssignWaterSurfaceDialog,
        )

        choices = self._water_surface_choices()
        if not choices:
            self.statusBar().showMessage(
                tr("Draw a water table or a piezometric line first."), 5000)
            return
        if not self.project.materials:
            self.statusBar().showMessage(
                tr("This project has no materials yet."), 5000)
            return

        mats = [(m.id, m.name, m.water_surface_id)
                for m in self.project.materials]
        dlg = AssignWaterSurfaceDialog(choices, mats, self,
                                       preselect=preselect)
        if not dlg.exec():
            return
        self.apply_water_surface_assignment(
            dlg.selected_surface_id(),
            dlg.selected_material_ids(),
            dlg.cleared_material_ids(),
        )

    @undo_step("Assign water surface")
    def apply_water_surface_assignment(self, wid, picked, cleared) -> None:
        """Write one Assign Water Surface decision onto the materials.

        Split out of the dialog handler so it can be tested without opening
        a modal, and because of what it has to do beyond storing the id.

        v0.1.97 — IT ALSO SETS ``Material.pore_pressure``, and that is the
        whole reason this function exists. Until now the assignment wrote
        ``water_surface_id`` alone, while ``pore_pressure_at`` returns 0.0
        out of ``if ppt == PorePressureType.NONE`` BEFORE it ever reads that
        field. So ticking a material here moved nothing: measured on the
        Ej_2 piezometric model, u at (0, 10) stayed at 0.000 kPa with the
        id written, and became 196.200 kPa once the model was set too.
        A control that does not change the number is worse than no control,
        because the user believes the analysis respects it.

        Unticking restores ``NONE``, but only for a material that was
        actually using a water surface: one on Ru, a constant or a
        finite-element field is left alone, since its pore-pressure model
        was never this dialog's to set.

        v0.1.194 (spec 008) — the body MOVED to
        ``ogr_core.project.rules.assign_water_surface``, so a script or an
        agent assigning a water surface gets the same pore-pressure model
        this dialog sets. This method stays as the dialog's entry point.
        """
        from ogr_core.project.rules import assign_water_surface

        assign_water_surface(self.project, wid, picked, cleared)

    def _maybe_prompt_assign_water_surface(self, boundary) -> None:
        """Open the Assign dialog after a water surface has been drawn.

        Silent when there is nothing to assign to, so drawing a water table
        into an empty project does not throw a dialog at the user.
        """
        from ogr_core.geometry import BoundaryType

        if not self.PROMPT_ASSIGN_ON_DRAW:
            return
        if boundary.btype not in (BoundaryType.WATER_TABLE,
                                  BoundaryType.PIEZOMETRIC):
            return
        if not self.project.materials:
            return
        self.act_assign_water_surface(preselect=boundary.id)

    def _maybe_prompt_weak_layer_material(self, boundary) -> None:
        """Ask which material a freshly drawn weak layer is made of.

        A weak layer with no material carries no strength of its own, so it
        would only reshape the surfaces it clips — which is the one outcome
        nobody wants and nothing on screen would say. Asking here is the same
        cure v0.1.97 applied to a water surface nobody had assigned.

        Silent with no materials to choose from, and silent under the class
        flag the tests set, because a modal dialog with no screen behind it
        blocks for ever.
        """
        from ogr_core.geometry import BoundaryType

        if not self.PROMPT_ASSIGN_ON_DRAW:
            return
        if boundary.btype is not BoundaryType.WEAK_LAYER:
            return
        if not self.project.materials:
            return
        idx = next((i for i, b in enumerate(self.project.boundaries)
                    if b.id == boundary.id), None)
        if idx is None:
            return
        dlg = AssignMaterialDialog(self.project.materials,
                                   boundary.material_id, self)
        if dlg.exec():
            self._set_boundary_material(idx, dlg.material_id())

    def _set_boundary_material(self, index: int, material_id) -> None:
        """What the Assign Material dialog does with its answer, for a weak
        layer just drawn and for a boundary clicked with the tool.

        v0.1.612 (D516) -- the status bar said «assigned» whatever the
        answer was, and «(none)» is the option the dialog opens on. Without
        a material the message says so, and what a weak layer loses with it
        (``model.weak_layer_no_material`` says it again when the model is
        checked); an answer that changes nothing is not an undo step."""
        b = self.project.boundaries[index]
        had = b.material_id
        if material_id != had:
            self.command_stack.do(self.project, AssignMaterialCommand(
                index=index, material_id=material_id))
            self.canvas.refresh()
        weak = b.btype is BoundaryType.WEAK_LAYER
        if material_id is not None:
            self.ogr_status.showMessage(
                tr("Weak layer material assigned.") if weak
                else tr("Material assigned."), 3000)
            return
        if weak:
            said = tr("The weak layer has no material, so it has no strength "
                      "of its own. Give it one with Properties → Assign "
                      "Material by Clicking.")
        elif had is not None:
            said = tr("Material removed from the boundary.")
        else:
            said = tr("The boundary has no material.")
        self.ogr_status.showMessage(said, 8000)

    # ==================================================================
    # Support menu (v0.1.14)
    # ==================================================================
    @undo_step("Define support types")
    def act_define_support(self) -> None:
        """Open the Define Support Properties dialog.

        Allows the user to manage a list of named Support Types, each
        bound to one of the 7 built-in classes (End Anchored, Grouted
        Tieback, Soil Nail, Pile, Geosynthetic, etc.).
        """
        from .dialogs.define_support_dialog import DefineSupportDialog
        dlg = DefineSupportDialog(self.project, self)
        if dlg.exec():
            self.canvas.refresh()
            self.ogr_status.showMessage(
                tr('{0} support types defined').format(len(self.project.support_types)),
                3000,
            )

    def act_add_support(self) -> None:
        """Enter 2-click canvas mode: click head, click tail."""
        if not self.project.support_types:
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.information(
                self, tr("No support types"),
                tr("No support types are defined yet.\n\n"
                   "Open Properties → Define Support... first to create at "
                   "least one support type."),
            )
            return
        self.canvas.set_tool_mode(ToolMode.ADD_SUPPORT)

    @undo_step("Set support")
    def _on_add_support_picked(
        self, x0: float, y0: float, x1: float, y1: float,
    ) -> None:
        from ogr_core.geometry import Vertex
        from ogr_core.project.rules import (SUPPORT_NO_LENGTH,
                                            support_has_no_length)
        from ogr_core.support import SupportInstance, ForceApplication, ForceOrientation
        # v0.1.313 (D313) — two clicks on one point: the API refuses that
        # support and the window stored it. Nothing is written, so no undo
        # step either, and the tool stays for the next one.
        if support_has_no_length(self.project, (x0, y0), (x1, y1)):
            self.ogr_status.showMessage(tr(SUPPORT_NO_LENGTH), 5000)
            return
        # First support type by default — the reference also uses the
        # "currently active" support type
        stype = self.project.support_types[0]
        force_app = getattr(stype, "_force_application",
                            ForceApplication.ACTIVE)
        orient = getattr(stype, "_orientation",
                         stype.DEFAULT_ORIENTATION)
        u_ang = getattr(stype, "_user_angle_deg", 0.0)
        s = SupportInstance(
            type_id=stype.TYPE_ID,
            # v0.1.149 — the SET, not only its class (D66).
            type_ref=stype.id,
            head=Vertex(x0, y0), tail=Vertex(x1, y1),
            force_application=force_app,
            orientation=orient,
            user_angle_deg=u_ang,
            name=getattr(stype, "_display_name", stype.DISPLAY_NAME),
            color=getattr(stype, "_color", "#4b0082"),
        )
        self.project.supports.append(s)
        self.project.is_dirty = True
        self.project._notify("supports_changed")
        # Stay in ADD_SUPPORT mode so the user can place several in a
        # row, as the reference does.
        self.canvas.refresh()
        self.ogr_status.showMessage(
            tr('Support added ({0} total). Click again to add another, or '
               'Esc to finish.').format(
                len(self.project.supports)), 3000,
        )

    def act_add_support_pattern(self) -> None:
        """Open the Add Support Pattern dialog, then pick segment."""
        if not self.project.support_types:
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.information(
                self, tr("No support types"),
                tr("No support types are defined yet.\n\n"
                   "Open Properties → Define Support... first."),
            )
            return
        from .dialogs.support_pattern_dialog import AddSupportPatternDialog
        dlg = AddSupportPatternDialog(self.project, self)
        if not dlg.exec() or dlg.pattern is None:
            return
        self._active_pattern = dlg.pattern
        self.canvas.set_tool_mode(ToolMode.ADD_SUPPORT_PATTERN)
        self.ogr_status.showMessage(
            tr("Click two points along the slope boundary; pattern will "
               "be generated automatically."), 8000,
        )

    @undo_step("Add support pattern")
    def _on_pattern_picked(
        self, x0: float, y0: float, x1: float, y1: float,
    ) -> None:
        from ogr_core.geometry import Vertex
        pat = getattr(self, "_active_pattern", None)
        if pat is None:
            return
        new_supports = pat.generate_along_segment(
            Vertex(x0, y0), Vertex(x1, y1),
        )
        # Fill in display name / color from the support type metadata
        from ogr_core.support import resolve_support_type
        for s in new_supports:
            st = resolve_support_type(self.project, s)
            if st is not None:
                s.name = getattr(st, "_display_name", st.DISPLAY_NAME)
                s.color = getattr(st, "_color", "#4b0082")
        self.project.supports.extend(new_supports)
        self.project.is_dirty = True
        self.project._notify("supports_changed")
        self.canvas.set_tool_mode(ToolMode.SELECT)
        self.canvas.refresh()
        self.ogr_status.showMessage(
            tr('Pattern generated: {0} supports added ({1} total).').format(
                len(new_supports), len(self.project.supports)), 4000,
        )

    def act_delete_support_mode(self) -> None:
        """Enter Delete Support mode: clicking a support removes it."""
        try:
            self.canvas.support_clicked.disconnect(self._on_delete_support_clicked)
        except (TypeError, RuntimeError):
            pass
        self.canvas.support_clicked.connect(self._on_delete_support_clicked)
        self.canvas.set_tool_mode(ToolMode.DELETE_SUPPORT)

    @undo_step("Delete supports")
    def _on_delete_support_clicked(self, idx: int) -> None:
        if 0 <= idx < len(self.project.supports):
            removed = self.project.supports.pop(idx)
            self.project.is_dirty = True
            self.project._notify("supports_changed")
            self.canvas.refresh()
            self.ogr_status.showMessage(
                tr('Support deleted ({0} remain). Click another or Esc to '
                   'finish.').format(
                    len(self.project.supports)), 3000,
            )

    def act_stretch_support_mode(self) -> None:
        """Enter Stretch Support mode: 2 clicks (endpoint, new position)."""
        self.canvas.set_tool_mode(ToolMode.STRETCH_SUPPORT)

    @undo_step("Stretch support")
    def _on_stretch_support_picked(
        self, x0: float, y0: float, x1: float, y1: float,
    ) -> None:
        """Find the nearest support endpoint to (x0, y0) and move it
        to (x1, y1)."""
        import math
        from ogr_core.geometry import Vertex
        best = None
        best_d = float("inf")
        for i, s in enumerate(self.project.supports):
            for end_name, p in (("head", s.head), ("tail", s.tail)):
                d = math.hypot(p.x - x0, p.y - y0)
                if d < best_d:
                    best_d = d
                    best = (i, end_name)
        if best is None:
            return
        idx, end_name = best
        s = self.project.supports[idx]
        # v0.1.313 (D313) — one end dropped on the other leaves no support
        from ogr_core.project.rules import (SUPPORT_NO_LENGTH,
                                            support_has_no_length)
        other = s.tail if end_name == "head" else s.head
        if support_has_no_length(self.project, (x1, y1), other):
            self.canvas.set_tool_mode(ToolMode.SELECT)
            self.ogr_status.showMessage(tr(SUPPORT_NO_LENGTH), 5000)
            return
        if end_name == "head":
            s.head = Vertex(x1, y1)
        else:
            s.tail = Vertex(x1, y1)
        self.project.is_dirty = True
        self.project._notify("supports_changed")
        self.canvas.set_tool_mode(ToolMode.SELECT)
        self.canvas.refresh()
        # v0.1.435 (D413, the owner's decision in its review) -- one text per
        # end: the field was filled with "head" or "tail", English inside
        # the Spanish sentence («Soporte 1 head estirado.»); found by the
        # census rule of this version, widened in its review
        self.ogr_status.showMessage(
            (tr('Support {0} head stretched.') if end_name == "head"
             else tr('Support {0} tail stretched.')).format(idx + 1), 3000,
        )

    # v0.1.15 — support right-click context menu actions
    def _on_support_action_requested(self, action: str, sidx: int) -> None:
        if sidx < 0 or sidx >= len(self.project.supports):
            return
        if action == "support_stretch":
            # Auto-pick the clicked support as the target and switch to stretch mode
            self._selected_support_idx = sidx
            self.act_stretch_support_mode()
            return
        # v0.1.304 (D292) — the other three edit the model: one undo step
        name = {"support_delete": "Delete supports",
                "support_properties": "Set support",
                "support_modify_pattern": "Modify support pattern",
                }.get(action)
        if name:
            self._model_step(
                name, lambda: self._apply_support_action(action, sidx))

    def _apply_support_action(self, action: str, sidx: int) -> None:
        """The edit of ``_on_support_action_requested``."""
        if action == "support_delete":
            self.project.supports.pop(sidx)
            self.project.is_dirty = True
            self.project._notify("supports_changed")
            self.canvas.refresh()
            self.ogr_status.showMessage(tr("Support deleted."), 3000)
        elif action == "support_properties":
            from .dialogs.support_properties_dialog import SupportInstancePropertiesDialog
            dlg = SupportInstancePropertiesDialog(
                self.project.supports[sidx], self.project, self,
            )
            if dlg.exec():
                self.project.is_dirty = True
                self.project._notify("supports_changed")
                self.canvas.refresh()
        elif action == "support_modify_pattern":
            from .dialogs.modify_support_pattern_dialog import (
                ModifySupportPatternDialog,
            )
            dlg = ModifySupportPatternDialog(self.project, sidx, self)
            if dlg.exec():
                self.project.is_dirty = True
                self.project._notify("supports_changed")
                self.canvas.refresh()


    # ----- v0.1.7: dynamic action availability ------------------------
    #: The events after which the contacts may weld differently (D449).
    _GEOMETRY_EVENTS = frozenset({"boundary_added", "boundary_removed",
                                  "boundary_replaced", "boundary_modified",
                                  "model_restored"})

    def _on_project_event(self, event: str) -> None:
        """Project notified a state change — refresh conditional UI."""
        self.refresh_action_availability()
        self.refresh_assign_panel()
        self._schedule_stale_check()
        if event in self._GEOMETRY_EVENTS:
            timer = getattr(self, "_weld_timer", None)
            if timer is not None:
                timer.start()

    def _self_contact_notes(self) -> list:
        """The boundaries of the model that cross, touch or fold back on
        themselves, in the reader's language (v0.1.622, D526)."""
        from ogr_api.self_contact import contact_notes
        return contact_notes(self.project, translate=tr,
                             label=self._boundary_label)

    def _say_welded_contacts(self) -> bool:
        """Say the new notes on the geometry on the status bar; whether
        there was one."""
        new = self._new_geometry_notes()
        if new:
            self.statusBar().showMessage("  ".join(new), 20000)
        return bool(new)

    def _new_geometry_notes(self) -> list:
        """What the model's boundaries do that the drawing does not show, in
        the reader's language, without what was already said:

        * v0.1.622 (D526) -- a boundary that crosses, touches or folds back
          on itself, which only a file or a script can bring;

        * the boundaries its endpoint weld joins where they did not meet
          (``rules.contacts_welded``, rule C of D449, OGR Core 0.2.14: the
          layer between them is not a region of its own);
        * v0.1.611 (D520) -- the ends it extends to the External because
          they stop inside the model (``rules.contacts_extended``, OGR Core
          0.2.35), through whatever contact is on the way.

        Each once: a warning is said once (the interface guide, D-14), and
        again only after the model stops having it. So a new one is said
        alone, not with the ones already said."""
        from ogr_core.project.rules import contacts_extended, contacts_welded

        from .core_messages import note_text
        try:
            notes = [*contacts_welded(self.project),
                     *contacts_extended(self.project)]
        except Exception:  # noqa: BLE001 -- a model the builder cannot
            notes = []     # take is said by the region check, not here
        said = self._welds_said
        contacts = self._self_contact_notes()
        self._welds_said = (*contacts, *(str(n) for n in notes))
        return ([c for c in contacts if c not in said]
                + [note_text(n, project=self.project) for n in notes
                   if str(n) not in said])

    def _schedule_stale_check(self) -> None:
        """Once the edits pause, check whether the result in the results
        panel is still of this model (v0.1.297, D304), and the one of each
        open Interpret, which keeps the fingerprint of its own run
        (v0.1.440, D419).

        Apart from :meth:`_on_project_event` since v0.1.440: an agent's edit
        that notifies nothing (a setting) reaches the window through
        ``agent_bridge.after_edit`` alone, and marked nothing until the
        next event of the project."""
        if (getattr(self, "_results_model_hash", None) is not None
                or getattr(self, "interpret_windows", None)
                or getattr(self, "_stats_windows", None)):
            timer = getattr(self, "_stale_timer", None)
            if timer is not None:
                timer.start()

    def _results_model_is_the_runs(self) -> bool:
        """Whether the model is still the one the stored results were
        computed on -- or nothing says it is not: results put there without
        a fingerprint (by hand, in a test) cannot be told from current
        ones. What a door that computes anew on those results asks before
        it opens (v0.1.440: Optimize Surfaces)."""
        if getattr(self, "_results_model_hash", None) is None:
            return True
        return self._results_are_current()

    def _remember_results_model(self, fingerprint=None) -> None:
        """The results panel was just filled: remember the model it is of
        (v0.1.297, D304).

        v0.1.366 (D362) — ``fingerprint`` is the model's as the run STARTED,
        when the caller took it: the result is of that model, and if an edit
        got in while it ran the result reads as stale instead of current."""
        if fingerprint is not None:
            self._results_model_hash = fingerprint
        else:
            from ogr_api.snapshot import model_hash
            self._results_model_hash = model_hash(self.project)
        # v0.1.594 (D505) — an open Interpret hears of the new run, whoever
        # computed it: until the next edit it kept saying «compute again»
        self._schedule_stale_check()

    def latest_run_of(self, project):
        """``(results by method, factor report, fingerprint)`` of the last
        run, for an Interpret on ``project``; None when there is none, or
        when this window holds another project (v0.1.594, D505)."""
        results = getattr(self, "last_search_results", None)
        if (project is not self.project or not results
                or self._results_model_hash is None):
            return None
        return dict(results), self.last_factor_report, self._results_model_hash

    def _results_are_current(self) -> bool:
        """Whether the result in the results panel is of the model as it is
        now: the fingerprint of D304, asked by the canvas before it draws
        the result again over a redrawn model (v0.1.327, D323)."""
        if getattr(self, "_results_model_hash", None) is None:
            return False
        from ogr_api.snapshot import model_hash
        return model_hash(self.project) == self._results_model_hash

    def _check_results_stale(self) -> None:
        """Mark the results panel stale when the model is no longer the one
        its result was computed on (v0.1.297, D304). The same fingerprint
        as the API's: undoing the edit gives it back, and the mark goes;
        an annotation is left out of it, and marks nothing.

        v0.1.440 (D419) — and every open Interpret, each against the
        fingerprint of ITS run (one opened before the last Compute keeps
        the earlier one): the hash is computed once for all of them.

        v0.1.608 (D517) — and every open statistics window, likewise."""
        windows = (list(getattr(self, "interpret_windows", []) or [])
                   + self._open_statistics_windows())
        if self._results_model_hash is None and not windows:
            return
        from ogr_api.snapshot import model_hash
        now = model_hash(self.project)
        if self._results_model_hash is not None:
            self.results_dock.set_stale(now != self._results_model_hash)
        for win in windows:
            # a window of an earlier project keeps that project: it is
            # asked about its own, not handed this one's hash
            try:
                win.refresh_stale(now if win.project is self.project
                                  else None)
            except RuntimeError:            # closed, its C++ side gone
                pass

    def _attach_project(self, project: "Project") -> None:
        """Bind a (new or loaded) project to all UI that depends on it.

        v0.1.16 fix — when the user creates a New project or Opens a
        file, the previous code reassigned ``self.project`` but left the
        change-listener bound to the OLD project. As a result, changing
        the Search Method in the new project never refreshed the menu
        state, leaving Auto Grid / Add Grid greyed out regardless of the
        selected method. This helper rebinds the listener and forces an
        immediate availability refresh, so the grid actions track the
        current Search Method correctly.
        """
        self.project = project
        for win in list(getattr(self, "interpret_windows", []) or []):
            try:
                win.follow_history()
            except RuntimeError:            # closed, its C++ side gone
                pass
        # (Re)connect the change listener to THIS project instance.
        try:
            project.add_listener(self._on_project_event)
        except Exception:  # noqa: BLE001
            pass
        self.canvas.set_project(project)
        # v0.1.202 — everything computed on the previous project goes, in
        # ONE place for New, Open and the demo. New and the demo cleared
        # most of it each by hand and Open cleared none of it: after
        # opening a file the results panel showed the previous project's
        # result, and Interpret or Optimize Surfaces would have worked on
        # its surfaces over the model just opened. (v0.1.201 moved the
        # statistics here; the rest follows. The factor report and the
        # notes are cleared together, which is what
        # test_design_factor_report_gui_v1165 checks.)
        self.results_dock.show_result(None)
        self._results_model_hash = None
        self.last_search_result = None
        self.last_search_results = {}
        self.report_views = []
        self.report_surfaces = []
        self.last_compute_warnings = []
        self.last_statistics_notes = []
        self.last_statistics_variables = []
        self.last_task_notes = {}
        self._import_entries = []
        self.last_factor_report = None
        self.last_statistics_factor_report = None
        self._prob_result = None
        self._sens_result = None
        self._statistics_model_hash = None
        self._back_analysis_result = None
        self._back_analysis_last = None
        self._gw_solver = None
        self.last_drawdown_sweep = None
        # Refresh the menu/toolbar enabled-state for the new project.
        self.refresh_action_availability()
        self.refresh_assign_panel()
        if hasattr(self, "_actions") and "stat_show" in self._actions:
            self._update_statistics_actions()

    def refresh_action_availability(self) -> None:
        """Greys out actions whose preconditions are not met, as the reference does.

        Rules:
          - Add Tension Crack: only one allowed.
          - Define Tension Crack: enabled only if a TC boundary exists.
          - Add Water Table: only one allowed.
          - Add Drawdown Line: only if Rapid Drawdown analysis enabled
            in Project Settings, AND no existing drawdown line.
        """
        actions = getattr(self, "_actions", None)
        if not actions:
            return
        # v0.1.276 (D281) — the groundwater actions too. They were refreshed
        # only by the groundwater commands themselves and by Project
        # Settings, not here, and this is what Open, New and the demo
        # (``_attach_project``) and every project event call: opening a
        # .ogr with an FEA method and a mesh left Define Hydraulic
        # Properties, Boundary Conditions, Transient, Compute and Interpret
        # Groundwater disabled, as they were for the empty project the
        # window started with (found by the manual test of D191/D271).
        if getattr(self, "project", None) is not None:
            self._update_groundwater_actions()
            # v0.1.305 (D292) — and the statistics ones: undoing a change of
            # Project Settings > Statistics left them as they were
            if "stat_show" in actions:
                self._update_statistics_actions()
        # v0.1.194 (spec 008) — WHETHER each drawing action is allowed is
        # asked of ``ogr_core.project.rules``, the same place a script or an
        # agent asks it; only the tooltips stay here, because they are
        # presentation. Until now these rules existed only as greyed menu
        # items, so any caller that was not this window could break them.
        from ogr_core.project.rules import boundary_refusal, grid_refusal
        boundaries = self.project.boundaries

        # v0.1.202 — the Water Pressure Grid only with a grid method, as
        # in the reference; the method says what its values are.
        if "wp_grid" in actions:
            why = grid_refusal(self.project)
            actions["wp_grid"].setEnabled(why is None)
            actions["wp_grid"].setToolTip(tr(why) if why else "")
            actions["wp_grid"].setStatusTip(tr(why) if why else "")

        def has_btype(bt) -> bool:
            return any(b.btype == bt for b in boundaries)

        # v0.1.637 (D561) — nothing drawn, nothing to print: the preview
        # came out blank without a word
        drawn = bool(boundaries) or bool(self.project.annotations.ordered())
        for key in ("print", "print_preview"):
            if key in actions:
                gate(actions[key], drawn, tr(
                    "There is nothing to print: draw or open a model first."))

        # Tension Crack: max one
        has_tc = has_btype(BoundaryType.TENSION_CRACK)
        # v0.1.444 (D402) -- ``gate`` for the entries that were greyed with
        # ``setEnabled`` and a tooltip: no menu shows a tooltip, so the entry
        # was grey without a word on the status bar (D289b). The tooltip's
        # own sentence, on one line: the bar shows one. These two came out
        # in the review: a model with a tension crack or a water table.
        one_crack = tr("Only one Tension Crack boundary is allowed.\n"
                       "Delete the existing one to add a new one.")
        if "add_crack" in actions:
            gate(actions["add_crack"],
                 boundary_refusal(self.project,
                                  BoundaryType.TENSION_CRACK) is None,
                 " ".join(one_crack.split()))
            # v0.1.321 (D300) — both branches through tr(); the conditional
            # hid them from the AST census.
            actions["add_crack"].setToolTip(
                one_crack if has_tc else tr("Add Tension Crack")
            )
        if "def_tension_crack" in actions:
            # v0.1.10: Define Tension Crack action stays always enabled.
            # If there's no TC boundary, the handler shows an info dialog.
            # This avoids a stale-disabled-state bug seen in v0.1.9 where
            # a project listener race could leave the action greyed out
            # even after a TC boundary was added.
            actions["def_tension_crack"].setEnabled(True)
            actions["def_tension_crack"].setToolTip(
                tr("Define Tension Crack hydraulic properties")
                if has_tc else
                tr("Define Tension Crack hydraulic properties\n"
                   "(add a Tension Crack boundary first via "
                   "Boundaries → Add Tension Crack)")
            )

        # Water Table: max one
        if "add_wt" in actions:
            has_wt = boundary_refusal(
                self.project, BoundaryType.WATER_TABLE) is not None
            one_wt = tr("Only one Water Table is allowed.")
            gate(actions["add_wt"], not has_wt, one_wt)    # v0.1.444
            actions["add_wt"].setToolTip(
                one_wt if has_wt else tr("Add Water Table")
            )

        # Drawdown Line: requires Rapid Drawdown enabled
        rapid_drawdown = getattr(
            self.project.settings.groundwater, "rapid_drawdown", False
        )
        if "add_drawdown" in actions:
            dd_refusal = boundary_refusal(self.project, BoundaryType.DRAWDOWN)
            has_dd = has_btype(BoundaryType.DRAWDOWN)
            actions["add_drawdown"].setEnabled(dd_refusal is None)
            # v0.1.294 (D289b) — the reason through tr(), and as status
            # tip too, which the menus show (DisabledReasonFilter)
            reason = ""
            if not rapid_drawdown:
                reason = tr("Drawdown Line is only available when Project "
                            "Settings > Groundwater > Advanced > Rapid "
                            "Drawdown is enabled.")
                actions["add_drawdown"].setToolTip(reason)
            elif has_dd:
                reason = tr("Only one Drawdown Line is allowed.")
                actions["add_drawdown"].setToolTip(reason)
            else:
                actions["add_drawdown"].setToolTip(tr("Add Drawdown Line"))
            actions["add_drawdown"].setStatusTip(
                "" if dd_refusal is None else reason)

        # v0.1.70 — the sweep needs the same analysis enabled, but NOT a
        # drawn line: it supplies its own levels, and a project without a
        # drawdown line is exactly the one whose user has only ever seen
        # the total-drawdown answer.
        if "drawdown_sweep" in actions:
            actions["drawdown_sweep"].setEnabled(rapid_drawdown)
            # v0.1.294 (D289b) — the reason through tr(), and as status tip
            sweep_reason = tr("Drawdown Level Sweep is only available when "
                              "Project Settings > Groundwater > Advanced > "
                              "Rapid Drawdown is enabled.")
            actions["drawdown_sweep"].setToolTip(
                tr("Search at a range of reservoir levels. The total "
                   "drawdown is not always the critical one.")
                if rapid_drawdown else sweep_reason
            )
            actions["drawdown_sweep"].setStatusTip(
                "" if rapid_drawdown else sweep_reason)

        # v0.1.12 — Greying-out grid actions when the current search
        # method does NOT use a centre grid (Slope/Auto Refine/Block/
        # Path/SA). The actions stay visible so the user always sees
        # them in the menu/toolbar; only their interactivity is
        # disabled (the reference's convention).
        try:
            uses_grid = self.project.settings.search.uses_grid()
        except Exception:  # noqa: BLE001
            uses_grid = True
        # v0.1.444 (D402, N1) -- greyed with ``gate``, as the polylines' two
        # since v0.1.427 and for the same reason as the two above.
        no_grid = tr("The current Search Method does not use a\n"
                     "slip-circle centre grid.\n"
                     "Switch to Surface Options → Grid Search to\n"
                     "use this action.")
        for key in ("auto_grid", "add_grid"):
            if key in actions:
                gate(actions[key], uses_grid, " ".join(no_grid.split()))
                if uses_grid:
                    actions[key].setToolTip(
                        tr("Auto-generate the slip-circle search grid")
                        if key == "auto_grid"
                        # v0.1.432 (D399) -- the other branch skipped tr():
                        # the census read only a literal, not an IfExp
                        else tr("Define a slip-circle search grid manually")
                    )
                else:
                    actions[key].setToolTip(no_grid)

        # v0.1.17 — the Block Search object action is only meaningful
        # for the Block Search method. Enable it when Block Search is
        # selected; grey it out otherwise (the reference's convention:
        # the action stays visible).
        try:
            is_block = (self.project.settings.search.search_method
                        == "block")
        except Exception:  # noqa: BLE001
            is_block = False
        # v0.1.157 (D58) — the two hand-drawn-surface actions follow the
        # Surface Type, which is what the reference does: it offers Add
        # Surface (centre, radius) only while the type is Circular, because
        # one analysis carries one Surface Type and a circle cannot be
        # analysed by a non-circular run. Until now the action was
        # conditioned by nothing at all.
        try:
            from ogr_core.project.settings import SurfaceType
            is_circular = (self.project.settings.search.surface_type
                           == SurfaceType.CIRCULAR.value)
        except Exception:  # noqa: BLE001
            is_circular = True
        # v0.1.168 (D101) — the three-point action joins the tuple and
        # inherits both tooltip branches: it adds the same kind of object
        # to the same list, so a second sentence for the same precondition
        # is how a tooltip ends up contradicting the one beside it.
        # v0.1.444 (D402) -- and ``gate``: the reason on the status bar too
        circles_only = tr("Only available with Surface Options -> Surface "
                          "Type = Circular.")
        for key in ("surf_centre_radius", "surf_three_points", "surf_manage"):
            if key in actions:
                gate(actions[key], is_circular, circles_only)
                actions[key].setToolTip(
                    tr("Slip surfaces defined by hand, analysed in addition "
                       "to the search")
                    if is_circular else circles_only)
        # v0.1.427 (D357) — the polylines, the other way round: a polyline is
        # analysed only by a non-circular run, so its actions are greyed
        # under a circular one, as the circles' are under a non-circular one.
        # ``gate`` and not ``setEnabled``: a greyed menu entry says why on
        # the status bar, through its status tip (D289b), and no menu shows
        # a tooltip.
        for key in ("surf_polyline_add", "surf_polyline_manage"):
            if key in actions:
                gate(actions[key], not is_circular,
                     tr("Only available with Surface Options -> Surface "
                        "Type = Non-Circular."))
                actions[key].setToolTip(
                    tr("Only available with Surface Options -> Surface "
                       "Type = Non-Circular.")
                    if is_circular else
                    tr("Non-circular slip surfaces drawn by hand, analysed "
                       "in addition to the search"))
        # v0.1.465 (D357) -- the data of Sarma's method per vertex: a
        # non-circular run and a polyline to give them to
        # v0.1.469 -- and the angle tool's two actions, on the same terms
        has_polyline = bool(getattr(self.project, "user_polylines", None))
        for key in ("surf_polyline_sarma", "surf_polyline_sarma_set",
                    "surf_polyline_sarma_remove"):
            if key in actions:
                gate(actions[key], not is_circular and has_polyline,
                     tr("Only available with Surface Options -> Surface "
                        "Type = Non-Circular.") if is_circular else
                     tr("Draw a non-circular surface first (Surfaces -> Add "
                        "Non-Circular Surface)."))
        # v0.1.232 (D109) - the four Block Search objects, one precondition.
        block_tips = {
            "block_object": tr(
                "Add a Block Search object (search window) on the model"),
            "block_line": tr(
                "Add a Block Search line: every trial surface gets one "
                "vertex at a random place along it"),
            "block_point": tr(
                "Add a Block Search point: every trial surface passes "
                "through it"),
            "block_polyline": tr(
                "Add a Block Search polyline: every trial surface follows "
                "it between two points generated on it"),
        }
        block_allowed = boundary_refusal(
            self.project, BoundaryType.BLOCK_SEARCH_OBJECT) is None
        for key, tip in block_tips.items():
            if key not in actions:
                continue
            actions[key].setEnabled(block_allowed)
            # v0.1.166 (D102) - the DISABLED branch is the one almost
            # every user sees, because Block Search is not the default
            # method, and it was the one still naming "Add Surface" and
            # still outside tr(). A tooltip contradicting the label it
            # describes is the same defect one step down.
            block_reason = tr(
                "Block Search objects are only available with the "
                "Block Search method. Set Surface Options -> Surface "
                "Type = Non-Circular, Search Method = Block Search.")
            actions[key].setToolTip(tip if is_block else block_reason)
            # v0.1.294 (D289b) — as status tip too, while disabled
            actions[key].setStatusTip("" if block_allowed else block_reason)

    # ----- v0.1.7: Loadings (interactive in v0.1.8) ------------------
    def act_add_distributed_load(self) -> None:
        """Add a Distributed Load along a boundary segment.

        v0.1.8 flow:
          1. Open the DistributedLoadDialog to specify magnitude /
             orientation / distribution.
          2. Activate ADD_DISTRIBUTED_LOAD tool mode.
          3. User clicks two points on the canvas (snapped to boundaries).
          4. Canvas emits segment_picked → handler creates the load.
        """
        from .dialogs.load_dialogs import DistributedLoadDialog

        dlg = DistributedLoadDialog(
            parent=self,
            design_standard=self.project.settings.design_standard.enabled)
        if not dlg.exec():
            return

        # Capture properties for the next click
        self._pending_dist_load = {
            "magnitude_1": dlg.magnitude_1(),
            "magnitude_2": dlg.magnitude_2(),
            "orientation": dlg.orientation(),
            "angle_deg": dlg.angle_deg(),
            "distribution": dlg.distribution(),
            # v0.1.75 — the checkbox has been on this dialog since
            # the load dialogs were written, and ``excess_pp()`` was
            # never called by anyone: the model field did not exist,
            # so the tick went nowhere.
            "creates_excess_pore_pressure": dlg.excess_pp(),
            # v0.1.243 (D226b) — what a design standard factors it by.
            "action": dlg.action(),
        }
        self.canvas.set_tool_mode(ToolMode.ADD_DISTRIBUTED_LOAD)
        self.ogr_status.showMessage(
            tr("Click the start point of the load on a boundary, "
               "then the end point. Esc to cancel."), 8000,
        )

    @undo_step("Set load")
    def _on_dist_load_segment_picked(
        self, sx: float, sy: float, ex: float, ey: float,
    ) -> None:
        if not getattr(self, "_pending_dist_load", None):
            return
        params = self._pending_dist_load
        self._pending_dist_load = None
        from ogr_core.geometry import Vertex as _V
        from ogr_core.loads import DistributedLoad, LoadAction
        load = DistributedLoad(
            start=_V(sx, sy),
            end=_V(ex, ey),
            magnitude_1=params["magnitude_1"],
            magnitude_2=params["magnitude_2"],
            orientation=params["orientation"],
            angle_deg=params["angle_deg"],
            distribution=params["distribution"],
            # v0.1.196 — the tick was captured above and then dropped
            # here, so every NEW load had it off whatever the dialog said;
            # only Modify ever wrote it (spec 008, F2).
            creates_excess_pore_pressure=bool(
                params.get("creates_excess_pore_pressure", False)),
            # v0.1.436 (D415) -- the core's rule (the agent's too); the
            # window shows it by the load's magnitude now (labels.load_label)
            name=default_load_name("distributed", params["magnitude_1"]),
            action=params.get("action", LoadAction.VARIABLE),
        )
        self.project.distributed_loads.append(load)
        self.project.is_dirty = True
        self.project._notify("loads_changed")
        self.canvas.set_tool_mode(ToolMode.SELECT)
        self.canvas.refresh()
        self.ogr_status.showMessage(
            tr('Distributed Load added: {0:.1f} kN/m² between '
               '({1:.2f},{2:.2f}) and ({3:.2f},{4:.2f})').format(
                params['magnitude_1'], sx, sy, ex, ey), 4000,
        )

    def act_add_line_load(self) -> None:
        """Add a Line Load (force per unit out-of-plane length at a point).

        v0.1.8 flow: dialog → click on canvas → load placed.
        """
        from .dialogs.load_dialogs import LineLoadDialog

        dlg = LineLoadDialog(
            parent=self,
            design_standard=self.project.settings.design_standard.enabled)
        if not dlg.exec():
            return

        self._pending_line_load = {
            "magnitude": dlg.magnitude_1(),
            "orientation": dlg.orientation(),
            "angle_deg": dlg.angle_deg(),
            "creates_excess_pore_pressure": dlg.excess_pp(),
            "action": dlg.action(),
        }
        try:
            self.canvas.point_picked.disconnect(self._on_line_load_point_picked)
        except (TypeError, RuntimeError):
            pass
        self.canvas.point_picked.connect(self._on_line_load_point_picked)
        self.canvas.set_tool_mode(ToolMode.ADD_LINE_LOAD)
        self.ogr_status.showMessage(
            tr("Click on a boundary to place the line load. Esc to cancel."), 6000,
        )

    @undo_step("Set seismic load")
    def act_seismic_load(self) -> None:
        """Open the Seismic Load dialog (pseudo-static k_h / k_v)."""
        from .dialogs.seismic_dialog import SeismicLoadDialog
        dlg = SeismicLoadDialog(self.project.seismic, self)
        if dlg.exec():
            dlg.apply()
            self.project.is_dirty = True
            self.project._notify("seismic_changed")
            s = self.project.seismic
            if s.enabled:
                self.ogr_status.showMessage(
                    tr('Seismic load: k_h = {0:+.3f}, k_v = {1:+.3f}').format(s.kh, s.kv), 4000,
                )
            else:
                self.ogr_status.showMessage(tr("Seismic load disabled"), 3000)

    @undo_step("Seismic records")
    def act_seismic_records(self) -> None:
        """Open the Seismic Records dialog (v0.1.127).

        The records are project data, like materials: defined here, chosen
        on the Seismic page of Project Settings.
        """
        from .dialogs.seismic_records_dialog import SeismicRecordsDialog
        dlg = SeismicRecordsDialog(self.project, self)
        if dlg.exec():
            dlg.apply()
            self.project.is_dirty = True
            self.project._notify("seismic_changed")
            n = len(self.project.seismic_records)
            self.ogr_status.showMessage(
                tr('Seismic records: {0}').format(n), 4000)

    @undo_step("Delete loads")
    def act_delete_load(self) -> None:
        """Delete a load via a list dialog (also available via right-click).

        Opens a list of all loads in the project, the user picks one
        or more (multi-select), they are deleted.
        """
        from ogr_gui.labels import load_orientation_label
        loads_listing: list[tuple[str, int, str]] = []
        for i, ld in enumerate(self.project.distributed_loads):
            loads_listing.append((
                "distributed", i,
                tr("Distributed: {0:.1f} kN/m² ({1:.1f}, {2:.1f}) → "
                   "({3:.1f}, {4:.1f})  [{5}]").format(
                    ld.magnitude_1, ld.start.x, ld.start.y, ld.end.x,
                    ld.end.y, load_orientation_label(ld.orientation)),
            ))
        for i, ld in enumerate(self.project.line_loads):
            loads_listing.append((
                "line", i,
                tr("Line: {0:.1f} kN/m at ({1:.1f}, {2:.1f})  [{3}]").format(
                    ld.magnitude, ld.point.x, ld.point.y,
                    load_orientation_label(ld.orientation)),
            ))
        if not loads_listing:
            QMessageBox.information(
                self, tr("Delete Load"), tr("No loads in the project."),
            )
            return

        from PySide6.QtWidgets import (
            QDialog, QDialogButtonBox, QListWidget,
            QListWidgetItem, QVBoxLayout, QLabel,
        )
        dlg = QDialog(self)
        dlg.setWindowTitle(tr("Delete Load"))
        v = QVBoxLayout(dlg)
        v.addWidget(QLabel(tr("Select one or more loads to delete:")))
        listw = QListWidget()
        listw.setSelectionMode(QListWidget.MultiSelection)
        for kind, idx, label in loads_listing:
            item = QListWidgetItem(label)
            item.setData(Qt.UserRole, (kind, idx))
            listw.addItem(item)
        v.addWidget(listw)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        v.addWidget(bb)
        dlg.resize(520, 360)
        if dlg.exec() != QDialog.Accepted:
            return

        targets: list[tuple[str, int]] = [
            listw.item(i).data(Qt.UserRole)
            for i in range(listw.count())
            if listw.item(i).isSelected()
        ]
        if not targets:
            return
        # Sort descending so popping doesn't shift earlier indices
        targets.sort(key=lambda kv: (kv[0], -kv[1]))

        n_dist = n_line = 0
        for kind, idx in targets:
            if kind == "distributed" and 0 <= idx < len(self.project.distributed_loads):
                self.project.distributed_loads.pop(idx)
                n_dist += 1
            elif kind == "line" and 0 <= idx < len(self.project.line_loads):
                self.project.line_loads.pop(idx)
                n_line += 1
        self.project.is_dirty = True
        self.project._notify("loads_changed")
        self.canvas.refresh()
        self.ogr_status.showMessage(
            tr('Deleted {0} distributed + {1} line loads.').format(n_dist, n_line), 4000,
        )

    def _on_load_action(self, action: str, kind: str, idx: int) -> None:
        """Handle right-click context menu on loads (Modify / Delete), as
        one undo step (v0.1.304, D292)."""
        self._model_step(
            "Delete loads" if action == "delete" else "Set load",
            lambda: self._apply_load_action(action, kind, idx))

    def _apply_load_action(self, action: str, kind: str, idx: int) -> None:
        """The edit of ``_on_load_action``."""
        if action == "delete":
            if kind == "distributed" and 0 <= idx < len(self.project.distributed_loads):
                load = self.project.distributed_loads.pop(idx)
                self.project.is_dirty = True
                self.project._notify("loads_changed")
                self.canvas.refresh()
                self.ogr_status.showMessage(
                    tr('Deleted Distributed Load: {0:.1f} kN/m²').format(load.magnitude_1), 3000,
                )
            elif kind == "line" and 0 <= idx < len(self.project.line_loads):
                load = self.project.line_loads.pop(idx)
                self.project.is_dirty = True
                self.project._notify("loads_changed")
                self.canvas.refresh()
                self.ogr_status.showMessage(
                    tr('Deleted Line Load: {0:.1f} kN/m').format(load.magnitude), 3000,
                )
        elif action == "modify":
            if kind == "distributed" and 0 <= idx < len(self.project.distributed_loads):
                from .dialogs.load_dialogs import DistributedLoadDialog
                load = self.project.distributed_loads[idx]
                dlg = DistributedLoadDialog(
                    existing=load, parent=self,
                    design_standard=(
                        self.project.settings.design_standard.enabled))
                if dlg.exec():
                    load.magnitude_1 = dlg.magnitude_1()
                    load.magnitude_2 = dlg.magnitude_2()
                    load.orientation = dlg.orientation()
                    load.angle_deg = dlg.angle_deg()
                    load.distribution = dlg.distribution()
                    load.creates_excess_pore_pressure = dlg.excess_pp()
                    load.action = dlg.action()
                    self.project.is_dirty = True
                    self.project._notify("loads_changed")
                    self.canvas.refresh()
            elif kind == "line" and 0 <= idx < len(self.project.line_loads):
                from .dialogs.load_dialogs import LineLoadDialog
                load = self.project.line_loads[idx]
                dlg = LineLoadDialog(
                    existing=load, parent=self,
                    design_standard=(
                        self.project.settings.design_standard.enabled))
                if dlg.exec():
                    load.magnitude = dlg.magnitude_1()
                    load.orientation = dlg.orientation()
                    load.angle_deg = dlg.angle_deg()
                    load.creates_excess_pore_pressure = dlg.excess_pp()
                    load.action = dlg.action()
                    self.project.is_dirty = True
                    self.project._notify("loads_changed")
                    self.canvas.refresh()

    @undo_step("Set load")
    def _on_line_load_point_picked(self, x: float, y: float) -> None:
        try:
            self.canvas.point_picked.disconnect(self._on_line_load_point_picked)
        except (TypeError, RuntimeError):
            pass
        if not getattr(self, "_pending_line_load", None):
            return
        params = self._pending_line_load
        self._pending_line_load = None
        from ogr_core.geometry import Vertex as _V
        from ogr_core.loads import LineLoad, LoadAction
        load = LineLoad(
            point=_V(x, y),
            magnitude=params["magnitude"],
            orientation=params["orientation"],
            angle_deg=params["angle_deg"],
            # v0.1.196 — same drop as the distributed load above.
            creates_excess_pore_pressure=bool(
                params.get("creates_excess_pore_pressure", False)),
            name=default_load_name("line", params["magnitude"]),
            action=params.get("action", LoadAction.VARIABLE),
        )
        # v0.1.199 — normal (or at an angle) to the boundary means to the
        # GROUND SURFACE at the point; off it there is no such direction,
        # and the analysis would refuse the load. Said now, not added.
        from ogr_core.loads.loads import BOUNDARY_RELATIVE
        if load.orientation in BOUNDARY_RELATIVE:
            from ogr_core.loads.loads import line_load_direction
            try:
                line_load_direction(self.project, load)
            except ValueError:
                self.canvas.set_tool_mode(ToolMode.SELECT)
                self.ogr_status.showMessage(tr(
                    "A load normal or at an angle to the boundary must sit "
                    "on the ground surface; (%.2f, %.2f) is not on it, so "
                    "the load was not added.") % (x, y), 8000)
                return
        self.project.line_loads.append(load)
        self.project.is_dirty = True
        self.project._notify("loads_changed")
        self.canvas.set_tool_mode(ToolMode.SELECT)
        self.canvas.refresh()
        self.ogr_status.showMessage(
            tr('Line Load added at ({0:.2f}, {1:.2f}): {2:.1f} kN/m').format(
                x, y, params['magnitude']), 4000,
        )

    @undo_step("Set tension crack")
    def act_define_tension_crack(self) -> None:
        """Open the Define Tension Crack dialog.

        The reference's rule: this option only makes sense if a Tension
        Crack
        boundary exists. Otherwise show an informational message.
        """
        has_tc = any(
            b.btype == BoundaryType.TENSION_CRACK
            for b in self.project.boundaries
        )
        if not has_tc:
            QMessageBox.information(
                self, tr("Define Tension Crack"),
                tr("No Tension Crack boundary in the project.\n\n"
                   "Add one first via Boundaries → Add Tension Crack.")
            )
            return
        from .dialogs.tension_crack_dialog import DefineTensionCrackDialog
        dlg = DefineTensionCrackDialog(self.project, self)
        if dlg.exec():
            self.project.tension_crack_properties = dlg.result_properties()
            self.project.is_dirty = True
            self.project._notify("tension_crack_changed")
            # v0.1.432 (D399) -- the mode as the dialog names it: the stored
            # identifier showed («Grieta de tracción: percent_filled»)
            from .labels import water_level_mode_label
            self.ogr_status.showMessage(
                tr('Tension Crack: {0}').format(water_level_mode_label(
                    self.project.tension_crack_properties.mode)),
                3000,
            )

    def act_open_assign_panel(self) -> None:
        """Open the floating Assign Materials panel, or go back to it.

        Pick a material on the panel's list, then click on any region of
        the canvas to paint it. The panel stays open until closed.
        """
        if not self.project.materials:
            QMessageBox.information(
                self, tr("Assign Materials"),
                tr("No materials defined yet.\n"
                   "Use Properties → Define Materials… first.")
            )
            return
        if self.assign_panel is not None and self.assign_panel.isVisible():
            self.assign_panel.raise_()
        else:
            self._new_assign_panel()
        # v0.1.632 -- also for the panel already open: after Esc this entry
        # only raised it, and the click on a region did nothing
        self.canvas.set_tool_mode(ToolMode.ASSIGN_MATERIAL)
        self.ogr_status.showMessage(
            tr("Pick a material, then click a region on the canvas to paint it."),
            5000,
        )

    def _new_assign_panel(self) -> None:
        self.assign_panel = AssignMaterialsPanel(self.project.materials, self)
        self.addDockWidget(Qt.RightDockWidgetArea, self.assign_panel)
        self.assign_panel.material_selected.connect(
            self._on_assign_material_selected
        )
        self.assign_panel.closed_by_user.connect(self._on_assign_panel_closed)
        # the material it opens on is the active one from the first click
        self.assign_panel.announce_selection()
        self.assign_panel.setFloating(True)
        self.assign_panel.resize(260, 340)
        self.assign_panel.show()

    def _on_assign_material_selected(self, material_id: str) -> None:
        """A row of the panel: what the next click paints with. Picking one
        is asking to paint, so it leaves whatever tool was on."""
        self._assign_active_material_id = material_id
        if self.canvas.tool_mode != ToolMode.ASSIGN_MATERIAL:
            self.canvas.set_tool_mode(ToolMode.ASSIGN_MATERIAL)

    def refresh_assign_panel(self) -> None:
        """The Assign panel's list, again the materials of the project
        (v0.1.633). It was written when the panel opened and nothing else
        touched it: a material defined after was not there, and with another
        project open it went on offering those of the previous one."""
        if self.assign_panel is not None:
            self.assign_panel.set_materials(self.project.materials,
                                            self._assign_active_material_id)

    def _sync_assign_panel(self, mode) -> None:
        """The panel says whether a click paints (v0.1.632)."""
        if self.assign_panel is not None:
            self.assign_panel.set_painting(mode == ToolMode.ASSIGN_MATERIAL)

    def _on_assign_panel_closed(self) -> None:
        self.assign_panel = None
        self._assign_active_material_id = None
        if self.canvas.tool_mode == ToolMode.ASSIGN_MATERIAL:
            self.canvas.set_tool_mode(ToolMode.SELECT)

    def _on_canvas_assign_click(self, x: float, y: float) -> None:
        """Click in ASSIGN_MATERIAL mode — paint the region under cursor.

        v0.1.6: uses the click-record system the reference describes. The click is
        recorded as a RegionAssignment on the project; every future
        refresh re-localises the click into whatever region currently
        contains (x, y). This means the assignment survives boundary
        edits.
        """
        if self._assign_active_material_id is None:
            self.ogr_status.showMessage(
                tr("Pick a material in the Assign panel first."), 3000
            )
            return
        if self.project.external_boundary() is None:
            self.ogr_status.showMessage(
                tr("Draw the External Boundary first."), 3000
            )
            return
        mid = self._assign_active_material_id
        if mid == "":
            self._unassign_region_at(x, y)
            return
        mat = self.project.material_by_id(mid)
        # v0.1.435 (D413, the owner's decision in its review) -- an id the
        # Assign panel kept after the material was deleted is refused: the
        # click painted the region with a material that does not exist (a
        # surface through it cannot be analysed) and announced it, as
        # «(none)», which was English inside a translated sentence
        if mat is None:
            self.ogr_status.showMessage(
                tr("The material picked in the Assign panel no longer "
                   "exists: pick another."), 3000)
            return
        cmd = PaintRegionCommand(x=x, y=y, material_id=mid)
        cmd.execute(self.project)
        # announced, and an undo step, only when it painted: a click outside
        # every region did nothing and said «Painted region»
        if cmd._prev_state is None:
            self.ogr_status.showMessage(
                tr("The click is outside every region: nothing was "
                   "painted."), 3000)
            return
        self.command_stack.record(cmd)
        self.ogr_status.showMessage(
            tr("Painted region with '{0}'.").format(mat.name), 2000)

    def _unassign_region_at(self, x: float, y: float) -> None:
        """The panel's «(None — unassign)», clicked on a region (v0.1.632):
        the row was read as «no material picked» and unassigned nothing."""
        from ogr_api.region_unassign import (NOTHING, OUTSIDE,
                                             unassign_region_at)
        outcome = self._model_step(
            "Remove material assignment",
            lambda: unassign_region_at(self.project, x, y))
        if outcome == OUTSIDE:
            text = tr("The click is outside every region: nothing was "
                      "changed.")
        else:
            # a region with none takes the first: which one is the point,
            # so it goes early, where a narrow status bar does not cut it
            first = (self.project.materials[0].name
                     if self.project.materials else tr("(no materials defined)"))
            text = (tr("It had no assignment: it takes '{0}', the first of "
                       "the list.")
                    if outcome == NOTHING else
                    tr("Assignment removed: it takes '{0}', the first of "
                       "the list.")).format(first)
        self.ogr_status.showMessage(text, 4000)

    # ==================================================================
    # Window
    # ==================================================================
    def act_terminal(self, checked: bool) -> None:
        self.terminal_dock.setVisible(checked)
        if checked:
            self.terminal_dock.raise_()
            self.terminal_dock.terminal.setFocus()

    # ==================================================================
    # Help
    # ==================================================================
    def act_help(self) -> None:
        """Help Topics (F1): the online documentation, in the language of
        the interface.

        v0.1.250 — it was a modal box with a repository address. See
        :mod:`ogr_gui.documentation` for why opening the browser is not the
        network call AGENTS.md forbids.
        """
        from .documentation import open_documentation
        open_documentation(self)

    def act_about(self) -> None:
        AboutDialog(self).exec()

    # ==================================================================
    # Status-bar toggles
    # ==================================================================
    def _on_snap_toggle(self, on: bool) -> None:
        self.canvas.snap_settings.snap = on

    def _on_grid_toggle(self, on: bool) -> None:
        self.canvas.set_grid_visible(on)
        self._actions["grid_toggle"].setChecked(on)

    def _on_ortho_toggle(self, on: bool) -> None:
        self.canvas.snap_settings.ortho = on

    def _on_osnap_toggle(self, on: bool) -> None:
        self.canvas.snap_settings.osnap = on

    def _on_manual_coords(self, x: float, y: float) -> None:
        """Status-bar x,y input was submitted. Add the point if a
        drawing tool is active; otherwise show a helpful message."""
        added = self.canvas.add_manual_point(x, y)
        if added:
            self.ogr_status.showMessage(
                tr('Added vertex ({0:+.3f}, {1:+.3f})').format(x, y), 2000
            )
        else:
            self.ogr_status.showMessage(
                tr("Activate a boundary drawing tool first (Ctrl+1 … Ctrl+6)."),
                3000,
            )

    # ==================================================================
    # Language & theme
    # ==================================================================
    def _apply_language(self, code: str) -> None:
        """v0.1.289 (D290) — the choice is SAVED and applied at the next
        start (``ogr_gui.__main__.apply_saved_preferences``), by the owner's
        decision: the menus, toolbar and status bar take their texts once.
        It used to say «Restart the application to fully apply
        translations» and store nothing, so the restart came back in
        English. The notice is in the language just chosen."""
        from ogr_ui.qt_catalog import switch_qt_translator
        from .user_prefs import PREFERENCES
        set_language(code)
        PREFERENCES.save_language(code)
        # v0.1.329 (D327) — Qt's own texts too, BEFORE the notice: its
        # button, and the «Save first?» after it, were in the old language
        switch_qt_translator(QApplication.instance(), code)
        QMessageBox.information(
            self, tr("Language"),
            tr("Language changed. Restart OGR Slip2D to see the menus and "
               "toolbars in it."))

    def _apply_theme(self, name: str) -> None:
        from .user_prefs import PREFERENCES
        self.active_theme = name
        apply_theme(QApplication.instance(), name)
        self._retheme()
        # v0.1.289 (D290) — kept for the next start, like the language
        PREFERENCES.save_theme(name)

    def _retheme(self) -> None:
        """Redraw what this window keeps across a change of theme.

        v0.1.316 (D301). The palette and the sheet reach every widget at
        once, but an icon, a colour written into a widget's own style and
        the canvas are built once: the icons are built again (the theme
        emptied their caches) and the rest asks the theme again. A dialog
        is built each time it opens, so it needs nothing here.
        """
        for act in self._actions.values():
            key = act.property("ogr_icon_key")
            if key:
                act.setIcon(icon(key))
        self.ogr_status.retheme()
        self.canvas.retheme()
        for win in list(getattr(self, "interpret_windows", []) or []):
            try:
                win.retheme()
            except RuntimeError:            # closed, its C++ side gone
                pass

    # ==================================================================
    # v0.1.2 — Boundary editing handlers
    # ==================================================================
    def _on_boundary_drawn(self, boundary) -> None:
        """Canvas emitted a completed new boundary → persist it.

        Invariant: at most **one** External boundary in the project. If
        the user draws a new External while one exists, the old one is
        replaced atomically (Macro command = remove + add).

        v0.1.431 (D398) — the rule of the boundary's kind
        (``ogr_core.project.rules.boundary_refusal``) is asked again here,
        not only when its menu entry was enabled. A drawing now survives a
        redraw, and an undo or an agent's edit while it was drawn can have
        added the one boundary of its kind the model may hold: a second
        water table, which the engine would read without a word. It was
        reachable before too, with the edit before the first click. The
        External keeps its own rule, the replacement below.
        """
        if boundary.btype != BoundaryType.EXTERNAL:
            from ogr_core.project.rules import boundary_refusal
            refusal = boundary_refusal(self.project, boundary.btype)
            if refusal is not None:
                self.ogr_status.showMessage(
                    self._boundary_refusal_text(refusal) + " "
                    + tr("The boundary was not added."), 8000)
                return
        # Single-External enforcement
        if boundary.btype == BoundaryType.EXTERNAL:
            existing_ext_idx = next(
                (i for i, b in enumerate(self.project.boundaries)
                 if b.btype == BoundaryType.EXTERNAL),
                None,
            )
            if existing_ext_idx is not None:
                reply = QMessageBox.question(
                    self, tr("Replace External Boundary"),
                    tr("An External Boundary already exists. Replace it with "
                       "the new one?\n\n"
                       "(The old external will be removed; material boundaries "
                       "remain untouched.)"),
                    QMessageBox.Yes | QMessageBox.No,
                )
                if reply != QMessageBox.Yes:
                    self.ogr_status.showMessage(
                        tr("Drawing discarded (External already exists)."), 3000
                    )
                    return
                # Atomic replace via ReplaceBoundaryCommand
                self.command_stack.do(self.project, ReplaceBoundaryCommand(
                        index=existing_ext_idx, new_boundary=boundary
                    ))
                self.ogr_status.showMessage(
                    tr('External Boundary replaced with {0} vertices').format(
                        len(boundary.vertices)),
                    3000,
                )
                return

        # Default: just add
        self.command_stack.do(self.project, AddBoundaryCommand(boundary=boundary))
        # v0.1.432 (D399) -- by the label rule: the type's ENGLISH name,
        # «Añadido External Boundary con 6 vértices», after every drawing;
        # and the singular for a Block Search point, a boundary of one vertex
        from .labels import boundary_label
        label, n = boundary_label(boundary), len(boundary.vertices)
        self.ogr_status.showMessage(
            tr('Added {0} with 1 vertex').format(label) if n == 1 else
            tr('Added {0} with {1} vertices').format(label, n),
            3000,
        )
        # v0.1.97 — a water surface that is not assigned to any material
        # does nothing at all, and nothing on screen says so. The reference
        # closes that gap by opening the Assign panel right here.
        self._maybe_prompt_assign_water_surface(boundary)
        # v0.1.121 — and the same for a weak layer, whose strength is the
        # material it names.
        self._maybe_prompt_weak_layer_material(boundary)
        # v0.1.232 (D109) — a Block Search Polyline has two options of its
        # own, how each of its points is generated; they open as soon as it
        # is drawn, NOT modal, with the reference's default (anywhere along
        # the polyline) already chosen.
        self._maybe_open_block_polyline_options(boundary)

    @staticmethod
    def _boundary_refusal_text(refusal) -> str:
        """Why a boundary of its kind cannot be added, or converted, in the
        reader's language: the reason its greyed menu entry gives
        (``refresh_action_availability``), by the rule's code (v0.1.431).

        v0.1.455 (D410) -- also a conversion's refusals
        (``rules.conversion_refusal``) and a Block Search object's geometry
        (``rules.block_object_refusal``), whose sentences carry values (the
        vertices of a Line): the rest is said by ``note_text``, as
        ``apply_block_object_spec`` says them, which looks a coded sentence
        up by its template and any other by ``tr``."""
        code = getattr(refusal, "code", "")
        if code == "requires_rapid_drawdown":
            return tr("Drawdown Line is only available when Project "
                      "Settings > Groundwater > Advanced > Rapid "
                      "Drawdown is enabled.")
        if code == "requires_block_search":
            return tr("Block Search objects are only available with the "
                      "Block Search method. Set Surface Options -> Surface "
                      "Type = Non-Circular, Search Method = Block Search.")
        message = getattr(refusal, "message", "") or ""
        # v0.1.455 (D410) -- the External, which the window had never had to
        # say: Copy and Convert ask the rule since this version. (Its other
        # refusal, an open polyline, is said by its own sentence below:
        # ``rules.EXTERNAL_NOT_CLOSED`` has its Spanish entry.)
        if code == "single_instance" and "External boundary" in message:
            return tr("Only one External boundary is allowed.")
        if "Water Table" in message:
            return tr("Only one Water Table is allowed.")
        if "Tension Crack" in message:
            return tr("Only one Tension Crack boundary is allowed.\n"
                      "Delete the existing one to add a new one.").replace(
                          "\n", " ")
        if "Drawdown Line" in message:
            return tr("Only one Drawdown Line is allowed.")
        # v0.1.508 (D444) -- the polyline that crosses itself
        # (``rules.SELF_INTERSECTING``), in the agent's words
        # -- and v0.1.622 (D526) where, crossing or touching
        if code == "self_intersecting":
            from ogr_api.self_contact import refusal_text
            return refusal_text(refusal, tr)
        from .core_messages import note_text
        return note_text(message)

    def _maybe_open_block_polyline_options(self, boundary) -> None:
        """Open the Block Search Object dialog for a just-drawn object.

        For a Polyline always (its two point options, v0.1.232); and, since
        v0.1.233 (D99), for ANY Block Search object while Multiple Groups is
        on, because then every object needs its Group ID and this is where
        the reference assigns it.
        """
        from ogr_core.geometry import BlockObjectKind
        spec = getattr(boundary, "block_object", None)
        if boundary.btype != BoundaryType.BLOCK_SEARCH_OBJECT or spec is None:
            return
        grouped = bool(getattr(self.project.settings.search,
                               "block_multiple_groups", False))
        if spec.kind is not BlockObjectKind.POLYLINE and not grouped:
            return
        idx = next((i for i, b in enumerate(self.project.boundaries)
                    if b.id == boundary.id), None)
        if idx is not None:
            self._open_block_object_dialog(idx)

    def _open_block_object_dialog(self, bidx: int) -> None:
        """The Block Search Object dialog, NOT modal (v0.1.232, D109).

        Accepting it goes through ``_apply_block_object_dialog``, a bound
        method: a lambda here would capture the dialog, and a dialog held
        in a reference cycle is what the garbage collector destroyed from
        the wrong thread in the segfault of v0.1.230.
        """
        from .dialogs import BlockObjectDialog
        if not (0 <= bidx < len(self.project.boundaries)):
            return
        previous = getattr(self, "_block_object_dialog", None)
        if previous is not None:
            previous.close()
        dlg = BlockObjectDialog(
            self.project.boundaries[bidx], self,
            multiple_groups=bool(getattr(self.project.settings.search,
                                         "block_multiple_groups", False)))
        dlg.accepted.connect(self._apply_block_object_dialog)
        self._block_object_dialog = dlg
        dlg.show()

    def _apply_block_object_dialog(self) -> None:
        dlg = getattr(self, "_block_object_dialog", None)
        if dlg is not None:
            self.apply_block_object_spec(dlg.boundary_id(), dlg.spec())

    def apply_block_object_spec(self, boundary_id: str, spec) -> bool:
        """Store ``spec`` on the Block Search object ``boundary_id``.

        Undoable, and refused — with the rule's reason in the status bar —
        if the object's geometry cannot be that kind or take those options
        (``rules.block_object_refusal``). Returns whether it was stored.
        """
        from copy import deepcopy

        from ogr_core.project.rules import block_object_refusal
        idx = next((i for i, b in enumerate(self.project.boundaries)
                    if b.id == boundary_id), None)
        if idx is None:
            return False
        new_b = deepcopy(self.project.boundaries[idx])
        new_b.block_object = spec
        why = block_object_refusal(new_b)
        if why is not None:
            from .core_messages import note_text
            self.ogr_status.showMessage(note_text(why.message), 8000)
            return False
        self.command_stack.do(
            self.project, ReplaceBoundaryCommand(index=idx, new_boundary=new_b))
        return True

    def _on_boundary_clicked(self, index: int) -> None:
        """Canvas hit-tested a boundary while a pick-based tool is active."""
        mode = self.canvas.tool_mode
        if mode == ToolMode.DELETE_BOUNDARY:
            self._do_delete_boundary(index)
        elif mode == ToolMode.COPY_BOUNDARY:
            self._do_copy_boundary(index)
        elif mode == ToolMode.CONVERT_BOUNDARY:
            self._do_convert_boundary(index)
        elif mode == ToolMode.ASSIGN_MATERIAL:
            self._do_assign_material(index)
        elif mode == ToolMode.MOVE_BOUNDARY:
            # Move by dx/dy input (simple for now)
            from PySide6.QtWidgets import QInputDialog
            dx, ok = ask_number(
                self, tr("Move Boundary"), "ΔX (m):", 0.0, -1e6, 1e6, 3
            )
            if not ok:
                return
            dy, ok = ask_number(
                self, tr("Move Boundary"), "ΔY (m):", 0.0, -1e6, 1e6, 3
            )
            if not ok:
                return
            self._do_move_boundary(index, dx, dy)

    # --- primitive boundary ops --------------------------------------
    def _surface_in_use(self, b) -> bool:
        """Say so, and answer True, when ``b`` is an anisotropic surface a
        joint of a Generalized Anisotropic material reads (v0.1.249, D231b:
        ``rules.surface_in_use_refusal``); it is not deleted."""
        from ogr_core.project.rules import surface_in_use_refusal
        why = surface_in_use_refusal(self.project, b.id)
        if why is None:
            return False
        self.ogr_status.showMessage(
            tr("This anisotropic surface is read by the joints of a "
               "Generalized Anisotropic material: change them first."),
            6000)
        return True

    def _do_delete_boundary(self, index: int) -> None:
        if 0 <= index < len(self.project.boundaries):
            b = self.project.boundaries[index]
            if self._surface_in_use(b):
                return
            # v0.1.7: RemoveBoundaryCommand takes the Boundary object
            # itself so undo can re-insert the exact same instance.
            # v0.1.507 (D443) -- in the same undo step, the core's rule for
            # the links of the materials (``unlink_on_removal``), which the
            # agent asks too: until now the window left them pointing at a
            # boundary that was gone. First, while the boundary is there (a
            # material reading it by the fallback is found through it).
            from ogr_core.project.commands import MacroCommand, SnapshotCommand
            from ogr_core.project.rules import unlink_on_removal
            links = SnapshotCommand(
                "Remove Boundary",
                lambda project, _id=b.id: unlink_on_removal(project, _id),
                attrs=("materials",))
            self.command_stack.do(self.project, MacroCommand(
                children=[links, RemoveBoundaryCommand(boundary=b)],
                description="Remove Boundary"))
            # v0.1.432 (D399) -- the label, not the stored English name
            said = tr('Deleted {0}').format(self._boundary_label(b))
            self.ogr_status.showMessage(
                self._with_link_notes(said, links.result), 8000
                if links.result else 2000)

    def _do_copy_boundary(self, index: int) -> None:
        if 0 <= index < len(self.project.boundaries):
            from ogr_core.geometry.transforms import copy_boundary
            from ogr_core.project.rules import boundary_refusal
            orig = self.project.boundaries[index]
            # v0.1.455 (D410) -- the rule of its type, as at the end of a
            # drawing (D398) and as the agent's copy: copying the demo's water
            # table left two, which the engine reads the higher of, and
            # copying its External left two, the second read by nothing
            refusal = boundary_refusal(self.project, orig.btype)
            if refusal is not None:
                self.ogr_status.showMessage(
                    self._boundary_refusal_text(refusal) + " "
                    + tr("The boundary was not added."), 8000)
                return
            # Offset slightly so it's visible. v0.1.456 (D425) -- the core's
            # copy, as the agent's: until now only Boundary.id was renewed, and
            # the copy kept the original's Polyline.id
            new_b = copy_boundary(orig, 2.0, 2.0)
            self.command_stack.do(self.project, AddBoundaryCommand(boundary=new_b))
            self.ogr_status.showMessage(
                tr('Copied {0}').format(self._boundary_label(orig)), 2000)

    def _do_move_boundary(self, index: int, dx: float, dy: float) -> None:
        if 0 <= index < len(self.project.boundaries):
            from ogr_core.geometry import translate as g_translate
            orig = self.project.boundaries[index]
            new_b = g_translate(orig, dx, dy)
            new_b.id = orig.id
            self.command_stack.do(self.project, ReplaceBoundaryCommand(index=index, new_boundary=new_b))
            self.ogr_status.showMessage(
                tr('Moved {0} by ({1:.2f}, {2:.2f})').format(
                    self._boundary_label(orig), dx, dy), 2000
            )

    def _do_convert_boundary(self, index: int) -> None:
        if not (0 <= index < len(self.project.boundaries)):
            return
        orig = self.project.boundaries[index]
        dlg = ConvertBoundaryDialog(orig.btype, self)
        if dlg.exec():
            self._apply_conversion(orig, dlg.new_type())

    def _apply_conversion(self, orig, new_type) -> None:
        """Convert ``orig`` to ``new_type``, or say why not (v0.1.455, D410).

        The one step after the Convert Boundary dialog, from the Edit menu
        and from the boundary's context menu: until this version the context
        menu copied the boundary and changed its type alone, so a lens made
        a water table kept its name, its closed ring, its material and its
        colour, while the menu went through ``convert_boundary``. Neither
        asked the rule of the new type. Now both ask
        ``rules.conversion_refusal`` (the agent's ``change_type``) and, for
        a Block Search object, ``rules.block_object_refusal`` of the
        converted boundary, as the agent does after every edit.

        ``orig`` is the boundary the dialog was opened for, found again when
        the dialog closes, and the conversion is of what is in the model
        THEN: an agent can edit the model while the modal dialog runs, and
        its edits replace the boundary by another object with the same id
        (the review of 0.1.455: the first draft looked it up by identity
        alone, and after an agent's move pressing OK did nothing and said
        nothing). By identity first, so of two boundaries sharing an id
        (only a hand-edited file has them) the one picked is converted
        (its second review), and by the id if that object is gone. If it is
        no longer in the model, the bar says so.

        A conversion that changes nothing (a water table into a water
        table, its name and colour its own) records no undo step, as an
        agent's edit records none (``SnapshotCommand.changed``) and as D292
        took the empty steps out of a vertex drag.
        """
        from ogr_core.project.rules import (block_object_refusal,
                                            conversion_refusal)
        index = next((i for i, b in enumerate(self.project.boundaries)
                      if b is orig), None)
        if index is None:
            index = next((i for i, b in enumerate(self.project.boundaries)
                          if b.id == orig.id), None)
        if index is None:
            self.ogr_status.showMessage(
                tr("The boundary is no longer in the model: nothing was "
                   "converted."), 8000)
            return
        current = self.project.boundaries[index]
        refusal = conversion_refusal(self.project, current, new_type)
        new_b = convert_boundary(current, new_type)
        if refusal is None and new_b.btype == BoundaryType.BLOCK_SEARCH_OBJECT:
            refusal = block_object_refusal(new_b)
        if refusal is not None:
            self.ogr_status.showMessage(
                self._boundary_refusal_text(refusal) + " "
                + tr("The boundary was not converted."), 8000)
            return
        new_b.id = current.id
        changes = []
        if new_b.to_dict() != current.to_dict():
            # v0.1.507 (D443) -- the core's rule for the links of the
            # materials (``relink_on_conversion``), in the same undo step,
            # before the boundary changes type (a material reading it by the
            # fallback is found through it). The agent's change_type asks it
            # too. Until now a water table made a piezometric line left u at
            # (25; 0.5) of the demo slope at 0 kPa, where it was 73.6.
            from ogr_core.project.commands import (MacroCommand,
                                                   SnapshotCommand)
            from ogr_core.project.rules import relink_on_conversion
            links = SnapshotCommand(
                "Edit Boundary",
                lambda project, _b=current, _t=new_type:
                    relink_on_conversion(project, _b, _t),
                attrs=("materials",))
            self.command_stack.do(self.project, MacroCommand(
                children=[links, ReplaceBoundaryCommand(
                    index=index, new_boundary=new_b)],
                description="Edit Boundary"))
            changes = links.result or []
        # v0.1.432 (D399) -- the type through tr(): «Convertido en Water
        # Table» with the interface in Spanish
        from .labels import boundary_type_label
        said = tr('Converted to {0}').format(boundary_type_label(new_type))
        self.ogr_status.showMessage(
            self._with_link_notes(said, changes, new_type),
            8000 if changes else 2000)

    def _with_link_notes(self, said: str, changes, new_type=None) -> str:
        """``said`` and what a conversion or a deletion did to the links of
        the materials (v0.1.507, D443): the agent's notes, in the reader's
        language (``ogr_api.link_notes``, the one place that writes them)."""
        if not changes:
            return said
        from ogr_api.link_notes import link_change_notes

        from .labels import boundary_type_label
        notes = link_change_notes(changes, new_type, translate=tr,
                                  type_label=boundary_type_label)
        return " ".join([said.rstrip(".") + "."] + notes)

    def _do_assign_material(self, index: int) -> None:
        """Ask for the material of a boundary and give it to it.

        The canvas sends here the click of Assign Material by Clicking on a
        weak layer (v0.1.630, D516); a region is painted by
        ``_on_canvas_assign_click`` with the material of the panel.
        """
        if not (0 <= index < len(self.project.boundaries)):
            return
        b = self.project.boundaries[index]
        # v0.1.121 — a WEAK LAYER is the second boundary type whose
        # ``material_id`` means something, and it is the only way to give one
        # its strength after it has been drawn.
        if b.btype not in (BoundaryType.MATERIAL, BoundaryType.WEAK_LAYER):
            self.ogr_status.showMessage(
                tr("Assign Material by Clicking applies to Material and "
                   "Weak Layer boundaries only. Use Properties → Assign "
                   "Materials Panel to paint regions."),
                3000,
            )
            return
        # v0.1.630 -- with nothing to choose the dialog offered only
        # «(none)»; the Assign panel already says this, in a message box
        if not self.project.materials:
            self.ogr_status.showMessage(
                tr("No materials defined yet.\n"
                   "Use Properties → Define Materials… first."
                   ).replace("\n", " "), 5000)
            return
        dlg = AssignMaterialDialog(self.project.materials, b.material_id, self)
        if dlg.exec():
            self._set_boundary_material(index, dlg.material_id())

    # --- vertex-level ops --------------------------------------------
    def _refuse_boundary_edit(self, before, after) -> bool:
        """Say so, and answer True, when the edit makes the boundary cross,
        touch or fold back on itself (v0.1.622, D526): the core's rule, which
        the agent's ``boundary_edit`` has always asked for a crossing and
        this window never did."""
        from ogr_api.self_contact import edit_refusal
        why = edit_refusal(before, after)
        if why is None:
            return False
        self.ogr_status.showMessage(
            self._boundary_refusal_text(why) + " "
            + tr("The boundary was not changed."), 8000)
        return True

    def _on_vertex_moved(self, bi: int, vi: int, x: float, y: float) -> None:
        if not (0 <= bi < len(self.project.boundaries)):
            return
        from copy import deepcopy
        orig = self.project.boundaries[bi]
        if not (0 <= vi < len(orig.polyline.vertices)):
            return
        new_b = deepcopy(orig)
        new_b.polyline.vertices[vi] = Vertex(x, y)
        new_b.id = orig.id
        # For live dragging we bypass the command stack on every emit — but we
        # still want undo. Only push the command on mouseRelease; for now we
        # push on every move (which creates many small commands). A future
        # refinement: buffer the start state and push at release.
        self.project.boundaries[bi] = new_b
        self.project._notify("vertex_moved")

    def _on_vertex_inserted(self, bi: int, vi: int, x: float, y: float) -> None:
        if not (0 <= bi < len(self.project.boundaries)):
            return
        from copy import deepcopy
        orig = self.project.boundaries[bi]
        new_b = deepcopy(orig)
        new_b.polyline.vertices.insert(vi + 1, Vertex(x, y))
        new_b.id = orig.id
        if self._refuse_boundary_edit(orig, new_b):
            return
        self.command_stack.do(self.project, ReplaceBoundaryCommand(index=bi, new_boundary=new_b))
        self.ogr_status.showMessage(tr("Vertex inserted"), 1500)




    # ==================================================================
    # v0.1.9 — Right-click context menu handlers
    # ==================================================================
    def _on_boundary_action_requested(self, action: str, bidx: int) -> None:
        """Handle a right-click context-menu action on a boundary."""
        if not (0 <= bidx < len(self.project.boundaries)):
            return
        b = self.project.boundaries[bidx]
        if action == "delete":
            if self._surface_in_use(b):
                return
            self.command_stack.do(
                self.project, RemoveBoundaryCommand(boundary=b),
            )
            self.ogr_status.showMessage(
                tr('Deleted {0}').format(self._boundary_label(b)), 3000)
        elif action == "move_boundary":
            self._set_tool(ToolMode.MOVE_BOUNDARY)
            self.ogr_status.showMessage(
                tr("Click and drag the boundary to move it."), 4000,
            )
        elif action == "edit_coords":
            from .dialogs import EditCoordinatesDialog
            dlg = EditCoordinatesDialog(b, self)
            if dlg.exec():
                new_b = dlg.result_boundary()
                if new_b is not None:
                    new_b.id = b.id
                    self.command_stack.do(
                        self.project,
                        ReplaceBoundaryCommand(index=bidx, new_boundary=new_b),
                    )
        elif action == "convert":
            from .dialogs import ConvertBoundaryDialog
            dlg = ConvertBoundaryDialog(b.btype, self)
            if dlg.exec():
                # v0.1.455 (D410) -- the menu's step: ``convert_boundary``
                # and the rule of the new type
                self._apply_conversion(b, dlg.new_type())
        elif action == "define_tension_crack":
            self.act_define_tension_crack()
        elif action == "block_object_props":
            self._open_block_object_dialog(bidx)
        elif action == "expand_shrink":
            self.act_expand_shrink(preselected_idx=bidx)
        elif action == "change_slope":
            self.act_change_slope_angle()

    def _on_vertex_action_requested(
        self, action: str, bi: int, vi: int,
    ) -> None:
        """Handle a right-click context-menu action on a vertex."""
        if not (0 <= bi < len(self.project.boundaries)):
            return
        b = self.project.boundaries[bi]
        if not (0 <= vi < len(b.polyline.vertices)):
            return
        if action == "move":
            self._set_tool(ToolMode.MOVE_VERTEX)
            self.ogr_status.showMessage(
                tr("Click and drag a vertex to move it."), 3000,
            )
        elif action == "insert":
            self._set_tool(ToolMode.INSERT_VERTEX)
        elif action == "delete":
            self._on_vertex_deleted(bi, vi)
        elif action == "edit_coords":
            from .dialogs import EditCoordinatesDialog
            dlg = EditCoordinatesDialog(b, self)
            if dlg.exec():
                new_b = dlg.result_boundary()
                if new_b is not None:
                    new_b.id = b.id
                    self.command_stack.do(
                        self.project,
                        ReplaceBoundaryCommand(index=bi, new_boundary=new_b),
                    )

    def _on_canvas_right_click_xy(
        self, x: float, y: float, global_pos,
    ) -> None:
        """Right-click on empty canvas / inside a region — Assign Material menu."""
        material_at = self.project.material_at(x, y)
        from PySide6.QtWidgets import QMenu
        from PySide6.QtGui import QAction
        menu = QMenu(self)

        if material_at is None:
            info = QAction(
                tr("Region at ({0:.2f}, {1:.2f}) — no material "
                   "assigned").format(x, y),
                self,
            )
        else:
            info = QAction(
                tr("Region — current: {0}").format(material_at.name), self,
            )
        info.setEnabled(False)
        menu.addAction(info)
        menu.addSeparator()

        if self.project.materials:
            assign_menu = menu.addMenu(tr("Assign Material"))
            for mat in self.project.materials:
                a = QAction(mat.name, self)
                a.triggered.connect(
                    lambda _c=False, mid=mat.id, mx=x, my=y:
                    self._do_assign_material_at(mx, my, mid)
                )
                assign_menu.addAction(a)
        else:
            no_mat = QAction(tr("(no materials defined)"), self)
            no_mat.setEnabled(False)
            menu.addAction(no_mat)

        a_def = QAction(tr("Define Materials…"), self)
        a_def.triggered.connect(self.act_define_materials)
        menu.addAction(a_def)
        menu.exec(global_pos)

    @undo_step("Assign material")
    def _do_assign_material_at(
        self, x: float, y: float, material_id: str,
    ) -> None:
        """Apply a material to the region under (x, y) and refresh."""
        ok = self.project.assign_material_at(x, y, material_id)
        if ok:
            self.project.is_dirty = True
            self.project._notify("region_assignments_changed")
            self.canvas.refresh()
            mat = next(
                (m for m in self.project.materials if m.id == material_id),
                None,
            )
            mat_name = mat.name if mat else "?"
            self.ogr_status.showMessage(
                tr('Region at ({0:.2f}, {1:.2f}) → {2}').format(x, y, mat_name), 3000,
            )
        else:
            self.ogr_status.showMessage(
                tr('No region under ({0:.2f}, {1:.2f}).').format(x, y), 3000,
            )

    def _on_boundary_dragged(self, bi: int, dx: float, dy: float) -> None:
        """Move Boundary drag finished — wrap in an undoable command."""
        if not (0 <= bi < len(self.project.boundaries)):
            return
        from copy import deepcopy
        from ogr_core.geometry import translate as g_translate
        orig = self.project.boundaries[bi]
        new_b = g_translate(orig, dx, dy)
        new_b.id = orig.id
        self.command_stack.do(
            self.project,
            ReplaceBoundaryCommand(index=bi, new_boundary=new_b),
        )
        self.ogr_status.showMessage(
            tr('Moved {0} by ({1:+.2f}, {2:+.2f})').format(
                self._boundary_label(orig), dx, dy), 3000,
        )

    def _on_vertex_deleted(self, bi: int, vi: int) -> None:
        if not (0 <= bi < len(self.project.boundaries)):
            return
        from copy import deepcopy
        orig = self.project.boundaries[bi]
        if len(orig.polyline.vertices) <= 2:
            QMessageBox.information(
                self, tr("Delete Vertex"),
                tr("Cannot delete — boundary must keep at least 2 vertices."),
            )
            return
        new_b = deepcopy(orig)
        del new_b.polyline.vertices[vi]
        new_b.id = orig.id
        if self._refuse_boundary_edit(orig, new_b):
            return
        self.command_stack.do(self.project, ReplaceBoundaryCommand(index=bi, new_boundary=new_b))
        self.ogr_status.showMessage(tr("Vertex deleted"), 1500)

    def _on_vertex_drag_finished(self, bi: int, snapshot_before) -> None:
        """Called when user releases the mouse after dragging a vertex.

        The live drag has already mutated the project in place (via
        ``_on_vertex_moved``). We now rewind that mutation with the
        snapshot and re-apply it as a proper ReplaceBoundaryCommand so
        the whole drag is undoable as a single action.
        """
        if not (0 <= bi < len(self.project.boundaries)):
            return
        final_boundary = self.project.boundaries[bi]
        # Restore pre-drag state silently, then push one command
        self.project.boundaries[bi] = snapshot_before
        # v0.1.301 (D292) — a click on a vertex without moving it left an
        # undo step that changed nothing
        if final_boundary.to_dict() == snapshot_before.to_dict():
            return
        if self._refuse_boundary_edit(snapshot_before, final_boundary):
            # the canvas still shows the draft
            self.project._notify("vertex_moved")
            return
        self.command_stack.do(self.project, ReplaceBoundaryCommand(index=bi, new_boundary=final_boundary))
        self.ogr_status.showMessage(tr("Vertex moved"), 1500)

    # --- dialog-launched transformations ------------------------------
    def _on_boundary_base_picked(self, index: int, x: float,
                                 y: float) -> None:
        """Scale / Rotate (v0.1.336, D142b): the canvas has the boundary and
        the pivot, and the dialog asks for the rest."""
        mode = self.canvas.tool_mode
        if mode == ToolMode.SCALE_BOUNDARY:
            self.act_scale_boundary(index, pivot=(x, y))
        elif mode == ToolMode.ROTATE_BOUNDARY:
            self.act_rotate_boundary(index, pivot=(x, y))

    def _boundary_pivot(self, idx: int) -> tuple:
        """The pivot a Scale / Rotate offers when none was clicked: the
        boundary's centroid, the API's own default (``boundary_edit``)."""
        verts = self.project.boundaries[idx].polyline.vertices
        n = max(len(verts), 1)
        return (sum(v.x for v in verts) / n, sum(v.y for v in verts) / n)

    # v0.1.336 (D142b, D339) — from the menu, these enter the canvas mode:
    # the boundary, then the pivot. ``triggered`` passes ``checked`` (False)
    # to a slot that takes a parameter, and ``preselected_idx`` took it: the
    # list of boundaries was never asked for, and boundaries[False] -- the
    # FIRST boundary -- was scaled or rotated whatever the user meant. A
    # boolean is therefore not an index here.
    def act_scale_boundary(self, preselected_idx: Optional[int] = None,
                           pivot: Optional[tuple] = None) -> None:
        if isinstance(preselected_idx, bool) or preselected_idx is None:
            self._set_tool(ToolMode.SCALE_BOUNDARY)
            return
        idx = preselected_idx
        if not (0 <= idx < len(self.project.boundaries)):
            return
        dlg = ScaleDialog(self, pivot=pivot or self._boundary_pivot(idx))
        if dlg.exec():
            sx, sy, pivot = dlg.parameters()
            orig = self.project.boundaries[idx]
            new_b = g_scale(orig, pivot, sx, sy)
            new_b.id = orig.id
            self.command_stack.do(self.project, ReplaceBoundaryCommand(index=idx, new_boundary=new_b))
            factor = ("%g" % sx if sx == sy else "(%g, %g)" % (sx, sy))
            self._transform_done(tr("Scaled ×{0}: {1}").format(
                factor, self._boundary_label(orig)))

    def act_rotate_boundary(self, preselected_idx: Optional[int] = None,
                            pivot: Optional[tuple] = None) -> None:
        if isinstance(preselected_idx, bool) or preselected_idx is None:
            self._set_tool(ToolMode.ROTATE_BOUNDARY)
            return
        idx = preselected_idx
        if not (0 <= idx < len(self.project.boundaries)):
            return
        dlg = RotateDialog(self, pivot=pivot or self._boundary_pivot(idx))
        if dlg.exec():
            angle, pivot = dlg.parameters()
            orig = self.project.boundaries[idx]
            new_b = g_rotate(orig, pivot, angle)
            new_b.id = orig.id
            self.command_stack.do(self.project, ReplaceBoundaryCommand(index=idx, new_boundary=new_b))
            self._transform_done(tr("Rotated {0:g}°: {1}").format(
                angle, self._boundary_label(orig)))

    @staticmethod
    def _boundary_label(boundary) -> str:
        """A boundary's name as the user reads it: its type's name in the
        interface's language when it keeps the default name (the stored name
        is the English type name), the name given otherwise. v0.1.432 (D399):
        the rule lives in :func:`ogr_gui.labels.boundary_label`, which the
        canvas and the dialogs ask too."""
        from .labels import boundary_label
        return boundary_label(boundary)

    def _transform_done(self, message: str) -> None:
        """The status line after a Scale or a Rotate.

        v0.1.415 (D353) — the fifth interface test saw Rotate's message and
        not Scale's. Measured: nothing overwrote it. Both lasted 2 s, and both
        were cut where the indicators begin (~240 px left at 1200 px:
        "External Boundary escalado…", "External Boundary rotado 9…"), the
        result first to go. Now they share one form, the result first and
        the boundary's name after it in the interface's language, for 6 s
        (as an added annotation's).
        """
        self.ogr_status.showMessage(message, 6000)

    def act_expand_shrink(self, preselected_idx: Optional[int] = None) -> None:
        """Expand or shrink the External Boundary.

        Workflow (matches the reference's UX):
          1. User picks the mode: Numeric offset OR Draw polyline.
          2. For draw mode:
               - FIRST click must snap onto the External (green cross)
               - intermediate points go OUTSIDE (expand) or INSIDE (shrink)
               - LAST click must snap onto the External
               - Right-click → Done, or press Enter, to finish
          3. On finish, a dialog asks "convert the removed part of the
             old External into a Material Boundary?" — Yes / No
          4. Everything is wrapped in an undoable MacroCommand.
        """
        # v0.1.336 (D339) — from the menu ``triggered`` passes ``checked``
        # (False), which is not None: the External was never looked for and
        # boundaries[False], the FIRST boundary, became the target
        if isinstance(preselected_idx, bool):
            preselected_idx = None
        # Must have an External
        if preselected_idx is None:
            for i, b in enumerate(self.project.boundaries):
                if b.btype == BoundaryType.EXTERNAL:
                    preselected_idx = i
                    break
        if preselected_idx is None:
            QMessageBox.information(
                self, tr("Expand / Shrink"),
                tr("No External Boundary in the project.")
            )
            return

        from PySide6.QtWidgets import QInputDialog
        options = [
            tr("Draw polyline (recommended)"),
            tr("Numeric offset (all edges by a fixed distance)"),
        ]
        choice, ok = QInputDialog.getItem(
            self, tr("Expand / Shrink External"),
            tr("Choose the method to modify the External Boundary:"),
            options, 0, False,
        )
        if not ok:
            return
        if choice == options[1]:
            self._expand_shrink_numeric(preselected_idx)
        else:
            self._expand_shrink_draw_mode(preselected_idx)

    # ------------------------------------------------------------------
    def _expand_shrink_numeric(self, idx: int) -> None:
        """Legacy numeric offset (parallel to all edges)."""
        dlg = ExpandShrinkDialog(self)
        if not dlg.exec():
            return
        d = dlg.distance()
        # v0.1.196 — the same function an agent calls
        # (``apply_external_offset``), as one undo step.
        from ogr_core.geometry.expand_shrink import apply_external_offset
        from ogr_core.project.commands import SnapshotCommand
        # v0.1.434 (D412) -- the step name with its code: the f-string
        # reached the Spanish Edit menu as «Offset External (+1.50 m)»
        from ogr_core.project.step_names import OFFSET_EXTERNAL, step_name

        # v0.1.622 (D526) -- the offset of a concave outline can cross itself,
        # as the core's docstring warns: the agent checked it, this did not.
        # Raised inside the step, which puts the model back
        why = []

        def _offset(project, _d=d):
            out = apply_external_offset(project, _d)
            why.append(self._reshaped_external_text(
                project.external_boundary().polyline))
            if why[0]:
                raise _ReshapeRefused
            return out
        try:
            self.command_stack.do(self.project, SnapshotCommand(
                step_name(OFFSET_EXTERNAL, distance=d), _offset,
                attrs=("boundaries",)))
        except _ReshapeRefused:
            self.ogr_status.showMessage(why[0], 8000)
            return
        except Exception as e:  # noqa: BLE001
            from .core_messages import error_text
            QMessageBox.critical(self, tr("Expand / Shrink"),
                                 tr('Failed: {0}').format(error_text(e)))
            return
        self.ogr_status.showMessage(tr('External offset by {0:+.2f} m').format(d), 2000)

    @staticmethod
    def _reshaped_external_text(polyline) -> str:
        """Why the External that Expand / Shrink would leave is refused: it
        crosses or touches itself (v0.1.622, D526), as the agent's
        ``external_reshape`` says; empty when it does not."""
        from ogr_api.self_contact import contact_of, contact_text
        contact = contact_of(polyline)
        if contact is None:
            return ""
        return (contact_text(contact, tr("The result"), tr) + " "
                + tr("The boundary was not changed."))

    # ------------------------------------------------------------------
    def _expand_shrink_draw_mode(self, idx: int) -> None:
        """Enter the interactive draw mode.

        v0.1.336 (D334) — the polyline arrives on ``expand_shrink_drawn``,
        connected once. This used to reroute ``boundary_drawn`` to the slot
        below and put it back when the slot ran; the canvas never emitted it
        in this mode, so the reroute stayed, and the NEXT boundary the user
        drew went to expand/shrink instead of into the model.
        """
        self._expand_shrink_target_idx = idx
        self.canvas.set_tool_mode(ToolMode.DRAW_EXPAND_SHRINK)
        self.ogr_status.showMessage(
            tr("Expand/Shrink: FIRST click must be ON the External (snap — "
               "green cross). Intermediate points go OUTSIDE (expand) or "
               "INSIDE (shrink). LAST click must also be ON the External. "
               "Right-click → Done when finished."),
            10000,
        )

    # ------------------------------------------------------------------
    def _on_expand_shrink_polyline_drawn(self, drawn) -> None:
        """Called when the user finishes drawing the Expand/Shrink polyline:
        a ``Polyline`` from the canvas (v0.1.336, D334), or a boundary
        holding one, as a script may pass."""
        polyline = getattr(drawn, "polyline", drawn)
        idx = getattr(self, "_expand_shrink_target_idx", None)
        if idx is None or not (0 <= idx < len(self.project.boundaries)):
            return
        old_ext = self.project.boundaries[idx]

        # Run the pure-geometry algorithm
        try:
            from ogr_core.geometry import (
                ExpandShrinkError,
                expand_shrink_external,
            )
            result = expand_shrink_external(old_ext.polyline, polyline)
        except ExpandShrinkError as e:
            # v0.1.434 (D412) -- the core's refusal through its code
            from .core_messages import error_text
            QMessageBox.warning(self, tr("Expand / Shrink"), error_text(e))
            return
        except Exception as e:  # noqa: BLE001
            from .core_messages import error_text
            QMessageBox.critical(
                self, tr("Expand / Shrink"),
                tr('Unexpected failure: {0}').format(error_text(e)),
            )
            return

        # v0.1.622 (D526) -- a polyline that touches the External halfway
        why = self._reshaped_external_text(result.new_external)
        if why:
            self.ogr_status.showMessage(why, 8000)
            return

        # Ask the user whether to preserve the removed arc as a Material Boundary
        convert_arc = False
        if result.removed_arc is not None and len(result.removed_arc.vertices) >= 2:
            reply = QMessageBox.question(
                self, tr("Expand / Shrink External"),
                tr('External Boundary successfully <b>{0}</b>.<br><br>Do '
                   'you want to convert the deleted segments of the original '
                   'External Boundary into a Material Boundary?<br><br>(This '
                   'is useful if you want to keep the original ground surface '
                   'as a geological reference — e.g. for a fill or an '
                   'excavation.)').format(
                    # v0.1.290 (D291): a participle per language; it was
                    # "{mode}ed", which also made "shrinked"
                    {"expand": tr("expanded"), "shrink": tr("shrunk")}.get(
                        result.mode, result.mode)),
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            convert_arc = (reply == QMessageBox.Yes)

        # v0.1.196 (spec 008, F2) — applied by
        # ``ogr_core.geometry.expand_shrink.apply_expand_shrink``, the same
        # function an agent calls. The Macro built here used
        # ``MacroCommand(commands=...)``; the field is ``children``, so the
        # draw mode raised a TypeError at the moment of committing and had
        # never changed a model. The tolerance stays the one the canvas
        # snaps to.
        from ogr_core.geometry.expand_shrink import apply_expand_shrink
        from ogr_core.project.commands import SnapshotCommand
        def _apply(project, _drawn=polyline, _keep=convert_arc):
            return apply_expand_shrink(project, _drawn,
                                       keep_removed_as_material=_keep)
        # v0.1.434 (D412) -- one name per word, with its code
        from ogr_core.project.step_names import expand_shrink_step_name
        self.command_stack.do(self.project, SnapshotCommand(
            expand_shrink_step_name(result.mode), _apply,
            attrs=("boundaries",)))
        # v0.1.293 (D291b) — the participle per language, as in the
        # question above (D291): "{mode}ed" also made "shrinked"
        msg = tr("External {0}.").format(
            {"expand": tr("expanded"), "shrink": tr("shrunk")}.get(
                result.mode, result.mode))
        if convert_arc:
            msg += tr(" Old segment preserved as Material Boundary.")
        self.ogr_status.showMessage(msg, 5000)

    def act_change_slope_angle(self, preselected_idx: Optional[int] = None) -> None:
        """Pick the toe and the crest on the canvas, then change the
        overall angle of the face between them.

        v0.1.198 — rewritten (``ogr_core.geometry.slope_angle``). This
        asked for a target angle and a pivot and rotated the WHOLE External
        boundary, with a sense that depended on which way the slope faced;
        its tool mode was never entered. ``preselected_idx`` is accepted
        for the callers that pass a boundary and not needed: the feature
        works on the External.
        """
        if self.project.external_boundary() is None:
            self._info(tr("The project has no External boundary."))
            return
        self.canvas.set_tool_mode(ToolMode.CHANGE_SLOPE_ANGLE)
        self.ogr_status.showMessage(tr(
            "Click the toe vertex, then the crest vertex of the External "
            "boundary. Esc to cancel."), 8000)

    def _on_slope_vertices_picked(self, toe: int, crest: int) -> None:
        """The canvas picked two External vertices: ask how, then apply
        as ONE undoable step."""
        from ogr_core.geometry.slope_angle import (change_slope_angle,
                                                   overall_angle,
                                                   slope_face)
        from ogr_core.project.commands import SnapshotCommand

        self.canvas.set_tool_mode(ToolMode.SELECT)
        ext = self.project.external_boundary()
        if ext is None:
            return
        # v0.1.434 (D412) -- the core's refusals and notes through their
        # codes: they reached the Spanish status bar as the core wrote them
        from .core_messages import error_text, note_text
        try:
            slope_face(ext, toe, crest)
        except ValueError as exc:
            self.ogr_status.showMessage(error_text(exc), 8000)
            return
        dlg = ChangeSlopeAngleDialog(overall_angle(ext, toe, crest), self)
        if not dlg.exec():
            return
        params = dlg.parameters()

        def _apply(project, _t=toe, _c=crest, _p=params):
            return change_slope_angle(project, _t, _c, **_p)
        try:
            # v0.1.301 — the API's name: the agent reads it in
            # project_history, and the Undo entry translates it
            cmd = SnapshotCommand("Change slope angle", _apply,
                                  attrs=("boundaries",))
            self.command_stack.do(self.project, cmd)
        except ValueError as exc:
            self.ogr_status.showMessage(error_text(exc), 8000)
            return
        out = cmd.result or {}
        msg = tr("Slope angle changed from %.2f° to %.2f°.") % (
            out.get("old_angle_deg", 0.0), out.get("new_angle_deg", 0.0))
        notes = [note_text(n, project=self.project)
                 for n in out.get("notes") or []]
        self.ogr_status.showMessage(" ".join([msg] + notes), 10000)
        self.canvas.refresh()

    def act_simplify_boundary(self) -> None:
        idx = self._ask_boundary_index()
        if idx is None:
            return
        dlg = SimplifyBoundaryDialog(self)
        if dlg.exec():
            tol = dlg.tolerance()
            orig = self.project.boundaries[idx]
            # v0.1.196 (spec 008, F2) — this used to hand simplify_rdp a
            # list of tuples; it takes a Polyline, so Simplify raised on
            # every use. ``simplify_boundary`` is the one the agent layer
            # calls too, and it refuses to leave too few vertices.
            from ogr_core.geometry.cleanup import simplify_boundary
            try:
                new_b = simplify_boundary(orig, tol)
            except ValueError as exc:
                # v0.1.434 (D412) -- through its code
                from .core_messages import error_text
                self.ogr_status.showMessage(error_text(exc), 5000)
                return
            if self._refuse_boundary_edit(orig, new_b):
                return
            self.command_stack.do(self.project, ReplaceBoundaryCommand(
                index=idx, new_boundary=new_b))
            self.ogr_status.showMessage(
                tr('Simplified from {0} to {1} vertices').format(
                    len(orig.polyline.vertices), len(new_b.polyline.vertices)), 3000
            )

    @staticmethod
    def _geometry_cleanup_lines(rep, boundaries) -> list:
        """The first lines of the Geometry Cleanup report: its title and one
        line per boundary (``inspect_boundaries``).

        v0.1.293 (D291b) — through tr(), line by line. v0.1.433 (D411) —
        each boundary by the label rule (its type in the interface's
        language, the name between quotes only when it was given), the
        singular for a boundary of one vertex, and «no problems» where the
        line said «OK», which ``tr()`` would turn into the button's word: it
        printed «[0] EXTERNAL «External Boundary»: 6 vértices — OK».

        v0.1.611 (D520) -- and the ends the region builder extends to the
        External (``extended_ends``, OGR Core 0.2.35): a mark on the line of
        their boundary, which said «no problems», and after the boundaries
        one line per end with where it is, where it reaches and the
        boundaries it crosses, by their number in the list."""
        from .labels import (boundary_has_given_name, boundary_name,
                             boundary_type_label)
        by_id = {getattr(b, "id", None): b for b in boundaries}
        extended = [e["id"] for e in rep["extended_ends"]]
        lines = [tr("Geometry Cleanup Report"), "=" * 40, ""]
        lines.append(tr("Total boundaries: {0}").format(len(boundaries)))
        for i, row in enumerate(rep["boundaries"]):
            flags = []
            if row["self_intersects"]:
                # v0.1.622 (D526) -- which of the two, and where
                x, y = row["self_contact_at"]
                flags.append((tr("CROSSES ITSELF at ({0:.3f}, {1:.3f})")
                              if row["self_contact"] == "crosses" else
                              tr("TOUCHES OR FOLDS BACK ON ITSELF at "
                                 "({0:.3f}, {1:.3f})")).format(x, y))
            if row["open_external"]:
                flags.append(tr("NOT CLOSED (external)"))
            if row["duplicate_vertices"]:
                flags.append(tr("{0} duplicate vertices").format(
                    row['duplicate_vertices']))
            ends = extended.count(row["id"])
            if ends:
                flags.append(tr("one end is extended, see below")
                             if ends == 1 else
                             tr("both ends are extended, see below"))
            status = ", ".join(flags) if flags else tr("no problems")
            b = by_id.get(row.get("id"))
            if b is None and i < len(boundaries):
                b = boundaries[i]
            n = row['n_vertices']
            kind = (boundary_type_label(b.btype) if b is not None
                    else row['type'])
            if b is not None and boundary_has_given_name(b):
                name = boundary_name(b)
                lines.append(
                    tr("  [{0}] {1} '{2}': 1 vertex — {3}").format(
                        i, kind, name, status) if n == 1 else
                    tr("  [{0}] {1} '{2}': {3} vertices — {4}").format(
                        i, kind, name, n, status))
            else:
                lines.append(
                    tr("  [{0}] {1}: 1 vertex — {2}").format(
                        i, kind, status) if n == 1 else
                    tr("  [{0}] {1}: {2} vertices — {3}").format(
                        i, kind, n, status))
        if rep["extended_ends"]:
            number = {}
            for i, row in enumerate(rep["boundaries"]):
                number.setdefault(row["id"], i)
            lines += ["", tr("Ends inside the model and on no other boundary. "
                             "The regions are built with them extended in a "
                             "straight line to the external boundary:")]
            for e in rep["extended_ends"]:
                parts = [tr("from ({0:.3f}, {1:.3f}) to "
                            "({2:.3f}, {3:.3f})").format(
                    e["x"], e["y"], e["reach_x"], e["reach_y"])]
                if e["reenters"]:
                    parts.append(tr("and beyond, where the line enters the "
                                    "model again"))
                if e["crosses"]:
                    parts.append(tr("across {0}").format(", ".join(
                        f"[{number[c]}]" for c in e["crosses"])))
                lines.append(f"  [{number[e['id']]}] " + ", ".join(parts))
        return lines

    def act_geometry_cleanup(self) -> None:
        """Report the geometry's problems and remove duplicate vertices.

        v0.1.196 (spec 008, F2) — three defects fixed together, found while
        giving an agent the same action:

        * the crossings between boundaries were never reported, because
          ``find_intersections`` was called with one argument instead of
          two and the TypeError was swallowed;
        * the duplicate removal edited the live boundaries with no undo and
          no notification;
        * "After cleanup: N boundaries" printed ``len()`` of the report
          dictionary, which is always 3.

        The inspection is ``ogr_core.geometry.cleanup.inspect_boundaries``,
        read-only and with a tolerance relative to the model, and the
        removal is one undoable step.
        """
        from ogr_core.geometry.cleanup import inspect_boundaries
        from ogr_core.project.commands import SnapshotCommand

        rep = inspect_boundaries(self.project.boundaries)
        report_lines = self._geometry_cleanup_lines(
            rep, self.project.boundaries)
        if rep["cross_intersections"]:
            report_lines.append("")
            report_lines.append(
                tr("Inter-boundary intersections: ")
                + ", ".join(str(c['count']) for c in
                            rep["cross_intersections"]))

        dups = sum(r["duplicate_vertices"] for r in rep["boundaries"])
        if dups:
            tol = rep["tolerance"]

            def _clean(project, _tol=tol):
                return cleanup_boundaries(project.boundaries, tol=_tol)
            self.command_stack.do(self.project, SnapshotCommand(
                "Geometry cleanup", _clean, attrs=("boundaries",)))
            self.canvas.refresh()
        report_lines.append("")
        report_lines.append(tr("Duplicate vertices removed: {0} "
                               "(tolerance {1:.3g} m)").format(
            dups, rep['tolerance']))

        dlg = GeometryCleanupDialog("\n".join(report_lines), self)
        # v0.1.435 (D413, the owner's decision in its review) -- a report
        # that only shows, non-modal as the charts
        from ogr_ui.xy_chart import keep_chart
        return keep_chart(self, dlg)

    def act_edit_coordinates(self) -> None:
        idx = self._ask_boundary_index()
        if idx is None:
            return
        orig = self.project.boundaries[idx]
        dlg = EditCoordinatesDialog(orig, self)
        if dlg.exec():
            new_b = dlg.result_boundary()
            if new_b is None:
                return
            new_b.id = orig.id
            self.command_stack.do(self.project, ReplaceBoundaryCommand(index=idx, new_boundary=new_b))
            self.ogr_status.showMessage(tr("Coordinates updated"), 2000)

    def act_selection_filter(self) -> None:
        dlg = SelectionFilterDialog(self.selection_filter, self)
        if dlg.exec():
            self.selection_filter = dlg.state()
            self.canvas.selection_filter = self.selection_filter
            # Give feedback on what's now selectable
            # v0.1.433 (D411) -- each by its word in the interface's
            # language: the status bar printed the fields' names
            from .labels import SELECTABLE
            active = [tr(SELECTABLE[n]) for n in SELECTABLE
                      if getattr(self.selection_filter, n)]
            self.ogr_status.showMessage(
                tr('Selection filter: {0}').format(
                    ', '.join(active) or tr('nothing selectable')),
                3000,
            )

    # --- helper: pick boundary from a list ---------------------------
    def _ask_boundary_index(self) -> Optional[int]:
        if not self.project.boundaries:
            QMessageBox.information(self, tr("Select Boundary"), tr("No boundaries defined."))
            return None
        from PySide6.QtWidgets import QInputDialog
        # v0.1.432 (D399) -- the name between quotes only when the user gave
        # one: the default is the type's English name, after the type itself;
        # and the singular for a Block Search point, a boundary of one vertex
        from .labels import (boundary_has_given_name, boundary_name,
                             boundary_type_label)

        def entry(i, b):
            kind, n = boundary_type_label(b.btype), len(b.vertices)
            if boundary_has_given_name(b):
                # v0.1.433 (D411) -- a name the program gave, translated
                name = boundary_name(b)
                return (tr("[{0}] {1} '{2}' (1 vert)").format(i, kind, name)
                        if n == 1 else
                        tr("[{0}] {1} '{2}' ({3} verts)").format(
                            i, kind, name, n))
            return (tr("[{0}] {1} (1 vert)").format(i, kind) if n == 1 else
                    tr("[{0}] {1} ({2} verts)").format(i, kind, n))

        labels = [entry(i, b) for i, b in enumerate(self.project.boundaries)]
        choice, ok = QInputDialog.getItem(
            self, tr("Select Boundary"), tr("Boundary:"), labels, 0, False
        )
        if not ok:
            return None
        return labels.index(choice)

    # ==================================================================
    # Demo project
    def act_load_demo(self) -> None:
        """Replace current project with the demo slope."""
        # v0.1.407 (D392) — the question of New and Open, by the owner's
        # decision: its own Yes/No offered no Save and, with no offscreen
        # guard, would have blocked a test on a project with changes.
        if not self._may_replace_project(tr("Load Demo Slope")):
            return
        # v0.1.196 — the demo is built by ``ogr_core.project.demo``, the same
        # function the command line and an agent use; this window's own copy
        # left its water table assigned to nothing (spec 008, F2).
        from ogr_core.project.demo import build_demo_project
        self._attach_project(build_demo_project())
        self.terminal_dock.attach_context(self.project, self.canvas, self)
        self.command_stack.clear()
        self._install_demo_project()
        from .labels import project_label
        self.setWindowTitle(
            f"OGR Slip2D v{self.VERSION} — {project_label(self.project)}")
        self.ogr_status.showMessage(tr("Demo slope loaded."), 3000)

    # ==================================================================
    def _install_demo_project(self) -> None:
        """Show the demo just attached. The MODEL is built by
        ``ogr_core.project.demo.build_demo_project`` (v0.1.196)."""
        self.project.is_dirty = False
        self.canvas.zoom_all()
