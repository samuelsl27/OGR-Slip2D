# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
Surface optimisation — phase M4, completed in v0.1.104.

Refines a non-circular slip surface by **random walking** (Greco, 1996):
perturb one vertex at random, recompute the factor of safety, keep the
change when it lowers it, and stop when the surface stops moving.

It is not only a post-process for Block or Path Search — it works as a
search method in its own right, starting from a single user-defined
surface.

v0.1.104 — until now this module was reachable ONLY from the menu action
and from hand-written scripts: the thirteen ``optimize_*`` settings that
configure it were editable, saved to the ``.ogr`` and read by nobody
(defect D08, anomaly A9-1). They arrive here now, so every field of
:class:`OptimizeSettings` below either matches one of them or is marked as
this program's own.

Four points where the implementation makes a choice the reference leaves
open, each stated in the code rather than left to be inferred:

* **A pass, not a single failure, ends the run.** Stopping at the first
  rejected perturbation would abandon a surface that only needed a
  different vertex moved. A pass is the unit of progress here.
* **The step shrinks as the walk converges.** A fixed step either crawls
  at the start or cannot settle at the end; reducing it after each
  unproductive pass gives both. How much it shrinks is the reference's
  own *Step Reduction Factor*.
* **Every candidate goes through the admissibility filter.** Optimisation
  chases a lower factor of safety, which is exactly the direction in
  which kinematically impossible surfaces lie, so the check that guards
  the search must guard this too — otherwise the "improvement" is an
  artefact. The reference makes the same point its own way, with the
  *Use checks for depth, elevation, concave surface* option.
* **The convergence window counts PASSES, not evaluations** — see
  :func:`_converged`. This is the one mapping in the module that is not
  literal, and it is the one most worth reading.

Author: Samuel Sáez López
"""
from __future__ import annotations

import copy
import math
import random
from dataclasses import dataclass, field
from typing import Optional

from ogr_core.messages import as_nested
from ogr_core.project.settings import optimize_enabled_for

from . import search_note_messages as SN

#: How many of the most recent passes the convergence criterion averages
#: over. The reference states the number explicitly ("the average safety
#: factor of the last five iterations, including the current iteration"),
#: so it is a constant of the criterion and not a tuning knob.
_CONVERGENCE_WINDOW = 5

#: v0.1.527 (D261) — passes in a row, with the step already at its floor,
#: in which NOT ONE trial was evaluated, after which the walk stops: it is at
#: a fixed point, because nothing it can still draw gets past the cheap
#: rejections (x not increasing, the concave ceiling, a free end off the
#: ground). Only ``_score`` spends an iteration, so such a walk never reaches
#: *Maximum Iterations*, and with a Tolerance of 0 (or NaN) ``_converged``
#: never answers yes: the loop did not end at all (the flat start of the demo
#: slope with the concave box unticked, measured with 0.1.485).
#:
#: The same length as the convergence window ON PURPOSE. Those passes leave
#: the last five entries of the history equal, so with a Tolerance above the
#: rounding of their mean ``_converged`` has already stopped the walk there
#: or earlier: the cut can only act where the criterion cannot, and with such
#: a Tolerance (the dialog's floor, 1e-9, is far above it) every walk is the
#: walk it was, bit for bit. Below that rounding (1e-20, say, which the API
#: accepts as positive) a walk that has stalled is now stopped instead of
#: drawing on in the hope of a trial it can evaluate. Counting a
#: cheap rejection as an iteration would also end the loop, and would change
#: what *Maximum Iterations* means and every number of the bank: no.
_STALL_PASSES = _CONVERGENCE_WINDOW

#: v0.1.529 (D264) — the Monte Carlo walk moves the two END POINTS of the
#: surface too, each sliding along the ground (the rule of D244,
#: ``slicer.END_ON_GROUND``). Until this version they stayed where the search
#: had put them, a default no source gave ("keeping them fixed preserves the
#: entry and exit found by the search").
#:
#: The sources of this walk's family all move them along the ground:
#:
#: * Greco (1988), "Numerical methods for locating the critical slip surface
#:   in slope stability analysis", Numerical Methods in Geomechanics
#:   (Innsbruck), pp. 1219-1223: a broken line of n vertices has 2n
#:   coordinates and "m = 2n-2 are the free variables" (p. 1221), with
#:   (x1, y1) and (xn, yn) on the ground y = f(x) in its fig. 1 (p. 1220;
#:   fixed ends would leave 2n-4); in its fig. 2 (p. 1222) the critical
#:   surface leaves the slope elsewhere than the start;
#: * Greco (2003), discussion in Can. Geotech. J. 40: 221: "if a broken line
#:   with n vertices describes such a surface, then the problem is governed
#:   by 2n - 2 independent variables";
#: * Husein Malkawi, Hassan and Sarma (2001), J. Geotech. Geoenviron. Eng.
#:   127(8), 688-698, the second source of ``optimize_surface``: eq. (7)
#:   puts y_i = g(x_i) for i = 1 and n, and figs. 3-4 rotate the first
#:   segment about V2 so that V1 moves to V1' along the ground.
#:
#: Greco (1996) itself, the walk's own source, has NOT been read: the copy
#: once filed under its name was the 1988 paper, renamed since. Measured on
#: the bank's 98
#: non-circular rows (``_auditoria/P5_D264``, 0.1.526): within 0.5 % of the
#: published factor 21 rows with fixed ends and 35 free, median deviation
#: +0.49 % and +0.06 %; problem 109 from +53 % to +0.19 %. A module switch,
#: so the bank can attribute what it moves.
ENDPOINTS_SLIDE_ON_GROUND = True


def ends_move(opts) -> bool:
    """Whether the walk moves the two end points of the surface:
    ``opts.move_endpoints`` when the caller set it, the module's default
    (``ENDPOINTS_SLIDE_ON_GROUND``) when it is None."""
    m = getattr(opts, "move_endpoints", None)
    return ENDPOINTS_SLIDE_ON_GROUND if m is None else bool(m)

#: Automatic minimum distance between the slip surface and the ground, as a
#: fraction of the model's own relief, used when *Snap Shallow Surfaces to
#: Slope* is on and *Specify Distance* is off. The reference says only that
#: "the program will automatically determine a minimum allowable depth" and
#: does not publish the rule.
#:
#: Relative and not absolute, by the project's rule that a geometric
#: tolerance has to read the same in millimetres and in metres. The value is
#: a judgement, biased towards snapping slightly more rather than less: the
#: reference's own worked example shows that snapping RAISES the factor of
#: safety (1.644 to 1.658), so erring here errs on the safe side. Its
#: magnitude comes from the reference's own Specify Distance default, 0.01 m
#: on a model some tens of metres high — a few parts in ten thousand of the
#: relief — rounded up one step.
_SNAP_AUTO_REL_DEPTH = 1e-3

#: Trial directions probed per vertex when *Explore All Vertices Before
#: Moving Surface* is on. The reference says the "optimal direction of
#: movement" is determined for each vertex but not how; a random walk has
#: no gradient to follow, so the direction is the best of a small fan.
#: Three keeps the cost of one pass within a small multiple of the
#: one-at-a-time pass it replaces, which is what makes the two options
#: comparable at the same iteration budget.
_EXPLORE_PROBES = 3

#: v0.1.260 (D259) — the two techniques, by the values the project
#: settings store (``ogr_core.project.settings.OptimizeTechnique``). Monte
#: Carlo is this module's random walk; Surface Altering lives in
#: ``ogr_slip2d.surface_altering`` and is reached from
#: :func:`optimize_surface`, so no caller has to know which one ran.
TECHNIQUE_MONTE_CARLO = "monte_carlo"
TECHNIQUE_SURFACE_ALTERING = "surface_altering"
TECHNIQUES = (TECHNIQUE_MONTE_CARLO, TECHNIQUE_SURFACE_ALTERING)


@dataclass
class OptimizeSettings:
    """Options of the random-walk optimisation.

    The defaults are the reference panel's own, field for field, and NOT
    this module's historical ones (400 evaluations and a 1e-4 tolerance).
    That is deliberate: from v0.1.104 the same optimisation is reached from
    two doors — the *Optimize Surfaces* checkbox of the search options and
    the *Optimize Surfaces…* menu action — and v0.1.89 is on record for what
    happens when two doors into one calculation carry different defaults.
    """

    enabled: bool = False

    # ---- Surfaces to Optimize. Read by the search's post-pass, not by
    # ``optimize_surface`` itself, which is handed ONE surface; they live
    # here so that one object carries the whole panel.
    target: str = "global_minimum"   # global_minimum | all | fos_less_than
    fos_threshold: float = 1.5

    # ---- Optimization Options
    max_iterations: int = 4000
    #: Convergence criterion, NOT an acceptance threshold — see
    #: :func:`_converged` for what "iteration" maps onto here.
    tolerance: float = 1e-9
    #: "a factor (0 to 1) which determines the relative distance by which
    #: vertices are moved, during each iteration". 0.5 is the documented
    #: recommendation and was hard-coded here until v0.1.104.
    step_reduction_factor: float = 0.5
    #: Largest concave angle tolerated between adjacent segments, in
    #: degrees. 0.0 means none at all, which is what the reference's
    #: unticked checkbox means: "if this checkbox is not selected, then
    #: concave angles will not be allowed".
    max_concave_angle_deg: float = 5.0
    #: "if this checkbox is selected, then the optimal direction of movement
    #: will be determined for each vertex, and all vertices will be moved at
    #: once".
    explore_all_vertices: bool = False

    # ---- Snap Shallow Surfaces to Slope
    snap_shallow_to_slope: bool = True
    #: ``None`` means AUTOMATIC, which is the unticked *Specify Distance*.
    snap_distance: Optional[float] = None

    #: *Use checks for depth, elevation, concave surface*. Off makes the
    #: walk ignore the Surface Filters and the concave rule, which is the
    #: only way any of them can be turned off for the optimisation alone.
    use_surface_checks: bool = True

    # ---- This program's own, with no counterpart in the reference panel.
    # Initial perturbation, as a fraction of the surface's own length, so
    # the same settings behave alike on a 10 m and a 200 m slope.
    step_fraction: float = 0.05
    min_step_fraction: float = 0.002
    seed: Optional[int] = None
    # Vertices to work with. A Path or Block Search surface may have only
    # three or four, leaving one or two movable points — far too few for
    # a random walk to reshape anything. Densifying first is what makes
    # the method effective, and it is why the reference calls it a search
    # rather than a mere post-process.
    densify_to: int = 12
    # Whether the two end points may move (sliding along the ground, D244).
    # None, the default, reads the module switch ``ENDPOINTS_SLIDE_ON_GROUND``
    # (v0.1.529, D264); True or False is the caller's own choice and wins.
    move_endpoints: Optional[bool] = None

    #: v0.1.260 (D259) — which technique moves the surface. Surface
    #: Altering does NOT read ``step_reduction_factor``,
    #: ``explore_all_vertices``, ``step_fraction``, ``min_step_fraction``,
    #: ``seed`` or ``move_endpoints``: they configure the random walk, and
    #: moving the two ends along the ground is the first step of Surface
    #: Altering itself, not an option of it.
    technique: str = TECHNIQUE_MONTE_CARLO

    #: v0.1.579 (D495, OGR-Core 0.2.31) -- «Convex Surfaces Only» of the
    #: search that hands the surface over (the Particle Swarm's
    #: ``pso_convex_only``): with the surface checks on, no concave vertex
    #: whatever the Maximum Concave Angle, except one the start already has
    #: (see ``optimize_surface``). Off, as before.
    convex_only: bool = False

    def to_dict(self) -> dict:
        return {"enabled": self.enabled,
                "target": self.target,
                "fos_threshold": self.fos_threshold,
                "max_iterations": self.max_iterations,
                "tolerance": self.tolerance,
                "step_reduction_factor": self.step_reduction_factor,
                "max_concave_angle_deg": self.max_concave_angle_deg,
                "explore_all_vertices": self.explore_all_vertices,
                "snap_shallow_to_slope": self.snap_shallow_to_slope,
                "snap_distance": self.snap_distance,
                "use_surface_checks": self.use_surface_checks,
                "step_fraction": self.step_fraction,
                "min_step_fraction": self.min_step_fraction,
                "seed": self.seed, "densify_to": self.densify_to,
                "move_endpoints": self.move_endpoints,
                "technique": self.technique,
                # only when set, so a dictionary without it reads the same
                **({"convex_only": True} if self.convex_only else {})}

    @classmethod
    def from_dict(cls, d: dict) -> "OptimizeSettings":
        base = cls()
        snap = d.get("snap_distance", base.snap_distance)
        return cls(enabled=bool(d.get("enabled", base.enabled)),
                   target=str(d.get("target", base.target)),
                   fos_threshold=float(
                       d.get("fos_threshold", base.fos_threshold)),
                   max_iterations=int(
                       d.get("max_iterations", base.max_iterations)),
                   tolerance=float(d.get("tolerance", base.tolerance)),
                   step_reduction_factor=float(d.get(
                       "step_reduction_factor", base.step_reduction_factor)),
                   max_concave_angle_deg=float(d.get(
                       "max_concave_angle_deg", base.max_concave_angle_deg)),
                   explore_all_vertices=bool(d.get(
                       "explore_all_vertices", base.explore_all_vertices)),
                   snap_shallow_to_slope=bool(d.get(
                       "snap_shallow_to_slope", base.snap_shallow_to_slope)),
                   snap_distance=(None if snap is None else float(snap)),
                   use_surface_checks=bool(d.get(
                       "use_surface_checks", base.use_surface_checks)),
                   step_fraction=float(
                       d.get("step_fraction", base.step_fraction)),
                   min_step_fraction=float(
                       d.get("min_step_fraction", base.min_step_fraction)),
                   seed=d.get("seed"),
                   densify_to=int(d.get("densify_to", base.densify_to)),
                   # v0.1.529 (D264) -- None is "the module's default",
                   # and bool(None) would have read it as fixed ends
                   move_endpoints=(None if d.get("move_endpoints") is None
                                   else bool(d["move_endpoints"])),
                   technique=str(d.get("technique", base.technique)),
                   convex_only=bool(d.get("convex_only", False)))


@dataclass
class OptimizeReport:
    """What the walk did."""

    initial_fos: float = math.nan
    final_fos: float = math.nan
    iterations: int = 0
    accepted: int = 0
    rejected: int = 0
    passes: int = 0
    notes: dict = field(default_factory=dict)
    #: v0.1.260 (D259) — the technique that produced this report.
    technique: str = TECHNIQUE_MONTE_CARLO

    @property
    def improvement(self) -> float:
        if not (math.isfinite(self.initial_fos)
                and math.isfinite(self.final_fos)):
            return 0.0
        return self.initial_fos - self.final_fos

    @property
    def improved(self) -> bool:
        return self.improvement > 0.0

    def summary(self) -> str:
        # v0.1.349 (D335) -- with its code: the window says it in Spanish
        return SN.search_note(SN.OPT_SUMMARY, initial=self.initial_fos,
                              final=self.final_fos,
                              improvement=self.improvement,
                              iterations=self.iterations,
                              accepted=self.accepted)


# ======================================================================
# From the project's settings
# ======================================================================
def optimize_kwargs(settings) -> dict:
    """Optimize Surfaces arguments of ``settings`` (a ``ProjectSettings``),
    for the NON-CIRCULAR searches.

    v0.1.104 — the third of the same family as ``admissibility_kwargs``
    and ``surface_filter_kwargs``, and it exists for the same reason
    the other two do: thirteen fields were editable, saved to the .ogr
    and read by nobody at all (defect D08, anomaly A9-1). Ticking
    "Optimize Surfaces" on a Block Search stored the tick, showed it
    again on reopening and changed nothing.

    Returns ``{"optimize": None}`` when the box is unticked, so a
    search built from an unticked model is the search it always was,
    argument for argument.

    v0.1.119 — "unticked" is now a question for
    :func:`optimize_enabled_for`, because the setting has three states
    and the default is the third: ``None`` reads on for Simulated
    Annealing and off for the rest, which is the per-method default the
    reference documents.

    Unlike its two siblings this one does NOT travel in ``common``:
    the reference offers the option only for Surface Type =
    Non-Circular, so handing it to Grid, Slope or the CIRCULAR Auto
    Refine would be an argument they can only ignore.

    v0.1.128 — "the circular Auto Refine", because the non-circular
    one now exists and takes this like the other non-circular
    searches. Which of the two is being built is a question about the
    pair, not the method: see ``is_auto_refine_non_circular``.
    """
    if not optimize_enabled_for(settings.search):
        return {"optimize": None}
    return {"optimize": settings_from_project(settings)}


def settings_from_project(settings) -> OptimizeSettings:
    """The project's Optimize Surfaces settings, ticked or not, from
    ``settings`` (a ``ProjectSettings``).

    v0.1.340 (D337) -- this and :func:`optimize_kwargs` were methods of
    ``ProjectSettings``, and the core imported the engine to build the
    object they return. They are the engine's now, word for word.

    v0.1.201 — split out of :meth:`optimize_kwargs` for the explicit
    *Optimize Surfaces...* action, which is itself the request to
    optimise: it read none of these (a hard-coded 400 iterations and
    the defaults for the rest) and had no seed.
    """
    s = settings.search
    return OptimizeSettings(
        enabled=True,
        target=str(s.optimize_target),
        fos_threshold=float(s.optimize_fos_threshold),
        max_iterations=int(s.optimize_max_iterations),
        tolerance=float(s.optimize_tolerance),
        step_reduction_factor=float(s.optimize_step_reduction_factor),
        # Unticked means "concave angles will not be allowed", which is
        # a limit of zero — not "no limit". Reading the unticked box as
        # unconstrained would invert the option.
        max_concave_angle_deg=(
            float(s.optimize_max_concave_angle_deg)
            if s.optimize_max_concave_angle_enabled else 0.0),
        explore_all_vertices=bool(s.optimize_explore_all_vertices),
        snap_shallow_to_slope=bool(s.optimize_snap_shallow_to_slope),
        # Unticked Specify Distance means AUTOMATIC, and the value the
        # box shows means nothing until it is ticked.
        snap_distance=(float(s.optimize_snap_distance)
                       if (s.optimize_snap_shallow_to_slope
                           and s.optimize_snap_specify_distance)
                       else None),
        use_surface_checks=bool(
            s.optimize_use_depth_elevation_concave_checks),
        technique=str(s.optimize_technique),
    )


# ======================================================================
# The geometry of the concave constraint
# ======================================================================
#: v0.1.579 (D495) -- the concave turn below which «Convex Surfaces Only» reads
#: a vertex as straight. Steps A and C of Surface Altering propose surfaces
#: that are convex in exact arithmetic (and B under this box since v0.1.581,
#: D557, which projects its output), and in floating point some come out
#: "concave" by 3e-15 degrees: measured on the swarm of problem 103, 73 of the 179 concave
#: proposals of a run were below 1e-6 degrees. With a ceiling of exactly 0
#: the box refused them for rounding, which steered the optimisation (problem
#: 105 UMO moved from +1.31 to +3.96 % of the reference in Bishop). A
#: millionth of a degree is no geometry anyone draws.
CONVEX_NOISE_DEG = 1e-6

def max_concave_angle_deg(points) -> float:
    """Largest CONCAVE turn of a left-to-right polyline, in degrees.

    Sign convention, and it is the one ``BlockSearch._is_convex_down`` and
    ``SimulatedAnnealingSearch._is_convex`` already use, so the three cannot
    disagree about what "convex" means: with the vertices ordered by
    increasing x, the cross product of two consecutive edges is POSITIVE at
    a vertex that dips like a bowl. That is the shape a sliding mass has,
    and it is what the reference draws as the valid surface.

    A vertex whose cross product is NEGATIVE bends the other way — the
    surface kinks up into the mass — and that is a *concave* angle. Its
    size is how far past straight the polyline turns: 0 degrees on a
    straight line, growing as the kink sharpens.

    Returns 0.0 for a polyline with no concave vertex, and for anything
    with fewer than three points.
    """
    pts = list(points)
    worst = 0.0
    for i in range(1, len(pts) - 1):
        ax = pts[i][0] - pts[i - 1][0]
        ay = pts[i][1] - pts[i - 1][1]
        bx = pts[i + 1][0] - pts[i][0]
        by = pts[i + 1][1] - pts[i][1]
        cross = ax * by - ay * bx
        if cross >= 0.0:
            continue                      # bowl-side turn: not concave
        dot = ax * bx + ay * by
        worst = max(worst, abs(math.degrees(math.atan2(cross, dot))))
    return worst


def _converged(history: list, tolerance: float) -> bool:
    """The reference's convergence criterion, on the right unit.

    Documented as: "when the difference in safety factor between the
    current iteration, and the average safety factor of the last five
    iterations (including the current iteration), is less than the
    Tolerance, then the optimization is considered to have converged".

    **What an "iteration" maps onto here, and why it is not an
    evaluation.** In the reference an iteration MOVES the surface: the
    optimal direction is worked out for a vertex and the vertex is then
    moved, so a run of iterations that barely changes the factor of safety
    really does mean the walk has settled. In this implementation the unit
    of work is a random trial, and most trials are rejected — with the
    documented default tolerance of 1e-9, five consecutive rejections would
    be enough to declare convergence, and five consecutive rejections are
    ordinary at any point in a random walk. The equivalent unit is the PASS
    over the vertices, which is already where the loop decides that nothing
    moved; that is what this window holds.
    """
    if len(history) < _CONVERGENCE_WINDOW:
        return False
    window = history[-_CONVERGENCE_WINDOW:]
    return abs(window[-1] - sum(window) / len(window)) < tolerance


def _densify(points, target: int) -> list:
    """Insert vertices along a polyline until it has ``target`` of them.

    Points are added on the LONGEST segment each time, so the extra
    freedom goes where the surface is least defined instead of bunching
    up at one end.
    """
    pts = list(points)
    while len(pts) < target and len(pts) >= 2:
        lengths = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
        i = lengths.index(max(lengths))
        a, b = pts[i], pts[i + 1]
        pts.insert(i + 1, ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0))
    return pts


#: What ``_walk`` records as the refusal of an evaluation that raised: no
#: reason the catalogue knows, so ``given_refusal`` answers its default.
_RAISED = "raised"


def _start_refusal(evaluator, project):
    """Why the walk could not evaluate its start (v0.1.493, D436).

    By the rule of the door of one surface (``BaseSearch.given_refusal``,
    which ``evaluate_surfaces`` asks): the reason the search recorded, else
    the filters active, else nothing known. Until this version every start
    that came back with nothing was blamed on the slicer, "refused whole",
    a Minimum Area or a weak layer included. Read from ``evaluator``: with
    the surface checks off that is a copy of the search (``_evaluator_for``),
    and the reason is written there. With nothing known -- an evaluation
    that raised, or no reason and no filter -- the sentence of always,
    which is the slicer's most common refusal and claims nothing new.
    """
    # ``_RAISED`` is no key of the catalogue, so it reads as the default
    given = evaluator.given_refusal(project)
    if given.code == SN.REFUSED_DEFAULT:
        return SN.search_note(SN.OPT_START_REFUSED)
    return SN.search_note(SN.OPT_START_REFUSED_BECAUSE,
                          reason=as_nested(given))


def walk_from(result):
    """The surface *Optimize Surfaces* starts from on a finished run: its
    critical one, or the critical one among the admissible when the project
    publishes an inadmissible surface (v0.1.634, D492).

    The walk accepts only admissible surfaces whatever the setting says: it
    chases a lower factor, which is where the impossible ones live. From the
    published surface every trial had to beat an impossible factor, and none
    did: on the demo slope with Block Search, 0 of 103 accepted, where the
    admissible critical surface goes from 1.3159 to 1.0290."""
    crit = getattr(result, "critical", None)
    if (crit is not None and getattr(result, "includes_inadmissible", False)
            and not getattr(crit, "admissible", True)):
        return result.admissible_critical or crit
    return crit


def _evaluator_for(search, opts: "OptimizeSettings"):
    """The object candidates are scored against.

    Normally the search itself, so the optimisation honours exactly the
    same method, slicing and admissibility settings as the search that
    produced the starting surface. With *Use checks for depth, elevation,
    concave surface* off it is a SHALLOW COPY with the two Surface Filters
    cleared — shallow so it shares the method and the caches, and a copy so
    that the caller's search comes out of the optimisation unchanged.
    """
    if opts.use_surface_checks:
        return search
    relaxed = copy.copy(search)
    relaxed.min_elevation = None
    relaxed.min_depth = None
    return relaxed


def _ground_y(ground_vertices, x: float) -> Optional[float]:
    """Ground elevation at ``x``, or None outside the profile.

    v0.1.114 — through :func:`envelope_y_at`, because the profile steps at a
    vertical face and this used to return on the FIRST segment spanning
    ``x``. It already knew a vertical segment is worth its top end; what it
    did not know is that the segment BEFORE the step also spans that
    abscissa and comes first, so at the foot of a wall it answered with the
    bench and never reached the step at all.
    """
    vs = ground_vertices
    if not vs:
        return None
    if x < vs[0].x:
        return vs[0].y if abs(x - vs[0].x) < 1e-9 else None
    from ogr_core.geometry import Polyline, envelope_y_at
    y = envelope_y_at(Polyline(vertices=list(vs)), x)
    if y is not None:
        return y
    return vs[-1].y if abs(x - vs[-1].x) < 1e-9 else None


def _snap_shallow(project, points, distance: Optional[float]):
    """Lift near-surface vertices onto the ground and trim flush ends.

    "This will automatically remove very shallow portions at the ends of
    the slip surface, and the safety factor will be re-calculated."

    Returns ``(points, moved, distance_used)``; ``points`` is unchanged and
    ``moved`` is 0 when there is nothing shallow, so the caller can skip the
    re-evaluation. The two END vertices are never candidates: they lie on
    the ground by construction, which is not the artefact this option exists
    to remove.
    """
    from ogr_core.geometry import ground_surface

    external = project.external_boundary()
    if external is None:
        return list(points), 0, distance
    ground = list(ground_surface(external).vertices)
    if len(ground) < 2:
        return list(points), 0, distance
    if distance is None:
        relief = max(v.y for v in ground) - min(v.y for v in ground)
        distance = _SNAP_AUTO_REL_DEPTH * relief
    if distance <= 0.0:
        return list(points), 0, distance

    pts = list(points)
    moved = 0
    for i in range(1, len(pts) - 1):
        gy = _ground_y(ground, pts[i][0])
        if gy is None:
            continue
        if 0.0 <= gy - pts[i][1] < distance:
            pts[i] = (pts[i][0], gy)
            moved += 1
    if not moved:
        return list(points), 0, distance

    # Trim the flush run at each end: a vertex that now sits ON the ground
    # makes everything outside it a zero-thickness sliver, and that sliver
    # is precisely what was being removed.
    def _on_ground(p) -> bool:
        gy = _ground_y(ground, p[0])
        return gy is not None and abs(gy - p[1]) < 1e-9

    while len(pts) > 3 and _on_ground(pts[1]):
        pts.pop(0)
    while len(pts) > 3 and _on_ground(pts[-2]):
        pts.pop()
    return pts, moved, distance


# ======================================================================
#: v0.1.252 (D251) — why a critical surface cannot be optimised, as a key:
#: the interface translates it, the API words it.
OPTIMISE_A_CIRCLE = "circle"
OPTIMISE_A_WEAK_LAYER = "weak_layer"


def walk_start(surface):
    """The surface the random walk moves when it optimises ``surface``, or
    None when there is none.

    A plain polyline is its own start. v0.1.528 (D260) — a surface clipped
    onto a weak layer is walked through its BASE: the clipped shape is not a
    surface of its own but the base read through the joints, and the search
    clips it again on every evaluation, picking the worst case of the layer
    subsets (``criticality_key``, D374). So walking the base is walking the
    clipped surface, and every step comes back clipped. Until this version
    the search dropped such a critical surface from *Optimize Surfaces*
    without a word, so the box changed nothing (rule 7), and the menu and
    the agent refused it. The base must itself be a polyline: a weak-layer
    surface over a circle is a circle to the walk.
    """
    if getattr(surface, "polyline", None) is not None:
        return surface
    from ogr_slip2d.surface import WeakLayerSurface

    if isinstance(surface, WeakLayerSurface):
        base = surface.base
        if getattr(base, "polyline", None) is not None:
            return base
    return None


def optimisation_refusal(surface) -> Optional[str]:
    """Why ``surface`` cannot be optimised, as a key, or None when it can.

    ``optimize_surface`` moves the vertices of a plain polyline: what it
    walks is :func:`walk_start`. v0.1.252 (D251) — the interface and the API
    each asked ``hasattr(surface, "polyline")`` on their own and each
    answered "the critical surface of this method is a circle", which is
    wrong for a weak-layer surface. ONE question, asked by both, with an
    answer that names what the surface is.

    v0.1.528 (D260) — a weak-layer surface over a polyline base is no longer
    refused: its base is walked. Over a circular base it is refused as a
    circle, because a circle is what would have to move;
    ``OPTIMISE_A_WEAK_LAYER`` is left for a base that is neither.
    """
    if walk_start(surface) is not None:
        return None
    from ogr_slip2d.surface import SlipCircle, WeakLayerSurface

    if isinstance(surface, WeakLayerSurface):
        if isinstance(surface.base, SlipCircle):
            return OPTIMISE_A_CIRCLE
        return OPTIMISE_A_WEAK_LAYER
    return OPTIMISE_A_CIRCLE


def optimize_surface(project, search, surface, settings=None, *,
                     progress_cb=None):
    """Random-walk a non-circular surface towards a lower factor.

    Greco, V.R. (1996), "Efficient Monte Carlo technique for locating
    critical slip surface", *Journal of Geotechnical Engineering* 122(7),
    517-525. A similar algorithm is given by Husein Malkawi, Hassan and
    Sarma (2001).

    Args:
        project: the model (never modified).
        search: a configured search object, used only to evaluate
            candidates — so the optimisation honours exactly the same
            method, slicing and admissibility settings as the search that
            produced the starting surface.
        surface: the starting :class:`SlipSurface`.
        settings: :class:`OptimizeSettings`.
        progress_cb: ``(evaluations, max_iterations)`` before each
            evaluation (v0.1.366, D362), or None. It reports and may stop
            the walk by raising; it changes nothing the walk computes.

    Returns ``(best_surface, best_result, report)``.
    """
    opts = settings or OptimizeSettings()
    rep = OptimizeReport(technique=str(opts.technique))
    if opts.technique not in TECHNIQUES:
        # v0.1.260 (D259) — refused here as well as in
        # ``check_analysis_settings``, because scripts reach this function
        # without going through an analysis. ``error`` is the key the menu
        # action stops on.
        rep.notes["error"] = SN.search_note(
            SN.OPT_UNKNOWN_TECHNIQUE, technique=opts.technique,
            choices=", ".join(TECHNIQUES))
        return surface, None, rep
    rng = random.Random(opts.seed)

    pts = [(v.x, v.y) for v in surface.polyline.vertices]
    if opts.densify_to and len(pts) < opts.densify_to:
        pts = _densify(pts, opts.densify_to)
    if len(pts) < 3:
        rep.notes["error"] = SN.search_note(SN.OPT_THREE_VERTICES)
        return surface, None, rep

    # v0.1.385 (V7) — the walk evaluates thousands of surfaces against the
    # same model, which it never changes: frozen, as inside a search run,
    # where this is nothing because the run has frozen it already. Entered
    # BEFORE the evaluator is chosen: the shallow copy ``_evaluator_for``
    # makes takes the weak-band cache as it finds it, and the freeze empties
    # it first. A model where freezing raises walks unfrozen, and its start
    # is refused as it always was.
    from .search import add_run_counters, frozen_evaluation, run_counters
    with frozen_evaluation(search, project):
        evaluator = _evaluator_for(search, opts)
        if evaluator is search:
            return _walk(project, search, evaluator, surface, opts, rep, rng,
                         pts, progress_cb)
        # v0.1.537 (D379) -- the copy counts its refusals in its own
        # ``__dict__`` (they are integers), and ``BaseSearch.run`` writes the
        # notes from the SEARCH's counters after the optimisation: with the
        # surface checks off, 277 bases above the ground on the demo slope
        # left no note, where with them on the note is written. Brought back
        # as the difference over the walk, like the grid's workers (D255),
        # also when the walk is stopped. The notes need nothing: the copy
        # shares the search's list.
        before = run_counters(evaluator)
        try:
            return _walk(project, search, evaluator, surface, opts, rep, rng,
                         pts, progress_cb)
        finally:
            after = run_counters(evaluator)
            add_run_counters(search, {name: after[name] - before[name]
                                      for name in after})


def _walk(project, search, evaluator, surface, opts, rep, rng, pts,
          progress_cb):
    """The walk of :func:`optimize_surface` from its starting points, under
    its freeze (v0.1.385, V7: moved here unchanged). ``evaluator`` is what
    ``_evaluator_for`` chose, inside the freeze (v0.1.537, D379)."""
    from ogr_core.geometry import Polyline, Vertex
    from ogr_slip2d.surface import SlipSurface

    # v0.1.465 (D357) -- Sarma's data per vertex go with every surface of
    # the walk: a datum applies while its vertex has not moved, and one the
    # walk moved away is said (``method.sarma_vertex_data_unused``). Built
    # fresh, they were lost on the first step without a word (the review of
    # v0.1.465).
    carried = {"vertex_angles": getattr(surface, "vertex_angles", None),
               "vertex_strength": getattr(surface, "vertex_strength", None)}

    def _make(points):
        return SlipSurface(polyline=Polyline(
            vertices=[Vertex(x, y) for x, y in points], closed=False),
            **carried)

    from ogr_core.progress import checkpoint

    def _evaluate(points):
        # v0.1.366 (D362) — every evaluation is a point where the walk can
        # be watched and stopped: both techniques evaluate through here
        if progress_cb is not None:
            progress_cb(min(rep.iterations, opts.max_iterations),
                        opts.max_iterations)
        else:
            checkpoint()
        surface_ = _make(points)
        # v0.1.129 — the walk may not leave the focus. This callback goes
        # STRAIGHT to ``evaluate_surface``, so until now it was the one
        # door in the engine that a focus object could not see, and it is
        # the last one: the reference optimises every non-circular result
        # it publishes, so the optimised surface is the one a bank row
        # actually compares. A walk free to wander off the focus would
        # have handed back a surface for a different case than the one the
        # model declares — which is defect D33 arriving through the back
        # door after being closed at the front.
        #
        # A rejected step is simply not taken: ``None`` is what this
        # callback already returns for a surface that cannot be evaluated,
        # and the walk treats both the same way.
        rejects = getattr(evaluator, "_focus_rejects", None)
        if rejects is not None and rejects(surface_):
            # v0.1.493 (D436) -- recorded, so a start the focus removed is
            # said to be that and not blamed on the slicer
            from .search import REFUSED_OUTSIDE_FOCUS
            evaluator._last_refusal = REFUSED_OUTSIDE_FOCUS
            return None
        try:
            return evaluator.evaluate_surface(project, surface_)
        except Exception:  # noqa: BLE001
            # Nothing is known of why: the start says the default, and no
            # reason left by an earlier evaluation is read as this one's.
            evaluator._last_refusal = _RAISED
            return None

    # v0.1.187 — ONE message used to cover two different facts, and the
    # bank read it as a third. D161 was written as "the walk steps onto a
    # surface it cannot evaluate": it does not, and cannot — ``_score``
    # returns None for such a step and the loop below simply does not take
    # it. What happens is that the walk never STARTS, and the two ways it
    # can fail to start say opposite things about the answer:
    #
    #   * nothing came back at all — the slicer refused the polyline
    #     whole, which since v0.1.100 is what happens if it rises above
    #     the ground ANYWHERE. A ten-thousandth is enough, so this is
    #     usually a surface that arrived degraded, and the factor is
    #     MISSING;
    #   * a result came back WITHOUT a factor of safety — the surface is
    #     fine and the method has no answer for it (Spencer with no
    #     lambda bracket, say). Nothing is missing here: that IS the
    #     answer, and reporting it as a gap invites someone to go looking
    #     for a number that does not exist.
    #
    # The ``error`` key keeps its name in both cases because the menu
    # action short-circuits on it (``MainWindow._optimize_surfaces``); the
    # distinction goes in a key of its own.
    best_res = _evaluate(pts)
    if best_res is None or not best_res.is_valid:
        if opts.densify_to and len(pts) > len(surface.polyline.vertices):
            rep.notes["start_densified_to"] = len(pts)
        if best_res is None:
            rep.notes["error"] = _start_refusal(evaluator, project)
        else:
            # v0.1.349 (D335) -- the reason with the code D314 gave it;
            # ``start_invalid`` keeps the sentence, which callers read
            motivo = SN.reason_of(best_res)
            rep.notes["start_invalid"] = motivo["text"]
            rep.notes["error"] = SN.search_note(SN.OPT_START_INVALID,
                                                reason=motivo)
        # The surface returned is the one that was EVALUATED, densified
        # points and all. Handing back the undensified original described
        # a different surface from the result beside it, and a caller that
        # archived both stored two answers to two different questions.
        return _make(pts), best_res, rep
    rep.initial_fos = best_res.fos
    best_fos = best_res.fos
    best_pts = list(pts)

    # v0.1.127 — the walk descends the RUN's objective, which is the
    # factor of safety unless a seismic mode is on. Two variables and not
    # one because they are two different things: ``best_score`` is what
    # the walk minimises, and ``rep.initial_fos`` / ``rep.final_fos`` are
    # what the report SAYS, and a report that printed a critical seismic
    # coefficient under a heading reading "factor of safety" would be
    # exactly the contradiction this version went and removed from the
    # Interpret window and the terminal.
    #
    # Without this the walk would drag vertices towards a low factor of
    # safety while the run reported the Ky of wherever they ended up —
    # an optimisation optimising something nobody asked for.
    def _objective(res):
        scorer = getattr(evaluator, "score", None)
        return scorer(res) if scorer is not None else res.fos

    best_score = _objective(best_res)

    # The concave ceiling. The limit applies to "slip surfaces generated by
    # the optimization search", so it may not be allowed to outlaw the
    # surface the search HANDED us: a Block Search wedge can already carry a
    # sharper kink than 5 degrees, and a ceiling below it would reject every
    # candidate and turn the walk into a silent no-op. The ceiling is
    # therefore the looser of the two.
    concave_ceiling = math.inf
    if opts.use_surface_checks:
        concave_ceiling = max(float(opts.max_concave_angle_deg),
                              max_concave_angle_deg(pts))
    # v0.1.579 (D495) -- «Convex Surfaces Only» of the search that handed
    # the surface over: no concave turn beyond the one the start already
    # has, by the same reasoning as above (0 for a convex start, which is
    # every surface of the Particle Swarm, whose particles are circles).
    # Only with the surface checks on, as the reference documents under
    # Optimize Surfaces: «Use checks for depth, elevation, concave surfaces»
    # makes the optimisation use the Surface Options of the search method.
    if opts.use_surface_checks and getattr(opts, "convex_only", False):
        concave_ceiling = min(concave_ceiling, max(max_concave_angle_deg(pts),
                                                   CONVEX_NOISE_DEG))

    def _finish(best_pts, best_fos, best_res, best_score):
        """The epilogue both techniques share: Snap Shallow Surfaces to
        Slope, then the report. v0.1.260 (D259) — a function so that
        Surface Altering ends exactly as the random walk does and the walk's
        own code above it did not have to move."""
        # Snap Shallow Surfaces to Slope — after the walk, on its answer,
        # and then re-evaluated, because the factor of safety belongs to the
        # surface as finally shaped. It may come out HIGHER: that is the
        # whole point of the option, and the reference's own example shows
        # it (1.644 to 1.658).
        if opts.snap_shallow_to_slope:
            snapped, moved, used = _snap_shallow(
                project, best_pts, opts.snap_distance)
            if moved:
                res = _evaluate(snapped)
                rep.notes["snap_distance"] = used
                rep.notes["snapped_vertices"] = moved
                if res is not None and res.is_valid:
                    rep.notes["fos_before_snap"] = best_fos
                    best_pts, best_fos, best_res = snapped, res.fos, res
                    best_score = _objective(res)
                else:
                    rep.notes["snap"] = SN.search_note(SN.OPT_SNAP_FAILED)
        rep.final_fos = best_fos
        return _make(best_pts), best_res, rep

    if opts.technique == TECHNIQUE_SURFACE_ALTERING:
        from .surface_altering import SaoContext, alter
        best_pts, best_res, best_fos, best_score = alter(SaoContext(
            project=project, opts=opts, rep=rep, evaluate=_evaluate,
            objective=_objective, start_pts=list(pts), start_res=best_res,
            start_score=best_score, concave_ceiling=concave_ceiling,
            windows=getattr(search, "slope_limit_sets", None)))
        return _finish(best_pts, best_fos, best_res, best_score)

    length = sum(math.dist(a, b) for a, b in zip(pts, pts[1:])) or 1.0
    step = length * opts.step_fraction
    min_step = length * opts.min_step_fraction
    # Clamped to (0, 1): 1.0 would never refine the step and 0.0 would drop
    # it to the floor on the first unproductive pass.
    reduction = min(max(float(opts.step_reduction_factor), 0.01), 0.99)

    move_ends = ends_move(opts)
    first = 0 if move_ends else 1
    last = len(pts) if move_ends else len(pts) - 1

    # v0.1.258 (D244) — a free end moves ALONG the ground. Until now it
    # moved in the plane like any vertex, and the slicer accepted an end
    # inside the soil: on verification problem 15 the walk buried both ends
    # in six runs out of six and reached 0.29-0.35 where the published
    # values for this slope lie between 0.39 and 0.44. Greco (1996) checks
    # the moved surface "with respect to the boundaries" and re-updates
    # it, and the ends of a slip surface are points of the slope; the
    # Simulated Annealing of this engine already slides its ends along the
    # profile (``search._moved``). The same two random numbers are drawn
    # as before: only what is done with them at an end changes.
    _ground_line = None
    if move_ends:
        from ogr_slip2d import slicer as _slicer
        ext = project.external_boundary()
        if _slicer.END_ON_GROUND and ext is not None:
            from ogr_core.geometry import ground_surface
            _ground_line = ground_surface(ext)

    def _moved(i, base, angle, mag):
        x = base[i][0] + mag * math.cos(angle)
        if _ground_line is not None and i in (0, len(base) - 1):
            from ogr_core.geometry import envelope_y_at
            y = envelope_y_at(_ground_line, x, side=1 if i == 0 else -1)
            if y is None:
                y = envelope_y_at(_ground_line, x)
            return None if y is None else (x, y)
        return (x, base[i][1] + mag * math.sin(angle))

    #: v0.1.532 (D472) -- the cheap rejections, counted by rule, for the
    #: note a walk that never reached ``_score`` leaves behind
    turned_away = {"x_order": 0, "concave": 0, "off_ground": 0}

    def _admissible(trial, i) -> bool:
        """Cheap rejections, before an evaluation is spent on them."""
        # x must stay strictly increasing: a surface that doubles back is
        # not a valid failure mechanism, and generating one would waste an
        # evaluation on a candidate the filters reject.
        if i > 0 and trial[i][0] <= trial[i - 1][0]:
            turned_away["x_order"] += 1
            return False
        if i < len(trial) - 1 and trial[i][0] >= trial[i + 1][0]:
            turned_away["x_order"] += 1
            return False
        if max_concave_angle_deg(trial) <= concave_ceiling:
            return True
        turned_away["concave"] += 1
        return False

    def _score(trial):
        """Evaluate one candidate. None when it is not usable."""
        res = _evaluate(trial)
        rep.iterations += 1
        # Admissibility matters most here: optimisation chases a LOWER
        # factor, which is exactly where kinematically impossible surfaces
        # live.
        if (res is None or not res.is_valid
                or not getattr(res, "admissible", True)):
            rep.rejected += 1
            return None
        return res

    history: list = []
    stalled = 0                      # v0.1.527 (D261), see _STALL_PASSES
    while rep.iterations < opts.max_iterations:
        rep.passes += 1
        evaluated_before = rep.iterations
        order = list(range(first, last))
        rng.shuffle(order)
        improved_this_pass = False

        if opts.explore_all_vertices:
            # "the optimal direction of movement will be determined for each
            # vertex, and all vertices will be moved at once". The reference
            # does not say how that direction is found; here each vertex is
            # probed with a small random fan and the best probe is REMEMBERED
            # rather than committed, so the pass ends with one combined move
            # that is accepted or rejected whole.
            proposal = list(best_pts)
            for i in order:
                if rep.iterations >= opts.max_iterations:
                    break
                local_best = None
                local_score = best_score
                for _probe in range(_EXPLORE_PROBES):
                    if rep.iterations >= opts.max_iterations:
                        break
                    angle = rng.uniform(0.0, 2.0 * math.pi)
                    mag = rng.uniform(0.2, 1.0) * step
                    trial = list(best_pts)
                    moved = _moved(i, best_pts, angle, mag)
                    if moved is None:
                        turned_away["off_ground"] += 1
                        continue
                    trial[i] = moved
                    if not _admissible(trial, i):
                        continue
                    res = _score(trial)
                    if res is None:
                        continue
                    if _objective(res) < local_score:
                        local_score = _objective(res)
                        local_best = trial[i]
                        # Counted as accepted although the move is only
                        # REMEMBERED here, not committed: it is a move the
                        # walk decided to take, and leaving it uncounted
                        # would break the report's own arithmetic
                        # (accepted + rejected == iterations) in this mode
                        # and no other.
                        rep.accepted += 1
                    else:
                        rep.rejected += 1
                if local_best is not None:
                    proposal[i] = local_best
            if proposal != best_pts and rep.iterations < opts.max_iterations:
                if max_concave_angle_deg(proposal) <= concave_ceiling:
                    res = _score(proposal)
                    if res is not None and _objective(res) < best_score:
                        best_score = _objective(res)
                        best_fos, best_pts, best_res = res.fos, proposal, res
                        rep.accepted += 1
                        improved_this_pass = True
                    elif res is not None:
                        rep.rejected += 1
        else:
            for i in order:
                if rep.iterations >= opts.max_iterations:
                    break
                angle = rng.uniform(0.0, 2.0 * math.pi)
                mag = rng.uniform(0.2, 1.0) * step
                trial = list(best_pts)
                moved = _moved(i, best_pts, angle, mag)
                if moved is None:
                    turned_away["off_ground"] += 1
                    continue
                trial[i] = moved
                if not _admissible(trial, i):
                    continue
                res = _score(trial)
                if res is None:
                    continue
                if _objective(res) < best_score:
                    best_score = _objective(res)
                    best_fos = res.fos
                    best_pts = trial
                    best_res = res
                    rep.accepted += 1
                    improved_this_pass = True
                else:
                    rep.rejected += 1

        # v0.1.127 — the OBJECTIVE, not the factor of safety. A
        # stopping rule has to watch the quantity the walk is descending;
        # watching a different one is how a walk stops while the thing it
        # was minimising is still falling. The reference words its
        # criterion as "the difference in safety factor" because until
        # now there was nothing else to descend.
        #
        # NOTE, and it is the cost of the choice: with a seismic mode on,
        # the user's Tolerance is then a tolerance on Ky, whose scale is
        # an order of magnitude below a factor of safety. Said in the
        # changelog, because a setting that quietly changes what it
        # measures is the fault this project keeps finding.
        history.append(best_score)
        # Asked on EVERY pass, improving or not, because that is what the
        # criterion says: it compares the current factor of safety with the
        # average of the last five and stops when they agree. Asking only
        # on unproductive passes would subordinate the user's Tolerance to
        # this module's own step schedule, so a walk told to stop once the
        # factor moves by less than 0.01 would carry on until the step hit
        # its floor — a setting overruled by a detail it knows nothing
        # about, which is rule 7 in miniature.
        if _converged(history, opts.tolerance):
            break
        # v0.1.527 (D261) -- after the criterion, so it can only stop a walk
        # the criterion would not: see ``_STALL_PASSES``
        stalled = stalled + 1 if rep.iterations == evaluated_before else 0
        if stalled >= _STALL_PASSES:
            break
        if improved_this_pass:
            continue
        if step > min_step:
            # A whole pass without improvement: shrink the step rather than
            # stop, because the surface may simply need finer moves. The
            # convergence window is CLEARED, not carried across — a finer
            # step is a fresh chance, and counting passes that failed at the
            # coarse step towards convergence would end the run before the
            # fine one had been tried at all.
            step = max(step * reduction, min_step)
            history.clear()
            stalled = 0              # a finer step is a fresh chance here too

    if rep.iterations == 0:
        rep.notes[NO_TRIAL_EVALUATED] = _no_trial_note(
            rep.passes, turned_away, concave_ceiling)
    return _finish(best_pts, best_fos, best_res, best_score)


#: v0.1.532 (D472) -- the key of ``OptimizeReport.notes`` under which a walk
#: that did not evaluate a single trial says so. The search, the menu and the
#: agent read it there.
NO_TRIAL_EVALUATED = "no_trial_evaluated"


def _no_trial_note(passes, turned_away, ceiling):
    """Why the walk returned its start without trying anything: every trial
    it drew was turned away before ``_score``, counted by the rule that
    turned it away.

    v0.1.532 (D472) -- such a walk came back with the start, 0 iterations and
    no note, and every door read that as "no improvement found", which a
    reader takes to mean the start was already optimal. Nothing was compared
    with it. The note appears only when ``rep.iterations`` is 0, so a walk
    that evaluated even one trial says what it said before, bit for bit.
    """
    parts = []
    if turned_away["x_order"]:
        parts.append(SN.nested_search_note(SN.OPT_TURNED_X_ORDER,
                                           n=turned_away["x_order"]))
    if turned_away["concave"]:
        # a ceiling of 0 is the unticked box (``settings_from_project``), and
        # the rule that confuses most: named as such
        if ceiling > 0.0:
            parts.append(SN.nested_search_note(
                SN.OPT_TURNED_CONCAVE, n=turned_away["concave"],
                ceiling=float(ceiling)))
        else:
            parts.append(SN.nested_search_note(
                SN.OPT_TURNED_CONCAVE_NONE, n=turned_away["concave"]))
    if turned_away["off_ground"]:
        parts.append(SN.nested_search_note(SN.OPT_TURNED_OFF_GROUND,
                                           n=turned_away["off_ground"]))
    return SN.search_note(SN.OPT_NO_TRIAL_EVALUATED, passes=passes,
                          drawn=sum(turned_away.values()), parts=parts)
