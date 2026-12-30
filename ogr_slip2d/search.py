# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
Slip-surface search engines.

Two search strategies are provided:

    - :class:`GridSearch` — grid of circle centres × radius increments.
      Classical "Swedish" search for circular surfaces.
    - :class:`SlopeSearch` — sample circles that emerge at the toe of
      the slope with random angles / radii.

Both return a :class:`SearchResult` containing every evaluated surface
sorted by ascending Factor of Safety.

Author: Samuel Sáez López
"""
from __future__ import annotations

import contextlib
import math
import random
import struct
from abc import ABC, abstractmethod
from dataclasses import dataclass, field, replace
from typing import Callable, Optional

from ogr_core.geometry.slip_circle import REVERSE_CURVATURE_SIDE
from ogr_core.project import Project
from ogr_core.project.settings import SurfaceType, WeakLayerHandling

from .failure_direction import slope_face, steepest_face_index  # noqa: F401
from .methods import LEMMethod, LEMResult
from . import messages as msg
from . import search_note_messages as SN
from .rapid_drawdown import RapidDrawdownError, drawdown_gap
from .slicer import (REFUSED_BASE_ABOVE_GROUND, REFUSED_END_ABOVE_GROUND,
                     REFUSED_END_BELOW_GROUND, REFUSED_ORPHAN_MATERIAL,
                     REFUSED_OUTSIDE_MODEL, TOUCHED_MODEL_EDGE,
                     slice_surface)
from .slice_store import (SliceRecords, SpilledSlices, rehydrate,
                          rehydrate_special, wants_store)
from .surface import SlipCircle, WeakLayerSurface, lowest_elevation


#: v0.1.261 (D263) — a surface refused because an end daylights outside
#: the Slope Limits, and a circle refused because it does not cut the
#: ground twice. The second is the reference's −101 in its own words
#: («Only one (or none) slip surface / slope intersections»); the first is
#: its −113 (v0.1.496, D435: «Slip surface intersects the External Boundary
#: outside of user-defined Slope Limits», when it does intersect within the
#: default ones, the ends of the profile, which every surface refused here
#: does: one that cuts the ground nowhere is ``misses_ground`` before).
#: Neither is a slicer reason, so they live here and not in ``slicer``.
#:
#: v0.1.495 (D434) — but the circles of a grid centre with no valid radius
#: are not −101, whatever refuses them: they are the reference's −1000 («No
#: valid slip surface is generated»), ``_no_valid_radius``. In Ej_1 all of
#: its 231 −1000 are those (the column x = 120), and every
#: ``misses_ground`` of the grids measured came from such a centre.
REFUSED_OUTSIDE_SLOPE_LIMITS = "outside_slope_limits"
REFUSED_MISSES_GROUND = "misses_ground"

#: v0.1.445 (D420) — a circle all of whose masses leave the External
#: Boundary between their two crossings with the ground, and one all of
#: whose masses lie inside the zone of the user's Tension Crack boundary.
#: The first is the reference's -103 (the other half of that code is
#: ``REVERSE_CURVATURE_SIDE``); both were dropped in ``_candidate_surfaces``
#: with no reason recorded, and the note of a hand-drawn circle then
#: blamed a filter or said it "does not meet the ground twice".
REFUSED_LEAVES_EXTERNAL = "leaves_external"
REFUSED_TENSION_CRACK_ZONE = "tension_crack_zone"

#: v0.1.446 (D403) — a surface left with no piece, one of them at least
#: refused by the ceiling on a weak-layer clip's base angle
#: (``_base_angle_ok``), which said so only in the run's note.
REFUSED_WEAK_LAYER_STEEP = "weak_layer_steep"

#: v0.1.493 (D436) -- a surface a focus object of the search excludes,
#: recorded by Optimize, which asks the focus before it evaluates its start.
REFUSED_OUTSIDE_FOCUS = "outside_focus"

#: v0.1.446 (D403) — the slicer's counts the note "no valid surface" names,
#: with their fragments. The note is of the SEARCH: ``run`` takes these
#: before the user's surfaces, which have a note of their own each.
_SLICER_COUNTS = (("_outside_model", SN.R_LEFT_MODEL),
                  ("_orphan_material", SN.R_ORPHAN),
                  ("_unsliceable", SN.R_UNSLICEABLE))

#: v0.1.349 (D335) -- a note of the search, with its code
_snote = SN.search_note

#: v0.1.261 (D255) — every counter a run keeps ON THE SEARCH rather than
#: on its result. One list, read by ``BaseSearch.run`` to reset them and
#: by ``_parallel_grid_run`` to bring them back from the workers: a
#: counter added to one place and not the other is exactly how the
#: parallel grid lost all of them (99 notes in series, 0 in parallel, on
#: the 109 of the verification bank).
_RUN_COUNTERS = ("_unsliceable", "_outside_model", "_orphan_material",
                 "_on_model_edge",
                 "_end_below_ground", "_end_above_ground",
                 "_base_above_ground", "_outside_slope_limits",
                 "_misses_ground", "_leaves_external",
                 # v0.1.464 (D357): surfaces whose wedges were refused
                 "_wedges_refused",
                 # v0.1.495 (D434): circles of a centre with no valid radius
                 "_no_valid_radius")


def run_counters(search) -> dict:
    """The value of every counter of ``_RUN_COUNTERS`` on ``search`` now.

    v0.1.537 (D379) -- with :func:`add_run_counters`, the one way a copy of
    the search hands back what it counted: the grid's workers (D255) and
    the walk of Optimize with the surface checks off."""
    return {name: getattr(search, name, 0) or 0 for name in _RUN_COUNTERS}


def add_run_counters(search, increments) -> None:
    """Add ``increments`` (counter name → count) to ``search``'s own."""
    for name, value in (increments or {}).items():
        if value:
            setattr(search, name, (getattr(search, name, 0) or 0) + value)


#: v0.1.445 (D420) — the counters the census reads (``run`` copies them onto
#: the result at the D263 point): rejections of the SEARCH's population that
#: leave no evaluation. A step that is not a member of that population — the
#: Slope Search's refinement walk, which counts in neither ``valid_count`` nor
#: ``invalid_count`` when it fails — must leave them as it found them, or the
#: census codes circles the population does not have (measured: every -101
#: of a Slope Search on Ej_1, Ej_2 and the demo slope came from the walk).
#: The slicer's counters are NOT here: their notes speak of every surface the
#: run sliced, the walk's included.
_CENSUS_COUNTERS = ("_outside_slope_limits", "_misses_ground",
                    "_leaves_external", "_no_valid_radius")

#: v0.1.426 (D377) — ``_last_refusal`` not written by an evaluation.
_UNTOUCHED = object()


class _NoValidRadius(tuple):
    """The ``(r_min, r_max)`` of a grid centre with NO valid radius
    (v0.1.495, D434): the same two numbers as always, marked.

    The grid still emits ``rinc + 1`` circles there, so its population stays
    ``(nx+1)(ny+1)(rinc+1)``, and the reference does the same (eleven
    circles of R = 5 at Ej_1's (120, 30)). None of them is a slip surface:
    the reference codes them −1000, "no valid slip surface is generated",
    and so does the census (:meth:`GridSearch._evaluate_without_radius`).
    Two ways to be one: with one window the nearest point of the slope
    surface is a limit point (``d_min == d_max``), so every radius reaches
    the surface only there; with two, no radius at all is valid
    (``r_lo is None``).
    """


def _bits_key(values) -> tuple:
    """A memo key for a candidate: the exact bits of its coordinates, and
    their types. Bits and not ``==``: 0.0 and -0.0 are equal and are not
    the same candidate (v0.1.426, D377)."""
    values = list(values)
    return (struct.pack("<%dd" % len(values), *values),
            tuple(map(type, values)))


# ----------------------------------------------------------------------
def _normalise_slope_limits(value) -> Optional[tuple]:
    """The Slope Limits as a tuple of ``(lo, hi)`` windows, left to right.

    v0.1.146 (defect D50) — accepts either shape, because both are in use:
    the bare ``(x_left, x_right)`` pair every caller wrote before this
    existed, and a sequence of pairs for the two-window case. Returning one
    shape means the readers below never have to ask which they got.

    ``None`` in, ``None`` out: automatic limits, derived from the ground.
    """
    if value is None:
        return None
    items = list(value)
    if not items:
        return None
    if not isinstance(items[0], (list, tuple)):
        # The historic single pair.
        lo, hi = sorted(float(v) for v in items)
        return ((lo, hi),)
    sets = []
    for pair in items:
        lo, hi = sorted(float(v) for v in pair)
        sets.append((lo, hi))
    sets.sort()
    return tuple(sets) or None


def _slope_limits_hull(sets) -> Optional[tuple]:
    """The span from the leftmost limit to the rightmost one.

    This is what GENERATION wants. The reference builds the "slope surface"
    — the piece of ground a search samples from — between the limits, and
    with two windows it searches "each set of limits independently, as well
    as BETWEEN the two", so the ground worth sampling runs from one end to
    the other. With a single window the hull IS that window, which is why
    the five generation clips did not have to change for D50.
    """
    if not sets:
        return None
    return (sets[0][0], max(hi for _, hi in sets))


def _within_slope_limits(x: float, sets, tol: float) -> bool:
    """Does an abscissa daylight inside one of the Slope Limit windows?

    This is FILTERING, and it is membership, not pairing: the reference
    states that with two sets there is "no explicit logic to force slip
    surfaces to enter and exit in the two limits" — both ends may land in
    the same window. Defect D50 measured the two readings on the reference
    bank's two-window problem and they gave the identical critical circle,
    so nothing published discriminates between them; the documented one is
    the one implemented.

    ``tol`` is the caller's, deliberately. The three filter sites came into
    v0.1.146 with three different tolerances (one relative, two absolute)
    and unifying them would move numbers that this defect is not about.
    """
    if not sets:
        return True
    return any(lo - tol <= x <= hi + tol for lo, hi in sets)


def _base_kwargs(legacy: dict) -> dict:
    """The :class:`BaseSearch` arguments every search takes by keyword.

    v0.1.102 — these are PROJECT settings, not per-search ones, so all six
    strategies accept them and all six used to pop them out of their own
    ``**legacy_kwargs`` with the same four lines copied six times.

    Consolidated because the copies were not merely repetitive, they were
    the trap: a new shared argument added to ``build_search`` lands in
    ``**legacy_kwargs`` and is **absorbed without a word**. That is how
    anomaly A37-1 would have happened a second time, one search at a time.
    Here it can only be forgotten once, and a test walks the six branches
    to make sure it has not been.
    """
    # v0.1.192 (D179) — ``tensile_tolerance`` is RETIRED, and consumed here
    # instead of left in ``legacy`` so that an old call passing it by name
    # still builds. It was the tolerance of the interslice-tension filter of
    # v0.1.24 ("5 % of max|E|"), which v0.1.32 replaced by the Tensile Stress
    # Check on slice BASES; from then on every search stored it and none read
    # it. Since v0.1.191 its name also reads as the tensile strength that
    # version introduced, which is the MATERIAL's
    # (``StrengthModel.tensile_strength``) and never was this. Discarded
    # rather than refused, as ``temperature_factor`` is, because the defect
    # report that retired it requires old calls passing it to keep working.
    legacy.pop("tensile_tolerance", None)
    return {
        "reject_tensile": bool(legacy.pop("reject_tensile", False)),
        "tensile_percent": float(legacy.pop("tensile_percent", 95.0)),
        "check_m_alpha": bool(legacy.pop("check_m_alpha", True)),
        "min_elevation": legacy.pop("min_elevation", None),
        "min_depth": legacy.pop("min_depth", None),
        # v0.1.118 — the Slope Limits. They belong here, and not in four of
        # the six branches, because the reference is unambiguous that they
        # "ALWAYS serve as a filter for valid surfaces, regardless of the
        # Surface Type or the Search Method being used". Four searches
        # declared the argument, only ONE was ever given it, and the two
        # that did not declare it could not have honoured it at all.
        "slope_limits": legacy.pop("slope_limits", None),
        # v0.1.104 — Optimize Surfaces. Every search ACCEPTS them for the
        # reason above (a shared argument must be forgettable only once),
        # but only the three non-circular branches of ``build_search`` are
        # given one: the reference offers the option for Surface Type =
        # Non-Circular alone.
        "optimize": _optimize_argument(legacy.pop("optimize", None)),
        "optimize_seed": legacy.pop("optimize_seed", None),
        # v0.1.127 — the seismic analysis modes, here for the same
        # reason as the six above: it decides what the search MINIMISES,
        # so a search that never received it would quietly go on hunting
        # the lowest factor of safety while the report said Ky.
        "seismic_analysis": legacy.pop("seismic_analysis", None),
        # v0.1.129 — the focus objects, here for the same reason as the
        # eight above and with a twist of its own. The reason: they are a
        # PROJECT setting, drawn on the model and saved in the .ogr, so
        # the seven branches of ``build_search`` are exactly where one of
        # them gets forgotten — and six of them had been, since v0.1.55.
        # The twist: two searches DECLARED the argument, stored it in
        # ``self.focus_objects`` under a comment claiming it was "applied
        # BEFORE evaluation", and never read it again. So handing them the
        # value alone would have fixed nothing while looking fixed, which
        # is why the reading moved down into ``BaseSearch`` where every
        # search shares one. Defect D33.
        "focus_objects": list(legacy.pop("focus_objects", None) or ()),
        # v0.1.634 (D492) — whether an inadmissible surface may be the
        # critical one: the project's, so every search takes it.
        "critical_includes_inadmissible": bool(
            legacy.pop("critical_includes_inadmissible", False)),
    }


def _optimize_argument(value):
    """Refuse the boolean ``optimize`` Path Search took until v0.1.104.

    ``PathSearch(..., optimize=True)`` used to mean "run the private random
    walk over the best five surfaces". The argument now belongs to every
    search and carries an :class:`~ogr_slip2d.optimize.OptimizeSettings`,
    so a stale ``True`` would be absorbed by ``**legacy_kwargs`` and mean
    something else entirely.

    Refusing is the only answer that cannot be mistaken for having worked —
    the same argument ``_shadow_setting_problems`` makes for the settings
    that were renamed in v0.1.103, and the reason ``_base_kwargs`` exists
    at all. ``False`` is refused too, though it happens to mean what the
    default already does: a caller who wrote it deserves to be told the
    argument is gone rather than to keep writing it into new code.
    """
    if isinstance(value, bool):
        raise TypeError(
            "The boolean 'optimize' argument was removed in v0.1.104: Path "
            "Search no longer carries an optimiser of its own, and the "
            "argument now takes an OptimizeSettings (or None) and applies "
            "to every non-circular search. Pass "
            "optimize=OptimizeSettings(enabled=True) to optimise, or drop "
            "the argument not to.")
    return value


# v0.1.127 — what a search MINIMISES.
#
# Until now that was always the factor of safety, so every comparison in
# this file said ``a.fos < b.fos`` and every one of them meant the same
# thing. The seismic modes break that: asked for the critical seismic
# coefficient, the reference reports "the surface which requires the
# LOWEST value of Ky", and that surface is not in general the one with the
# lowest factor — the reference says as much, calling its Ky surface
# "quite different from the critical surface".
#
# So the comparison becomes a function, in ONE place, and the seven
# searches consult it instead of reading ``.fos``. Its default IS
# ``.fos``, which is what makes the change provable: with the seismic
# modes off, every search must return output that is bit for bit what it
# returned before, and that is the test.
#
# There is no third objective. The Newmark mode also minimises Ky, because
# the displacement of a rigid block that slides one way only is
# non-increasing in the critical acceleration (Newmark 1965) — so the surface
# that moves the most IS the one with the lowest Ky, and integrating a record
# inside the search would buy nothing.
#
# v0.1.499 (D437) — that premise holds only without upslope sliding. With
# ``allow_upslope`` the displacement is a NET one, downslope less upslope,
# and a higher Ky can move more: on the demo slope with c = 12 kPa and a
# 0.3 g sinusoid, 4 of 152 surfaces moved more than the lowest Ky's 0.236 cm,
# the most 1.269 cm at Ky 0.1543. The search still steers on Ky (the owner's
# decision: the population does not change), and the surface PUBLISHED is
# chosen afterwards by the largest net displacement (``newmark_net_key``,
# ``SearchResult.net_newmark``), which is what the reference highlights.
OBJECTIVE_FOS = "fos"
OBJECTIVE_KY = "ky"


def surface_score(result, objective: str = OBJECTIVE_FOS) -> float:
    """The scalar to minimise for one surface. Lower is more critical.

    ``math.inf`` for a surface that has no answer under this objective,
    so it can never win a comparison and never has to be special-cased at
    the call sites.
    """
    if result is None or not result.is_valid:
        return math.inf
    if objective == OBJECTIVE_KY:
        ky = (result.details or {}).get("ky")
        if ky is None or not math.isfinite(ky):
            return math.inf
        return float(ky)
    return result.fos


def _barred(result, includes_inadmissible: bool) -> bool:
    """Whether the admissibility checks keep ``result`` behind every
    admissible surface: they do unless the project publishes the lowest
    valid surface whatever they say (``AdvancedSettings.
    critical_includes_inadmissible``, v0.1.634, D492)."""
    return (not includes_inadmissible
            and not getattr(result, "admissible", True))


def as_published(result, includes_inadmissible: bool):
    """``result``, an evaluated surface, or the lower inadmissible mass it
    passed over when the project publishes the lowest valid surface whatever
    the checks say (v0.1.634, D492), with the admissible one kept on it.

    The searches never see it: they choose among the masses of a surface as
    with the setting off (``_best_of_masses``), so the setting does not move
    what a guided search generates, nor which surfaces its guards drop, nor
    the walk of Optimize. ``BaseSearch.run`` asks this of its population once
    the search and the walk are over, and so does each door that evaluates a
    surface alone (a sample, a point of the sensitivity,
    ``evaluate_surfaces``, the cross between methods)."""
    low = getattr(result, "lower_inadmissible", None)
    if not includes_inadmissible or low is None:
        return result
    low.passed_over_admissible = (
        result if result.is_valid and getattr(result, "admissible", True)
        else None)
    result.lower_inadmissible = None        # not a cycle of the two
    return low


def newmark_net_key(result, score, includes_inadmissible=False) -> tuple:
    """:func:`criticality_key` of a Newmark run with upslope sliding allowed
    (v0.1.499, D437): valid before invalid, admissible before inadmissible,
    then the LARGEST net displacement, and between two that move the same,
    the lower ``score`` (the Ky). A surface without a displacement ranks
    after every one with it.

    The displacement is the one ``_seismic_lines`` attaches after the search
    (``details["newmark_displacement"]``, Newmark 1965 integrated both ways),
    so this key is only meaningful once it is there; ``SearchResult`` asks it
    only when ``net_newmark`` says so."""
    moved = (result.details or {}).get("newmark_displacement")
    if moved is None or not math.isfinite(moved):
        neg = math.inf
    else:
        neg = -float(moved)
    return (not result.is_valid, _barred(result, includes_inadmissible),
            neg, score(result))


def criticality_key(result, score, includes_inadmissible=False) -> tuple:
    """The order in which surfaces compete to be the critical one: valid
    before invalid, admissible before inadmissible (declared so by its
    method or by the post-analysis checks), then lower
    ``score(result)``. Lower key is more critical.

    v0.1.485 (D374) -- one key for the three places that choose:
    ``SearchResult.critical``, ``SearchResult.top_n`` and the choice among
    the disjoint masses and weak-layer cases of one surface
    (``BaseSearch._best_of_masses``). The last one ranked by score alone,
    so a circle reported its lowest mass even when it was inadmissible
    and another mass of the same circle was admissible: the surface the
    search would have preferred was hidden inside the evaluation. Measured
    on the bank (03-07 and the 02, 175 models): 34 such choices, all in
    problem 059 with Spencer, none of which moves a critical surface.

    v0.1.634 (D492) -- ``includes_inadmissible``, the project's choice: the
    checks no longer order the surfaces, and only the score does.
    """
    return (not result.is_valid, _barred(result, includes_inadmissible),
            score(result))


@dataclass
class SearchResult:
    """Aggregate result of a surface-search run."""

    method_id: str
    evaluations: list[LEMResult] = field(default_factory=list)
    valid_count: int = 0
    invalid_count: int = 0
    # v0.1.24 — generation attempts made, counted BEFORE anything can
    # fail. v0.1.187 — and every search fills it, not just the two that
    # used to: a denominator that is 0 for five of the seven is
    # indistinguishable from "it tried nothing", which is the shape of the
    # defect ``_run_centres`` documents below at v0.1.83.
    #
    # The meaning does NOT change: it is still "candidates formed", which
    # is what the comment at ``AutoRefineSearch`` has defined since
    # v0.1.133. Two identities make it checkable rather than a snapshot:
    # a Grid Search attempts exactly (nx+1)(ny+1)(rinc+1), and a Block
    # Search exactly ``num_surfaces``.
    attempts: int = 0
    # v0.1.187 — candidates a FOCUS OBJECT removed. It is its own counter
    # and not part of ``invalid_count`` on purpose: the focus is a choice
    # the user made about which surfaces to consider, not something the
    # geometry did, so folding it in would break the identity
    # ``total_count == valid + invalid`` that the grid population rests on
    # (see ``_run_centres``) and change what seventeen tests measure.
    #
    # It counts GENERATION only. A focus rejection inside a walk — the
    # local refinement of Slope Search, an annealing proposal, a step of
    # the Optimize Surfaces walk — is not a member of the population and
    # is not counted; each of those sites says so where it skips.
    #
    # Why it buys anything, given that Path Search already satisfies
    # ``attempts - total_count == focus_rejected``: in Auto Refine and
    # Grid Search a skipped focus candidate and a circle that could not be
    # built both leave the loop without counting, so the subtraction
    # confuses two different things. Measured on the verification bank:
    # of the 85 reproducible non-circular ``path`` rows, 19 reach their
    # quota WITH a focus object, and their real effort cannot be recovered
    # from what is archived. Defect D160.
    focus_rejected: int = 0
    # v0.1.104 — the surface Optimize Surfaces produced, when it ran and
    # improved on what the search found. It is ALSO appended to
    # ``evaluations``, so ``critical`` finds it the ordinary way; this
    # attribute exists so a report can say that the answer came from the
    # optimisation rather than from the search, which is the one thing the
    # factor of safety alone cannot tell you.
    optimized: Optional[LEMResult] = None
    # v0.1.237 (D87) — the evaluations this run added by steering on the
    # factors it had already computed, and not from the geometry and the
    # seed: the refinement walk of the Slope Search and what Optimize
    # Surfaces keeps (``optimized`` included). They are ALSO in
    # ``evaluations``, so nothing that reads the population changes; this
    # only says which of them another sample would not have produced.
    # Overall Slope leaves them out of the critical probabilistic surface,
    # as the reference does with the optimised surfaces. Filled by the
    # searches that otherwise regenerate their surfaces
    # (``BaseSearch.SAME_SURFACES_EVERY_SAMPLE``); the ones that steer
    # throughout do not need it, since no such surface is named for them.
    steered: list[LEMResult] = field(default_factory=list)
    # v0.1.530 (D258) — the critical surface this method took from another
    # method's search at the end of a run with several methods
    # (``analysis_runner._cross_method_criticals``), and that method's id.
    # Also in ``evaluations`` and ``steered``; None when the method's own
    # search found its critical surface.
    crossed: Optional[LEMResult] = None
    crossed_from: Optional[str] = None
    # v0.1.126 — the DISTINCT local minima, best first. Empty for the six
    # searches that predate the multimodal one, so nothing that reads a
    # SearchResult today has to change: ``critical`` is still the answer,
    # and it is still the lowest of everything evaluated. A search that
    # fills this is saying something extra — that it looked for several
    # and these are the ones it can tell apart — not something different.
    minima: list = field(default_factory=list)
    # v0.1.127 — the quantity this run minimised. "fos" for every run
    # that predates the seismic modes and for every run with them off,
    # which is why nothing downstream had to learn a new name.
    objective: str = OBJECTIVE_FOS
    # v0.1.499 (D437) — a Newmark run with upslope sliding allowed: its
    # critical surface is the one with the largest net displacement
    # (``newmark_net_key``), not the lowest Ky the search minimised. Set by
    # the run after it attaches the displacements (``_seismic_lines``), and
    # only when some surface got one; False everywhere else, so every other
    # run chooses as it always did. ``objective`` stays "ky": that is what
    # the search minimised, and what every reader of it compares against.
    net_newmark: bool = False
    # v0.1.634 (D492) — the project publishes the lowest valid surface even
    # when the admissibility checks reject it (``AdvancedSettings.
    # critical_includes_inadmissible``, OGR-Core 0.2.39). Set by
    # ``BaseSearch.run``. ``critical``, ``top_n`` and whoever ranks through
    # ``rank_key`` follow it; ``admissible`` still says what the checks said.
    includes_inadmissible: bool = False
    # v0.1.121 — lines the run needs to say once, not once per surface.
    # Weak-layer case generation is the first user: when a surface is cut by
    # more layers than the case limit allows, the set of cases is truncated,
    # and a truncated case set reads exactly like full coverage unless it is
    # said out loud. ``run_analysis`` folds these into its warnings.
    notes: list = field(default_factory=list)
    # v0.1.157 (D58) — the user's own slip surfaces, evaluated ALONGSIDE the
    # search. A SEPARATE list from ``evaluations`` on purpose, and the reason
    # is the counters: ``total_count`` is a checkable identity against the
    # population the reference documents — (X+1)·(Y+1)·(R+1) — and a surface
    # the search never generated cannot enter that count without breaking it.
    #
    # So the counters keep describing the SEARCH, while everything that
    # answers "what is the lowest factor of safety here" — ``critical``,
    # ``valid``, ``top_n``, ``min_fos`` — reads both lists. That is the
    # reference's own definition: the global minimum is the lowest "of ALL
    # slip surfaces analyzed", and a surface the user defined is analysed.
    user_evaluations: list[LEMResult] = field(default_factory=list)
    # v0.1.233 (D99) — a Block Search with Multiple Groups runs once per
    # Group ID; this says how the budget went: one dict per group, in id
    # order, with ``group_id``, ``objects``, ``budget`` (candidates drawn
    # for it), ``valid`` and ``min_fos`` (None if no valid surface). Empty
    # for every other search and for a Block Search without groups, so
    # nothing that reads results had to learn it.
    block_groups: list = field(default_factory=list)
    # v0.1.258 (D244) — polylines the slicer refused because an END was not
    # on the ground: below it (an end inside the soil, which leaves the
    # surface one crossing with the slope) or above it. A refused surface
    # leaves no evaluation, so the counts travel here, for the census of
    # rejected surfaces (``interpretation.invalid_summary``).
    ends_below_ground: int = 0
    ends_above_ground: int = 0
    # v0.1.259 (D256) — and the surfaces refused because their base rose
    # above the ground BETWEEN the two ends. Same reason for travelling
    # here: a refused surface leaves no evaluation.
    bases_above_ground: int = 0
    # v0.1.261 (D263) — surfaces refused because an end daylights outside
    # the Slope Limits, and circles refused because they do not cut the
    # ground twice. Both counted for the SEARCH's population only, before
    # any optimisation or user surface, so the census adds up to what the
    # search generated.
    outside_slope_limits: int = 0
    misses_ground: int = 0
    # v0.1.445 (D420) — circles that left the External Boundary between
    # their crossings with the ground, through its floor or (reverse
    # curvature with the crack outside the model) a side: the reference's
    # -103. Counted with the two above, once per circle and only when no
    # mass of it was left to analyse.
    leaves_external: int = 0
    # v0.1.495 (D434) — the circles a grid emits at a centre with no valid
    # radius, refused whatever refused them: the reference's -1000 ("no
    # valid slip surface is generated"). Not in the two counts above.
    no_valid_radius: int = 0

    def score(self, result) -> float:
        """This run's objective, evaluated on one of its surfaces."""
        return surface_score(result, self.objective)

    def rank_key(self, result) -> tuple:
        """The order in which this run's surfaces compete to be published:
        :func:`criticality_key`, or :func:`newmark_net_key` on a Newmark run
        with upslope sliding (v0.1.499, D437). ``critical`` and ``top_n``
        ask it, so ``top_n(1)[0] is critical`` still holds (D361)."""
        # ``getattr``, as for ``net_newmark``: a result pickled before the
        # field existed has none
        every = getattr(self, "includes_inadmissible", False)
        if getattr(self, "net_newmark", False):
            return newmark_net_key(result, self.score, every)
        return criticality_key(result, self.score, every)

    def all_evaluations(self) -> list[LEMResult]:
        """Every surface this run analysed: the search's and the user's.

        The single place the two lists are joined, so a reader cannot pick
        one of them by accident. Use ``evaluations`` alone only to say
        something about the SEARCH population specifically.
        """
        if not self.user_evaluations:
            # The common case, and worth not copying the list for: every
            # model without user surfaces, which is all of them until
            # someone adds one.
            return self.evaluations
        return self.evaluations + self.user_evaluations

    def is_user_surface(self, result) -> bool:
        """Whether ``result`` came from a surface the user defined."""
        return any(r is result for r in self.user_evaluations)

    @property
    def critical(self) -> Optional[LEMResult]:
        """Most critical surface among the ADMISSIBLE ones, or among all
        the valid ones when the project says so (``includes_inadmissible``,
        v0.1.634, D492).

        v0.1.32 — surfaces rejected by the post-analysis checks are kept
        in ``evaluations`` (search algorithms that steer on the factor of
        safety need them) but never reported as the critical surface. If
        every surface is inadmissible the checks are ignored rather than
        returning nothing, so the user always gets an answer plus the
        warning in ``inadmissible_count``.

        v0.1.157 (D58) — over ``all_evaluations``, so a surface the user
        defined competes on equal terms and wins when its factor is lower.
        The reference is explicit that specific surfaces and a search can be
        defined for the same analysis, and that the global minimum is the
        lowest of ALL surfaces analysed.

        v0.1.499 (D437) — in the order of ``rank_key``: on a Newmark run with
        upslope sliding allowed, the largest net displacement.
        """
        valid = [r for r in self.all_evaluations() if r.is_valid]
        if not valid:
            return None
        # The admissible ones first, and all of them if none is: the same
        # key as ``top_n`` and the choice among masses (D374).
        best = min(valid, key=self.rank_key)
        if self.objective != OBJECTIVE_FOS and math.isinf(self.score(best)):
            # Nothing has an answer under the active objective — every
            # surface failed to yield a Ky, say. Falling back to the factor
            # of safety would answer a different question in silence, so
            # there is no critical surface to report.
            return None
        return best

    @property
    def critical_any(self) -> Optional[LEMResult]:
        """The lowest valid surface WHATEVER its admissibility: the
        population of ``critical`` plus the inadmissible masses that
        ``_best_of_masses`` passed over in favour of an admissible mass of
        the same surface.

        v0.1.559 (D492). ``critical`` prefers an admissible surface to a
        lower inadmissible one (D374), which is the engine's answer, and the
        reference publishes the lowest whatever its stress state (its
        Tensile Stress Check is off by default). Both are kept so that the
        run can say when they differ and the reader can see the other one.
        Same objective as ``critical``.
        """
        pool = []
        for r in self.all_evaluations():
            if r.is_valid:
                pool.append(r)
                alt = getattr(r, "lower_inadmissible", None)
                if alt is not None and alt.is_valid:
                    pool.append(alt)
        if not pool:
            return None
        return min(pool, key=self.score)

    @property
    def lower_inadmissible_critical(self) -> Optional[LEMResult]:
        """``critical_any`` when it is inadmissible and below ``critical``,
        else None: the surface the run warns about (v0.1.559, D492). None
        when the project publishes the inadmissible ones too: nothing was
        passed over for being one."""
        if getattr(self, "includes_inadmissible", False):
            return None
        crit = self.critical
        low = self.critical_any
        if crit is None or low is None or low is crit:
            return None
        if getattr(low, "admissible", True):
            return None
        if not self.score(low) < self.score(crit):
            return None
        return low

    @property
    def admissible_critical(self) -> Optional[LEMResult]:
        """The critical surface among the admissible ones, None when there
        is none: what ``critical`` is unless ``includes_inadmissible`` (or
        no surface passes). v0.1.634 (D492).

        Over the population plus the admissible masses that
        :func:`as_published` put aside for a lower inadmissible mass of the
        same surface, the mirror of ``critical_any``: on the same
        population of circles it is the surface the run publishes with the
        setting off."""
        pool = []
        for r in self.all_evaluations():
            for c in (r, getattr(r, "passed_over_admissible", None)):
                if (c is not None and c.is_valid
                        and getattr(c, "admissible", True)):
                    pool.append(c)
        return min(pool, key=self.rank_key) if pool else None

    @property
    def total_count(self) -> int:
        """Every surface the search GENERATED, valid or not.

        v0.1.83 — the honest denominator, and the reason it needs its own
        name: ``len(evaluations)`` is not it. A surface that could not be
        analysed has no ``LEMResult`` to store, so it never reaches that
        list, yet it was generated and the reference counts it. On the
        Ej_1 benchmark grid the two differ by 1697 of 4851.

        The reference documents the population exactly — (X intervals + 1)
        × (Y intervals + 1) × (Radius Increment + 1) — so this is a
        checkable identity, not a bookkeeping preference.
        """
        return self.valid_count + self.invalid_count

    @property
    def inadmissible_count(self) -> int:
        return sum(1 for r in self.evaluations
                   if r.is_valid and not getattr(r, "admissible", True))

    @property
    def analysed_count(self) -> int:
        """Surfaces that both converged AND survived the post-checks.

        v0.1.84 — the number to report to the user, and the reason it is
        not ``valid_count``: a surface screened out by the m-alpha or
        tensile check has a converged factor of safety, so it counts as
        valid, but it can never be the critical surface. With the m-alpha
        check off by default that gap was always zero; with it on, as the
        reference has it, the panel would have claimed 2966 valid
        surfaces while 64 of them were barred from ever being the answer.
        The reference makes the same choice: its report lists surfaces
        screened by error code -112 under "Number of Invalid Surfaces".
        """
        return max(0, self.valid_count - self.inadmissible_count)

    @property
    def min_fos(self) -> float:
        c = self.critical
        return c.fos if c else math.inf

    def valid(self) -> list[LEMResult]:
        # v0.1.157 (D58) — includes the user's surfaces, which is what makes
        # them appear in the canvas "all surfaces" mode, in Interpret and in
        # the exporters without a line of new plumbing in any of them.
        return [r for r in self.all_evaluations() if r.is_valid]

    def top_n(self, n: int = 10) -> list[LEMResult]:
        """The ``n`` most critical surfaces, in the order ``critical``
        chooses: the admissible ones first, by score, then the ones the
        checks rejected, by score. So ``top_n(1)[0] is critical`` whenever
        there is a critical surface, also when every surface is
        inadmissible (``critical`` then falls back to all of them).

        v0.1.419 (D361) — by score alone, a lower surface the m-alpha check
        had rejected came first: the results panel highlighted it as the
        critical one under a heading that gave another number, and
        ``results_query(rank=1)`` answered it. ``sorted`` is stable and
        ``min`` returns the first of equals, so a tie is broken the same way
        in both."""
        return sorted(self.valid(), key=self.rank_key)[:n]


def all_evaluations_of(result) -> list:
    """Every surface a run analysed, the user's included, read from anything
    that looks like a ``SearchResult`` (v0.1.428, D396).

    The door through which a consumer that must see the user's surfaces
    reads them. Read ``result.evaluations`` instead and the surfaces the
    user drew are silently left out, though the run analyses them and may
    report one as its critical surface (v0.1.157 the circles, v0.1.427 the
    polylines). The back analysis reads through it since this version, and
    the Newmark displacements since v0.1.429 (D397), and the API's listings
    since v0.1.442 (D400: ``raw_data_rows`` and the ``filter`` by factor of
    ``results_query``), the windows since v0.1.443 (D401), and the critical
    probabilistic surface of an Overall Slope run since v0.1.454 (D417,
    ``probabilistic._accumulate_surfaces``). The census of rejected surfaces
    reads ``evaluations`` alone, on purpose.

    ``result.all_evaluations()`` when there is one, so a run without user
    surfaces hands back its very ``evaluations`` list, bit for bit
    (``tests/test_user_surfaces_v1157.py``). Otherwise, for the
    ``SimpleNamespace`` doubles that tests and the verification bench build
    with only ``evaluations``, that list and ``user_evaluations`` if any.
    Read it, never append to it: it may be the run's own list.
    """
    every = getattr(result, "all_evaluations", None)
    if callable(every):
        return every()
    own = getattr(result, "evaluations", None) or []
    user = getattr(result, "user_evaluations", None) or []
    return own + list(user) if user else own


# v0.1.448 (D404) -- ``is_user_surface_of`` lives in the core since this
# version, so that the PDF report asks the same rule as the windows, the API
# and the back analysis; it is re-exported here under its name, and every
# caller keeps importing it from this module.
from ogr_core.project.user_surfaces import is_user_surface_of  # noqa: E402,F401


# ======================================================================
@contextlib.contextmanager
def frozen_evaluation(search, project, *, fallback: bool = True):
    """Evaluate under ``project.regions_frozen()``, as a search run does,
    from a door that evaluates OUTSIDE one (v0.1.385, V7 of the compute
    audit): a Global Minimum sample and a sensitivity point
    (``probabilistic._evaluate_on``), the probe of D88, a walk of Optimize
    and a fixed surface (``analysis_runner.evaluate_surfaces``). Unfrozen,
    every evaluation rebuilt the region signature about a hundred times
    (K19: 129 162 calls, 41 % of its samples); frozen, twice on entering.

    - Already frozen (a walk inside a search run): nothing at all.
    - Otherwise the search's weak-band cache is emptied before entering and
      again on leaving. It lives on the SEARCH, which these doors reuse
      across projects (each sample is another clone), and a frozen project
      trusts it whoever built it.
    - Entering resolves the regions and the bounding box eagerly. A model
      where that raises used to fail INSIDE the evaluation, where each door
      turns it into what it always said (a refused start of Optimize, a
      failed sample, None from the probe). With ``fallback`` the evaluation
      then runs unfrozen and fails where it did; without it the error leaves
      from here, as it did from the freeze ``evaluate_surfaces`` entered
      itself.
    - The body is never caught here: an exception of the evaluation leaves
      as it came, with the freeze released and the cache emptied.
    """
    if getattr(project, "_regions_freeze_depth", 0):
        yield
        return
    _forget_weak_bands(search)
    freeze = None
    try:
        freeze = project.regions_frozen()
        freeze.__enter__()
    except Exception:  # noqa: BLE001 — see "Entering" above
        if not fallback:
            raise
        freeze = None
    try:
        yield
    finally:
        if freeze is not None:
            freeze.__exit__(None, None, None)
        _forget_weak_bands(search)


def _forget_weak_bands(search) -> None:
    """Empties the weak-band cache of a search (``BaseSearch._weak_bands``);
    an evaluator without one has nothing to forget."""
    if hasattr(search, "_weak_bands"):
        search._weak_bands_cache = None


def detach_materials(project, results) -> None:
    """Give the slices of ``results`` their own copies of the materials of
    ``project`` they cut.

    v0.1.387 (D381). The slicer hands each slice the ``Material`` object of
    the project it analyses — the user's own one when no design standard or
    Generalized Anisotropic link made a copy — and a result solved in this
    process kept it, where a result back from the pool holds an unpickled
    copy. An edit in place after the run (an agent's ``material_set``, a
    script) then changed what the stored result showed: Interpret's table
    and the interslice forces it recomputes, next to the old factor of
    safety. Undo, which puts deep copies back, cleared the stale mark while
    the result still read the edited object.

    One deep copy per material, shared by every slice that cut it, holds
    what was solved, and its ``id`` is the material's, so a lookup by id
    still finds it. A slice whose material is not one of the project's own
    objects (a pooled result, the drawdown's stage-2 materials) is left as
    it is, and so is a result met twice. Nothing the run computed reads the
    copies. Measured: 59 ms for 120 350 slices, 33 ms to walk them when
    there is nothing to replace.
    """
    import copy

    live = {id(m): m for m in getattr(project, "materials", None) or ()}
    if not live:
        return
    copies = {}

    def copy_of(m):
        c = copies.get(id(m))
        if c is None:
            c = copies[id(m)] = copy.deepcopy(m)
        return c

    stores = {}
    for res in results:
        slices = getattr(res, "slices", None)
        # v0.1.408 (D383) — a spilled population is rebound in its store's
        # table, once per store, without reading a record; the slices left
        # in memory get the same copies
        if type(slices) is SpilledSlices:
            stores[id(slices.store)] = slices.store
            continue
        if not slices:
            continue
        for s in slices:
            m = s.material
            if m is not None and id(m) in live:
                s.material = copy_of(m)
    for store in stores.values():
        store.detach(live, copy_of)


def _results_of(result) -> list:
    """Every surface result a search run hands back: its evaluations and
    the user's, and the minima and the optimised one, which a search may
    keep outside them."""
    out = list(result.all_evaluations())
    out.extend(r for r in result.minima if hasattr(r, "slices"))
    if result.optimized is not None:
        out.append(result.optimized)
    return out


# ======================================================================
#: v0.1.397 (V18) — what a state key cannot spell exactly
_NO_KEY = object()


def _exact(value):
    """``value`` spelled so that two spellings are equal only when the
    values are the same bit for bit and type for type, or ``_NO_KEY``
    (v0.1.397, V18). A float by its bytes: ``0.0 == -0.0`` would merge two
    surfaces, and so would ``1 == 1.0``; tuples and lists item by item, as
    the crack wall and each crack are tuples of floats. Anything else, an
    object above all, is not keyed, and its surface is sliced as always."""
    t = type(value)
    if t is float:
        return ("f", struct.pack("<d", value))
    if value is None or t is int or t is bool or t is str:
        return (t.__name__, value)
    if t is tuple or t is list:
        items = tuple(_exact(v) for v in value)
        if any(i is _NO_KEY for i in items):
            return _NO_KEY
        return (t.__name__, items)
    return _NO_KEY


def _state_key(surface, num_slices):
    """The exact state of a trial surface before slicing, with the slice
    count: every attribute but its ``id`` (a ``uuid4`` of its own in each
    search). None when some attribute cannot be keyed exactly."""
    items = []
    for name, value in vars(surface).items():
        if name == "id":
            continue
        spelled = _exact(value)
        if spelled is _NO_KEY:
            return None
        items.append((name, spelled))
    return (type(surface), num_slices, tuple(items))


def _shallow(obj):
    """``copy.copy(obj)`` for an instance with a plain ``__dict__`` and no
    copy hooks, which is what ``copy.copy`` does for it (a new instance by
    ``__new__``, then the dict) without its generic dispatch: a fifth of the
    cost, and ``Slice`` and ``Slices`` are copied by the hundred thousand
    (a test guards that they have no ``__slots__`` and no copy hooks)."""
    new = obj.__class__.__new__(obj.__class__)
    new.__dict__.update(obj.__dict__)
    return new


def _copy_slices(slices):
    """A copy of ``slices`` with new ``Slices`` and ``Slice`` objects and
    their own lists and dicts, the materials still the project's: the
    object graph ``slice_surface`` hands out (v0.1.397, V18)."""
    out = _shallow(slices)
    out.slices = []
    for s in slices.slices:
        c = _shallow(s)
        c.load_parts = list(s.load_parts)
        if s.surface_angles is not None:
            c.surface_angles = dict(s.surface_angles)
        out.slices.append(c)
    if slices.load_factors is not None:
        out.load_factors = dict(slices.load_factors)
    return out


def _fresh(value):
    """A value of a keyed surface state with lists of its own (floats,
    strings and tuples of them are immutable and stay as they are)."""
    if type(value) is list:
        return [_fresh(v) for v in value]
    if type(value) is tuple and any(type(v) is list for v in value):
        return tuple(_fresh(v) for v in value)
    return value


class SliceShare:
    """What the first grid search of a run sliced, for the methods after it
    (v0.1.397, V18 of the compute audit; the owner's decisions: a copy for
    each method, grid searches only).

    Every method of a Compute ran its grid over the same circles and sliced
    every one of them again: slicing is half of a serial grid (bank 001 at
    51 x 51 x 12, Bishop and Janbu Corrected: 32.7 and 34.0 s of 52.3 and
    58.8, the same 32 053 surfaces). ``run_analysis`` gives its grid
    searches one share. The first to slice (the leader) records, for each
    trial surface, the exact state it had before slicing (``_state_key``),
    a clean copy of the slices taken before any method writes on them, the
    reasons, and the surface's whole state after (the slicer moves its
    ends, sets and removes its cracks). A later method that meets the same
    state takes that instead of slicing: its surface is left in the state
    the slicer would have left it, its reasons are the slicer's, and its
    slices are a copy of its own, which ``detach_materials`` and the B-bar
    procedure may write on as they always did. The record is released at
    its last use. Everything after the slicing runs in each method's own
    code.

    Only in series: a pool's workers receive the search pickled, and a
    share pickles as None, so each worker slices for itself as before.
    It assumes the project does not change between the methods of one
    run, which the window guarantees with its modal progress dialog.

    v0.1.411 (D393) — the clean copies grew to cover the whole grid while
    the leader ran, and made the run's peak: 2.8 GB for the 0.8 GB the
    interface test of 0.1.397 keeps (51 x 51 x 12, four methods), and three
    times the memory kept at the end, freed in between the objects that
    stay. When the leader plans as many surfaces as a population worth
    spilling (``slice_store.wants_store``, the owner's decision), the
    copies are kept as records (:class:`~ogr_slip2d.slice_store.SliceRecords`,
    3 kB each, in memory), and every later method reads its own: 0.2 ms to
    write one and 0.25 to read it, against 0.08 for a copy and about 1 ms
    to slice the surface again. The peak falls to 0.83 GB; the run takes
    2 to 5 % more than with the copies, and V18 keeps most of its saving
    (measured with ``_auditoria/P8_interfaz/d393_medir.py`` and
    ``d393_ab.py`` in the verification bench). A smaller grid keeps the
    copies."""

    def __init__(self, followers: int) -> None:
        self.followers = followers
        self.leader = None
        self._records: dict = {}
        #: the records of a large grid's clean copies; None keeps copies
        self.serialized: Optional[SliceRecords] = None

    def __reduce__(self):
        # pickled (a batch for a pool, a deep copy) as None: the slices it
        # holds belong to this process and this run
        return (type(None), ())

    def slice(self, search, project, trial, num_slices, reasons):
        """``slice_surface(project, trial, num_slices, reasons=reasons)``,
        or what the leader sliced for the same state."""
        key = _state_key(trial, num_slices)
        if self.leader is None:
            self.leader = search
            if self.followers > 0 and wants_store(search):
                self.serialized = SliceRecords()
        if key is not None and search is not self.leader:
            record = self._records.get(key)
            if record is not None:
                record[0] -= 1
                kept = record[1]
                if record[0] <= 0:
                    del self._records[key]
                if kept is None:
                    slices = None
                elif type(kept) is bytes:
                    # a record: every read is a graph of its own
                    slices = self.serialized.load(kept)
                elif record[0] <= 0:
                    slices = kept
                else:
                    slices = _copy_slices(kept)
                state = vars(trial)
                for name in [n for n in state
                             if n != "id" and n not in record[3]]:
                    del state[name]
                for name, value in record[3].items():
                    setattr(trial, name, _fresh(value))
                reasons.extend(record[2])
                return slices
        start = len(reasons)
        slices = slice_surface(project, trial, num_slices=num_slices,
                               reasons=reasons)
        if key is not None and search is self.leader and self.followers > 0:
            after = {name: value for name, value in vars(trial).items()
                     if name != "id"}
            # a state the slicer left that cannot be spelled exactly is not
            # recorded: the later methods slice that surface themselves
            if all(_exact(v) is not _NO_KEY for v in after.values()):
                if slices is None:
                    kept = None
                elif self.serialized is not None:
                    kept = self.serialized.dump(slices)
                else:
                    kept = _copy_slices(slices)
                self._records[key] = [
                    self.followers, kept, tuple(reasons[start:]),
                    {name: _fresh(value) for name, value in after.items()}]
        return slices


class BaseSearch(ABC):
    """Base class for search strategies."""

    #: v0.1.397 (V18) — the run's :class:`SliceShare`, given by
    #: ``run_analysis`` to its grid searches, and the share in force while a
    #: grid evaluates its centres in this process (``_run_centres``)
    slice_share = None
    _active_share = None
    #: v0.1.408 (D383) — where the grid puts the slices of every evaluation
    #: it keeps (``slice_store.SliceStore``), given by the caller that keeps
    #: the population (``run_analysis``, the back analysis); None keeps them
    #: in memory. v0.1.409 (V2): shipped to a pool's worker, it is a store in
    #: that worker's memory, and the batch's records come back to this one.
    slice_store = None

    #: v0.1.237 (D87) — whether this search analyses the SAME surfaces on
    #: every run over one geometry, whatever the material values: its
    #: population comes from the geometry, the settings and the seed alone,
    #: never from the factors it computes. Overall Slope asks it before
    #: naming a critical probabilistic surface, which needs a surface
    #: analysed in every sample — a probability of failure is a property of
    #: ONE surface over the samples. False here, so a search has to claim
    #: it: Auto Refine, Simulated Annealing and Particle Swarm steer on their
    #: own factors and analyse different surfaces in every sample, and the
    #: reference does not offer the surface for those.
    SAME_SURFACES_EVERY_SAMPLE = False

    def __init__(
        self,
        method: LEMMethod,
        num_slices: int = 30,
        min_area: float = 0.5,
        progress_cb: Optional[Callable[[int, int], None]] = None,
        reject_tensile: bool = False,
        tensile_percent: float = 95.0,
        check_m_alpha: bool = True,
        min_elevation: Optional[float] = None,
        min_depth: Optional[float] = None,
        slope_limits: Optional[tuple] = None,
        optimize=None,
        optimize_seed: Optional[int] = None,
        seismic_analysis=None,
        focus_objects=None,
        critical_includes_inadmissible: bool = False,
    ) -> None:
        self.method = method
        self.num_slices = num_slices
        self.min_area = min_area
        self.progress_cb = progress_cb
        # v0.1.634 (D492) — ``SearchResult.includes_inadmissible`` of its
        # runs, and the choice among the masses of one surface.
        self.critical_includes_inadmissible = bool(
            critical_includes_inadmissible)
        # v0.1.102 — the two Surface Filters, applied in ``_best_of_masses``.
        # None means OFF, and it is the default so that a search built by
        # hand behaves as it always did.
        #
        # They were declared in SearchSettings, editable in the dialog and
        # saved to the .ogr since long before this, and NO search had ever
        # been told about either (anomaly A37-1). What that cost, on the
        # back-analysis problem of the XSTABL reference manual (1999), whose
        # statement asks for a minimum depth of 2 m to clear the shallow
        # face slides out of the way: the minimum landed on a 0.64 m skin,
        # factor 0.726, against the 0.764 published for the deep mechanism
        # (0.766 once the filter is honoured).
        # The user sets a filter, gets the identical number back, and
        # concludes there is no deep mechanism — which is rule 7's argument
        # in one sentence.
        self.min_elevation = min_elevation
        self.min_depth = min_depth
        # v0.1.118 — the Slope Limits, ``(x_left, x_right)`` or None for
        # automatic. Two distinct jobs, and only the first is done here:
        #
        # * FILTERING — a mass must daylight within them, for every search
        #   and every surface type. That is done once, in
        #   ``_best_of_masses``, for the same reason the two filters above
        #   are: every search reaches the engine through that method, so a
        #   filter placed anywhere else is one some door can walk around.
        # * GENERATION — the searches that build their candidates from the
        #   slope surface read ``self.slope_limits`` themselves. The
        #   reference exempts exactly one from this, the Block Search,
        #   whose vertices come from user-drawn objects instead.
        #
        # v0.1.146 (D50) — there can now be TWO windows, and the split
        # above is exactly what lets that be a small change: the windows
        # are stored here, while ``slope_limits`` became the HULL of them.
        # Generation keeps reading ``slope_limits`` and keeps being right,
        # because the reference searches between the two windows as well as
        # inside each; only the three filter sites ask about membership.
        self.slope_limit_sets = _normalise_slope_limits(slope_limits)
        # v0.1.129 — the focus objects, and the split is the same one the
        # Slope Limits describe just above, only the other way round:
        #
        # * FILTERING — every search asks ``_focus_rejects`` before it
        #   spends anything on a candidate. NOT in ``_best_of_masses``,
        #   where the other project filters live, and that is deliberate:
        #   by the time a circle reaches that method it has become the
        #   chords it was sliced into, and asking a chord approximation
        #   whether it is tangent to a line is not the question the user
        #   asked. See ``focus.py`` and the ``_chord_reference`` argument
        #   of v0.1.118. So the ask happens where the candidate is still
        #   the thing the search generated.
        # * GENERATION — nothing generates from them. The reference does
        #   (a Focus Point yields exactly one circle per slip centre, with
        #   the Radius Increment switched off), this engine has always
        #   filtered instead, and that difference is older than D33 and
        #   left alone here on purpose: changing it would move every
        #   circular row of the reference bank.
        self.focus_objects = list(focus_objects or ())
        # v0.1.24 — ``reject_tensile`` was born as a kinematic filter on
        # INTERSLICE tension (anomaly A3; Krahn 2003, "The limits of limit
        # equilibrium analyses"). v0.1.32 redefined it, as the next comment
        # says, and that filter no longer exists: what the flag switches on
        # is the Tensile Stress Check on slice BASES. The old filter's
        # tolerance survived as ``tensile_tolerance``, stored here and read
        # nowhere, until v0.1.192 retired it (D179). This comment described
        # the interslice filter as the live one until then.
        self.reject_tensile = reject_tensile
        # v0.1.32 — reference-style post-analysis checks (anomaly A3).
        # ``reject_tensile`` now maps onto the documented Tensile Stress
        # Check: negative effective normal stress on slice BASES, tested
        # AFTER the factor of safety has converged, over a percentage of
        # slices measured from the toe. THIS one defaults to off, as in
        # the reference, where tensile normal stresses are permitted
        # unless the user opts in.
        #
        # It said "both" until v0.1.158, and had been wrong since v0.1.84
        # flipped ``check_m_alpha`` to True — contradicted fifteen lines
        # below, in the same function, by the v0.1.89 note that spells the
        # asymmetry out. Two comments disagreeing inside one function is
        # how the false half survives: whoever reads the first one stops.
        self.tensile_percent = tensile_percent
        # v0.1.89 — DEFAULT ON, matching ProjectSettings.advanced, which has
        # said True since v0.1.84. Until now the two disagreed, so the same
        # model gave two different answers depending on which door you came
        # in by: through build_search (interface, CLI, validation cases) the
        # check ran, and constructing a search directly — every test, every
        # script, examples/ — it did not.
        #
        # What that hid, found in v0.1.89 when nine test models stopped being
        # degenerate: with 10 m of foundation under the toe, Simulated
        # Annealing returned FoS 0.500 and Block Search 0.651 on this stable
        # slope, against a circular minimum of 1.1239. Both surfaces closed
        # with a near-vertical segment, where m_alpha goes NEGATIVE and
        # Bishop's formulation divides by it. With the check on: 1.187 and
        # 1.120, and the surfaces still reach 9.5 m below the toe — depth was
        # never the problem, the vertical closing segment was.
        #
        # The comment above, written in v0.1.24, names this exact mechanism
        # ("a deep wedge closed by a near-vertical rising segment") and says
        # the filter is "recommended ON for non-circular searches". It was
        # left off "to preserve existing results" — results that were only
        # stable because no test model had soil to dive into.
        #
        # NOTE the asymmetry, and it is deliberate: reject_tensile stays OFF
        # because the reference permits tensile normal stresses unless the
        # user opts in, while its reports DO filter on m_alpha by default and
        # count the rejects as error -112.
        self.check_m_alpha = check_m_alpha
        # v0.1.104 — Optimize Surfaces: an :class:`OptimizeSettings`, or
        # None for off. None is the default so that a search built by hand
        # behaves as it always did, and it is also what an unticked model
        # produces, so the two doors agree (the v0.1.89 lesson).
        self.optimize = optimize
        # Its own seed, drawn from the project's, because a walk seeded with
        # None would make an analysis unreproducible from the Random Numbers
        # page onwards — which is the promise v0.1.74 went and kept.
        self.optimize_seed = optimize_seed
        # v0.1.127 — a :class:`SeismicAnalysisSettings`, or None for the
        # ordinary factor-of-safety run. None is the default so that a
        # search built by hand behaves exactly as it always did, which is
        # the same contract ``optimize`` above signs.
        self.seismic_analysis = seismic_analysis
        self.objective = (seismic_analysis.objective()
                          if seismic_analysis is not None
                          else OBJECTIVE_FOS)

    # ------------------------------------------------------------------
    @property
    def slope_limits(self) -> Optional[tuple]:
        """The Slope Limits as ONE span, for surface generation.

        v0.1.146 — read-only, and the hull of ``slope_limit_sets`` rather
        than a stored second copy, so the two can never drift apart. With
        the single window that every model had before D50 this returns that
        window unchanged, which is why the five generation clips that read
        it kept working verbatim.

        A search asking "which ground do I sample from?" wants this. A
        search asking "may this surface daylight here?" wants
        ``_within_slope_limits`` with ``slope_limit_sets`` instead: the hull
        of two windows includes the gap between them, and the gap is the
        whole point of declaring two.
        """
        return _slope_limits_hull(self.slope_limit_sets)

    # ------------------------------------------------------------------
    def score(self, result: Optional[LEMResult]) -> float:
        """The scalar this search minimises. Lower is more critical.

        Every comparison a search makes between two surfaces goes through
        here, so that "better" has one definition per run instead of one
        per algorithm. With the seismic modes off it returns the factor of
        safety and the searches behave exactly as they did.
        """
        return surface_score(result, self.objective)

    # ------------------------------------------------------------------
    def _is_admissible(self, result: Optional[LEMResult]) -> bool:
        """Reference-style post-analysis admissibility.

        Applied as a POST-FILTER on a converged result — never during the
        iteration — exactly as the reference specifies. Surfaces failing
        the Tensile Stress Check or the m-alpha check are discarded, and
        the reason is recorded on the result for reporting.

        v0.1.211 (D184) — no ``try`` here any more. It answered ``True`` to
        any exception from the checks, so a surface nobody could screen was
        ADMITTED with no note and could become the critical one. The checks
        now declare that case themselves (``SCREEN_ERROR``, see
        ``checks.screen_surface``), so it arrives here as an ordinary
        rejection with its note, and any door that calls them says the same.
        """
        from .checks import screen_verdict

        if result is None:
            return True
        if not (self.reject_tensile or self.check_m_alpha):
            return True
        verdict = screen_verdict(
            result,
            tensile=self.reject_tensile,
            tensile_percent=self.tensile_percent,
            m_alpha=self.check_m_alpha,
        )
        if not verdict.ok:
            result.admissible = False
            # v0.1.333 (D314) -- the note with its code and values.
            result.set_note(verdict.code, **verdict.args)
            # v0.1.192 (D177) — WHICH check fired, as a constant, so the
            # export writes the reference's code without reading the note.
            result.admissibility_reason = verdict.screen
        return verdict.ok

    # ------------------------------------------------------------------
    def _analyse(self, project: Project, surface, slices) -> LEMResult:
        """Solve one surface, and never let its arithmetic kill the run.

        Every search reaches the engine through this method —
        :meth:`evaluate_circle` and :meth:`evaluate_surface` are the only
        two doors into ``compute_fos``, and ``optimize`` and the
        probabilistic sampler come in by them as well — so this is the one
        place where the invariant can be stated once: a surface that cannot
        be analysed is counted and explained, it does not end the analysis.

        Two doors, one answer, since v0.1.101: on a CIRCLE the second door
        opens into the first, and both walk the sliding masses through
        :meth:`_best_of_masses`. They used to answer differently on the very
        same circle; see the note on :meth:`evaluate_surface`.

        ``ArithmeticError`` and NOT ``Exception``, deliberately. It covers
        ZeroDivisionError, OverflowError and FloatingPointError, the
        failures that belong to the numbers, while a TypeError or an
        AttributeError still raises loudly, because those are defects in the
        code and hiding one costs far more than it saves. This program has
        already paid for the wide version once: the blanket
        ``except Exception`` in the compute worker turned Slope Search's
        TypeError into a generic "Error" dialog with no results, in every
        release up to v0.1.77 (see the note in ``SlopeSearch.__init__``).

        The one ArithmeticError ever seen in practice — a mass lying
        entirely inside a material with no shear strength, 147 of the 4860
        circles of the problem-27 reference grid — is now answered by the
        methods themselves before any division happens. Reaching this
        handler therefore means something NEW, which is why the message
        carries the exception's own text instead of a fixed phrase.

        v0.1.108 — and it is where the rapid-drawdown guard goes, for the
        same "one place" argument, one level up: a project can ask for a
        drawdown and be handed a method that does not perform one, and the
        answer that comes back is the ordinary drained factor of safety
        with nothing to say it is not the drawdown one (anomaly A98-1,
        +63 % measured on the Appendix G circle). The check is a question
        about the pair, so it belongs where the pair meets.

        It RAISES rather than returning an invalid result, because it is
        not a fact about this surface — every surface of the run would come
        back the same way, and a search that reports "no valid surfaces"
        buries the cause in the invalid-surface report. ``RapidDrawdownError``
        is a ``RuntimeError``, so the handler below does not swallow it.

        Cost on the ordinary path is one attribute read per surface —
        ``rapid_drawdown`` is False — against a solve of a few
        milliseconds, which is the same order of magnitude the v0.1.65
        note settles by counting rather than by the stopwatch.
        """
        gap = drawdown_gap(project, self.method)
        if gap:
            # v0.1.350 (D335) -- with its code, as every other refusal
            raise RapidDrawdownError(gap, code=gap.code, values=gap.args)
        try:
            res = self.method.compute_fos(project, surface, slices)
        except ArithmeticError as exc:
            from .methods.base import REASON_NON_PHYSICAL_FOS
            res = LEMResult(
                fos=None,
                converged=False,
                iterations=0,
                method_id=self.method.METHOD_ID,
                surface=surface,
                slices=slices,
                **msg.failure(msg.ARITHMETIC_FAILURE, error=str(exc)),
                reason=REASON_NON_PHYSICAL_FOS,
            )
        self._against_direction(project, res)   # v0.1.582 (D555)
        self._is_admissible(res)     # marks res.admissible in place
        self._solve_ky(project, surface, slices, res)
        return res

    # ------------------------------------------------------------------
    def _against_direction(self, project: Project, res) -> None:
        """v0.1.582 (D555) -- a solved surface that slides against the
        declared Failure Direction is invalid, the reference's -107: see
        ``failure_direction.AGAINST_DIRECTION_INVALID``. Its factor is kept
        on the result, beside the sentence that says why it does not count.
        Here, in the single door, so that no search, Optimize Surfaces or
        the probabilistic sampler can walk around it. Not where the model's
        declaration contradicts its own ground (asked once per project):
        the run's note says so."""
        from . import failure_direction as fd
        if (not fd.AGAINST_DIRECTION_INVALID or res is None
                or not res.is_valid):
            return
        cache = self.__dict__.setdefault("_direction_rule_cache", {})
        key = id(project)
        applies = cache.get(key)
        if applies is None:
            applies = not fd.declared_contradicts_ground(project)
            cache[key] = applies
        if not applies or not fd.slides_against_declared(project, res):
            return
        from .methods.base import REASON_AGAINST_FAILURE_DIRECTION
        res.set_error(msg.AGAINST_FAILURE_DIRECTION,
                      REASON_AGAINST_FAILURE_DIRECTION)

    # ------------------------------------------------------------------
    def _solve_ky(self, project, surface, slices, res) -> None:
        """Attach the critical seismic coefficient to a solved surface.

        Here and nowhere else, for the reason every other cross-cutting
        rule in this class is here: ``_analyse`` is the single door the
        seven searches, Optimize Surfaces and the probabilistic sampler
        all reach the engine through, so a Ky computed anywhere else is a
        Ky some door can walk around.

        It costs nothing when the modes are off — one attribute read — and
        about eight extra solves per surface when they are on. That is the
        price of the question, not of this implementation: the coefficient
        is defined by an equation the solver has to be run to evaluate.

        The slices are reused as they are. The slicer does not read the
        seismic coefficient, so they are the right slices for every trial
        value — see ``ogr_slip2d.yield_acceleration``.
        """
        cfg = self.seismic_analysis
        if cfg is None or not cfg.needs_ky:
            return
        if res is None or not res.is_valid:
            return
        from .yield_acceleration import critical_seismic_coefficient
        # ``res.fos`` is FS at the project's OWN horizontal coefficient,
        # which is FS(0) only when that coefficient is zero. Handing it to
        # the solver as the starting point of a scan over kh would be
        # comparing two different questions: a model carrying kh = 0.15
        # would have its scan anchored at the factor WITH the earthquake
        # and then walk kh from zero, so every bracket would be wrong and
        # a plausible Ky would come back. When the project applies a
        # coefficient of its own, the solver is left to evaluate FS(0)
        # itself — one extra solve, and the right question.
        seismic = getattr(project, "seismic", None)
        applied_kh = (float(getattr(seismic, "kh", 0.0) or 0.0)
                      if getattr(seismic, "enabled", False) else 0.0)
        out = critical_seismic_coefficient(
            self.method, project, surface, slices,
            target_fos=float(cfg.ky_target_fos),
            fos_initial=(res.fos if applied_kh == 0.0 else None))
        if res.details is None:
            res.details = {}
        res.details["ky"] = out.ky
        res.details["ky_fos"] = out.fos_at_ky
        if out.note:
            res.details["ky_note"] = out.note

    # ------------------------------------------------------------------
    def _weak_bands(self, project: Project):
        """The project's weak layers, cached for the length of a search.

        Cached under the SAME condition ``_bond_profiles`` uses and for the
        same reason: inside ``regions_frozen()`` the model does not move by
        contract, so building the list once is safe, and outside it the only
        caller is a tooltip. The list itself is cheap; what it saves is a walk
        over every boundary of the model for every trial surface of a grid.
        """
        cached = getattr(self, "_weak_bands_cache", None)
        frozen = getattr(project, "_regions_freeze_depth", 0)
        if cached is not None and frozen:
            return cached
        from .weak_layers import weak_layer_bands
        bands = weak_layer_bands(project)
        if frozen:
            self._weak_bands_cache = bands
        return bands

    def _note(self, line: str) -> None:
        """Record a line to be reported once, however often it is raised."""
        notes = getattr(self, "_pending_notes", None)
        if notes is None:
            notes = self._pending_notes = []
        if line not in notes:
            notes.append(line)

    def nominal_surfaces(self) -> Optional[int]:
        """The surfaces this search plans to evaluate, the measure of
        ``slice_store.SPILL_MIN_CIRCLES`` (v0.1.410, D383 V3). None: a
        search that does not say keeps its population in memory."""
        return None

    def _keep(self, result, res) -> None:
        """Add ``res`` to the population, and with a ``slice_store`` hand
        its slices to it: the one door of every search's population
        (v0.1.410, D383 V3). After ``_analyse``, so the admissibility
        checks and Ky have read the slices in memory. The surfaces an
        optimisation adds are not kept here: they are special, and stay in
        memory as the critical does."""
        result.evaluations.append(res)
        store = self.slice_store
        if store is not None:
            store.spill(res)

    #: v0.1.426 (D377) — reuse a candidate the same run already evaluated
    #: (Simulated Annealing, Particle Swarm). The A/B switch of the tests:
    #: off, every candidate is evaluated again, as before this version.
    _REUSE_DUPLICATES = True

    def _new_memo(self) -> Optional[dict]:
        """A memo for one run, or None with the reuse switched off."""
        return {} if self._REUSE_DUPLICATES else None

    def _recorded(self, evaluate) -> tuple:
        """``(value, state)``: what ``evaluate()`` returns, and what it did
        to the search's own run state, so a duplicate can do it again.

        v0.1.426 (D377). An evaluation leaves two traces on the SEARCH
        besides its result: the refusal counters of ``_RUN_COUNTERS`` (one
        per surface refused for a reason the notes count) and
        ``_last_refusal``. The notes of ``_note`` need nothing: they are
        de-duplicated by line, so the same evaluation would not add one
        again. ``state`` is the increment of each counter and the refusal
        the evaluation wrote, or ``_UNTOUCHED``.
        """
        before = {c: getattr(self, c, 0) or 0 for c in _RUN_COUNTERS}
        last = getattr(self, "_last_refusal", None)
        self._last_refusal = _UNTOUCHED
        try:
            value = evaluate()
        finally:
            refusal = self._last_refusal
            if refusal is _UNTOUCHED:
                self._last_refusal = last
        moved = {}
        for c in _RUN_COUNTERS:
            now = getattr(self, c, 0) or 0
            if now != before[c]:
                moved[c] = now - before[c]
        return value, (moved, refusal)

    def _replayed(self, state) -> None:
        """Do again to the run state what the recorded evaluation did."""
        moved, refusal = state
        for c, n in moved.items():
            setattr(self, c, (getattr(self, c, 0) or 0) + n)
        if refusal is not _UNTOUCHED:
            self._last_refusal = refusal

    def _count_misses_ground(self) -> None:
        """One circle that does not cut the ground twice (v0.1.261, D263)."""
        self._misses_ground = getattr(self, "_misses_ground", 0) + 1
        self._last_refusal = REFUSED_MISSES_GROUND

    def _count_leaves_external(self, why: str) -> None:
        """One circle that left the External Boundary between its crossings
        with the ground, the reference's -103 (v0.1.445, D420); ``why`` says
        through what: ``REFUSED_LEAVES_EXTERNAL`` or
        ``REVERSE_CURVATURE_SIDE``."""
        self._leaves_external = getattr(self, "_leaves_external", 0) + 1
        self._last_refusal = why

    @contextlib.contextmanager
    def _off_the_census(self):
        """Evaluate surfaces that are not members of the search's
        population: the census counters (:data:`_CENSUS_COUNTERS`) are put
        back as they were on the way out (v0.1.445, D420)."""
        kept = {name: getattr(self, name, 0) for name in _CENSUS_COUNTERS}
        try:
            yield
        finally:
            for name, n in kept.items():
                setattr(self, name, n)

    def _unsliceable_note(self, result) -> list[str]:
        """What to say when the slicer refused surfaces whole.

        Overridden where a search can be more specific about the cause;
        this is the wording for the ones that cannot. It says the count
        and the remedy and does NOT guess the reason, because more cuts
        than slices is only the usual one: the same return also covers a
        degenerate width and a failed tension-crack truncation.
        """
        n = getattr(self, "_unsliceable", 0)
        total = n + getattr(result, "valid_count", 0)
        return [_snote(SN.UNSLICEABLE, n=n, total=total,
                       num_slices=self.num_slices)]

    def _outside_model_note(self) -> str:
        """What to say when surfaces were refused for leaving the soil.

        Separate from :meth:`_unsliceable_note` because the two faults have
        opposite remedies, and the wrong one is actively misleading: no
        number of slices puts a surface back inside the model. The guards
        of v0.1.84 and v0.1.126 reject such surfaces before they are ever
        sliced, so this note firing at all means one reached the slicer by
        a door those guards do not watch — which is worth saying out loud
        rather than counting in silence.
        """
        return _snote(SN.OUTSIDE_MODEL, n=getattr(self, "_outside_model", 0))

    def _orphan_material_note(self) -> str:
        """What to say when surfaces were refused for crossing a region
        whose material no longer exists (v0.1.298, D298)."""
        return _snote(SN.ORPHAN_MATERIAL,
                      n=getattr(self, "_orphan_material", 0))

    def _end_off_ground_note(self) -> str:
        """What to say when polylines were refused at an end.

        v0.1.258 (D244). A polyline's first and last vertices must be ON
        the ground. One below it used to be sliced with a vertical outer
        face that carried nothing, and came out valid and lower; one above
        it was refused and blamed on the slice count.
        """
        below = getattr(self, "_end_below_ground", 0)
        above = getattr(self, "_end_above_ground", 0)
        parts = []
        if below:
            parts.append(SN.nested_search_note(SN.END_BELOW, n=below))
        if above:
            parts.append(SN.nested_search_note(SN.END_ABOVE, n=above))
        return _snote(SN.END_OFF_GROUND, n=below + above, parts=parts)

    def _base_above_ground_note(self) -> str:
        """What to say when surfaces were refused for a base in the air.

        v0.1.259 (D256). Between its two ends a slip surface has to stay
        under the ground; where its base rises above it, part of the mass
        would be in the air. Said apart from :meth:`_unsliceable_note`
        because the remedy is the opposite one: no number of slices puts
        the base back under the ground.
        """
        return _snote(SN.BASE_ABOVE_GROUND,
                      n=getattr(self, "_base_above_ground", 0))

    def _no_valid_surface_note(self, result, slicer_counts=None) -> str:
        """What to say when the run ends with no valid surface at all.

        ``slicer_counts`` maps the attributes of :data:`_SLICER_COUNTS` to
        what the SEARCH counted; ``run`` takes them before the user's
        surfaces (v0.1.446, D403), whose refusals were added here although
        each already had its own note. None reads them live, for a caller
        with no user's surfaces.

        v0.1.261 (D263). Until now a search that found nothing said
        nothing: on the 109 of the verification bank, with its Slope
        Limits read as the starting and ending ranges, a Block Search
        refused all 5000 of its surfaces and left neither a note nor an
        evaluation. Raised only in that case, because refusals are routine
        in any search with filters and a note on every run is noise.

        It names what the run counted, and says plainly that the rest has
        no recorded reason: several of the earlier refusals in a Block or
        Path Search are still anonymous, and a note that implied it had
        accounted for everything would be the silence again in other
        words. The counts are of surfaces for the Slope Limits and for the
        circles that miss the ground or leave the External Boundary, and of
        pieces (masses, weak-layer cases) for the slicer's reasons.
        """
        # v0.1.349 (D335) -- every reason a fragment with its code, in the
        # list the sentence joins with "; "; the windows of the Slope Limits
        # are one code per count, because the "and" between two of them is
        # a word of the sentence and not data
        parts = []
        n = int(getattr(result, "outside_slope_limits", 0) or 0)
        if n:
            sets = list(self.slope_limit_sets or ())
            if not sets:
                parts.append(SN.nested_search_note(SN.R_SLOPE_LIMITS, n=n))
            elif len(sets) == 1:
                (lo, hi), = sets
                parts.append(SN.nested_search_note(SN.R_SLOPE_LIMITS_ONE,
                                                   n=n, lo=lo, hi=hi))
            elif len(sets) == 2:
                (lo1, hi1), (lo2, hi2) = sets
                parts.append(SN.nested_search_note(
                    SN.R_SLOPE_LIMITS_TWO, n=n, lo1=lo1, hi1=hi1, lo2=lo2,
                    hi2=hi2))
            else:
                parts.append(SN.nested_search_note(
                    SN.R_SLOPE_LIMITS_MANY, n=n, windows=" and ".join(
                        "[%g, %g]" % (lo, hi) for lo, hi in sets)))
        n = int(getattr(result, "misses_ground", 0) or 0)
        if n:
            parts.append(SN.nested_search_note(SN.R_MISSES_GROUND, n=n))
        # v0.1.495 (D434) — the -1000, until now among the two above
        n = int(getattr(result, "no_valid_radius", 0) or 0)
        if n:
            parts.append(SN.nested_search_note(SN.R_NO_VALID_RADIUS, n=n))
        # v0.1.445 (D420) — and those that left the External Boundary
        # between their crossings with the ground, until now "for reasons
        # this search does not record"
        n = int(getattr(result, "leaves_external", 0) or 0)
        if n:
            parts.append(SN.nested_search_note(SN.R_LEAVES_EXTERNAL, n=n))
        for attr, code in _SLICER_COUNTS:
            n = (getattr(self, attr, 0) if slicer_counts is None
                 else slicer_counts.get(attr, 0))
            if n:
                parts.append(SN.nested_search_note(code, n=n))
        n = (int(getattr(result, "ends_below_ground", 0) or 0)
             + int(getattr(result, "ends_above_ground", 0) or 0))
        if n:
            parts.append(SN.nested_search_note(SN.R_END_OFF, n=n))
        n = int(getattr(result, "bases_above_ground", 0) or 0)
        if n:
            parts.append(SN.nested_search_note(SN.R_BASE_ABOVE, n=n))
        n = int(getattr(result, "focus_rejected", 0) or 0)
        if n:
            parts.append(SN.nested_search_note(SN.R_FOCUS, n=n))
        priced = sum(1 for r in result.evaluations if not r.is_valid)
        return _snote(
            SN.NO_VALID, total=result.total_count,
            priced=(SN.nested_search_note(SN.NO_VALID_PRICED, n=priced)
                    if priced else SN.NOTHING),
            refused=(SN.nested_search_note(SN.NO_VALID_REFUSED, parts=parts)
                     if parts else SN.NOTHING))

    def _on_model_edge_note(self) -> str:
        """What to say when a tolerance decided a base was inside.

        v0.1.151, defect D64. These surfaces were NOT discarded — this is
        the opposite of :meth:`_outside_model_note`, and the two must not
        read alike. A slice base landed on the edge of the model, close
        enough to it that the regions the analysis queries are not resolved
        that finely, and it was taken as being in the soil.

        Said out loud because a tolerance that decides in silence cannot be
        told from a measurement, which is the rule
        ``water_surface_defined_at`` established in v0.1.96 and the one
        ``_material_at`` was fixed for in v0.1.143. On a model where this
        fires in numbers, the geometry has a surface daylighting on a
        vertex — usually a Material Boundary that starts exactly on the
        External Boundary — and the user is the one who can say whether
        that is what was meant.
        """
        return _snote(SN.ON_MODEL_EDGE, n=getattr(self, "_on_model_edge", 0))

    def _base_angle_ok(self, project: Project, trial, slices) -> bool:
        """Reject a clipped surface whose base turns too steeply to solve.

        A near-vertical base makes the limit-equilibrium equations
        ill-conditioned: ``m_alpha = cos a (1 + tan a tan phi / F)`` collapses
        towards zero as the base approaches the vertical while the normal
        force it divides grows without bound, and every classical formulation
        assumes the base is a shear plane rather than a wall.

        SCOPED TO SURFACES A WEAK LAYER ACTUALLY CLIPPED, and that is a
        deliberate narrowing of what the reference does with the same setting.
        The reference applies its ceiling to every column; applying it here to
        every surface would change results in models that have no weak layers
        at all — including the published cases this project is validated
        against — and a feature is not allowed to move those. The steep base
        this ceiling exists for is the one a joint creates: where a layer
        simply stops, the surface drops back to the arc down a vertical step.

        v0.1.190 (D110) — so this is NOT the only ceiling on a base angle,
        and it is the one that reaches less. Under ``phi = 0`` the m-alpha
        check degenerates into a bare ceiling of ``acos(0.2) = 78.5`` deg
        over every surface of the methods ``checks.M_ALPHA_SCREENED``
        covers, applied by :meth:`_is_admissible`. Which of the two governs
        is now said out loud by
        ``analysis_runner._base_angle_scope_notes``; the scope here is
        unchanged, and D61 is the decision not to unify them.
        """
        if not isinstance(trial, WeakLayerSurface):
            return True
        try:
            limit = float(project.settings.advanced.max_base_angle_deg)
        except (AttributeError, TypeError, ValueError):
            return True
        if not (0.0 < limit < 90.0):
            return True
        limit_rad = math.radians(limit)
        for sl in slices:
            if abs(sl.base_angle) > limit_rad:
                self._note(_snote(
                    SN.WEAK_LAYER_STEEP,
                    angle=math.degrees(abs(sl.base_angle)), limit=limit))
                return False
        return True

    # ------------------------------------------------------------------
    def _focus_rejects(self, candidate) -> bool:
        """Whether the focus objects rule this candidate out.

        v0.1.129, defect D33. One dispatcher, shared by every search, and
        it asks the predicate that MATCHES WHAT THE SEARCH GENERATED: a
        circle is asked about its centre and radius, a piece-wise linear
        surface about its vertices. The two are not interchangeable — a
        circle re-tested as its own chord approximation answers a
        different question — so the choice is made here once instead of
        by seven callers who could each choose differently.

        ``candidate`` may be a :class:`SlipCircle`, a :class:`SlipSurface`
        or a bare sequence of ``(x, y)``. Returns False with no work at
        all when no focus object is defined, which is the common case.
        """
        if not self.focus_objects:
            return False
        from .focus import accepts_surface as _accepts_surface

        radius = getattr(candidate, "radius", None)
        if radius is not None:
            return self._focus_rejects_circle(
                candidate.centre_x, candidate.centre_y, radius)
        polyline = getattr(candidate, "polyline", None)
        if polyline is not None:
            pts = [(v.x, v.y) for v in polyline.vertices]
        else:
            pts = [(float(p[0]), float(p[1])) for p in candidate]
        return not _accepts_surface(self.focus_objects, pts)

    def _focus_rejects_circle(self, cx: float, cy: float, r: float) -> bool:
        """:meth:`_focus_rejects` for a circle not yet built into one.

        The circle generators ask through here so that a rejected circle
        never costs a :class:`SlipCircle` construction — which carries a
        ``uuid4`` — on top of the two distance calculations that rejected
        it. That ordering is the whole argument for focusing being worth
        using; see ``focus.py``.
        """
        if not self.focus_objects:
            return False
        from .focus import accepts as _accepts_circle
        return not _accepts_circle(self.focus_objects, cx, cy, r)

    def _best_of_masses(self, project: Project, candidates) -> Optional[LEMResult]:
        """The most critical mass among several DISJOINT candidates.

        A surface that crosses the ground more than twice does not define
        one failure mechanism but several separate ones, and the critical
        mechanism is the one with the lowest factor of safety. Choosing
        among them therefore belongs to the engine and not to the caller,
        who has no way of knowing there was more than one. v0.1.485 (D374):
        "most critical" is ``critical``'s order (``criticality_key``), so an
        admissible mass beats a lower inadmissible one.

        Shared by the two public doors — :meth:`evaluate_circle` and
        :meth:`evaluate_surface` — precisely so they cannot drift apart
        again. Until v0.1.101 this loop existed twice: once here, walking
        the masses, and once inside ``evaluate_surface`` with the walk
        missing, so the same circle got two different answers depending on
        which method you called.

        A candidate that cannot be sliced, that resolves to fewer than
        three slices or that fails one of the Surface Filters is skipped,
        not returned: it is not an answer about a shorter surface, it is no
        answer at all. If NO candidate survives the result is ``None``,
        which is what both doors have always returned in that case. Every
        search counts that ``None`` as one invalid surface, so filtering
        moves surfaces from valid to invalid and NEVER moves the total —
        the denominator a user compares between runs stays put (v0.1.83).

        v0.1.102 — this is where the three Surface Filters live, and there
        is exactly one of it. Both public doors pass through here, the six
        searches reach the engine through those doors, and so do Optimize
        Surfaces and the probabilistic sampler; a filter placed anywhere
        else would be a filter some door could walk around.

        Ordered by what each one costs. Minimum Elevation is pure geometry
        and is asked before slicing; Minimum Depth needs the slices by
        definition, so it is asked after them and before the solve.
        """
        best: Optional[LEMResult] = None
        lowest: Optional[LEMResult] = None
        # v0.1.261 (D263) — whether a piece of this surface fell to the
        # Slope Limits, for the count below.
        limits_refused = False
        # v0.1.446 (D403) — and to the ceiling on a weak-layer clip's base
        steep_refused = False
        for mass in candidates:
            # v0.1.121 — one mass becomes one surface per weak-layer case, and
            # the worst of them is the answer. It goes HERE, wrapped around the
            # loop that already picks the worst of several disjoint masses,
            # because this method is the single door every search reaches the
            # engine through — the same argument v0.1.102 used for the Surface
            # Filters and v0.1.118 for the Slope Limits. A model with no weak
            # layers yields the mass itself, unchanged and not wrapped, so its
            # numbers cannot move.
            for trial in self._weak_layer_cases(project, mass):
                # Minimum Elevation — the lowest point of the SURFACE (not of
                # the mass) may not go below the user's elevation.
                if self.min_elevation is not None:
                    y_low = lowest_elevation(trial)
                    if y_low is not None and y_low < self.min_elevation:
                        continue
                _why = []
                slices = self._slice_trial(project, trial, _why)
                if TOUCHED_MODEL_EDGE in _why:
                    # v0.1.151 — NOT a refusal: a base on the edge of the
                    # model that a tolerance ruled inside. Counted before
                    # the refusal test below because it can be reported on
                    # a surface that was sliced perfectly well, and it is
                    # the only thing that says a tolerance was used.
                    self._on_model_edge = getattr(
                        self, "_on_model_edge", 0) + _why.count(
                            TOUCHED_MODEL_EDGE)
                if slices is None and REFUSED_ORPHAN_MATERIAL in _why:
                    # v0.1.298 (D298) — refused because a slice base fell in
                    # a region whose material no longer exists. Counted
                    # apart: it used to be "outside the External Boundary",
                    # which sent the user to the wrong place.
                    self._orphan_material = getattr(
                        self, "_orphan_material", 0) + 1
                    self._last_refusal = REFUSED_ORPHAN_MATERIAL
                    continue
                if slices is None and REFUSED_OUTSIDE_MODEL in _why:
                    # v0.1.143 — refused because a slice base left the soil,
                    # which is a different fault from the one below and asks
                    # for the opposite remedy: more slices cannot put a
                    # surface back inside the model. Counted apart so the
                    # note names the right culprit.
                    self._outside_model = getattr(
                        self, "_outside_model", 0) + 1
                    self._last_refusal = REFUSED_OUTSIDE_MODEL
                    continue
                if slices is None and REFUSED_END_BELOW_GROUND in _why:
                    # v0.1.258 (D244) — an end of a polyline inside the
                    # soil. Counted apart for the same reason as the one
                    # above: more slices cannot put an end on the ground.
                    self._end_below_ground = getattr(
                        self, "_end_below_ground", 0) + 1
                    self._last_refusal = REFUSED_END_BELOW_GROUND
                    continue
                if slices is None and REFUSED_END_ABOVE_GROUND in _why:
                    # v0.1.258 (D244) — and one in the air, refused since
                    # v0.1.100 and counted until now as unsliceable.
                    self._end_above_ground = getattr(
                        self, "_end_above_ground", 0) + 1
                    self._last_refusal = REFUSED_END_ABOVE_GROUND
                    continue
                if slices is None and REFUSED_BASE_ABOVE_GROUND in _why:
                    # v0.1.259 (D256) — a base above the ground between
                    # the ends. Counted apart: until now it fell into the
                    # unsliceable count below, whose note asks for more
                    # slices, and no slice count cures it.
                    self._base_above_ground = getattr(
                        self, "_base_above_ground", 0) + 1
                    self._last_refusal = REFUSED_BASE_ABOVE_GROUND
                    continue
                if slices is None:
                    # v0.1.135 — the slicer refused this surface WHOLE, and
                    # overwhelmingly for one reason: more mandatory cuts than
                    # slices to spend on them (``_slice_boundaries``). Counted
                    # HERE, where every search reaches the slicer, for the same
                    # argument v0.1.102 used for the Surface Filters — a count
                    # kept anywhere else would be a count some door walks past.
                    # Until now only the non-circular Auto Refine kept it, and
                    # it is Block and Path that need it most: their surfaces
                    # carry a vertex per generated point plus every layer
                    # crossing, while a circle has no kinks at all.
                    self._unsliceable = getattr(self, "_unsliceable", 0) + 1
                    self._last_refusal = "unsliceable"
                    continue
                if len(slices) < 3:
                    continue
                # Slope Limits — both ends of the MASS must daylight inside
                # them. Asked here, after slicing, because that is the first
                # moment the extent is known for a circle: its own endpoints
                # are wherever the arc meets the ground, and on an arc that
                # cuts the ground more than twice each mass has its own pair.
                # A polyline knows its extent earlier, but answering the same
                # question in two places is how the two answers drift apart.
                # v0.1.146 — membership in ONE OF the windows, not a
                # span: with two windows the span would include the gap
                # between them, and excluding that gap is the only reason
                # to declare two (D50).
                if self.slope_limit_sets is not None:
                    sets = self.slope_limit_sets
                    hull = _slope_limits_hull(sets)
                    tol = 1e-9 * max(abs(hull[1] - hull[0]), 1.0)
                    if not (_within_slope_limits(
                                slices[0].base_x_left, sets, tol)
                            and _within_slope_limits(
                                slices[-1].base_x_right, sets, tol)):
                        limits_refused = True
                        continue
                # Filter by minimum "area" (here approximated as Σ w_i · h_i)
                area = sum(s.width * max(s.height, 0.0) for s in slices)
                if area < self.min_area:
                    continue
                # Minimum Depth — the MAXIMUM slice height, measured vertically
                # from the slip surface to the ground surface, must EXCEED the
                # value; this is the filter for shallow surfaces. Maximum and
                # not mean, and not per slice: a deep mechanism is deep
                # somewhere, and one thin slice at the toe does not make it
                # shallow. ``Slice.height`` is already that vertical distance,
                # taken to the mean ground elevation over the slice, which is
                # the same column its weight is computed from.
                if self.min_depth is not None:
                    if max(s.height for s in slices) <= self.min_depth:
                        continue
                # v0.1.121 — the base-angle ceiling, asked after slicing
                # because a base angle is a property of a slice.
                if not self._base_angle_ok(project, trial, slices):
                    steep_refused = True
                    continue
                # v0.1.464 (D357) -- a method with non-vertical slices
                # (Sarma) is analysed on its wedges, built on the slices
                # every filter above has just judged. The flag is read on
                # the object that is analysed, which may be a wrapper.
                if getattr(self.method, "NON_VERTICAL", False):
                    # v0.1.471 -- with «all surfaces» each mass is analysed
                    # on its optimised faces; when no policy gives a factor
                    # the optimiser has nothing to start from, and the
                    # surface goes the ordinary way (its refusal, counted)
                    res = self._all_angles_optimised(project, trial, slices)
                    if res is None:
                        wedges = self._wedge_trial(project, trial, slices)
                        # The method's own refusal of the surface (its
                        # wedges cannot be built), with the code, like the
                        # solver's: a single-surface door then says why,
                        # not a filter.
                        res = (self._analyse(project, trial, wedges)
                               if wedges is not None
                               else self._wedge_refusal(trial, slices))
                else:
                    res = self._analyse(project, trial, slices)
                if res is None:
                    continue
                # v0.1.559 (D492) -- the lowest valid mass whatever its
                # admissibility, so a lower inadmissible mass passed over
                # below can still be reported (``SearchResult.critical_any``).
                if res.is_valid and (lowest is None or self.score(res)
                                     < self.score(lowest)):
                    lowest = res
                if best is None:
                    best = res
                elif res.is_valid and (criticality_key(res, self.score)
                                       < criticality_key(best, self.score)):
                    # v0.1.485 (D374) -- ``critical``'s order: an admissible
                    # mass beats a lower inadmissible one. An invalid
                    # one still never replaces what is there.
                    best = res
        if (best is not None and lowest is not None and lowest is not best
                and not getattr(lowest, "admissible", True)
                and self.score(lowest) < self.score(best)):
            # v0.1.559 (D492) -- kept on the mass that was published, not in
            # the population: a circle is still one surface (D374)
            best.lower_inadmissible = lowest
        if best is None and steep_refused:
            # v0.1.446 (D403) — said until now only in the run's note, so
            # the door of one surface said it "does not cut the model" and a
            # hand-drawn one blamed a filter. Before the Slope Limits below,
            # which keep the last word: they are what the census counts.
            self._last_refusal = REFUSED_WEAK_LAYER_STEEP
        if best is None and limits_refused:
            # v0.1.261 (D263) — once per SURFACE, not per mass or weak-layer
            # case: the census counts surfaces. Until now this rejection
            # left no trace at all, and the single-surface door blamed a
            # surface that "does not cut the model".
            self._outside_slope_limits = getattr(
                self, "_outside_slope_limits", 0) + 1
            self._last_refusal = REFUSED_OUTSIDE_SLOPE_LIMITS
        return best

    # ------------------------------------------------------------------
    # v0.1.471 (D357) -- Sarma's optimised faces (``sarma.optimize_angles``)
    def _angle_optimum(self, project: Project, surface, vertical,
                       progress=None):
        """The faces of ``surface`` that make the method's factor least, by
        :func:`ogr_slip2d.sarma.optimize_angles.optimize`, each trial solved
        and judged as the search judges a surface (valid and admissible),
        outside the census (the trials are not surfaces of the search)."""
        from .sarma.optimize_angles import optimize
        m = self.method

        def build(policy=None, boundaries=None, face_angles=None):
            return m.wedges_for(project, surface, vertical, policy=policy,
                                boundaries=boundaries, face_angles=face_angles)

        def evaluate(w):
            try:
                r = m.compute_fos(project, surface, w)
            except ArithmeticError:
                return None
            if r is None or not r.is_valid or r.fos is None:
                return None
            return r if self._is_admissible(r) else None

        return optimize(project, build=build, evaluate=evaluate,
                        gain=float(m.tolerance), progress=progress)

    def _angles_mode(self):
        """The optimised mode of the method's faces, or None: none either
        when its faces are frozen (a probabilistic sample)."""
        if getattr(self.method, "frozen_faces", None) is not None:
            return None
        return getattr(self.method, "optimize_angles", None)

    def _all_angles_optimised(self, project: Project, trial, slices):
        """With «all surfaces» (``optimized_all``), the result of ``trial``
        on its optimised faces, or None when the mode is another, there is
        no face to move, or no policy gives a valid factor."""
        from .sarma.angles import OPTIMIZED_ALL
        if self._angles_mode() != OPTIMIZED_ALL:
            return None
        opt = self._angle_optimum(project, trial, slices)
        if opt is None:
            return None
        return self._optimised_result(project, trial, opt, OPTIMIZED_ALL)

    def _optimised_result(self, project: Project, surface, opt, mode):
        """The result of the optimised wedges, analysed as any surface
        (admissibility, Ky), with what the optimiser did in ``details``."""
        opt.wedges.angle_policy = mode
        res = self._analyse(project, surface, opt.wedges)
        res.details = dict(res.details or {})
        res.details.update(opt.details(mode))
        return res

    def _not_worse(self, new, old) -> bool:
        """Whether ``new`` ranks as ``old`` or before it, as ``critical``
        ranks a run's surfaces: admissible first, then this search's
        objective (``score``)."""
        a_new = getattr(new, "admissible", True)
        a_old = getattr(old, "admissible", True)
        if a_new != a_old and not self.critical_includes_inadmissible:
            return bool(a_new)
        return self.score(new) <= self.score(old)

    def optimized_angles_of(self, project: Project, res, progress=None):
        """With «optimised, global minimum» (``optimized_global``), ``res``
        computed again on its optimised faces: a NEW result (Interpret
        caches on the object). None, ``res`` kept, when the mode is
        another, ``res`` is not a valid result on wedges, there is no face
        to move or no start, or the new result would rank
        after it under an objective other than F, Ky say: the faces
        minimise F and Ky can rise with them (the review of 0.1.471 measured
        0.09979 to 0.10064, and the critical surface moved to another); said
        on ``res``, the owner's decision. The single-surface door
        (``analysis_runner.evaluate_surfaces``) asks it too: a surface
        evaluated alone is its own global minimum."""
        from .sarma.angles import OPTIMIZED_GLOBAL
        from .sarma.wedges import Wedges
        if (self._angles_mode() != OPTIMIZED_GLOBAL or res is None
                or not res.is_valid):
            return None
        if self.slice_store is not None:
            rehydrate(res)
        if not isinstance(res.slices, Wedges) or res.slices.vertical is None:
            return None
        opt = self._angle_optimum(project, res.surface, res.slices.vertical,
                                  progress)
        if opt is None:
            return None
        new = self._optimised_result(project, res.surface, opt,
                                     OPTIMIZED_GLOBAL)
        # Only under another objective: with F, the new one ranks after the
        # old only when the old factor failed the guard of D457 (the review:
        # problem 5 with γw = 9.81, the bisector's 0.5957 under its larger
        # root 0.6096) or was an inadmissible fallback, neither a factor to
        # keep.
        # v0.1.634 (D492) -- unless the project publishes the inadmissible
        # ones: then that factor IS one to keep.
        kept_factor = (self.critical_includes_inadmissible
                       and not getattr(res, "admissible", True))
        if ((self.objective != OBJECTIVE_FOS or kept_factor)
                and not self._not_worse(new, res)):
            res.details = dict(res.details or {})
            res.details["sarma_angle_kept"] = {
                "objective": str(getattr(self, "objective", "fos")),
                "kept": self.score(res), "optimised": self.score(new)}
            return None
        return new

    def _publish(self, result) -> None:
        """Apply the project's choice about inadmissible surfaces to a
        finished population (:func:`as_published`), in place: the counters
        do not change, a surface is still one evaluation."""
        if not self.critical_includes_inadmissible:
            return
        result.includes_inadmissible = True
        swapped = {}
        for r in result.evaluations:
            new = as_published(r, True)
            if new is not r:
                swapped[id(r)] = (r, new)   # ``r`` held, so its id is not
        if not swapped:                     # reused meanwhile
            return
        for name in ("evaluations", "minima", "steered"):
            items = getattr(result, name, None) or []
            for i, r in enumerate(items):
                if id(r) in swapped:
                    items[i] = swapped[id(r)][1]
        if id(result.optimized) in swapped:
            result.optimized = swapped[id(result.optimized)][1]

    def _optimize_critical_angles(self, project: Project, result) -> None:
        """The critical surface of ``result`` on its optimised faces, IN ITS
        PLACE (the owner's decision of 2026-11-17): the same geometry with
        other faces, so the population, its counters and its census do not
        change, and nothing shows it twice. Under F it replaces the old one
        always: its factor is checked, and when it ranks after the old one
        the old factor was not (D457) or was inadmissible, and the critical
        surface may then be another. Under another objective, only when it
        ranks as it or before it (``optimized_angles_of``). Under the
        Optimize phase, with its progress by steps and the watcher's
        checkpoints."""
        crit = result.critical
        if crit is None or self._angles_mode() is None:
            return
        from ogr_core.progress import OPTIMIZE, progress_phase
        cb = getattr(self, "progress_cb", None)
        with progress_phase(OPTIMIZE):
            new = self.optimized_angles_of(
                project, crit,
                progress=(lambda d, t: cb(d, t)) if cb else None)
        if new is None:
            return
        for name in ("evaluations", "user_evaluations", "minima", "steered"):
            items = getattr(result, name, None) or []
            for i, r in enumerate(items):
                if r is crit:
                    items[i] = new
        if result.optimized is crit:
            result.optimized = new

    def _wedge_trial(self, project: Project, trial, slices):
        """The wedges of a non-vertical method on ``trial`` (v0.1.464,
        D357), or None when the constructor refuses them: counted, with the
        code of the last refusal, for the run's note."""
        why: list = []
        wedges = self.method.wedges_for(project, trial, slices, reasons=why)
        if wedges is None:
            self._wedges_refused = getattr(self, "_wedges_refused", 0) + 1
            self._last_wedge_refusal = next(
                (r for r in why if isinstance(r, tuple)), None)
        return wedges

    def _wedge_refusal(self, trial, slices):
        """The result of a surface whose wedges were refused (v0.1.464): no
        factor, the constructor's code; None when the refusal was the
        slicer's (no code of the constructor), which is counted as one."""
        from .methods.base import REASON_SARMA_REFUSED
        refusal = getattr(self, "_last_wedge_refusal", None)
        if refusal is None:
            return None
        code, args = refusal
        return LEMResult(fos=None, converged=False, iterations=0,
                         method_id=self.method.METHOD_ID, surface=trial,
                         slices=slices, reason=REASON_SARMA_REFUSED,
                         **msg.failure(code, **args))

    def _slice_trial(self, project: Project, trial, reasons: list):
        """``slice_surface`` for one trial surface — through the run's
        :class:`SliceShare` while a grid evaluates its centres in this
        process (v0.1.397, V18), directly otherwise."""
        share = self._active_share
        if share is None:
            return slice_surface(project, trial, num_slices=self.num_slices,
                                 reasons=reasons)
        return share.slice(self, project, trial, self.num_slices, reasons)

    # ------------------------------------------------------------------
    def _weak_layer_cases(self, project: Project, mass):
        """The surfaces to analyse in place of one sliding mass.

        Yields the mass ITSELF when no weak layer reaches it — the same
        object, not a wrapper around it — which is what keeps every model
        without weak layers answering bit for bit as it did before.

        The two policies are read straight off the project rather than
        copied into the search when it is built. That is on purpose: the
        settings that were mirrored into search objects are exactly the ones
        that spent versions being edited in the dialog and read by nobody
        (D07b, D08), and the cure was to have the name the user sees be the
        name the engine consumes.
        """
        bands = self._weak_bands(project)
        if not bands:
            yield mass
            return
        from .weak_layers import weak_layer_variants
        search = getattr(getattr(project, "settings", None), "search", None)
        handling = getattr(search, "weak_layer_handling",
                           WeakLayerHandling.HIGHEST.value)
        max_log2 = getattr(search, "weak_layer_max_cases_log2", 6)
        yield from weak_layer_variants(
            mass, bands, handling=handling, max_cases_log2=max_log2,
            note_cb=self._note,
        )

    # ------------------------------------------------------------------
    def evaluate_circle(
        self, project: Project, circle: SlipCircle
    ) -> Optional[LEMResult]:
        # v0.1.11 — Early-skip: bbox-only checks before doing the
        # full slicing pass. We reject circles that obviously cannot
        # produce a valid failure surface.
        try:
            xmin, ymin, xmax, ymax = project.bounding_box()
        except Exception:
            xmin = ymin = xmax = ymax = None
        if xmin is not None:
            cx, cy, R = circle.centre_x, circle.centre_y, circle.radius
            # v0.1.261 (D263) — the three skips below are circles that
            # cannot cut the ground at all: counted as such, like the
            # circle with no chord in ``_candidate_surfaces``.
            # Skip 1: circle bbox does not overlap model bbox at all
            if (cx + R < xmin or cx - R > xmax
                    or cy + R < ymin or cy - R > ymax):
                self._count_misses_ground()
                return None
            # Skip 2: circle is so high above the model that it
            # cannot intersect the ground (centre well above bbox top
            # AND lower edge above bbox top → no possible intersection)
            if cy - R > ymax:
                self._count_misses_ground()
                return None
            # Skip 3: circle so deep below the bottom that lower edge
            # is more than radius below the model bottom (non-physical)
            if cy + R < ymin:
                self._count_misses_ground()
                return None

        # v0.1.84 — a circle that crosses the ground more than twice
        # defines several DISJOINT sliding masses, and the critical
        # mechanism is the one with the lowest factor of safety. Until now
        # the first mass from the left was taken and the rest discarded
        # unseen; on the Ej_2 reference model that resolved the reference's own
        # critical circle onto a 62 m² lens of level ground beyond the toe
        # (driving moment ≈ 0, so no factor of safety at all) instead of
        # the 184 m² slope failure at FoS = 1.155, and the true critical
        # circle was thrown away as invalid.
        best = self._best_of_masses(
            project, self._candidate_surfaces(project, circle))
        # v0.1.131 — the caller's circle comes out EXACTLY as it went in,
        # and that is a rule rather than tidiness. Until now this method
        # wrote the analysed extent back onto the argument "so the drawing
        # and the number agree", and by v0.1.130 nothing drew from that
        # object any more: the canvas, the exporters and the reports all
        # read ``result.surface``, which carries the analysed mass with its
        # endpoints, its cracks and its wall. The write fed nobody and
        # poisoned the NEXT call on the same object.
        #
        # What it cost, measured on verification problem 22 (Fredlund and
        # Krahn 1977) with Composite Surfaces on: the first call answers for
        # the clipped surface, Bishop 1.3809 against the paper's 1.377; the
        # second call on the SAME object answers 1.9806, the unclipped arc
        # running five feet below the floor of the model. That is defect
        # D15 exactly as v0.1.111 closed it, coming back through the
        # endpoints written here — because a circle that arrives with its
        # endpoints set takes the "named mass" branch of
        # ``_candidate_surfaces`` and is never re-resolved.
        #
        # And it was not a masking defect, which is what its report said:
        # ``run_global_minimum`` and ``run_sensitivity`` rebuild ONE surface
        # and evaluate it on every sample, so a probabilistic run of that
        # model reported 1.3809 for the first sample and 1.9806 for all the
        # rest — five identical samples, no perturbation at all, four wrong.
        return best

    # ------------------------------------------------------------------
    def _candidate_surfaces(self, project: Project, circle: SlipCircle):
        """Yield every sliding mass of ``circle`` that is worth analysing.

        Each is a fresh :class:`SlipCircle` with its endpoints already
        resolved and its reverse curvature already treated, so the caller
        only has to slice and solve. Fresh in every case, the caller's own
        object included: nothing yielded here is the argument, so no caller
        can be left holding a circle this method changed (v0.1.131, D36).

        A circle that ARRIVES with its endpoints set names one mass, and
        only that mass is yielded — no walk over the chords, and reverse
        curvature not revisited, because whatever set those endpoints ran
        already. It still gets the composite clipping and the containment
        rule, which is what makes it the same kind of surface as a mass
        this method resolved itself.

        Masses that leave the soil region are dropped, which is the
        reference's documented behaviour for non-composite circular
        surfaces and what its report counts as error −103. Containment is
        judged on the surface as finally analysed — after any
        reverse-curvature tension crack has moved an endpoint — because
        that is the surface the factor of safety belongs to.

        v0.1.445 (D420) — and OGR counts it too, and says why. When NO mass
        is left to yield, the circle records the reason its chords fell
        (``_last_refusal``), and if one fell for leaving the External
        Boundary — through the floor here, or through a side as a
        reverse-curvature circle whose crack would lie outside the model —
        it is counted once as the -103 (``_count_leaves_external``). Only
        then, so the note and the census say the same thing and nothing is
        counted twice: a circle with a mass left is answered by that mass.
        Until this version these drops left no reason, and a hand-drawn
        circle through the floor was said to be removed by Minimum Area 1,
        or not to meet the ground twice. Measured against the reference's
        two worked reports: 172 + 11 = 183 and 207 + 80 = 287, its -103.

        With Composite Surfaces enabled the mass is CLIPPED to the floor of
        the model instead of being dropped, which is what that option
        means and what it is for: a bedrock horizon is modelled by shaping
        the lower edge of the External Boundary, and a circular search then
        follows it.

        v0.1.111 — until now the option only skipped the rejection, so the
        escaping circle was analysed WHOLE, with slices whose bases stood
        several feet below the model and whose weight came from soil that
        does not exist. On the published circle of verification problem 22
        (Fredlund and Krahn 1977) the arc reached y = 10 against a floor at
        y = 15, only 2 of its 30 slices sat in the weak layer that governs
        the problem, and Bishop came out at 1.9806 against a published
        1.377 to 1.382: +43 %, on the unsafe side. The docstring of this
        very method said the opposite of what the code did — it promised
        the circle would "follow the boundary instead of being rejected by
        it" — which is how the defect survived the reading that found it
        twice.
        """
        from ogr_core.geometry import ground_surface
        from .slicer import (
            _reverse_curvature_mode, apply_tension_crack_truncation,
        )
        from .surface import compose_with_bedrock, leaves_soil_region

        external = project.external_boundary()
        if external is None:
            return
        try:
            composite = bool(project.settings.search.composite_surfaces)
        except AttributeError:
            composite = False
        ext_verts = list(external.polyline.vertices)

        if circle.x_left is not None and circle.x_right is not None:
            # Endpoints that ARRIVE set NAME one sliding mass, and that is a
            # feature the program uses: it is how a caller asks about a mass
            # other than the critical one, so they are honoured and the walk
            # over the chords is skipped. What they may not be is a way past
            # the rules that decide whether the surface exists at all.
            #
            # v0.1.131 — until now they were. This branch handed the circle
            # straight back, so a named mass got neither the composite
            # clipping nor the containment rule: on verification problem 22
            # a pre-resolved circle measured 1.9806 against the 1.3809 of
            # the clipped one, and with the option OFF the same circle —
            # which ``leaves_soil_region`` refuses outright, ``None`` — came
            # back with a factor of safety as soon as its endpoints were
            # set, weighing five feet of soil the model does not contain.
            # That is the reference's error -103 through the back door.
            #
            # On a COPY, and not on the caller's object: ``slice_surface``
            # writes the tension-crack truncation back onto whatever it is
            # handed, so yielding the argument itself would leak the very
            # mutation ``evaluate_circle`` above stopped making.
            #
            # Reverse curvature is deliberately NOT re-applied, for the
            # reason v0.1.82 gives in the slicer: a cached pair of endpoints
            # is never re-cracked, because whatever moved it ran already.
            named = replace(
                circle, tension_cracks=list(circle.tension_cracks or []))
            if composite:
                named = compose_with_bedrock(named, external)
            elif leaves_soil_region(named, ext_verts,
                                    named.x_left, named.x_right):
                # v0.1.445 (D420) — the only mass of this circle, so it is
                # the circle that is refused: said, and counted as -103
                self._count_leaves_external(REFUSED_LEAVES_EXTERNAL)
                return
            yield named
            return

        ground = ground_surface(external)
        chords = circle.candidate_chords(ground)
        if not chords:
            # v0.1.261 (D263) — no pair of crossings with the ground, which
            # is the reference's −101. The degenerate tangent radius the
            # two-window grid emits at a centre with no valid radius ends
            # here, and until now it ended here unseen.
            self._count_misses_ground()
            return
        mode = _reverse_curvature_mode(project)

        # v0.1.445 (D420) — why the chords fell, said only if none is left:
        # ``left`` for the first that left the External Boundary (the -103),
        # ``dropped`` for the first that fell for anything else
        left = dropped = None
        delivered = False
        for x_l, x_r in chords:
            trial = SlipCircle(centre_x=circle.centre_x,
                               centre_y=circle.centre_y,
                               radius=circle.radius)
            trial.x_left, trial.x_right = x_l, x_r
            why: list = []
            if not trial.apply_reverse_curvature(ground, mode=mode,
                                                 reasons=why):
                # The crack outside the model is a side exit, the other half
                # of the -103; the option off and no place for the crack are
                # reasons of their own and not counted
                if why and why[0] == REVERSE_CURVATURE_SIDE:
                    left = left or why[0]
                elif why:
                    dropped = dropped or why[0]
                continue
            # v0.1.109 — the user's Tension Crack boundary, applied
            # BEFORE containment is judged. ``slice_surface`` would
            # truncate this trial anyway, so what this call buys is the
            # order: containment is judged "on the surface as finally
            # analysed", exactly as the docstring above promises, and a
            # trial lying entirely inside the crack zone is dropped here
            # instead of being sliced first and refused after.
            lim = apply_tension_crack_truncation(
                project, trial, ground, trial.x_left, trial.x_right)
            if lim is None:
                # entirely within the tension crack zone: no slip surface
                dropped = dropped or REFUSED_TENSION_CRACK_ZONE
                continue
            trial.x_left, trial.x_right = lim
            if composite:
                # Clipping REPLACES the containment rule rather than
                # joining it: a clipped surface is inside the soil by
                # construction, so there is nothing left for
                # ``leaves_soil_region`` to reject. A circle that never
                # dipped comes back unchanged, which is what keeps every
                # model without escaping surfaces answering exactly as it
                # did before.
                trial = compose_with_bedrock(trial, external)
            elif leaves_soil_region(
                    trial, ext_verts, trial.x_left, trial.x_right):
                # through the floor of the model: the reference's -103
                left = left or REFUSED_LEAVES_EXTERNAL
                continue
            delivered = True
            yield trial
        # Reached because every caller walks this generator to the end
        # (``_best_of_masses`` and ``_evaluate_trial``, with ``continue``
        # only). A circle with a mass delivered is answered by it.
        if not delivered:
            if left is not None:
                self._count_leaves_external(left)
            elif dropped is not None:
                self._last_refusal = dropped

    # ------------------------------------------------------------------
    def evaluate_surface(
        self, project: Project, surface
    ) -> Optional[LEMResult]:
        """Evaluate any SurfaceProtocol (circular or non-circular).

        v0.1.101 — a CIRCLE is handed to :meth:`evaluate_circle`, and that
        is not a convenience. Until now this door sliced the circle
        directly, and ``slice_surface`` resolves an unresolved circle onto
        the FIRST sliding mass from the left, which on a circle that
        crosses the ground more than twice is whichever mass happens to
        come first — not the critical one. The walk over the masses was
        added to ``evaluate_circle`` in v0.1.84 and this door was left
        outside it, so the same circle gave two different answers
        depending on which public method you called.

        What that cost, on the reference circle of verification problem 27
        (Malkawi & Sarma 2001, after XSTABL v5): the arc grazes the toe
        vertex (38, 63) from 0.0054 ft above it, so it cuts the ground
        FOUR times and defines a 0.9 ft lens between x = 17.62 and 37.95
        as well as the real 22 ft mechanism between x = 38.01 and 169.89.
        This door answered for the lens — Bishop 34.32 against 1.4071, a
        factor of 24 — with no warning of any kind. Janbu corrected,
        34.53 against 1.4026; Spencer and GLE, 34.20 against 1.4071.

        A POLYLINE needs no such walk, and gets none. Its own vertices fix
        where it runs, so a polyline crossing the ground more than twice
        has to RISE ABOVE it in between — and a slice whose base sits above
        its own top is not a mass to choose between, it is a surface the
        slicer refuses whole since v0.1.100 (see the note in
        ``slice_surface``). Measured on the same problem-27 geometry: a
        vertex lifted 0.05 ft over the ground is already enough to have the
        polyline discarded.

        The judgement is made at the slice boundaries, so a poke-through
        narrower than the boundary spacing is not seen as one — but neither
        is it analysed: the surface that gets sliced is the chord polygon
        through the vertices, which runs below the ground, and the factor
        returned belongs to that surface. It is a different mechanism from
        the circle, not a wrong answer about it.
        """
        # v0.1.258 (D244) — why the last surface handed to this door came
        # back with nothing, for a caller that evaluates ONE surface and
        # has to say why (``analysis_runner.evaluate_surfaces``).
        self._last_refusal = None
        if isinstance(surface, SlipCircle):
            return self.evaluate_circle(project, surface)
        # v0.1.126 — and a polyline gets the containment rule a circle has
        # had since v0.1.84. It never did, and every surface an
        # optimisation produces is a polyline: on verification problem 103
        # the walk took the critical surface to y = -4.83 under a model
        # whose floor is y = 0 and came back with 1.0902 where the clipped
        # surface gives 1.2676. Outside the regions the slicer falls back
        # on the FIRST material, which on that model is the weakest of the
        # two, so leaving the model was rewarded. Anomaly D48.
        if self._leaves_soil(project, surface):
            self._last_refusal = "leaves_soil"
            return None
        return self._best_of_masses(project, (surface,))

    def refusal_text(self) -> str:
        """Why the last :meth:`evaluate_surface` gave nothing, in words.

        v0.1.349 (D335) -- with its code: the sentences are the catalogue's
        (``search_note_messages.refusal``), keyed by the refusal recorded.
        """
        return SN.refusal(getattr(self, "_last_refusal", None))

    def given_refusal(self, project):
        """Why this search gave no result for the one surface it was last
        handed, said as every door that evaluates one surface says it.

        The reason it recorded, when it recorded one. Otherwise, with filters
        active that can remove a surface, those filters, named as the run
        names them for a hand-drawn one (v0.1.446, D403): the door of one
        surface said "the surface does not cut the model" of a circle that a
        Minimum Area 1 the model never declared had removed, while the run
        named that Minimum Area. With no reason and no filter, the default
        (``SN.REFUSED_DEFAULT``); and with no External Boundary too, whatever
        the filters (no surface cuts a model that has none, and the search
        leaves without a reason).

        v0.1.493 (D436) -- moved here from ``analysis_runner`` so that
        Optimize asks the same rule: it blamed the slicer for every start
        it could not evaluate, a Minimum Area or a weak layer included.
        """
        if (getattr(self, "_last_refusal", None) is None
                and project.external_boundary() is not None):
            filters = self._user_surface_filters(project)
            if filters:
                return SN.search_note(SN.GIVEN_NO_RESULT_FILTERED,
                                      filters=filters)
        return self.refusal_text()

    def _leaves_soil(self, project: Project, surface) -> bool:
        """Whether a non-circular surface dips below the External."""
        from ogr_core.geometry import BoundaryType
        from .surface import polyline_leaves_soil

        pl = getattr(surface, "polyline", None)
        verts = list(getattr(pl, "vertices", ()) or ())
        if not verts:
            return False
        for b in project.boundaries:
            if b.btype == BoundaryType.EXTERNAL:
                return polyline_leaves_soil(verts, list(b.polyline.vertices))
        return False

    # ------------------------------------------------------------------
    def run(self, project: Project) -> SearchResult:
        """Run the search with the project's region caches frozen.

        v0.1.93 — a template method purely so the freeze cannot be
        forgotten by one search or one caller. Resolving the material at a
        point revalidates the regions cache by rebuilding a signature over
        every boundary vertex, about twice per slice; on the Ej_2 reference
        grid that was 41 % of the run, for a model that by contract does
        not change while it is being analysed.

        It is here rather than in ``analysis_runner.build_search`` for the
        reason v0.1.89 records above: when the interface and direct
        construction come in by different doors, the two end up behaving
        differently. Tests, scripts and ``examples/`` all build their
        search by hand.

        v0.1.104 — and it is why Optimize Surfaces attaches HERE too. The
        option is a post-process over the population the search produced,
        so every one of the six searches would otherwise have to remember
        to run it, and five of them would be right until the sixth was
        written. The freeze covers it as well, which it must: the walk
        evaluates thousands of surfaces against the same unchanging model.
        """
        self._weak_bands_cache = None
        self._pending_notes = []
        # v0.1.261 (D255) — from the one list the parallel grid also reads.
        for name in _RUN_COUNTERS:
            setattr(self, name, 0)
        with project.regions_frozen():
            result = self._run(project)
            # v0.1.408 (D383) — the critical surface of a spilled population
            # back in memory before anything reads it whole (the walk starts
            # from it); the rest of the special ones at the end. Asked only
            # with a store: ``critical`` walks the whole population
            if self.slice_store is not None:
                rehydrate_special(result)
            # v0.1.261 (D263) — taken HERE, before the optimisation and the
            # user's surfaces, which go through the same doors and would
            # otherwise add surfaces the search never generated to its
            # census.
            result.outside_slope_limits = self._outside_slope_limits
            result.misses_ground = self._misses_ground
            # v0.1.445 (D420) — the -103, by the same rule
            result.leaves_external = self._leaves_external
            # v0.1.495 (D434) — and the -1000
            result.no_valid_radius = self._no_valid_radius
            if self.optimize is not None and self.optimize.enabled:
                # v0.1.366 (D362) — said, so a watcher can name the phase:
                # its bar starts again here, over the optimisation
                from ogr_core.progress import OPTIMIZE, progress_phase
                with progress_phase(OPTIMIZE):
                    self._optimize_result(project, result)
            # v0.1.634 (D492) — which of its surfaces the run publishes,
            # once the search and the walk have made theirs
            self._publish(result)
            # v0.1.135 — surfaces the slicer refused whole. Raised after the
            # optimisation for the same reason the drain below is: the walk
            # slices too, and a surface it could not slice is one it silently
            # did not consider.
            if getattr(self, "_unsliceable", 0):
                for line in self._unsliceable_note(result):
                    self._note(line)
            # v0.1.143 — and the surfaces refused for leaving the soil. It
            # fires only when it happened, because a note that appears on
            # every analysis is noise and rule 7 asks for the opposite.
            if getattr(self, "_outside_model", 0):
                self._note(self._outside_model_note())
            # v0.1.298 (D298) — and those that crossed a region whose
            # material was deleted, with the remedy that applies to them
            if getattr(self, "_orphan_material", 0):
                self._note(self._orphan_material_note())
            # v0.1.151 — and the bases a tolerance ruled inside. Same rule:
            # only if it happened, because a note on every analysis is
            # noise.
            if getattr(self, "_on_model_edge", 0):
                self._note(self._on_model_edge_note())
            # v0.1.258 (D244) — and the polylines refused at an end. Same
            # rule: only if it happened.
            result.ends_below_ground = getattr(self, "_end_below_ground", 0)
            result.ends_above_ground = getattr(self, "_end_above_ground", 0)
            if result.ends_below_ground or result.ends_above_ground:
                self._note(self._end_off_ground_note())
            # v0.1.259 (D256) — and the ones whose base rose above the
            # ground between the ends. Same rule: only if it happened.
            result.bases_above_ground = getattr(self, "_base_above_ground", 0)
            if result.bases_above_ground:
                self._note(self._base_above_ground_note())
            # v0.1.157 (D58) — the surfaces the user defined by hand,
            # analysed here and not in ``analysis_runner`` for the reason
            # this template method exists at all: tests, scripts and
            # ``examples/`` build their search by hand, and a door only the
            # interface goes through is a door the other callers behave
            # differently at. AFTER the optimisation on purpose — see the
            # method's docstring.
            # v0.1.446 (D403) — the slicer's counts of the search (with the
            # optimisation's walk, as before), taken before the user's
            # surfaces add theirs: each of those has its own note already.
            searched = {attr: getattr(self, attr, 0)
                        for attr, _code in _SLICER_COUNTS}
            self._evaluate_user_surfaces(project, result)
            # v0.1.471 (D357) -- Sarma's faces optimised on the critical
            # surface, the search's or the user's: after both, so it is the
            # critical one of the run, and here for the reason Optimize is
            # (every caller of ``run``: the probabilistic search, the back
            # analysis, the scripts). It replaces that result in its place.
            self._optimize_critical_angles(project, result)
            # v0.1.261 (D263) — and a run that ends with nothing says why.
            # After the user's surfaces, because a valid one of those is a
            # valid surface of the run.
            if not any(r.is_valid for r in result.all_evaluations()):
                self._note(self._no_valid_surface_note(result, searched))
            # v0.1.121 — anything the run decided it had to say. Attached
            # after the optimisation so a note raised while optimising is
            # carried too.
            for line in getattr(self, "_pending_notes", ()):
                if line not in result.notes:
                    result.notes.append(line)
            if self.slice_store is not None:
                rehydrate_special(result)
            # v0.1.387 (D381) — last, after the user's surfaces and the
            # optimisation: the result keeps the materials it was solved
            # with, not the project's own objects.
            detach_materials(project, _results_of(result))
            return result

    # ------------------------------------------------------------------
    def _user_surface_filters(self, project=None) -> list:
        """The configured filters that can remove a hand-drawn surface.

        Named with their values because a note that says "some filter" sends
        the reader to the settings dialog to guess; ``evaluate_circle``
        answers None without a reason, so this is what can honestly be said
        without threading a reason channel through the hot loop.

        v0.1.367 (D346) — only when the search does not know the reason
        (``_evaluate_user_surfaces`` asks it first), and a Minimum Area the
        model does not declare is said to be the search's default: "Minimum
        Area 1" read as a setting of the model, and no dialog shows it.

        v0.1.446 (D403) — the Slope Limits are no longer named: when they
        remove a surface they always record why (``_best_of_masses``,
        ``outside_slope_limits``), so with no reason recorded they did not
        remove it. Named since v0.1.367, they made "Slope Limits [0, 60]"
        a suspect of a circle they contain. The fragment stays in the
        catalogue (``SN.F_SLOPE_LIMITS``), for the notes already written.
        """
        # v0.1.349 (D335) -- each filter a fragment with its code, the name
        # of the setting being a word of the sentence
        bits = []
        # v0.1.412 (D369) -- 0 or less filters nothing, so it is no reason;
        # and only null is the search's fallback: a declared 0 used to be
        # replaced by the analysis door, and this read it the same way
        if self.min_area and self.min_area > 0:
            declared = getattr(getattr(getattr(project, "settings", None),
                                       "search", None), "min_area", None)
            bits.append(SN.nested_search_note(
                SN.F_MIN_AREA_DEFAULT
                if project is not None and declared is None
                else SN.F_MIN_AREA, value=self.min_area))
        if self.min_depth is not None:
            bits.append(SN.nested_search_note(SN.F_MIN_DEPTH,
                                              value=self.min_depth))
        if self.min_elevation is not None:
            bits.append(SN.nested_search_note(SN.F_MIN_ELEVATION,
                                              value=self.min_elevation))
        return bits

    def _evaluate_user_surfaces(self, project: Project, result) -> None:
        """Analyse the slip surfaces the user defined by hand (v0.1.157, D58).

        Run AFTER the optimisation and never optimised, which is deliberate:
        the reference has Optimize Surfaces work on "every surface generated
        by the search", and a surface the user typed was not generated by the
        search. Walking it would replace the very thing the user asked to
        evaluate with a different surface.

        Going through :meth:`evaluate_circle` instead of evaluating here buys
        three behaviours, none of them obvious and all of them the
        reference's:

        * the circle comes out EXACTLY as it went in (v0.1.131), so the
          user's own model is not modified by its own analysis;
        * a circle that cuts the ground more than twice defines several
          disjoint masses, and the lowest of them is the answer (v0.1.84);
        * Slope Limits, Minimum Area, Minimum Depth and Minimum Elevation
          are applied inside ``_best_of_masses``, the shared path, so a
          hand-drawn circle is filtered exactly like a generated one. The
          reference has an error code of its own for a surface that
          daylights outside the Slope Limits (-113). The other three are
          OGR's decision (the owner's, D403): the reference's help says its
          surface filters do not apply to user-defined surfaces. When the
          search records no reason, the note of a hand-drawn surface names
          the filters that can have removed it (v0.1.446 corrects this
          paragraph, which called the three the reference's behaviour and
          left Minimum Elevation out).

        Focus objects deliberately do NOT apply. They are asked in the
        generation loops, and they exist to narrow a SEARCH; vetoing a
        surface the user drew on purpose is not the same act.
        """
        surfaces = list(getattr(project, "user_surfaces", None) or ())
        # v0.1.427 (D357) — and the polylines the user drew, the other half
        # of the same rule: each kind is analysed by the run of its own
        # Surface Type and skipped, with a note, by the other.
        polylines = list(getattr(project, "user_polylines", None) or ())
        if not surfaces and not polylines:
            return

        # Only one Surface Type per analysis, which the reference states
        # outright: circular and non-circular surfaces are not analysed
        # together. Saying so beats analysing them anyway and beats dropping
        # them in silence, which is the failure this whole defect was.
        stype = getattr(project.settings.search, "surface_type", None)
        if stype == SurfaceType.NON_CIRCULAR.value:
            if surfaces:
                self._note(_snote(SN.USER_CIRCULAR_SKIPPED, n=len(surfaces)))
            # Numbered from 1 in the order of the list, as the window's
            # manager lists them: two polylines with the same ends would
            # otherwise get the same sentence, and the notes are kept once
            # per sentence.
            sources = []
            for k, up in enumerate(polylines, 1):
                res = self._evaluate_user_polyline(project, result, up, k)
                if res is not None:
                    sources.append((res, up, k))
            crit = result.critical
            if crit is not None and result.is_user_surface(crit):
                hit = next(((u, k) for r, u, k in sources if r is crit), None)
                if hit is not None:
                    self._note(_snote(SN.USER_PL_REPORTED,
                                      **self._polyline_at(*hit)))
            return
        if polylines:
            self._note(_snote(SN.USER_PL_SKIPPED, n=len(polylines)))

        rejected = []
        for circle in surfaces:
            # v0.1.367 (D346) — the reason of THIS circle: the value left by
            # the search loop before it would otherwise be read as its own
            self._last_refusal = None
            res = as_published(self.evaluate_circle(project, circle),
                               self.critical_includes_inadmissible)
            if res is None:
                at = dict(x=circle.centre_x, y=circle.centre_y,
                          r=circle.radius)
                # v0.1.367 (D346) — the reason, when the search knows it,
                # before the filters that MIGHT have removed it: a circle in
                # the air was reported as filtered by a Minimum Area the
                # model never declared. Asked once per hand-drawn circle,
                # outside the search's own loop.
                why = self._last_refusal
                if why == REFUSED_MISSES_GROUND:
                    self._note(_snote(SN.USER_MISSES_GROUND, **at))
                    continue
                if why is not None:
                    from ogr_core.messages import as_nested
                    self._note(_snote(SN.USER_REFUSED, **at,
                                      reason=as_nested(SN.refusal(why))))
                    continue
                filters = self._user_surface_filters(project)
                self._note(
                    _snote(SN.USER_NO_RESULT_FILTERED, filters=filters, **at)
                    if filters else _snote(SN.USER_NO_RESULT, **at))
                continue
            result.user_evaluations.append(res)
            if not res.is_valid:
                self._note(_snote(
                    SN.USER_NO_FACTOR, x=circle.centre_x, y=circle.centre_y,
                    r=circle.radius,
                    reason=SN.reason_of(res, SN.NO_REASON_STOP)))
            elif not getattr(res, "admissible", True):
                rejected.append((circle, res))

        crit = result.critical
        # v0.1.444 (D402) -- a factor the post-analysis checks rejected, as a
        # polyline says since v0.1.427: the circle is in the population and
        # cannot be the critical surface, and the run said nothing of it
        # (3.0019 beside a critical 1.1355, on the demo slope with a 3x3x3
        # grid, under Bishop). Said once every circle is in, and NOT of the
        # circle the run reports: with no admissible surface ``critical``
        # falls back on the rejected ones, and «it cannot be the critical
        # surface» beside «the surface reported is the user's» would be two
        # notes of one run that contradict each other (review of 0.1.444).
        for circle, res in rejected:
            if res is crit:
                continue
            self._note(_snote(
                SN.USER_REJECTED if self.critical_includes_inadmissible
                else SN.USER_INADMISSIBLE, x=circle.centre_x,
                y=circle.centre_y, r=circle.radius, factor=res.fos,
                reason=SN.reason_of(res, SN.NO_REASON_STOP)))

        # Said only when it happened, and it is the point of the note: a
        # minimum that came from a surface the user typed reads exactly like
        # a find of the search unless it is said out loud.
        if crit is not None and result.is_user_surface(crit):
            sd = crit.surface
            self._note(_snote(
                SN.USER_REPORTED, x=getattr(sd, "centre_x", float("nan")),
                y=getattr(sd, "centre_y", float("nan")),
                r=getattr(sd, "radius", float("nan"))))

    @staticmethod
    def _polyline_at(up, k: int) -> dict:
        """What a note names a hand-drawn polyline by: its number ``k`` in
        the list, its number of vertices and its two ends.

        NaN for an end that is not a pair of numbers (a surface a script
        stored badly): the note still goes out, and the run is not stopped
        by the surface it is about to refuse.
        """
        (x0, y0), (x1, y1) = up.ends()
        return dict(k=k, nv=up.vertex_count(), x0=x0, y0=y0, x1=x1, y1=y1)

    def _evaluate_user_polyline(self, project: Project, result, up,
                                k: int = 1):
        """Analyse ONE polyline the user drew (v0.1.427, D357), or say why
        not; the result, or None.

        The counterpart of the circle loop above, and through the same door
        as ``analysis_runner.evaluate_surfaces`` (:meth:`evaluate_surface`),
        so a stored polyline and the same polyline given to
        ``surface_evaluate`` come out with the same factor of safety.

        On a fresh engine surface (``slip_surface_of``), so the user's own
        polyline comes out of the analysis as it went in, and with its ends
        put on the External Boundary first (``snap_polyline_ends``), the
        rule ``surface_evaluate`` applies, for the same reason.

        And only through the points the rule every door asks returns
        (``checked_points``, inside ``slip_surface_of``): a stored polyline
        is not re-checked when the file is read, and ``SlipSurface`` sorts
        its vertices by x when it is built, so one that steps back in x
        would otherwise be analysed as ANOTHER surface without a word.

        ``k`` is its number in ``project.user_polylines``, from 1, which the
        notes carry (:meth:`_polyline_at`).
        """
        from ogr_core.messages import as_nested

        from .surface import slip_surface_of, snap_polyline_ends

        at = self._polyline_at(up, k)
        refused = []
        try:
            surf = slip_surface_of(up, refused=refused)
        except ValueError:
            # ``NotASurface``: a step back in x, a vertical segment, fewer
            # than two points, a coordinate that is not finite (a hand-edited
            # file can hold any of these), or a point that is not a pair of
            # numbers (only a script can store one: a file holding it does
            # not load).
            self._note(_snote(SN.USER_PL_NOT_A_SURFACE, **at))
            return None
        # v0.1.465 (D357) -- Sarma's data per vertex: only Sarma reads them
        sarma = getattr(self.method, "METHOD_ID", None) == "sarma"
        if refused and sarma:
            self._note(_snote(SN.USER_PL_SARMA_REFUSED, **at,
                              count=len(refused)))
        try:
            moves = snap_polyline_ends(project, surf)
        except ValueError:
            self._note(_snote(SN.USER_PL_SNAP_REFUSED, **at))
            return None
        for m in moves:
            if m.worth_saying:
                self._note(_snote(SN.USER_PL_END_MOVED, **at, ox=m.old[0],
                                  oy=m.old[1], nx=m.new[0], ny=m.new[1],
                                  d=m.distance))
        # The reason of THIS polyline, as for the circles (D346).
        self._last_refusal = None
        res = as_published(self.evaluate_surface(project, surf),
                           self.critical_includes_inadmissible)
        if res is None:
            why = self._last_refusal
            if why is not None:
                self._note(_snote(SN.USER_PL_REFUSED, **at,
                                  reason=as_nested(SN.refusal(why))))
                return None
            filters = self._user_surface_filters(project)
            self._note(
                _snote(SN.USER_PL_NO_RESULT_FILTERED, filters=filters, **at)
                if filters else _snote(SN.USER_PL_NO_RESULT, **at))
            return None
        result.user_evaluations.append(res)
        fields = getattr(getattr(res, "slices", None), "wedge_fields",
                         None) or {}
        unused = len(fields.get("unused_vertex_data") or ())
        if unused:
            self._note(_snote(SN.USER_PL_SARMA_UNUSED, **at, count=unused))
        if not res.is_valid:
            self._note(_snote(SN.USER_PL_NO_FACTOR, **at,
                              reason=SN.reason_of(res, SN.NO_REASON_STOP)))
        elif not getattr(res, "admissible", True):
            # A factor the post-analysis checks (m-alpha, tension) rejected:
            # it is in the population and can never be the critical surface,
            # so a polyline worth 0.22 next to a published 1.38 would sit
            # there without a word, while ``surface_evaluate`` says it.
            self._note(_snote(
                SN.USER_PL_REJECTED if self.critical_includes_inadmissible
                else SN.USER_PL_INADMISSIBLE, **at, factor=res.fos,
                reason=SN.reason_of(res, SN.NO_REASON_STOP)))
        return res

    # ------------------------------------------------------------------
    def _optimisation_note(self, walked: int, sin_resultado: int,
                           sin_factor: int, inadmisible: int,
                           motivo) -> None:
        """Say what Optimize Surfaces threw away, and only if it did.

        Fires only when a walk came back unusable, for the reason the
        notes of v0.1.143 and v0.1.151 already give: a note that appears
        on every analysis is noise, and rule 7 asks for the opposite.

        The three counts are kept apart because they are three different
        answers. A walk with NO RESULT means the slicer refused its own
        starting surface, so the factor is missing; a walk whose result
        has NO FACTOR means the method has no answer for that surface,
        which is itself the answer; and an INADMISSIBLE one was ruled out
        on purpose by the thrust criterion. Folding them into "the
        optimisation failed" is what let D161 be written as a defect of
        the walk when the walk had not taken a single step.
        """
        perdidas = sin_resultado + sin_factor + inadmisible
        if not perdidas:
            return
        # v0.1.349 (D335) -- each loss a fragment with its code, and the
        # reason the start had no factor nested with the code D314 gave it
        partes = []
        if sin_resultado:
            partes.append(SN.nested_search_note(SN.O_NO_RESULT,
                                                n=sin_resultado))
        if sin_factor:
            partes.append(SN.nested_search_note(SN.O_NO_FACTOR, n=sin_factor,
                                                reason=motivo))
        if inadmisible:
            partes.append(SN.nested_search_note(SN.O_INADMISSIBLE,
                                                n=inadmisible))
        self._note(_snote(SN.OPTIMISATION_LOST, walked=walked, lost=perdidas,
                          parts=partes))

    @staticmethod
    def _count_no_trial(rep, seen):
        """``(walks, first note)`` with ``rep`` counted if its walk did not
        evaluate a single trial (v0.1.532, D472)."""
        from .optimize import NO_TRIAL_EVALUATED
        note = rep.notes.get(NO_TRIAL_EVALUATED)
        if note is None:
            return seen
        n, first = seen
        return n + 1, first if first is not None else note

    def _no_trial_note(self, walked: int, seen) -> None:
        """Say that some walks did not evaluate a single trial surface, and
        only if one did not.

        v0.1.532 (D472) -- such a walk returns its start, the search finds it
        no better than its own surface, and nothing was said: the reader
        took the surface for optimal when nothing had been compared with
        it. The first walk's note says which rules turned its trials away.
        """
        from ogr_core.messages import as_nested
        n, first = seen
        if n:
            self._note(_snote(SN.OPT_WALKS_NOT_EVALUATED, n=n, walked=walked,
                              first=as_nested(first)))

    def _optimize_result(self, project: Project, result) -> None:
        """Run Optimize Surfaces over what the search found.

        The reference documents the behaviour exactly, and two sentences of
        it decide everything here: "this option will perform the
        optimization on EVERY SURFACE generated by the search", and "the
        only result which will be displayed [...] is the (new) optimized
        Global Minimum surface. [...] All intermediate slip surfaces
        generated by the optimization are NOT stored. [...] the original
        surfaces which existed BEFORE the optimization will still be
        displayed."

        So: the search's own population is left untouched, every selected
        surface is walked, and only the BEST of the walks is added. Whether
        a surface is walked as it is generated or afterwards is not
        observable in the answer — only the minimum survives either way -
        so it is done afterwards, where the selection can be made once.

        CIRCLES ARE SKIPPED, and so is anything else the walk has no
        polyline to move in (``optimize.walk_start``). A circle has three
        degrees of freedom and no vertices to move, and the reference offers
        this option for Surface Type = Non-Circular only. Skipping rather
        than refusing matters because a non-circular search can still return
        a circular mass.

        v0.1.528 (D260) — a surface clipped onto a weak layer is walked
        through its base, and every step is clipped again. It used to be
        skipped with the circles, without a word, so the box did nothing
        when the critical surface ran along a joint. A clipped surface whose
        base is not a polyline is still skipped, and now said.
        """
        from .optimize import optimize_surface, walk_start

        opts = self.optimize
        # v0.1.126 — a search that reports SEVERAL minima optimises each
        # of them and keeps each. Folding them into the ordinary path
        # would keep only the best walk, which is exactly the information
        # a multimodal search exists to produce.
        if getattr(result, "minima", None):
            self._optimize_each_minimum(project, result)
            return
        targets = self._surfaces_to_optimize(result)
        unwalked = sum(1 for r in self._optimize_pool(result)
                       if isinstance(r.surface, WeakLayerSurface)
                       and walk_start(r.surface) is None)
        if unwalked:
            self._note(_snote(SN.OPT_WEAK_LAYER_NOT_WALKED, n=unwalked))
        if not targets:
            return

        # EVERY walk gets the SAME seed, and that is a decision worth the
        # three lines it takes to justify. The obvious alternative — draw a
        # sub-seed per surface from one generator - makes a walk's random
        # stream depend on how many surfaces happened to be selected before
        # it, so the walk that starts from the global minimum is a
        # different walk under "All" than under "Global Minimum". Measured
        # on a 120-surface Block Search: "All" then came back with 1.1229
        # against Global Minimum's 1.1129, WORSE for doing strictly more
        # work, and nothing said so. Sharing the seed makes the wider
        # choice contain the narrower one, so "All" can never lose to
        # "Global Minimum". The walks do not collapse onto each other:
        # each starts from a different surface with a different vertex
        # count and a different shuffle order.
        walk = replace(opts, seed=self.optimize_seed)
        best = None
        sin_resultado = sin_factor = inadmisible = 0
        motivo = None
        sin_intento = (0, None)           # v0.1.532 (D472)
        for i, start in enumerate(targets):
            # Reported BEFORE the guards below, so a walk that comes back
            # unusable still advances the bar. With "All" this loop is the
            # bulk of the run, and a bar that stalls on the failures reads
            # as a hung analysis.
            if self.progress_cb is not None and len(targets) > 1:
                self.progress_cb(i + 1, len(targets))
            # v0.1.366 (D362) — with ONE surface (Global Minimum, the
            # default) the bar stood still for the whole walk, minutes on a
            # large model: the walk reports its own evaluations then
            _surface, res, rep = optimize_surface(
                project, self, walk_start(start.surface), walk,
                progress_cb=self.progress_cb if len(targets) == 1 else None)
            sin_intento = self._count_no_trial(rep, sin_intento)
            if res is None or not res.is_valid:
                # v0.1.187 — these were ONE silent ``continue``, and the
                # silence is the defect: the menu action of the interface
                # says "the optimised surface has no factor of safety; the
                # original result is kept", and the same failure reached
                # through the SEARCH said nothing at all. The two causes
                # are counted apart because they mean opposite things —
                # see ``optimize_surface``. D161.
                if res is None:
                    sin_resultado += 1
                else:
                    sin_factor += 1
                    if motivo is None:
                        # v0.1.349 (D335) -- the same sentence as
                        # ``rep.notes["start_invalid"]``, with its code
                        motivo = SN.reason_of(res)
                continue
            if not getattr(res, "admissible", True):
                inadmisible += 1
                continue
            if best is None or self.score(res) < self.score(best):
                best = res

        self._optimisation_note(len(targets), sin_resultado, sin_factor,
                                inadmisible, motivo)
        self._no_trial_note(len(targets), sin_intento)
        if best is None:
            return
        # Only worth reporting when it beat what the search found: an
        # optimisation that ends where it started has produced no new
        # surface, and adding one would inflate the count for nothing.
        critical = result.critical
        if critical is not None and self.score(best) >= self.score(critical):
            return
        result.optimized = best
        result.evaluations.append(best)
        result.steered.append(best)          # v0.1.237 (D87)
        result.valid_count += 1
        # v0.1.426 (D377, owner's decision) — and an ATTEMPT: a surface the
        # run generated and analysed. Counted as valid and not as tried, it
        # put every search with Optimize one below ``attempts - total_count
        # == focus_rejected`` per surface it added (validation case 002 and
        # Tutorial 20: -1; bank problem 104: -4, the swarm's minima).
        result.attempts += 1

    def _optimize_each_minimum(self, project: Project, result) -> None:
        """Walk every reported minimum, and keep every walk.

        The ordinary path keeps the single best walk because there is a
        single answer to improve. Here each minimum is a different
        mechanism, so a walk that lowers one of them says nothing about
        the others and may not replace them.

        A minimum found by the swarm is a CIRCLE, and the ordinary path
        skips circles on the grounds that they have no vertices to move.
        That is right for a circular search, whose whole answer is a
        circle; it is wrong here, because the reference's own division of
        labour is that the swarm finds circles and the optimisation
        reshapes them. So a circle is discretised onto its own arc first
        — onto ``densify_to`` points, which are ON the circle rather than
        the chord polygon a coarser sampling would give.
        """
        from .optimize import optimize_surface

        opts = replace(self.optimize, seed=self.optimize_seed)
        kept = []
        improved = None
        sin_resultado = sin_factor = inadmisible = 0
        motivo = None
        sin_intento = (0, None)           # v0.1.532 (D472)
        for i, r in enumerate(result.minima):
            if self.progress_cb is not None and len(result.minima) > 1:
                self.progress_cb(i + 1, len(result.minima))
            start = self._as_optimisable(r.surface, opts.densify_to)
            keep = r
            if start is not None:
                _s, res, rep = optimize_surface(
                    project, self, start, opts,
                    progress_cb=(self.progress_cb
                                 if len(result.minima) == 1 else None))
                sin_intento = self._count_no_trial(rep, sin_intento)
                # v0.1.187 — counted here too. The multimodal path had the
                # same silence as the ordinary one, and a search that
                # reports several minima is exactly where losing one
                # quietly matters most. D161.
                if res is None:
                    sin_resultado += 1
                elif not res.is_valid:
                    sin_factor += 1
                    if motivo is None:
                        # v0.1.349 (D335) -- the same sentence as
                        # ``rep.notes["start_invalid"]``, with its code
                        motivo = SN.reason_of(res)
                elif not getattr(res, "admissible", True):
                    inadmisible += 1
                if (res is not None and res.is_valid
                        and getattr(res, "admissible", True)
                        and self.score(res) < self.score(r)):
                    result.evaluations.append(res)
                    result.steered.append(res)          # v0.1.237 (D87)
                    result.valid_count += 1
                    result.attempts += 1      # v0.1.426 (D377): as above
                    keep = res
                    if improved is None or self.score(res) < self.score(improved):
                        improved = res
            kept.append(keep)
        self._optimisation_note(len(result.minima), sin_resultado,
                                sin_factor, inadmisible, motivo)
        self._no_trial_note(len(result.minima), sin_intento)
        result.minima = sorted(kept, key=self.score)
        # ``optimized`` means "the answer came from the walk, not the
        # search", so it is only set when the walk actually produced the
        # global minimum.
        if improved is not None and result.minima \
                and result.minima[0] is improved:
            result.optimized = improved

    @staticmethod
    def _as_optimisable(surface, n_points: int):
        """A surface the random walk can move, or None.

        A polyline is already one. A circle becomes ``n_points`` samples
        of its own arc between the endpoints it was resolved onto —
        points ON the circle, so the starting surface is the circle to
        within the sampling and not a coarser polygon inscribed in it.

        v0.1.528 (D260) — a surface clipped onto a weak layer is taken by
        its base, by the same two rules: the walk moves the base and every
        step is clipped again. It used to come back None, so that minimum
        was kept unwalked and nothing said so.
        """
        if isinstance(surface, WeakLayerSurface):
            surface = surface.base
        if getattr(surface, "polyline", None) is not None:
            return surface
        if not isinstance(surface, SlipCircle):
            return None
        x0 = getattr(surface, "x_left", None)
        x1 = getattr(surface, "x_right", None)
        if x0 is None or x1 is None or not (x1 > x0):
            return None
        from ogr_core.geometry import Polyline, Vertex
        from .surface import SlipSurface

        n = max(3, int(n_points))
        cx, cy, r = surface.centre_x, surface.centre_y, surface.radius
        pts = []
        for i in range(n + 1):
            x = x0 + (x1 - x0) * i / n
            d = r * r - (x - cx) ** 2
            if d < 0.0:
                return None
            pts.append(Vertex(x, cy - math.sqrt(d)))
        return SlipSurface(polyline=Polyline(vertices=pts, closed=False))

    def _surfaces_to_optimize(self, result) -> list:
        """The *Surfaces to Optimize* group, as a list of results.

        Global Minimum, All, or Factor of Safety Less Than — the three
        exclusive choices of the reference's settings dialog. Anything
        inadmissible or with nothing the walk can move
        (``optimize.walk_start``) is dropped here rather than inside the
        walk, so the cost of the choice is visible in one place.
        """
        from .optimize import walk_start

        return [r for r in self._optimize_pool(result)
                if walk_start(r.surface) is not None]

    def _optimize_pool(self, result) -> list:
        """The admissible results the *Surfaces to Optimize* choice selects,
        before asking whether the walk can move them (v0.1.528, D260: split
        out so the search can say which clipped surfaces it left out)."""
        opts = self.optimize
        target = getattr(opts, "target", "global_minimum")
        if target == "all":
            pool = [r for r in result.evaluations if r.is_valid]
        elif target == "fos_less_than":
            pool = [r for r in result.evaluations
                    if r.is_valid and r.fos < opts.fos_threshold]
        else:
            crit = result.critical
            pool = [crit] if crit is not None else []
        return [r for r in pool
                if getattr(r, "admissible", True)
                and getattr(r, "surface", None) is not None]

    @abstractmethod
    def _run(self, project: Project) -> SearchResult: ...


# ======================================================================
# Parallel grid evaluation (v0.1.97)
#
# The circles of a Grid Search are INDEPENDENT: each one is sliced and
# solved from the project alone, nothing is carried between them, and
# ``regions_frozen`` already guarantees by contract that the project does
# not change while it is analysed. So splitting them across processes
# cannot change a result — and the test that guards this demands
# BIT-IDENTICAL output, not agreement to a tolerance.
#
# Processes, not threads: every inner loop here is pure Python, so the GIL
# would serialise them straight back.
#
# Only Grid Search is parallel so far. The random searches (Simulated
# Annealing, Path, Block) would need their seed derived per batch to keep
# the reproducibility promise of v0.1.74, and Auto Refine feeds each
# iteration from the previous one. Saying so is cheaper than letting a
# user wonder why one search got faster and another did not.

#: Below this many circles the process pool costs more than it saves. On
#: Windows every worker re-imports the package, which is most of the
#: half-second startup, so the floor is deliberately generous. Since v0.1.386 a
#: Grid Search with a focus also applies it to the circles that pass the
#: focus (``GridSearch._too_few_reach_the_solver``).
_PARALLEL_MIN_CIRCLES = 400

#: v0.1.399 (D384) — how often, in seconds, the wait for a pool's batches
#: stops for a ``checkpoint`` (``_run_batches``): a Cancel is read within
#: this, not when the next batch finishes. Five wake-ups a second cost
#: nothing next to batches of seconds.
_STOP_POLL_S = 0.2

#: v0.1.386 — the largest grid whose surviving circles are counted before
#: that decision. Counting walks the grid in series, and so does the run it
#: keeps in-process, so both walks have to stay cheap next to the half a
#: second a pool takes to start (0.55 s measured in this version's bench,
#: more on a loaded machine). A walk costs 2–3 µs a circle for each point,
#: line or tangent it is tested against, and 0.4–0.7 µs a centre for every
#: point of the slope surface, which the radius bracket measures distances
#: to (122 µs a centre on a profile of 204 points, 723 µs on one of 1004);
#: within the three limits, under a tenth of a second. A larger grid keeps
#: the nominal rule, because walking it is itself the work the pool shares
#: out: measured, a focused grid of 316 000 circles took 4.5–5.1 s counted
#: and run in series, against 2.2 s in a pool. The profile limit also keeps
#: out the dense ground lines that make every surface dearer: with 100
#: points, 1000 centres and plain Bishop, the review measured +13 to +30 %
#: in series at 185–390 circles, where a profile of 7 points ran faster
#: than the pool. Every focused bank grid V8 keeps in-process is inside:
#: 13 671 to 14 973 circles, one focus object, 441 to 496 centres, External
#: boundaries of 6 or 7 vertices.
_COUNT_MAX_CENTRES = 1000
_COUNT_MAX_FOCUS_TESTS = 20000     # circles x active focus objects
_COUNT_MAX_PROFILE_WORK = 20000    # centres x vertices of the External

#: More workers than this and the per-process import cost and the parent's
#: deserialisation start to dominate. Measured, not guessed: see the
#: changelog for v0.1.97.
_MAX_WORKERS = 8


#: v0.1.540 (D137) — the searches that share their surfaces out across
#: processes: only the Grid Search, the one caller of :func:`_worker_count`.
#: Its circles are independent, so a pool returns the serial answer to the
#: last bit. The other seven run in one process. Path, Block, Simulated
#: Annealing, Particle Swarm and Slope draw their surfaces in sequence from
#: one seeded generator, and which surface is accepted depends on the ones
#: before; Auto Refine refines from its previous pass. Sharing either out
#: without moving a number has not been shown, so the setting says it is
#: the Grid Search's (the owner's decision, 2026-12-04) instead of promising
#: what they do not do. A search added here has to call
#: :func:`_worker_count`, and ``tests/test_parallel_share_v1540.py`` reads
#: the source to hold the two together.
PARALLEL_SEARCH_METHODS = frozenset({"grid"})


def workers_for_share(percent, search_method: str = "grid",
                      cpu_count: int | None = None) -> int:
    """How many processes ``parallel_cpu_percent`` buys for ``search_method``
    on a machine with ``cpu_count`` logical processors (this one if None).

    The one place the rule lives: :func:`_worker_count` applies it, and the
    Project Settings dialog asks it for its «On this computer» label rather
    than keeping a copy (it carried the formula and the 8 until v0.1.540).
    The share rounds DOWN to a whole process, never below one and never above
    :data:`_MAX_WORKERS`; a share that is not a number reads as the 50 %
    default. A search that does not share its surfaces out gets 1, whatever
    the share.
    """
    import os

    if getattr(search_method, "value", search_method) not in PARALLEL_SEARCH_METHODS:
        return 1
    try:
        pct = int(percent)
    except (TypeError, ValueError):
        pct = 50
    pct = max(1, min(100, pct))
    total = cpu_count if cpu_count is not None else (os.cpu_count() or 1)
    return max(1, min(_MAX_WORKERS, int(total * pct / 100)))


def _worker_count(project, n_circles: int) -> int:
    """How many processes this Grid Search should use. 1 means "stay
    sequential".

    Two controls, both on the Project Settings page:

    * ``parallel_search`` — off means off, on every model and every size.
      A user who wants the machine left alone must be able to say so once
      and have it stick.
    * ``parallel_cpu_percent`` — the share of the logical processors a
      Grid Search may occupy. It rounds DOWN to a whole process and never
      below one, so 1 % is "as little as possible", not "none": switching
      the feature off is the checkbox's job, and a percentage that silently
      meant off would be a second way to say the same thing. The rule is
      :func:`workers_for_share`'s.

    v0.1.540 (D137) — only the Grid Search calls this, and the other seven
    searches run in one process (:data:`PARALLEL_SEARCH_METHODS`).

    Independently of both, a small search stays in-process: below
    ``_PARALLEL_MIN_CIRCLES`` the pool costs more than it saves, and that
    is what keeps a 25-circle test from starting eight interpreters.

    v0.1.386 — not the whole decision for a Grid Search: with a focus it
    also asks how many circles pass it (``GridSearch._run``), and may stay
    in-process when this says more than one.
    """
    adv = getattr(getattr(project, "settings", None), "advanced", None)
    if not getattr(adv, "parallel_search", True):
        return 1
    if n_circles < _PARALLEL_MIN_CIRCLES:
        return 1
    return workers_for_share(getattr(adv, "parallel_cpu_percent", 50), "grid")


def _focus_is_cheap(focus_objects) -> bool:
    """Whether a grid has a focus, and its test costs a few distances a
    circle: some enabled, well-formed point, line or tangent, and no
    enabled, well-formed window.

    v0.1.386. A WINDOW samples the circumference: ``FocusObject.accepts_circle``
    tries 72 points of the circle against the quadrilateral, and all 72 for
    every circle it rejects. Measured on the grid of bank 078 case 3b: 67 µs
    a circle, against 3 µs for a point, a line or a tangent. A disabled or
    malformed object accepts at once, as it filters nothing, and costs
    nothing. An object that is not a ``FocusObject`` has a test of unknown
    cost, and keeps the nominal rule as before.
    """
    from ogr_core.geometry.focus import FocusKind, FocusObject
    active = False
    for fo in focus_objects or ():
        if not isinstance(fo, FocusObject):
            return False
        if not (fo.enabled and fo.valid):
            continue
        if fo.kind is FocusKind.WINDOW:
            return False
        active = True
    return active


def _grid_batch(payload):
    """Worker entry point. Must stay importable at module level.

    Returns the partial :class:`SearchResult` for one contiguous run of
    grid centres.
    """
    search, project, centres, done_before, total = payload
    # v0.1.261 (D255) — what the batch learns that lives on the SEARCH and
    # not on its result: the refusal counters and the pending notes. Sent
    # back as the DIFFERENCE over the batch, so a search that arrived with
    # counts from an earlier run cannot have them added twice.
    before = run_counters(search)
    notes_before = list(getattr(search, "_pending_notes", None) or ())
    from . import processes
    with project.regions_frozen():
        if processes._stop is None:
            part = search._run_centres(project, centres, done_before, total)
        else:
            # v0.1.399 (D384) — in a pool's worker the batch stops at the
            # next grid centre once the pool's event is set, instead of
            # running to its end for a run that was cancelled
            from ogr_core.progress import watching
            with watching(processes.stop_check):
                part = search._run_centres(project, centres, done_before,
                                           total)
    after = run_counters(search)
    part._worker_counters = {name: after[name] - before[name]
                             for name in after}
    part._worker_notes = [
        line for line in (getattr(search, "_pending_notes", None) or ())
        if line not in notes_before]
    # v0.1.409 (D383, V2) — a batch spilled in this worker's memory goes
    # back as records and the table of materials they name
    # (``SliceStore.adopt_part`` in the parent)
    store = getattr(search, "slice_store", None)
    if store is not None:
        part._worker_table = store.table
    return part


def _run_batches(pool, payloads, n, cb, hold, drop, store=None):
    """Submit the batches to ``pool`` and return their parts in submission
    order, calling ``cb(done, n)`` as each finishes. An error raised by
    ``cb`` is kept in ``hold["cb_error"]`` and the batches are still
    collected; ``drop()`` closes the pool when the run is stopped.

    v0.1.409 (D383, V2) — with the search's ``store``, each part's records
    are written to it as the part arrives, so the run never holds more than
    the batches that have not yet been written.

    v0.1.396 (V17) — the loop ``_parallel_grid_run`` always ran, moved here
    unchanged so that a pool of its own and a borrowed one go through the
    same lines, the Cancel's above all.

    v0.1.399 (D384) — the wait is cut every ``_STOP_POLL_S`` for a
    ``checkpoint``. ``as_completed`` waited with no limit, so the window's
    Cancel was read only after the next batch had finished, and a batch is
    1/32 of a method's grid. The batches finished in one wait are taken in
    submission order; what reaches ``parts`` does not depend on it."""
    from concurrent.futures import FIRST_COMPLETED, wait
    from ogr_core.progress import checkpoint
    futures = [pool.submit(_grid_batch, p) for p in payloads]
    where = {f: k for k, f in enumerate(futures)}
    # Reassembled by SUBMISSION order, whatever order they finish in: that
    # is what keeps ``evaluations`` byte-identical to the sequential list.
    parts = [None] * len(futures)
    done = 0
    pending = set(futures)
    try:
        while pending:
            finished, pending = wait(pending, timeout=_STOP_POLL_S,
                                     return_when=FIRST_COMPLETED)
            for fut in sorted(finished, key=where.__getitem__):
                k = where[fut]
                parts[k] = fut.result()
                if store is not None:
                    store.adopt_part(parts[k])
                done += len(payloads[k][2])
                if cb is not None and hold["cb_error"] is None:
                    try:
                        cb(done, n)
                    except Exception as exc:  # noqa: BLE001 - re-raised by the caller
                        hold["cb_error"] = exc
            checkpoint()
    except BaseException:
        # v0.1.366 (D362) — the caller stopped the run (the window's Cancel
        # raises from its callback; a Ctrl+C is the same). Leaving the
        # pool's own exit to it would WAIT for every batch still queued,
        # i.e. finish the grid the user cancelled: the queued ones are
        # dropped, and only the batches already running — one per worker, a
        # small slice of the grid each — are waited for.
        #
        # v0.1.372 (D368) — dropped HERE, one future at a time.
        # ``shutdown(wait=False, cancel_futures=True)`` only left a flag for
        # the pool's manager thread, and the ``with`` exit that follows
        # calls ``shutdown(wait=True)``, which sets that flag back to False
        # and, the thread already forgotten, waits for nothing (CPython's
        # ``ProcessPoolExecutor.shutdown``). When the exit won the race, the
        # workers ran the rest of the grid in the background: measured,
        # three times out of three with the machine loaded. ``cancel()``
        # refuses only the batches already handed to a worker, and those
        # are the ones waited for.
        #
        # v0.1.399 (D384) — and they end at their next grid centre: ``drop``
        # sets the pool's event (``processes.stoppable_pool``) before it
        # waits.
        for f in futures:
            f.cancel()
        drop()
        raise
    return parts


def _run_borrowed(scope, workers, payloads, n, cb, hold, store=None):
    """:func:`_run_batches` on the pool ``scope`` lends (v0.1.396, V17).

    A borrowed pool can be broken by what happened before this search — a
    worker that died while it waited — where a pool of its own, the only
    kind there was, would not be: that pool is discarded and a new one
    tried once, so the run does not fall back to series, and say so, where
    it used to split. Broken again, it is this search's failure and falls
    back as before. Any other failure, and a stop, discard it too: the next
    search starts afresh."""
    from concurrent.futures.process import BrokenProcessPool
    for attempt in (1, 2):
        pool = scope.borrow(workers)
        try:
            return _run_batches(pool, payloads, n, cb, hold, scope.discard,
                                store)
        except BrokenProcessPool:
            scope.discard()
            if attempt == 2 or hold["cb_error"] is not None:
                raise


def _parallel_grid_run(search, project, centres, workers):
    """Evaluate ``centres`` across processes, or return None to fall back.

    Returning None rather than raising is deliberate: a machine that
    cannot start a process pool — a frozen build, a sandbox, a platform
    without fork or spawn — must still compute the right answer, just
    slower. A failure to parallelise is not a failure to analyse.

    v0.1.262 (D247) — but it is said: the search records a note with the
    reason. Too few centres for the workers is not a failure and says
    nothing.

    v0.1.396 (V17 of the compute audit) — inside a ``processes.pool_scope``
    the batches go to the scope's pool (:func:`_run_borrowed`) instead of
    one made and closed here; outside one, which is every search a script,
    a test or the API runs on its own, nothing changed. The batches, their
    order and their merge are the same either way.
    """
    n = len(centres)
    if n < workers:
        return None
    # MANY MORE BATCHES THAN WORKERS, and that is the whole trick.
    #
    # One batch per worker looks natural and measured badly: the cost of a
    # grid centre varies by more than an order of magnitude — centres over
    # the slope generate circles that slice and solve, centres far from it
    # are rejected by the bounding-box test almost for free — and the
    # visiting order is column by column, so contiguous batches hand one
    # worker several expensive columns and another several cheap ones.
    # Measured on the Ej_2 grid with Lowe-Karafiath: one batch per worker
    # gave x1.85 on 7 workers, which is most of the gain thrown away
    # waiting for the slowest batch.
    #
    # Splitting finer lets the pool schedule dynamically. The results are
    # put back in the order the batches were submitted (by ``map`` until
    # v0.1.261, by index since, so that progress can be reported as each
    # one finishes), so the merged ``evaluations`` list stays
    # byte-identical to the sequential one — the ordering guarantee does
    # not depend on which worker got what, only on the batches being
    # contiguous and reassembled in order.
    n_batches = min(n, workers * 8)
    size, extra = divmod(n, n_batches)
    batches, start = [], 0
    for i in range(n_batches):
        stop = start + size + (1 if i < extra else 0)
        batches.append((start, stop))
        start = stop

    # ``progress_cb`` is very often a bound Qt signal or a closure, and
    # neither survives pickling. The callback belongs to the parent
    # anyway, so it is stripped for the trip and restored afterwards.
    cb = search.progress_cb
    search.progress_cb = None
    # v0.1.261 (D255) — the bar moves as batches finish, in centres like
    # the sequential run, instead of jumping from nothing to the end. An
    # error raised by the CALLER's callback is kept apart from a failure of
    # the pool: the latter falls back to the sequential run, the former is
    # the caller's and goes back to it, as it would in series.
    hold = {"cb_error": None}
    # v0.1.396 (V17) — a calculation that runs several searches lends its
    # pool (``processes.pool_scope``); with none, this search makes its own
    from .processes import current_pool_scope
    scope = current_pool_scope()
    # v0.1.262 (D247) — the project travels as a shippable copy: the
    # window's carries listeners that do not pickle (the canvas's lambda,
    # the window's own method), so *Compute* could never split a grid and
    # ran it in one process, in silence. Made once, not per batch; its warm
    # region cache goes with it.
    from ogr_core.project.copies import shippable_copy
    shipped = shippable_copy(project)
    try:
        payloads = [(search, shipped, centres[a:b], a, n)
                    for a, b in batches if b > a]
        if scope is None:
            # v0.1.329 (D326) — without a console on Windows, children
            # that start windowless instead of each opening a terminal
            # (``stoppable_pool`` sees to it). v0.1.399 (D384) — and that
            # stop between grid centres once the run is dropped.
            from .processes import stoppable_pool
            pool, stop = stoppable_pool(workers)

            def drop():
                stop.set()
                pool.shutdown(wait=True, cancel_futures=True)
            with pool:
                parts = _run_batches(pool, payloads, n, cb, hold, drop,
                                     search.slice_store)
        else:
            parts = _run_borrowed(scope, workers, payloads, n, cb, hold,
                                  search.slice_store)
    except Exception as exc:  # noqa: BLE001 - see the docstring
        if hold["cb_error"] is None:
            if scope is not None:
                # what a failed search leaves is not lent to the next one:
                # it starts a pool of its own, as it always did
                scope.discard()
            # v0.1.262 (D247) — falling back is right; doing it in silence
            # was not: the window ran every grid in one process for as long
            # as it existed and nothing said so.
            search._note(_snote(SN.PARALLEL_FALLBACK, workers=workers,
                                error_type=type(exc).__name__,
                                error=str(exc)[:200]))
            return None
    finally:
        search.progress_cb = cb
    if hold["cb_error"] is not None:
        raise hold["cb_error"]

    merged = SearchResult(method_id=search.method.METHOD_ID,
                          objective=search.objective)
    for part in parts:
        merged.evaluations.extend(part.evaluations)
        merged.valid_count += part.valid_count
        merged.invalid_count += part.invalid_count
        merged.attempts += part.attempts
        # v0.1.187 — summed like the other three. A counter that the
        # sequential path fills and the parallel one silently drops is the
        # shape of the 1697 circles that went missing in v0.1.83, and the
        # parallel path is the DEFAULT for a grid big enough to care.
        merged.focus_rejected += part.focus_rejected
        # v0.1.261 (D255) — and the counters and notes that live on the
        # search. Until now they stayed in the workers' copies, and
        # ``BaseSearch.run`` read them on the parent, which had evaluated
        # nothing: on the 109 of the verification bank a 10 x 10 grid gave
        # 99 notes in series and 0 in parallel. Notes are joined in batch
        # order keeping the first appearance, which is the order of the
        # sequential run.
        add_run_counters(search, getattr(part, "_worker_counters", None))
        for line in getattr(part, "_worker_notes", None) or ():
            search._note(line)
    return merged


# ======================================================================
#: v0.1.558 (D479) -- with one Focus Tangent the Grid Search generates, at
#: each centre, the ONE circle tangent to it, instead of sweeping the radius
#: bracket and keeping the radii within the focus tolerance of the line. The
#: reference (help, Focus Tangent): "For each grid slip center, only ONE
#: circle, tangent to the line, can be generated. The Radius Increment is
#: therefore NOT APPLICABLE when using the Focus Tangent option", and the line
#: is extended to an infinite one; with a Focus Object "the Slope Limits are
#: NOT used to generate the circle radii, but are still used as a filter"
#: (Focus Search), which ``_best_of_masses`` already is. On bank problem 077,
#: whose original declares a Focus Tangent on the floor of the model, the
#: filter kept circles whose lowest point lay anywhere within the tolerance (3
#: ft) of the floor: the deep tangent circles through the dam competed with
#: shallow toe circles that merely came close, and the search returned a toe
#: circle (1257.1; 300) R 170.14, 2.86 ft above the floor, at -31 %. Off, for
#: the A/B: the v0.1.557 behaviour. Read when the search is BUILT
#: (``GridSearch.tangent_generates``), so a pool's workers, which import this
#: module afresh, generate what the parent asked for.
GRID_TANGENT_GENERATES = True

#: v0.1.575 (D551) -- with one Focus Point the Grid Search generates, at each
#: centre, the ONE circle that passes through the point (its radius is the
#: distance from the centre to the point), instead of sweeping the radius
#: bracket and keeping the radii within the focus tolerance of the point. The
#: reference documents it so (help, Focus Point): one circle through the point
#: per grid centre, and the Radius Increment does not apply; the Slope Limits
#: stay a filter, as with the Focus Tangent. On bank problem 037, whose
#: original declares a Focus Point at (5, 5) with tolerance 0.5, the bracket of
#: the grid node nearest the reference's centre collapsed to one radius 2.15
#: from the one through the point, and the filter left the search at +12.5 %;
#: the circle through the point from that node gives 0.7593 against the
#: reference's 0.7641. Off, for the A/B: the v0.1.574 behaviour. Read when the
#: search is BUILT (``GridSearch.point_generates``), as the tangent's switch.
GRID_POINT_GENERATES = True


def _single_focus_point(focus_objects):
    """The point of the one enabled, well-formed Focus Point, or None (none,
    or more than one focus object of any kind: with two, the one circle through
    the point need not satisfy the other, so the filter stays; v0.1.575,
    D551, the rule of :func:`_single_focus_tangent`)."""
    from ogr_core.geometry.focus import FocusKind, FocusObject
    if any(not isinstance(fo, FocusObject) for fo in (focus_objects or ())):
        return None
    active = [fo for fo in (focus_objects or ()) if fo.enabled and fo.valid]
    if len(active) != 1 or active[0].kind != FocusKind.POINT:
        return None
    px, py = active[0].points[0]
    return (float(px), float(py))


def _single_focus_tangent(focus_objects):
    """The line of the one enabled, well-formed Focus Tangent, as two points,
    or None (none, or more than one focus object of any kind is no tangent
    to build on: the reference allows ONE focus object per circular search,
    and with two no generated circle satisfies both, so the filter stays).

    v0.1.558 (D479) -- out of :meth:`SlopeSearch._focus_tangent_line`
    (v0.1.555, D483) for the Grid Search, which builds on the same line.
    """
    from ogr_core.geometry.focus import FocusKind, FocusObject
    # An object that is not a ``FocusObject`` answers its own test, of
    # unknown shape: it keeps the filter, as in ``_focus_is_cheap``.
    if any(not isinstance(fo, FocusObject) for fo in (focus_objects or ())):
        return None
    active = [fo for fo in (focus_objects or ()) if fo.enabled and fo.valid]
    lines = [fo for fo in active if fo.kind == FocusKind.TANGENT]
    if len(lines) != 1 or len(active) != 1:
        return None
    (ax, ay), (bx, by) = lines[0].points[0], lines[0].points[1]
    if math.hypot(bx - ax, by - ay) <= 0.0:
        return None
    return ((float(ax), float(ay)), (float(bx), float(by)))


def _distance_to_line(x, y, line) -> float:
    """Distance from ``(x, y)`` to the INFINITE line through ``line``'s two
    points: the reference extends the drawn tangent segment (v0.1.555)."""
    (ax, ay), (bx, by) = line
    dx, dy = bx - ax, by - ay
    return abs((x - ax) * dy - (y - ay) * dx) / math.hypot(dx, dy)


class GridSearch(BaseSearch):
    """Grid Search (circular) — the reference's method.

    v0.1.17 — reimplemented to follow the documented algorithm:

    1. A rectangular grid of slip-circle CENTRES is defined (Auto Grid
       or Add Grid). With ``grid_nx`` × ``grid_ny`` intervals there are
       (grid_nx+1)·(grid_ny+1) centres.
    2. For each centre, the **Slope Limits** determine the relevant
       "slope surface" (the segments of the External between the
       limits). Suitable MINIMUM and MAXIMUM radii are computed from the
       distances between the centre and that slope surface, so every
       generated circle actually intersects the slope.
    3. The **Radius Increment** is the NUMBER OF INTERVALS between the
       minimum and maximum radius; the number of circles per centre is
       therefore (Radius Increment + 1).

    The previous implementation used ``radius_increment`` as a metric
    step size and swept from a fixed minimum to the bbox diagonal,
    generating large numbers of useless circles and missing the
    per-centre radius bracketing. This version matches the reference.
    """

    #: v0.1.237 (D87) — the circles come from the grid, the radii and the
    #: geometry: the same, to the last digit, whatever the materials.
    SAME_SURFACES_EVERY_SAMPLE = True

    def __init__(
        self,
        method: LEMMethod,
        grid_x: tuple[float, float] | None = None,
        grid_y: tuple[float, float] | None = None,
        grid_nx: int = 10,
        grid_ny: int = 10,
        radius_increment: float = 10.0,
        # v0.1.88 — was 2.0. The reference has no minimum-radius control at
        # all, so any non-zero default made the out-of-the-box sampling
        # differ from it at every centre whose nearest ground point is
        # closer than that. Kept as an option because excluding tiny
        # circles is a legitimate thing to want; zero by default because
        # reproducing the reference is what the default is for.
        min_radius: float = 0.0,
        num_slices: int = 30,
        min_area: float = 0.5,
        progress_cb: Optional[Callable[[int, int], None]] = None,
        **legacy_kwargs,
    ) -> None:
        # v0.1.129 — ``focus_objects`` used to be this search's OWN named
        # argument, and it was the only search that ever received one. It
        # now travels through ``_base_kwargs`` like every other project
        # setting, so a caller passing it positionally still works and
        # every other search gets it too. Defect D33.
        super().__init__(
            method, num_slices, min_area, progress_cb,
            **_base_kwargs(legacy_kwargs),
        )
        self.grid_x = grid_x
        self.grid_y = grid_y
        # The grid actually swept, filled in by ``_centres``. None until
        # the search has run, because with grid_x = None it is not known
        # before then.
        self.grid_x_used = None
        self.grid_y_used = None
        self.grid_nx = max(2, grid_nx)
        self.grid_ny = max(2, grid_ny)
        # v0.1.558 (D479) -- see ``GRID_TANGENT_GENERATES``
        self.tangent_generates = GRID_TANGENT_GENERATES
        # v0.1.575 (D551) -- see ``GRID_POINT_GENERATES``
        self.point_generates = GRID_POINT_GENERATES
        # radius_increment is the NUMBER OF INTERVALS (the reference's convention).
        # Accept floats for back-compat but use as an integer count.
        self.radius_increment = max(1, int(round(radius_increment)))
        self.min_radius = min_radius

    def nominal_circles(self) -> int:
        """(grid_nx+1)·(grid_ny+1)·(radius_increment+1): the circles the
        grid generates before any focus rejects one (v0.1.408, D383, the
        measure of :data:`slice_store.SPILL_MIN_CIRCLES`). One per centre
        with a Focus Tangent (v0.1.558, D479)."""
        return ((self.grid_nx + 1) * (self.grid_ny + 1)
                * self._circles_per_centre())

    def _tangent_line(self):
        """The Focus Tangent this grid builds its circles on, or None
        (v0.1.558, D479; see ``GRID_TANGENT_GENERATES``)."""
        if not getattr(self, "tangent_generates", GRID_TANGENT_GENERATES):
            return None
        return _single_focus_tangent(self.focus_objects)

    def _focus_point(self):
        """The Focus Point this grid builds its circles through, or None
        (v0.1.575, D551; see ``GRID_POINT_GENERATES``)."""
        if not getattr(self, "point_generates", GRID_POINT_GENERATES):
            return None
        return _single_focus_point(self.focus_objects)

    def _radius_generator(self):
        """The radius of the ONE circle the focus builds at a centre, as a
        function of the centre, or None when the grid sweeps its bracket:
        tangent to the Focus Tangent (v0.1.558, D479) or through the Focus
        Point (v0.1.575, D551)."""
        line = self._tangent_line()
        if line is not None:
            return lambda xc, yc: _distance_to_line(xc, yc, line)
        point = self._focus_point()
        if point is not None:
            px, py = point
            return lambda xc, yc: math.hypot(xc - px, yc - py)
        return None

    def _circles_per_centre(self) -> int:
        """``radius_increment + 1``, or ONE with a Focus Tangent or a Focus
        Point, where the Radius Increment does not apply (v0.1.558, D479;
        v0.1.575, D551)."""
        return 1 if self._radius_generator() is not None else (
            self.radius_increment + 1)

    def nominal_surfaces(self) -> int:
        return self.nominal_circles()

    # ------------------------------------------------------------------
    def _auto_grid(self, project: Project) -> tuple[tuple[float, float], tuple[float, float]]:
        xmin, ymin, xmax, ymax = project.bounding_box()
        dx = xmax - xmin
        dy = ymax - ymin
        gx = (xmin + 0.2 * dx, xmax - 0.2 * dx)
        gy = (ymax, ymax + 0.8 * dy)  # above the ground
        return gx, gy

    # ------------------------------------------------------------------
    def _slope_surface(self, project):
        """The ground profile between the Slope Limits, **ends included**.

        v0.1.88 — the clip now INTERPOLATES the two limit abscissae instead
        of filtering vertices by x. It has to: the radius bracket below is
        measured to the two limit POINTS, and a limit falling between two
        vertices used to yield no point at all — the segment it cut was
        dropped whole, the surface ended at the last vertex strictly inside,
        and both ends of the bracket were then measured to the wrong place.
        """
        from ogr_core.geometry import BoundaryType, Vertex
        ext = None
        for b in project.boundaries:
            if b.btype == BoundaryType.EXTERNAL:
                ext = b
                break
        if ext is None:
            return []
        top = PathSearch._ground_profile(ext.polyline.vertices)
        if self.slope_limits is None or len(top) < 2:
            return top
        x0, x1 = sorted(self.slope_limits)
        x0 = max(x0, top[0].x)
        x1 = min(x1, top[-1].x)
        # Relative to the profile's own width, not absolute: the same model
        # in millimetres and in metres has to clip identically.
        tol = 1e-9 * max(top[-1].x - top[0].x, 1e-300)
        if x1 - x0 <= tol:
            # Limits that cross, or collapse onto one abscissa, describe no
            # surface at all. Falling back to the whole profile keeps the
            # search running on something meaningful instead of returning a
            # result computed from a single point.
            return top
        y0 = PathSearch._interpolate_top_y(top, x0)
        y1 = PathSearch._interpolate_top_y(top, x1)
        if y0 is None or y1 is None:
            return top
        # Strict comparison, so a profile vertex sitting exactly on a limit
        # is not emitted twice: the interpolated end already carries it.
        inner = [v for v in top if x0 + tol < v.x < x1 - tol]
        return [Vertex(x0, y0)] + inner + [Vertex(x1, y1)]

    # ------------------------------------------------------------------
    @staticmethod
    def _distance_to_surface(xc, yc, pts) -> float:
        """Shortest distance from a centre to the slope surface POLYLINE.

        The nearest point is the foot of a perpendicular when that foot
        falls inside a segment and a VERTEX when it does not, and both cases
        occur among the reference centres — at Ej_2's (12.381, 87.632) the
        nearest point is the vertex (40, 55), not any perpendicular foot. So
        clamping the projection parameter to [0, 1] is not a nicety; taking
        distances to vertices only (which is what this class did until
        v0.1.88) is a different and wrong measurement.
        """
        best = float("inf")
        for a, b in zip(pts[:-1], pts[1:]):
            dx = b.x - a.x
            dy = b.y - a.y
            L2 = dx * dx + dy * dy
            if L2 <= 0.0:
                t = 0.0
            else:
                t = ((xc - a.x) * dx + (yc - a.y) * dy) / L2
                t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
            d = math.hypot(xc - (a.x + t * dx), yc - (a.y + t * dy))
            if d < best:
                best = d
        return best

    # The sampled range is inset at each end by a fraction of its own width.
    # MEASURED, not chosen — see _radius_bracket and _radius_inset. Up to
    # v0.1.547 this comment said the fraction did not depend on how many
    # circles are asked for, because the A1/A2 pair (Radius Increment 1 and
    # 10, same grid) gave byte-identical bracket ends. Both of those
    # increments sit on the flat part of the rule: from 11 intervals up the
    # inset shrinks as 0.51 / rinc (D499). RADIUS_INSET is the ceiling,
    # RADIUS_INSET_STEPS the numerator past it.
    RADIUS_INSET = 0.05
    RADIUS_INSET_STEPS = 0.51

    def _radius_inset(self) -> float:
        """The fraction of ``d_max - d_min`` removed at each end of the
        one-window bracket: ``min(0.05, 0.51 / rinc)``.

        v0.1.548 (D499) — MEASURED in the reference, on copies of the two
        geometries of ``00_2026_08_17_Test_Regla_radios`` re-run with
        Radius Increment 11, 25 and 60 (``_auditoria/prueba_d499``): with
        this inset the first and last radius of every one of the 102
        centres agree to 6e-14, where the constant 0.05 missed by up to
        1.9 m at 60 intervals. Before that, thirteen values of Radius
        Increment between 1 and 50 at one centre of verification problem 85
        put the break between 10 (0.05) and 11 (0.51/11), the same at both
        ends to 1e-10. The two expressions cross at 10.2, so 1 and 10 —
        the increments the v0.1.88 rule was measured with — both fall on
        the constant.

        The two-window bracket does not use this: re-run at 25 intervals,
        the D77 wall still matches :meth:`_radius_bracket_two_windows` at
        9e-14 over 440 centres, so its margins do not depend on rinc.
        """
        return min(self.RADIUS_INSET,
                   self.RADIUS_INSET_STEPS / self.radius_increment)

    def _radius_bracket(self, xc, yc, slope_pts):
        """The (r_min, r_max) sampled at one grid centre.

        v0.1.88 — DERIVED FROM MEASUREMENT, replacing two versions of
        inference from a drawing. *Grid Search* says only that "suitable
        Minimum and Maximum radii are determined, based on the distances
        from the slip center to the slope surface", and v0.1.84 recorded
        that reading the accompanying figure literally made one reference
        model better and the other twice as bad. The rule below is not a
        reading of the figure: it is read off the reference's own output.

        The rule
        --------
        With ``S`` the slope surface (the ground profile between the Slope
        Limits) and ``P_L``, ``P_R`` the two limit points::

            d_min = distance from the centre to the nearest point of S
            d_max = min(|C - P_L|, |C - P_R|)      # the limit reached FIRST
            inset = min(0.05, 0.51 / rinc)         # v0.1.548, D499
            delta = inset * (d_max - d_min)

            r_min = d_min + delta
            r_max = d_max - delta

        and Radius Increment intervals give ``rinc + 1`` equally spaced
        radii across ``[r_min, r_max]``. The inset was a constant 0.05
        until v0.1.548; see :meth:`_radius_inset` for why the experiment
        below could not tell the difference.

        Two consequences worth stating, because both were bugs before:

        * ``d_max >= d_min`` is a THEOREM, not a case to guard: ``P_L`` and
          ``P_R`` are points OF ``S``, so their distances cannot be below
          the minimum distance to ``S``. This function therefore never
          fails, and the population of a grid is exactly
          ``(nx+1)(ny+1)(rinc+1)`` — the denominator v0.1.83 fixed. An
          earlier draft returned None when ``d_max == d_min`` and silently
          dropped Ej_1's whole ``x = 120`` column, 4851 circles down to
          4620.
        * when ``d_min == d_max`` (the centre sits directly above a limit
          point) the rule yields ``rinc + 1`` IDENTICAL radii, and that is
          what the reference does too: at Ej_1's (120, 30) it emits eleven
          circles of R = 5.

        How it was measured
        -------------------
        ``referencias/Ejemplos/00_2026_08_17_Test_Regla_radios`` holds six
        reference models run for this. Their result files list, per centre,
        every generated circle as ``(r, yleft, x1, y1, x2, y2, yright,
        fs..., b1)``, so the bracket is READ rather than fitted — which is
        what unblocked this, since four fitted numbers could never have
        settled it (rule 1). The models come in pairs: Radius Increment 1
        (exactly two circles, the two ends) and 10 (eleven), on the same
        grid, for two geometries — one failing left-to-right, one
        right-to-left.

            check                                          worst error
            68 bracket ends, both geometries, rinc 1 & 10   5.7e-14
            441 centres of Ej_1's reference grid            4.0e-08 *
            440 centres of Ej_2's reference grid            7.0e-13
            uniform spacing, rinc+1 circles per centre      8.4e-13

        (*) that outlier is one centre, Ej_1's (52, 48), which lies exactly
        ON the slope face so ``d_min`` is 0: the reference prints
        2.601922406 where the rule gives 2.601922366, 1.5e-8 relative. Its
        own numerics in the degenerate case, not a disagreement.

        Decisively, the rule generates the two critical radii that no
        previous bracket could reach: 47.2124436 at Ej_1's (88, 70.5), the
        4th of its 11, and 60.2564659 at Ej_2's (-3.333, 87.632), the 4th
        of its 11. Both reference global minima are now IN the sampled
        population, and the searches land on the reference's own centre and
        radius rather than on a neighbour:

            case            method        before            after
            Ej_1            Bishop        +0.18 %           +0.02 %
            Ej_1            Janbu simpl.  -0.55 %           +0.13 %
            Ej_2            Bishop        +0.95 %           -0.07 %
            Ej_2            Janbu simpl.  +0.83 %           -0.03 %

        The five PUBLISHED cases of ``validacion/casos/`` — an independent
        check, since none of them is a reference run — all stay inside their
        declared tolerances, moving by at most 0.24 % and in both
        directions. Both facts are tabulated in
        ``docs/audits/grid_radius_rule_v188.md``.

        What is NOT measured
        --------------------
        In all six models the Slope Limits sit at their automatic position,
        which coincides with the ends of the ground profile. The data
        therefore cannot distinguish "the limit points" from "the ends of
        the profile", nor whether ``d_min`` is measured over the clipped
        surface or the whole one. What is implemented is the documented
        reading — the slope surface is the segments of the External
        Boundary between the Slope Limits — so narrowing the limits
        narrows the radii. Confirming it needs one more reference model with
        the limits moved inward to an abscissa that is NOT a profile
        vertex; until that exists, this paragraph is the honest statement of
        what the rule rests on.

        ``min_radius`` is an OGR control with no counterpart in the
        reference (which offers Minimum Elevation and Minimum Depth
        instead). It acts as a floor on ``d_min``, and its default is 0 so
        that the out-of-the-box sampling is the reference's exactly.
        """
        if not slope_pts or len(slope_pts) < 2:
            return None
        # v0.1.148 — with TWO windows the reference generates differently,
        # and nothing above applies. Measured, not inferred: see
        # ``_radius_bracket_two_windows``. One window keeps the rule below
        # byte for byte; a wall with vertical faces was run in the
        # reference with one window (model E of the D77 experiment) and
        # reproduced it at 9e-14 over 440 centres.
        sets = self.slope_limit_sets
        if sets is not None and len(sets) >= 2:
            return self._radius_bracket_two_windows(
                xc, yc, slope_pts, sets[0], sets[-1])
        d_min = max(self._distance_to_surface(xc, yc, slope_pts),
                    self.min_radius)
        # The FIRST limit reached as the radius grows, not the farthest one:
        # past it the circle no longer daylights inside the Slope Limits.
        d_max = min(math.hypot(xc - slope_pts[0].x, yc - slope_pts[0].y),
                    math.hypot(xc - slope_pts[-1].x, yc - slope_pts[-1].y))
        # max() only matters when min_radius has been raised above d_min,
        # which is the one way the caller can break the theorem above.
        d_max = max(d_max, d_min)
        delta = self._radius_inset() * (d_max - d_min)
        bracket = (d_min + delta, d_max - delta)
        # v0.1.495 (D434) -- the nearest point of the slope surface is a
        # limit point: the circles reach the surface only there. Relative,
        # because the two distances are found by different formulas
        if d_max - d_min <= 1e-9 * max(1.0, d_max):
            return _NoValidRadius(bracket)
        return bracket

    # The relative margin the reference leaves at a bracket end fixed by a
    # profile corner when TWO windows are declared. MEASURED (v0.1.148): on
    # the D77 wall, r_first = 1.001 * |C - corner| and r_last = 0.999 *
    # |C - toe| at every one of 440 centres, with Radius Increment 1 and 10
    # alike; an end fixed by a limit point carries no margin at all.
    TWO_WINDOW_INSET = 0.001

    @staticmethod
    def _window_segments(pts, w_lo, w_hi, tol):
        """The pieces of the profile that belong to one window's surface.

        A segment belongs if its x-extent OVERLAPS the open window — so a
        limit falling mid-segment takes the segment WHOLE, out to the next
        vertex — and a vertical face belongs only when it stands strictly
        INSIDE the window. Both clauses are measured, not chosen (D77,
        2026-09-06): reading "touches the window at either end" put the
        bench at y = 12 into the crest window and broke 16 centres of the
        bank grid; keeping the face at x = 8.4 (the crest window's own
        edge) collapsed the bracket at (-8.889, 15) where the reference
        emits 61 distinct radii.

        Each entry is ``(ax, ay, bx, by, nx, ny)`` with ``(nx, ny)`` the
        normal pointing INTO the soil: the profile runs left to right with
        the ground below it, so ``(dy, -dx)`` points down on a bench and
        towards the retained side of a vertical face.
        """
        out = []
        for a, b in zip(pts[:-1], pts[1:]):
            lo, hi = min(a.x, b.x), max(a.x, b.x)
            vertical = abs(b.x - a.x) <= tol
            if vertical:
                keep = w_lo + tol < a.x < w_hi - tol
            else:
                keep = hi > w_lo + tol and lo < w_hi - tol
            if keep:
                out.append((a.x, a.y, b.x, b.y, b.y - a.y, -(b.x - a.x)))
        return out

    @staticmethod
    def _circle_crossings(xc, yc, r, segs):
        """Where a circle meets the window surfaces, sorted by angle.

        Each crossing is ``(theta, label, nx, ny, x)``: its polar angle
        about the centre, the window it lies in by abscissa (0 when the
        segment extends past the window and the crossing fell outside it),
        the soil-side normal of the segment it lies on, and its x.
        """
        out = []
        for (ax, ay, bx, by, nx, ny), label_fn in segs:
            dx, dy = bx - ax, by - ay
            fx, fy = ax - xc, ay - yc
            A = dx * dx + dy * dy
            if A <= 0.0:
                continue
            B = 2.0 * (fx * dx + fy * dy)
            C = fx * fx + fy * fy - r * r
            D = B * B - 4.0 * A * C
            if D <= 0.0:
                continue
            sq = math.sqrt(D)
            for t in ((-B - sq) / (2.0 * A), (-B + sq) / (2.0 * A)):
                if 0.0 <= t <= 1.0:
                    x, y = ax + t * dx, ay + t * dy
                    out.append((math.atan2(y - yc, x - xc), label_fn(x),
                                nx, ny, x))
        out.sort()
        return out

    def _two_window_circle_is_valid(self, xc, yc, r, segs) -> bool:
        """Does this circle carry a mass from window 1 to window 2?

        Valid means: two CONSECUTIVE crossings of the window surfaces,
        one inside window 1 where the arc ENTERS the soil and the next
        inside window 2 where it LEAVES, in either sense of travel. Nothing
        between the windows is looked at: the gap is not part of either
        surface, which is exactly what lets the reference accept a circle
        that cuts the second bench on its way from the toe to the crest.
        """
        cr = self._circle_crossings(xc, yc, r, segs)
        n = len(cr)
        if n < 2:
            return False
        for i in range(n):
            for sense in (1, -1):
                th, lab, nx, ny, _x = cr[i]
                th2, lab2, nx2, ny2, _x2 = cr[(i + sense) % n]
                if lab != 1 or lab2 != 2:
                    continue
                # Tangent of the arc in this sense of travel, dotted with
                # the soil-side normal: positive means going into the soil.
                if (-math.sin(th) * sense) * nx + (math.cos(th) * sense) * ny <= 0:
                    continue
                if (-math.sin(th2) * sense) * nx2 + (math.cos(th2) * sense) * ny2 > 0:
                    continue
                return True
        return False

    def _radius_bracket_two_windows(self, xc, yc, pts, w1, w2):
        """The (r_min, r_max) sampled at one centre with TWO Slope Limit
        windows declared.

        v0.1.148 — READ OFF THE REFERENCE, defect D77. The bank's eight
        tiered walls (verification problems 87-94) declare an exit window
        on the lower bench and an entry window on the crest, and with the
        one-window rule above no centre left of the toe could generate a
        toe circle: ``d_max`` stopped at the model's corner (0, 6). The
        reference's own grid, run on the same wall
        (``referencias/Ejemplos/00_2026_09_06_Test_Muro_D77``, models A, B
        and C, 782 centres with every generated radius listed), emits from
        the published centre (-5.713, 20.432) the bracket [17.264, 18.568]
        where this engine emitted [15.142, 15.502]. Model E — the same
        wall with ONE window — reproduced the one-window rule at 9e-14,
        so the difference is the second window, nothing else.

        The rule
        --------
        With ``S1`` and ``S2`` the surfaces of the two windows (see
        ``_window_segments``):

        1. a radius is VALID when the circle meets ``S1`` and ``S2`` in two
           consecutive crossings, entering the soil in window 1 and
           leaving it in window 2 (``_two_window_circle_is_valid``);
        2. ``[R_lo, R_hi]`` is the range of valid radii. Validity can only
           change at a radius equal to the distance from the centre to a
           vertex, a limit point or the foot of a perpendicular, so the
           range is read off that candidate list without any scan;
        3. ``r_min = R_lo * 1.001`` when ``R_lo`` is fixed by a profile
           corner (the circle has to pass under the concave corner at the
           end of the exit bench), ``r_min = R_lo`` when it is fixed by a
           limit point (the crest crossing reaching the window's edge);
           the same for ``r_max`` with ``0.999`` (the circle through the
           toe) or none (the crossing reaching the far limit);
        4. if the two ends cross, ``r_min`` is emitted twice; if no radius
           is valid at all, the tangent radius to the hull surface is
           emitted twice — a circle no slicer accepts — because the
           population must stay ``(nx+1)(ny+1)(rinc+1)``. The reference
           does the same in kind: at its 40 such centres of the bank grid
           it emits 61 circles and not one of them resolves.

        How it was measured
        -------------------
        Model A (Radius Increment 1, 440 centres) gives the bare bracket
        at each centre; B (Increment 10, same grid) repeats its two ends
        exactly and spaces the rest uniformly (9e-14); C is the bank's own
        grid (342 centres, Increment 60). This rule reproduces:

            A   440 of 440 centres           worst 8.9e-14
            C   299 of 299 with valid circles  worst 5.0e-10
                43 centres without a valid radius: the reference's 61
                circles at each fail too (0 valid of 2623)

        Readings discarded on the way, each with the centre that killed
        it, are in ``docs/audits/grid_radius_two_windows_v1148.md``. The
        documentation of the reference says only that with two sets it
        "searches each set of limits independently, as well as between the
        two"; the rule above is what that sentence turned out to mean.

        What is NOT measured: an outer limit falling mid-segment (both
        outer limits of the wall sit on vertices), and more than one
        valid interval per centre (every measured centre has exactly
        one). The first takes the clipped profile as given; the second
        takes the lowest and the highest valid radius.
        """
        span = max(pts[-1].x - pts[0].x, 1e-300)
        tol = 1e-9 * span
        w1_lo, w1_hi = sorted(w1)
        w2_lo, w2_hi = sorted(w2)

        def label(x):
            if w1_lo - tol <= x <= w1_hi + tol:
                return 1
            if w2_lo - tol <= x <= w2_hi + tol:
                return 2
            return 0

        segs = [(s, label) for s in self._window_segments(pts, w1_lo, w1_hi, tol)]
        segs += [(s, label) for s in self._window_segments(pts, w2_lo, w2_hi, tol)]

        # Every radius at which the crossing pattern can change.
        cands = set()
        for (ax, ay, bx, by, _nx, _ny), _f in segs:
            cands.add(math.hypot(xc - ax, yc - ay))
            cands.add(math.hypot(xc - bx, yc - by))
            dx, dy = bx - ax, by - ay
            L2 = dx * dx + dy * dy
            if L2 > 0.0:
                t = ((xc - ax) * dx + (yc - ay) * dy) / L2
                if 0.0 < t < 1.0:
                    cands.add(math.hypot(xc - ax - t * dx, yc - ay - t * dy))
        limit_distances = []
        for bound in (w1_lo, w1_hi, w2_lo, w2_hi):
            y = PathSearch._interpolate_top_y(pts, bound)
            if y is not None:
                limit_distances.append(math.hypot(xc - bound, yc - y))
        cands.update(limit_distances)
        cands = sorted(c for c in cands if c > tol)

        # Validity is constant between consecutive candidates: probe the
        # midpoints, and take the lowest and highest valid radius.
        r_lo = r_hi = None
        for a, b in zip(cands[:-1], cands[1:]):
            if b - a <= tol:
                continue
            if self._two_window_circle_is_valid(xc, yc, 0.5 * (a + b), segs):
                if r_lo is None:
                    r_lo = a
                r_hi = b
        if r_lo is None:
            d = self._distance_to_surface(xc, yc, pts)
            d = max(d, self.min_radius)
            return _NoValidRadius((d, d))      # v0.1.495 (D434)

        def fixed_by_a_limit(r) -> bool:
            # The end IS a limit point's distance: the crossing sits on a
            # window edge there, and the reference leaves it in place.
            return any(abs(r - d) <= tol for d in limit_distances)

        r_min = r_lo if fixed_by_a_limit(r_lo) else r_lo * (1.0 + self.TWO_WINDOW_INSET)
        r_max = r_hi if fixed_by_a_limit(r_hi) else r_hi * (1.0 - self.TWO_WINDOW_INSET)
        r_min = max(r_min, self.min_radius)
        if r_max < r_min:
            r_max = r_min
            # v0.1.495 (D434) -- the two ends crossed: the range is thinner
            # than its margins and every circle of the centre is the same
            # one, at an end of it. Marked as a centre with no range at
            # all: the bank's wall grid has three such centres besides its
            # forty, and the reference fails their 61 circles too (43
            # centres, 0 valid of 2623). A circle of one that is valid
            # stays valid; only a refused one is the -1000.
            return _NoValidRadius((r_min, r_max))
        return r_min, r_max

    @staticmethod
    def _grid_radius(r_min, r_max, k, n_circles):
        """The ``k``-th of the ``n_circles`` radii sampled in a bracket,
        both ends included.

        v0.1.386 — one function for the two places that sample, the run
        (:meth:`_run_centres`) and the count that decides whether it runs in
        a pool (:meth:`_circles_reaching_the_solver`), so the count cannot
        drift from the circles it counts.
        """
        if n_circles > 1:
            return r_min + (r_max - r_min) * k / (n_circles - 1)
        return r_min

    def _circles_reaching_the_solver(self, project: Project, centres: list,
                                     stop_at: Optional[int] = None) -> int:
        """How many circles of ``centres`` reach :meth:`evaluate_circle`.

        v0.1.386 — the three refusals of :meth:`_run_centres`, in its order
        and nothing else: a centre with no radius bracket, ``r <= 0`` and a
        focus rejection. So the number is the population a pool would share
        out, and none of the three counts or notes anything here. Stops as
        soon as it reaches ``stop_at``, because its caller only asks
        whether the grid crosses a floor.

        It reports no progress of its own, so every centre is a
        ``checkpoint``: the window's Cancel acts here as it does in the run
        (D362's rule for such loops). Without a watcher it does nothing.
        """
        from ogr_core.progress import checkpoint
        slope_pts = self._slope_surface(project)
        built = self._radius_generator()
        n_circles = self._circles_per_centre()
        count = 0
        for xc, yc in centres:
            checkpoint()
            bracket = self._radius_bracket(xc, yc, slope_pts)
            if bracket is None:
                continue
            r_min, r_max = bracket
            for k in range(n_circles):
                if built is not None:
                    # v0.1.558 (D479), v0.1.575 (D551) -- built on the
                    # focus, so nothing to filter
                    r = built(xc, yc)
                    if r <= 0:
                        continue
                    count += 1
                    if stop_at is not None and count >= stop_at:
                        return count
                    continue
                r = self._grid_radius(r_min, r_max, k, n_circles)
                if r <= 0 or self._focus_rejects_circle(xc, yc, r):
                    continue
                count += 1
                if stop_at is not None and count >= stop_at:
                    return count
        return count

    def _too_few_reach_the_solver(self, project: Project,
                                  centres: list) -> bool:
        """Whether the floor of :func:`_worker_count`, applied to the circles
        a pool would SOLVE rather than to the circles the grid names, keeps
        this run in-process.

        v0.1.386 — a focus object can leave a few dozen circles of a grid of
        thousands, and each method still opened a pool for them: bank 078
        case 3b keeps 43 of 13 671, and its four methods took 2.45 s with a
        pool each against 1.15 s in series, the count included. The floor is
        the same 400 the nominal count uses (the owner's decision), and so is
        its price: a surface far dearer than a plain Bishop circle — a dearer
        method, or a dearer geometry — runs slower in series just under it
        than a pool would have run it. Measured on that model, Spencer +33 %
        at 146 circles and +48 % at 348, Bishop with Ky +27 % at 348; it is
        what a grid of fewer than 400 circles with no focus has always cost.

        Asked only where walking the grid twice in series (this count, then
        the run it keeps here) is cheap next to starting a pool, because the
        pool shares that walk out and the floor does not see it (the
        owner's decision, after the review measured it):

        * a focus of point, line or tangent (:func:`_focus_is_cheap`). With
          no focus the count drops only what the grid's own geometry
          refuses — a centre with no radius bracket, a radius of zero —,
          which on a working model is a few circles at most; a window
          samples the circumference, and with 150 circles left of the same
          13 671 the count and a series run measured +60 to +80 % over the
          pool;
        * at most one window of Slope Limits: with two, the radius bracket
          grows with the square of the profile segments inside them (5.5 to
          8.8 times slower in series on a profile of 206 points);
        * a grid within ``_COUNT_MAX_CENTRES``, ``_COUNT_MAX_FOCUS_TESTS``
          and ``_COUNT_MAX_PROFILE_WORK``. The profile is measured by the
          vertices of the External boundary, an upper bound of the slope
          surface's points that needs no ground envelope: building one only
          to decide would be paid in the parent even where the pool then
          opens and builds its own.

        Anything else keeps the nominal floor, exactly as before. The one
        cost left is a count that reaches the floor late: it walks most of
        the grid before the same pool opens, under a tenth of a second
        within the limits.
        """
        if not _focus_is_cheap(self.focus_objects):
            return False
        sets = self.slope_limit_sets
        if sets is not None and len(sets) >= 2:
            return False
        n_circles = self._circles_per_centre()
        n_active = sum(1 for fo in self.focus_objects
                       if fo.enabled and fo.valid)
        ext = project.external_boundary()
        n_vertices = len(ext.polyline.vertices) if ext is not None else 0
        if (len(centres) > _COUNT_MAX_CENTRES
                or len(centres) * n_circles * n_active
                > _COUNT_MAX_FOCUS_TESTS
                or len(centres) * n_vertices > _COUNT_MAX_PROFILE_WORK):
            return False
        return (self._circles_reaching_the_solver(
            project, centres, stop_at=_PARALLEL_MIN_CIRCLES)
            < _PARALLEL_MIN_CIRCLES)

    # ------------------------------------------------------------------
    def _centres(self, project: Project) -> list:
        """Every grid centre, in the order the sequential run visits them.

        Split out of ``_run`` so a parallel run can hand each worker a
        CONTIGUOUS slice of this list and concatenate the partial results
        in the same order. That is what makes the parallel path produce a
        byte-for-byte identical ``evaluations`` list rather than merely an
        equivalent one.
        """
        gx = self.grid_x or self._auto_grid(project)[0]
        gy = self.grid_y or self._auto_grid(project)[1]
        # v0.1.102 — remembered because the caller cannot work it out: with
        # no user grid the extent comes from the model's bounding box, and
        # ``grid_x`` is None. ``grid_edge_note`` needs the grid that was
        # actually swept to say whether the answer came off its edge.
        self.grid_x_used = gx
        self.grid_y_used = gy
        nx_pts = self.grid_nx + 1
        ny_pts = self.grid_ny + 1
        xs = [gx[0] + (gx[1] - gx[0]) * i / (nx_pts - 1) for i in range(nx_pts)]
        ys = [gy[0] + (gy[1] - gy[0]) * j / (ny_pts - 1) for j in range(ny_pts)]
        return [(xc, yc) for xc in xs for yc in ys]

    def _run(self, project: Project) -> SearchResult:
        centres = self._centres(project)
        n_circles = self._circles_per_centre()
        workers = _worker_count(project, len(centres) * n_circles)
        # v0.1.386 — asked only when the nominal count would open a pool, so
        # a grid the nominal floor already keeps in-process pays nothing for
        # it; one the count keeps here has walked the grid once more. A run
        # kept here never tries the pool, and a machine that cannot open one
        # no longer says so for it (SN.PARALLEL_FALLBACK): the owner's
        # decision, since nothing was going to be shared out.
        if workers > 1 and self._too_few_reach_the_solver(project, centres):
            workers = 1
        if workers > 1:
            out = _parallel_grid_run(self, project, centres, workers)
            if out is not None:
                return out
        return self._run_centres(project, centres, 0, len(centres))

    def _run_centres(self, project: Project, centres: list,
                     done_before: int, total: int) -> SearchResult:
        """Evaluate a contiguous run of grid centres.

        ``done_before`` and ``total`` exist only so the progress callback
        keeps reporting against the WHOLE grid while a worker sees a slice
        of it.
        """
        from ogr_core.progress import checkpoint
        slope_pts = self._slope_surface(project)

        result = SearchResult(method_id=self.method.METHOD_ID,
                              objective=self.objective)
        processed = done_before
        n_circles = self._circles_per_centre()  # circles per centre
        # v0.1.558 (D479) -- the Focus Tangent the circles are built on, and
        # v0.1.575 (D551) the Focus Point: their one radius per centre
        built = self._radius_generator()

        # v0.1.397 (V18) — the run's slice share, for the grid's own circles
        # and only while they are evaluated here (None in a pool's worker)
        self._active_share = self.slice_share
        try:
            for xc, yc in centres:
                processed += 1
                if self.progress_cb:
                    self.progress_cb(processed, total)
                else:
                    # v0.1.399 (D384) — with no callback (a pool's worker)
                    # every centre is a checkpoint, D362's rule for the
                    # loops that report no progress. Without a watcher it
                    # does nothing.
                    checkpoint()

                bracket = self._radius_bracket(xc, yc, slope_pts)
                if bracket is None:
                    # No slope surface at all: nothing can be generated
                    # here. Counted rather than skipped, for the same
                    # reason as below.
                    result.invalid_count += n_circles
                    result.attempts += n_circles
                    continue
                r_min, r_max = bracket
                # v0.1.495 (D434) -- no valid radius at this centre: whatever
                # refuses each of its circles, it is the reference's -1000.
                # Not with a Focus Tangent or Point: its radius is not the
                # bracket's.
                no_valid = (type(bracket) is _NoValidRadius
                            and built is None)
                for k in range(n_circles):
                    # v0.1.187 — counted HERE, before anything can reject
                    # it, so ``attempts`` is exactly (nx+1)(ny+1)(rinc+1)
                    # and can be checked as an identity instead of against
                    # a recorded number. That is also what makes
                    # ``attempts - total_count == focus_rejected`` hold.
                    result.attempts += 1
                    if built is not None:
                        # v0.1.558 (D479) -- the one circle tangent to the
                        # line, or through the point (v0.1.575, D551): the
                        # focus has nothing left to reject.
                        r = built(xc, yc)
                    else:
                        r = self._grid_radius(r_min, r_max, k, n_circles)
                    if r <= 0:
                        # Only reachable when the centre IS a limit point,
                        # so d_min = d_max = 0. Counted, not skipped: the
                        # population has to stay (nx+1)(ny+1)(rinc+1)
                        # whatever the geometry does — see total_count.
                        result.invalid_count += 1
                        continue
                    if (built is None
                            and self._focus_rejects_circle(xc, yc, r)):
                        # Skipped, NOT counted, and that is the one exception
                        # to the sentence above: a focus object is a choice
                        # the user made about which circles to consider, not
                        # something the geometry did, and every search treats
                        # a focus rejection the same way (D33, v0.1.129). So
                        # the analysed population is (nx+1)(ny+1)(rinc+1)
                        # minus the focus rejections. Stated in v0.1.150.
                        # v0.1.187 — and since D160 that subtrahend is a
                        # number the run publishes instead of one the
                        # reader has to infer.
                        result.focus_rejected += 1
                        continue
                    circle = SlipCircle(centre_x=xc, centre_y=yc, radius=r)
                    if no_valid:
                        res = self._evaluate_without_radius(project, circle)
                    else:
                        res = self.evaluate_circle(project, circle)
                    # v0.1.83 — a circle that could not be analysed is
                    # still a circle that was GENERATED, and it has to
                    # appear in the totals. Until now ``res is None`` fell
                    # through counting nothing at all, so 1697 of the 4851
                    # circles of the reference grid simply vanished: the
                    # window reported "2966 / 3154" for a population of
                    # 4851. Worse, the denominator MOVED when a search
                    # option changed (2633 with reverse curvature off),
                    # which is the one thing a number a user compares
                    # between runs must never do.
                    if res is None:
                        result.invalid_count += 1
                        continue
                    if res.is_valid and not (0.2 <= res.fos <= 100.0):
                        result.invalid_count += 1
                        continue
                    # v0.1.408 (D383) — after ``_analyse``: the admissibility
                    # checks and Ky have read the slices in memory
                    self._keep(result, res)
                    if res.is_valid:
                        result.valid_count += 1
                    else:
                        result.invalid_count += 1
        finally:
            self._active_share = None

        return result

    def _evaluate_without_radius(self, project: Project, circle):
        """:meth:`evaluate_circle` for a circle of a centre with no valid
        radius (v0.1.495, D434). A refusal the census counts (a circle that
        misses the ground, one outside the Slope Limits...) is counted once
        under ``_no_valid_radius`` instead: the reference's -1000. A result,
        if one ever came back, is the result, and nothing is taken from it.
        """
        before = {c: getattr(self, c, 0) or 0 for c in _CENSUS_COUNTERS}
        res = self.evaluate_circle(project, circle)
        if res is None:
            moved = [c for c in _CENSUS_COUNTERS
                     if (getattr(self, c, 0) or 0) != before[c]]
            if moved:
                for c in moved:
                    setattr(self, c, before[c])
                self._no_valid_radius = before["_no_valid_radius"] + 1
        return res


# ======================================================================
@dataclass
class SlopeFrame:
    """The sampling frame a circle-generating search works in.

    Three numbers define one trial circle: the abscissa where it leaves
    the ground on the toe side, the abscissa where it enters on the crest
    side, and the inclination of the surface at the toe. Everything else
    — the centre, the radius — follows from those by construction.

    v0.1.126 — extracted from ``SlopeSearch._run`` so the Particle Swarm
    search can search THE SAME space rather than inventing a second one.
    Two doors into one calculation carrying different frames is the shape
    of defect this project has already paid for twice (v0.1.89, D07b), and
    a niching radius quoted as "10 % of the search space" means nothing
    at all unless the space is one thing.

    ``to_right`` says whether the crest is to the right of the toe, and
    the two windows are stored already ordered, low first.
    """

    top: list
    toe_x0: float
    toe_x1: float
    crest_x0: float
    crest_x1: float
    ang_lo: float          # radians
    ang_hi: float          # radians
    to_right: bool
    beta_deg: float
    height: float

    def circle_params(self, u_toe: float, u_crest: float, u_ang: float):
        """Map a point of the unit cube onto ``(x_toe, x_crest, theta)``.

        The unit cube is what makes a distance between two particles
        comparable across the three axes: two abscissae in metres and an
        angle in radians cannot be added up otherwise. It is also what
        gives "10 % of the span of the search space" a meaning that does
        not change with the model's units.
        """
        def _c(u):
            return 0.0 if u < 0.0 else (1.0 if u > 1.0 else u)

        return (self.toe_x0 + _c(u_toe) * (self.toe_x1 - self.toe_x0),
                self.crest_x0 + _c(u_crest) * (self.crest_x1 - self.crest_x0),
                self.ang_lo + _c(u_ang) * (self.ang_hi - self.ang_lo))

    def spanning(self, x0: float, x1: float) -> "SlopeFrame":
        """The same frame with its two sampling ranges covering ``[x0, x1]``.

        v0.1.555 (D483). The reference generates the Slope Search's two
        points within the Slope Limits, which are the whole ground when
        none are declared. The two ranges keep the split this frame
        already has between the toe side and the crest side (the toe plus
        0.6 of the face) and stretch outwards to the limits. It was used
        only with a Focus Tangent: there a circle tangent to a deep line
        needs its ends far apart (bank problem 78, case 1b: the reference's
        critical daylights at x = 36.8 and 211, the face frame samples
        58..190). Since v0.1.567 (D491) ``slope_frame`` applies it to every
        frame, behind ``FRAME_SPANS_SLOPE_LIMITS``; applied twice it gives
        the same frame, so the Focus Tangent's call stays for the A/B.
        """
        from dataclasses import replace as _replace
        split = self.toe_x1 if self.to_right else self.toe_x0
        if self.to_right:
            return _replace(self, toe_x0=min(x0, split), toe_x1=split,
                            crest_x0=split, crest_x1=max(x1, split))
        return _replace(self, toe_x0=split, toe_x1=max(x1, split),
                        crest_x0=min(x0, split), crest_x1=split)


def slope_frame(project: Project,
                initial_angle_lower_deg: float = -45.0,
                initial_angle_upper_deg: Optional[float] = None,
                limits=None,
                ) -> Optional[SlopeFrame]:
    """Build the :class:`SlopeFrame` of ``project``, or None.

    None means the model cannot be framed at all — no external boundary,
    or a ground profile with fewer than two points — and the caller
    returns an empty result rather than guessing.

    ``limits`` are the search's Slope Limit windows: the face is chosen
    among the segments they span (v0.1.554, D491, ``slope_face``).
    """
    from ogr_core.geometry import BoundaryType

    ext = None
    for b in project.boundaries:
        if b.btype == BoundaryType.EXTERNAL:
            ext = b
            break
    if ext is None:
        return None
    ext_verts = ext.polyline.vertices
    if len(ext_verts) < 3:
        return None

    top = PathSearch._ground_profile(ext_verts)
    if len(top) < 2:
        return None

    x_left = top[0].x
    x_right = top[-1].x
    y_max = max(v.y for v in ext_verts)
    y_min = min(v.y for v in ext_verts)
    H = y_max - y_min

    # Locate slope face (steepest segment) → toe/crest + β. v0.1.234 (D241)
    # — the face is the run of segments collinear with the steepest one, so
    # a contact that meets the face does not cut the frame to one piece.
    face_lo, face_hi = slope_face(top, project, limits)
    face_a = top[face_lo]
    face_b = top[face_hi]
    beta_deg = math.degrees(math.atan2(
        abs(face_b.y - face_a.y), abs(face_b.x - face_a.x)))
    toe_pt = face_a if face_a.y <= face_b.y else face_b
    crest_pt = face_b if face_a.y <= face_b.y else face_a
    to_right = crest_pt.x > toe_pt.x
    face_lo_x = min(face_a.x, face_b.x)
    face_hi_x = max(face_a.x, face_b.x)
    face_w = max(face_hi_x - face_lo_x, 1e-6)

    # Entry (toe-side) and exit (crest-side) sampling ranges along x.
    # Generous ranges (extending onto the flat shelf and plateau) so
    # the search can reach deep-seated circles whose daylight points
    # are well beyond the slope face — these often govern the
    # critical FoS.
    if to_right:
        toe_x0 = max(x_left, toe_pt.x - 0.8 * face_w)
        toe_x1 = toe_pt.x + 0.6 * face_w
        crest_x0 = crest_pt.x - 0.4 * face_w
        crest_x1 = min(x_right, crest_pt.x + 1.5 * face_w)
    else:
        toe_x0 = toe_pt.x - 0.6 * face_w
        toe_x1 = min(x_right, toe_pt.x + 0.8 * face_w)
        crest_x0 = max(x_left, crest_pt.x - 1.5 * face_w)
        crest_x1 = crest_pt.x + 0.4 * face_w
        toe_x0, toe_x1 = min(toe_x0, toe_x1), max(toe_x0, toe_x1)
        crest_x0, crest_x1 = min(crest_x0, crest_x1), max(crest_x0, crest_x1)

    # Initial-angle window (radians, descending into slope). Use a
    # wide window so both shallow and deep-seated circles are
    # generated: from steep (toward −70°) up to nearly horizontal.
    ang_lo = math.radians(initial_angle_lower_deg)
    if initial_angle_upper_deg is not None:
        ang_hi = math.radians(initial_angle_upper_deg)
    else:
        # v0.1.24 FIX (anomaly A2): same root cause as A1 — the
        # documented Upper Angle is +(β − 5)°. The tangent of a
        # toe-exiting circle at the toe RISES towards the crest
        # (e.g. +15.5° for the reference case), so negating this
        # limit excluded the true critical circle from the search
        # and the reported FoS was ~1.05 instead of ~0.89.
        ang_hi = math.radians(max(beta_deg - 5.0, 5.0))
    # Broaden downward so deep circles (steep exit tangents) appear
    ang_lo = min(ang_lo, math.radians(-70.0))
    if ang_lo > ang_hi:
        ang_lo, ang_hi = ang_hi, ang_lo

    frame = SlopeFrame(top=top, toe_x0=toe_x0, toe_x1=toe_x1,
                       crest_x0=crest_x0, crest_x1=crest_x1,
                       ang_lo=ang_lo, ang_hi=ang_hi, to_right=to_right,
                       beta_deg=beta_deg, height=H)
    # v0.1.567 (D491) -- the two points are drawn over the Slope Limits,
    # the whole ground when none are declared, as the reference documents
    # for its Slope Search. The face-sized windows above kept the critical
    # surface of bank problem 105 out of reach: on a benched slope whose
    # limits run from x = 0.1 to 699.6, the steepest bench (33 m wide) set
    # windows over 282..392, the reference's critical daylights at x = 77
    # and 679, and the Particle Swarm reported Spencer 2.64 against 1.08.
    if FRAME_SPANS_SLOPE_LIMITS:
        x0, x1 = _slope_limits_hull(limits) if limits else (x_left, x_right)
        frame = frame.spanning(max(x0, x_left), min(x1, x_right))
    return frame


#: v0.1.567 (D491) -- the Slope Search and the Particle Swarm draw their two
#: points over the Slope Limits (the whole ground without them). Off, for
#: the A/B: the windows of v0.1.566, the face plus a fraction of its width
#: on each side, widened to the limits only with a Focus Tangent (D483).
FRAME_SPANS_SLOPE_LIMITS = True


#: v0.1.555 (D483) -- with one Focus Tangent the Slope Search builds its
#: circles tangent to it instead of drawing an Initial Angle at Toe and
#: filtering. Off, for the A/B: the v0.1.554 behaviour.
SLOPE_TANGENT_GENERATES = True


class SlopeSearch(BaseSearch):
    """Slope Search (circular) — the documented random two-point method.

    v0.1.17 — reimplemented to follow the documented algorithm,
    which is the circular analogue of the Path Search:

    1. The Slope Limits define the segment(s) of ground surface used
       for the slip-surface ENTRY and EXIT points.
    2. For each candidate, TWO points are randomly generated on the
       ground surface within the Slope Limits — one on the toe side
       (the exit, lower) and one on the crest side (the entry, upper).
    3. A circular arc is fitted through those two surface points. The
       THIRD constraint that makes the circle unique is the *Initial
       Angle at Toe* — the inclination of the slip surface where it
       emerges at the toe. By default the reference samples this angle randomly
       within an admissible window; the circle centre is then the
       intersection of (a) the perpendicular bisector of the two
       surface points and (b) the line through the toe point normal to
       the chosen tangent direction.

    This produces circles that actually daylight on the slope surface
    between the Slope Limits, rather than arbitrary circles spanning the
    whole bounding box (the old behaviour).
    """

    #: v0.1.237 (D87) — the population is drawn from the seed and the
    #: geometry, and every draw is made whatever the factors turn out to
    #: be. The refinement walk after it steers on them, like an
    #: optimisation, and goes to ``SearchResult.steered`` as well.
    SAME_SURFACES_EVERY_SAMPLE = True

    def __init__(
        self,
        method: LEMMethod,
        num_surfaces: int = 1000,
        num_slices: int = 30,
        min_area: float = 0.5,
        initial_angle_lower_deg: float = -45.0,
        initial_angle_upper_deg: Optional[float] = None,
        seed: Optional[int] = 42,
        progress_cb: Optional[Callable[[int, int], None]] = None,
        **legacy_kwargs,
    ) -> None:
        # v0.1.77 — the admissibility arguments are forwarded here for
        # the same reason the other five searches forward them: the
        # Tensile Stress and m-alpha checks are project settings, not
        # per-search ones. Until this version SlopeSearch was the only
        # search that did not accept them, and since the GUI passes them
        # to every search, picking Slope Search raised a TypeError that
        # the blanket ``except Exception`` in the compute worker turned
        # into a generic "Error" dialog with no results — for every
        # release since the first public one.
        super().__init__(
            method, num_slices, min_area, progress_cb,
            **_base_kwargs(legacy_kwargs),
        )
        self.num_surfaces = num_surfaces
        self.initial_angle_lower_deg = initial_angle_lower_deg
        self.initial_angle_upper_deg = initial_angle_upper_deg
        # v0.1.454 (D417) -- kept, as the Block and Path searches keep it:
        # with None (Random Numbers set to "random") every sample draws other
        # surfaces, and the Overall Slope run asks it
        # (``probabilistic._draws_from_the_clock``)
        self.seed = seed
        self.rng = random.Random(seed)

    def nominal_surfaces(self) -> int:
        # the population and the refinement walk after it, at most 120
        # steps on each of the best 8: measured, the walk keeps ten times a
        # population of 80
        return self.num_surfaces + 8 * 120

    def _run(self, project: Project) -> SearchResult:
        result = SearchResult(method_id=self.method.METHOD_ID,
                              objective=self.objective)

        # v0.1.126 — the frame moved to ``slope_frame`` so the Particle
        # Swarm search reads the SAME one. Nothing about it changed; the
        # suite is the proof, since every Slope Search result in it is
        # pinned.
        frame = slope_frame(project, self.initial_angle_lower_deg,
                            self.initial_angle_upper_deg,
                            self.slope_limit_sets)
        if frame is None:
            return result
        # v0.1.555 (D483) -- the line of the one Focus Tangent, or None.
        # With it, the two points are drawn over the Slope Limits (the
        # whole ground without them), as the reference documents.
        tangent = self._focus_tangent_line()
        if tangent is not None:
            sets = self.slope_limit_sets
            g0, g1 = frame.top[0].x, frame.top[-1].x
            x0, x1 = _slope_limits_hull(sets) if sets else (g0, g1)
            frame = frame.spanning(max(x0, g0), min(x1, g1))
        top = frame.top
        to_right = frame.to_right
        toe_x0, toe_x1 = frame.toe_x0, frame.toe_x1
        crest_x0, crest_x1 = frame.crest_x0, frame.crest_x1
        ang_lo, ang_hi = frame.ang_lo, frame.ang_hi
        H = frame.height

        best = []  # (fos, cx, cy, r)
        for i in range(self.num_surfaces):
            if self.progress_cb and (i % 50 == 0):
                self.progress_cb(i, self.num_surfaces)
            # v0.1.187 — the SAMPLING loop is the population, so it is
            # what ``attempts`` counts. The local refinement below is a
            # WALK and is deliberately left out of both counters: see
            # there. This search generates ``num_surfaces`` candidates and
            # keeps whichever turn out valid, which is the opposite of
            # what Path Search does with the same setting name — the
            # ambiguity D160 is about, now at least visible as two numbers.
            result.attempts += 1

            # Two surface points: toe (exit) and crest (entry)
            xt = self.rng.uniform(toe_x0, toe_x1)
            xc = self.rng.uniform(crest_x0, crest_x1)
            yt = PathSearch._interpolate_top_y(top, xt)
            yc = PathSearch._interpolate_top_y(top, xc)
            if yt is None or yc is None:
                result.invalid_count += 1
                continue
            if abs(xc - xt) < 0.5:
                result.invalid_count += 1
                continue

            if tangent is not None:
                # v0.1.555 (D483) -- with a Focus Tangent the reference does
                # not use the Initial Angle at Toe: the third condition is
                # the tangency itself, so the circle is BUILT tangent.
                circle = self._circle_two_points_tangent_line(
                    xt, yt, xc, yc, tangent)
            else:
                theta = self.rng.uniform(ang_lo, ang_hi)
                circle = self._circle_from_point_tangent_point(
                    xt, yt, theta, xc, yc, to_right,
                )
            if circle is None:
                result.invalid_count += 1
                continue
            cx, cy, radius = circle
            if radius <= 0 or radius > 50.0 * max(H, 1.0):
                result.invalid_count += 1
                continue

            if self._focus_rejects_circle(cx, cy, radius):
                # v0.1.129 — the reference documents the focus objects for
                # the Grid Search AND for this one, and until now only the
                # Grid Search had ever been handed any. Defect D33.
                result.focus_rejected += 1
                continue

            from .surface import SlipCircle
            sc = SlipCircle(centre_x=cx, centre_y=cy, radius=radius)
            res = self.evaluate_circle(project, sc)
            if res is not None:
                if res.is_valid and not (0.2 <= res.fos <= 100.0):
                    result.invalid_count += 1
                    continue
                self._keep(result, res)
                if res.is_valid:
                    result.valid_count += 1
                    best.append((self.score(res), cx, cy, radius))
                else:
                    result.invalid_count += 1
            else:
                result.invalid_count += 1

        # v0.1.17 — local refinement (gradient-free hill-descent) on the
        # best few circles, mirroring the reference's surface optimisation. This
        # is what lets the Slope Search converge onto the same critical
        # circle the Grid Search finds, instead of stopping at the best
        # random sample.
        # v0.1.445 (D420) — the walk's steps are not members of the
        # population (a failed step counts in neither ``valid_count``
        # nor ``invalid_count``), so what they add to the census goes
        # back out: ``_off_the_census``.
        with self._off_the_census():
            if best:
                from .surface import SlipCircle
                best.sort(key=lambda t: t[0])
                for k in range(min(8, len(best))):
                    f0, cx, cy, r = best[k]
                    cur_f, cur = f0, (cx, cy, r)
                    span = max(0.15 * r, 1.0)
                    for _it in range(120):
                        step = span * (1.0 - _it / 120.0)
                        tcx = cur[0] + self.rng.uniform(-step, step)
                        tcy = cur[1] + self.rng.uniform(-step, step)
                        tr = cur[2] + self.rng.uniform(-step, step)
                        if tangent is not None:
                            # v0.1.555 (D483) -- the step stays on the
                            # constraint: the radius is the distance from
                            # the moved centre to the tangent line. A free
                            # step lands within the focus tolerance almost
                            # never, so the walk went nowhere.
                            tr = self._distance_to_line(tcx, tcy, tangent)
                        if tr <= 0:
                            continue
                        if self._focus_rejects_circle(tcx, tcy, tr):
                            # The refinement walk has to respect the focus too,
                            # or the search would step off it after finding a
                            # focused minimum and report the escape.
                            #
                            # v0.1.187 — NOT counted in ``focus_rejected``, and
                            # this walk is not counted in ``attempts`` either.
                            # A step of a walk is not a member of the
                            # population: counting it would make the effort of
                            # a run depend on how many minima happened to be
                            # worth refining, and the excess this loop already
                            # produces is what ``test_acads_validation_v178``
                            # fixes as its own thing.
                            continue
                        sc = SlipCircle(centre_x=tcx, centre_y=tcy, radius=tr)
                        res = self.evaluate_circle(project, sc)
                        if res is None or not res.is_valid:
                            continue
                        if not (0.2 <= res.fos <= 100.0):
                            continue
                        self._keep(result, res)
                        # v0.1.237 (D87) — where the walk goes depends on the
                        # factors, so another sample walks elsewhere.
                        result.steered.append(res)
                        result.valid_count += 1
                        if self.score(res) < cur_f:
                            cur_f = self.score(res)
                            cur = (tcx, tcy, tr)

        if self.progress_cb:
            self.progress_cb(self.num_surfaces, self.num_surfaces)
        return result

    @staticmethod
    def _circle_from_point_tangent_point(x1, y1, tangent_angle,
                                         x2, y2, to_right):
        """Determine the circle passing through (x1,y1) and (x2,y2) whose
        tangent at (x1,y1) has the given inclination ``tangent_angle``
        (radians from +x axis).

        Geometry: the centre lies on the line through (x1,y1)
        perpendicular to the tangent direction, AND on the perpendicular
        bisector of the chord (x1,y1)-(x2,y2). Intersect the two.

        Returns (cx, cy, radius) or None if degenerate / centre below
        the surface.
        """
        # Normal to the tangent at point 1 (perpendicular direction)
        # tangent unit vector:
        tx, ty = math.cos(tangent_angle), math.sin(tangent_angle)
        # normal direction (rotate 90°): (-ty, tx)
        nx, ny = -ty, tx
        # Line 1: P1 + s*(nx,ny)  → centre is somewhere on this line.
        # Line 2: perpendicular bisector of P1-P2.
        mx, my = 0.5 * (x1 + x2), 0.5 * (y1 + y2)
        # chord direction
        cdx, cdy = x2 - x1, y2 - y1
        # bisector direction (perp to chord): (-cdy, cdx)
        bx, by = -cdy, cdx
        # Solve P1 + s*(nx,ny) = M + t*(bx,by)
        # → s*nx - t*bx = mx - x1 ; s*ny - t*by = my - y1
        det = nx * (-by) - (-bx) * ny
        if abs(det) < 1e-12:
            return None
        rhs_x = mx - x1
        rhs_y = my - y1
        s = (rhs_x * (-by) - (-bx) * rhs_y) / det
        cx = x1 + s * nx
        cy = y1 + s * ny
        radius = math.hypot(cx - x1, cy - y1)
        # The centre must be ABOVE the surface points for a valid
        # slip circle (concave-up arc daylighting on the slope).
        if cy < max(y1, y2):
            return None
        return (cx, cy, radius)

    # ------------------------------------------------------------------
    def _focus_tangent_line(self):
        """The line of the Focus Tangent, as two points, or None.

        v0.1.555 (D483). Only when exactly ONE enabled, well-formed Focus
        Tangent is defined: the reference allows one focus object per
        circular search, and with two tangents no circle through two
        random points satisfies both, so that case keeps the filter.
        """
        from .focus import FocusKind
        if not SLOPE_TANGENT_GENERATES:
            return None
        lines = [fo for fo in (self.focus_objects or ())
                 if fo.enabled and fo.valid and fo.kind == FocusKind.TANGENT]
        if len(lines) != 1:
            return None
        (ax, ay), (bx, by) = lines[0].points[0], lines[0].points[1]
        if math.hypot(bx - ax, by - ay) <= 0.0:
            return None
        return ((float(ax), float(ay)), (float(bx), float(by)))

    @staticmethod
    def _distance_to_line(x, y, line) -> float:
        """Distance from ``(x, y)`` to the INFINITE line through ``line``'s
        two points: the reference extends the drawn tangent segment."""
        (ax, ay), (bx, by) = line
        dx, dy = bx - ax, by - ay
        return abs((x - ax) * dy - (y - ay) * dx) / math.hypot(dx, dy)

    @staticmethod
    def _circle_two_points_tangent_line(x1, y1, x2, y2, line):
        """The slip circle through (x1, y1) and (x2, y2) TANGENT to the
        infinite line through ``line`` (Apollonius' PPL problem), or None.

        v0.1.555 (D483). The reference: with a Focus Object the Slope
        Search does not use the Initial Angle at Toe to generate surfaces,
        and a Focus Tangent generates circles "tangent to the infinite line
        which contains the line segment you have drawn". So the two random
        ground points and the tangency define the circle.

        The centre lies on the perpendicular bisector of the chord,
        ``C(t) = M + t u``, at distance ``r(t) = sqrt(h^2 + t^2)`` from
        both points (``h`` the half chord). Tangency is ``s(C) = r``, with
        ``s`` the signed distance to the line, positive on the side of the
        points, which is linear in t: ``s(C) = a + b t``. Squaring gives

            (b^2 - 1) t^2 + 2 a b t + (a^2 - h^2) = 0,

        with up to two roots. Kept: the centre on the points' side, above
        both points (a concave-up slip circle, as the two-point rule
        above), and the touching point on the arc between the two ground
        points, that is, on the slip surface itself. If both roots
        qualify, the smaller circle.
        """
        (ax, ay), (bx, by) = line
        ldx, ldy = bx - ax, by - ay
        ll = math.hypot(ldx, ldy)
        nx, ny = -ldy / ll, ldx / ll
        c0 = nx * ax + ny * ay
        s1 = nx * x1 + ny * y1 - c0
        s2 = nx * x2 + ny * y2 - c0
        if s1 * s2 <= 0.0:
            return None          # the line passes between the points
        if s1 < 0.0:
            nx, ny, c0, s1, s2 = -nx, -ny, -c0, -s1, -s2
        cdx, cdy = x2 - x1, y2 - y1
        chord = math.hypot(cdx, cdy)
        if chord <= 0.0:
            return None
        ux, uy = -cdy / chord, cdx / chord
        mx, my = 0.5 * (x1 + x2), 0.5 * (y1 + y2)
        h2 = 0.25 * chord * chord
        a = nx * mx + ny * my - c0
        b = nx * ux + ny * uy
        qa, qb, qc = b * b - 1.0, 2.0 * a * b, a * a - h2
        roots = []
        if abs(qa) <= 1e-12:
            if abs(qb) > 1e-300:
                roots.append(-qc / qb)
        else:
            disc = qb * qb - 4.0 * qa * qc
            if disc < 0.0:
                return None
            sq = math.sqrt(disc)
            roots.extend(((-qb - sq) / (2.0 * qa), (-qb + sq) / (2.0 * qa)))
        best = None
        lo_x, hi_x = min(x1, x2), max(x1, x2)
        for t in roots:
            r = math.sqrt(h2 + t * t)
            if a + b * t <= 0.0:
                continue
            cx, cy = mx + t * ux, my + t * uy
            if cy < max(y1, y2):
                continue
            tx, ty = cx - r * nx, cy - r * ny
            if not (ty < cy and lo_x <= tx <= hi_x):
                continue
            if best is None or r < best[2]:
                best = (cx, cy, r)
        return best


# ======================================================================
# v0.1.10 — Stub solver classes for the additional Search Methods.
#
# These currently delegate to GridSearch / SlopeSearch (or run a small
# random sweep) so the user can SELECT the method without crashing.
# Full implementations of Block/Path/SA/AutoRefine arrive in v0.2.x.
# ======================================================================
class AutoRefineSearch(BaseSearch):
    """Auto Refine Search (circular) — the reference's method.

    v0.1.17 — reimplemented to follow the documented algorithm,
    which iteratively narrows the search to the part of the slope that
    produces the lowest safety factors:

    1. The slope surface (between the Slope Limits) is divided into
       ``divisions`` divisions, measured ALONG the slope polyline.
    2. For each PAIR of divisions, ``circles_per_division`` circles are
       generated through the two division midpoints. The straight line
       joining the midpoints sets a MINIMUM tangent angle; vertical (90°)
       sets the MAXIMUM. The angular range is split equally (with a small
       offset) and a circle is fitted for each tangent angle.
    3. The FoS of each circle is computed and the FoS associated with
       each division is recorded — the description says the AVERAGE; see
       below for why it is the MINIMUM here.
    4. The ``next_iter_fraction`` (e.g. 0.5 = 50%) of divisions with the
       LOWEST factor are kept; the rest are discarded. The retained
       divisions form a new, narrowed slope polyline.
    5. Steps 1-4 repeat for ``iterations`` iterations (no convergence
       cut-off — the full count always runs).

    v0.1.150 (D65) — four readings of that text were corrected, each
    with a measurement on verification problem 14 (Arai and Tagyo 1985,
    published 1.409; the same circle solves to 1.408452 here):

    * the midpoint of a division is taken ON the slope, at half its arc
      length, not at the midpoint of the chord between its endpoints
      (which is off the ground wherever the division crosses a vertex);
    * the tangent sweep is the documented one, from the slope of the
      joining line to the vertical AT THE UPPER POINT, all
      ``circles_per_division`` of them valid, instead of a fixed band
      that lost three angles in ten to the "centre above both points"
      rule (4500 generated and 3300 analysed on problem 14; now 4500);
    * the retained divisions are the next search area AS THEY ARE, in
      contiguous runs, instead of the hull from the first to the last —
      which put back every discarded division between them and, on
      problem 14, made all ten iterations generate the same 450 circles.

    * a division is ranked by the LOWEST factor of the circles that end
      in it, not by their average. The average is a measure of centrality
      (it runs over the circles to every other division), and it was
      measured unable to move the search towards a minimum at the ends
      of the slope on any field, synthetic or real — see the comment in
      ``_run``. This is the one reading that departs from the text's
      wording, and it departs because the wording cannot do what the
      same text says the method does: narrow the search to the part of
      the slope that produces the lowest factors.

    Iteration 1 alone went from 1.437293 to 1.407564 on problem 14 (the
    first two readings); with the refinement the ten iterations reach
    1.405952, the midpoints converging on the toe and on the crest 8 m
    behind its edge. The other three Auto Refine problems of the bank
    moved from +0.45 %, +1.74 % and +1.25 % above their published values
    to +0.16 %, −0.12 % and +0.09 %. See tests/test_auto_refine_
    refinement_v1150.py and the changelog.
    """

    def __init__(
        self,
        method,
        divisions: int = 10,
        circles_per_division: int = 10,
        # 10 and not 5: it is what the reference's panel shows next to
        # "Number of Iterations", and matches the settings field the user
        # edits. A second settings field held 5 and it was the one the
        # runner read, so a model built by a script ran half the search it
        # declared (v0.1.103).
        iterations: int = 10,
        next_iter_fraction: float = 0.5,
        num_slices: int = 30,
        min_area: float = 0.5,
        progress_cb=None,
        # Back-compat (old signature used factor/radius_increment)
        **legacy_kwargs,
    ) -> None:
        super().__init__(
            method=method, num_slices=num_slices,
            **_base_kwargs(legacy_kwargs),
        )
        self.divisions = max(2, divisions)
        self.circles_per_division = max(1, circles_per_division)
        self.iterations = max(1, iterations)
        # next_iter_fraction may arrive as a percentage (50) or fraction
        # (0.5); normalise to a fraction.
        f = next_iter_fraction
        if f > 1.0:
            f = f / 100.0
        self.next_iter_fraction = min(0.95, max(0.1, f))
        self.min_area = min_area
        self.progress_cb = progress_cb

    # ------------------------------------------------------------------
    # How many circles a given panel of parameters generates. The interface
    # publishes this number BEFORE the run, so it has to be derivable from
    # the parameters alone — and it has to come from here, next to the loop
    # that generates them, because the one time it was computed a second
    # time somewhere else it was computed WRONG (defect D07c(c): the dialog
    # multiplied by the divisions where the loop walks their PAIRS, and
    # published 1000 for a search that generates 4500).
    # ------------------------------------------------------------------
    @staticmethod
    def surfaces_per_iteration(divisions: int,
                               circles_per_division: int) -> int:
        """Circles generated in ONE iteration of the search.

        ``C(d,2)·c`` and not ``d·c``: step 2 of the method generates
        circles between each PAIR of divisions, so the population grows
        with the SQUARE of the divisions — which is why a panel that looks
        modest is a quadratic amount of work.

        Clamped exactly as ``__init__`` clamps, so the number answers for
        the search that would actually be built from these parameters.
        """
        d = max(2, int(divisions))
        return math.comb(d, 2) * max(1, int(circles_per_division))

    def nominal_surfaces(self) -> int:
        return self.surfaces_generated(self.divisions,
                                       self.circles_per_division,
                                       self.iterations)

    @classmethod
    def surfaces_generated(cls, divisions: int, circles_per_division: int,
                           iterations: int) -> int:
        """Circles generated by a whole run.

        Every iteration divides the (narrowed) slope polyline into
        ``divisions`` divisions again, so the count per iteration does not
        change as the search refines — the search area shrinks, the
        population does not.

        This is what the search GENERATES, and it is an upper bound on
        what it ANALYSES: a pair whose chord is vertical, and a circle a
        focus object rejects, are skipped without ever reaching the
        solver. Until v0.1.150 the tangent sweep itself lost three angles
        in ten to the "centre above both points" rule — verification
        problem 14 (10/10/10) generated 4500 and analysed 3300; with the
        documented sweep (D65) it analyses all 4500. ``SearchResult
        .total_count`` is the analysed population and is the one the
        verification bank records; this is deliberately NOT called
        ``total_count`` for that reason.
        """
        return (cls.surfaces_per_iteration(divisions, circles_per_division)
                * max(1, int(iterations)))

    # ------------------------------------------------------------------
    def _evaluate_trial(self, project, circle):
        """The result for one generated circle. Here, the circle itself.

        A seam, not a convenience. The non-circular variant of this search
        is the SAME generation and the SAME refinement, and differs only in
        what reaches the solver — so subclassing at this one line is what
        keeps the circular answers identical to the digit. Anything else
        (a second copy of ``_run``, a flag inside the loop) would have the
        two variants drift apart the first time either is touched.
        """
        return self.evaluate_circle(project, circle)

    def _run(self, project) -> SearchResult:
        from ogr_core.geometry import BoundaryType
        from .surface import SlipCircle

        result = SearchResult(method_id=self.method.METHOD_ID,
                              objective=self.objective)

        ext = None
        for b in project.boundaries:
            if b.btype == BoundaryType.EXTERNAL:
                ext = b
                break
        if ext is None:
            return result
        top = PathSearch._ground_profile(ext.polyline.vertices)
        if len(top) < 2:
            return result

        # Initial slope polyline = ground profile within Slope Limits.
        #
        # v0.1.92 — the clip INTERPOLATES the limit abscissae, as
        # GridSearch._slope_surface has done since v0.1.88. It used to keep
        # the vertices whose x fell between the limits, which throws away the
        # segment a limit cuts through: a limit that is not itself a vertex
        # produced no point at all, and the polyline this search starts from
        # ended at the last vertex strictly inside instead of at the limit.
        #
        # v0.1.88 reported this and did NOT fix it, because there was no
        # measurement saying where the limits belong. There is now: two
        # models run with the limits moved inward to abscissae that are not
        # vertices show the surface reaching exactly to the limit POINTS, to
        # 5e-14. See tests/test_grid_radius_rule_v188.py.
        poly_pts = list(top)
        if self.slope_limits is not None and len(top) >= 2:
            x0, x1 = sorted(self.slope_limits)
            x0 = max(x0, top[0].x)
            x1 = min(x1, top[-1].x)
            span = max(top[-1].x - top[0].x, 1e-300)
            tol = 1e-9 * span            # relative, never absolute
            if x1 - x0 > tol:
                y0 = PathSearch._interpolate_top_y(top, x0)
                y1 = PathSearch._interpolate_top_y(top, x1)
                if y0 is not None and y1 is not None:
                    from ogr_core.geometry import Vertex as _V
                    poly_pts = ([_V(x0, y0)]
                                + [v for v in top if x0 + tol < v.x < x1 - tol]
                                + [_V(x1, y1)])
        if len(poly_pts) < 2:
            poly_pts = list(top)

        # v0.1.150 (D65) — the search area is a LIST of slope pieces, not
        # one polyline. It starts as one piece (the clipped ground) and
        # after each iteration it is the retained divisions themselves,
        # grouped into contiguous runs. Until now the narrowed polyline was
        # the contiguous HULL from the first retained division to the last,
        # which re-admits every discarded division lying between them — the
        # opposite of "discarded from the analysis". Measured on
        # verification problem 14: the five lowest-average divisions were
        # {0, 1, 2, 8, 9} in all ten iterations (the flat ground at both
        # ends, where the deep circles daylight), the hull of that set is
        # the whole slope, the ten midpoints never moved, and the ten
        # iterations generated the same 450 circles ten times. Problem 16
        # behaved identically; 17 froze from iteration 2. "Number of
        # Iterations" was a setting that did nothing (rule 7).
        pieces = [list(poly_pts)]

        total_iter = self.iterations
        for it in range(total_iter):
            if self.progress_cb:
                self.progress_cb(it, total_iter)
            # Divide the search area into ``divisions`` divisions along its
            # arc length, shared among the pieces in proportion to their
            # length so the count per iteration — and with it C(d,2)·c,
            # the number the interface publishes (D07c) — never changes.
            lengths = [self._arc_length(pc) for pc in pieces]
            counts = self._allocate_divisions(lengths, self.divisions)
            # Each division: (piece index, s_start, s_end) and its midpoint
            # ON the slope polyline, at half its arc length. v0.1.150: it
            # used to be the midpoint of the chord between the division's
            # endpoints, which is off the ground wherever the division
            # crosses a vertex — on problem 14 the division holding the toe
            # had its "midpoint" at (17.71, 16.00), a metre above the
            # ground at (18, 15), and the circles fitted through it
            # daylighted wherever they happened to cut the slope. The
            # reference generates circles between the midpoints of the
            # divisions of the SLOPE, and a division is a piece of slope.
            divs = []
            mids = []
            for k, pc in enumerate(pieces):
                n = counts[k]
                L = lengths[k]
                for m in range(n):
                    s0 = L * m / n
                    s1 = L * (m + 1) / n
                    mid = self._point_along(pc, 0.5 * (s0 + s1))
                    divs.append((k, s0, s1))
                    mids.append(mid)
            n_div = len(mids)

            # For each PAIR of divisions (i<j) generate circles and
            # accumulate the FoS into BOTH divisions' running averages.
            div_fos_cnt = [0] * n_div
            div_fos_min = [float("inf")] * n_div
            ncpd = self.circles_per_division

            for i in range(n_div):
                for j in range(i + 1, n_div):
                    p1 = mids[i]
                    p2 = mids[j]
                    # v0.1.150 — the documented sweep: the tangent at the
                    # UPPER point runs from the slope of the line joining
                    # the two midpoints (a flat circle) to the vertical
                    # (the centre level with the upper point), split into
                    # equal steps with a small offset at both ends. In
                    # terms of the half central angle θ — the angle between
                    # tangent and chord, Euclid III.32 — that is
                    # θ ∈ (0, 90° − |chord slope|), and its upper end is
                    # exactly the "centre above both points" condition the
                    # old construction enforced after the fact.
                    #
                    # It used to sweep θ over a FIXED (2°, 88°) whatever the
                    # chord did, and reject afterwards whatever fell beyond
                    # the vertical: on problem 14's winning pair (chord at
                    # 27°) three of the ten angles died every time, the
                    # seven survivors were 9.6° apart where the documented
                    # sweep places all ten 6.3° apart, and that is the
                    # whole of "4500 generated, 3300 analysed" (D07c).
                    chord = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
                    theta_max = (0.5 * math.pi
                                 - abs(math.atan2(p2[1] - p1[1],
                                                  p2[0] - p1[0])))
                    eps = self._SWEEP_OFFSET
                    # Counted BEFORE anything can fail: ``attempts`` is
                    # the generation attempts made, and it is what the
                    # interface publishes before the run
                    # (``surfaces_generated``). Counting a candidate only
                    # once it survives would make the published number
                    # unverifiable against any real run, which is how the
                    # dialog drifted in the first place.
                    result.attempts += ncpd
                    if chord <= 1e-12 or theta_max <= 2.0 * eps:
                        # A vertical chord (two midpoints on a wall) has
                        # no room between "flat" and "vertical".
                        continue
                    for c in range(ncpd):
                        if ncpd > 1:
                            theta = eps + (theta_max - 2.0 * eps) * c / (ncpd - 1)
                        else:
                            theta = 0.5 * theta_max
                        circle = self._circle_through_two_points_half_angle(
                            p1[0], p1[1], p2[0], p2[1], theta)
                        if circle is None:
                            continue
                        cx, cy, r = circle
                        if self._focus_rejects_circle(cx, cy, r):
                            # v0.1.129 — asked HERE, on the circle, and not
                            # inside ``_evaluate_trial``, for two reasons.
                            # It skips instead of counting, as every other
                            # focus rejection does; and the non-circular
                            # variant subclasses that seam, so a candidate
                            # would be judged on the chords it is about to
                            # become rather than on the circle the search
                            # generated. Defect D33.
                            # v0.1.187 — counted here and NOT subtracted
                            # from ``attempts``, which is already ``+=
                            # ncpd`` before anything can fail. In this
                            # search the subtraction would be ambiguous: a
                            # circle that could not be BUILT leaves the
                            # loop the same silent way, so only a counter
                            # of its own tells the two apart. D160.
                            result.focus_rejected += 1
                            continue
                        sc = SlipCircle(centre_x=cx, centre_y=cy, radius=r)
                        res = self._evaluate_trial(project, sc)
                        if res is None or not res.is_valid:
                            result.invalid_count += 1
                            continue
                        if not (0.2 <= res.fos <= 100.0):
                            result.invalid_count += 1
                            continue
                        self._keep(result, res)
                        result.valid_count += 1
                        sc_val = self.score(res)
                        for d in (i, j):
                            div_fos_cnt[d] += 1
                            if sc_val < div_fos_min[d]:
                                div_fos_min[d] = sc_val

            # Rank the divisions by the LOWEST factor of the circles that
            # end in each, and keep the lowest fraction.
            #
            # v0.1.150 — the description says "average", and the average
            # was measured to be a measure of CENTRALITY, not of where the
            # low factors are: a division's average runs over its circles
            # to every other division, so on any field it is lowest for
            # the divisions in the middle of the slope. On a synthetic
            # quadratic field with its minimum at the two ends the average
            # ranked the central divisions first (18.7 at mid-slope against
            # 23.2 at the end holding the minimum) and six iterations
            # refined nothing; on problem 14 it retained the far flat
            # ground, whose shallow circles do not slide and drop out of
            # the average, and the area drifted outward until nothing in
            # it was a mechanism. The minimum converges on that field
            # (1.50, 1.031, 1.0005 at 1, 3 and 6 iterations) and on all
            # four Auto Refine problems of the verification bank; see the
            # tests of v0.1.150.
            div_avg = []
            for d in range(n_div):
                if div_fos_cnt[d] > 0:
                    div_avg.append((div_fos_min[d], d))
                else:
                    div_avg.append((float("inf"), d))
            div_avg.sort(key=lambda t: t[0])
            n_keep = max(1, int(round(n_div * self.next_iter_fraction)))
            keep_idx = sorted(d for _f, d in div_avg[:n_keep])
            if not math.isfinite(div_avg[0][0]):
                # Not one valid circle this iteration: there is nothing to
                # rank, and ranking ties at infinity by index would narrow
                # the area onto whichever divisions come first. The area
                # stays as it is; the remaining iterations repeat it.
                continue

            # The retained divisions ARE the next search area. Adjacent
            # retained divisions of the same piece merge into one run;
            # anything between two runs was discarded and stays discarded.
            # The sub-polylines keep the ground's own vertices, so a
            # narrowed area is still the slope and not a chord across it.
            runs = []
            for d in keep_idx:
                k, s0, s1 = divs[d]
                tol = 1e-9 * max(lengths[k], 1e-300)
                if runs and runs[-1][0] == k and abs(runs[-1][2] - s0) <= tol:
                    runs[-1] = (k, runs[-1][1], s1)
                else:
                    runs.append((k, s0, s1))
            new_pieces = [self._sub_polyline(pieces[k], s0, s1)
                          for k, s0, s1 in runs]
            new_pieces = [pc for pc in new_pieces if len(pc) >= 2]
            if new_pieces:
                pieces = new_pieces

        if self.progress_cb:
            self.progress_cb(total_iter, total_iter)
        return result

    # ------------------------------------------------------------------
    # The "small offset" the reference applies at both ends of the sweep,
    # so that neither the flat circle (infinite radius) nor the one with
    # its centre exactly above the upper point is generated. The reference
    # gives no value; 1° is this implementation's choice, stated here so
    # that it is a choice and not an accident.
    _SWEEP_OFFSET = math.radians(1.0)

    @staticmethod
    def _arc_length(pts) -> float:
        return sum(math.hypot(b.x - a.x, b.y - a.y)
                   for a, b in zip(pts[:-1], pts[1:]))

    @staticmethod
    def _point_along(pts, s: float):
        """The point at arc length ``s`` along the polyline, as (x, y)."""
        acc = 0.0
        for a, b in zip(pts[:-1], pts[1:]):
            d = math.hypot(b.x - a.x, b.y - a.y)
            if acc + d >= s - 1e-12 * max(d, 1.0):
                f = (s - acc) / d if d > 1e-300 else 0.0
                f = min(1.0, max(0.0, f))
                return (a.x + f * (b.x - a.x), a.y + f * (b.y - a.y))
            acc += d
        return (pts[-1].x, pts[-1].y)

    @classmethod
    def _sub_polyline(cls, pts, s0: float, s1: float):
        """The piece of the polyline between arc lengths ``s0`` and ``s1``,
        with the ground's own vertices kept in between."""
        from ogr_core.geometry import Vertex
        total = cls._arc_length(pts)
        tol = 1e-9 * max(total, 1e-300)
        x0, y0 = cls._point_along(pts, s0)
        x1, y1 = cls._point_along(pts, s1)
        out = [Vertex(x0, y0)]
        acc = 0.0
        for a, b in zip(pts[:-1], pts[1:]):
            acc += math.hypot(b.x - a.x, b.y - a.y)
            if s0 + tol < acc < s1 - tol:
                out.append(Vertex(b.x, b.y))
        out.append(Vertex(x1, y1))
        return out

    @staticmethod
    def _allocate_divisions(lengths, total: int):
        """Share ``total`` divisions among pieces in proportion to length.

        Largest-remainder apportionment with a floor of one per piece, so
        a short retained run is still searched and the sum is exactly
        ``total`` — the count the interface published.
        """
        n = len(lengths)
        if n == 0:
            return []
        L = sum(lengths)
        if L <= 0.0:
            base = [total // n] * n
            for k in range(total - sum(base)):
                base[k] += 1
            return base
        quota = [total * lk / L for lk in lengths]
        counts = [max(1, int(math.floor(q))) for q in quota]
        rest = total - sum(counts)
        order = sorted(range(n), key=lambda k: quota[k] - math.floor(quota[k]),
                       reverse=True)
        k = 0
        while rest > 0:
            counts[order[k % n]] += 1
            rest -= 1
            k += 1
        # Only reachable when the floor of one per piece overshoots: take
        # back from the largest counts, never below one.
        k = 0
        by_size = sorted(range(n), key=lambda i: counts[i], reverse=True)
        while rest < 0 and any(c > 1 for c in counts):
            i = by_size[k % n]
            if counts[i] > 1:
                counts[i] -= 1
                rest += 1
            k += 1
        return counts

    @staticmethod
    def _circle_through_two_points_half_angle(x1, y1, x2, y2, theta):
        """Circle through two points with half central angle ``theta``.

        ``theta`` is the angle between the chord and the tangent at either
        endpoint (Euclid, Elements III.32), so the radius is
        ``chord / (2 sin θ)``; the centre is placed on the upper side of
        the chord, which is where a concave-up slip arc keeps it.
        Returns (cx, cy, r) or None.
        """
        dx = x2 - x1
        dy = y2 - y1
        chord = math.hypot(dx, dy)
        s = math.sin(theta)
        if chord <= 1e-300 or s <= 1e-12:
            return None
        r = chord / (2.0 * s)
        h = chord / (2.0 * math.tan(theta))     # centre to chord midpoint
        nx, ny = -dy / chord, dx / chord          # unit normal
        if ny < 0.0:                              # upward side
            nx, ny = -nx, -ny
        cx = 0.5 * (x1 + x2) + h * nx
        cy = 0.5 * (y1 + y2) + h * ny
        return (cx, cy, r)

    @staticmethod
    def _circle_through_two_points_tangent(x1, y1, x2, y2, tangent_angle):
        """Circle passing through two division-midpoints, with the given
        initial tangent angle at the first point.

        For Auto Refine, the tangent direction at the lower point plus
        the requirement to pass through the upper point defines the
        circle. The centre lies on the normal to the tangent at point 1,
        at the distance where it is equidistant from point 2. The centre
        must be ABOVE both points (concave-up daylighting arc).
        Returns (cx, cy, r) or None.
        """
        # Normal direction at point 1 (perpendicular to tangent)
        tx, ty = math.cos(tangent_angle), math.sin(tangent_angle)
        nx, ny = -ty, tx  # rotate +90°
        # Centre = P1 + s·(nx,ny). Solve |C - P2| = |C - P1| = r.
        # |C-P1|² = s²;  |C-P2|² = (P1+s·n - P2)² = s²
        # Expand: (P1-P2)² + 2 s n·(P1-P2) = 0  → s = -(P1-P2)²/(2 n·(P1-P2))
        dx1 = x1 - x2
        dy1 = y1 - y2
        denom = 2.0 * (nx * dx1 + ny * dy1)
        if abs(denom) < 1e-12:
            return None
        s = -(dx1 * dx1 + dy1 * dy1) / denom
        cx = x1 + s * nx
        cy = y1 + s * ny
        r = math.hypot(cx - x1, cy - y1)
        if r <= 1e-6:
            return None
        # Centre must be above both points (valid slip arc)
        if cy < max(y1, y2):
            # try the mirrored normal
            nx, ny = ty, -tx
            denom = 2.0 * (nx * dx1 + ny * dy1)
            if abs(denom) < 1e-12:
                return None
            s = -(dx1 * dx1 + dy1 * dy1) / denom
            cx = x1 + s * nx
            cy = y1 + s * ny
            r = math.hypot(cx - x1, cy - y1)
            if cy < max(y1, y2):
                return None
        return (cx, cy, r)


class AutoRefineNonCircularSearch(AutoRefineSearch):
    """Auto Refine Search (non-circular) — the documented variant.

    v0.1.128, defect D32. The setting ``auto_refine_num_vertices_along
    _surface`` and the membership of AUTO_REFINE in the non-circular
    family had both existed since v0.1.10, and the search behind them had
    not: ``build_search`` never looked at the surface type, so a model
    declaring Non-Circular + Auto Refine saved without complaint, opened
    without complaint and came back with CIRCLES. Rule 7, in the form
    that costs most — a search declared non-circular whose answer equals
    the circular one reads as agreement between the two families, which
    is the very conclusion a verification bank exists to be able to draw.

    The reference documents the method and nothing here was invented:

    1. Circles are generated exactly as the circular Auto Refine
       generates them — same divisions, same pairs, same tangent sweep.
    2. Each circle is converted into a piece-wise linear surface by
       sub-dividing its arc into approximately equal divisions, joining
       the resulting ``num_vertices`` vertices with straight segments,
       and THE FACTOR OF SAFETY IS COMPUTED ON THAT POLYLINE — not on
       the circle it came from.
    3. The refinement (average factor per division, keep the lowest
       fraction, narrow the polyline) proceeds unchanged.
    4. An optimisation search is applied afterwards, and it is ON by
       default for this method: see ``optimize_enabled_for``. Once
       optimised the vertices are no longer bound to any circle, so the
       final surface can carry more vertices than were asked for here.

    **How the answer relates to the circle it came from, measured rather
    than reasoned.** The tempting argument — the chords of a concave-up
    arc lie above it, so a coarse conversion is a shallower surface and
    must read higher — predicts a SIGN, and the sign is not a property of
    the conversion. Bishop against the same arc gives +5.24 % at 4
    vertices falling to +0.30 % on the test slope of
    ``tests/test_auto_refine_noncircular_v1128.py``, and -2.64 % rising
    to -2.56 % on verification problem 77. Opposite directions, and
    neither one settles on zero.

    What does not settle is the moment axis, not the discretisation: a
    polyline has no centre of rotation, the axis built for it is not the
    generating circle's centre, and a moment-only method is entitled to
    notice (anomaly D47, measured in ``moment_axis``). Spencer satisfies
    force AND moment equilibrium, so its answer cannot depend on that
    point, and it converges properly: +0.2920 %, +0.0472 %, +0.0151 %,
    +0.0096 % at 8, 16, 32 and 64 vertices — close to the factor of four
    per doubling an inscribed polygon owes its arc.

    So the count is worth spending and 12 is a fair default, but what a
    coarser one costs is model-dependent in size and in direction, and
    only a complete-equilibrium method can be asked how much of the
    difference is the surface.

    **What the optimisation has to do here, measured (v0.1.264, D250).**
    Every surface this search analyses is a polygon inscribed in a circle,
    so none of them can have a kink. That is the documented method, not a
    shortfall of this one, and it matters wherever the critical mechanism
    IS a kink: on the reference's Generalized Anisotropic tutorial
    (Bishop, 25 slices, a bedding direction within 10 degrees of
    horizontal) the published surface is "a section of sub-horizontal slip
    connected to the surface by a steep incline", 1.268. The search alone
    reaches 1.4379, and not one of its 2875 polygons comes below 1.40: the
    whole way down belongs to Optimize Surfaces.

    The Monte Carlo walk does not make it: 1.3069 to 1.3524 over six
    seeds. It lengthens the run along the bedding but leaves the ramp at
    about 36 degrees, spread over six or seven nearly collinear segments.
    Steepening a straight ramp one vertex at a time passes through a
    concave kink, and the default ceiling of 5 degrees forbids it: with
    45 the same walk gives 1.2687 to 1.3059. Freeing the ends (1.3104 to
    1.3385), exploring all vertices (1.3265) and doubling the vertices
    (1.3258) do not change the basin. Surface Altering, which moves the
    whole surface at once, reaches 1.2691 from the same start (+0.09 %),
    and 1.2609 to 1.2784 from four others.

    The default technique stays Monte Carlo all the same: by the owner's
    decision of 2026-10-05 no model moves unless Surface Altering is
    chosen, and the tutorial's own figure predates Surface Altering, so
    its 1.268 came from a random walk whose rules the reference does not
    publish. See ``tests/test_auto_refine_noncircular_family_v1264.py``.
    """

    def __init__(self, method, num_vertices: int = 12, **kwargs) -> None:
        super().__init__(method=method, **kwargs)
        # 3 is the floor a polyline needs to bend at all; below it the
        # "surface" is a single chord and the search is not the one the
        # user asked for.
        self.num_vertices = max(3, int(num_vertices))

    # ------------------------------------------------------------------
    def _run(self, project) -> SearchResult:
        """The circular run, plus the one thing it fails at silently.

        A polyline of N vertices has N-1 straight segments, every vertex
        is a mandatory slice boundary, and ``_slice_bounds`` refuses a
        surface whole when the segments outnumber the slices. So a vertex
        count that looks merely ambitious returns NO surfaces at all
        rather than a coarser answer, and the user has asked for a number
        the analysis silently cannot honour — which is the very shape of
        defect this search was written to close.

        ``settings_warnings`` states the part that can be predicted
        (N-1 > slices refuses every surface). It cannot state the rest,
        and the rest is the dangerous half: material boundaries and the
        water table are mandatory cuts too and they differ PER SURFACE,
        so the search does not fail cleanly — it quietly analyses the
        surfaces that cross few layers and drops the ones that cross
        many. Measured on verification problem 77 at 30 slices: 12
        vertices evaluate 69 surfaces, 30 vertices evaluate 40, and
        nothing said that 29 had gone. That is a biased search reported
        as a complete one, so the count is observed here and stated.
        """
        # v0.1.135 — the counting moved to ``_best_of_masses``, the one
        # door every search reaches the slicer through, and the wording
        # stayed here as ``_unsliceable_note``. This search is the only
        # one that can name the cause exactly, because it CHOSE the vertex
        # count; the others get the general wording.
        return super()._run(project)

    # ------------------------------------------------------------------
    def _unsliceable_note(self, result) -> list[str]:
        """The general note, said in terms of the control that caused it."""
        n = getattr(self, "_unsliceable", 0)
        total = n + getattr(result, "valid_count", 0)
        return [_snote(SN.UNSLICEABLE_CIRCLE, n=n, total=total,
                       vertices=int(self.num_vertices),
                       segments=int(self.num_vertices - 1),
                       num_slices=int(self.num_slices))]

    # ------------------------------------------------------------------
    def _evaluate_trial(self, project, circle):
        """The factor of safety of the POLYLINE this circle converts to.

        ``_candidate_surfaces`` does the whole geometric resolution and
        spends no solver on it: it returns each sliding mass of the
        circle with its endpoints resolved, its reverse curvature
        treated, the user's tension crack applied, the composite clipping
        done and containment already judged. That is exactly the step
        this method needs, and it is why the non-circular variant costs
        the same as the circular one — one analysis per mass, not two.

        Every mass is walked and the worst kept, for the reason v0.1.84
        records on ``evaluate_circle``: a circle crossing the ground more
        than twice defines several disjoint masses and the first from the
        left is not necessarily the critical one.

        A mass that is NOT a plain circle passes through unconverted.
        With Composite Surfaces on, a clipped mass is part arc and part
        model floor, and the reference describes the conversion of a
        CIRCLE only — inventing a rule for the composite case is exactly
        what this project's contract forbids. It is still analysed, as
        the composite surface it is.
        """
        polys = []
        for mass in self._candidate_surfaces(project, circle):
            if not isinstance(mass, SlipCircle):
                polys.append(mass)
                continue
            poly = self._arc_polyline(mass, self.num_vertices)
            if poly is None:
                continue
            self._pin_ends_to_ground(project, poly)
            # The chords sit above the arc, so a mass whose ARC stayed
            # inside the soil can still have a chord break the surface
            # near an endpoint where the ground curves away. That is the
            # containment rule polylines were given in v0.1.126 (D48),
            # and it is judged here on the surface actually analysed.
            if self._leaves_soil(project, poly):
                continue
            polys.append(poly)
        if not polys:
            return None
        best = self._best_of_masses(project, polys)
        # v0.1.135 — the increment that used to sit here is gone: it
        # counted "the whole trial produced nothing", which is one step
        # coarser than the slicer refusal it claimed to measure, and
        # ``_best_of_masses`` now counts the refusal itself.
        return best

    @staticmethod
    def _pin_ends_to_ground(project, poly):
        """Both ends of the converted polyline ON the ground, x and y.

        v0.1.258 (D244). ``_arc_polyline`` pins the ends' x to the resolved
        chord and keeps the ARC's height there, and a root-finder's error
        near a vertical tangent can leave that height a little below the
        ground: the slicer, which now refuses a polyline with an end inside
        the soil, would throw the trial away. The ground's own height at the
        same x is what the end is. An end at a tension crack is below the
        ground on purpose and is left alone. Only with
        ``slicer.END_ON_GROUND`` on, so the switch gives back the old
        engine whole.
        """
        from ogr_core.geometry import Vertex, envelope_y_at, ground_surface
        from . import slicer as _slicer

        if not _slicer.END_ON_GROUND:
            return poly
        ext = project.external_boundary()
        verts = poly.polyline.vertices
        if ext is None or len(verts) < 2:
            return poly
        ground = ground_surface(ext)
        tol = 1e-6 * (verts[-1].x - verts[0].x)
        for k, side in ((0, 1), (len(verts) - 1, -1)):
            v = verts[k]
            if _slicer._end_is_a_crack(poly, v.x, tol):
                continue
            y = envelope_y_at(ground, v.x, side=side)
            if y is None:
                y = envelope_y_at(ground, v.x)
            if y is not None:
                verts[k] = Vertex(v.x, y)
        return poly

    # ------------------------------------------------------------------
    @staticmethod
    def _arc_polyline(circle: SlipCircle, n_vertices: int):
        """``n_vertices`` points on the arc, at equal central angles.

        ``n_vertices`` vertices make ``n_vertices - 1`` segments, which is
        the reference's own counting: "if the Number of vertices = 4, a
        circle will be converted into a piecewise linear surface with 3
        segments".

        Equal CENTRAL ANGLE and not equal x, because on a circle equal
        angle is equal arc length, and "sub-dividing the circular arc
        into approximately equal divisions" is what the conversion is
        defined to be. The difference is not cosmetic: near the
        daylighting ends the arc is steep, and equal-x spacing puts its
        longest chords exactly there, where the surface departs most from
        the circle it claims to approximate.

        ``BaseSearch._as_optimisable`` is NOT reused, for three reasons
        that each disqualify it on their own: it requires a circle whose
        endpoints are already resolved, it samples equal x, and it
        returns n+1 points for an argument of n. Changing it to fit here
        would move the Particle Swarm's multimodal answers, which is a
        different search and six models of the reference bank.

        Returns None if the circle is not resolved onto a chord.
        """
        from ogr_core.geometry import Polyline, Vertex
        from .surface import SlipSurface

        x0, x1 = circle.x_left, circle.x_right
        if x0 is None or x1 is None or not (x1 > x0):
            return None
        cx, cy, r = circle.centre_x, circle.centre_y, circle.radius
        if r <= 0.0:
            return None

        def _theta(x):
            """The angle of the LOWER arc point at ``x``.

            Both endpoints lie below the centre, so theta runs in
            (-pi, 0) and increases monotonically with x along the lower
            arc. No wrap-around to unfold, which is the whole reason the
            interpolation below can be a straight lerp.
            """
            d = r * r - (x - cx) ** 2
            if d < 0.0:
                d = 0.0                 # a rounding-width overshoot at
                # the very ends of the chord, not a geometry error
            return math.atan2(-math.sqrt(d), x - cx)

        th0, th1 = _theta(x0), _theta(x1)
        n = max(3, int(n_vertices))
        pts = []
        for i in range(n):
            th = th0 + (th1 - th0) * i / (n - 1)
            pts.append(Vertex(cx + r * math.cos(th), cy + r * math.sin(th)))
        # The ends are pinned to the resolved chord rather than left to
        # the trigonometry: they are where the surface daylights, and a
        # rounding-width drift there is what puts a first or last slice
        # above its own ground.
        pts[0] = Vertex(x0, cy + r * math.sin(th0))
        pts[-1] = Vertex(x1, cy + r * math.sin(th1))

        surface = SlipSurface(polyline=Polyline(vertices=pts, closed=False))
        # The crack travels with the surface: it moved an endpoint of the
        # mass, and the polyline that replaces it describes the same
        # mechanism or it describes nothing.
        surface.tension_cracks = list(
            getattr(circle, "tension_cracks", []) or [])
        surface.tension_crack_wall = getattr(
            circle, "tension_crack_wall", None)
        return surface


#: v0.1.257 (D238) — the Block Search projection leaves the soil at the
#: exact crossing of its ray with the ground (``ogr_core.geometry.
#: ray_ground_exit``) instead of marching along the ray in absolute steps of
#: 0.5. Off, the old march comes back whole: the step, its absolute margins
#: of ±1.0, the point of the STEP instead of the crossing, the first-step
#: return that took the start's x with the ground under the step, and the
#: x-sort plus 1e-3 de-duplication of the two ends with the chain points.
#: A module switch so the verification bank can attribute what it moves.
BLOCK_EXACT_EXIT = True

#: The distance within which a block point counts as ON the ground, as a
#: fraction of the model's bounding-box diagonal (AGENTS.md: geometric
#: tolerances are relative to the model). It is the same fraction the slicer
#: grid uses (``slicer._model_grid_tol``).
BLOCK_ON_GROUND_REL = 1e-6

#: v0.1.259 (D257) — the point a Block Search object gives a trial surface
#: is thrown away when it lies above the ground, and "above" used to mean
#: by more than 1e-6 in the model's own units: a millimetre model and the
#: same model in metres did not throw the same candidates (AGENTS.md:
#: geometric tolerances relative to the model). It now means by more than
#: ``BLOCK_ON_GROUND_REL`` of the model's diagonal, the tolerance D238 set
#: for the same question at the start of a projection. Off, the old
#: absolute 1e-6 comes back. A module switch so the verification bank can
#: attribute what it moves.
BLOCK_CHAIN_GUARD_RELATIVE = True


class BlockSearch(BaseSearch):
    """Block Search (non-circular) — the reference's method.

    v0.1.17 — reimplemented to follow the documented algorithm.
    The sliding mass is treated as active / central / passive "blocks".

    Method (per the reference's documentation):
      1. Every Block Search object the user draws gives each trial surface
         its vertices (v0.1.232, D109 — the kinds are defined in
         ``ogr_core.geometry.block_object``):

         * a **Window** gives one vertex, at random inside it;
         * a **Line** gives one vertex, at random along it — the surface
           does NOT follow the line;
         * a **Point** gives itself, with no random number;
         * a **Polyline** gives TWO points along it, each generated as its
           side says (anywhere, on the end segment, or at the end vertex),
           AND every vertex of the polyline between them: the surface is
           constrained to follow the polyline between its two points.

         Until v0.1.232 every kind gave one point, so the Polyline did not
         exist and a surface could not run along a weak layer — the flat
         that verification problem 75 publishes was unreachable by
         construction.

         The reference REQUIRES the user to draw at least one object; in
         their absence OGR tiles an implicit block region with
         ``num_groups`` vertical windows and samples one point in each.
         That fallback is ours, not the reference's, and it is worth saying
         so: an unguided random search over N free vertices is not the
         same thing as N windows placed by someone who knows where the weak
         layer runs.
      2. The points are sorted by X-coordinate so the surface is
         kinematically admissible (single-valued, does not reverse).
         That sort is the WHOLE of the admissibility condition; see
         ``_run`` for the two extra filters that used to sit here. It
         keeps a Polyline's stretch whole because the analysis refuses a
         polyline that does not advance in x and any other object inside
         its lateral extent (``rules.block_objects_refusal``), as the
         reference does.
      3. The Left and Right Projection Angles project the surface up to
         the ground surface from the leftmost and rightmost block points.
         Angles are measured CCW from the +x axis (the reference's convention):
         the default Left = 135°, Right = 45°. A *range* (start..end)
         may be given, in which case a random angle in the range is
         drawn per surface. v0.1.256 (D237): the pair is read as the arc
         of directions it denotes on its own side
         (``ogr_core.project.rules.block_projection_range``), so a pair
         written backwards or with 315° for −45° draws what it means; the
         analysis says so, and says when the angles leave the reference's
         limits, through ``settings_warnings``.
      4. The surface must intersect the slope surface within the Slope
         Limits, otherwise it is discarded.
      5. Repeated for ``num_surfaces`` candidates.

    Multiple Groups (v0.1.233, D99): with ``multiple_groups`` on, the drawn
    objects are partitioned by their Group ID
    (``ogr_core.geometry.block_groups``) and the search above runs once per
    group, each run using ONLY that group's objects, with Number of
    Surfaces divided equally between the groups («approximately 2500 for
    each» of two, in the reference's example) — in ascending id order, the
    remainder of the division going to the first. One random stream for the
    whole run, and the critical surface is the lowest of all the groups.
    With the box off, or with every object in one group, the partition is
    one group holding every object in model order, and the run is the same
    draw for draw as before groups existed.

    Options: ``convex_only`` rejects surfaces with a reflex (non-convex)
    vertex, matching the documented "Convex Surfaces Only" checkbox. It is
    the user's option and it is OFF by default, which is why nothing else
    may quietly enforce the same thing.
    """

    #: v0.1.237 (D87) — exactly Number of Surfaces candidates, drawn from the
    #: seed and the objects whether they turn out valid or not: the same in
    #: every run. Optimize Surfaces, when on, goes to ``steered``.
    SAME_SURFACES_EVERY_SAMPLE = True

    def __init__(
        self,
        method,
        num_groups: int = 3,
        multiple_groups: bool = False,
        left_proj_angle_deg: float = 135.0,
        right_proj_angle_deg: float = 45.0,
        left_start_angle_deg: Optional[float] = None,
        left_end_angle_deg: Optional[float] = None,
        right_start_angle_deg: Optional[float] = None,
        right_end_angle_deg: Optional[float] = None,
        num_surfaces: int = 1000,
        num_slices: int = 30,
        min_area: float = 1.0,
        convex_only: bool = False,
        seed: Optional[int] = None,
        progress_cb=None,
        **legacy_kwargs,
    ) -> None:
        super().__init__(
            method=method, num_slices=num_slices,
            **_base_kwargs(legacy_kwargs),
        )
        self.num_groups = max(1, num_groups)
        # v0.1.233 (D99) — the reference's Multiple Groups; see the class
        # docstring. Not to be confused with ``num_groups`` above, which
        # only tiles the implicit region when no object is drawn.
        self.multiple_groups = bool(multiple_groups)
        # Single-angle defaults; ranges override if provided.
        self.left_start = (left_start_angle_deg
                           if left_start_angle_deg is not None
                           else left_proj_angle_deg)
        self.left_end = (left_end_angle_deg
                         if left_end_angle_deg is not None
                         else left_proj_angle_deg)
        self.right_start = (right_start_angle_deg
                            if right_start_angle_deg is not None
                            else right_proj_angle_deg)
        self.right_end = (right_end_angle_deg
                          if right_end_angle_deg is not None
                          else right_proj_angle_deg)
        self.num_surfaces = num_surfaces
        self.min_area = min_area
        self.convex_only = convex_only
        self.seed = seed
        self.progress_cb = progress_cb

    def nominal_surfaces(self) -> int:
        return self.num_surfaces

    def _run(self, project) -> SearchResult:
        import random
        from ogr_core.geometry import Polyline, Vertex, BoundaryType
        from .surface import SlipSurface

        from ogr_core.project.rules import block_projection_range
        left_range = block_projection_range(
            self.left_start, self.left_end, "left")
        right_range = block_projection_range(
            self.right_start, self.right_end, "right")

        rng = random.Random(self.seed)
        result = SearchResult(method_id=self.method.METHOD_ID,
                              objective=self.objective)

        try:
            xmin, ymin, xmax, ymax = project.bounding_box()
        except Exception:  # noqa: BLE001
            return result
        dx = xmax - xmin
        dy = ymax - ymin
        if dx < 1e-3 or dy < 1e-3:
            return result

        ext = None
        for b in project.boundaries:
            if b.btype == BoundaryType.EXTERNAL:
                ext = b
                break
        if ext is None:
            return result
        ext_verts = ext.polyline.vertices
        top = PathSearch._ground_profile(ext_verts)
        if len(top) < 2:
            return result

        # External polygon for inside-tests
        ext_poly = None
        try:
            from shapely.geometry import Polygon as _Poly
            ext_poly = _Poly([(v.x, v.y) for v in ext_verts])
            if not ext_poly.is_valid:
                ext_poly = ext_poly.buffer(0)
        except Exception:  # noqa: BLE001
            ext_poly = None

        # Slope-limits windows (endpoints must daylight within one of them).
        # v0.1.146 — the whole profile when the model declares none, which
        # is the same "no limits means the ground itself" this always had.
        sl_sets = self.slope_limit_sets or ((top[0].x, top[-1].x),)

        # v0.1.17 — collect user-drawn Block Search objects. Each is a
        # Boundary of type BLOCK_SEARCH_OBJECT. v0.1.232 (D109) — its kind is
        # stored on it (``Boundary.block_object``); one saved before stores
        # none and is read with ``infer_block_kind``. What each kind gives a
        # trial surface is ``_sample_block_object``.
        block_objects = [
            b for b in project.boundaries
            if b.btype == BoundaryType.BLOCK_SEARCH_OBJECT
        ]
        use_user_objects = len(block_objects) > 0
        # The soil the sampled vertices must stay in. Built once: it used to
        # be rebuilt for every vertex of every trial surface, which a
        # Polyline — several vertices per object — would have multiplied.
        # Same expression, same geometry, same answers.
        soil = (ext_poly.buffer(1e-6 * max(dx, 1.0))
                if ext_poly is not None else None)
        # v0.1.257 (D238) — "on the ground" for the projection's start.
        ground_tol = BLOCK_ON_GROUND_REL * math.hypot(xmax - xmin,
                                                      ymax - ymin)
        # v0.1.259 (D257) — and for the points the objects give.
        chain_tol = ground_tol if BLOCK_CHAIN_GUARD_RELATIVE else 1e-6

        # Block windows: vertical bands over the slope region. Center
        # them on the slope face (the steepest ground segment) so the
        # sampled points fall inside the soil mass, not in the air in
        # front of the toe.
        # v0.1.234 (D241) — the whole face, not the piece of it a contact
        # left between two vertices.
        face_lo, face_hi = slope_face(top, project, self.slope_limit_sets)
        face_lo_x = min(top[face_lo].x, top[face_hi].x)
        face_hi_x = max(top[face_lo].x, top[face_hi].x)
        face_w = max(face_hi_x - face_lo_x, 1e-6)
        # Windows span from a little before the toe to a little past the
        # crest, where realistic slip surfaces pass.
        #
        # Every fraction below is taken over the MODEL's bounding box, and
        # v0.1.118 leaves them alone deliberately while saying so out loud.
        # They are the same conceptual slip the segment length had — the
        # relief of the model standing in for the height of the slope — and
        # on a model with deep foundation they open a very tall sampling
        # band: 70 m for the four-layer benchmark of Greco (1996) example
        # 4, whose slope is 60 m. But unlike the segment length, these
        # fractions have NO documented value to be corrected to: the
        # reference has the user draw the windows and offers no fallback at
        # all. Changing them would be tuning towards a known answer, which
        # is the one thing that must not happen here. Reported instead.
        x_lo = max(xmin, face_lo_x - 0.3 * face_w)
        x_hi = min(xmax, face_hi_x + 0.5 * face_w)
        y_lo = ymin + 0.05 * dy
        y_hi = ymin + 0.75 * dy

        # v0.1.233 (D99) — Multiple Groups. ``groups`` is the partition the
        # run uses and ``plan[ip]`` the group candidate ``ip`` belongs to:
        # each group gets ``N // n`` candidates in ascending id order and the
        # remainder goes to the first, so ``attempts == N`` still holds as an
        # identity. With the box off — or every object in one group — the
        # partition is ONE group holding every object in model order, and
        # the loop draws exactly what it drew before groups existed.
        from ogr_core.geometry import block_groups as _block_groups
        groups = (_block_groups(block_objects, self.multiple_groups)
                  if use_user_objects else [])
        n_groups = max(1, len(groups))
        base, rest = divmod(self.num_surfaces, n_groups)
        budgets = [base + (rest if k == 0 else 0) for k in range(n_groups)]
        plan = [k for k in range(n_groups) for _ in range(budgets[k])]
        tagged = use_user_objects and self.multiple_groups
        per_group = [{"valid": 0, "min_fos": None} for _ in range(n_groups)]

        for ip in range(self.num_surfaces):
            if self.progress_cb and ip % 25 == 0:
                self.progress_cb(ip, self.num_surfaces)
            # v0.1.187 — ``attempts == num_surfaces`` exactly, because
            # this loop is a FIXED GENERATION BUDGET: it cannot shorten
            # and it cannot lengthen, whatever the evaluator decides.
            # That is the very shape D160 weighed for Path Search and did
            # not adopt, and having it here as an identity is what makes
            # the two semantics comparable instead of merely described.
            result.attempts += 1

            # 1. one random point per block window, or the vertices each
            #    user-drawn Block Search object gives (one for a Window, a
            #    Line or a Point; two points and the stretch between them
            #    for a Polyline). Each vertex must lie INSIDE the soil mass.
            block_pts = []
            ok = True
            if use_user_objects:
                for bobj in groups[plan[ip]][1]:
                    chain = self._sample_block_object(bobj, rng)
                    if not chain:
                        ok = False
                        break
                    for px, py in chain:
                        # Clip to inside the soil; reject points above
                        # ground
                        gy = PathSearch._interpolate_top_y(top, px)
                        if gy is not None and py > gy + chain_tol:
                            ok = False
                            break
                        if soil is not None:
                            from shapely.geometry import Point as _Pt0
                            if not soil.contains(_Pt0(px, py)):
                                ok = False
                                break
                        block_pts.append(Vertex(px, py))
                    if not ok:
                        break
            else:
                # One band per group, and the band is the stand-in for a
                # Block Search Window the user did not draw. Tiling the
                # region is a legitimate arrangement of ``num_groups``
                # windows — the reference lets them overlap, it does not
                # require it — and it is what keeps the sampled vertices
                # spread across the slope instead of clustering.
                #
                # v0.1.118 measured the alternative before keeping this:
                # drawing all ``num_groups`` points from the whole region
                # and sorting them by x, which is what N overlapping
                # windows would give. On the four-layer benchmark of Greco
                # (1996) example 4, 3000 candidates, 2..5 groups:
                #
                #   tiled    1.596973 1.606084 1.668830 1.822153
                #            1852     1623     1214      841  valid
                #   overlap  1.644    1.610    1.603     1.832
                #            1204     1142      831      586  valid
                #
                # The minima differ by less than the noise of a random
                # search and in both directions, while overlapping costs
                # about a third of the yield to near-coincident abscissae.
                # So the tiling stays. The rejection D21 was actually about
                # is the pair of undocumented filters further down.
                for k in range(self.num_groups):
                    bx0 = x_lo + (x_hi - x_lo) * k / self.num_groups
                    bx1 = x_lo + (x_hi - x_lo) * (k + 1) / self.num_groups
                    px = rng.uniform(bx0, bx1)
                    gy = PathSearch._interpolate_top_y(top, px)
                    if gy is None:
                        ok = False
                        break
                    # Named ``cover`` and not ``min_depth``: this is how
                    # far under the ground a sampled vertex must sit, and
                    # ``self.min_depth`` is the Surface Filter, a different
                    # thing applied to the finished mass. The local name
                    # used to shadow it.
                    cover = 0.10 * max(dy, 1.0)
                    hi = min(y_hi, gy - cover)
                    lo = y_lo
                    if hi <= lo:
                        hi = lo + 0.1
                    py = rng.uniform(lo, hi)
                    if ext_poly is not None:
                        from shapely.geometry import Point as _Pt0
                        if not ext_poly.contains(_Pt0(px, py)):
                            ok = False
                            break
                    block_pts.append(Vertex(px, py))
            if not ok or len(block_pts) < 1:
                result.invalid_count += 1
                continue

            # 2. sort by x (kinematic admissibility)
            block_pts.sort(key=lambda v: v.x)

            # 3. projection angles (range → random per surface). v0.1.256
            # (D237) — each pair is read as the arc of directions it
            # denotes on its own side (``rules.block_projection_range``):
            # for every pair already inside its side's window that is
            # exactly the ``(min, max)`` drawn here before, and the draw
            # is still one number per side and surface, start = end too.
            a_left = math.radians(rng.uniform(*left_range))
            a_right = math.radians(rng.uniform(*right_range))

            if BLOCK_EXACT_EXIT:
                deduped = self._exact_ends(block_pts, a_left, a_right, top,
                                           ground_tol)
                if deduped is None:
                    result.invalid_count += 1
                    continue
            else:
                left_pt = self._project_to_top(
                    block_pts[0], a_left, top, xmin, ymax)
                right_pt = self._project_to_top(
                    block_pts[-1], a_right, top, xmax, ymax)
                if left_pt is None or right_pt is None:
                    result.invalid_count += 1
                    continue

                verts = sorted([left_pt] + block_pts + [right_pt],
                               key=lambda v: v.x)
                # dedup near-coincident x
                deduped = [verts[0]]
                for v in verts[1:]:
                    if abs(v.x - deduped[-1].x) > 1e-3:
                        deduped.append(v)
            # v0.1.552 (D490) -- TWO vertices are a surface: a single plane.
            # A Block Search object ON the ground (the toe of the wall of bank
            # problem 110) is its own exit on one side, so the projection on
            # that side adds no vertex and the trial is the plane from the
            # object to the other exit -- the very surface the reference
            # finds there. Until now "fewer than three" refused all of them:
            # 188 of 300 candidates, the rest leaving through the side of the
            # model, and the row had no datum.
            if len(deduped) < 2:
                result.invalid_count += 1
                continue

            # 4. endpoints must daylight within the Slope Limits
            # v0.1.261 (D263) — and the refusal is counted by name: on the
            # 109 of the verification bank, with the limits read as the
            # starting and ending ranges, all 5000 surfaces ended here and
            # the run said nothing.
            if (not _within_slope_limits(deduped[0].x, sl_sets, 1e-6)
                    or not _within_slope_limits(deduped[-1].x, sl_sets,
                                                1e-6)):
                result.invalid_count += 1
                self._outside_slope_limits += 1
                continue

            # v0.1.118 — sorting by x IS the kinematic admissibility this
            # search asks for: it is what stops the surface reversing
            # direction, and the reference names no other condition on the
            # generated shape. Two more used to be applied here, both
            # unconditionally and neither documented: interior vertices
            # below the entry-exit chord, and UNIMODALITY (descend to a
            # single minimum, then ascend). They are gone.
            #
            # What they cost, and it is not a matter of taste. Each block
            # point draws its own y independently and uniformly, so the
            # chance that N of them come out unimodal is 2^(N-1)/N! — 1,
            # 0.67, 0.33, 0.13 for N = 2..5. Measured on the four-layer
            # benchmark of Greco (1996) example 4, 3000 candidates each:
            # 1852, 1364, 635, 222 valid, i.e. 1, 0.74, 0.34, 0.12. The
            # filter WAS the acceptance rate. Asking for more groups
            # bought rejection, not freedom, and the reported minimum rose
            # monotonically with the count (defect D21 / anomaly A19-1).
            #
            # The concern they were written for in v0.1.17 — "sawtooth"
            # shapes returning spuriously low factors — is real, and it is
            # now answered where the reference answers it: AFTER the
            # factor converges, by the m-alpha check (on by default since
            # v0.1.89) and the optional Tensile Stress Check. Those two
            # did not exist when these filters were written. Convexity
            # stays, because the reference offers it — as the user's
            # checkbox, not as a standing condition.

            # Convex Surfaces Only filter
            if self.convex_only and len(deduped) >= 3:
                if not self._is_convex_down(deduped):
                    result.invalid_count += 1
                    continue

            # Inside-External validation
            if soil is not None:
                from shapely.geometry import Point as _Pt
                if any(not soil.contains(_Pt(v.x, v.y)) for v in deduped):
                    result.invalid_count += 1
                    continue

            poly = Polyline(vertices=deduped, closed=False)
            surface = SlipSurface(polyline=poly)
            if tagged:
                surface.block_group = groups[plan[ip]][0]
            if self._focus_rejects(surface):
                # v0.1.129 — this search DECLARED ``focus_objects`` since
                # v0.1.55 under a comment saying it applied them before
                # evaluating, and never read the attribute once. Defect
                # D33. Asked before ``evaluate_surface`` because that is
                # where the cost is: 2.18 ms against 0.44 ms to generate,
                # measured on verification problem 78.
                result.focus_rejected += 1
                continue
            res = self.evaluate_surface(project, surface)
            if res is None:
                result.invalid_count += 1
                continue
            if res.is_valid and not (0.2 <= res.fos <= 100.0):
                result.invalid_count += 1
                continue
            self._keep(result, res)
            if res.is_valid:
                result.valid_count += 1
                if tagged:
                    g = per_group[plan[ip]]
                    g["valid"] += 1
                    if g["min_fos"] is None or res.fos < g["min_fos"]:
                        g["min_fos"] = res.fos
            else:
                result.invalid_count += 1

        if tagged:
            result.block_groups = [
                {"group_id": gid, "objects": len(objs), "budget": budgets[k],
                 "valid": per_group[k]["valid"],
                 "min_fos": per_group[k]["min_fos"]}
                for k, (gid, objs) in enumerate(groups)]
        if self.progress_cb:
            self.progress_cb(self.num_surfaces, self.num_surfaces)
        return result

    @staticmethod
    def _sample_block_object(boundary, rng):
        """The vertices one Block Search object gives a trial surface.

        A list of (x, y), left to right, or None for an object without
        vertices. By kind (``ogr_core.geometry.block_object``):

        * Point → the point itself, no random number;
        * Line → one point at random along its segment;
        * Window → one point at random inside it: rejection sampling over
          its bounding box, 50 tries, then the MEAN OF ITS VERTICES — which
          for a non-convex polygon can fall outside it (the old comment
          called it the centroid; it is not). Any closed polygon of three
          or more vertices is sampled this way, not only a quadrilateral;
        * Polyline → its two points and every vertex between them
          (``_polyline_chain``).

        v0.1.232 (D109) — the Point, Line and Window branches draw exactly
        the random numbers they drew before, in the same order, so a model
        that declares only those gets the same trial surfaces bit for bit.
        Until this version every kind returned one point.
        """
        from ogr_core.geometry.block_object import (BlockObjectKind,
                                                    block_spec_of)

        spec = block_spec_of(boundary)
        verts = boundary.polyline.vertices
        n = len(verts)
        if spec is None or n == 0:
            return None
        if spec.kind is BlockObjectKind.POINT:
            return [(verts[0].x, verts[0].y)]
        if spec.kind is BlockObjectKind.WINDOW:
            # Window: sample inside the polygon via bounding-box rejection
            xs = [v.x for v in verts]
            ys = [v.y for v in verts]
            x0, x1 = min(xs), max(xs)
            y0, y1 = min(ys), max(ys)
            poly = [(v.x, v.y) for v in verts]
            for _ in range(50):
                px = rng.uniform(x0, x1)
                py = rng.uniform(y0, y1)
                if BlockSearch._point_in_poly(px, py, poly):
                    return [(px, py)]
            # fallback: the mean of the vertices (see the docstring)
            return [(sum(xs) / n, sum(ys) / n)]
        if spec.kind is BlockObjectKind.POLYLINE:
            return BlockSearch._polyline_chain(verts, spec, rng)
        # Line: one point by arc length. The walk is written for a path of
        # several segments because until v0.1.232 an open object of more
        # than two vertices was sampled this way too; it is now a Polyline.
        seglens = []
        total = 0.0
        for a, b in zip(verts[:-1], verts[1:]):
            d = math.hypot(b.x - a.x, b.y - a.y)
            seglens.append(d)
            total += d
        if total < 1e-12:
            return [(verts[0].x, verts[0].y)]
        t = rng.uniform(0.0, total)
        acc = 0.0
        for i, d in enumerate(seglens):
            if acc + d >= t:
                f = (t - acc) / d if d > 1e-12 else 0.0
                a, b = verts[i], verts[i + 1]
                return [(a.x + f * (b.x - a.x), a.y + f * (b.y - a.y))]
            acc += d
        return [(verts[-1].x, verts[-1].y)]

    @staticmethod
    def _polyline_chain(verts, spec, rng):
        """The two points of a Block Search Polyline and the stretch between.

        v0.1.232 (D109). The reference: a Block Search Polyline generates
        TWO points along the polyline, and the slip surface is constrained
        to follow the polyline BETWEEN them. How each point is generated is
        chosen for the left and for the right one separately
        (``PolylinePointMode``):

        * ANY — uniform by arc length over the whole polyline;
        * SEGMENT — uniform by arc length over the end segment of that side;
        * END_POINT — the end vertex of that side, with no random number.

        The left point is drawn first, then the right one. Nothing in the
        reference says what happens when the right one lands to the left of
        the left one (ANY on one side and SEGMENT on the other can do it):
        OGR takes the two in order along the polyline, so the surface still
        follows the stretch between them. That is our reading, and it is
        written here so it is not mistaken for the reference's.

        Returns the points left to right: the first point, every vertex of
        the polyline strictly between the two, and the second point.
        """
        from ogr_core.geometry.block_object import (PolylinePointMode,
                                                    left_to_right)

        pts = left_to_right(verts)
        cum = [0.0]
        for a, b in zip(pts[:-1], pts[1:]):
            cum.append(cum[-1] + math.hypot(b.x - a.x, b.y - a.y))
        total = cum[-1]
        if total < 1e-12:
            return [(pts[0].x, pts[0].y)]

        def draw(mode, left: bool) -> float:
            if mode is PolylinePointMode.END_POINT:
                return 0.0 if left else total
            if mode is PolylinePointMode.SEGMENT:
                lo, hi = (0.0, cum[1]) if left else (cum[-2], total)
                return rng.uniform(lo, hi)
            return rng.uniform(0.0, total)

        t_left = draw(spec.left_point, True)
        t_right = draw(spec.right_point, False)
        t_a, t_b = min(t_left, t_right), max(t_left, t_right)

        def at(t: float):
            for i in range(1, len(cum)):
                if t <= cum[i]:
                    d = cum[i] - cum[i - 1]
                    f = (t - cum[i - 1]) / d if d > 1e-12 else 0.0
                    a, b = pts[i - 1], pts[i]
                    return (a.x + f * (b.x - a.x), a.y + f * (b.y - a.y))
            return (pts[-1].x, pts[-1].y)

        chain = [at(t_a)]
        chain.extend((pts[i].x, pts[i].y) for i in range(len(pts))
                     if t_a < cum[i] < t_b)
        chain.append(at(t_b))
        return chain

    @staticmethod
    def _point_in_poly(x, y, poly) -> bool:
        inside = False
        n = len(poly)
        j = n - 1
        for i in range(n):
            xi, yi = poly[i]
            xj, yj = poly[j]
            if ((yi > y) != (yj > y)) and (
                x < (xj - xi) * (y - yi) / (yj - yi + 1e-300) + xi
            ):
                inside = not inside
            j = i
        return inside

    @staticmethod
    def _is_convex_down(verts) -> bool:
        """True if the polyline is convex when viewed as a slip surface
        (no interior vertex makes a reflex angle pointing downward — the
        cross-products of consecutive edges keep a consistent sign)."""
        sign = 0
        for i in range(1, len(verts) - 1):
            ax = verts[i].x - verts[i - 1].x
            ay = verts[i].y - verts[i - 1].y
            bx = verts[i + 1].x - verts[i].x
            by = verts[i + 1].y - verts[i].y
            cross = ax * by - ay * bx
            if abs(cross) < 1e-12:
                continue
            s = 1 if cross > 0 else -1
            if sign == 0:
                sign = s
            elif s != sign:
                return False
        return True

    @staticmethod
    def _exact_ends(block_pts, a_left, a_right, top, tol):
        """The trial surface: the two projections and the chain between.

        v0.1.257 (D238). Each end is where the ray from the outermost
        chain point leaves the soil (:func:`ray_ground_exit`), at the
        exact crossing. Three outcomes per end:

        * the exit IS the chain point (it starts on the ground and the ray
          points into the air) — the surface ends there, as the polyline
          of verification problem 109 does on the outer corner of each
          gabion tread;
        * the exit lies beyond the chain point on its own side — it is the
          new end vertex;
        * anything else rejects the candidate: an exit at the same x as
          the chain point and another height is a vertical segment, which
          the reference forbids, and an exit on the wrong side is a ray
          pointing back over the surface. Until v0.1.256 the x-sort put
          such an exit in the middle and built another surface without a
          word, and the 1e-3 de-duplication could drop an exit in favour of
          a buried chain point.

        The chain points keep their own de-duplication, unchanged.
        Returns the vertices, or None for an invalid candidate.
        """
        from ogr_core.geometry import Vertex, ray_ground_exit

        first, last = block_pts[0], block_pts[-1]
        exit_l = ray_ground_exit(top, first.x, first.y, a_left, tol)
        exit_r = ray_ground_exit(top, last.x, last.y, a_right, tol)
        if exit_l is None or exit_r is None:
            return None
        inner = [first]
        for v in block_pts[1:]:
            if abs(v.x - inner[-1].x) > 1e-3:
                inner.append(v)
        out = []
        if math.hypot(exit_l[0] - first.x, exit_l[1] - first.y) > tol:
            if not exit_l[0] < first.x - tol:
                return None
            out.append(Vertex(*exit_l))
        out.extend(inner)
        if math.hypot(exit_r[0] - last.x, exit_r[1] - last.y) > tol:
            if not exit_r[0] > last.x + tol:
                return None
            out.append(Vertex(*exit_r))
        return out

    @staticmethod
    def _project_to_top(
        start, angle_rad: float, top_verts, x_clip: float, y_clip: float,
    ):
        """March from `start` in the given direction until we cross the
        top profile of the External, return the intersection point."""
        from ogr_core.geometry import Vertex
        x0, y0 = start.x, start.y
        cx, sy = math.cos(angle_rad), math.sin(angle_rad)
        step = 0.5
        max_iters = 10000
        t = 0.0
        prev_above = None
        for _ in range(max_iters):
            t += step
            x = x0 + t * cx
            y = y0 + t * sy
            if x < min(top_verts[0].x, x_clip) - 1.0:
                return None
            if x > max(top_verts[-1].x, x_clip) + 1.0:
                return None
            if y > y_clip + 1.0:
                return None
            top_y = PathSearch._interpolate_top_y(top_verts, x)
            if top_y is None:
                continue
            now_above = y > top_y
            if prev_above is not None and now_above != prev_above:
                return Vertex(x, top_y)
            prev_above = now_above
            if t == step and y > top_y:
                return Vertex(x0, top_y)
        return None


def toe_frame_angle_deg(absolute_deg: float, to_right: bool) -> float:
    """An absolute slip-surface angle, expressed in the toe-to-crest frame.

    The *Initial Angle at Toe* limits are stated as absolute angles,
    measured counter-clockwise from the positive x axis. The Path Search
    generator works in a local frame whose +x runs from the toe towards
    the crest, so for a slope whose crest lies to the LEFT the frame is
    the model's mirrored in x, and a direction at absolute angle t sits at
    180 − t in it.

    The reference states the same thing as a user-facing equivalence: an
    upper angular limit of 30 degrees for a right-to-left failure "is
    equivalent to" 150 degrees for a left-to-right one. 180 − 150 = 30,
    which is this function and is what the test pins.
    """
    return absolute_deg if to_right else 180.0 - absolute_deg


class PathSearch(BaseSearch):
    """Path Search (non-circular) — XSTABL "Irregular Surface Search".

    v0.1.17 — reimplemented to follow the algorithm the reference
    documents, which is itself modelled on the "Irregular Surface
    Search" of the slope-stability program XSTABL. The previous
    (v0.1.15/16) implementation used a unimodal depth-profile heuristic
    that produced reasonable shapes but did not match the documented
    method. The XSTABL method is:

    1. **Initiation point** — randomly generated on the ground surface
       within the toe-side HALF of the Slope Limits. The slide ALWAYS
       starts at the toe and progresses towards the crest, regardless of
       the Failure Direction. Until v0.1.118 the window was derived from
       the slope FACE instead, and on a model with a bench in front of the
       toe that excluded the answer — see ``_run``.

    2. **First segment** — emitted from the initiation point at a random
       *Initial Angle at Toe*. The default angular window is
       [45° below horizontal, (β − 5°)], where β is the inclination of
       the ground-surface segment at the initiation point. Angles follow
       the reference's convention (CCW-positive from +x axis); for a
       right-to-left failure the surface descends into the slope.

    3. **Subsequent segments** — each of fixed ``segment_length``
       (default ≈ 0.3·H, H = the height of the SLOPE, which is the relief
       of the ground profile between the Slope Limits and NOT the relief
       of the model — see ``_run``). The direction of each new
       segment is drawn randomly but constrained to keep the surface
       *kinematically admissible* (concave-up: the segment angle rotates
       monotonically upward, never folding back down). This is the XSTABL
       admissibility rule and prevents the "impossible" wavy surfaces.

    4. **Termination** — the surface is grown until it re-emerges on the
       ground surface. The exit point must lie within the Slope Limits,
       otherwise the surface is discarded: the limits FILTER the endpoint,
       they do not place it.

    5. **Minimum Elevation** — no vertex may go below the lower limit of
       the External boundary (or a user Minimum Elevation).

    6. **Optimize Surfaces** is NOT part of this search. Until v0.1.104
       it was: a private random walk over the best five surfaces, run
       unconditionally because the field that switched it on defaulted to
       True and no dialog ever showed it, while the "Optimize Surfaces"
       checkbox of the Path Search panel wrote a setting no analysis read.
       There is now one optimisation, in ``BaseSearch.run``, driven by
       that checkbox, and every non-circular search reaches it the same
       way. See ``ogr_slip2d.optimize`` and defect D08.

    All randomness is reproducible when ``seed`` is given (the
    reference's Pseudo-Random mode).
    """

    #: v0.1.237 (D87) — the candidates come from the seed and the geometry,
    #: in the same order in every run. The run stops once Number of Surfaces
    #: of them are valid, so a sample with more invalid ones goes a little
    #: further down the SAME sequence; the first Number of Surfaces are
    #: drawn in every run. Overall Slope only names a surface with a factor
    #: in every sample, so that tail decides nothing it should not.
    SAME_SURFACES_EVERY_SAMPLE = True

    def __init__(
        self,
        method,
        # The reference calls this "Number of Surfaces" and means the count
        # of VALID surfaces; the loop below stops on exactly that, so the
        # two names were the same quantity all along. It was called
        # ``num_paths`` until v0.1.103, which is why the settings field the
        # user edits and the one the engine read could drift apart.
        num_surfaces: int = 5000,
        num_slices: int = 30,
        # v0.1.129 — the ONLY search of the seven that did not name this,
        # so ``build_search`` could not hand it one and the line below
        # pinned it at 1.0 whatever the project said. A user who set 50 to
        # clear the shallow skins off a Path Search got the identical
        # number back. Defect D51.
        min_area: float = 1.0,
        segment_length: Optional[float] = None,
        # ``None`` on either angle means AUTOMATIC. A value is an ABSOLUTE
        # angle, counter-clockwise from the model's +x axis; ``_run``
        # converts it into the toe-to-crest frame the generator works in.
        initial_angle_upper_deg: Optional[float] = None,
        initial_angle_lower_deg: Optional[float] = None,
        min_elevation: Optional[float] = None,
        convex_only: bool = False,
        # ``slope_limits`` arrives through ``**legacy_kwargs`` and
        # ``_base_kwargs``, like every other project-level setting. It is
        # not optional decoration here: this search is DEFINED in terms of
        # the limits — they bound the initiation range and they filter the
        # exit point — and until v0.1.118 it had no such argument at all,
        # so a user who narrowed them to steer a Path Search moved nothing
        # and was not told. Defect D21 / anomaly A19-1.
        seed: Optional[int] = None,
        progress_cb=None,
        max_segments: int = 30,
        max_attempts_factor: int = 20,
        **legacy_kwargs,
    ) -> None:
        # ``min_elevation`` is this search's OWN named argument and wins
        # over whatever ``_base_kwargs`` would default it to: Path Search
        # has used it since it was written as the floor of its vertex
        # sampling (``_y_floor``), and it is the same elevation the base
        # class now filters on. Passing it here makes the two agree —
        # generation stays above the floor AND anything that slipped below
        # it anyway is discarded, which is what the filter promises.
        # Pre-v0.1.103 name for the same count.
        if "num_paths" in legacy_kwargs:
            num_surfaces = legacy_kwargs.pop("num_paths")
        _base = _base_kwargs(legacy_kwargs)
        _base["min_elevation"] = min_elevation
        super().__init__(
            method=method, num_slices=num_slices, min_area=min_area,
            **_base,
        )
        self.num_surfaces = num_surfaces
        # v0.1.24 — cap on generation attempts (num_surfaces × factor)
        self.max_attempts_factor = max(1, max_attempts_factor)
        # segment_length None → auto (0.3·H) computed in run()
        self.segment_length = segment_length
        self.initial_angle_upper_deg = initial_angle_upper_deg
        self.initial_angle_lower_deg = initial_angle_lower_deg
        self.convex_only = convex_only
        self.seed = seed
        self.progress_cb = progress_cb
        # v0.1.135, defect D21b(4). LEFT AT 30 AND JUSTIFIED, which is the
        # other half of what that defect asked for ("should be a setting or
        # be justified"). Two ways of coupling it to the project's Number
        # of Slices were tried and both were measured and rejected:
        #
        # ``= num_slices``, which is what the reference does, moves 25 bank
        # models through nothing but the drift of the random stream — a
        # walk that exhausts its budget returns None after consuming a
        # different number of draws, so everything downstream shifts.
        #
        # ``min(max_segments, num_slices)`` looked safer and is worse. It
        # is INERT where the problem is and ACTIVE where it is not. On
        # verification problem 19 with a one-metre manual segment length,
        # where the slicer refuses all 5082 surfaces the search generates,
        # the model declares 30 slices — so the min changes nothing. On the
        # Ej_1 fixture at 14 slices, where NO surface exceeds 7 segments and
        # the slicer refuses NONE, it moved Spencer from 1.147928 to
        # 1.161636 and changed the reported surface. Bought nothing, moved
        # the answer.
        #
        # So this is a guard against a walk that never re-emerges, not a
        # resolution control, and it is deliberately independent of the
        # slice count. What the slicer refuses is now SAID rather than
        # engineered away: see ``_unsliceable_note``. Opened to 500, the
        # longest surface four bank models produced was 15 segments,
        # median 8-9, against this cap of 30.
        self.max_segments = max(5, max_segments)
        # Back-compat: older callers passed num_vertices / min_area /
        # min_angle_deg / max_angle_deg. Absorb silently.
        self.num_vertices = legacy_kwargs.get("num_vertices", 8)
        if "min_angle_deg" in legacy_kwargs:
            self.initial_angle_lower_deg = legacy_kwargs["min_angle_deg"]
        # v0.1.103 — ``max_angle_deg`` was absorbed and then never read, so
        # a caller passing it got the automatic upper limit and no warning.
        if "max_angle_deg" in legacy_kwargs:
            self.initial_angle_upper_deg = legacy_kwargs["max_angle_deg"]
        # External polygon + ground profile, set in run()
        self._ext_poly = None
        self._top = None
        self._y_floor = None

    def nominal_surfaces(self) -> int:
        return self.num_surfaces

    # ------------------------------------------------------------------
    def _run(self, project) -> SearchResult:
        import random
        from ogr_core.geometry import BoundaryType, Polyline, Vertex
        from .surface import SlipSurface

        rng = random.Random(self.seed)
        result = SearchResult(method_id=self.method.METHOD_ID,
                              objective=self.objective)

        ext = None
        for b in project.boundaries:
            if b.btype == BoundaryType.EXTERNAL:
                ext = b
                break
        if ext is None:
            return result
        ext_verts = ext.polyline.vertices
        if len(ext_verts) < 3:
            return result

        # Ground profile (real upper contour, sorted by x)
        top = self._ground_profile(ext_verts)
        if len(top) < 2:
            return result
        self._top = top

        # External polygon for inside-tests
        self._ext_poly = None
        try:
            from shapely.geometry import Polygon as _Poly
            self._ext_poly = _Poly([(v.x, v.y) for v in ext_verts])
            if not self._ext_poly.is_valid:
                self._ext_poly = self._ext_poly.buffer(0)
        except Exception:  # noqa: BLE001
            self._ext_poly = None

        x_left = top[0].x
        x_right = top[-1].x
        y_min = min(v.y for v in ext_verts)
        self._y_floor = (self.min_elevation if self.min_elevation is not None
                         else y_min)

        # Slope Limits — the stretch of ground within which a surface may
        # daylight. Automatic (None) means the whole ground profile, which
        # is where the reference puts the two markers when the External
        # Boundary is created.
        # v0.1.146 — ``sl_sets`` are the windows a surface may daylight in
        # (D50); ``sl_x0/sl_x1`` stay the SPAN, because everything below
        # that reads them — the slope height H, the segment length, the
        # initiation range — asks about the stretch of ground being
        # searched, not about admissibility.
        sl_sets = self.slope_limit_sets
        if sl_sets is not None:
            # v0.1.551 (D484) -- a window of ZERO width is a point the surface
            # may daylight at, which is how the reference reads it (bank
            # problem 62: [0, 0] at the toe and [75, 150]). Only a window
            # that misses the ground altogether is dropped. Until now the
            # test was "wider than 1e-9", so the point vanished, the start
            # range became the other window and not one of 39 983 paths was
            # valid. The tolerance is relative to the ground's extent.
            w_tol = 1e-9 * max(x_right - x_left, 1e-12)
            sl_sets = tuple(
                (max(lo, x_left), max(max(lo, x_left), min(hi, x_right)))
                for lo, hi in sl_sets
                if min(hi, x_right) - max(lo, x_left) >= -w_tol)
            if not sl_sets:
                return result
            sl_x0, sl_x1 = _slope_limits_hull(sl_sets)
        else:
            sl_sets = ((x_left, x_right),)
            sl_x0, sl_x1 = x_left, x_right

        # v0.1.118 — H is the height of the SLOPE, not of the model, and
        # the difference is the whole of defect D21 on this search. The
        # recommendation the segment length follows is "approximately 0.3H,
        # where H is the maximum height of the slope"; ``y_max - y_min``
        # over the External Boundary measures instead the model's total
        # relief, which includes every metre of FOUNDATION under the toe —
        # soil the slip surface may pass through but that is no part of any
        # slope. On the four-layer benchmark of Greco (1996) example 4 the
        # slope is 60 m over 40 m of foundation, so the old reading gave
        # 100: segments of 30 m, eight vertices for a 150 m mass, and a
        # polyline too coarse to follow the arc it was competing with. The
        # same critical circle read 1.4332 as an arc and 1.4470 in eight
        # chords — the whole of the gap the anomaly reported.
        #
        # The relief of the GROUND PROFILE is the faithful measure, and it
        # is taken between the Slope Limits because that is the slope being
        # searched. Not ``crest.y - toe.y`` of the steepest face: on a
        # benched slope the steepest face is one bench, not the slope.
        ys = [v.y for v in top if sl_x0 - 1e-9 <= v.x <= sl_x1 + 1e-9]
        for xe in (sl_x0, sl_x1):
            ye = self._interpolate_top_y(top, xe)
            if ye is not None:
                ys.append(ye)
        H = (max(ys) - min(ys)) if ys else 0.0

        # Segment length default ≈ 0.3 H (see above for what H is)
        seg_len = self.segment_length
        if seg_len is None or seg_len <= 0:
            seg_len = max(0.3 * H, (sl_x1 - sl_x0) * 0.05, 1e-3)

        # Locate the slope face (steepest ground segment) → defines the
        # toe / crest and the Slope-Limits ranges. The tie-break this
        # search has had since v0.1.73 moved to ``steepest_face_index`` in
        # v0.1.136, unchanged, so that the three other sites that locate
        # the face can share it instead of each deciding by iteration
        # order (defect D34).
        #
        # v0.1.234 (D241) — and the face is the run of segments collinear
        # with that one (``slope_face``). This search is where reading one
        # piece cost most: ``crest_target`` below is set from the face's
        # crest, and on verification problem 52, whose straight face two
        # material contacts cut into three, it aimed every trial path at a
        # point 6 m from the toe — Spencer 2.2515 where the manual publishes
        # 1.796, and 1.7901 with the face read whole.
        face_lo, face_hi = slope_face(top, project, self.slope_limit_sets)
        face_a = top[face_lo]
        face_b = top[face_hi]
        # Slope angle β (magnitude) of the face
        beta = math.atan2(abs(face_b.y - face_a.y),
                          abs(face_b.x - face_a.x))
        beta_deg = math.degrees(beta)
        # left_low: True if the toe is on the LEFT (ground rises to the
        # right). The toe is the lower end of the slope face.
        left_low = face_a.y <= face_b.y
        toe_pt = face_a if face_a.y <= face_b.y else face_b
        crest_pt = face_b if face_a.y <= face_b.y else face_a
        # Failure progresses from toe to crest. The slip surface moves
        # horizontally from the toe towards the crest.
        to_right = crest_pt.x > toe_pt.x  # crest is to the right of toe

        face_lo_x = min(face_a.x, face_b.x)
        face_hi_x = max(face_a.x, face_b.x)
        face_w = max(face_hi_x - face_lo_x, 1e-6)

        # Initiation range: the HALF of the Slope Limits closest to the toe.
        #
        # v0.1.118 — this is the documented rule, and it replaces a window
        # of our own that was derived from the slope FACE:
        # ``[toe - 0.15 w, toe + 0.55 w]``. The two are not close. On the
        # four-layer benchmark of Greco (1996) example 4 the face rule gave
        # [42, 126] while the reference gives [0, 130] — and the manual
        # PUBLISHES the entry point of the critical surface it found, at
        # x = 39.18, which the face rule can never sample. Nor can it reach
        # x = 29.37, where the critical circle of the ordinary grid search
        # on the same model daylights. The search was not returning a worse
        # surface than the grid: it was forbidden from starting where the
        # answer starts, and its own minimum came out pinned against the
        # left edge of the window, which is what a clipped optimum looks
        # like. Defect D21 / anomaly A19-1.
        #
        # v0.1.146 — the rule the reference states has two halves, and only
        # the first was reachable before D50: "if a SINGLE set of Slope
        # Limits is defined, [the program] will automatically divide the
        # range in half, and use the range closest to the toe"; "if a
        # DOUBLE set is defined, [it] will use the range closest to the toe
        # of the slope". So with two windows the toe-side window IS the
        # initiation range and nothing gets halved — which is also why the
        # reference recommends the double set for this search in
        # particular: it lets the initiation range be stated outright
        # instead of inferred from a midpoint.
        if len(sl_sets) > 1:
            init_x0, init_x1 = min(
                sl_sets, key=lambda w: abs(0.5 * (w[0] + w[1]) - toe_pt.x))
        else:
            sl_mid = 0.5 * (sl_x0 + sl_x1)
            if toe_pt.x <= sl_mid:
                init_x0, init_x1 = sl_x0, sl_mid
            else:
                init_x0, init_x1 = sl_mid, sl_x1

        # The endpoint is FILTERED by the Slope Limits and nothing else:
        # "the Slope Limits do not influence the location of the endpoint,
        # but are used as a filter". ``crest_target`` is a separate matter —
        # it steers the turn-up schedule below, is a heuristic of ours with
        # no counterpart in the reference, and keeps the crest-side window
        # it has always used so that only the FILTER changes here.
        if to_right:
            crest_target = 0.5 * ((crest_pt.x - 0.55 * face_w)
                                  + min(x_right, crest_pt.x + 0.6 * face_w))
        else:
            crest_target = 0.5 * (max(x_left, crest_pt.x - 0.6 * face_w)
                                  + (crest_pt.x + 0.55 * face_w))

        # Initial-angle window (radians), in the local toe-to-crest frame:
        # +x runs from the toe towards the crest.
        #
        # v0.1.103 — the limits ARRIVE as absolute angles, counter-clockwise
        # from the model's +x axis, because that is the convention the
        # control the user edits is stated in. The reference makes the frame
        # change explicit: an upper limit of 30 degrees for a right-to-left
        # failure "is equivalent to" 150 degrees for a left-to-right one.
        # That equivalence IS the reflection below — mirroring x maps an
        # absolute angle t onto 180 − t here, and 180 − 150 = 30.
        #
        # Before v0.1.103 the settings stored this frame directly, under a
        # name the interface never showed, so the angle boxes the user could
        # tick reached nothing at all.
        # Lower = 45° below horizontal, i.e. diving into the slope.
        ang_lo = math.radians(
            toe_frame_angle_deg(self.initial_angle_lower_deg, to_right)
            if self.initial_angle_lower_deg is not None else -45.0)
        if self.initial_angle_upper_deg is not None:
            ang_hi = math.radians(
                toe_frame_angle_deg(self.initial_angle_upper_deg, to_right))
        else:
            # v0.1.24 FIX (anomaly A1): the documented Upper Angle is
            # +(β − 5)°, NOT −(β − 5)°. In this local frame the +x axis
            # points from the toe towards the crest, so a POSITIVE angle
            # means the first segment RISES as it advances into the
            # slope — which is exactly what a toe-exiting slip surface
            # does (its base is shallow at the toe and steepens towards
            # the crest). Negating the limit collapsed the admissible
            # window to a ~5° sliver of steeply-diving directions
            # ([−45°, −40°] for a 45° face), making the true critical
            # surface geometrically impossible to generate: 97 % of
            # paths were discarded and the reported FoS was ~1.60
            # instead of ~0.88.
            ang_hi = math.radians(max(beta_deg - 5.0, 5.0))
        if ang_lo > ang_hi:
            ang_lo, ang_hi = ang_hi, ang_lo

        # v0.1.24 — per the documented behaviour, "Number of Surfaces" is
        # the number of VALID surfaces generated: invalid ones are
        # discarded and do NOT count towards the total. We therefore keep
        # generating until num_surfaces valid surfaces exist, capped at
        # max_attempts_factor× attempts so a pathological model cannot
        # spin forever.
        attempts = 0
        max_attempts = self.num_surfaces * self.max_attempts_factor
        while (result.valid_count < self.num_surfaces
               and attempts < max_attempts):
            ip = attempts
            attempts += 1
            if self.progress_cb and ip % 25 == 0:
                self.progress_cb(min(result.valid_count, self.num_surfaces),
                                 self.num_surfaces)
            verts = self._generate_path_xstabl(
                rng, top, init_x0, init_x1, sl_sets, crest_target,
                seg_len, ang_lo, ang_hi, to_right, self._y_floor,
            )
            if verts is None or len(verts) < 3:
                result.invalid_count += 1
                continue
            poly = Polyline(vertices=verts, closed=False)
            surface = SlipSurface(polyline=poly)
            if self._focus_rejects(surface):
                # v0.1.129 — this search did not even ACCEPT a focus
                # object, so the ten non-circular models of the reference
                # bank whose two cases differ only by their focus were the
                # same calculation twice. Defect D33.
                #
                # The rejection stays inside the ``max_attempts`` budget
                # rather than getting one of its own: a focus deliberately
                # narrows the space, so it is right that fewer valid
                # surfaces come out of the same effort. Measured on
                # problem 78, a tangent focus passes 2.2 % of what the
                # generator produces, and rejecting HERE rather than after
                # the solve is what keeps that a x3 and not a x45.
                #
                # v0.1.187 — the budget still absorbs it; what changes is
                # that the run now SAYS how much it absorbed. Here, and
                # only here, ``attempts - total_count`` already equalled
                # this counter, because every other exit of this loop
                # touches ``valid_count`` or ``invalid_count``. Publishing
                # it is what makes that an invariant a test can assert
                # instead of a trace a reader has to redo. D160.
                result.focus_rejected += 1
                continue
            res = self.evaluate_surface(project, surface)
            if res is None:
                result.invalid_count += 1
                continue
            if res.is_valid and not (0.2 <= res.fos <= 100.0):
                result.invalid_count += 1
                continue
            self._keep(result, res)
            if res.is_valid:
                result.valid_count += 1
            else:
                result.invalid_count += 1

        if self.progress_cb:
            self.progress_cb(self.num_surfaces, self.num_surfaces)
        result.attempts = attempts
        return result

    # ------------------------------------------------------------------
    def _generate_path_xstabl(
        self, rng, top, init_x0, init_x1, sl_sets, crest_target,
        seg_len, ang_lo, ang_hi, to_right, y_floor,
    ):
        """Grow one irregular surface following the XSTABL method.

        Returns a left-to-right-ordered list of Vertex, or None if the
        surface is invalid (doesn't re-emerge within the Slope Limits,
        goes below the floor, or exceeds the segment budget).
        """
        from ogr_core.geometry import Vertex

        # 1. Initiation point on the ground surface
        x_start = rng.uniform(init_x0, init_x1)
        y_start = self._interpolate_top_y(top, x_start)
        if y_start is None:
            return None

        # 2. First segment: random initial angle in the window. The
        #    horizontal march direction is from toe towards crest.
        hdir = 1.0 if to_right else -1.0
        angle = rng.uniform(ang_lo, ang_hi)  # negative = descending
        # Per-surface "depth aggressiveness": controls how long the
        # surface stays deep before turning up. Low → shallow surfaces,
        # high → deep surfaces. Sampling a range gives a good spread of
        # candidate depths so the search finds the true critical one.
        depth_factor = rng.uniform(0.55, 1.6)
        # Build the surface as a list of points marching towards crest.
        pts = [(x_start, y_start)]
        cx, cy = x_start, y_start
        prev_angle = angle
        max_seg = self.max_segments
        emerged = False

        for seg in range(max_seg):
            # March horizontally towards the crest by seg_len projected.
            dx = hdir * seg_len * math.cos(angle)
            dy = seg_len * math.sin(angle)
            nx, ny = cx + dx, cy + dy

            # Floor check
            if ny < y_floor - 1e-9:
                # Clamp the descent: don't go below the floor
                return None

            # Has it re-emerged at/above the ground surface?
            ty = self._interpolate_top_y(top, nx)
            if ty is not None and ny >= ty - 1e-6:
                # Interpolate the exact crossing on the last segment so
                # the surface ends exactly on the ground.
                # Linear solve along the segment for y == ground.
                cross = self._segment_ground_crossing(
                    cx, cy, nx, ny, top)
                if cross is not None:
                    pts.append(cross)
                    emerged = True
                    break
                else:
                    pts.append((nx, ty))
                    emerged = True
                    break

            pts.append((nx, ny))
            cx, cy = nx, ny

            # 3. Next segment angle: rotate upward (towards the crest)
            #    monotonically to stay concave-up / admissible. The turn
            #    rate adapts so the surface aims to re-emerge near the
            #    crest: the closer the horizontal distance to the exit
            #    range, the more strongly it turns up. This keeps the
            #    XSTABL admissibility (monotone upward rotation) while
            #    greatly improving the fraction of surfaces that emerge
            #    inside the Slope Limits.
            remaining = abs(crest_target - cx)
            total = abs(crest_target - x_start) + 1e-9
            progress = max(0.0, min(1.0, 1.0 - remaining / total))
            # depth_factor < 1 → turns up sooner (shallow); > 1 → stays
            # deeper longer (deep-seated). Raising progress to this power
            # shifts the whole turn-up schedule.
            sched = progress ** depth_factor
            target_angle = ang_lo + sched * (math.radians(55.0) - ang_lo)
            jitter = rng.uniform(-0.12, 0.18)
            angle = max(prev_angle, target_angle + jitter)  # monotone up
            angle = min(angle, math.radians(80.0))
            prev_angle = angle

        if not emerged or len(pts) < 3:
            return None

        # 4. The endpoint must daylight WITHIN THE SLOPE LIMITS. That is
        #    the whole of the rule: the limits filter the endpoint, they do
        #    not place it.
        #    v0.1.146 — one of the windows, not the span between them (D50).
        ex = pts[-1][0]
        if not _within_slope_limits(ex, sl_sets, 1e-6):
            # v0.1.261 (D263) — the one reason this generator returns None
            # that it can name; the others (floor, not emerged, budget)
            # stay anonymous for now.
            self._outside_slope_limits = getattr(
                self, "_outside_slope_limits", 0) + 1
            return None

        # Order left→right
        if pts[0][0] > pts[-1][0]:
            pts = pts[::-1]
        # Enforce strict x-monotonicity (XSTABL surfaces are single-valued
        # in x). Drop any backtracking points.
        mono = [pts[0]]
        for p in pts[1:]:
            if p[0] > mono[-1][0] + 1e-9:
                mono.append(p)
        if len(mono) < 3:
            return None

        # 5. Inside-External validation (definitive guard)
        if self._ext_poly is not None:
            from shapely.geometry import Point as _Pt
            buf = self._ext_poly.buffer(1e-6 * max(
                abs(mono[-1][0] - mono[0][0]), 1.0))
            for (px, py) in mono:
                if not buf.contains(_Pt(px, py)):
                    return None

        # 6. Optional convex-only filter (concave-up admissibility vs the
        #    entry-exit chord)
        if self.convex_only:
            x0, y0 = mono[0]
            xn, yn = mono[-1]
            if xn - x0 > 1e-9:
                for (px, py) in mono[1:-1]:
                    t = (px - x0) / (xn - x0)
                    if py > y0 + t * (yn - y0) + 1e-6:
                        return None

        return [Vertex(px, py) for (px, py) in mono]

    @staticmethod
    def _segment_ground_crossing(x0, y0, x1, y1, top):
        """Find where the segment (x0,y0)->(x1,y1) first crosses the
        ground profile, returning (x, y) or None."""
        # Sample the segment and the ground; find sign change of
        # (seg_y - ground_y).
        N = 12
        prev_t = 0.0
        prev_diff = None
        for i in range(N + 1):
            t = i / N
            sx = x0 + t * (x1 - x0)
            sy = y0 + t * (y1 - y0)
            gy = PathSearch._interpolate_top_y(top, sx)
            if gy is None:
                prev_diff = None
                prev_t = t
                continue
            diff = sy - gy
            if prev_diff is not None and prev_diff < 0 <= diff:
                # Crossing between prev_t and t — bisect a little
                a, b = prev_t, t
                for _ in range(20):
                    m = 0.5 * (a + b)
                    mx = x0 + m * (x1 - x0)
                    my = y0 + m * (y1 - y0)
                    mg = PathSearch._interpolate_top_y(top, mx)
                    if mg is None:
                        break
                    if my - mg < 0:
                        a = m
                    else:
                        b = m
                mx = x0 + b * (x1 - x0)
                mg = PathSearch._interpolate_top_y(top, mx)
                return (mx, mg if mg is not None else y1)
            prev_diff = diff
            prev_t = t
        return None

    # ------------------------------------------------------------------
    # ------------------------------------------------------------------
    @staticmethod
    def _ground_profile(ext_verts):
        """Real upper contour of the External (not the convex hull),
        sorted by x. For each distinct x, the maximum y over all edges.

        v0.1.84 — delegates to :func:`ogr_core.geometry.ground_surface`.
        This was the only one of the project's three ground-surface
        implementations that walked the edges rather than the vertices, so
        it is the one the shared function generalises; keeping a private
        copy here would have re-created the divergence that produced the
        Ej_2 anomaly.
        """
        from ogr_core.geometry import ground_surface
        if len(ext_verts) < 3:
            return list(ext_verts)
        return list(ground_surface(list(ext_verts)).vertices)

    @staticmethod
    def _interpolate_top_y(top_verts, x: float) -> Optional[float]:
        """Ground elevation at ``x`` on a profile from ``_ground_profile``.

        v0.1.114 — through :func:`envelope_y_at`. The profile steps at a
        vertical face, and returning on the first segment that spans ``x``
        answered with the branch the winding happened to put first: at the
        foot of a wall, the bench in front of it instead of its crest.
        """
        from ogr_core.geometry import Polyline, envelope_y_at
        if x < top_verts[0].x - 1e-9 or x > top_verts[-1].x + 1e-9:
            return None
        return envelope_y_at(Polyline(vertices=list(top_verts)), x)



class SimulatedAnnealingSearch(BaseSearch):
    """Hybrid Simulated Annealing (HSA) Search for non-circular surfaces.

    Implements the algorithm from:
        Su, X. (2009). Global Optimization of General Failure Surfaces
        in Slope Analysis by Hybrid Simulated Annealing.
        University of Waterloo.

    HSA = VFSA (Very Fast Simulated Annealing) + LMC (Local Monte-Carlo).

    Phase 1 — VFSA (global search):
      - Control variables: x_2..x_{N-1} and y_2..y_{N-1} parameterized
        to [0, 1] (endpoints x_1, x_N are fixed on the slope; y_1, y_N
        are computed by interpolating the External top profile at those x)
      - Bounds for x: each x_m lives in division [D_{m-1}, D_m]
      - Bounds for y: dynamic — depend on neighbouring vertices
        (Cheng 2007). y_m_min = ymin of bbox, y_m_max = min(slope,
        line through neighbours) so we don't generate self-intersecting
        surfaces by default.
      - State generation: Cauchy distribution
            r = sgn(u-0.5) · T_gen · [(1 + 1/T_gen)^|2u-1| - 1]
      - Acceptance: 1 / (1 + exp(dE/T_accept))
      - Schedule: T_k = T_0 · exp(-c · k^(1/n)), c = 8 by default
        (Su 2009 section 2.1.6, eqs. 10-11; 1 to 10 all adequate)
      - Ratio control: if accept/reject ratio > 2 → halve T_accept
        (more selective); if < 0.5 → double it (less selective)

    Phase 2 — LMC (local refinement, Greco 1996):
      - For each vertex, try 8 directional moves (N_x, N_y) ∈ {-1,0,1}²
      - On success, repeat the same direction (extrapolation)
      - On failure for all 8 directions of one vertex, shrink that
        vertex's step size by factor (1 - eps), eps=0.75 default
      - Stop when all step sizes < tolerance OR no improvement after
        a full pass over all vertices
      - The two EXTREMITIES move too (v0.1.119), in x only, with their
        y read off the ground profile so they keep daylighting; their
        travel is bounded by the Slope Limits. Su (2009) section 2.1
        counts n = 2N - 2 for exactly this reason.

    What the search may STEER by, and it is not the same as what it may
    evaluate: only surfaces that survive the post-analysis checks. See
    :meth:`_steer` — until v0.1.119 it steered by all of them, including
    the ones :attr:`SearchResult.critical` refuses to report, and that was
    defect D22.

    Convex-only mode: rejects candidate surfaces whose curvature
    changes sign (kappa < 0 anywhere), preserving downward-concave
    failure shapes typical of weak-layer slopes.
    """

    def __init__(
        self,
        method,
        initial_vertices: int = 9,
        generation_steps: int = 200,
        tolerance: float = 1e-3,
        # n_eps of the stopping criterion — Su (2009) section 2.1.7: the
        # search stops when the global optimum has not improved by more
        # than the tolerance in n_eps consecutive outer runs. Section 3.1
        # adopts N_eps = 5, which is also what the setting declares; until
        # v0.1.131 the loop broke on a hand-written 3 and nobody read the
        # setting at all (D07c(a)).
        num_fos_compared_before_stopping: int = 5,
        # c in T_k = T_0 exp(-c k^(1/n)) — Su (2009) section 2.1.6, eqs.
        # (10)-(11). Was called ``temperature_factor`` and defaulted to a
        # geometric cooling rate of 0.97 until v0.1.103; that value was
        # stored, clamped and never read, while the schedule below used a
        # hard-coded 8.0.
        temperature_coefficient: float = 8.0,
        convex_only: bool = False,
        num_slices: int = 30,
        min_area: float = 1.0,
        seed: Optional[int] = 1234,
        progress_cb=None,
        **legacy_kwargs,
    ) -> None:
        # Pre-v0.1.103 name, and it held a DIFFERENT quantity: a geometric
        # cooling rate, not the c of the exponential schedule. 0.97 and 8.0
        # are not one number in two units, so there is nothing to convert —
        # and absorbing it in silence is exactly how it came to be stored,
        # clamped and never read for eighty-odd versions.
        if "temperature_factor" in legacy_kwargs:
            raise TypeError(
                "temperature_factor was a geometric cooling rate and no "
                "analysis ever read it. Pass temperature_coefficient "
                "instead: it is the c of T_k = T_0 exp(-c k^(1/n)), which "
                "the schedule does use (Su 2009, section 2.1.6).")
        super().__init__(
            method=method, num_slices=num_slices,
            **_base_kwargs(legacy_kwargs),
        )
        self.seed = seed
        self.initial_vertices = max(4, initial_vertices)
        self.generation_steps = max(10, generation_steps)
        self.tolerance = tolerance
        # Below 1 it is not a criterion: it would stop without having
        # compared the optimum against anything.
        self.num_fos_compared_before_stopping = max(
            1, int(num_fos_compared_before_stopping))
        # Su (2009) reports 1.0 to 10.0 as the adequate range and adopts
        # 8.0; the bounds keep a stored value inside it.
        self.temperature_coefficient = max(1.0, min(10.0,
                                                    temperature_coefficient))
        self.convex_only = convex_only
        self.min_area = min_area
        # Filled in by :meth:`run` from the External boundary. Declared
        # here because guard (d) of ``_evaluate_polyline`` reads it, and a
        # candidate evaluated outside a run has to fall back to something
        # deliberate rather than to a missing attribute.
        self._top = None
        self.progress_cb = progress_cb

    def nominal_surfaces(self) -> int:
        # the steps the user asks for: the schedule makes about as many
        # (K outer loops of generation_steps // K), plus a short bootstrap
        return self.generation_steps

    # ==================================================================
    # Top-level: HSA = VFSA + LMC
    # ==================================================================
    def _run(self, project) -> SearchResult:
        # v0.1.426 (D377) — the candidates this run has evaluated, for this
        # run only: see ``_candidate``.
        self._sa_memo = self._new_memo()
        try:
            return self._run_annealing(project)
        finally:
            self._sa_memo = None

    def _run_annealing(self, project) -> SearchResult:
        result = SearchResult(method_id=self.method.METHOD_ID,
                              objective=self.objective)
        # v0.1.119 — a generator of its OWN, not ``random.seed()`` on the
        # module. The old line reproduced (it re-seeded on every run, so two
        # runs agreed) and still broke rule 5: it left the process-wide
        # stream wherever the annealing happened to leave it, so anything
        # drawing from ``random`` afterwards — another search, a
        # probabilistic sampler, a test — inherited a state decided by this
        # one. Reproducibility and non-interference are two properties, and
        # only the first one was ever checked.
        import random as _random
        rng = _random.Random(self.seed)
        try:
            xmin, ymin, xmax, ymax = project.bounding_box()
        except Exception:
            return result
        dx = xmax - xmin
        dy = ymax - ymin
        if dx < 1e-3 or dy < 1e-3:
            return result

        # External top profile (slope ground line)
        from ogr_core.geometry import BoundaryType
        ext = None
        for b in project.boundaries:
            if b.btype == BoundaryType.EXTERNAL:
                ext = b
                break
        if ext is None:
            return result
        # Real ground profile (upper contour), reused from PathSearch.
        top = PathSearch._ground_profile(ext.polyline.vertices)
        if len(top) < 2:
            return result

        # v0.1.147 — the ground profile reaches ``_evaluate_polyline`` the
        # same way ``_ext_poly`` does, and for the same reason: the guard
        # measures the sliding MASS, and a mass is bounded above by the
        # ground, not by the entry-exit chord. See guard (d) there.
        self._top = top

        # External polygon for inside-tests
        self._ext_poly = None
        try:
            from shapely.geometry import Polygon as _Poly
            self._ext_poly = _Poly(
                [(v.x, v.y) for v in ext.polyline.vertices])
            if not self._ext_poly.is_valid:
                self._ext_poly = self._ext_poly.buffer(0)
        except Exception:  # noqa: BLE001
            self._ext_poly = None

        # Locate the slope face (steepest ground segment) → toe / crest.
        # v0.1.234 (D241) — the whole collinear run, so the fixed endpoints
        # below span the slope and not one piece of it.
        face_lo, face_hi = slope_face(top, project, self.slope_limit_sets)
        face_a = top[face_lo]
        face_b = top[face_hi]
        toe_pt = face_a if face_a.y <= face_b.y else face_b
        crest_pt = face_b if face_a.y <= face_b.y else face_a

        # Fixed slip-surface endpoints near the toe and crest of the
        # slope face (the surface daylights here). These bracket the
        # SA's inner vertices.
        N = self.initial_vertices
        x1 = min(toe_pt.x, crest_pt.x)
        xN = max(toe_pt.x, crest_pt.x)

        # v0.1.119 — and the Slope Limits bracket the bracket. They used to
        # reach this search only as the mass filter in ``_best_of_masses``,
        # so a project that narrowed them past the toe or the crest got NO
        # SURFACE AT ALL: phase 1 kept starting from a pair of endpoints
        # outside the limits and every candidate it built was thrown away
        # after being analysed. A filter the generator does not know about
        # is a filter that can reject an entire search, which is the shape
        # of D21's Block Search finding as well.
        if self.slope_limits is not None:
            sl_lo, sl_hi = sorted(self.slope_limits)
            x1, xN = max(x1, sl_lo), min(xN, sl_hi)
            if xN - x1 < 1e-9:
                return result

        # Phase 1 — VFSA
        best_verts, best_fos = self._vfsa(
            project, result, x1, xN, ymin, ymax, top, N, dx, dy, rng,
        )

        # Phase 2 — LMC (local refinement, only if VFSA produced something)
        if best_verts is not None:
            best_verts, best_fos = self._lmc(
                project, result, best_verts, best_fos, ymin, ymax, top, dx,
                rng,
            )

        if self.progress_cb:
            self.progress_cb(self.generation_steps, self.generation_steps)
        return result

    # ==================================================================
    # Helpers
    # ==================================================================
    @staticmethod
    def _interp_top_y(top, x):
        if x < top[0].x or x > top[-1].x:
            return None
        for v1, v2 in zip(top[:-1], top[1:]):
            if v1.x <= x <= v2.x:
                if abs(v2.x - v1.x) < 1e-12:
                    return (v1.y + v2.y) / 2.0
                t = (x - v1.x) / (v2.x - v1.x)
                return v1.y + t * (v2.y - v1.y)
        return None

    @staticmethod
    def _is_convex(verts):
        """Check that the polyline is convex (downward-concave) — i.e.
        no sign changes in the cross-product of consecutive segments."""
        if len(verts) < 3:
            return True
        sign = None
        for i in range(1, len(verts) - 1):
            ax = verts[i].x - verts[i - 1].x
            ay = verts[i].y - verts[i - 1].y
            bx = verts[i + 1].x - verts[i].x
            by = verts[i + 1].y - verts[i].y
            cross = ax * by - ay * bx
            if abs(cross) < 1e-9:
                continue
            s = 1 if cross > 0 else -1
            if sign is None:
                sign = s
            elif s != sign:
                return False
        return True

    @staticmethod
    def _cauchy_step(u, T_gen):
        """VFSA Cauchy generator — Eq (8) in Su 2009.

            r = sgn(u-0.5) · T · [(1 + 1/T)^|2u-1| - 1]
        """
        sign = 1.0 if u >= 0.5 else -1.0
        # Numerical guard: T_gen very small → (1 + 1/T_gen) huge → overflow
        T = max(T_gen, 1e-6)
        try:
            base = 1.0 + 1.0 / T
            exponent = abs(2 * u - 1)
            # Clamp exponential argument to avoid overflow
            log_val = exponent * math.log(base)
            if log_val > 50:
                power = math.exp(50)
            else:
                power = math.exp(log_val)
            return sign * T * (power - 1.0)
        except (OverflowError, ValueError):
            # Fall back to a small random step
            return sign * T * 0.1

    def _evaluate_polyline(self, project, verts):
        """Evaluate the candidate non-circular surface. Returns
        (LEMResult, fos) or (None, None) if invalid/unphysical.

        v0.1.17 — added the same physical-admissibility guards used by
        the Path and Block searches, to stop the SA from chasing
        degenerate surfaces (tiny slivers, sawtooth shapes) that yield
        spurious sub-unity FoS values.
        """
        from ogr_core.geometry import Polyline
        from .surface import SlipSurface
        if len(verts) < 3:
            return None, None
        if self.convex_only and not self._is_convex(verts):
            return None, None

        # (a) strictly increasing in x (single-valued surface)
        for a, b in zip(verts[:-1], verts[1:]):
            if b.x <= a.x + 1e-9:
                return None, None

        # (b) interior vertices must lie below the entry-exit chord
        #     (concave-up / kinematically admissible slip mass)
        x0v, y0v = verts[0].x, verts[0].y
        xnv, ynv = verts[-1].x, verts[-1].y
        if xnv - x0v > 1e-9:
            for vv in verts[1:-1]:
                tt = (vv.x - x0v) / (xnv - x0v)
                chord = y0v + tt * (ynv - y0v)
                if vv.y > chord + 1e-6:
                    return None, None

        # (c) unimodal (single valley): y descends to a minimum then
        #     ascends — rejects sawtooth wedge shapes
        ys = [v.y for v in verts]
        imin = ys.index(min(ys))
        for a in range(1, imin + 1):
            if ys[a] > ys[a - 1] + 1e-6:
                return None, None
        for a in range(imin + 1, len(ys)):
            if ys[a] < ys[a - 1] - 1e-6:
                return None, None

        # (d) minimum area of the sliding mass (reject slivers)
        #
        # v0.1.147 — measured AGAINST THE GROUND, and no longer against the
        # entry-exit chord. The two agree only when the ground between the
        # two ends is a straight line, and the Minimum Area filter of every
        # other search is the mass ``Σ wᵢ·max(hᵢ,0)`` between surface and
        # ground (see ``_best_of_masses``).
        #
        # The direction of the old error is what decides whether this
        # matters, and it is not symmetric. Where the chord OVERSTATED the
        # mass nothing was lost: the candidate passed this guard and
        # ``_best_of_masses`` refused it moments later on the true mass, so
        # the answer never changed — A/B in one process, 75 combinations of
        # seed and threshold, not one of them different. Where the chord
        # UNDERSTATES it, nothing downstream can undo it: the surface is
        # discarded before it is ever analysed, and its declared mass
        # QUALIFIES. Measured on the slope of ``test_focus_all_searches``,
        # for a surface entering on the flat and leaving on the crest
        # plateau: chord 1245.0000 against a real mass of 1416.4286.
        #
        # The ``max(self.min_area, 0.5)`` that used to sit on the
        # comparison went with it: a floor is a filter of its own, and this
        # was the only search that had one. A project declaring 0.2 got
        # 0.5 here and 0.2 everywhere else, and a project declaring 0 could
        # not turn the guard off at all. Rule 7. Defect D51b.
        top = getattr(self, "_top", None)
        area = 0.0
        for a, b in zip(verts[:-1], verts[1:]):
            if top is not None:
                g0 = self._interp_top_y(top, a.x)
                g1 = self._interp_top_y(top, b.x)
                # Outside the ground profile there is no mass to measure,
                # and no surface to keep: guard (e) refuses it as well.
                if g0 is None or g1 is None:
                    return None, None
            else:
                # No run in progress (a candidate evaluated directly). Fall
                # back to the chord, which is what this guard used until
                # v0.1.147, rather than silently accepting everything.
                tt0 = (a.x - x0v) / (xnv - x0v) if xnv > x0v else 0.0
                tt1 = (b.x - x0v) / (xnv - x0v) if xnv > x0v else 0.0
                g0 = y0v + tt0 * (ynv - y0v)
                g1 = y0v + tt1 * (ynv - y0v)
            area += 0.5 * ((g0 - a.y) + (g1 - b.y)) * (b.x - a.x)
        if abs(area) < self.min_area:
            return None, None

        # (e) every vertex inside the External polygon (definitive guard
        #     against surfaces poking outside the soil mass)
        if getattr(self, "_ext_poly", None) is not None:
            from shapely.geometry import Point as _Pt
            buf = self._ext_poly.buffer(1e-6 * max(xnv - x0v, 1.0))
            for vv in verts:
                if not buf.contains(_Pt(vv.x, vv.y)):
                    return None, None

        poly = Polyline(vertices=verts, closed=False)
        surface = SlipSurface(polyline=poly)
        if self._focus_rejects(surface):
            # v0.1.129 — a focused annealing must not accept a move that
            # leaves the focus, or the walk would wander off it and report
            # where it landed. Rejected like any other inadmissible
            # candidate: the step is simply not taken. Defect D33.
            #
            # v0.1.426 (D377, owner's decision) — and COUNTED, in
            # ``focus_rejected``, by ``_candidate``. v0.1.187 left it out
            # because "the population of this search is K x Ngen"; measured
            # on validation case 002 (seed 1234, 300 steps) those K x Ngen
            # were 117 inner steps, while the run kept 540 surfaces (the
            # bootstrap, the VFSA walk and the local walk) and 661
            # candidates reached this method. The population is what the
            # run evaluates, and a rejection is part of its effort.
            self._sa_focus_refused = True
            return None, None
        res = self.evaluate_surface(project, surface)
        if res is None or not res.is_valid:
            return None, None
        # v0.1.17 wrote this floor to stop the search "chasing degenerate
        # surfaces [...] that yield spurious sub-unity FoS values". It was a
        # bandage over the defect fixed in v0.1.119 (see ``_steer``): those
        # surfaces are not degenerate geometry, they are surfaces the
        # m-alpha check bars from ever being the answer, and the annealing
        # was descending into them until it hit this very number. It stays
        # because a factor below 0.5 on a candidate the checks DO accept is
        # still not something to steer a random walk by, but it is no longer
        # what keeps the search out of the forbidden basin.
        if not (0.5 <= res.fos <= 100.0):
            return None, None
        return res, self.score(res)

    # ------------------------------------------------------------------
    def _steer(self, project, result, verts):
        """Evaluate a candidate, record it, and say whether it may GUIDE.

        v0.1.119 — the defect this method exists to make impossible.
        ``_evaluate_polyline`` asks for ``is_valid`` and never asked for
        ``admissible``; :attr:`SearchResult.critical` asks for both. So the
        annealing was minimising a function whose minimum sits on surfaces
        the program then refuses to publish, and the number the user saw was
        the best admissible surface it happened to cross on the way in — a
        by-product, not a result.

        Measured on the v0.1.17 test slope, ``generation_steps`` = 300:
        83-98 % of the evaluated population was inadmissible (``m_alpha <
        0.2``, Whitman & Bailey 1967), the LAST FIFTY evaluations were
        inadmissible in every seed tried, and the local phase converged to
        0.500 — the floor of the guard in ``_evaluate_polyline`` — while
        1.36 was reported. It also explains why more effort made the answer
        WORSE (1.3631 at 300 steps, 1.4341 at 1000): a bigger budget is a
        better descent into the wrong basin.

        ``optimize.py`` learned this in v0.1.104 and says it in one line:
        "optimisation chases a LOWER factor, which is exactly where
        kinematically impossible surfaces live". This search is from
        v0.1.17 and never heard it.

        The surface is still COUNTED — appended to ``evaluations`` and to
        ``valid_count`` — so ``inadmissible_count`` and ``total_count`` keep
        meaning here what they mean in the other five searches. Only the
        steering changes.

        Returns ``(result, fos)`` when the candidate may guide the search,
        ``(None, None)`` otherwise.

        v0.1.426 (D377) — evaluated, counted and kept by ``_candidate``.
        """
        res, fos = self._candidate(project, result, verts)
        if res is None:
            return None, None
        if not getattr(res, "admissible", True):
            return None, None
        return res, fos

    def _candidate(self, project, result, verts):
        """One candidate of the annealing: evaluated, counted and kept.

        v0.1.426 (D377). The one door of the bootstrap, the VFSA walk and
        the local walk, so the three count alike:

        * every candidate is an ATTEMPT; one the method refuses is
          INVALID, one the focus refuses is FOCUS_REJECTED, and one it
          analyses is VALID and is kept -- so ``attempts - total_count ==
          focus_rejected``, the identity of the other searches
          (``test_search_effort_focus_v1187``). Until this version
          ``attempts`` counted the VFSA inner steps alone (117 on case
          002, where 661 candidates were evaluated) and nothing counted a
          refusal (owner's decision, 2026-11-04);
        * a candidate this run already evaluated is NOT evaluated again
          (``_REUSE_DUPLICATES``): its recorded result is kept again and
          what the evaluation did to the run state is done again, so the
          population, the counters and the notes are those of evaluating
          it twice. At the ends of the surface ``_lmc`` moves x alone, so
          three of its eight directions give the same candidate and two
          give the current surface: measured on case 002, 102 of the 540
          kept surfaces were exact repeats. No draw of the generator
          depends on an evaluation, so the walk is the same.

        Returns ``(result, fos)``, or ``(None, None)`` when refused.
        """
        result.attempts += 1
        memo = getattr(self, "_sa_memo", None)
        key = _bits_key(c for v in verts for c in (v.x, v.y))
        seen = memo.get(key) if memo is not None else None
        if seen is None:
            def evaluate():
                self._sa_focus_refused = False
                res, fos = self._evaluate_polyline(project, verts)
                return res, fos, self._sa_focus_refused
            seen = self._recorded(evaluate)
            if memo is not None:
                memo[key] = seen
        else:
            self._replayed(seen[1])
        res, fos, focus = seen[0]
        if res is None:
            if focus:
                result.focus_rejected += 1
            else:
                result.invalid_count += 1
            return None, None
        self._keep(result, res)
        result.valid_count += 1
        return res, fos

    # ==================================================================
    # Phase 1 — Very Fast Simulated Annealing
    # ==================================================================
    @staticmethod
    def _bootstrap_parameters(n_inner, D, top, y_floor, dy, ymax,
                              x1, xN, y1, yN, rng, attempt):
        """Parameters of an admissible starting surface.

        The inner vertices are placed on a bowl hanging below the chord
        that joins the entry and exit points:

            y(t) = chord(t) - depth * sin(pi * t) ** power

        which is single-valued in x, lies below the chord and has ONE
        low point — the three conditions the admissibility filters check.
        ``depth`` and ``power`` are randomised (and the depth is shrunk
        on successive attempts) so the bootstrap still explores, while
        every candidate it produces is valid by construction.

        Returns the ``(P_X, P_Y)`` parameters in [0, 1] expected by the
        annealing, so the search continues from here unchanged.
        """
        import math as _m

        depth_cap = max(1e-6, y1 - y_floor if y1 > y_floor else 1.0)
        depth_cap = max(depth_cap, max(y1, yN) - y_floor)
        # Shrink with the attempt number: a shallower bowl always fits
        depth = depth_cap * (0.65 * (0.85 ** attempt)) * (
            0.6 + 0.4 * rng.random())
        power = 0.8 + 1.4 * rng.random()
        skew = 0.35 + 0.3 * rng.random()      # position of the low point

        P_X = []
        P_Y = []
        for m in range(1, n_inner + 1):
            # Keep x near the middle of its division, with mild jitter
            px = 0.35 + 0.3 * rng.random()
            P_X.append(px)
            xm = D[m - 1] + px * (D[m] - D[m - 1])
            t = (xm - x1) / max(xN - x1, 1e-9)
            chord = y1 + t * (yN - y1)
            # Asymmetric bowl: warp t so the low point sits at ``skew``
            tw = t ** (_m.log(0.5) / _m.log(max(skew, 1e-6))) \
                if 0 < skew < 1 else t
            drop = depth * (_m.sin(_m.pi * min(max(tw, 0.0), 1.0))
                            ** power)
            ym = chord - drop

            top_y_here = SimulatedAnnealingSearch._interp_top_y(top, xm)
            y_top = top_y_here if top_y_here is not None else ymax
            ym_max = y_top - 0.05 * dy
            ym_min = y_floor
            if ym_max <= ym_min:
                ym_max = ym_min + 0.1
            ym = min(max(ym, ym_min + 1e-9), ym_max - 1e-9)
            P_Y.append((ym - ym_min) / max(ym_max - ym_min, 1e-12))
        return P_X, P_Y

    def _vfsa(self, project, result, x1, xN, ymin, ymax, top, N, dx, dy,
              random):
        """Run the VFSA loop. Returns (best_verts, best_fos).

        ``random`` is the search's own :class:`random.Random`, not the
        module — see the note in :meth:`_run`.
        """
        from ogr_core.geometry import Vertex

        # Slope endpoint y-values (snap to top profile)
        y1 = self._interp_top_y(top, x1)
        yN = self._interp_top_y(top, xN)
        if y1 is None or yN is None:
            return None, None

        # Equi-divisions for x-bounds (Eq. 3 in Su 2009)
        # We have N vertices, so N-2 inner ones, with N-1 divisions
        D = [x1 + i * (xN - x1) / (N - 1) for i in range(N)]

        # Bounds for inner y. The lower bound must NOT plunge to the
        # bottom of the bounding box (that produces absurdly deep, narrow
        # surfaces with spurious sub-unity FoS). v0.1.17 — clamp the
        # floor near the toe elevation, allowing the surface to dip a
        # reasonable fraction of the slope height below the toe.
        y_toe = min(self._interp_top_y(top, x1) or ymin,
                    self._interp_top_y(top, xN) or ymin)
        slope_h = ymax - y_toe
        y_floor = y_toe - 0.15 * max(slope_h, 1.0)
        y_floor = max(y_floor, ymin)

        def _denormalize(P_X, P_Y):
            """Convert parameterised values in [0,1] to actual (x, y)
            coords for inner vertices."""
            inner = []
            for m in range(1, N - 1):
                # x_m within division [D_{m-1}, D_m]
                # Wait — paper says D_m = x1 + (m-1)*(xN-x1)/(N-2)
                # so for m=1 first inner vertex, x in [D_0, D_1]
                xm = D[m - 1] + P_X[m - 1] * (D[m] - D[m - 1])
                # Dynamic upper bound for y_m: interpolation between
                # neighbours (or top profile) prevents auto-intersection
                top_y_here = self._interp_top_y(top, xm)
                y_top = top_y_here if top_y_here is not None else ymax
                ym_max = y_top - 0.05 * dy  # below ground surface
                ym_min = y_floor
                if ym_max <= ym_min:
                    ym_max = ym_min + 0.1
                ym = ym_min + P_Y[m - 1] * (ym_max - ym_min)
                inner.append(Vertex(xm, ym))
            return [Vertex(x1, y1)] + inner + [Vertex(xN, yN)]

        # Initialize parameters (all in [0,1])
        n_inner = N - 2
        n = 2 * n_inner  # total control variables
        P_X = [random.random() for _ in range(n_inner)]
        P_Y = [random.random() for _ in range(n_inner)]

        # Bootstrap: build a valid initial surface.
        #
        # v0.1.39 (anomaly A5) — the previous bootstrap drew every inner
        # vertex INDEPENDENTLY at random and relied on the result
        # happening to pass the admissibility filters. The decisive one
        # is unimodality (the surface must descend to a single low point
        # and then rise): for n independently ordered values the chance
        # of that is about 2^(n-1)/n!, i.e. well under 1 % for the
        # default 9 vertices. The search therefore failed COMPLETELY for
        # unlucky seeds — 200 rejections and not a single evaluation —
        # which is exactly the reported anomaly.
        #
        # The fix is to construct the starting surface so that it
        # satisfies the constraints BY CONSTRUCTION: a bowl hanging below
        # the entry-exit chord, whose depth profile is a single smooth
        # arc. Randomness now controls the depth and the asymmetry of the
        # bowl instead of each vertex independently, so every draw is
        # admissible and the annealing always has somewhere to start.
        #
        # v0.1.119 — "admissible" above meant the geometric filters. The
        # start must now also survive the post-analysis checks, because that
        # is what the walk steers by; ``fallback`` holds the best candidate
        # that passed the geometry and failed the checks, so a model where
        # NO admissible start can be found still gets a search rather than
        # an empty result. Which end of that trade matters is settled:
        # test_annealing_bootstrap_v139 exists because returning nothing at
        # all is the worst outcome here.
        best_verts = None
        best_fos = None
        fallback = None

        def _bootstrap_try(verts):
            nonlocal best_verts, best_fos, fallback
            # v0.1.426 (D377) — counted and kept by the one door
            res, fos = self._candidate(project, result, verts)
            if res is None:
                return False
            if not getattr(res, "admissible", True):
                if fallback is None or fos < fallback[1]:
                    fallback = (verts, fos)
                return False
            best_verts, best_fos = verts, fos
            return True

        for attempt in range(60):
            P_X, P_Y = self._bootstrap_parameters(
                n_inner, D, top, y_floor, dy, ymax, x1, xN, y1, yN,
                random, attempt)
            if _bootstrap_try(_denormalize(P_X, P_Y)):
                break
        if best_verts is None:
            # Last resort: the plain random draw, in case an unusual
            # geometry defeats the constructed bowl.
            for _ in range(200):
                P_X = [random.random() for _ in range(n_inner)]
                P_Y = [random.random() for _ in range(n_inner)]
                if _bootstrap_try(_denormalize(P_X, P_Y)):
                    break
        if best_verts is None and fallback is not None:
            best_verts, best_fos = fallback
        if best_verts is None:
            return None, None

        # Initial temperatures (Su 2009 Section 2.1.3)
        T_gen = 1.0
        T_accept = best_fos  # initial acceptance T = current FoS
        c = self.temperature_coefficient

        # External annealing iterations
        K = max(4, int(self.generation_steps / 50))  # outer loop count
        Ngen0 = max(20, self.generation_steps // K)  # inner loop size

        no_improve_passes = 0
        last_best = best_fos

        for k in range(1, K + 1):
            n_accepted = 0
            n_rejected = 0
            # Inner loop: Ngen Cauchy random walks (paper has Ngen ~ 1000n
            # but we scale to user's generation_steps)
            Ngen = max(10, Ngen0 // (2 ** (k - 1)))

            for _ in range(Ngen):
                # v0.1.426 (D377) — the attempt is counted by ``_candidate``,
                # with the bootstrap's and the local walk's: v0.1.187
                # counted this inner step alone.
                # Cauchy random walk for ALL control variables
                cand_X = list(P_X)
                cand_Y = list(P_Y)
                for i in range(n_inner):
                    u = random.random()
                    r_step = self._cauchy_step(u, T_gen)
                    new_p = cand_X[i] + r_step
                    # Bounds check (Section 2.1.9): truncate to [0, 1]
                    cand_X[i] = max(0.001, min(0.999, new_p))
                for i in range(n_inner):
                    u = random.random()
                    r_step = self._cauchy_step(u, T_gen)
                    new_p = cand_Y[i] + r_step
                    cand_Y[i] = max(0.001, min(0.999, new_p))

                verts = _denormalize(cand_X, cand_Y)
                r, f = self._steer(project, result, verts)
                if r is None:
                    continue

                # Acceptance: Eq (9) in Su 2009
                dE = f - best_fos
                if dE <= 0:
                    P_accept = 1.0
                else:
                    # Guard against overflow when T_accept is very small
                    arg = dE / max(T_accept, 1e-9)
                    if arg > 50:
                        P_accept = 0.0
                    else:
                        P_accept = 1.0 / (1.0 + math.exp(arg))
                if random.random() <= P_accept:
                    P_X = cand_X
                    P_Y = cand_Y
                    if f < best_fos - self.tolerance:
                        best_fos = f
                        best_verts = verts
                    n_accepted += 1
                else:
                    n_rejected += 1

            # ---- Schedule (Eqs 10-11) ----
            try:
                exp_arg = -c * (k ** (1.0 / max(n, 1)))
                exp_arg = max(-50.0, exp_arg)
                cooling = math.exp(exp_arg)
            except (OverflowError, ValueError):
                cooling = 0.5
            T_accept = max(1e-6, T_accept * cooling)
            T_gen = max(1e-6, T_gen * cooling)

            # ---- Ratio control (Section 2.1.8) ----
            if n_rejected > 0:
                ratio = n_accepted / n_rejected
                if ratio > 2.0:
                    T_accept *= 0.5
                elif ratio < 0.5:
                    T_accept *= 2.0

            # ---- Stopping criterion (Section 2.1.7) ----
            # n_eps is the setting, not a constant: "if there has not been
            # any visible improvement for the global optimum in the previous
            # n_eps consecutive runs, the algorithm is to be stopped"
            # (Su 2009, section 2.1.7).
            if best_fos < last_best - self.tolerance:
                last_best = best_fos
                no_improve_passes = 0
            else:
                no_improve_passes += 1
            if no_improve_passes >= self.num_fos_compared_before_stopping:
                break

            if self.progress_cb:
                self.progress_cb(k * Ngen0, K * Ngen0)

        return best_verts, best_fos

    # ==================================================================
    # Phase 2 — Local Monte-Carlo (Greco 1996, Su 2009 Section 2.2)
    # ==================================================================
    def _lmc(
        self, project, result, verts, fos, ymin, ymax, top, dx, random,
    ):
        """Local Monte-Carlo refinement of the surface from VFSA.

        v0.1.119 — the two extremity vertices are control variables here,
        as they are in the formulation: Su (2009) section 2.1 counts
        ``n = 2N - 2`` degrees of freedom precisely because "the two
        extremity points of the failure surface can only move along the
        slope line" — they move, on a line. This search froze them at the
        toe and the crest of the steepest ground segment and never touched
        them again, so on the v0.1.17 test slope every surface it could
        express entered and left within x = [30.00, 50.00] while the
        critical circle daylights at 30.03 and 51.45. Freeing them took the
        worst of seven seeds from 1.3781 to 1.1862.

        An endpoint moves in x only; its y is read off the ground profile,
        so it keeps daylighting. Its travel is bounded by the Slope Limits
        when the project declares them — which is where they finally reach
        the GENERATION of this search and not only the mass filter in
        ``_best_of_masses``.
        """
        from ogr_core.geometry import Vertex

        if len(verts) < 4:
            return verts, fos

        # Step sizes per vertex (one per (vertex, axis))
        # Initial step ~ 5% of dx
        step_x = [0.05 * dx for _ in verts]
        step_y = [0.05 * dx for _ in verts]
        eps = 0.75   # step reduction factor per Su 2009
        min_step = self.tolerance * dx * 0.1

        # Where an endpoint is allowed to travel to.
        end_lo, end_hi = top[0].x, top[-1].x
        if self.slope_limits is not None:
            sl_lo, sl_hi = sorted(self.slope_limits)
            end_lo, end_hi = max(end_lo, sl_lo), min(end_hi, sl_hi)

        # 8 cardinal+diagonal directions
        DIRS = [
            (-1, -1), (-1, 0), (-1, 1),
            ( 0, -1),          ( 0, 1),
            ( 1, -1), ( 1, 0), ( 1, 1),
        ]

        # v0.1.173 (D117) — given a name of its own. This is a budget of the
        # SEARCH and shares nothing with the branch solver's inner budget in
        # ``interslice``, which is what the Maximum iterations setting now
        # reaches; until this version the two were spelled alike, so a grep
        # for one landed on the other. The old spelling is deliberately not
        # written out here: a comment that names it is a grep hit again.
        LMC_MAX_PASSES = 15  # hard cap on outer LMC passes
        max_total_evals = 2 * self.generation_steps  # hard cap on # of evals
        evals_done = 0

        def _moved(cand, i, Nx, Ny, Rx, Ry):
            """The i-th vertex displaced, or None if the move is not one.

            An endpoint slides along the ground: only x is a degree of
            freedom, y follows the profile.
            """
            x = cand[i].x + Nx * Rx * step_x[i]
            if i == 0 or i == len(cand) - 1:
                if not (end_lo <= x <= end_hi):
                    return None
                y = self._interp_top_y(top, x)
                if y is None:
                    return None
                return Vertex(x, y)
            return Vertex(x, cand[i].y + Ny * Ry * step_y[i])

        def _ordered(cand, i):
            """x still strictly increasing around the moved vertex."""
            if i > 0 and cand[i].x <= cand[i - 1].x:
                return False
            if i < len(cand) - 1 and cand[i].x >= cand[i + 1].x:
                return False
            return True

        for pass_idx in range(LMC_MAX_PASSES):
            improved_anywhere = False
            for i in range(len(verts)):
                if evals_done >= max_total_evals:
                    return verts, fos

                # Skip vertex if its step has already shrunk below threshold
                if step_x[i] < min_step and step_y[i] < min_step:
                    continue

                # ---- Exploration phase ----
                best_dir = None
                best_local_fos = fos
                best_cand = None
                Rx = random.uniform(-0.5, 0.5)
                Ry = random.uniform(-0.5, 0.5)
                if abs(Rx) < 0.1: Rx = 0.1 if Rx >= 0 else -0.1
                if abs(Ry) < 0.1: Ry = 0.1 if Ry >= 0 else -0.1

                for (Nx, Ny) in DIRS:
                    if Nx == 0 and Ny == 0:
                        continue
                    cand = [Vertex(v.x, v.y) for v in verts]
                    moved = _moved(cand, i, Nx, Ny, Rx, Ry)
                    if moved is None:
                        continue
                    cand[i] = moved
                    if not _ordered(cand, i):
                        continue
                    r, f = self._steer(project, result, cand)
                    evals_done += 1
                    if r is None:
                        continue
                    if f < best_local_fos - self.tolerance:
                        best_local_fos = f
                        best_dir = (Nx, Ny)
                        best_cand = cand
                    if evals_done >= max_total_evals:
                        if best_cand is not None:
                            verts = best_cand
                            fos = best_local_fos
                        return verts, fos

                if best_cand is not None:
                    # ---- Extrapolation phase ----
                    verts = best_cand
                    fos = best_local_fos
                    improved_anywhere = True
                    Nx, Ny = best_dir
                    for _ in range(5):  # cap extrapolation
                        if evals_done >= max_total_evals:
                            return verts, fos
                        cand = [Vertex(v.x, v.y) for v in verts]
                        moved = _moved(cand, i, Nx, Ny, Rx, Ry)
                        if moved is None:
                            break
                        cand[i] = moved
                        if not _ordered(cand, i):
                            break
                        r, f = self._steer(project, result, cand)
                        evals_done += 1
                        if r is None or f >= fos - self.tolerance:
                            break
                        verts = cand
                        fos = f
                else:
                    # No direction improved → shrink steps for this vertex
                    step_x[i] *= (1.0 - eps)
                    step_y[i] *= (1.0 - eps)

            if not improved_anywhere:
                # Check if all step sizes are below threshold
                all_done = all(
                    step_x[i] < min_step and step_y[i] < min_step
                    for i in range(len(verts))
                )
                if all_done:
                    break

        return verts, fos
