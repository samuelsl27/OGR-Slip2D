# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
The one place an analysis is configured from a project.

v0.1.77. Everything here used to live inside ``_ComputeWorker`` in
``ogr_gui/main_window.py``, which meant it lived inside a ``QThread`` —
so the only way to run a project *as the user configured it* was through
the graphical interface. ``ogr_cli.compute`` therefore read nothing from
``project.settings`` at all: it deserialised the geometry and the
materials and built its own search from command-line defaults.

That failed silently and on the unsafe side in three separate ways:

- **rapid drawdown** was never applied, so a terminal run of a drawdown
  project reported the ordinary factor of safety (noted as pending in the
  changelogs of v0.1.72, v0.1.74 and v0.1.75);
- **design-standard partial factors** were never applied, so the analysis
  used unfactored c', φ' and γ;
- a **finite-element seepage field** is not serialised into the ``.ogr``,
  and the pore-pressure lookup falls back to ``u = 0``, so the run
  reported a dry slope.

Plus everything that merely gave a *different* answer: four of the six
search strategies unreachable, the convergence settings, the seed, the
admissibility checks, and the number of slices.

The design rule this module exists to enforce is the one
``rapid_drawdown.wrap_for_drawdown`` already stated about itself: a
method must be instantiated in exactly ONE place, because a second place
that forgets a wrapper reports a different number without saying so. This
module is that place; the GUI worker and the CLI are both callers.

No Qt anywhere in this file — that is what makes it shareable.
"""
from __future__ import annotations

import math
from typing import Callable, Optional

from ogr_core.geometry import BoundaryType
from ogr_core.messages import method_note

from .methods import method_registry
from .methods.gle import interslice_function
from .processes import pooled
from .rapid_drawdown import check_drawdown_settings, wrap_for_drawdown
from .support_integration import (reversed_support_notes,
                                  uncontributing_support_notes)
from .yield_acceleration import DEFAULT_K_MAX

from . import method_note_messages as MN
from . import search_note_messages as SN
from . import setting_messages as SM
from . import note_messages as N
from .note_messages import nested_note as _nested
from .run_messages import (BACK_SUPPORTS, BACK_TARGET_POSITIVE,
                           SEARCH_NOT_BUILT, SWEEP_ENABLE_DRAWDOWN, run_note)
from .note_messages import note as _note

#: v0.1.348 (D335) -- a note about one method's surface, with its code; the
#: caller puts the method in front with ``method_note``
_mnote = MN.method_note_text

__all__ = [
    "AnalysisOutcome",
    "build_method",
    "build_search",
    "AnalysisNotConfigured",
    "check_analysis_settings",
    "daylight_tangent_note",
    "grid_edge_note",
    "lambda_fallback_notes",
    "reversed_support_notes",
    "run_analysis",
    "settings_warnings",
    "uncontributing_support_notes",
]

# Methods that take an interslice force function and a λ bracket. Keyed
# by METHOD_ID rather than by class so the mapping survives a rename, and
# so the registry stays the single list of what exists.
_LAMBDA_METHODS = ("spencer", "gle_morgenstern_price")
_INTERSLICE_METHODS = ("gle_morgenstern_price",)

# v0.1.98 — the methods that PRESCRIBE the inter-slice inclination, and so
# are the only ones for which "is Z the effective or the total inter-slice
# force?" is a question at all. Spencer and GLE solve for the inclination
# and are insensitive to the split; Bishop and Janbu assume it horizontal.
_PRESCRIBED_THETA_METHODS = (
    "lowe_karafiath", "corps_engineers_1", "corps_engineers_2",
    # v0.1.586 (D501) -- its recursion is the family's: whether E is the
    # effective or the total interslice force is a question for it too
    "janbu_generalized")

# v0.1.174 — the methods whose iteration on the factor of safety passes
# through the Aitken extrapolator, and so are the only ones the Steffensen
# setting can reach. Three of the nine, measured rather than read: the six
# that are missing split into three reasons, and the note below needs all
# three because "it does not apply" is not a reason.
#
# Bishop is here for its CIRCULAR branch only. ``_general_moment_fos``,
# the path a non-circular surface takes, relaxes at 50 % instead and has
# never mentioned Steffensen — so the "(Bishop, Janbu)" label the ficha
# proposes says something about Bishop that only holds on circles.
_STEFFENSEN_METHODS = ("bishop_simplified", "janbu_simplified",
                       "janbu_corrected")
_STEFFENSEN_CIRCULAR_ONLY = ("bishop_simplified",)

# Searches that return a polyline and never a circle. Not the complement
# of ``CIRCULAR_METHODS``: Auto Refine and the Particle Swarm are in BOTH
# families, so for those two the answer is a property of the PAIR and the
# question is asked through ``is_auto_refine_non_circular``. The swarm is
# deliberately NOT treated as non-circular here even when the Surface Type
# says so, because its particles ARE circles and the polyline is what the
# optimisation makes of the winners afterwards (settings.py) — Bishop has
# circles to accelerate on that run, and a note that said otherwise would
# be false. A missing note costs less than a wrong one.
_POLYLINE_ONLY_SEARCHES = ("block", "path", "simulated_annealing")

# Searches that enumerate rather than draw at random. Seeding them would
# mean handing an argument they can only ignore.
_DETERMINISTIC_SEARCHES = ("grid", "auto_refine")

# v0.1.129 — the Minimum Area filter's fallback, PER SEARCH, for when the
# project leaves the field empty. It is a map and not one number because
# the seven branches below had grown seven different fallbacks (0.5 for
# Auto Refine, 2.0 for the Block Search, 1.0 for the rest), and 76 models
# of the reference bank ride on whichever their branch happens to use.
# Collapsing them to a single value would move published rows for a reason
# that has nothing to do with the defect this closes. Defect D51.
_MIN_AREA_FALLBACK = {
    "grid": 1.0,
    "slope": 1.0,
    "auto_refine": 0.5,
    "block": 2.0,
    "path": 1.0,
    "particle_swarm": 1.0,
    "simulated_annealing": 1.0,
}


def effective_min_area(search_settings, search_method: Optional[str] = None
                       ) -> float:
    """The Minimum Area the search will filter with.

    What the model declares, or, when it declares nothing (``None``), the
    fallback of its search method in :data:`_MIN_AREA_FALLBACK`. A declared
    0 is a value: it switches the filter off.

    v0.1.412 (D369) — the analysis door read ``min_area or fallback``, so a
    declared 0 became 1 in the Grid Search, 2 in the Block Search and 0.5
    in Auto Refine, the same as an empty field. Public so that the dialog
    shows the value that applies instead of keeping its own copy of the
    rule. ``search_method`` overrides the one in the settings, for a
    dialog whose choice has not been written yet.
    """
    declared = search_settings.min_area
    if declared is not None:
        return float(declared)
    return min_area_fallback(search_method or search_settings.search_method)


def min_area_fallback(search_method) -> float:
    """The Minimum Area a search filters with when the model declares none.

    Takes the method's id or its ``SearchMethod`` member. v0.1.412 (D369)
    — public so that the dialog's unchecked row says what will apply.
    """
    return _MIN_AREA_FALLBACK.get(getattr(search_method, "value",
                                          search_method), 1.0)


class AnalysisOutcome:
    """What one call to :func:`run_analysis` produced.

    ``results`` maps method id to :class:`~ogr_slip2d.search.SearchResult`.
    ``factor_report`` is the design-standard report (empty when the
    standard is disabled). ``warnings`` collects anything the run decided
    to carry on through — an unknown method id, mostly. It exists because
    the code this replaced answered an unknown id with a bare
    ``continue``, and the method simply vanished from the results with no
    trace at all.
    """

    __slots__ = ("results", "factor_report", "warnings", "project")

    def __init__(self, results, factor_report, warnings, project) -> None:
        self.results = results
        self.factor_report = factor_report
        self.warnings = warnings
        #: The project actually analysed (``prepare_analysis_project``): the
        #: FACTORED copy when a design standard is on, a copy with its own
        #: materials when a Generalized Anisotropic rule links one, and
        #: otherwise THE CALLER'S OWN PROJECT, unmodified -- nothing is
        #: copied when nothing has to change. So it is not a snapshot: an
        #: edit made to the caller's project after the run shows in it.
        #: v0.1.440 (D419) — this said "never the caller's project", which
        #: holds only with a standard; a reader that took it for the model
        #: of the run would have read the model of now.
        self.project = project

    def __iter__(self):
        """So ``results, report = run_analysis(...)`` keeps working."""
        return iter((self.results, self.factor_report))


# ======================================================================
def check_analysis_settings(project) -> list[str]:
    """Every reason ``project`` cannot be analysed as configured.

    Empty list when it can. Refusing beats returning a plausible number
    computed from settings that were quietly dropped — that is the whole
    argument of ``check_drawdown_settings``, generalised.
    """
    problems: list[str] = []

    why = check_drawdown_settings(project)
    if why:
        problems.append(why)

    # v0.1.491 (D429) -- a search or a sampling method this build does not
    # know (a file of a newer version, or edited by hand). ``build_search``
    # ran any of them as a Grid Search and the probabilistic analysis as
    # Monte Carlo: another number, said nowhere. The lists are the core's
    # enumerations, not a copy. The sampling method is asked only when the
    # probabilistic analysis is on, which is the one run that reads it.
    from ogr_core.project.settings import SearchMethod
    _search = project.settings.search.search_method
    _known = [m.value for m in SearchMethod]
    if _search not in _known:
        problems.append(SM.setting_note(
            SM.SEARCH_UNKNOWN, method=format(_search, ""),
            available=", ".join(_known)))
    _st = project.settings.statistics
    if getattr(_st, "probabilistic_analysis", False):
        from ogr_core.statistics import SamplingMethod
        _known = [m.value for m in SamplingMethod]
        if _st.sampling_method not in _known:
            problems.append(SM.setting_note(
                SM.SAMPLING_UNKNOWN, method=format(_st.sampling_method, ""),
                available=", ".join(_known)))

    # v0.1.202 — a grid built with a type (``value_type=``) that the
    # groundwater method contradicts: the method decides how the values
    # are read, and reading them one way while the caller meant the other
    # is the quiet wrong answer this function exists to refuse.
    grid = getattr(project, "water_pressure_grid", None)
    declared = getattr(grid, "declared_type", None)
    if declared is not None:
        from ogr_core.hydraulic.water_pressure_grid import (
            method_for_value_type, value_type_for_method)
        method = project.settings.groundwater.method
        current = value_type_for_method(method)
        if current is not None and current != declared:
            # v0.1.350 (D335) -- one code per value type: its name is a
            # word of the sentence
            problems.append(SM.setting_note(
                SM.GRID_TYPE_MISMATCH + declared.value, method=method,
                wanted=method_for_value_type(declared)))

    # v0.1.77 — ``pore_pressure`` answers 0.0 when the finite-element
    # field is missing, so computing without one reports a dry slope in
    # silence. The guard turns that into a refusal.
    #
    # v0.1.78 — the field is now written to the .ogr, so the common cause
    # is gone: reopening a solved project no longer loses it. The guard
    # stays because the remaining causes are real — a project saved by an
    # older version, a mesh regenerated since (which clears the field,
    # main_window.py), or a model where the groundwater analysis was
    # simply never run. Only the wording changed: it used to blame the
    # file format, which is no longer true.
    problems.extend(_shadow_setting_problems(project))

    # v0.1.260 (D259) — a technique the optimiser does not have.
    from ogr_core.project.rules import optimize_technique_refusal
    _technique = optimize_technique_refusal(project.settings.search)
    if _technique is not None:
        problems.append(_technique.message)

    # v0.1.531 (D261) -- a tolerance the Optimize Surfaces walk can never
    # meet (0, below 0, NaN) or always meets (+inf). The API refused the
    # first three with a bound of its own and a file or a script was taken
    # without a word; this is the core's rule, which the API asks too.
    # Asked always, as the technique is: the menu's Optimize reads it with
    # the search's checkbox off.
    from ogr_core.project.rules import optimize_tolerance_refusal
    _tolerance = optimize_tolerance_refusal(project.settings.search)
    if _tolerance is not None:
        problems.append(_tolerance.message)

    # v0.1.577 (D495) -- the two caps of the multimodal Particle Swarm
    # (OGR-Core v0.2.30): a count below 1 or not whole, a factor of safety
    # not above 0 or not finite. The core's rules, which the API and the
    # dialog ask too. Asked always, whether or not the multimodal mode is on,
    # as the core's rules read the value alone.
    from ogr_core.project.rules import (
        pso_max_minima_fos_refusal, pso_max_minima_refusal,
    )
    for _cap_rule in (pso_max_minima_refusal, pso_max_minima_fos_refusal):
        _cap = _cap_rule(project.settings.search)
        if _cap is not None:
            problems.append(_cap.message)

    # v0.1.579 (D546) -- the height of the water in the tension crack over
    # its own boundary (OGR-Core v0.2.31): finite and at least 0. The core's
    # rule, which the API asks too and whose range the dialog keeps. Asked
    # always, as the core's rule reads the height whatever the mode.
    from ogr_core.project.rules import tension_crack_height_refusal
    _tc_height = tension_crack_height_refusal(project.tension_crack_properties)
    if _tc_height is not None:
        problems.append(_tc_height.message)

    # v0.1.543 (D473) -- a minimum λ below the floor of the calibrated grid
    # (``MIN_LAMBDA_FLOOR``, -1.5) gave exactly what the floor gives: the λ
    # search of Spencer and GLE never went lower. The core's rule, which the
    # API and the dialog ask too. Asked always, as the tolerance is: a
    # setting that does nothing is refused where it is read, and a .ogr
    # keeps its value (no migration, D182).
    from ogr_core.project.rules import lambda_range_refusal
    _lambda = lambda_range_refusal(project.settings.advanced)
    if _lambda is not None:
        problems.append(_lambda.message)

    # v0.1.584 (D544, D500, D501) -- the four settings of OGR-Core 0.2.32:
    # the user angle of Corps of Engineers #1, the form of the Ordinary
    # method's pore-water force, the line of thrust of Janbu's generalized
    # procedure, and the force of an end-anchored support at its head. The
    # core's rules, which the API and the dialogs ask too. Asked always, as
    # the lambda floor is: a file keeps its value (no migration, D182) and a
    # value no method can honour is refused where it is read.
    from ogr_core.project.rules import (
        corps1_interslice_angle_refusal, janbu_gps_thrust_ratio_refusal,
        ordinary_pore_force_refusal, support_force_at_head_refusal,
    )
    for _rule in (corps1_interslice_angle_refusal,
                  ordinary_pore_force_refusal,
                  janbu_gps_thrust_ratio_refusal):
        _why = _rule(project.settings.advanced)
        if _why is not None:
            problems.append(_why.message)
    for _support in getattr(project, "supports", None) or []:
        _why = support_force_at_head_refusal(_support)
        if _why is not None:
            problems.append(_why.message)

    # v0.1.261 (D262) — a grid with two overlapping Slope Limit windows,
    # whose radius rule is measured on separate windows only.
    from ogr_core.project.rules import slope_limit_windows_refusal
    _windows = slope_limit_windows_refusal(project.settings.search)
    if _windows is not None:
        problems.append(_windows.message)

    # v0.1.199 — a line load normal (or at an angle) to the boundary takes
    # its direction from the ground surface at its point; off the ground it
    # has none. It used to be applied vertically in silence.
    from ogr_core.loads.loads import BOUNDARY_RELATIVE, line_load_direction
    for _load in getattr(project, "line_loads", None) or []:
        if _load.orientation in BOUNDARY_RELATIVE:
            try:
                line_load_direction(project, _load)
            except ValueError as exc:
                # the core's refusal, with its code, nested
                from ogr_core.messages import as_nested
                problems.append(SM.setting_note(
                    SM.LINE_LOAD_MOVE, reason=as_nested(
                        exc.args[0] if exc.args else str(exc))))

    from ogr_core.materials import PorePressureType
    uses_fem = [m.name for m in project.materials
                if getattr(m, "pore_pressure", None) == PorePressureType.FEM_SEEPAGE]
    field = getattr(project, "seepage_result", None)
    if uses_fem and (field is None or not field.pore_pressure):
        problems.append(SM.setting_note(SM.FEM_FIELD_MISSING,
                                        materials=", ".join(uses_fem)))

    # v0.1.232 (D109) — Block Search objects whose kind their geometry
    # cannot be, or an object inside the lateral extent of a Polyline. Asked
    # only for the Block Search, which is the only search that reads them.
    if project.settings.search.search_method == "block":
        from ogr_core.project.rules import block_objects_refusal
        _why = block_objects_refusal(project)
        if _why is not None:
            problems.append(_why.message)

    # v0.1.219 (D206) — the seismic coefficients of a model that did not come
    # through the API or the dialog (a file, a script): the same rule those
    # two ask, so a negative kh, which the methods would apply as a force
    # into the slope, is refused with its reason rather than computed.
    from ogr_core.project.rules import seismic_coefficient_refusal
    _seis = getattr(project, "seismic", None)
    if _seis is not None and getattr(_seis, "enabled", False):
        for _name in ("kh", "kv"):
            _why = seismic_coefficient_refusal(_name,
                                               getattr(_seis, _name, 0.0))
            if _why is not None:
                problems.append(_why.message)

    # v0.1.242 (D226a) — the permanent-action factors the slicer applies to
    # the weight of each slice, from a file or a script that did not come
    # through the dialog or the API. Only with the standard on: off, nothing
    # reads them.
    _ds = getattr(project.settings, "design_standard", None)
    if _ds is not None and getattr(_ds, "enabled", False):
        from ogr_core.project.rules import design_action_factors_refusal
        _why = design_action_factors_refusal(_ds)
        if _why is not None:
            problems.append(_why.message)
        # v0.1.245 (D226d) — and the seismic coefficients the factored copy
        # will carry: kh and kv times the seismic factor must still be
        # coefficients (a critical-coefficient search does not apply it).
        _f = float(getattr(_ds, "factor_seismic", 1.0))
        _sa = getattr(project.settings, "seismic", None)
        _seeks = bool(_sa is not None and (getattr(_sa, "compute_ky", False)
                                           or getattr(_sa, "newmark", False)))
        if (_f != 1.0 and not _seeks and _seis is not None
                and getattr(_seis, "enabled", False)):
            for _name in ("kh", "kv"):
                _why = seismic_coefficient_refusal(
                    _name, _f * float(getattr(_seis, _name, 0.0)))
                if _why is not None:
                    from ogr_core.messages import as_nested
                    problems.append(SM.setting_note(
                        SM.DESIGN_SEISMIC, factor=_f,
                        reason=as_nested(_why.message)))

    # v0.1.218 (D209) — a strength model that cannot be computed with: an
    # Anisotropic Strength Function saved as interpolated points before
    # v0.1.218, whose rows would now be read as ranges, or a table of ranges
    # that is not one. The rule lives in ``ogr_core.project.rules``.
    # v0.1.225 (D218) — and a Generalized Anisotropic material that still
    # links an anisotropic surface, whose ranges would now be read in
    # another frame.
    from ogr_core.project.rules import (generalized_links_refusal,
                                        generalized_surfaces_refusal,
                                        material_surface_refusal,
                                        strength_model_refusal)
    for _mat in project.materials:
        _why = strength_model_refusal(getattr(_mat, "strength", None),
                                      getattr(_mat, "name", None))
        if _why is not None:
            problems.append(_why.message)
        _why = material_surface_refusal(_mat)
        if _why is not None:
            problems.append(_why.message)
        # v0.1.228 (D218b) — a rule that links a material the project no
        # longer has, the material itself or another Generalized one.
        _why = generalized_links_refusal(_mat, project.materials)
        if _why is not None:
            problems.append(_why.message)
        # v0.1.249 (D231b) — a joint by surface whose surface is gone.
        _why = generalized_surfaces_refusal(_mat, project)
        if _why is not None:
            problems.append(_why.message)

    return problems


def _shadow_setting_problems(project) -> list[str]:
    """Refuse to run on a settings object carrying a retired field name.

    Until v0.1.103 six settings existed twice — the name the interface
    showed and the name the engine read — and assigning the second one is
    what a script did when it thought it was configuring the search. The
    names are gone, but a dataclass takes any attribute you hand it
    without a word, so ``s.path_num_paths = 300`` would still look like a
    setting and still reach nothing. Refusing is the only answer that
    cannot be mistaken for having worked.

    v0.1.156 — the version comes from the entry rather than from these two
    sentences. They both said v0.1.103, which was already false for
    ``path_optimize`` (v0.1.104) and would have been false again for
    ``block_multiple_groups``. A refusal that misdates the removal sends
    the reader to the wrong changelog. (``block_multiple_groups`` left the
    registry in v0.1.233, D99: it is a live field again, with the
    reference's meaning.)
    """
    from ogr_core.project.settings import _SHADOW_FIELDS

    s_search = project.settings.search
    out = []
    for name in _SHADOW_FIELDS:
        if name not in vars(s_search):
            continue
        _old_default, survivor, version = _SHADOW_FIELDS[name]
        value = getattr(s_search, name)
        # v0.1.350 (D335) -- with its code; the value as the f-string
        # showed it, so a value that JSON cannot hold travels as text
        shown = format(value, "")
        if survivor is None:
            out.append(SM.setting_note(SM.SHADOW_REMOVED, name=name,
                                       value=shown, version=version))
        else:
            out.append(SM.setting_note(SM.SHADOW_RENAMED, name=name,
                                       value=shown, version=version,
                                       survivor=survivor))
    return out


def settings_warnings(project, method_ids=()) -> list[str]:
    """Settings this project sets that the chosen analysis cannot honour.

    Not a refusal: the analysis is valid, it just does less than the
    Project Settings pages suggest, or it rests on a declaration the
    geometry disagrees with. Saying so is the minimum rule 7 asks when a
    control cannot be honoured.
    """
    notes: list[str] = []
    # v0.1.464 (D357) -- none of the global convergence settings reaches
    # Sarma's method; said once when it is in the run (rule 7)
    if "sarma" in (method_ids or ()) and non_vertical_skip(project) is None:
        notes.append(method_note("sarma", _mnote(
            MN.SARMA_OWN_SETTINGS, count=project.settings.sarma.num_slices)))
    # v0.1.121 — facts about the weak layers of the model. Asked once, here,
    # because they cannot change while the model is analysed and a per-surface
    # version of the same sentence would arrive thousands of times.
    from .weak_layers import weak_layer_model_warnings
    notes.extend(weak_layer_model_warnings(project))
    # v0.1.122 — and the same for the equivalent-fluid retaining walls,
    # for the same reason and asked the same way: once per analysis.
    from .retaining_wall_notes import retaining_wall_notes
    notes.extend(retaining_wall_notes(project, method_ids))
    # v0.1.123 — the Ito-Matsui pile row, and the *location of force*
    # setting, which two types now offer and which therefore stopped
    # belonging to either of them.
    from .helical_anchor_notes import helical_anchor_notes
    from .ito_matsui_notes import ito_matsui_notes
    from .support_notes import force_location_notes
    notes.extend(ito_matsui_notes(project, method_ids))
    notes.extend(helical_anchor_notes(project, method_ids))
    notes.extend(force_location_notes(project, method_ids))
    # v0.1.149 — where a support's property set had to be guessed: an
    # instance that names no set while its class has several, or names
    # one the project no longer holds (D66).
    from .support_notes import support_identity_notes
    notes.extend(support_identity_notes(project, method_ids))
    # v0.1.231 (D227) -- where a support reads an Infinite Strength soil,
    # which the bond readers take as zero.
    from .support_notes import infinite_strength_notes
    notes.extend(infinite_strength_notes(project, method_ids))
    # v0.1.127 — the seismic modes change WHICH surface is reported, so
    # anything downstream that consumes "the critical surface" is now
    # consuming a different one. The probabilistic and sensitivity runs
    # are the case that matters: they take statistics of the factor of
    # safety of the surface the deterministic run chose, which under the
    # Ky objective is the factor of the LOWEST-Ky surface and not the
    # lowest factor. That is a defensible thing to want and a terrible
    # thing to get by accident.
    #
    # v0.1.235 (D92) — and now also per sample. Until this version the
    # Global Minimum and sensitivity samples were evaluated with a bare
    # search whose objective was always the factor of safety, so on a
    # circle with two sliding masses a sample chose its mass by factor of
    # safety while the deterministic run had chosen by Ky. The samples go
    # through ``build_evaluator`` now, which carries the seismic mode, and
    # the sentence below holds for them too.
    seismic_cfg = getattr(project.settings, "seismic", None)
    if seismic_cfg is not None and seismic_cfg.needs_ky:
        stats = project.settings.statistics
        if (getattr(stats, "probabilistic_analysis", False)
                or getattr(stats, "sensitivity_analysis", False)):
            notes.append(_note(N.SEISMIC_STATISTICS))
    s_search = project.settings.search
    if (s_search.search_method == "slope"
            and s_search.slope_limit_left is not None
            and s_search.slope_limit_right is not None):
        notes.append(_note(N.SLOPE_SEARCH_LIMITS))
    # v0.1.146 — the second set of Slope Limits is defined ON TOP of the
    # first, never instead of it, so a second set on its own describes
    # nothing this engine can apply. Said out loud rather than dropped
    # silently: a window the user typed and the analysis ignored is
    # exactly the failure rule 7 exists for.
    if ((s_search.slope_limit_left_2 is None)
            != (s_search.slope_limit_right_2 is None)):
        notes.append(_note(N.SLOPE_LIMITS_ONE_SIDE))
    elif (s_search.slope_limit_left_2 is not None
            and (s_search.slope_limit_left is None
                 or s_search.slope_limit_right is None)):
        notes.append(_note(N.SLOPE_LIMITS_SECOND_ALONE))
    # v0.1.261 (D262) — and a set that lies inside the other. The two sets
    # are ranges an end may daylight in (D50), so the inner one admits no
    # end the outer one does not: as a filter it does nothing, which is
    # rule 7. Not for the grid, which refuses any overlap outright
    # (``check_analysis_settings``); and partial overlap gets no note,
    # because there the union is wider than either set and it does act.
    from ogr_core.project.rules import (slope_limit_windows,
                                        slope_limit_windows_overlap)
    if (s_search.search_method != "grid"
            and slope_limit_windows_overlap(s_search) == "nested"):
        (_a0, _a1), (_b0, _b1) = slope_limit_windows(s_search)
        _inner, _outer = (((_b0, _b1), (_a0, _a1))
                          if _b1 - _b0 <= _a1 - _a0
                          else ((_a0, _a1), (_b0, _b1)))
        # The one place the second window acts on its own: Path Search
        # starts in the window nearest the toe (``PathSearch._run``).
        notes.append(_note(
            N.SLOPE_LIMITS_NESTED_PATH if s_search.search_method == "path"
            else N.SLOPE_LIMITS_NESTED,
            inner_lo=_inner[0], inner_hi=_inner[1],
            outer_lo=_outer[0], outer_hi=_outer[1]))
    # Anything the stored model carried that could not be migrated. It is
    # a note and not a refusal: the analysis is valid, it simply did not
    # honour a value the file still mentions.
    #
    # Not a field of the dataclass, so it does not survive a project that
    # is rebuilt from its own dictionary — which happens only when design
    # factors are enabled, and costs the note, never the result.
    notes.extend(getattr(s_search, "_migration_notes", []) or [])
    notes.extend(_failure_direction_note(project))
    notes.extend(_surface_type_notes(s_search))
    notes.extend(_auto_refine_vertex_notes(project))
    notes.extend(_block_group_notes(project))
    notes.extend(_block_angle_notes(project))
    notes.extend(_base_angle_ceiling_notes(project))
    notes.extend(_base_angle_scope_notes(project, method_ids))
    notes.extend(_optimize_notes(s_search))
    notes.extend(_undrained_profile_notes(project))
    notes.extend(_focus_notes(project))
    notes.extend(_interslice_convention_notes(project, method_ids))
    notes.extend(_max_iterations_scope_notes(project, method_ids))
    notes.extend(_steffensen_scope_notes(project, method_ids))
    notes.extend(_tension_floor_notes(project, method_ids))
    return notes


def _tension_floor_notes(project, method_ids) -> list[str]:
    """Say that the floor of a base in tension is off (v0.1.566, D536).

    The setting moves the factor of safety (``tests/
    test_tension_setting_v1566.py``: Corps #2 1.42216 -> 1.39766 on
    problem 51), and with it on, the run says which bases it floored
    (:func:`tension_zero_strength_note`). With it off the methods do not
    look for those bases at all, so this is the only place the choice is
    seen next to the result (D-4 of the interface guide). Only off is said:
    on is the default and the reference program's, and a note on every run
    would be read by nobody. Not when the run asks for Sarma alone, which
    does not read it."""
    if bool(getattr(project.settings.advanced, "zero_strength_in_tension",
                    True)):
        return []
    if not any(m != "sarma" for m in (method_ids or ())):
        return []
    return [_note(N.TENSION_FLOOR_OFF)]


def _max_iterations_scope_notes(project, method_ids) -> list[str]:
    """What Maximum iterations does and does not reach. Defect D117.

    v0.1.173. One setting, one name, and five loops that are not the same
    loop. Spencer and GLE are where the gap was widest: until this version
    the value bounded their OUTER search for the inter-slice inclination and
    nothing else, while the fixed point they actually solve — one branch
    solve per sample of that search — ran on a module constant no setting
    could reach. It is wired now (:func:`interslice.branch_budget`), and
    wiring it did NOT make the name true on its own: the budget is FLOORED
    at ``MAX_PASSES``, so every value at or below the floor still leaves the
    inner loop exactly where it was. Which of those two happened is a fact
    about the run, and saying it is the minimum rule 7 asks.

    WHY IT IS SILENT AT THE DEFAULT, which is the opposite of what
    :func:`_block_group_notes` decided and so is worth the sentence. That
    one fires whatever its count says, on the grounds that the control it
    describes is equally inert at every value — "a three is as much a claim
    by the panel as a seven". This control is not inert: above the floor it
    is honoured. So the note belongs to a run where the user moved the
    value, and the standing fact — which method reaches which loop — belongs
    on the control itself, where Project Settings shows it without an
    analysis having to be run first. A note that fires on every sound run is
    a note nobody reads, which is what ``test_efp_wall_v1122`` asserts with
    ``quiet == []``.

    The default is read from the dataclass field and not written here: a 50
    spelled out in this function is a sentence that starts lying the day the
    default moves.
    """
    from dataclasses import fields as dataclass_fields

    from ogr_core.project.settings import MethodsSettings

    from .interslice import MAX_PASSES, branch_budget

    if not any(m in _LAMBDA_METHODS for m in (method_ids or ())):
        return []
    value = int(project.settings.methods.max_iterations)
    default = next(f.default for f in dataclass_fields(MethodsSettings)
                   if f.name == "max_iterations")
    if value == default:
        return []
    budget = branch_budget(value)
    if budget <= MAX_PASSES:
        return [_note(N.MAX_ITERATIONS_FLOORED, value=value,
                      passes=MAX_PASSES)]
    return [_note(N.MAX_ITERATIONS_RAISED, value=value, passes=MAX_PASSES,
                  budget=budget)]


def _run_returns_circles(s_search) -> bool:
    """Whether the surfaces this search hands the methods are circles.

    NOT the complement of ``NON_CIRCULAR_METHODS``. Auto Refine and the
    Particle Swarm belong to both families, so for them the answer is a
    property of the PAIR — which is the whole argument
    :func:`is_auto_refine_non_circular` was written to hold in one place,
    reused here rather than asked again.
    """
    from ogr_core.project.settings import (SearchMethod,
                                           is_auto_refine_non_circular)

    try:
        SearchMethod(s_search.search_method)
    except (KeyError, ValueError):
        # an unknown id: refused by ``check_analysis_settings`` (D429)
        return True
    if is_auto_refine_non_circular(s_search):
        return False
    return s_search.search_method not in _POLYLINE_ONLY_SEARCHES


def _steffensen_honouring(project, method_ids) -> tuple:
    """Which of ``method_ids`` actually pass the switch to an iteration.

    Exposed as its own function because the note below and the test that
    guards it must not each own a copy of the rule: a note that disagrees
    with the engine is the defect this closes, one layer up.
    """
    circles = _run_returns_circles(project.settings.search)
    return tuple(m for m in (method_ids or ())
                 if m in _STEFFENSEN_METHODS
                 and (circles or m not in _STEFFENSEN_CIRCULAR_ONLY))


def _steffensen_scope_notes(project, method_ids) -> list[str]:
    """What Accelerate convergence does and does not reach. Defect D115.

    v0.1.174. The switch is saved to the .ogr, it defaults to ON, and
    ``build_method`` hands it to all nine methods through ``lem_kwargs``.
    Three of them read it. The other six store it in an attribute nobody
    consults, which is rule 7 in the form that gives the user no way to
    notice: not a control that does nothing, but a FILE that claims
    something the analysis did not do.

    It is NOT wired, and the reason is measured rather than argued
    (changelog v0.1.159). Bishop's pattern copied literally makes the
    branch WORSE — lambda = 1.2269 at 1e-10 goes from 171 passes to 430 —
    and at lambda = 2.0 it kills it outright, because the state of
    ``solve_branch`` is not F but the pair (F, X), and extrapolating F
    leaves X behind. Extrapolating the pair together buys 1.4 to 1.6x and
    moves 8 of 8 numbers at the shipped tolerance. So the honest close is
    to say the scope out loud, and this note is half of it; the other half
    is the label, which says it without an analysis having to be run.

    WHY IT SPEAKS ONLY WHEN NOTHING HONOURED IT, which is narrower than the
    ficha asks and is the same argument :func:`_max_iterations_scope_notes`
    makes for its own silence. The ficha wants a note whenever Spencer or
    GLE are active with the switch on; measured against the reference bank
    that is 82 of 91 models, because the default is ON and every model in
    the bank carries it. A note that fires on nine runs in ten is a note
    nobody reads — ``test_efp_wall_v1122`` asserts exactly that with
    ``quiet == []``. What is worth interrupting for is the case where the
    setting reached NOTHING, which is the rule 7 condition itself, and the
    standing fact — which method reaches which loop — belongs on the
    control, where Project Settings shows it for free.

    The reach is asked of :func:`_steffensen_honouring` and not restated
    here, and the surface type is part of the question: Bishop accelerates
    its circular branch only, so a Block or Path search reduces the three
    methods that honour the switch to two.
    """
    if not project.settings.advanced.iterate_steffensen:
        return []              # nothing is being promised, so nothing is owed
    asked = tuple(method_ids or ())
    if not asked or _steffensen_honouring(project, asked):
        return []

    # Said separately because it is the surprising half: Bishop IS a method
    # that accelerates, and on this run it is not one.
    blind = [m for m in asked if m in _STEFFENSEN_CIRCULAR_ONLY]
    return [_note(N.STEFFENSEN_NOTHING_BISHOP if blind
                  else N.STEFFENSEN_NOTHING, methods=", ".join(asked))]


def _block_group_notes(project) -> list[str]:
    """What the Block Search group settings do — and do not do — here.

    v0.1.156, defect D07c(b). ``block_num_groups`` is read in exactly one
    place — the branch of ``BlockSearch._run`` that tiles OGR's implicit
    region — and that branch runs only when the model carries no
    ``BLOCK_SEARCH_OBJECT`` at all. With one drawn, the vertices come from
    the objects and the count configures nothing. It fires whatever the
    count says, including its default of three: a three is as much a claim
    by the panel as a seven, and the control is equally inert under both.

    v0.1.233, defect D100 — the other half, which 0.1.156 was not asked to
    write. With NO object drawn the search does run, but over a region OGR
    chose (a box over the slope face tiled into vertical bands, one random
    vertex in each) and not over anything the model says: the reference
    requires at least one object and offers no fallback, so nothing about
    that region can be calibrated against it. That is said on every such
    run. The count was relabelled «Implicit Region Bands» in the same
    version, because «Number of Groups» was the name of the reference's
    Multiple Groups, which it is not.

    v0.1.233, defect D99 — and two silences of Multiple Groups itself (rule
    7): the box is on but every object carries the same Group ID, which is
    one group and the same search as the box off; or the box is on with no
    object drawn, where there are no ids to split by.
    """
    from ogr_core.geometry import BoundaryType, block_groups

    s_search = project.settings.search
    if s_search.search_method != "block":
        return []
    objects = [b for b in project.boundaries
               if b.btype == BoundaryType.BLOCK_SEARCH_OBJECT]
    drawn = len(objects)
    multiple = bool(getattr(s_search, "block_multiple_groups", False))
    notes = []
    if drawn == 0:
        notes.append(_note(N.BLOCK_NO_OBJECT,
                           bands=s_search.block_num_groups))
        if multiple:
            notes.append(_note(N.BLOCK_MULTIPLE_NO_OBJECT))
        return notes
    # v0.1.232 (D109) — this used to say that every trial surface takes ONE
    # vertex from each object, which stopped being true when the Polyline
    # started giving two points and the stretch between them.
    notes.append(_note(N.BLOCK_BANDS_IGNORED, drawn=drawn,
                       bands=s_search.block_num_groups))
    if multiple:
        parts = block_groups(objects, True)
        if len(parts) == 1:
            notes.append(_note(N.BLOCK_ONE_GROUP, group_id=parts[0][0]))
    return notes


def _block_angle_notes(project) -> list[str]:
    """What the Block Search does with the projection angles, said.

    v0.1.256, defect D237. Until this version the search straightened a
    pair written backwards with ``min``/``max`` and calculated with any
    angle at all, and nothing said either. The rule and its wording live
    in ``ogr_core.project.rules.block_angle_notes``; this asks it with the
    side the face is on, which only the geometry can answer
    (``failure_direction.model_crest_is_on_the_right``). Notes, not
    refusals: the owner decided on 2026-10-04 that angles outside the
    reference's limits are reported and used. Scoped like
    :func:`_block_group_notes`: only a Block Search reads the angles.
    """
    from ogr_core.project.rules import block_angle_notes

    from .failure_direction import model_crest_is_on_the_right

    s_search = project.settings.search
    if s_search.search_method != "block":
        return []
    return [n.message for n in block_angle_notes(
        s_search, model_crest_is_on_the_right(project))]


def _base_angle_ceiling_notes(project) -> list[str]:
    """When the base-angle ceiling is not a loose ceiling but no ceiling.

    v0.1.158, defect D106. ``_base_angle_ok`` discards a clipped surface
    whose steepest slice base passes ``max_base_angle_deg``, but it reads
    that setting through ``if not (0.0 < limit < 90.0): return True`` — so
    the two ends of the spin box's own range do not loosen the ceiling,
    they REMOVE it. The control offers 90.0 as its maximum and one
    decimal, which makes "90" look like the laxest setting available when
    it is the only one that switches the check off entirely.

    Scoped the way :func:`_block_group_notes` is scoped, and for the same
    reason: it says nothing unless this model's arrangement is one where
    the setting was going to do something. ``_base_angle_ok`` only ever
    applies to surfaces a weak layer has clipped, so on a model with no
    weak layer the value is inert whatever it says, there is nothing to
    switch off, and a note on every run would be noise.

    Like the block-group note it fires whatever the value is within that
    scope, because 90.0 typed by hand and 90.0 arrived at by loading a
    file are the same silence.
    """
    from .weak_layers import weak_layer_bands

    try:
        limit = float(project.settings.advanced.max_base_angle_deg)
    except (AttributeError, TypeError, ValueError):
        return []
    if 0.0 < limit < 90.0:
        return []
    bands = weak_layer_bands(project)
    if not bands:
        return []
    return [_note(N.BASE_ANGLE_NO_CEILING, limit=limit, n=len(bands))]


def _base_angle_scope_notes(project, method_ids=()) -> list[str]:
    """Which of the TWO base-angle ceilings governs, and over what.

    v0.1.190, defect D110. There are two, they have different scopes, and
    the one with a name and a control is the one that reaches less:

    * ``max_base_angle_deg`` — 80 deg by default, a spin box in Project
      Settings > Advanced, and ``search._base_angle_ok`` applies it ONLY
      to surfaces a weak layer has clipped. Its docstring says why, and
      that reasoning is not being revisited here;
    * the m-alpha check — no control over its number, and under
      ``phi = 0`` ``m_alpha`` degenerates to ``cos(alpha)`` exactly, so
      ``checks.M_ALPHA_LIMIT`` becomes a bare ceiling of
      ``acos(0.2) = 78.5`` deg on EVERY surface of the methods
      ``checks.M_ALPHA_SCREENED`` covers.

    So someone who types 45 still has 78.5 over everything else, and
    someone who types 85 over a weak layer has 78.5 there too. Nothing
    said either, which is rule 7: a control that does not do what its
    name says.

    A SEPARATE function from :func:`_base_angle_ceiling_notes` and not a
    widening of it, for four reasons, and the fourth is the one that
    decides. The scopes differ (D106 speaks only when the value is
    degenerate; this speaks at any value). The subjects differ (D106:
    "the control switched itself off"; this: "there are two and here is
    which governs"). The file's own precedent is one subject per function.
    And D106's docstring is a CLOSED argument for D106 — widening it
    would mean rewriting that argument to cover a case it does not
    reason about.

    The ceiling is CALCULATED from :data:`~ogr_slip2d.checks.M_ALPHA_LIMIT`
    and the default is read from the dataclass field, neither is typed:
    move either one and this note moves with it, which is the difference
    between a sentence about the code and a sentence beside it.
    """
    from .checks import M_ALPHA_LIMIT, M_ALPHA_SCREENED
    from .weak_layers import weak_layer_bands

    adv = getattr(getattr(project, "settings", None), "advanced", None)
    try:
        limit = float(adv.max_base_angle_deg)
    except (AttributeError, TypeError, ValueError):
        # Same silence as ``_base_angle_ok``, which swallows a bad value
        # and carries on. A note that raised where the engine shrugs would
        # be a note that disagrees with the thing it describes.
        return []
    try:
        default = float(type(adv).__dataclass_fields__[
            "max_base_angle_deg"].default)
    except Exception:                                    # noqa: BLE001
        default = 80.0

    screening = bool(getattr(adv, "check_m_alpha", False))
    ceiling = math.degrees(math.acos(M_ALPHA_LIMIT))
    bands = weak_layer_bands(project)

    # The m-alpha clause, exact about the switch AND about which methods
    # the screen reaches. Since v0.1.189 it does not reach all of them,
    # and a note that said "every method" would be the shape of the defect
    # D104 closed: a sentence aimed at the wrong family.
    hit = sorted(set(method_ids or ()) & M_ALPHA_SCREENED)
    miss = sorted(set(method_ids or ()) - M_ALPHA_SCREENED)
    if not screening:
        clause = _nested(N.M_ALPHA_CLAUSE_OFF)
        governs = _nested(N.BASE_GOVERNS_NONE)
    elif method_ids and not hit:
        clause = _nested(N.M_ALPHA_CLAUSE_UNSCREENED,
                         methods=", ".join(miss))
        governs = _nested(N.BASE_GOVERNS_NONE)
    else:
        named = ", ".join(hit) if hit else ", ".join(sorted(M_ALPHA_SCREENED))
        clause = (_nested(N.M_ALPHA_CLAUSE_ON_PARTIAL, m_alpha_limit=M_ALPHA_LIMIT,
                          ceiling=ceiling, named=named,
                          methods=", ".join(miss))
                  if miss else
                  _nested(N.M_ALPHA_CLAUSE_ON, m_alpha_limit=M_ALPHA_LIMIT,
                          ceiling=ceiling, named=named))
        governs = (_nested(N.BASE_GOVERNS_M_ALPHA, ceiling=ceiling,
                           limit=limit)
                   if limit >= ceiling else
                   _nested(N.BASE_GOVERNS_SETTING, ceiling=ceiling,
                           limit=limit))

    if bands:
        return [_note(N.BASE_ANGLE_SCOPE_WEAK, n=len(bands), limit=limit,
                      clause=clause, governs=governs)]
    if abs(limit - default) > 1e-9:
        return [_note(N.BASE_ANGLE_SCOPE_NO_WEAK, limit=limit,
                      clause=clause)]
    # Default value and no weak layer: the setting was going to do nothing
    # and nobody chose it, so there is nothing to report. A note on every
    # run of every model is the noise D106 was scoped to avoid.
    return []


_GUIDED_SEARCHES = ("simulated_annealing", "particle_swarm")


def _focus_notes(project) -> list[str]:
    """What a focus object cannot promise on a guided search.

    v0.1.129. Every search honours the focus objects now (defect D33),
    but "honours" means two different things depending on how a search
    produces candidates. The five that draw INDEPENDENT candidates — Grid,
    Slope, Auto Refine, Block, Path — lose yield to a focus and nothing
    else. The two GUIDED ones walk from candidate to candidate, so the
    focus filters the path as well as the destination and can cut the walk
    off before it starts.

    Measured on a four-layer slope, Simulated Annealing against a tangent
    to a boundary 15 m below the toe: nothing found at tolerances 2, 5 and
    10, and at 12 and above the identical unfocused answer. There is no
    middle, because the bootstrap builds its starting surface from a depth
    and SHRINKS that depth on each retry, walking away from a deep tangent
    instead of towards it. So the search can report no mechanism while a
    surface satisfying the focus demonstrably exists — which is worth a
    sentence, since "none found" and "none exists" look identical in a
    result window.

    A note and not a refusal: the analysis is valid and the focus IS
    applied. See tests/test_focus_all_searches_v1129.py.
    """
    active = [f for f in getattr(project, "focus_objects", [])
              if f.enabled and f.valid]
    if not active:
        return []
    if project.settings.search.search_method not in _GUIDED_SEARCHES:
        return []
    return [
        _note(N.FOCUS_GUIDED)]


def _interslice_convention_notes(project, method_ids) -> list[str]:
    """What TOTAL inter-slice forces cost on a slope with water over it.

    v0.1.144, defect D20. The three methods that prescribe the inter-slice
    inclination are formulated in TOTAL inter-slice forces by default, and
    that is what reproduces every published factor of safety for the
    family — USACE (2003) EM 1110-2-1902 §G-5a states its own worked
    example is in total forces, and this engine reproduces that example
    slice by slice. It has one consequence, and it is not a defect: over a
    slope with standing water, raising the water adds a purely HORIZONTAL
    force to every vertical face, so an assumption that forces the
    resultant to lie at θ demands a vertical increment that the water does
    not supply. The factor of safety then depends on the depth of the
    pond, and on Duncan and Wright (2005) figure 6.27 the march loses its
    root altogether.

    A note and not a refusal: the analysis is the one the standard
    describes, and the alternative is one click away. The way out is
    published with the case — Duncan and Wright's equivalent procedure,
    buoyant unit weights and no water at all, which removes the face
    thrust there is nothing to do with and lands within 0.012 % of the
    ponded analysis in effective forces.

    Measured in ``tests/test_interslice_split_v1117.py``; the reasoning
    for the default is in ``MethodsSettings.interslice_forces``.
    """
    from ogr_core.geometry import ground_surface
    from ogr_core.hydraulic.ponded_water import ponded_water_level_at

    if not any(m in _PRESCRIBED_THETA_METHODS for m in (method_ids or ())):
        return []
    if getattr(project.settings.methods, "interslice_forces",
               "total") != "total":
        return []
    external = project.external_boundary()
    if external is None:
        return []
    vertices = list(ground_surface(external).vertices)
    if len(vertices) < 2:
        return []
    # Relative to the relief of the model, never absolute: the same
    # millimetre is nothing in a dam and everything in a laboratory slope.
    relief = max(v.y for v in vertices) - min(v.y for v in vertices)
    tol = 1e-4 * max(relief, 1e-9)
    # The vertices alone would miss a pond that covers only the middle of
    # a long face, so the midpoints go in too.
    probes = [(v.x, v.y) for v in vertices]
    probes += [(0.5 * (a.x + b.x), 0.5 * (a.y + b.y))
               for a, b in zip(vertices, vertices[1:])]
    ponded = False
    for x, y_ground in probes:
        level = ponded_water_level_at(project, x)
        if level is not None and level > y_ground + tol:
            ponded = True
            break
    if not ponded:
        return []
    return [_note(N.INTERSLICE_PONDED)]


def _undrained_profile_notes(project) -> list[str]:
    """Materials whose undrained profile reaches zero inside the model.

    An undrained strength that varies linearly with depth is a straight
    line, and a straight line crosses zero. Where it does, the material
    has NO shear strength: the solver floors the local cohesion at zero
    (``BishopSimplified._local_c_phi``), so nothing negative ever reaches
    the equilibrium, but a search that looks above that elevation finds
    surfaces with a factor of zero and reports one as the minimum.

    That is what the law says, not a defect. It is worth a note because
    the elevation where it happens is not visible in the three numbers the
    material dialog shows, and because the Cutoff cannot prevent it: with
    a rising profile the Cutoff is a maximum.

    Measured on verification problem 29 (Duncan 2000), whose published
    profile — 100 psf at elevation −20 ft, +9.8 psf/ft — reaches zero at
    −9.8 while the model runs up to +22.
    """
    extents = _material_y_extents(project)
    if not extents:
        return []
    notes: list[str] = []
    for mat in project.materials:
        span = extents.get(mat.id)
        if span is None:
            continue
        y_min, y_max = span
        st = getattr(mat, "strength", None)
        rate = (getattr(st, "params", None) or {}).get("cohesion_change")
        c_ref = getattr(st, "_C_REF", None)
        if rate is None or c_ref is None or rate == 0.0:
            continue
        c0 = st.params.get(c_ref, 0.0)
        # A cutoff only helps on the side the line falls towards, and only
        # when it is enabled and non-negative.
        if (getattr(st, "cutoff_enabled", False) and rate < 0.0
                and st.params.get("cutoff", 0.0) >= 0.0):
            continue
        d0 = -c0 / rate            # depth at which the line reaches zero
        if st.MODEL_ID == "undrained_depth_datum":
            y0 = st.params.get("datum", 0.0) - d0
            # rate > 0: the line falls going UP, so the dead zone is above
            # y0; rate < 0: it falls going DOWN, and the zone is below.
            reaches = y0 < y_max if rate > 0.0 else y0 > y_min
            if reaches:
                notes.append(_note(
                    N.UNDRAINED_ZERO_ABOVE if rate > 0.0
                    else N.UNDRAINED_ZERO_BELOW,
                    name=mat.name, y0=y0, y_min=y_min, y_max=y_max))
        elif 0.0 < d0 < (y_max - y_min):
            # Layer-top and distance-to-slope measure a depth that cannot
            # be negative, so only a FALLING profile can reach zero.
            notes.append(_note(N.UNDRAINED_ZERO_DEPTH, name=mat.name,
                               d0=d0, depth=y_max - y_min))
    return notes


def _material_y_extents(project) -> dict:
    """{material id: (y_min, y_max)} from the planar subdivision.

    The MODEL's own range would be the easy answer and it is the wrong
    one: on verification problem 84 the foundation's steepest profile
    reaches zero exactly at the crest of the EMBANKMENT, twenty feet above
    any soil the profile describes. Asking where the material actually is
    keeps the note about soil that exists.

    Falls back to the external boundary for a project whose regions cannot
    be resolved, which is the state a half-built model is in.
    """
    try:
        regions = project.resolve_regions()
    except Exception:                                        # noqa: BLE001
        regions = []
    out: dict = {}
    for region in regions or []:
        mid = getattr(region, "material_id", None)
        ys = [v.y for v in region.polygon.vertices]
        if mid is None or not ys:
            continue
        lo, hi = min(ys), max(ys)
        if mid in out:
            out[mid] = (min(out[mid][0], lo), max(out[mid][1], hi))
        else:
            out[mid] = (lo, hi)
    if out:
        return out
    ys = [v.y for b in project.boundaries
          if b.btype == BoundaryType.EXTERNAL
          for v in b.polyline.vertices]
    if not ys:
        return {}
    return {m.id: (min(ys), max(ys)) for m in project.materials}


#: Search methods Optimize Surfaces can be applied to. The reference makes
#: the option available for Surface Type = Non-Circular, and these are the
#: three non-circular strategies this program implements.
# v0.1.126 — the swarm joins them. Its particles are circles, but the
# optimisation is what turns each minimum into a non-circular surface,
# and the reference is explicit that optimisation is "strongly
# recommended with PSO, particularly in the case of multiple mins".
_OPTIMIZABLE_SEARCHES = ("block", "path", "simulated_annealing",
                         "particle_swarm")


def _surface_type_notes(s_search) -> list[str]:
    """When the Surface Type and the Search Method disagree.

    v0.1.128. Closing D32 gave the Auto Refine the non-circular search its
    settings had been promising, but the shape of that defect is not
    unique to it: the two controls are stored independently and nothing
    ever compared them, so ``non_circular`` + ``grid`` still asks for
    non-circular surfaces and gets circles. The method is what runs — it
    is the method that owns an algorithm — and a run whose Surface Type
    says otherwise has to say so out loud, because the alternative is a
    result that looks like agreement between the two families.

    The reference bank carries no such pair today (checked: 141
    circular+grid, 33 non_circular+path, 6 non_circular+block, 6
    non_circular+particle_swarm, 4 circular+auto_refine), so this note
    cannot move a published number. It is here for the model written
    next.
    """
    from ogr_core.project.settings import SearchMethod

    try:
        method = SearchMethod(s_search.search_method)
    except (KeyError, ValueError):
        return []  # an unknown id: refused by check_analysis_settings (D429)
    if method in s_search.methods_for_surface_type():
        return []
    return [_note(N.SURFACE_TYPE_MISMATCH,
                  surface_type=s_search.surface_type,
                  search_method=s_search.search_method)]


def _auto_refine_vertex_notes(project) -> list[str]:
    """When the requested vertices cannot be sliced at the requested count.

    v0.1.128. A polyline of N vertices has N-1 straight segments, and the
    slicer makes every kink a mandatory cut because a slice straddling one
    gets a base angle that is neither of the two real ones. When the
    segments outnumber the slices it cannot honour both and refuses the
    surface whole (``_slice_bounds``, "if len(segments) > num_slices").

    That refusal is silent and total: not a coarser answer, NO surfaces at
    all and no critical result. Measured on verification problem 77 while
    closing D32 — 30 slices returns nothing from 32 vertices up, 60 slices
    nothing from 64 up, and each works again once the slices pass the
    segments. The non-circular Auto Refine is the first control that lets a
    user ask for a vertex count directly (up to 100) while the default
    slice count is 25, so it is the first place the refusal is one spinbox
    away.

    Material and water-table crossings are mandatory cuts too, so this is
    the floor and not the requirement.
    """
    from ogr_core.project.settings import is_auto_refine_non_circular

    s_search = project.settings.search
    if not is_auto_refine_non_circular(s_search):
        return []
    n_vert = int(s_search.auto_refine_num_vertices_along_surface)
    n_slices = int(project.settings.methods.num_slices)
    if n_vert - 1 <= n_slices:
        return []
    return [_note(N.AUTO_REFINE_VERTICES, n_vert=n_vert,
                  segments=n_vert - 1, n_slices=n_slices)]


def _optimize_notes(s_search) -> list[str]:
    """What Optimize Surfaces will and will not do on this model.

    Both notes are rule 7's minimum: a control that cannot be honoured has
    to say so, and one whose cost is unbounded has to say that too.
    """
    from ogr_core.project.settings import (
        is_auto_refine_non_circular, optimize_enabled_for,
    )

    # v0.1.119 — the RESOLVED tri-state, not the raw field. Reading the
    # automatic ``None`` as "off" would silence both notes for every
    # Simulated Annealing run, which is the one search where the option is
    # on by default and therefore the one where the notes matter most.
    if not optimize_enabled_for(s_search):
        # v0.1.126 — one note fires when the option is OFF, so it is
        # written before the early return above can swallow it. The
        # reference is explicit that optimisation is "strongly recommended
        # with PSO, particularly in the case of multiple mins": without it
        # a multimodal search is hunting LOCAL minima and can come back
        # without the global one. Measured on verification problem 103,
        # ratio 1.4: 1.3329 without and 1.2538 with.
        if (s_search.search_method == "particle_swarm"
                and getattr(s_search, "pso_multiple_minima", False)):
            return [_note(N.PSO_MINIMA_UNOPTIMISED)]
        return []
    out = []
    sao = (getattr(s_search, "optimize_technique", "monte_carlo")
           == "surface_altering")
    # v0.1.128 — the membership test alone would fire on the non-circular
    # Auto Refine, which does take the option: the method id is shared
    # with the circular one, so the pair has to be asked.
    if (s_search.search_method not in _OPTIMIZABLE_SEARCHES
            and not is_auto_refine_non_circular(s_search)):
        out.append(_note(N.OPTIMIZE_NOT_APPLICABLE,
                         search_method=s_search.search_method))
    elif getattr(s_search, "optimize_target", "") == "all":
        out.append(_note(N.OPTIMIZE_ALL_ALTERATION if sao
                         else N.OPTIMIZE_ALL_WALK))
    # v0.1.260 (D259) — two settings Surface Altering cannot honour, said
    # only when one of them was changed: they configure the random walk.
    if sao and (bool(getattr(s_search, "optimize_explore_all_vertices", False))
                or abs(float(getattr(s_search, "optimize_step_reduction_factor",
                                     0.5)) - 0.5) > 1e-12):
        out.append(_note(N.SURFACE_ALTERING_IGNORES))
    return out


#: How far apart the two ends of the ground surface must be, as a
#: fraction of the model's own relief, before the check will call a side
#: up-slope. Relative and not absolute, so it reads the same in
#: millimetres and in metres.
#:
#: The bank it was measured on gives no evidence for the exact value: the
#: ratio comes out at exactly 0 for 13 of the 138 models and at 0.50 or
#: more for the other 125, with nothing in between. Any threshold in that
#: gap behaves identically there, so this is a judgement — biased towards
#: speaking up, since a spurious note costs a glance and a missed
#: contradiction costs what the nineteen cost.
#: v0.1.582 (D555) -- the value lives in ``failure_direction`` since the
#: search asks the same question before discarding a surface against the
#: declaration; this name is kept for whoever reads the measurement above.
from .failure_direction import GROUND_END_REL_TOL as _FAILURE_DIRECTION_REL_TOL  # noqa: E402,E501


def _failure_direction_note(project) -> list[str]:
    """Warn when the declared Failure Direction contradicts the ground.

    The crest is the end the mass moves AWAY from, so a ground surface
    that is higher on the left describes a mass sliding towards
    increasing x — left to right. A project that declares the opposite
    has its crest on the wrong side, and three decisions read that
    declaration: which slice carries the tension-crack water thrust
    (``slicer._apply_tension_crack``), which way a support resists
    (``support_integration``), and which face Path Search starts from
    when two are equally steep. A fourth place reads it — the "Failure
    Direction" row of the PDF report — but that one only prints it.

    Found by auditing a bank of 138 models: 19 of them declared right to
    left with the crest plainly on the left. None of the nineteen had a
    support, and the only one with a tension crack had it dry, so not a
    single factor of safety was wrong — which is exactly why it survived.
    The one that mattered would have gone on being wrong silently: with
    the crack wet, the contradictory declaration picks the down-slope end
    of the crack zone, where the ground has already fallen to the base of
    the crack, so the thrust is never applied at all and its factor of
    safety comes out 22.6 % too high, on the unsafe side.

    Compares only the two ENDS of the upper envelope. The steepest-face
    rule the searches use answers a different question and gives false
    positives here: an embankment dam with both toes at the same level
    has a steep face on each side and no up-slope side at all.

    Abstains on a tie. A symmetric embankment has no geometric answer,
    and a check that guesses is worse than one that keeps quiet.
    """
    # v0.1.582 (D555) -- the test is ``declared_contradicts_ground``, which
    # the search also asks before it discards a surface that slides against
    # the declaration: one rule, so the note says exactly when it is not
    # applied.
    from .failure_direction import (declared_contradicts_ground,
                                    ground_end_elevations)

    if not declared_contradicts_ground(project):
        return []
    y_left, y_right, _relief = ground_end_elevations(project)
    crest_right = y_right > y_left

    # Only reached when the two disagree, so the declaration is whatever
    # the ground is not.
    declared_crest_right = not crest_right
    return [_note(N.FAILURE_DIRECTION_R2L if declared_crest_right
                  else N.FAILURE_DIRECTION_L2R,
                  y_left=y_left, y_right=y_right)]


# ======================================================================
#: How steep the slip surface's own tangent must be where it daylights,
#: in degrees, before the run says that the factor of safety on that
#: surface depends on the number of slices.
#:
#: A surface that leaves the ground VERTICALLY has an endpoint no finite
#: slicing can represent: the last slice's base angle tends to 90 degrees
#: as the count grows, and every method's contribution from that slice
#: depends strongly on it, so refining keeps moving the answer instead of
#: settling. Measured on the two published circles of verification problem
#: 23 (Low 1989), in one and the same model:
#:
#:     exit tangent 90.00 deg   FoS 1.19207 -> 1.14739 over 30..240 slices
#:                              (3.9 %, still falling)
#:     exit tangent 74.43 deg   FoS 1.36835 -> 1.36482 over 30..240 slices
#:                              (0.26 %, settled)
#:
#: 85 degrees sits in the gap between those two, and it is a REPORTING
#: threshold, not a physical constant: nothing changes in the analysis on
#: either side of it. Being told costs a glance; not being told cost this
#: project anomaly A23-1, where a 25 % error read as convergence.
_DAYLIGHT_TANGENT_WARN_DEG = 85.0


def lambda_fallback_notes(result) -> list[str]:
    """What the inter-slice inclination search did when it found no root.

    Spencer and GLE find their answer by bracketing the lambda where the
    force and the moment factors of safety agree. When no bracket exists the
    method hands back the sampled lambda whose two factors are closest, and
    for its first hundred versions it said nothing whatever about that: the
    result carried ``converged=True`` with an empty ``error_message`` and an
    empty ``reason`` whenever the residual was under a fixed 0.02, which at a
    tolerance of 1e-6 is twenty thousand times what the user asked for. On
    the 50 degree plane of ``tests/test_janbu_wedge_v1142.py`` that published
    a factor 0.72 % off a closed form as though it had been solved for.

    Both lines below are said HERE and not through ``error_message``, and
    that is the whole design. ``error_message`` feeds ``LEMResult.is_valid``,
    which ``search.surface_score`` scores at infinity, so it is a veto; a
    note is not. Tying the verdict to the tolerance instead was tried in
    v0.1.159 and measured to raise the reported minimum of the Ej_1 block
    search from 0.654746 to 1.841807 while silently disabling the m-alpha
    post-filter — the defect D37/C1 all over again. See
    ``interslice.FALLBACK_RESIDUAL_LIMIT``.

    Four things can be worth saying about the same fallback:

    * the two branches at the lambda handed back differ by more than the
      caller asked for, so the number is the nearest sample and not a solved
      root. This is the one that fires in practice;
    * a lambda was dropped because its inner iteration used its whole budget
      of passes while still improving, which is the SOLVER's limit deciding
      the answer rather than the slope's. Defect D63, and reachable: the
      unreinforced 55 degree plane of the wedge fixture, Spencer at 1e-10;
    * a lambda was dropped because the inter-slice thrust of its inner
      iteration ran away, which is neither of the other two: the arithmetic
      left the range where it means anything. Defect D118, v0.1.171, and
      measured to fire 8 times in 5206 branch solves over 113 circles;
    * a lambda was dropped because its inner iteration STALLED — stopped
      beating its own smallest step for ``STALL_PATIENCE`` passes — and the
      relaxation rescue of v0.1.176 could not settle it either. Defect D125:
      until that version this exit was counted nowhere, and on the published
      circle of verification problem 091 it was the whole reason behind
      "no lambda-bracket".

    v0.1.180 (D146) — and a FIFTH thing, which is the one this function
    could not say. A bracket that was found and then refined without closing
    is not the fallback at all: it is the other exit of the same search, and
    until this version the gate below turned it away, so the exit where the
    solver has most to explain was the one that explained nothing. It gets
    its own opening sentence because the fallback's would be false for it —
    there IS an inclination where the two factors cross, and the refinement
    is what did not reach it — while the three counters underneath mean
    exactly the same thing on both exits, which is why they are shared.
    """
    from .methods.base import REASON_LAMBDA_NOT_CLOSED

    details = getattr(result, "details", None) or {}
    fell_back = bool(details.get("lambda_search_fell_back"))
    not_closed = getattr(result, "reason", "") == REASON_LAMBDA_NOT_CLOSED
    # v0.1.181 (D148) — and the search that had to look inside a gap, which
    # opens this door too. It is the opposite case from the two above: the
    # refinement is narrated precisely when it SUCCEEDED and the surface
    # therefore did NOT fall back, so gating it behind ``fell_back`` would
    # have made the one search with something new to say the one that says
    # nothing. Same shape as the door v0.1.180 opened for
    # ``REASON_LAMBDA_NOT_CLOSED``, and for the same reason.
    refined = int(details.get("lambda_gap_refined") or 0)
    # v0.1.182 (D149) — and the search that had to put back an inclination the
    # thrust criterion had set aside, which opens this door for the same
    # reason the refinement does: it is narrated precisely when it SUCCEEDED,
    # so the surface did NOT fall back and a gate on ``fell_back`` would have
    # silenced it. Third time this door has had to be widened for the same
    # mistake (v0.1.180, v0.1.181), which is why it is written out again.
    recovered = int(details.get("lambda_edge_recovered") or 0)
    if not (fell_back or not_closed or refined or recovered):
        return []

    notes: list[str] = []
    residual = details.get("lambda_residual")
    tolerance = details.get("lambda_tolerance")
    if (fell_back and residual is not None and tolerance is not None
            and residual >= tolerance):
        notes.append(_mnote(MN.LAMBDA_FALLBACK, residual=residual,
                            tolerance=tolerance))
    elif not_closed and residual is not None and tolerance is not None:
        notes.append(_mnote(
            MN.LAMBDA_NOT_CLOSED, residual=residual, tolerance=tolerance,
            width=details.get("lambda_bracket_width") or 0.0))

    lost = int(details.get("lambdas_lost_to_budget") or 0)
    if lost > 0:
        notes.append(_mnote(MN.LAMBDA_LOST_BUDGET, n=lost))

    # v0.1.171 (D118) — the third loss, and it is worth telling apart from
    # the one above in the text as well as in the count: a budget is the
    # solver running out of room on a branch that was still improving, this
    # is a branch that was not improving at all. A looser tolerance does not
    # help here, so the sentence does not offer it.
    from .interslice import THRUST_SCALE_LIMIT
    overflowed = int(details.get("lambdas_lost_to_thrust_overflow") or 0)
    if overflowed > 0:
        notes.append(_mnote(MN.LAMBDA_LOST_OVERFLOW, n=overflowed,
                            limit=THRUST_SCALE_LIMIT))

    # v0.1.176 (D125) — the fourth loss. A stall the rescue could not
    # recover is, like the budget, the solver's limit and not the slope's;
    # unlike the budget, more passes do not buy it back, so the sentence
    # offers nothing.
    # v0.1.209 (D158) — "improving" means the factor AND the inter-slice
    # thrust: the stall test now waits while either still beats its record.
    from .interslice import STALL_PATIENCE
    stalled = int(details.get("lambdas_lost_to_stall") or 0)
    if stalled > 0:
        notes.append(_mnote(MN.LAMBDA_LOST_STALL, n=stalled,
                            passes=int(STALL_PATIENCE)))

    # v0.1.181 (D148) — the fifth loss, and the one that had no voice at all
    # until this version: a branch that came back with no state, so none of
    # the three counters above could see it. It is kept apart from the stall
    # for the reason they are all kept apart — it says something different.
    # A stalled branch was iterating and got nowhere; this one left the
    # region where a factor of safety exists, and no budget buys that back.
    lost = int(details.get("lambdas_lost_to_inadmissible") or 0)
    if lost > 0:
        notes.append(_mnote(MN.LAMBDA_LOST_INADMISSIBLE, n=lost))

    # v0.1.181 (D148) — and the sampling, which is a statement about the
    # SEARCH and not a loss, so it is phrased as one. It only ever appears on
    # a surface that bracketed nothing with the calibrated grid.
    if refined > 0:
        notes.append(_mnote(MN.LAMBDA_REFINED, n=refined))

    # v0.1.182 (D149) — and the inclinations that were SOLVED and then set
    # aside, which is a different sentence from the three losses above: their
    # branches converged, and what disqualified them was the state they came
    # back with. Saying which is the whole of it, because the crossing turned
    # out to be among them. Whether the thrust at the root is itself
    # admissible is not claimed here: ``admissibility_note`` says that, and
    # the two answers are independent.
    if recovered > 0:
        notes.append(_mnote(MN.LAMBDA_RECOVERED, n=recovered))

    return notes


def daylight_tangent_note(result, num_slices: int) -> list[str]:
    """Warn when a critical surface leaves the ground near-vertically.

    The factor of safety is correct for the slicing it was computed with;
    what it is not, on such a surface, is independent of that slicing. The
    reference values published for surfaces like this are themselves values
    at a particular slice count.
    """
    surface = getattr(result, "surface", None)
    angle_at = getattr(surface, "base_angle_at", None)
    if angle_at is None:
        return []
    ends = [getattr(surface, "x_left", None),
            getattr(surface, "x_right", None)]
    if any(x is None for x in ends):
        try:
            ends = list(surface.x_range())
        except Exception:  # noqa: BLE001
            return []
    steepest = 0.0
    for x in ends:
        try:
            steepest = max(steepest, abs(math.degrees(angle_at(x))))
        except Exception:  # noqa: BLE001
            return []
    if steepest < _DAYLIGHT_TANGENT_WARN_DEG:
        return []
    return [_mnote(MN.DAYLIGHT_STEEP, steepest=steepest,
                   num_slices=num_slices)]


#: Below this ``m_alpha`` the run says the reported factor leans on a
#: denominator close to zero.
#:
#: ``m_alpha = cos a + s sin a tan phi / F`` divides the normal force, so
#: 1/m_alpha is the amplification that base applies to N; 0.5 is where it
#: doubles. In a PURELY COHESIVE material the phi term vanishes and
#: m_alpha degenerates to ``cos a`` exactly, which turns the m-alpha check
#: into a bare ceiling on the base angle -- 78.46 deg at the reference's
#: limit of 0.2 -- and leaves no margin at all between "accepted" and
#: "rejected".
#:
#: The value sits in a measured gap, the same way
#: ``_DAYLIGHT_TANGENT_WARN_DEG`` does. On the four-layer dyke of
#: verification problem 75 with an implicit block region, 3000 candidates,
#: 1807 valid, against the 1.105 its manual publishes:
#:
#:     min m_alpha [0.20, 0.25)   65 surfaces   35.4 % below 1.105
#:                 [0.30, 0.40)  142            8.5 %
#:                 [0.40, 0.50)  207            1.0 %   lowest 1.0200
#:                 [0.50, 0.60)  459            0.0 %   lowest 1.5775
#:                 [0.60, 0.80)  695            0.0 %   lowest 1.6314
#:
#: Nothing below 1.105 survives above 0.5, and the lowest factor jumps
#: from 1.02 to 1.58 across it. Like the other two notes here this is a
#: REPORTING threshold and not a physical constant: the analysis is
#: identical on either side of it.
#:
#: Why it is worth saying at all, and it is the part that makes this a
#: defect rather than a curiosity: a search MINIMISES the factor, and the
#: factor is minimised by driving m_alpha towards the limit. So the
#: surface a search reports is systematically the one where its method is
#: least valid. On that dyke at four groups the m-alpha check rejected
#: 82.6 % of the worst band and the winner came out of the fraction that
#: got through, at m_alpha 0.2115 against a limit of 0.20 -- accepted by
#: eleven thousandths, and 0.67 deg of base angle.
_M_ALPHA_MARGIN_WARN = 0.5

#: Methods that never form this denominator at all, and to which the note
#: below therefore has nothing to say.
#:
#: v0.1.189 (D111) — the set itself now lives in ``checks`` and is IMPORTED
#: at the one place that reads it, a dozen lines below. It used to be
#: declared here, and that is precisely how the note and the CHECK came to
#: disagree: the note excluded the Ordinary Method with the argument set
#: out below while ``m_alpha_check`` screened it anyway, because the check
#: could not see a set that lived in this file. Two copies of a decision
#: are two decisions.
#:
#: v0.1.158, defect D104, is where the argument was made. ``m_alpha``
#: divides the base normal force in every procedure of slices that takes
#: the slice's own vertical equilibrium — which is all of them EXCEPT the
#: Ordinary Method of Slices, whose normal is the projection of the
#: external forces onto the base and is formed without a denominator (see
#: ``methods/ordinary.py``: the string ``m_alpha`` does not appear in that
#: file). Duncan, Wright & Brandon (2014), section 14.4.2, states the same
#: thing from the other side and makes the Ordinary Method one of its four
#: REMEDIES for this problem: "very large or negative normal stresses at
#: the toe of the slope do not occur in the Ordinary Method of Slices ...
#: if problems occur in the passive zone with other limit equilibrium
#: procedures, the Ordinary Method of Slices can be used."
#:
#: Until v0.1.158 the note was emitted for it anyway, telling a method
#: that divides by nothing that it was dividing by a number near zero.
#: Measured on problems 51 and 96 of the verification bank.
#:
#: NOTE that this is NOT the set of methods the CHECK skips: the
#: prescribed-inclination family is not screened either (see
#: ``checks.M_ALPHA_SCREENED``) but it DOES divide by something, so it
#: still gets a note — and with the screen gone the note is the only thing
#: left looking at it.


def _method_equilibrium(method_id: str):
    """``(force, moment)`` for a method id, or ``(None, None)``.

    Read from the registry rather than listed here, so that a method
    added later cannot silently inherit the wrong sentence.
    """
    if not method_id:
        return None, None
    try:
        from .methods import method_registry
        cls = method_registry().get(method_id)
    except Exception:  # noqa: BLE001
        return None, None
    if cls is None:
        return None, None
    return bool(cls.SATISFIES_FORCE), bool(cls.SATISFIES_MOMENT)


def non_vertical_skip(project) -> Optional[str]:
    """The note code under which a method with non-vertical slices is not
    computed in this run, or None (v0.1.464, D357): a rapid drawdown, or
    the excess pore pressure of loading. A condition of the whole run,
    said once and not as N refused surfaces (the argument of
    ``search._analyse`` for the drawdown gap)."""
    from ogr_core.hydraulic.excess_pore_pressure import is_enabled
    if project.settings.groundwater.rapid_drawdown:
        return MN.SARMA_DRAWDOWN
    if is_enabled(project):
        return MN.SARMA_EXCESS
    return None


def gle_setting_problem(project):
    """The note code and its values when GLE cannot take the interslice
    function the project stores, or None.

    v0.1.571 (D481) -- the same treatment as :func:`sarma_setting_problem`:
    the run leaves GLE out with a note naming what is wrong, and the other
    methods still run. Up to 0.1.570 an unknown id fell back to the half
    sine without a word (problem 25 of the verification bank, +7.2 %)."""
    from ogr_slip2d.methods.gle import (INTERSLICE_IDS, POINTS,
                                        interslice_points_problem)
    m = project.settings.methods
    name = getattr(m, "interslice_function", "half_sine")
    if name not in INTERSLICE_IDS:
        return MN.GLE_UNKNOWN_FUNCTION, {
            "value": repr(name), "available": ", ".join(INTERSLICE_IDS)}
    if name == POINTS:
        why = interslice_points_problem(
            getattr(m, "interslice_points", None))
        if why is not None:
            return MN.GLE_BAD_POINTS, {
                "why": MN.nested_method_note(MN.GLE_POINTS_PROBLEM[why])}
    return None


def sarma_setting_problem(project):
    """``(field, value)`` of the first field of ``settings.sarma`` the
    method cannot take, or None (v0.1.464, the adversarial review: a bad
    value in a file opened, then raised in ``build_method`` and aborted the
    whole run, the vertical methods included). The run skips Sarma with a
    note naming it instead."""
    from ogr_slip2d.methods.sarma import INTERSLICE_STRENGTHS
    from ogr_slip2d.sarma.angles import ANGLE_SETTINGS
    from ogr_slip2d.sarma.solver import SHEAR_SENSES
    sa = project.settings.sarma

    def whole(v, low):
        return (isinstance(v, int) and not isinstance(v, bool) and v >= low)

    def number(v, low, high=math.inf, open_low=False):
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            return False
        v = float(v)
        return (math.isfinite(v) and (v > low if open_low else v >= low)
                and v < high)
    checks = (
        ("num_slices", whole(sa.num_slices, 1)),
        ("tolerance", number(sa.tolerance, 0.0, open_low=True)),
        ("max_iterations", whole(sa.max_iterations, 1)),
        ("slice_angles", sa.slice_angles in ANGLE_SETTINGS),
        ("interslice_strength", sa.interslice_strength in INTERSLICE_STRENGTHS),
        ("interslice_cohesion", number(sa.interslice_cohesion, 0.0)),
        ("interslice_phi", number(sa.interslice_phi, 0.0, 90.0)),
        ("boundaries_at_materials", isinstance(sa.boundaries_at_materials,
                                               bool)),
        ("shear_sense", sa.shear_sense in SHEAR_SENSES),
    )
    for name, ok in checks:
        if not ok:
            return name, repr(getattr(sa, name))
    return None


def sarma_notes(result, search=None) -> list:
    """The notes of Sarma's method about the surface the run reports
    (v0.1.464): faces of the policy made vertical, effective normals in
    tension, and how many surfaces had no wedges."""
    out = []
    details = getattr(result, "details", None) or {}
    count = int(details.get("sarma_verticalized") or 0)
    if count:
        out.append(_mnote(MN.SARMA_VERTICALIZED, count=count))
    tension = sum(1 for x in (details.get("sarma_face_effective") or [])
                  if x < -1e-9)
    normals = details.get("solved_base_normal") or []
    slices = list(getattr(result, "slices", ()) or ())
    for n, s in zip(normals, slices):
        if n - getattr(s, "pore_force", s.pore_pressure * s.base_length) \
                < -1e-9:
            tension += 1
    if tension:
        out.append(_mnote(MN.SARMA_TENSION, count=tension))
    # v0.1.466 (D451) -- a factor that is a root next to a pole: said, not
    # taken away (the owner's decision; which root to report is D452). With
    # no forces at all a q vanished at the root itself: the closest case.
    if "sarma_min_abs_q" in details and getattr(result, "fos", None) is not None:
        from ogr_slip2d.methods.sarma import NEAR_POLE_MIN_Q
        q = details.get("sarma_min_abs_q")
        if q is None or not q >= NEAR_POLE_MIN_Q:
            ratio = details.get("sarma_max_force_ratio")
            out.append(_mnote(MN.SARMA_NEAR_POLE, factor=result.fos,
                              q=0.0 if q is None else q,
                              limit=NEAR_POLE_MIN_Q,
                              ratio=math.inf if ratio is None else ratio))
            # v0.1.470 (D452) -- and next to a zero of D too: the likely half
            # of a nearly cancelled pair, with the next root down (the factor
            # stays the largest root, the owner's decision)
            distance = details.get("sarma_kc_pole_distance")
            nxt = details.get("sarma_next_root")
            if distance is not None and nxt is not None:
                out.append(_mnote(MN.SARMA_NEAR_PAIR, factor=result.fos,
                                  distance=100.0 * distance, next=nxt))
    # v0.1.471 (the review) -- a critical surface the optimiser would have
    # made worse under the search's objective; a fold. (The notes of the
    # guard of D457, factors refused and no start, went with it in
    # v0.1.487.)
    kept = details.get("sarma_angle_kept")
    if kept:
        out.append(_mnote(MN.SARMA_ANGLES_KEPT, objective=kept["objective"],
                          kept=kept["kept"], optimised=kept["optimised"]))
    if details.get("sarma_fold_faces"):
        from ogr_slip2d.sarma.optimize_angles import FOLD_STEP
        pulled = sum(1 for x in (details.get("sarma_face_effective")
                                 or [])[1:-1] if x is not None and x < -1e-9)
        out.append(_mnote(MN.SARMA_ANGLES_FOLD, step=FOLD_STEP,
                          count=pulled))
    # v0.1.465 (D357) -- per-vertex data that did not reach the surface
    unused = getattr(getattr(result, "slices", None), "wedge_fields",
                     None) or {}
    unused = len(unused.get("unused_vertex_data") or ())
    if unused:
        out.append(_mnote(MN.SARMA_VERTEX_DATA_UNUSED, count=unused))
    refused = int(getattr(search, "_wedges_refused", 0) or 0)
    if refused:
        out.append(_mnote(MN.SARMA_WEDGES_REFUSED, count=refused))
    return out


def m_alpha_margin_note(result) -> list[str]:
    """Warn when the reported factor rests on a near-zero ``m_alpha``.

    Reporting only, like :func:`daylight_tangent_note` and
    :func:`grid_edge_note`: the surface passed the admissibility check it
    was asked to pass, and nothing in the analysis changes either way.
    What the factor of safety alone cannot say is how little separated it
    from being thrown out.

    Whitman and Bailey (1967) is where the ceiling comes from; the
    degeneracy to ``cos a`` under phi = 0 is arithmetic, not a citation.
    """
    from .checks import (M_ALPHA_LIMIT, NO_M_ALPHA_DENOMINATOR,
                         OWN_DENOMINATOR, base_m_alphas)

    # v0.1.158 — the method has to be known BEFORE the value is measured,
    # because for one of them the value is not a property of the run at
    # all. Taken from the result rather than passed in, so that the call
    # site keeps its signature and a wrong sentence shows up as a wrong
    # sentence rather than as a TypeError.
    method_id = getattr(result, "method_id", "") or ""
    if method_id in NO_M_ALPHA_DENOMINATOR or method_id in OWN_DENOMINATOR:
        return []

    vals = base_m_alphas(result)
    if not vals:
        return []
    worst = min(vals)
    if worst >= _M_ALPHA_MARGIN_WARN:
        return []
    slices = list(getattr(result, "slices", ()) or ())
    idx = vals.index(worst)
    angle = None
    if idx < len(slices):
        try:
            angle = abs(math.degrees(slices[idx].base_angle))
        except Exception:  # noqa: BLE001
            angle = None
    # v0.1.348 (D335) -- a frame and four clauses, each with its code: the
    # 4 x 2 x 2 x 2 sentences they make are one fact each
    where = (MN.nested_method_note(MN.M_ALPHA_WHERE, angle=angle)
             if angle is not None else MN.NOTHING)
    tail = (MN.nested_method_note(MN.M_ALPHA_CLEARS, limit=M_ALPHA_LIMIT,
                                  margin=worst - M_ALPHA_LIMIT)
            if worst >= M_ALPHA_LIMIT else
            MN.nested_method_note(MN.M_ALPHA_BELOW, limit=M_ALPHA_LIMIT))
    # ``m_alpha`` divides the NORMAL FORCE, and saying by how much is the
    # useful half of this note. It is not the factor of safety that gets
    # amplified: which way F moves from an inflated N is model-dependent,
    # so the note states the mechanism and does not predict the direction.
    # Guarded because ``m_alpha`` may be zero or negative — that is worse
    # than a small positive one, not better, and it must not divide.
    if worst > 0.0:
        # v0.1.158 — it used to say "by a number near zero" whatever the
        # value was, which contradicted the margin the same sentence had
        # just reported: at m_alpha 0.4641 the note announced a clearance
        # of 0.2641 — larger than the limit itself — and then called that
        # near zero. The warning threshold is 0.5 and the limit is 0.2, so
        # between the two this states the amplification and lets it speak.
        effect = MN.nested_method_note(MN.M_ALPHA_INFLATES, worst=worst,
                                       factor=1.0 / worst)
    else:
        effect = MN.nested_method_note(MN.M_ALPHA_NONPOSITIVE)
    # v0.1.158, defect D104 — which family the method belongs to decides
    # what can honestly be said to it. Spencer and GLE/Morgenstern-Price
    # satisfy both equilibrium conditions, so telling them to "compare
    # against a complete-equilibrium method such as Spencer" sent them to
    # themselves; Janbu, Lowe-Karafiath and the two Corps procedures
    # satisfy force equilibrium only and were being called methods of
    # moments. Duncan, Wright & Brandon (2014), section 14.4.1, separate
    # the two denominators explicitly — their Eq. 14.5 for Spencer, with
    # its own interslice inclination, and Eq. 14.6 for Bishop, which is
    # the same expression "when the interslice force inclination (theta)
    # is set to zero". This value is always the Bishop one; see D111.
    force, moment = _method_equilibrium(method_id)
    if force and moment:
        advice = MN.M_ALPHA_ADVICE_COMPLETE
    elif force:
        advice = MN.M_ALPHA_ADVICE_FORCE
    elif moment:
        advice = MN.M_ALPHA_ADVICE_MOMENT
    else:
        # An unregistered or unnamed method gets no claim about its
        # family: a getattr that failed cannot assert one.
        advice = MN.M_ALPHA_ADVICE_UNKNOWN
    return [_mnote(MN.M_ALPHA_MARGIN, worst=worst, where=where, tail=tail,
                   effect=effect, advice=MN.nested_method_note(advice))]


def zero_strength_note(result) -> list[str]:
    """Say how many slices entered the solver with NO shear strength
    because their estimate was clipped (v0.1.213, D84).

    Reporting only, like :func:`m_alpha_margin_note`: the factor of safety
    is the one the method computed, and this does not change it. What the
    number alone cannot say is that some slices resisted nothing. Every
    method reads the strength envelope at an effective normal stress and
    clips a negative one to zero, and an envelope through the origin has no
    strength there.

    Which stress that is changed in the same version. Until then it was
    the Fellenius estimate, which on verification problem 41 (a power curve
    with ru = 0.3) came out negative on the four slices at the head of the
    critical Path Search surface, exactly where cos^2(alpha) < ru, while
    the method's own solution put +30 to +215 kPa on them. Since then a
    curved envelope is read at the stress the method resolves
    (``methods.base.self_consistent_envelope``), so a slice flagged here is
    a base in tension at the solution itself; problem 41 flags none.

    The slices are numbered from 1, left to right, as the interpretation
    windows number them. Each method publishes the ones of its own last
    pass in ``details["zero_strength_slices"]``.
    """
    details = getattr(result, "details", None) or {}
    idx = list(details.get("zero_strength_slices") or ())
    if not idx:
        return []
    n = len(idx)
    shown = ", ".join(str(i + 1) for i in idx[:8])
    if n > 8:
        shown += ", ..."
    return [_mnote(MN.ZERO_STRENGTH, n=n, shown=shown)]


def tension_zero_strength_note(result) -> list[str]:
    """Say which slice bases were in tension with a strength that would
    have been negative, and were solved with none (v0.1.560, D536; the
    project's ``settings.advanced.zero_strength_in_tension``, see
    ``methods.base.strength_is_negative``).

    Unlike :func:`zero_strength_note` this one does change the factor: the
    method solved those slices with no soil shear on the base. It is said
    because a base that resists nothing is worth knowing about whatever the
    reason, and because a user comparing with a program that does not floor
    the strength will find a different number. Numbered from 1, as the
    interpretation windows number slices.
    """
    details = getattr(result, "details", None) or {}
    idx = list(details.get("tension_zero_strength") or ())
    if not idx:
        return []
    n = len(idx)
    shown = ", ".join(str(i + 1) for i in idx[:8])
    if n > 8:
        shown += ", ..."
    return [_mnote(MN.TENSION_ZERO_STRENGTH, n=n, shown=shown)]


#: How close to a grid edge the critical centre must fall, as a fraction
#: of that axis' own span, before the run says the grid may be too small.
#:
#: Relative and not absolute, by the project's rule that a geometric
#: tolerance has to read the same in millimetres and in metres. The value
#: barely matters: the centre returned by a Grid Search IS one of the grid
#: nodes, so it either sits on the perimeter exactly or a whole node
#: spacing away from it. Anything well below 1/nx behaves identically.
_GRID_EDGE_REL_TOL = 1e-6


def lower_inadmissible_note(result) -> list[str]:
    """Say so when the lowest surface of the run is inadmissible and a
    higher admissible one was published (v0.1.559, D492).

    ``SearchResult.critical`` prefers an admissible surface (D374); the
    reference publishes the lowest whatever its stress state. Reporting
    only: the published surface does not change, and
    ``SearchResult.critical_any`` holds the other one.
    """
    low = getattr(result, "lower_inadmissible_critical", None)
    crit = getattr(result, "critical", None)
    if low is None or crit is None or low.fos is None or crit.fos is None:
        return []
    sl = getattr(low, "slices", None)
    s_list = getattr(sl, "slices", None) or []
    if not s_list:
        return []
    return [_mnote(MN.LOWER_INADMISSIBLE, low=low.fos, crit=crit.fos,
                   x0=s_list[0].base_x_left, x1=s_list[-1].base_x_right)]


def published_inadmissible_note(result) -> list[str]:
    """Say so when the published surface is one the checks reject, because
    the project publishes the lowest valid one whatever they say (v0.1.634,
    D492: ``critical_includes_inadmissible``), and give the factor of the
    critical surface among the admissible ones.

    Nothing with the setting off, nor when no surface is admissible: the
    published surface is then the same with it off."""
    if not getattr(result, "includes_inadmissible", False):
        return []
    crit = getattr(result, "critical", None)
    if crit is None or crit.fos is None or getattr(crit, "admissible", True):
        return []
    other = result.admissible_critical
    if other is None or other.fos is None:
        return []
    if getattr(result, "objective", "fos") == "ky":
        # a Ky or a Newmark run ranks its surfaces by their Ky: the factors
        # would compare numbers that decided nothing
        low, high = ((r.details or {}).get("ky") for r in (crit, other))
        if low is None or high is None:
            return []
        return [_mnote(MN.PUBLISHED_INADMISSIBLE_KY,
                       reason=SN.reason_of(crit), low=low, crit=high)]
    return [_mnote(MN.PUBLISHED_INADMISSIBLE, reason=SN.reason_of(crit),
                   low=crit.fos, crit=other.fos)]


def grid_edge_note(search, result) -> list[str]:
    """Warn when the critical centre came off the edge of the grid.

    A minimum on the boundary of the searched region is not a minimum, it
    is the best of what was looked at — the true one may lie outside, and
    the grid is what decided the answer. Reporting only, like the
    daylight-tangent note: nothing in the analysis changes either way.

    Measured on verification problem 77 of the reference bank, one and the
    same model: with the grid ending at x = 900 the minimum came out AT
    x = 900 and gave 1.757, 11 % above the published value; widened to
    1400 the minimum moved inside to x = 1019 and gave 1.587, 0.2 % off.
    Nothing warned. The back-analysis problem 37 does the same thing with
    its left edge.

    Abstains on an axis of zero span. A one-row or one-column grid puts
    every centre on the perimeter by construction, so a note there would
    fire on every run and mean nothing.
    """
    gx = getattr(search, "grid_x_used", None)
    gy = getattr(search, "grid_y_used", None)
    if gx is None or gy is None:
        return []                      # not a grid search, or it never ran
    crit = getattr(result, "critical", None)
    surface = getattr(crit, "surface", None)
    cx = getattr(surface, "centre_x", None)
    cy = getattr(surface, "centre_y", None)
    if cx is None or cy is None:
        return []

    on_edge = []
    for name, value, (lo, hi) in (("x", cx, gx), ("y", cy, gy)):
        span = abs(hi - lo)
        if span <= 0.0:
            continue
        tol = _GRID_EDGE_REL_TOL * span
        if abs(value - min(lo, hi)) <= tol or abs(value - max(lo, hi)) <= tol:
            on_edge.append(f"{name} = {value:g}")
    if not on_edge:
        return []
    return [_mnote(MN.GRID_EDGE, edges=", ".join(on_edge), x0=gx[0],
                   x1=gx[1], y0=gy[0], y1=gy[1])]


def build_method(project, method_id: str, num_slices: Optional[int] = None):
    """The configured LEM method object for ``method_id``, or None.

    THE single instantiation point. Two things are attached here and
    nowhere else:

    - the convergence settings the user configured (``lem_kwargs``);
      v0.1.74 found that every method had accepted ``tolerance``,
      ``max_iterations`` and ``initial_fos`` since it was written and
      every call site had instantiated them with no arguments at all;
    - the rapid-drawdown wrapper, applied unconditionally because it is a
      no-op when the project does not ask for one.

    The method table is derived from ``method_registry()`` instead of
    being written out by hand. The hand-written version is what let
    ``janbu_corrected`` be tickable in Project Settings while producing
    no result at all, and let the GUI and the CLI support two different
    subsets of the seven registered methods.
    """
    cls = method_registry().get(method_id)
    if cls is None:
        return None

    s = project.settings
    kwargs = dict(s.lem_kwargs())
    # v0.1.566 (D536) -- the zero strength of a base in tension, a project
    # setting since OGR-Core 0.2.27 (``advanced``, True when absent). Not in
    # the core's ``lem_kwargs``: the core stores it and the methods apply it.
    kwargs["zero_strength_in_tension"] = bool(getattr(
        s.advanced, "zero_strength_in_tension", True))
    if method_id in _LAMBDA_METHODS:
        kwargs["min_lambda"] = s.advanced.min_lambda
        kwargs["max_lambda"] = s.advanced.max_lambda
    if method_id in _INTERSLICE_METHODS:
        # v0.1.571 (D481) -- the points of a function defined by points.
        # ``getattr``: the field is the core's, and a settings object that
        # lacks it has no points to give (``gle_setting_problem`` says so).
        kwargs["interslice_func"] = interslice_function(
            s.methods.interslice_function,
            getattr(s.methods, "interslice_points", None))
    if method_id in _PRESCRIBED_THETA_METHODS:
        # v0.1.144 — the fallback is the class default, not a third
        # opinion. It is reached only by a settings object old enough to
        # lack the field; answering "effective" there, as this line did
        # until the default changed, would hand that project a different
        # analysis from every other route into the same method.
        kwargs["interslice_forces"] = getattr(
            s.methods, "interslice_forces", "total")
    if method_id == "ordinary_fellenius":
        # v0.1.584 (D500) -- the form of the pore-water force (OGR-Core
        # 0.2.32); the core's rule refuses an unknown one before this.
        kwargs["pore_force"] = getattr(
            s.advanced, "ordinary_pore_force", "turnbull_hvorslev")
    if method_id == "janbu_generalized":
        # v0.1.586 (D501) -- the line of thrust (OGR-Core 0.2.32); the
        # core's rule refuses one outside (0, 1) before this.
        kwargs["thrust_ratio"] = getattr(
            s.advanced, "janbu_gps_thrust_ratio", 1.0 / 3.0)
    if method_id == "corps_engineers_1":
        # v0.1.584 (D544) -- the user angle of the side forces, or None for
        # the chord (OGR-Core 0.2.32).
        kwargs["interslice_angle_deg"] = getattr(
            s.advanced, "corps1_interslice_angle_deg", None)

    if getattr(cls, "NON_VERTICAL", False):
        # v0.1.464 (D357) -- Sarma's method takes its own settings
        # (``settings.sarma``), none of the global ones. A run under a rapid
        # drawdown skips it with one note (``non_vertical_skip``); the
        # wrapper ``wrap_for_drawdown`` gives it, a
        # ``NonVerticalDrawdownRefusal``, is the net for any other door.
        from .methods.sarma import face_strength_of
        sa = s.sarma
        method = cls(tolerance=sa.tolerance,
                     max_iterations=sa.max_iterations,
                     num_wedges=sa.num_slices, angle_policy=sa.slice_angles,
                     face_strength=face_strength_of(
                         sa.interslice_strength, sa.interslice_cohesion,
                         sa.interslice_phi),
                     boundaries_at_materials=sa.boundaries_at_materials,
                     shear_sense=sa.shear_sense)
        if num_slices is None:
            num_slices = s.methods.num_slices
        return wrap_for_drawdown(method, project, num_slices=int(num_slices))

    method = cls(**kwargs)

    # v0.1.68 — a rapid drawdown replaces what "the factor of safety of
    # this surface" means, so it is applied where methods are made. A
    # second place that forgot would silently report the ordinary factor
    # of safety instead; from v0.1.72 to v0.1.76, ogr_cli was that place.
    if num_slices is None:
        num_slices = s.methods.num_slices
    return wrap_for_drawdown(method, project, num_slices=int(num_slices))


def _search_common(project, method, num_slices,
                   progress_cb: Optional[Callable] = None) -> dict:
    """The arguments every search takes from the project, whatever its kind.

    v0.1.235 (D92) — lifted out of :func:`build_search` unchanged, argument
    for argument and in the same order, so that :func:`build_evaluator`
    takes them from the same place instead of assembling a search by hand.
    The comments below travelled with the arguments they explain.
    """
    s = project.settings
    s_search = s.search
    return dict(
        method=method,
        num_slices=num_slices,
        progress_cb=progress_cb,
        **s.admissibility_kwargs(),
        # v0.1.102 — the Surface Filters, and they go in ``common`` rather
        # than into each branch on purpose: they apply to EVERY search, and
        # the six branches below are exactly the place where a filter gets
        # forgotten for one of them. That is anomaly A37-1: Minimum
        # Elevation and Minimum Depth were declared, editable and saved,
        # and not one branch passed them.
        **s.surface_filter_kwargs(),
        # v0.1.634 (D492, OGR-Core 0.2.39) — whether an inadmissible surface
        # may be the critical one. Not in the core's ``admissibility_kwargs``:
        # the core stores it and the search applies it.
        critical_includes_inadmissible=bool(getattr(
            s.advanced, "critical_includes_inadmissible", False)),
        # v0.1.118 — and the Slope Limits go with them, for the same reason
        # and one more. The reason: they are a project setting, so the six
        # branches below are exactly where one of them gets forgotten — and
        # one HAD been, five of them. The extra reason: the reference is
        # explicit that the limits "ALWAYS serve as a filter for valid
        # surfaces, regardless of the Surface Type or the Search Method",
        # and only the Grid Search was ever handed them. Block Search even
        # implemented the filter and was never given a value to filter on.
        # Defect D21 / anomaly A19-1.
        slope_limits=_slope_limits(s_search),
        # v0.1.127 — the seismic analysis modes, and in ``common`` for the
        # third time for the third variation of the same reason: this one
        # decides what the search MINIMISES. A branch that did not receive
        # it would go on returning the lowest factor of safety while the
        # report said "critical seismic coefficient", which is the most
        # expensive kind of silence there is.
        seismic_analysis=(s.seismic if s.seismic.needs_ky else None),
        # v0.1.129 — the focus objects, and in ``common`` for the fourth
        # time for the fourth variation of the same reason. They are drawn
        # on the model and saved in the .ogr, and exactly ONE of the seven
        # branches below was ever handed them, so a focus declared on a
        # model that did not use a Grid Search did nothing at all. That is
        # not a number moving by a percent: in the reference bank, ten
        # non-circular models whose two published cases differ ONLY by
        # their focus object were the same calculation twice, and the
        # comparativa published an OK and a DISCREPANCIA out of it.
        # Defect D33.
        focus_objects=[f for f in getattr(project, "focus_objects", [])
                       if f.enabled and f.valid],
        # v0.1.129 — the Minimum Area filter, the last of the surface
        # filters still being handed out by hand. Six branches passed it
        # and the seventh, ``path``, did not, so ``PathSearch`` pinned it
        # at 1.0 and a model declaring 50 was filtered at 1.0 in silence.
        # What that cost, on verification problem 86: Spencer 1.1728
        # (-26.4 %) on a 2.41 ft2 skin, against 1.5841 (-0.62 %) on the
        # 201.95 ft2 mechanism the manual publishes. Defect D51.
        # v0.1.412 (D369) — through ``effective_min_area``: the ``or`` that
        # stood here read a declared 0 ("no area filter") as an empty
        # field and filtered with the fallback.
        min_area=effective_min_area(s_search),
    )


def build_evaluator(project, method_id: str, *, method=None,
                    num_slices: Optional[int] = None):
    """The search a statistical run evaluates a KNOWN surface with.

    A ``GridSearch`` that is never run, carrying every project setting
    :func:`build_search` hands a search: the admissibility screens, the
    Surface Filters, the Slope Limits, the seismic mode, the focus objects
    and the Minimum Area. None when ``method_id`` is not registered and no
    ``method`` is handed in.

    v0.1.235 (D92) — ``run_global_minimum`` and ``run_sensitivity``
    assembled a ``GridSearch`` by hand, with the method and the screens and
    nothing else, and ``min_area=0``. A circle that defines two sliding
    masses was then answered, sample by sample, for the mass the filters had
    removed from the deterministic run: on the notched model of verification
    problem 22 (Fredlund and Krahn 1977) with a Minimum Elevation of 30 ft,
    the bare search answers the circle 1.38202 (the deep mass) where the
    configured one answers 3.35931 (the mass the filter keeps). The
    histogram belonged to another mechanism and nothing said so. It was
    the third door of one fault: v0.1.74 closed it for the searches and
    v0.1.108 for the methods.

    Why a ``GridSearch`` whatever search the project declares: evaluating a
    GIVEN surface (``evaluate_circle``, ``evaluate_surface``) is
    ``BaseSearch``'s and the same for every kind; the kinds differ in how
    they GENERATE surfaces, which a re-evaluation never does.

    Declared: under a critical-seismic-coefficient mode the evaluator picks,
    among the masses of a circle, the one with the lowest Ky, as the
    deterministic run does, and pays for the Ky solves that takes.

    Args:
        method: the method to evaluate with, when the caller already built
            it. The samplers pass the one built from the DESIGN-FACTORED
            project (``method_factory``), which this function must not
            replace with one of its own.
        num_slices: the slicing of the re-evaluations; the project's when
            None.
    """
    if num_slices is None:
        num_slices = project.settings.methods.num_slices
    if method is None:
        method = build_method(project, method_id, num_slices)
    if method is None:
        return None
    from .search import GridSearch
    return GridSearch(**_search_common(project, method, int(num_slices)))


# ======================================================================
def build_search(project, method_id: str, progress_cb: Optional[Callable] = None):
    """The search object for ``method_id``, configured from the project.

    Exposed so the Overall Slope probabilistic analysis and Optimize
    Surfaces can rebuild EXACTLY the same search once per sample rather
    than duplicating this dispatch. Returns None when ``method_id`` is
    not registered.
    """
    from ogr_core.project.settings import is_auto_refine_non_circular

    method = build_method(project, method_id)
    if method is None:
        return None

    s = project.settings
    s_search = s.search
    num_slices = s.methods.num_slices
    search_method = s_search.search_method

    def _seed_kw() -> dict:
        """The project's seed, for the searches that draw at random.

        v0.1.74 — the Random Numbers page promised a pseudo-random run
        "will give exactly the same results", and no search had ever been
        told which seed to use.
        """
        if search_method in _DETERMINISTIC_SEARCHES:
            return {}
        return {"seed": s.analysis_seed()}

    def _optimize_kw() -> dict:
        """Optimize Surfaces, for the NON-CIRCULAR searches only.

        v0.1.104 — the whole panel was editable, saved and read by nobody
        (defect D08, anomaly A9-1): ticking the box on a Block Search
        stored the tick and changed nothing. It is not in ``common``
        because the reference offers the option for Surface Type =
        Non-Circular alone; a circular search would only be able to ignore
        it, which is the fault this closes, not one to repeat.

        The optimisation gets the project's seed too. Without one the walk
        would draw from ``random.Random(None)`` and the same model would
        give a different answer on every run — which is exactly what the
        Random Numbers page promises it will not do.
        """
        from .optimize import optimize_kwargs
        kw = dict(optimize_kwargs(s))
        if kw.get("optimize") is not None:
            kw["optimize_seed"] = s.analysis_seed()
        return kw

    # v0.1.235 (D92) — what EVERY search takes is assembled in one place,
    # ``_search_common``, which the statistical re-evaluation reads too
    # (``build_evaluator``). The seed stays here: it belongs to the
    # searches that draw, and a re-evaluation draws nothing.
    common = dict(_search_common(project, method, num_slices, progress_cb),
                  **_seed_kw())

    if search_method == "slope":
        from .search import SlopeSearch
        # ``slope_limits`` reaches this search through ``common`` since
        # v0.1.118, but only as the FILTER every search now applies in
        # ``_best_of_masses``. Its GENERATION still derives the entry/exit
        # window from the ground profile and reads no user-supplied limit,
        # which is what ``settings_warnings`` still warns about.
        #
        # v0.1.103 — the LOWER checkbox used to decide nothing: its angle
        # was passed whether or not the box was ticked, so a user who
        # changed the number without ticking got it applied anyway. Same
        # fault as the Path Search's, found while inventorying which
        # settings have a reader at all. Every model of the reference bank
        # stores this field at -45, which is also the search's own default,
        # so gating it moves nothing that exists today.
        return SlopeSearch(
            num_surfaces=s_search.num_surfaces,
            initial_angle_lower_deg=(
                s_search.initial_angle_at_toe_lower_deg
                if s_search.initial_angle_at_toe_lower_enabled else -45.0),
            initial_angle_upper_deg=(
                s_search.initial_angle_at_toe_upper_deg
                if s_search.initial_angle_at_toe_upper_enabled else None),
            **common,
        )

    if search_method == "auto_refine":
        auto_refine_kw = dict(
            # v0.1.103 — both of these used to come from a SECOND field of
            # the same name-but-not-quite (``auto_refine_divisions`` and
            # ``auto_refine_iterations``), which the interface wrote from
            # the same widget and a script never touched. The iterations
            # one defaulted to 5 against the 10 the panel displayed, so a
            # model built by code ran half the search it declared.
            divisions=s_search.auto_refine_divisions_along_slope,
            circles_per_division=getattr(
                s_search, "auto_refine_circles_per_division", 10),
            iterations=s_search.auto_refine_num_iterations,
            next_iter_fraction=getattr(
                s_search, "auto_refine_divisions_to_use_pct", 50.0),
        )
        # v0.1.128, defect D32 — the branch that had never asked the
        # question. Auto Refine is offered under BOTH surface types and
        # this dispatch read the method alone, so a model declaring
        # Non-Circular got the circular search and its circles, silently.
        # The setting that configures the conversion,
        # ``auto_refine_num_vertices_along_surface``, had no reader at all.
        if is_auto_refine_non_circular(s_search):
            from .search import AutoRefineNonCircularSearch
            return AutoRefineNonCircularSearch(
                num_vertices=s_search.auto_refine_num_vertices_along_surface,
                **auto_refine_kw,
                # The optimisation is part of the documented method here,
                # not an extra: the reference has it ON by default for
                # this search and recommends never turning it off.
                **_optimize_kw(),
                **common,
            )
        from .search import AutoRefineSearch
        return AutoRefineSearch(**auto_refine_kw, **common)

    if search_method == "block":
        from .search import BlockSearch
        return BlockSearch(
            num_groups=s_search.block_num_groups,
            # v0.1.233 (D99) — the reference's Multiple Groups.
            multiple_groups=bool(s_search.block_multiple_groups),
            left_start_angle_deg=s_search.block_left_start_angle_deg,
            left_end_angle_deg=s_search.block_left_end_angle_deg,
            right_start_angle_deg=s_search.block_right_start_angle_deg,
            right_end_angle_deg=s_search.block_right_end_angle_deg,
            num_surfaces=s_search.block_num_surfaces,
            convex_only=s_search.block_convex_only,
            **_optimize_kw(),
            **common,
        )

    if search_method == "path":
        from .search import PathSearch
        return PathSearch(
            # v0.1.103 — every argument on this call used to be read from a
            # field the interface did not show, while the one it did show
            # was saved and ignored. Unticked boxes mean AUTOMATIC, which is
            # how the reference describes all three: the segment length is
            # then ~0.3·H and the angular window [45° below horizontal,
            # β − 5°]. The angles travel in the absolute convention and
            # PathSearch converts them; see the note there.
            segment_length=(float(s_search.path_segment_length_value)
                            if s_search.path_segment_length_manual else None),
            initial_angle_lower_deg=(
                s_search.path_initial_angle_at_toe_lower_deg
                if s_search.path_initial_angle_at_toe_lower_enabled else None),
            initial_angle_upper_deg=(
                s_search.path_initial_angle_at_toe_upper_deg
                if s_search.path_initial_angle_at_toe_upper_enabled else None),
            num_surfaces=s_search.path_num_surfaces,
            convex_only=getattr(s_search, "path_convex_only", False),
            # v0.1.104 — this used to read ``path_optimize``, a field the
            # dialog never showed and that defaulted to True, so Path
            # Search optimised on every run while the checkbox the user
            # could see wrote a setting nothing read. One optimisation
            # now, the same one every non-circular search gets.
            **_optimize_kw(),
            **common,
        )

    if search_method == "particle_swarm":
        from .particle_swarm import ParticleSwarmSearch
        # v0.1.579 (D495, OGR-Core 0.2.31) -- «convex surfaces only». The
        # reference's box discards the non-convex surfaces a search GENERATES
        # (its Block Search help, which the others refer to), and the
        # optimisation takes it with «Use checks for depth, elevation, concave
        # surfaces» on (its Optimize Surfaces help). The particles here are
        # circles, convex by construction, so what the box can limit is the
        # optimisation of the swarm's surfaces, with the checks on
        # (``OptimizeSettings.convex_only``). Owner's decision, 2026-12-18.
        pso_opt = _optimize_kw()
        if (getattr(s_search, "pso_convex_only", False)
                and pso_opt.get("optimize") is not None):
            import dataclasses
            pso_opt["optimize"] = dataclasses.replace(
                pso_opt["optimize"], convex_only=True)
        return ParticleSwarmSearch(
            num_particles=s_search.pso_num_particles,
            num_iterations=s_search.pso_num_iterations,
            multiple_minima=s_search.pso_multiple_minima,
            niche_radius_pct=s_search.pso_niche_radius_pct,
            # v0.1.577 (D495) -- the two caps, None when unset
            max_minima=getattr(s_search, "pso_max_minima", None),
            max_minima_fos=getattr(s_search, "pso_max_minima_fos", None),
            enhanced=bool(getattr(s.advanced, "pso_enhanced", True)),
            # The swarm generates circles the way the Slope Search does,
            # so it honours the same two Initial Angle at Toe controls
            # WHEN THE USER TICKS THEM. Unticked it does NOT fall back on
            # the Slope Search's automatic window: that window assumes a
            # toe-exiting circle and hides the deep-seated mechanisms a
            # multimodal search exists to report. See ``_WIDE_ANGLE_LO``.
            **({"initial_angle_lower_deg":
                s_search.initial_angle_at_toe_lower_deg}
               if s_search.initial_angle_at_toe_lower_enabled else {}),
            **({"initial_angle_upper_deg":
                s_search.initial_angle_at_toe_upper_deg}
               if s_search.initial_angle_at_toe_upper_enabled else {}),
            **pso_opt,
            **common,
        )

    if search_method == "simulated_annealing":
        from .search import SimulatedAnnealingSearch
        return SimulatedAnnealingSearch(
            initial_vertices=s_search.sa_initial_vertices,
            generation_steps=s_search.sa_generation_steps,
            tolerance=s_search.sa_tolerance,
            num_fos_compared_before_stopping=(
                s_search.sa_num_fos_compared_before_stopping),
            temperature_coefficient=s_search.sa_temperature_coefficient,
            convex_only=s_search.sa_convex_only,
            **_optimize_kw(),
            **common,
        )

    if search_method != "grid":
        # v0.1.491 (D429) -- this was "Default = Grid Search": any other
        # value, a misspelt one or one of a newer version, ran as a Grid
        # Search without a word. ``check_analysis_settings`` refuses it
        # with its code; a caller that did not ask it is refused here.
        from ogr_core.project.settings import SearchMethod
        raise ValueError(SM.setting_note(
            SM.SEARCH_UNKNOWN, method=format(search_method, ""),
            available=", ".join(m.value for m in SearchMethod)))
    from .search import GridSearch
    return GridSearch(
        grid_x=_grid_range(s_search.grid_x_min, s_search.grid_x_max),
        grid_y=_grid_range(s_search.grid_y_min, s_search.grid_y_max),
        grid_nx=s_search.grid_nx,
        grid_ny=s_search.grid_ny,
        radius_increment=s_search.radius_increment or 1.5,
        # v0.1.88 — was 3.0, which pushed the sampled minimum radius above
        # the reference's at every centre closer than 3 m to the ground.
        # The radius bracket is now the reference's, and a hard-coded floor
        # here would have been the one thing still departing from it.
        min_radius=0.0,
        **common,
    )


def _grid_range(lo, hi):
    """A user-defined grid extent, or None for automatic."""
    if lo is None or hi is None:
        return None
    return (lo, hi)


def _slope_limits(s_search):
    """Explicit slope limits as a tuple of windows, or None.

    v0.1.55 — None means automatic: derived from the ground surface,
    which is what keeps a model portable between geometries.

    v0.1.146 — a model may declare a SECOND window (defect D50), so this
    returns a tuple of ``(left, right)`` pairs rather than one pair. A
    model with only the first set yields a one-element tuple, which every
    reader treats exactly as it treated the bare pair.

    An orphan second set — declared without the first — is DROPPED here
    rather than promoted to the only window, because the two are not
    interchangeable: the toe-side window steers where a Path Search
    starts. ``settings_warnings`` says so; silence would be rule 7 again.
    """
    if (s_search.slope_limit_left is None
            or s_search.slope_limit_right is None):
        return None
    sets = [(s_search.slope_limit_left, s_search.slope_limit_right)]
    lo2 = getattr(s_search, "slope_limit_left_2", None)
    hi2 = getattr(s_search, "slope_limit_right_2", None)
    if lo2 is not None and hi2 is not None:
        sets.append((lo2, hi2))
    return tuple(sets)


# ======================================================================
class AnalysisNotConfigured(ValueError):
    """The project cannot be analysed as configured.

    Carries the list of reasons ``check_analysis_settings`` gave.
    """

    def __init__(self, problems) -> None:
        self.problems = list(problems)
        super().__init__("  ".join(self.problems))


#: v0.1.530 (D258) — at the end of a run with several methods, each method
#: takes the lowest of its own critical surface and the other methods'
#: critical surfaces evaluated with it. The reference documents exactly this
#: as the reason a result changes when a method is added or removed ("at the
#: end of the computation, [it] takes all the global minima surfaces from all
#: methods, and computes them with the other methods, in case one turns out
#: to be a better surface"). A module switch, so the bank can attribute what
#: it moves (``_auditoria/D258_cruce`` of the bank: with the optimised
#: surfaces it wins in 14-16 of some 85 non-circular rows, mostly by less
#: than 0.1 points).
CROSS_METHOD_CRITICALS = True


def _already_seen(search_k, result_k, surface_k, search_m) -> bool:
    """Whether method m's own search has already evaluated ``surface_k``,
    method k's critical surface, so the cross cannot change anything.

    It has when the surface is one the geometry and the seed generate for
    every method (a search with ``SAME_SURFACES_EVERY_SAMPLE``: the grid's
    circles, the Slope, Block and Path populations, measured the same for
    every method in D258) and the two searches are of the same kind, unless
    the surface was STEERED (optimised, or the Slope Search's walk), which
    another method's search does not produce; and when it is a surface the
    user defined, which every method evaluates. Not when either search draws
    without a seed: then the populations differ. Skipping them is what keeps
    a circular grid's run slicing exactly as before (the slice share of
    v0.1.397, ``tests/test_slice_share_v1397.py``).
    """
    if result_k.is_user_surface(surface_k):
        return True
    if not getattr(search_k, "SAME_SURFACES_EVERY_SAMPLE", False)             or type(search_k) is not type(search_m):
        return False
    # With Random Numbers set to "random" there is no seed, and each method
    # draws other surfaces (``probabilistic._draws_from_the_clock``, D417):
    # the populations differ, and the other's critical surface is new to it
    # (found by the review of v0.1.530 on the demo slope's Path Search).
    if getattr(search_k, "seed", 0) is None             or getattr(search_m, "seed", 0) is None:
        return False
    return not any(r is surface_k for r in result_k.steered)


def _cross_method_criticals(project, searches, results) -> dict:
    """Evaluate each method's critical surface with the other methods, and
    give a method the one that beats its own (v0.1.530, D258).

    ``searches`` maps the VERTICAL methods of the run to their search: each
    candidate is evaluated through the method's own search
    (``BaseSearch.evaluate_surface``), so its admissibility, filters, focus
    and objective are the ones its own surfaces met. A surface clipped onto
    a weak layer is handed on as its base, so the method picks its own worst
    case of the layers. The surfaces handed on are the critical ones BEFORE
    any cross: one method's win is not passed to a third. A surface the
    method's own search has already evaluated is not handed on
    (``_already_seen``): there the cross cannot win, and evaluating it again
    would only slice it twice.

    A winner joins the method's population as Optimize Surfaces' does
    (``evaluations``, ``steered``, ``valid_count`` and ``attempts``, the
    identity of D377), and ``critical`` then reports it by its own rule
    (``rank_key``). ``crossed`` and ``crossed_from`` say where it came from.

    Returns ``{method: note}`` for the methods whose critical surface
    changed. A method with non-vertical slices (Sarma) neither gives nor
    takes: its wedges are its own.
    """
    import copy

    from .search import as_published, frozen_evaluation
    from .surface import WeakLayerSurface

    owners = [m for m in searches
              if getattr(results.get(m), "critical", None) is not None]
    if len(owners) < 2:
        return {}
    handed = {m: results[m].critical for m in owners}
    out = {}
    for m in owners:
        search, sr = searches[m], results[m]
        own = handed[m]
        best = source = None
        for k in owners:
            if k == m or _already_seen(searches[k], results[k], handed[k],
                                       search):
                continue
            surface = handed[k].surface
            if isinstance(surface, WeakLayerSurface):
                surface = surface.base
            with frozen_evaluation(search, project):
                r = as_published(
                    search.evaluate_surface(project, copy.deepcopy(surface)),
                    getattr(sr, "includes_inadmissible", False))
            if r is None or not r.is_valid:
                continue
            if best is None or sr.rank_key(r) < sr.rank_key(best):
                best, source = r, k
        if best is None or not sr.rank_key(best) < sr.rank_key(own):
            continue
        sr.evaluations.append(best)
        sr.steered.append(best)
        sr.valid_count += 1
        sr.attempts += 1
        sr.crossed, sr.crossed_from = best, source
        out[m] = _mnote(MN.CROSSED_CRITICAL, source=source,
                        factor=sr.score(best), own=sr.score(own))
    return out


@pooled   # v0.1.396 (V17): one process pool for every method's search
def run_analysis(project, method_ids=None,
                 progress_cb: Optional[Callable] = None,
                 *, allow_unconfigured: bool = False,
                 spill_slices: bool = True) -> AnalysisOutcome:
    """Run one configured search per method and return every result.

    ``progress_cb(done, total)`` is called across the whole run, not per
    method, so a caller driving a progress bar needs no arithmetic.

    v0.1.57 — the design-standard partial factors are applied HERE, once,
    by substituting a factored **copy** of the project. Every analysis
    path downstream then reads the factored values without knowing the
    feature exists, and the caller's project is never modified.

    v0.1.125 — this **refuses** a project ``check_analysis_settings``
    objects to, raising :class:`AnalysisNotConfigured`. The guard was
    written in v0.1.77 and then wired only into the command line and the
    interface, so the one caller that most needed it — a script — kept
    getting a plausible factor of safety computed from settings that had
    been silently dropped. A material taking its pore pressure from a
    finite-element field that was never computed reports u = 0
    everywhere, which looks exactly like a dry slope.

    ``allow_unconfigured`` runs anyway, for a caller that has already
    read the problems and decided.

    v0.1.408 (D383) — a grid of ``slice_store.SPILL_MIN_CIRCLES`` nominal
    circles or more keeps the slices of its population in a
    ``slice_store.SliceStore``, one for the run, and only the special
    surfaces in memory. ``spill_slices=False`` is for a caller that keeps
    only the critical surfaces (the deterministic run of the statistics,
    the stages of a transient), which would write the population for
    nothing.
    """
    if not allow_unconfigured:
        problems = check_analysis_settings(project)
        if problems:
            raise AnalysisNotConfigured(problems)

    from ogr_core.project import prepare_analysis_project
    project, factor_report = prepare_analysis_project(project)

    if method_ids is None:
        method_ids = list(project.settings.methods.enabled_methods)
    method_ids = list(method_ids) or ["bishop_simplified"]

    known = method_registry()
    warnings: list[str] = settings_warnings(project, method_ids)
    # v0.1.298 (D298) - a region whose material no longer exists is said
    # first, with its remedy: the run goes on (the owner's decision), and
    # every surface through it is refused under its own name.
    from ogr_core.project.rules import orphan_assignment_messages
    warnings = orphan_assignment_messages(project) + warnings
    results: dict = {}
    n_methods = len(method_ids)
    # v0.1.397 (V18) — the grid's circles sliced once for every method, in
    # series (``search.SliceShare``): read by each method after the first
    from .search import GridSearch, SliceShare
    from .slice_store import SliceStore, wants_store
    # v0.1.464 (D357) -- the share is read by the VERTICAL methods only: a
    # method with non-vertical slices builds its own wedges, and counting it
    # as a follower would leave the records alive to the end (D393).
    skip_nv = non_vertical_skip(project)
    n_known = sum(1 for mid in method_ids if mid in known
                  and not getattr(known[mid], "NON_VERTICAL", False))
    share = SliceShare(followers=n_known - 1) if n_known > 1 else None
    store = None
    # v0.1.530 (D258) -- the run goes in two passes: every search first,
    # then the cross of their critical surfaces (``_cross_method_criticals``),
    # then each method's notes, on the surface it finally reports. What used
    # to be said between two methods is kept in ``said``, in its order, so
    # the warnings come out in the order they always did.
    said: list = []            # ("line", text) or ("run", mid, search, nv)
    searches: dict = {}        # the vertical methods' searches, for the cross

    for i, mid in enumerate(method_ids):
        if mid not in known:
            # v0.1.77 — this used to be a bare ``continue``, and that is
            # how "Janbu Corrected" could be ticked in Project Settings
            # and produce nothing whatsoever. An unrunnable method now
            # leaves a trace.
            said.append(("line", _mnote(MN.UNREGISTERED, method=mid,
                                        available=", ".join(sorted(known)))))
            continue
        non_vertical = getattr(known[mid], "NON_VERTICAL", False)
        if non_vertical and skip_nv is not None:
            said.append(("once", method_note(mid, _mnote(skip_nv))))
            continue
        bad = sarma_setting_problem(project) if non_vertical else None
        if bad is not None:
            said.append(("line", method_note(mid, _mnote(
                MN.SARMA_BAD_SETTING, field=bad[0], value=bad[1]))))
            continue
        bad = (gle_setting_problem(project) if mid in _INTERSLICE_METHODS
               else None)
        if bad is not None:
            said.append(("line", method_note(mid, _mnote(bad[0], **bad[1]))))
            continue

        def _progress(done, total, _i=i, _n=n_methods):
            if progress_cb is not None:
                progress_cb(_i * total + done, _n * total)

        search = build_search(project, mid, progress_cb=_progress)
        if search is None:  # pragma: no cover - guarded by the check above
            continue
        if (share is not None and isinstance(search, GridSearch)
                and not non_vertical):
            search.slice_share = share
        # v0.1.408 (D383) — one store for every method of the run
        if spill_slices and wants_store(search):
            if store is None:
                store = SliceStore()
            search.slice_store = store
        results[mid] = search.run(project)
        said.append(("run", mid, search, non_vertical))
        if not non_vertical:
            searches[mid] = search

    # v0.1.530 (D258) -- each method takes the lowest of its own critical
    # surface and the others' evaluated with it, as the reference does
    crossed = (_cross_method_criticals(project, searches, results)
               if CROSS_METHOD_CRITICALS else {})

    for item in said:
        if item[0] == "line":
            warnings.append(item[1])
            continue
        if item[0] == "once":
            if item[1] not in warnings:
                warnings.append(item[1])
            continue
        _kind, mid, search, non_vertical = item
        # v0.1.499 (D437) — the seismic lines are computed HERE, before any
        # note reads ``critical``: with upslope sliding they decide which
        # surface the run publishes (the largest net displacement), and the
        # notes below are about that surface. Said where they always were,
        # further down, so the order of the warnings does not change.
        seismic_lines = _seismic_notes(project, mid, results[mid])
        # v0.1.530 (D258) -- said only if the crossed surface is still the
        # one published: on a Newmark run with upslope sliding the lines
        # above may have published another (the review of v0.1.530)
        if mid in crossed and results[mid].crossed is getattr(
                results[mid], "critical", None):
            warnings.append(method_note(mid, crossed[mid]))
        # v0.1.100 — a surface that daylights near-vertically has a factor
        # of safety that moves with the slice count. Said once per method,
        # on the surface the run actually reports.
        crit = getattr(results[mid], "critical", None)
        if crit is not None:
            for note in daylight_tangent_note(crit, search.num_slices):
                line = method_note(mid, note)
                if line not in warnings:
                    warnings.append(line)
        # v0.1.135 — and once per method, how little separated the answer
        # from being thrown out by the m-alpha check. Asked on the same
        # ``crit`` as the daylight note and for the same reason: it is a
        # statement about the surface the run REPORTS, not about the
        # population it looked at.
        # v0.1.159 (D63) — and what the inter-slice inclination search did
        # when it found no root: how far apart the two factors it averaged
        # were, and whether a lambda was lost to the solver's own budget.
        # Same shape and same reason as the notes around it — a property of
        # the surface the run REPORTS — and deliberately a NOTE rather than
        # an ``error_message``, which would be a veto.
        if crit is not None:
            for note in lambda_fallback_notes(crit):
                line = method_note(mid, note)
                if line not in warnings:
                    warnings.append(line)
        if crit is not None:
            for note in m_alpha_margin_note(crit):
                line = method_note(mid, note)
                if line not in warnings:
                    warnings.append(line)
        if non_vertical:
            for note in sarma_notes(crit, search):
                line = method_note(mid, note)
                if line not in warnings:
                    warnings.append(line)
        # v0.1.213 (D84) -- and whether any slice of it resisted nothing
        # because its strength estimate was clipped. On the same ``crit``
        # and for the same reason as the two above.
        if crit is not None:
            for note in zero_strength_note(crit):
                line = method_note(mid, note)
                if line not in warnings:
                    warnings.append(line)
            # v0.1.560 (D536) -- and whether any base in tension was solved
            # with no strength because its own would have been negative.
            for note in tension_zero_strength_note(crit):
                line = method_note(mid, note)
                if line not in warnings:
                    warnings.append(line)
        # v0.1.138 — and whether any reinforcement is drawn head-first
        # into the stable ground. On the SAME ``crit`` and for the same
        # reason as the two above: which side of the surface an end falls
        # on is a property of the surface the run reports, so it cannot be
        # settled once per model, and asking it per trial surface would
        # recompute the same sentence thousands of times.
        if crit is not None:
            for note in reversed_support_notes(project, crit):
                line = method_note(mid, note)
                if line not in warnings:
                    warnings.append(line)
        # v0.1.155 — and how many of the placed supports put no force
        # on the surface this method reports, and why (D62). On the
        # SAME ``crit`` and for the same reason as the three notes
        # above: which supports contribute is a property of the
        # surface being priced, so it cannot be settled once per
        # model, and asking it inside the search would recompute the
        # same sentence thousands of times. AFTER the D40 note on
        # purpose — that one is the more specific claim, about a
        # support that DOES cross — and a separate sentence from it,
        # because the two have different criteria for staying quiet.
        if crit is not None:
            for note in uncontributing_support_notes(project, crit):
                line = method_note(mid, note)
                if line not in warnings:
                    warnings.append(line)
        # v0.1.559 (D492) — and whether a lower surface was passed over for
        # being inadmissible: the run publishes the lowest admissible one,
        # and says so when the lowest of all is another.
        # v0.1.634 — or whether the one published is inadmissible, when the
        # project asks for the lowest of all.
        for note in (lower_inadmissible_note(results[mid])
                     + published_inadmissible_note(results[mid])):
            line = method_note(mid, note)
            if line not in warnings:
                warnings.append(line)
        # v0.1.102 — and once per method, whether the answer came off the
        # boundary of the region that was searched at all.
        for note in grid_edge_note(search, results[mid]):
            line = method_note(mid, note)
            if line not in warnings:
                warnings.append(line)
        # v0.1.121 — anything the search itself decided it had to say, such
        # as a weak-layer case set that had to be truncated. Prefixed with
        # the method because the same surface can be truncated under one
        # method and not another.
        for note in getattr(results[mid], "notes", ()):
            line = method_note(mid, note)
            if line not in warnings:
                warnings.append(line)
        # v0.1.127 — the seismic modes have their own things to say, and
        # the Newmark displacement is attached after the search rather than
        # inside it (above, since v0.1.499). The search does not need it:
        # the displacement of a rigid block sliding one way never increases
        # with the critical acceleration, so the surface that moves the most
        # is the one with the lowest Ky, which is what the search already
        # minimised. With upslope sliding that premise fails (D437), and the
        # run publishes the largest net displacement among the surfaces the
        # same search found: integrating a record inside the loop would cost
        # one pass over the record per trial and change the population.
        for line in seismic_lines:
            if line not in warnings:
                warnings.append(line)

    return AnalysisOutcome(results, factor_report, warnings, project)


# ----------------------------------------------------------------------
def evaluate_surfaces(project, surface, method_ids=None, *,
                      allow_unconfigured: bool = False) -> AnalysisOutcome:
    """Evaluate ONE given slip surface with each method, as a run would.

    v0.1.194 (spec 008). The door for "what is the factor of safety of
    THIS surface", and it goes through exactly what :func:`run_analysis`
    goes through, in the same order:

    - the same refusal (``check_analysis_settings``);
    - the same factored copy (``prepare_analysis_project``: the design
      factors and, since v0.1.228, the Generalized Anisotropic links);
    - the same configured method and search (``build_search``), so the
      admissibility checks, the surface filters, the slope limits and the
      seismic objective are the project's own;
    - ``BaseSearch.evaluate_surface``, which hands a circle to
      ``evaluate_circle`` and so walks the sliding masses — the door that
      fixed the factor-of-24 lens of v0.1.101;
    - the seismic modes' rule (``_seismic_lines``, since v0.1.451, D406):
      the Newmark displacement and the notes of a missing or unusable
      record, an unknown polarity, a kh the Ky replaces and a surface with
      no Ky. Until then this door gave the Ky alone.

    A second door with its own defaults would be a second answer to the
    same question, which is precisely what v0.1.101 found this door had
    been. ``results`` maps each method id to a :class:`LEMResult`, or to
    None when the surface gives no result, and then ``warnings`` says why
    (:func:`_given_refusal`). The surface is copied per method, because the
    evaluation writes its ground crossings on it.
    """
    import copy

    if not allow_unconfigured:
        problems = check_analysis_settings(project)
        if problems:
            raise AnalysisNotConfigured(problems)

    from ogr_core.project import prepare_analysis_project
    project, factor_report = prepare_analysis_project(project)

    if method_ids is None:
        method_ids = list(project.settings.methods.enabled_methods)
    method_ids = list(method_ids) or ["bishop_simplified"]

    known = method_registry()
    warnings: list[str] = settings_warnings(project, method_ids)
    # v0.1.298 (D298) - a region whose material no longer exists is said
    # first, with its remedy: the run goes on (the owner's decision), and
    # every surface through it is refused under its own name.
    from ogr_core.project.rules import orphan_assignment_messages
    warnings = orphan_assignment_messages(project) + warnings
    results: dict = {}
    for mid in method_ids:
        if mid not in known:
            warnings.append(_mnote(MN.UNREGISTERED, method=mid,
                                   available=", ".join(sorted(known))))
            continue
        # v0.1.464 (D357) -- the run's skip of a method with non-vertical
        # slices, said once, as in ``run_analysis``.
        if getattr(known[mid], "NON_VERTICAL", False):
            _why = non_vertical_skip(project)
            if _why is not None:
                warnings.append(method_note(mid, _mnote(_why)))
                continue
            _bad = sarma_setting_problem(project)
            if _bad is not None:
                warnings.append(method_note(mid, _mnote(
                    MN.SARMA_BAD_SETTING, field=_bad[0], value=_bad[1])))
                continue
        if mid in _INTERSLICE_METHODS:
            _bad = gle_setting_problem(project)
            if _bad is not None:
                warnings.append(method_note(mid, _mnote(_bad[0], **_bad[1])))
                continue
        search = build_search(project, mid)
        # v0.1.385 (V7) -- the freeze every door outside a search now takes,
        # without its fallback: a model where freezing raises let that error
        # out of here before, and still does.
        from .search import as_published, frozen_evaluation
        noted = list(getattr(search, "_pending_notes", None) or ())
        with frozen_evaluation(search, project, fallback=False):
            results[mid] = as_published(
                search.evaluate_surface(project, copy.deepcopy(surface)),
                search.critical_includes_inadmissible)
            # v0.1.471 (D357) -- with «optimised, global minimum» a surface
            # evaluated alone is its own global minimum: its faces are
            # optimised, or the setting would do nothing at this door
            better = search.optimized_angles_of(project, results[mid])
            if better is not None:
                results[mid] = better
        # v0.1.446 (D403) — what the search noted while evaluating it, as
        # a run carries it: the ceiling of a weak-layer clip with its
        # angles, the cap on the weak-layer cases. With "automatic cases"
        # the ceiling can drop the clipped case and leave the unclipped
        # one, and this door gave that factor (4.005 for 1.598 on the joint
        # of test_weak_layer_v1121) without a word.
        for line in getattr(search, "_pending_notes", None) or ():
            if line not in noted:
                warnings.append(method_note(mid, line))
        # v0.1.464 (D357) -- Sarma's notes on the surface, as a run says
        # them on its critical one
        if (results[mid] is not None
                and getattr(known[mid], "NON_VERTICAL", False)):
            for note in sarma_notes(results[mid]):
                line = method_note(mid, note)
                if line not in warnings:
                    warnings.append(line)
        if results[mid] is None:
            # v0.1.258 (D244) — WHY there is no result, from the search
            # itself. Every refusal used to come out as "the surface does
            # not cut the model", which is the wrong thing to tell someone
            # whose polyline ends a metre under the ground.
            warnings.append(method_note(mid, _given_refusal(search, project)))
        else:
            # v0.1.451 (D406) — the Newmark displacement and the seismic
            # notes, by the run's own rule (``_seismic_lines``): this door
            # gave the Ky alone. Not for a method without a result: the
            # run's population is never None, but here None is a refusal,
            # and ``surface_evaluate`` takes every note of a refused method
            # as the reason it was refused (``notes``), which a seismic note
            # is not. An invalid result is a result, and gets them.
            for line in _seismic_lines(project, mid, [results[mid]],
                                       one_surface=True):
                if line not in warnings:
                    warnings.append(line)
    # v0.1.387 (D381) — as a search's run does: the results hold the
    # materials they were solved with, not the project's own objects.
    from .search import detach_materials
    detach_materials(project, [r for r in results.values() if r is not None])
    return AnalysisOutcome(results, factor_report, warnings, project)


def _given_refusal(search, project):
    """Why ``search`` gave no result for the one surface it was handed.

    The rule is the search's (:meth:`BaseSearch.given_refusal`, v0.1.493,
    D436), which Optimize asks too: one rule, one place.
    """
    return search.given_refusal(project)


# ----------------------------------------------------------------------
def _seismic_notes(project, method_id: str, result) -> list:
    """Attach the Newmark displacements and report what could not be done.

    Returns the lines the run has to say. Three of them are worth saying
    out loud, and all three are cases where a number would otherwise
    appear that means something else:

    * the Newmark mode is on and **no record is chosen**, so there is
      nothing to integrate. Reported, and no displacement is invented;
    * the record is there but cannot be integrated — too few samples,
      a non-positive interval;
    * some surfaces have **no Ky at all**, because no coefficient below
      the ceiling brought their factor down to the target. Those surfaces
      are not "strong with a large Ky", they are unanswered, and a count
      of them belongs in the report.

    v0.1.429 (D397) -- every surface the run analysed, the user's included
    (``all_evaluations_of``). Until this version only the search population
    got a displacement, so a hand-drawn surface reported as the critical one
    (the lowest Ky) had none: the headline fell back to Ky without a word,
    and the surfaces of the run showed 8.95 cm as the largest movement while
    the critical one would move 34.8 cm (the demo slope, Bishop, a 0.3 g
    sinusoid of 2 Hz for 4 s: the bench's d397). The count of surfaces
    without a Ky reads the same list, so a user's surface left without one
    is counted, and said.

    v0.1.451 (D406) -- the body is :func:`_seismic_lines`, which
    :func:`evaluate_surfaces` asks too for its one surface: the rule is one
    for the two doors.
    """
    cfg = getattr(project.settings, "seismic", None)
    if cfg is None or not cfg.needs_ky or result is None:
        # before the list: a run without the modes pays nothing for them
        return []
    from .search import all_evaluations_of
    return _seismic_lines(project, method_id, all_evaluations_of(result),
                          result=result)


def _seismic_lines(project, method_id: str, evaluations, *,
                   one_surface: bool = False, result=None) -> list:
    """The Newmark displacements of ``evaluations`` and the lines the run has
    to say about them -- :func:`_seismic_notes`'s rule, for any list of
    evaluated surfaces (v0.1.451, D406).

    A run hands it every surface it analysed; :func:`evaluate_surfaces`
    hands it the one surface it was given, per method. That door computed
    the Ky (``_solve_ky``) and stopped there: no displacement, and none of
    the five notes, so a surface asked by hand on a model that asks for
    Newmark came back with a Ky and nothing else (measured with 0.1.450 on
    the demo slope with a user's polyline and a 0.3 g sinusoid: the run gave
    0.3475 m, the door nothing), and a project with kh = 0.10 and no record
    said neither that the Ky replaces the kh nor that no record is chosen.

    ``one_surface`` for that door: a surface without a Ky is said as what it
    is (``SEISMIC_NO_KY_GIVEN``), since there is no ranking for it to be
    excluded from, and «1 of 1 surfaces have» is the run's sentence about a
    population (review of 0.1.451).

    ``result``, the run's ``SearchResult`` when the run asks: the critical
    surface the static-instability note names is the one it publishes, read
    after the displacements are attached (v0.1.498, D439).
    """
    cfg = getattr(project.settings, "seismic", None)
    if cfg is None or not cfg.needs_ky:
        return []

    lines: list = []
    # A model that already applies a pseudo-static coefficient AND asks
    # for Ky is asking two questions at once, and only one of them gets
    # answered: Ky is solved over kh from zero, so the stored coefficient
    # is REPLACED, not added to. Said out loud, because the factor of
    # safety on screen and the Ky beside it then come from different
    # loadings.
    seismic_load = getattr(project, "seismic", None)
    if (getattr(seismic_load, "enabled", False)
            and float(getattr(seismic_load, "kh", 0.0) or 0.0) != 0.0):
        lines.append(method_note(method_id, _mnote(
            MN.SEISMIC_KH_REPLACED, kh=seismic_load.kh)))
    valid = [r for r in evaluations if r.is_valid]

    def _has_ky(res) -> bool:
        value = (res.details or {}).get("ky")
        # ``is None`` explicitly: ``math.isfinite(None)`` raises, and a
        # TypeError raised while WRITING THE REPORT would lose an analysis
        # that had already finished.
        return value is not None and math.isfinite(value)

    unanswered = sum(1 for r in valid if not _has_ky(r))
    if unanswered and one_surface:
        lines.append(method_note(method_id, _mnote(
            MN.SEISMIC_NO_KY_GIVEN, k_max=DEFAULT_K_MAX)))
    elif unanswered:
        lines.append(method_note(method_id, _mnote(
            MN.SEISMIC_NO_KY, unanswered=unanswered, valid=len(valid),
            k_max=DEFAULT_K_MAX)))
    # v0.1.498 (D439) -- said here, after the surfaces without a Ky, and
    # built at the end: the critical surface it may name is the one the
    # run publishes once the displacements are attached
    at = len(lines)
    if cfg.newmark:
        _newmark_lines(project, method_id, cfg, valid, _has_ky, lines)
        # v0.1.499 (D437) -- with upslope sliding the displacement is a net
        # one, and a higher Ky can move more: the run publishes the surface
        # that moves the most (``SearchResult.net_newmark``). Only when some
        # surface got a displacement, so a run without a usable record keeps
        # the lowest Ky, which is what it reports then.
        if (result is not None and cfg.allow_upslope
                and any("newmark_displacement" in (r.details or {})
                        for r in valid)):
            result.net_newmark = True
    note = _static_unstable_note(cfg, valid, one_surface, result)
    if note is not None:
        lines.insert(at, method_note(method_id, note))
    return lines


def _static_unstable_note(cfg, valid, one_surface, result):
    """The note about the surfaces whose factor at kh = 0 is already at or
    below the Ky target, or None (v0.1.498, D439).

    Their Ky is 0, which is what ``critical_coefficient_from`` documents
    and the reference reports, and it is not changed here; but nothing said
    so, and a Newmark run integrated the record with ky = 0 -- a block
    that does not stand without an earthquake -- and published metres of
    displacement (22.04 m on the plane of v1429 with c and tan phi divided
    by 2.5, F(0) = 0.808, measured with 0.1.485 and 0.1.496).

    The surfaces are told apart by the rule that gave them Ky = 0: a
    factor at kh = 0 at or below the target (``yield_acceleration``).
    """
    target = float(cfg.ky_target_fos)
    unstable = [r for r in valid
                if (r.details or {}).get("ky") == 0.0
                and r.fos is not None and r.fos <= target]
    if not unstable:
        return None
    if one_surface:
        return _mnote(MN.SEISMIC_STATIC_UNSTABLE_GIVEN,
                      factor=unstable[0].fos, target=target)
    crit = getattr(result, "critical", None) if result is not None else None
    if crit is not None and any(r is crit for r in unstable):
        return _mnote(MN.SEISMIC_STATIC_UNSTABLE_CRITICAL, n=len(unstable),
                      valid=len(valid), factor=crit.fos, target=target)
    return _mnote(MN.SEISMIC_STATIC_UNSTABLE, n=len(unstable),
                  valid=len(valid), target=target)


def _newmark_lines(project, method_id, cfg, valid, _has_ky, lines) -> None:
    """The Newmark part of :func:`_seismic_lines`: attach the displacement
    of every valid surface with a Ky, and append to ``lines`` what stops
    it. Split out in v0.1.498 (D439) so that a note can follow it."""
    rid = (cfg.record_id or "").strip()
    if not rid:
        lines.append(method_note(method_id, _mnote(MN.NEWMARK_NO_RECORD)))
        return
    record = project.seismic_record_by_id(rid)
    if record is None:
        # v0.1.497 (D440) -- a record IS chosen and the project has none with
        # its id (a hand-edited .ogr: deleting one in the window or with
        # ``seismic_record_delete`` clears the choice, ``set_seismic_records``,
        # and ``settings_set`` refuses an id it does not know). This said «no
        # seismic record is selected», which sent the reader to a selection
        # that was there.
        lines.append(method_note(method_id, _mnote(
            MN.NEWMARK_RECORD_MISSING, record_id=rid)))
        return
    if not record.is_usable():
        # v0.1.436 (D415) -- with its id: «Record» is a name the program
        # gave, which the window shows in the reader's language
        from ogr_core.messages import joined_name
        lines.append(method_note(method_id, _mnote(
            MN.NEWMARK_UNUSABLE, name=joined_name(record.name, record.id))))
        return

    from .newmark import Polarity, displacement_for_record
    try:
        polarity = Polarity(cfg.polarity)
    except ValueError:
        polarity = Polarity.MAXIMUM
        lines.append(method_note(method_id, _mnote(
            MN.NEWMARK_POLARITY, polarity=cfg.polarity)))

    for r in valid:
        if not _has_ky(r):
            continue
        ky = r.details["ky"]
        out = displacement_for_record(
            record, float(ky), polarity=polarity,
            allow_upslope=bool(cfg.allow_upslope),
            scale=float(cfg.scale))
        if out is None:
            continue
        if r.details is None:
            r.details = {}
        r.details["newmark_displacement"] = out.displacement
        r.details["newmark_direct"] = out.direct
        r.details["newmark_inverse"] = out.inverse


# ======================================================================
@pooled   # v0.1.396 (V17): one process pool for every level
def run_configured_drawdown_sweep(project, method_ids=None, *,
                                  n_levels: int = 11,
                                  include_total: bool = True,
                                  progress_cb=None):
    """The drawdown level sweep through the same door as ``run_analysis``.

    v0.1.200 (spec 008, F3a; owner's decision "una sola puerta",
    2026-09-24). The interface's sweep searched the RAW project: no design
    factors, no ``check_analysis_settings``, no settings warnings — so with
    a design standard on, the sweep and a plain Compute answered two
    different models. This refuses what ``run_analysis`` refuses, runs on
    the factored copy, and returns ``(DrawdownSweepResult, factor_report,
    warnings)``. With the standard off the copy IS the project, so nothing
    changes.
    """
    from ogr_core.project import prepare_analysis_project
    from ogr_core.statistics import run_drawdown_sweep

    problems = check_analysis_settings(project)
    if not project.settings.groundwater.rapid_drawdown:
        # The interface's precondition, moved here with the rest: without
        # the rapid drawdown analysis there are no two reservoir levels to
        # sweep between.
        problems = list(problems) + [run_note(SWEEP_ENABLE_DRAWDOWN)]
    if problems:
        raise AnalysisNotConfigured(problems)
    method_ids = (list(method_ids) if method_ids else
                  list(project.settings.methods.enabled_methods)
                  or ["bishop_simplified"])
    factored, report = prepare_analysis_project(project)
    warnings = list(settings_warnings(factored, method_ids))
    # v0.1.464 (D357) -- a sweep is a drawdown: a method with non-vertical
    # slices is not computed, said once, as in ``run_analysis``
    known = method_registry()
    for mid in [m for m in method_ids
                if getattr(known.get(m), "NON_VERTICAL", False)]:
        warnings.append(method_note(mid, _mnote(MN.SARMA_DRAWDOWN)))
        method_ids = [m for m in method_ids if m != mid]
    # v0.1.366 (D362) — each level's search can be stopped by a watcher of
    # this thread (``ogr_core.progress``); the bar keeps the levels, which
    # ``run_drawdown_sweep`` reports
    from ogr_core.progress import checkpoint
    searches = {mid: build_search(factored, mid,
                                  progress_cb=lambda _d, _t: checkpoint())
                for mid in method_ids}
    missing = [mid for mid, s in searches.items() if s is None]
    if missing:
        raise AnalysisNotConfigured(
            [run_note(SEARCH_NOT_BUILT, methods=", ".join(missing))])

    # v0.1.424 (D373) — a NEW search for every level. The ones built above
    # only answer, before the first level, whether each method's search can
    # be built at all (and a drawdown wrapper's refusal is raised there, not
    # lost as a failed level). Until this version they were also the
    # factory, so every level re-ran the same object: the Slope Search and
    # the Particle Swarm draw their generator in ``__init__`` and ``run``
    # does not reset it, so each level started from the random state the
    # previous one left. Measured with the compute audit's probe S2
    # (0.1.377), the Morgenstern slope with a seeded Slope Search: the total
    # drawdown answered 1.20381 in a sweep of 2 levels and 1.20561 in one of
    # 4 -- the same water, another factor depending on what was swept
    # before. Overall Slope builds one per sample for the same reason.
    def fresh(mid):
        return build_search(factored, mid,
                            progress_cb=lambda _d, _t: checkpoint())

    result = run_drawdown_sweep(factored, fresh, method_ids,
                                n_levels=int(n_levels),
                                include_total=bool(include_total),
                                progress_cb=progress_cb)
    return result, report, warnings


# ======================================================================
# v0.1.201 (spec 008, F3b) — statistics, back analysis and optimisation
# through the analysis door (owner's decision "una sola puerta",
# 2026-09-24). Each refuses what ``run_analysis`` refuses, runs on the
# design-factored copy with the project's settings and seed, and returns
# the factor report and the settings warnings with its result. With the
# design standard off the factored copy IS the project, so nothing moves.
# ======================================================================
from dataclasses import dataclass as _dataclass, field as _field  # noqa: E402


@_dataclass
class StatisticsOutcome:
    """What Compute Statistics produced."""

    probabilistic: object = None       # ProbabilisticResult, or None
    sensitivity: object = None         # SensitivityResult, or None
    #: ``method_id -> critical LEMResult`` of the deterministic run.
    deterministic: dict = _field(default_factory=dict)
    factor_report: object = None
    warnings: list = _field(default_factory=list)


@pooled   # v0.1.396 (V17): one for the deterministic run and every sample
def run_configured_statistics(project, method_ids=None, *,
                              progress_cb=None) -> StatisticsOutcome:
    """Compute Statistics: the deterministic run, then the probabilistic
    and/or sensitivity analysis the project declares.

    Until v0.1.201 the interface ran the deterministic analysis on the
    design-factored copy and every SAMPLE on the raw project, so with a
    standard on the histogram put over-design factors next to unfactored
    factors of safety; and a refusal of ``run_analysis`` was swallowed and
    reported as "no critical surface". Here each sampled clone is factored
    AFTER its sample (``prepare``), so a sampled cohesion is factored like
    the deterministic one instead of replacing a factored value.
    """
    from ogr_core.project import prepare_analysis_project
    from ogr_core.statistics import SamplingMethod
    from ogr_slip2d.probabilistic import run_global_minimum, run_overall_slope
    from ogr_slip2d.sensitivity import run_sensitivity

    st = project.settings.statistics
    problems = list(check_analysis_settings(project))
    from . import stat_messages as STM
    if not (st.probabilistic_analysis or st.sensitivity_analysis):
        problems.append(STM.stat_note(STM.ENABLE_STATISTICS))
    variables = list(getattr(project, "random_variables", []) or [])
    if not variables:
        problems.append(STM.stat_note(STM.DEFINE_VARIABLE))
    if problems:
        raise AnalysisNotConfigured(problems)
    method_ids = (list(method_ids) if method_ids else
                  list(project.settings.methods.enabled_methods)
                  or ["bishop_simplified"])
    # v0.1.366 (D362) — with the caller's progress: the deterministic run is
    # a full search, and without it the bar stood still and the run could
    # not be stopped until the samples began
    # v0.1.408 (D383) — only its critical surfaces are kept: nothing to
    # spill
    base = run_analysis(project, method_ids, progress_cb=progress_cb,
                        spill_slices=False)
    out = StatisticsOutcome(factor_report=base.factor_report,
                            warnings=list(base.warnings))
    out.deterministic = {mid: sr.critical
                         for mid, sr in (base.results or {}).items()
                         if sr is not None and sr.critical is not None}
    if not out.deterministic:
        out.warnings.append(STM.stat_note(STM.NO_DETERMINISTIC_CRITICAL))
        return out
    factored, _rep = prepare_analysis_project(project)

    def prepare(clone):
        return prepare_analysis_project(clone)[0]

    # v0.1.491 (D429) -- an unknown one was run as Monte Carlo; it is
    # refused above (``check_analysis_settings``), so this cannot fail
    sampling = (SamplingMethod(st.sampling_method)
                if st.probabilistic_analysis else SamplingMethod.MONTE_CARLO)
    seed = project.settings.analysis_seed()
    num_slices = project.settings.methods.num_slices
    if st.probabilistic_analysis:
        if st.analysis_type == "overall_slope":
            out.probabilistic = run_overall_slope(
                project, lambda mid: build_search(factored, mid), variables,
                list(out.deterministic), num_samples=st.num_samples,
                sampling=sampling, seed=seed,
                deterministic=out.deterministic, progress_cb=progress_cb,
                prepare=prepare)
        else:
            out.probabilistic = run_global_minimum(
                project, out.deterministic, variables,
                num_samples=st.num_samples, sampling=sampling, seed=seed,
                num_slices=num_slices,
                method_factory=lambda mid: build_method(factored, mid,
                                                        num_slices),
                progress_cb=progress_cb, prepare=prepare)
    if st.sensitivity_analysis:
        out.sensitivity = run_sensitivity(
            project, out.deterministic, variables,
            intervals=st.sensitivity_intervals, num_slices=num_slices,
            method_factory=lambda mid: build_method(factored, mid,
                                                    num_slices),
            progress_cb=progress_cb, prepare=prepare)
    return out


def run_configured_back_analysis(project, *, target_fos=None,
                                 elevation=None, method_id=None,
                                 progress_cb=None):
    """Back Analysis of Support Force through the analysis door.

    ``(BackAnalysisResult, factor_report, warnings)``. The values default
    to ``settings.back_analysis``. v0.1.201 — the interface searched the
    raw project with no design factors and no ``check_analysis_settings``.
    """
    from ogr_core.project import prepare_analysis_project

    from .back_analysis import SUPPORTED_METHODS, run_back_analysis

    cfg = project.settings.back_analysis
    target = float(cfg.target_fos if target_fos is None else target_fos)
    y = float(cfg.elevation if elevation is None else elevation)
    mid = cfg.method_id if method_id is None else method_id
    problems = list(check_analysis_settings(project))
    if mid not in SUPPORTED_METHODS:
        problems.append(run_note(BACK_SUPPORTS,
                                 methods=", ".join(SUPPORTED_METHODS),
                                 method=mid))
    if not target > 0:
        problems.append(run_note(BACK_TARGET_POSITIVE))
    if problems:
        raise AnalysisNotConfigured(problems)
    factored, report = prepare_analysis_project(project)
    warnings = list(settings_warnings(factored, [mid]))
    # v0.1.366 (D362) — the search reports too: it is the long part, and
    # without it the bar stood still and the run could not be stopped
    search = build_search(factored, mid, progress_cb=progress_cb)
    if search is None:
        raise AnalysisNotConfigured(
            [run_note(SEARCH_NOT_BUILT, methods=mid)])
    result = run_back_analysis(factored, search, target, y, mid,
                               progress_cb=progress_cb)
    return result, report, warnings


def run_configured_optimization(project, method_id, surface, *,
                                max_iterations=None, progress_cb=None):
    """Optimize Surfaces on one surface, through the analysis door.

    ``(best_surface, best_result, OptimizeReport, factor_report,
    warnings)``. v0.1.201 — the interface's action searched the raw
    project, read none of the project's optimisation settings (400
    iterations typed in a box against the 4000 of the settings) and had
    no seed, so two runs of the same model answered differently.
    """
    from dataclasses import replace

    from ogr_core.project import prepare_analysis_project

    from .optimize import optimize_surface, settings_from_project, walk_start

    # v0.1.528 (D260) -- a surface clipped onto a weak layer is walked
    # through its base, as the search walks it; here, so the window and the
    # agent, which both come through this door, cannot walk it differently.
    # Anything the walk cannot move is passed on as it is, and the walk says
    # why (a caller is meant to ask ``optimisation_refusal`` first).
    surface = walk_start(surface) or surface
    problems = list(check_analysis_settings(project))
    if problems:
        raise AnalysisNotConfigured(problems)
    opts = replace(settings_from_project(project.settings), enabled=True,
                   seed=project.settings.analysis_seed())
    if max_iterations is not None:
        opts = replace(opts, max_iterations=int(max_iterations))
    factored, report = prepare_analysis_project(project)
    warnings = list(settings_warnings(factored, [method_id]))
    search = build_search(factored, method_id)
    if search is None:
        raise AnalysisNotConfigured(
            [run_note(SEARCH_NOT_BUILT, methods=method_id)])
    # v0.1.366 (D362) — with its progress, and the phase said
    from ogr_core.progress import OPTIMIZE, progress_phase
    with progress_phase(OPTIMIZE):
        best, res, rep = optimize_surface(factored, search, surface, opts,
                                          progress_cb=progress_cb)
    # v0.1.471 (D357) -- the window keeps this result as the critical one,
    # so with «optimised, global minimum» Sarma's faces are optimised on it,
    # as a run's critical surface (the walk moved the geometry with the
    # bisector, as the run's walk does)
    from .search import frozen_evaluation
    with frozen_evaluation(search, factored):
        better = search.optimized_angles_of(factored, res)
    if better is not None:
        res = better
    # v0.1.387 (D381) — the window keeps this result in place of the
    # critical one: it holds the materials it was solved with.
    from .search import detach_materials
    detach_materials(factored, [res])
    return best, res, rep, report, warnings
