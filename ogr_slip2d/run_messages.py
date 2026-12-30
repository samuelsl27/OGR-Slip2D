# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
What the runs that are not one analysis say: the transient factor-of-safety
history and the back analysis, and the runner when it cannot build a search,
with stable codes (v0.1.352, D335). The drawdown level sweep is the core's
(``ogr_core.statistics.messages``).

Their warnings and ``notes["error"]`` were English sentences; each is a code
here with that English, so the sentence is the one the engine wrote, and the
interface translates it. A reason the seepage solver gave is nested with its
own code (``ogr_core.fem.messages``).

Codes are ``run.*``.

Author: Samuel Sáez López
"""
from __future__ import annotations

from ogr_core.messages import Coded, MessageSpec, coded

TRANSIENT_NO_STAGES = "run.transient_no_stages"
TRANSIENT_NO_FIELD = "run.transient_no_field"
TRANSIENT_INITIAL_NOT_CONVERGED = "run.transient_initial_not_converged"
TRANSIENT_NO_COUPLING = "run.transient_no_coupling"
BACK_ONLY_FOR = "run.back_only_for"
BACK_TARGET_POSITIVE = "run.back_target_positive"
BACK_SEARCH_FAILED = "run.back_search_failed"
BACK_NONE = "run.back_none"
BACK_ENVELOPE = "run.back_envelope"
BACK_ENVELOPE_LEFT_OUT = "run.back_envelope_left_out"
BACK_COMPOSITE_LEFT_OUT = "run.back_composite_left_out"
# v0.1.428 (D396) -- the user's surfaces join the back analysis, and with
# them three things it did not say
BACK_NOT_CIRCULAR_LEFT_OUT = "run.back_not_circular_left_out"
BACK_INADMISSIBLE_GOVERNED = "run.back_inadmissible_governed"
#: v0.1.634 (D492) -- with ``critical_includes_inadmissible`` on
BACK_GOVERNED_BY_INADMISSIBLE = "run.back_governed_by_inadmissible"
BACK_USER_GOVERNS = "run.back_user_governs"
BACK_ALL_INADMISSIBLE = "run.back_all_inadmissible"
# v0.1.441 (D418) -- the two surfaces a back analysis does not analyse: the
# one that already reaches the target, and the one the force does not touch
BACK_UNTOUCHED_LEFT_OUT = "run.back_untouched_left_out"
BACK_NONE_ABOVE_TARGET = "run.back_none_above_target"
BACK_NONE_UNTOUCHED = "run.back_none_untouched"
BACK_SURFACE_ABOVE_TARGET = "run.back_surface_above_target"
BACK_SURFACE_UNTOUCHED = "run.back_surface_untouched"
BACK_SUPPORTS = "run.back_supports"
# v0.1.516 (D467) -- with Bishop, the force above the centre of the circle
BACK_ABOVE_CENTRE_LEFT_OUT = "run.back_above_centre_left_out"
BACK_NONE_ABOVE_CENTRE = "run.back_none_above_centre"
BACK_SURFACE_ABOVE_CENTRE = "run.back_surface_above_centre"
SWEEP_ENABLE_DRAWDOWN = "run.sweep_enable_drawdown"
SEARCH_NOT_BUILT = "run.search_not_built"

#: The sentence a back-analysed surface carries when its envelope did not
#: settle (``back_analysis.ENVELOPE_NOT_SETTLED_NOTE`` reads it from here).
ENVELOPE_NOT_SETTLED = (
    "The strength envelope depends on the normal stress, and on at least one "
    "slice the stress it is read at did not settle on the stress the method "
    "resolves at the target factor of safety; the surface was left out rather "
    "than back-analysed at a point the method does not use.")

RUN_NOTES = {s.code: s for s in (
    MessageSpec(TRANSIENT_NO_STAGES,
                "This project has no transient groundwater stages, so there is "
                "no factor-of-safety history to compute. Turn on Transient "
                "Groundwater and define the stages first."),
    MessageSpec(TRANSIENT_NO_FIELD,
                "The groundwater analysis produced no field: {why}"),
    MessageSpec(TRANSIENT_INITIAL_NOT_CONVERGED,
                "The initial steady state of the transient analysis did not "
                "converge, so every stage starts from an unconverged field "
                "(see each stage's initial-state warning)."),
    MessageSpec(TRANSIENT_NO_COUPLING,
                "No material takes its pore pressure from the finite-element "
                "seepage field, so the stage factors of safety would ignore the "
                "computed water pressures entirely."),
    MessageSpec(BACK_ONLY_FOR,
                "Back analysis is only available for {methods}.",
                kinds=(("methods", "method_list"),)),
    MessageSpec(BACK_TARGET_POSITIVE,
                "The target factor of safety must be positive."),
    MessageSpec(BACK_SEARCH_FAILED, "search failed: {error}"),
    MessageSpec(BACK_NONE,
                "No surface could be back-analysed. Check the target factor of "
                "safety and the search settings."),
    MessageSpec(BACK_ENVELOPE, ENVELOPE_NOT_SETTLED),
    MessageSpec(BACK_ENVELOPE_LEFT_OUT,
                "{n} surface(s) were left out: " + ENVELOPE_NOT_SETTLED),
    MessageSpec(BACK_COMPOSITE_LEFT_OUT,
                "{n} composite surface(s) were left out: back analysis is "
                "written in the circular form of the method, which does not "
                "hold on the straight stretches of a composite. Turn "
                "Composite Surfaces off to back-analyse this model, and read "
                "the result as being about circular surfaces only."),
    MessageSpec(BACK_NOT_CIRCULAR_LEFT_OUT,
                "{n} surface(s) were left out: Bishop's back analysis takes "
                "moments about the centre of a circle, and these are not "
                "circles. Choose Janbu or Janbu Corrected to back-analyse "
                "them."),
    MessageSpec(BACK_INADMISSIBLE_GOVERNED,
                "{n} surface(s) that the post-analysis checks reject (m-alpha, "
                "tension) needed more force than any admissible one, and were "
                "left out: a surface that cannot be the critical one cannot "
                "govern the support either."),
    MessageSpec(BACK_GOVERNED_BY_INADMISSIBLE,
                "The surface that needs the most force is one the "
                "post-analysis checks reject (m-alpha, tension): the project "
                "lets an inadmissible surface be the critical one, and the "
                "back analysis follows it."),
    MessageSpec(BACK_USER_GOVERNS,
                "The surface that needs the most force is one the user "
                "defined by hand, not one the search generated."),
    MessageSpec(BACK_ALL_INADMISSIBLE,
                "The post-analysis checks (m-alpha, tension) reject every "
                "surface the run analysed; as for the critical surface, the "
                "back analysis then reports the one that needs the most "
                "force among them all."),
    # "target factor", not "of safety": under a design standard the target
    # is an over-design factor, and these are said in both cases.
    MessageSpec(BACK_UNTOUCHED_LEFT_OUT,
                "{n} surface(s) below the target factor were left out: the "
                "force at elevation {y:.7g} does not touch their sliding mass, "
                "so it cannot raise their factor. Check them separately, or "
                "move the force."),
    MessageSpec(BACK_NONE_ABOVE_TARGET,
                "Every surface that could be back-analysed already reaches "
                "the target factor: no support force is needed."),
    MessageSpec(BACK_NONE_UNTOUCHED,
                "The force at elevation {y:.7g} does not touch the sliding "
                "mass of any of the {n} surface(s) below the target factor, "
                "so no support force is reported: each of those masses "
                "meets the ground over part of the range of elevations "
                "{lo:.2f} to {hi:.2f}."),
    MessageSpec(BACK_SURFACE_ABOVE_TARGET,
                "This surface already reaches the target factor "
                "({factor:.4g}): it needs no support force."),
    MessageSpec(BACK_SURFACE_UNTOUCHED,
                "The force at elevation {y:.7g} does not touch the sliding "
                "mass of this surface, which meets the ground between "
                "elevations {lo:.2f} and {hi:.2f}: no support force is "
                "reported."),
    MessageSpec(BACK_ABOVE_CENTRE_LEFT_OUT,
                "{n} surface(s) below the target factor were left out: with "
                "Bishop, the force at elevation {y:.7g} is above the centre "
                "of their circle, so its moment turns the mass the way it "
                "slides and no force into the slope can raise their factor. "
                "Check them separately, or move the force below their "
                "centre."),
    MessageSpec(BACK_NONE_ABOVE_CENTRE,
                "With Bishop, the force at elevation {y:.7g} is above the "
                "centre of the circle of each of the {n} surface(s) below "
                "the target factor that it touches, so no support force is "
                "reported: its moment turns the mass the way it slides, and "
                "no force into the slope can raise their factor."),
    MessageSpec(BACK_SURFACE_ABOVE_CENTRE,
                "With Bishop, the force at elevation {y:.7g} is above the "
                "centre of this circle ({yc:.7g}): its moment turns the mass "
                "the way it slides, so no force into the slope can raise its "
                "factor, and no support force is reported."),
    MessageSpec(SEARCH_NOT_BUILT, "Could not build the search for: {methods}",
                kinds=(("methods", "method_list"),)),
    MessageSpec(BACK_SUPPORTS,
                "The back analysis supports {methods}, not {method}.",
                kinds=(("methods", "method_list"), ("method", "method_id"))),
    MessageSpec(SWEEP_ENABLE_DRAWDOWN,
                "Enable Rapid Drawdown analysis in Project Settings > "
                "Groundwater > Advanced first."),
)}


def run_note(code: str, **args) -> Coded:
    """The note ``code`` with ``args``: its English sentence, carrying the
    code and the values."""
    return coded(RUN_NOTES, code, **args)
