# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
Results as JSON a language model can read.

A ``SearchResult`` keeps every trial surface with all its slices — about
30 MB for the 4840 circles of the Ej_2 grid — so it is summarised, never
handed over whole. Everything here returns plain JSON: no NaN, no Infinity
(``json.dumps(..., allow_nan=False)`` is the check the tests run, the same
one ``LEMResult.to_dict`` has been held to since v0.1.152), no numpy
scalars, no enums.

What the headline number IS — factor of safety, over-design factor,
critical seismic coefficient or Newmark displacement — is asked of
``ogr_slip2d.reported``, the one place that decides it for the interface
too.

Author: Samuel Sáez López
"""
from __future__ import annotations

import enum
import math
from typing import Optional

from ogr_core.result_rows import face_rows

#: Units of each caption's value, in the SI the engine works in.
_CAPTION_UNITS = {"fos": "-", "overdesign": "-", "ky": "-", "newmark": "m"}


def json_safe(obj):
    """``obj`` as plain JSON: non-finite floats become None."""
    if obj is None or isinstance(obj, (bool, str)):
        return obj
    if isinstance(obj, float):
        return obj if math.isfinite(obj) else None
    if isinstance(obj, int):
        return obj
    if isinstance(obj, enum.Enum):
        return json_safe(obj.value)
    if isinstance(obj, dict):
        return {str(k): json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set, frozenset)):
        return [json_safe(v) for v in obj]
    # numpy scalars and arrays, without importing numpy here
    if hasattr(obj, "tolist") and callable(obj.tolist):
        return json_safe(obj.tolist())
    if hasattr(obj, "item") and callable(obj.item):
        try:
            return json_safe(obj.item())
        except (TypeError, ValueError):
            pass
    if hasattr(obj, "to_dict") and callable(obj.to_dict):
        return json_safe(obj.to_dict())
    if hasattr(obj, "__dataclass_fields__"):
        from dataclasses import asdict
        return json_safe(asdict(obj))
    return str(obj)


def _r(x, nd: int = 6):
    """Round for reading; None stays None."""
    if x is None:
        return None
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return round(x, nd) if math.isfinite(x) else None


# ----------------------------------------------------------------------
def surface_summary(surface) -> Optional[dict]:
    """The geometry of a slip surface, compactly."""
    if surface is None:
        return None
    d = surface.to_dict() if hasattr(surface, "to_dict") else {}
    if not d.get("type"):
        return {"type": type(surface).__name__}
    return _summary_of(d)


def _pairs(verts) -> list:
    return [[_r(v.get("x") if isinstance(v, dict) else v[0]),
             _r(v.get("y") if isinstance(v, dict) else v[1])]
            for v in verts]


def _summary_of(d: dict) -> dict:
    """``surface_summary`` of a serialised surface, by its ``type``.

    v0.1.252 (D251) — a composite and a weak-layer surface came back as
    ``{"type": ...}`` and nothing else, so an agent asking for a critical
    surface clipped to the floor or to a joint got no geometry at all. A
    composite now carries its circle and the vertices it was analysed on;
    a weak-layer surface carries its base (summarised the same way), the
    stretches each active layer wins, and its vertices.
    """
    kind = d.get("type")
    if kind in ("circle", "composite"):
        out = {"type": kind,
               "centre_x": _r(d.get("centre_x")),
               "centre_y": _r(d.get("centre_y")),
               "radius": _r(d.get("radius")),
               "x_left": _r(d.get("x_left")),
               "x_right": _r(d.get("x_right"))}
        if kind == "composite":
            out["vertices"] = _pairs(d.get("vertices") or [])
    elif kind == "polyline":
        out = {"type": "polyline",
               "vertices": _pairs(d.get("polyline", {}).get("vertices", []))}
    elif kind == "weak_layer":
        out = {"type": "weak_layer",
               "x_left": _r(d.get("x_left")),
               "x_right": _r(d.get("x_right")),
               "base": _summary_of(d.get("base") or {}),
               "weak_layers": [{"x0": _r(w.get("x0")), "x1": _r(w.get("x1")),
                                "material_id": w.get("material_id"),
                                "boundary_id": w.get("boundary_id")}
                               for w in (d.get("weak_layers") or [])],
               "vertices": _pairs(d.get("vertices") or [])}
    else:
        out = {"type": kind or "unknown"}
    if d.get("tension_cracks"):
        out["tension_cracks"] = json_safe(d["tension_cracks"])
    return out


def lem_summary(res, *, with_slices: bool = False) -> Optional[dict]:
    """One evaluated surface: factor, convergence, admissibility, geometry."""
    if res is None:
        return None
    details = getattr(res, "details", None) or {}
    out = {
        "fos": _r(res.fos),
        "converged": bool(res.converged),
        "iterations": int(res.iterations),
        "valid": bool(getattr(res, "is_valid", False)),
        "admissible": bool(getattr(res, "admissible", True)),
        "surface": surface_summary(res.surface),
        "n_slices": len(res.slices) if res.slices is not None else 0,
    }
    if res.error_message:
        out["error"] = res.error_message
    if getattr(res, "reason", ""):
        out["reason"] = res.reason
    note = getattr(res, "admissibility_note", "")
    if note:
        out["admissibility_note"] = note
    # v0.1.333 (D314) -- the stable codes of the two sentences and their
    # values, only when there are any, so a valid surface reads as before.
    from ogr_core.messages import json_args
    for key, args in (("message_code", "message_args"),
                      ("note_code", "note_args")):
        code = getattr(res, key, "") or ""
        if code:
            out[key] = code
            out[args] = json_args(getattr(res, args, None) or {})
    extras = {k: _r(details[k]) for k in ("lambda", "ky", "ky_fos",
                                         "newmark_displacement",
                                         # v0.1.464 (D357) -- Sarma's
                                         "sarma_kc", "sarma_min_q",
                                         # v0.1.466 (D451)
                                         "sarma_min_abs_q",
                                         "sarma_max_force_ratio",
                                         "sarma_verticalized",
                                         # v0.1.470 (D452)
                                         "sarma_kc_pole_distance",
                                         "sarma_next_root",
                                         # v0.1.471 (D357)
                                         "sarma_start_fos",
                                         "sarma_angle_trials",
                                         "sarma_angle_jumps")
              if k in details and isinstance(details[k], (int, float))
              and not isinstance(details[k], bool)}
    # v0.1.471 (D357) -- the optimiser of the faces: its mode and the policy
    # it started from (strings, so not in the numbers above)
    for k in ("sarma_angle_mode", "sarma_start_policy"):
        if isinstance(details.get(k), str):
            extras[k] = details[k]
    # v0.1.464 (D357) -- the faces of Sarma's wedges: E (total), E′ and X
    # per face, in increasing x [kN/m], as the method solved them.
    # v0.1.468 -- with the geometry and the strength of each face, from the
    # rows the report and the CSV print (``result_rows.face_rows``); the
    # three keys of 0.1.464 stay. Sarma on vertical slices handed to it as
    # such has no faces to read and keeps the three alone.
    faces = face_rows(res)
    if faces:
        extras["sarma_faces"] = [_face_summary(f) for f in faces]
    elif "sarma_face_thrusts" in details and details["sarma_face_thrusts"]:
        extras["sarma_faces"] = [
            {"E": _r(e), "E_effective": _r(ee), "X": _r(x)}
            for e, ee, x in zip(details["sarma_face_thrusts"],
                                details.get("sarma_face_effective") or [],
                                details.get("sarma_face_shears") or [])]
    # v0.1.213 (D84) -- the slices that resisted nothing because their
    # strength estimate was clipped, only when there are any (0-based, in
    # the slicer's order, as the method published them).
    zero = details.get("zero_strength_slices")
    if zero:
        extras["zero_strength_slices"] = [int(i) for i in zero]
    if extras:
        out["details"] = extras
    # v0.1.243 (D226b) -- how a design standard classed and factored each
    # load on THIS surface: a load that drives one surface can resist
    # another, so this belongs to the result and not to the run.
    loads = load_factor_rows(res)
    if loads:
        out["load_factors"] = loads
    if with_slices:
        out["slices"] = slice_table(res)
    return out


def summary_in_search(search_result, res, *,
                      with_slices: bool = False) -> Optional[dict]:
    """``lem_summary`` of a surface OF A SEARCH, saying whose it is.

    v0.1.442 (D400) — a run analyses the surfaces the user drew along with
    the ones it generates, and one of them may be its critical surface, yet
    no listing said which were which: the ``critical`` of ``analysis_run``
    was a polyline nobody could tell from the search's. A surface of the
    user carries ``"user_defined": true`` in its ``surface``, where
    ``back_analysis_summary`` has put it since v0.1.428, so the summary of a
    surface reads the same wherever it comes from. One of the search carries
    nothing, so a run without user surfaces reads as it always did.

    The one place the listings ask it: ``search_summary`` (critical and
    top), ``results_get`` and every row of ``results_query``.
    """
    from ogr_slip2d.search import is_user_surface_of

    out = lem_summary(res, with_slices=with_slices)
    if out is not None and is_user_surface_of(search_result, res):
        out["surface"] = {**(out.get("surface") or {}), "user_defined": True}
    return out


def _face_summary(f: dict) -> dict:
    """One row of ``face_rows`` for reading: numbers rounded, the two
    sources as they are."""
    return {k: (v if isinstance(v, str) or k == "index" else _r(v))
            for k, v in f.items()}


def load_factor_rows(res) -> list[dict]:
    """``[{load, name, action, drives, factor}]`` for the loads a design
    standard factored on the surface of ``res``; empty without one."""
    factors = getattr(getattr(res, "slices", None), "load_factors", None)
    if not factors:
        return []
    return [{"load": load_id, "name": name, "action": action,
             "drives": bool(drives), "factor": _r(factor)}
            for load_id, (action, drives, factor, name) in factors.items()]


def slice_table(res) -> list[dict]:
    """Per-slice rows: geometry, weight, water and base forces.

    Forces are kN/m and stresses kPa. ``base_normal_force`` is a FORCE,
    not a stress (the v0.1.107 lesson): the effective normal stress is
    ``N/l - u``.
    """
    if res is None or res.slices is None:
        return []
    rows = []
    N = list(getattr(res, "base_normal_force", []) or [])
    S = list(getattr(res, "base_shear_force", []) or [])
    R = list(getattr(res, "base_shear_strength", []) or [])
    for i, s in enumerate(res.slices):
        d = s.to_dict()
        row = {k: _r(d.get(k), 4) for k in (
            "x_centre", "width", "base_x_left", "base_y_left",
            "base_x_right", "base_y_right", "base_angle_deg", "base_length",
            "height", "weight", "weight_factor", "pore_pressure",
            "surface_pressure")}
        row["index"] = d.get("index", i)
        row["material_id"] = d.get("material_id")
        if i < len(N):
            row["base_normal_force"] = _r(N[i], 4)
        if i < len(S):
            row["base_shear_force"] = _r(S[i], 4)
        if i < len(R):
            row["base_shear_resistance"] = _r(R[i], 4)
        # v0.1.468 (D357) -- a wedge of Sarma's method is not the column its
        # x range draws: its polygon and its area, on the wedges alone
        ring = getattr(s, "polygon", None)
        if ring:
            row["area"] = _r(getattr(s, "area", None), 4)
            row["polygon"] = _pairs(ring)
        rows.append(row)
    return rows


def headline(search_result, factor_report=None) -> dict:
    """``{caption, value, unit}`` of a run's critical surface."""
    from ogr_slip2d.reported import reported_caption

    caption = reported_caption(search_result, factor_report)
    crit = getattr(search_result, "critical", None)
    value = None
    if crit is not None:
        details = crit.details or {}
        if caption == "newmark":
            value = details.get("newmark_displacement")
        elif caption == "ky":
            value = details.get("ky")
        else:
            value = crit.fos
    return {"caption": caption, "value": _r(value),
            "unit": _CAPTION_UNITS[caption]}


def counts(search_result) -> dict:
    """The run's population, with the identities that make it checkable."""
    sr = search_result
    return {
        "attempted": int(getattr(sr, "attempts", 0)),
        "total": int(getattr(sr, "total_count", 0)),
        "valid": int(getattr(sr, "valid_count", 0)),
        "invalid": int(getattr(sr, "invalid_count", 0)),
        "inadmissible": int(getattr(sr, "inadmissible_count", 0)),
        "focus_rejected": int(getattr(sr, "focus_rejected", 0)),
        "user_surfaces": len(getattr(sr, "user_evaluations", []) or []),
    }


def search_summary(method_id: str, search_result, factor_report=None,
                   *, top: int = 0) -> dict:
    """What one method's search found."""
    crit = getattr(search_result, "critical", None)
    out = {
        "method_id": method_id,
        **headline(search_result, factor_report),
        "critical": summary_in_search(search_result, crit),
        "counts": counts(search_result),
        "optimized": getattr(search_result, "optimized", None) is not None,
    }
    # v0.1.530 (D258) -- the critical surface came from another method's
    # search (the cross at the end of the run): said only when it did
    source = getattr(search_result, "crossed_from", None)
    if source is not None and getattr(search_result, "crossed",
                                      None) is crit:
        out["crossed_from"] = source
    # v0.1.559 (D492) -- the lowest surface of the run when it is
    # inadmissible and was passed over for ``critical``: said only then
    low = getattr(search_result, "lower_inadmissible_critical", None)
    if low is not None:
        out["lowest_inadmissible"] = summary_in_search(search_result, low)
    # v0.1.634 (D492) -- and the other way round: the project publishes the
    # lowest whatever its admissibility and the published one is rejected, so
    # the critical one among the admissible goes beside it
    if (getattr(search_result, "includes_inadmissible", False)
            and crit is not None and not getattr(crit, "admissible", True)):
        other = search_result.admissible_critical
        if other is not None:
            out["critical_admissible"] = summary_in_search(search_result, other)
    minima = getattr(search_result, "minima", None) or []
    if minima:
        out["minima"] = [lem_summary(m) for m in minima[:10]]
    notes = list(getattr(search_result, "notes", []) or [])
    if notes:
        out["notes"] = notes
    if top:
        out["top"] = [summary_in_search(search_result, r)
                      for r in search_result.top_n(top)]
    return out


def factor_report_summary(report) -> dict:
    if report is None:
        return {"applied": False}
    return json_safe({"applied": bool(getattr(report, "applied", False)),
                      "standard": getattr(report, "standard", "none"),
                      "summary": report.summary(),
                      "notes": list(getattr(report, "notes", []))})


def warning_codes(warnings) -> list:
    """The code and the values of each warning that carries them, by its
    index in ``warnings`` (v0.1.347, D335).

    The warnings stay the English sentences they always were -- clients and
    tests read them -- and a client that says them in another language reads
    these. Only the coded ones are listed."""
    from ogr_core.messages import json_args
    out = []
    for i, w in enumerate(warnings or ()):
        code = getattr(w, "code", "")
        if code:
            out.append({"index": i, "code": code,
                        "args": json_args(getattr(w, "args", None))})
    return out


def with_warning_codes(summary: dict, key: str = "warnings") -> dict:
    """``summary`` with ``warning_codes`` beside ``summary[key]``, when any
    of them has a code; unchanged otherwise, so a run without coded warnings
    serialises as it did."""
    codes = warning_codes(summary.get(key))
    if codes:
        summary["warning_codes"] = codes
    return summary


def outcome_summary(results: dict, factor_report=None,
                    warnings=()) -> dict:
    """Every method of one run, plus the run-level report and warnings."""
    return with_warning_codes({
        "methods": [search_summary(mid, sr, factor_report)
                    for mid, sr in results.items()],
        "factor_report": factor_report_summary(factor_report),
        "warnings": list(warnings),
    })


# ----------------------------------------------------------------------
# Groundwater and the drawdown sweep (v0.1.200, spec 008 F3a)
# ----------------------------------------------------------------------
def _span(values) -> Optional[list]:
    vals = [v for v in values if v is not None and math.isfinite(v)]
    return [_r(min(vals)), _r(max(vals))] if vals else None


def seepage_field_summary(r) -> Optional[dict]:
    """One seepage field: convergence and the range of each quantity.

    Heads in metres, pore pressure in kPa, velocity in the permeability's
    unit (Darcy flux).
    """
    if r is None:
        return None
    out = {"converged": bool(r.converged), "iterations": r.iterations}
    if r.total_head:
        out["total_head_m"] = _span(r.total_head)
        out["pressure_head_m"] = _span(r.pressure_head)
        out["pore_pressure_kpa"] = _span(r.pore_pressure)
        out["seepage_face_nodes"] = len(r.seepage_nodes or [])
        if r.velocity:
            out["max_velocity"] = _r(max(math.hypot(vx, vy)
                                         for vx, vy in r.velocity), 9)
    notes = {k: v for k, v in (r.notes or {}).items()
             if k in ("error", "warning", "time", "label", "calculate_sf",
                      "fos", "fos_min", "fos_warning",
                      "initial_state_converged", "initial_state_warning",
                      "degenerate_elements", "mesh_warning",
                      "default_props_elements")}
    if notes:
        out["notes"] = json_safe(notes)
    return out


def stage_rows(results) -> list:
    """The transient stages as rows: time, label, convergence, factors."""
    rows = []
    for i, r in enumerate(results or []):
        n = r.notes or {}
        rows.append(json_safe({
            "stage": i, "time": n.get("time"), "label": n.get("label", ""),
            "calculate_sf": bool(n.get("calculate_sf")),
            "converged": bool(r.converged), "iterations": r.iterations,
            "fos": n.get("fos"), "fos_min": n.get("fos_min"),
            "fos_warning": n.get("fos_warning"),
            "error": n.get("error"),
            # v0.1.270 (D268): a stage's own warning (its time steps) and
            # whether the steady field it started from converged
            "warning": n.get("warning"),
            "initial_state_converged": n.get("initial_state_converged"),
            "initial_state_warning": n.get("initial_state_warning")}))
    return rows


def groundwater_summary(project, warnings=()) -> dict:
    """What a groundwater job found, for ``summary.json``."""
    mesh = project.fem_mesh
    stages = list(project.transient_results or [])
    missing = [m.name for m in project.materials if m.hydraulic is None]
    out = {"analysis": "transient" if stages else "steady",
           "mesh": {"elements": mesh.element_count if mesh else 0,
                    "nodes": mesh.node_count if mesh else 0},
           "field": seepage_field_summary(project.seepage_result),
           "warnings": list(warnings)}
    if stages:
        out["stages"] = stage_rows(stages)
        out["field_is"] = "the last stage"
        # v0.1.307 (D295) — the state at t = 0, beside the stages and not
        # in their list (row i is stage i); read it with stage="initial"
        initial = getattr(project, "transient_initial_result", None)
        if initial is not None:
            out["initial_state"] = seepage_field_summary(initial)
    if missing:
        out["default_hydraulic_properties"] = missing
    return out


def _level(lv):
    return "total drawdown" if lv is None else _r(lv)


def drawdown_sweep_summary(sweep, factor_report=None, warnings=()) -> dict:
    """The drawdown level sweep, per method: every level's factor, the
    worst level, and how much the total drawdown alone overstates it."""
    methods = []
    for mid, ms in sweep.by_method.items():
        crit = ms.critical()
        total = ms.at_total_drawdown()
        margin = ms.unsafe_margin()
        methods.append(json_safe({
            "method_id": mid,
            "levels": [_level(lv) for lv in ms.levels],
            "fos": [(_r(f) if f is not None else None) for f in ms.fos],
            "failed": ms.failed,
            "critical": ({"level": _level(crit[0]), "fos": _r(crit[1]),
                          "surface": crit[2]} if crit else None),
            "total_drawdown_fos": _r(total[1]) if total else None,
            "total_overstates_by": (_r(margin, 4) if margin is not None
                                    else None)}))
    worst = sweep.worst()
    return json_safe({
        "methods": methods,
        "worst": ({"method_id": worst[0], "level": _level(worst[1]),
                   "fos": _r(worst[2])} if worst else None),
        "notes": sweep.notes,
        "factor_report": factor_report_summary(factor_report),
        "warnings": list(warnings)})


# ----------------------------------------------------------------------
# Statistics, back analysis and optimisation (v0.1.201, spec 008 F3b)
# ----------------------------------------------------------------------
def statistics_summary(outcome) -> dict:
    """What Compute Statistics found, for ``summary.json``."""
    prob, sens = outcome.probabilistic, outcome.sensitivity
    out = {"deterministic": {mid: _r(getattr(r, "fos", None))
                             for mid, r in outcome.deterministic.items()},
           "factor_report": factor_report_summary(outcome.factor_report),
           "warnings": list(outcome.warnings)}
    if prob is not None:
        out["probabilistic"] = json_safe({
            "ok": prob.ok, "analysis_type": prob.analysis_type,
            "sampling": prob.sampling_method,
            "num_samples": prob.num_samples, "variables": prob.variables,
            "methods": prob.summary(), "notes": prob.notes,
            "note_lines": list(getattr(prob, "note_lines", []) or []),
            # v0.1.255 (D128) — which of those lines say samples answered
            # for another mass or weak-layer case; each is also above.
            "switch_lines": list(getattr(prob, "switch_lines", []) or [])})
    if sens is not None:
        out["sensitivity"] = json_safe({
            "ok": sens.ok, "ranking": sens.ranking() if sens.ok else [],
            "notes": sens.notes,
            "note_lines": list(getattr(sens, "note_lines", []) or []),
            "switch_lines": list(getattr(sens, "switch_lines", []) or [])})
    return out


def back_analysis_summary(result, factor_report=None, warnings=()) -> dict:
    """The support force a back analysis found, for ``summary.json``."""
    c = result.critical
    # v0.1.428 (D396) -- the back analysis keeps the surface as the dict its
    # ``to_dict`` wrote, which ``surface_summary`` (objects only) turned into
    # ``{"type": "dict"}``: the geometry of the governing surface never
    # reached the API. And whose it is, when it is the user's.
    surface = None
    if c is not None:
        surface = (_summary_of(c.surface) if isinstance(c.surface, dict)
                   else surface_summary(c.surface))
        if surface is not None and getattr(c, "user_defined", False):
            surface = {**surface, "user_defined": True}
    return json_safe({**result.summary(),
                      "critical_surface": surface,
                      "notes": result.notes,
                      "factor_report": factor_report_summary(factor_report),
                      "warnings": list(warnings)})


def optimize_summary(result, report, factor_report=None, warnings=()
                     ) -> dict:
    """What an optimisation reached, for ``summary.json``."""
    return json_safe({
        "improved": report.improved, "initial_fos": report.initial_fos,
        "final_fos": report.final_fos, "iterations": report.iterations,
        "accepted": report.accepted, "rejected": report.rejected,
        # v0.1.260 (D259) — which technique ran.
        "technique": getattr(report, "technique", "monte_carlo"),
        "report": report.summary(), "notes": report.notes,
        "result": lem_summary(result),
        "admissible": bool(getattr(result, "admissible", True)),
        "factor_report": factor_report_summary(factor_report),
        "warnings": list(warnings)})
