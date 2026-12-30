# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
Running analyses and reading what they found.

Every search runs as a JOB in a child process (``ogr_api.jobs``), even a
three-second one: one path for every run is what keeps a short run and a
long one from ever giving different answers, and it is what makes Cancel
real. ``analysis_run`` waits up to ``wait_seconds`` and either returns the
result or hands back a ``job_id`` to ask about later.

The job analyses a DETACHED COPY of the model taken when it starts, so an
edit made while it runs cannot leak into it; its result records the
model's fingerprint, and a result whose model has changed since is marked
``stale`` wherever it is shown.

``surface_evaluate`` prices one given surface in-process: it is quick, and
it goes through ``analysis_runner.evaluate_surfaces``, the same factored
copy and configured search a run uses.

Author: Samuel Sáez López
"""
from __future__ import annotations

from typing import Optional

from ..coerce import coerce_value, points
from ..errors import InvalidArgument, JobFailed, NotConfigured, unknown
from ..results import (factor_report_summary, json_safe, lem_summary,
                       summary_in_search)
from ..snapshot import detached_copy, model_hash
from . import operation

_VIEWS = ("summary", "critical", "top", "minima", "warnings")

#: What a finished job of each kind stores, and how: ``fn(ws, job, handle,
#: summary) -> dict`` of fields added to the answer; it must set
#: ``job.result_id``. The modules that start a kind of job register it
#: (v0.1.200: ``groundwater`` and ``drawdown_sweep`` in ``groundwater``).
JOB_FINISHERS: dict = {}

#: How a job of each kind is named in a message.
JOB_WORDS = {"analysis": "analysis"}


def store_job_result(ws, job, handle, summary, kind: str):
    """Keep a job's result under a new ``result_id``, loaded lazily from
    the file its child wrote."""
    res = ws.store_result(handle, kind, summary, model_hash=job.model_hash,
                          loader=job.load_results,
                          on_evict=lambda j=job: ws.jobs.forget(j.id))
    job.result_id = res.id
    return res


def _on_the_window(ws, handle) -> bool:
    host = getattr(ws, "host", None)
    return host is not None and handle.id == host.handle_id


def _finish_analysis(ws, job, handle, summary) -> dict:
    res = store_job_result(ws, job, handle, summary, "analysis")
    if model_hash(handle.project) != job.model_hash:
        return {}
    if _on_the_window(ws, handle):
        # v0.1.203 — attached to a window, and the model is still the one
        # analysed: the result is shown there, as a Compute would be.
        # v0.1.402 (D387) — loaded through the stored result, which keeps
        # it: ``job.load_results()`` here and the stored result's own loader
        # at the first question left two full copies, slices and all, in the
        # window's process. The window holds these objects anyway.
        payload = res.payload()
        ws.host.show_analysis(payload.get("results", {}),
                              payload.get("factor_report"),
                              payload.get("warnings", []))
        return {"shown_in_window": True}
    return _place_results_file(job, handle)


def _place_results_file(job, handle) -> dict:
    """Without a window, the results file beside a saved project is of the
    last analysis too (v0.1.636, D560; the owner's decision): the one of an
    earlier run stayed there. Not that of a model that has changed since."""
    error = job.status().get("results_file_error")
    if error:
        return {"results_file_error": error}
    path = handle.project.results_path
    if path is None or not job.results_file.exists():
        return {}
    from ..results_file import place
    try:
        place(job.results_file, path)
    except OSError as exc:
        return {"results_file_error": f"{type(exc).__name__}: {exc}"}
    job.results_file.unlink(missing_ok=True)
    return {"results_file": str(path)}


JOB_FINISHERS["analysis"] = _finish_analysis


def _check_runnable(project, methods) -> list:
    from ogr_core.project.rules import compute_blockers
    from ogr_slip2d.analysis_runner import check_analysis_settings
    from ogr_slip2d.methods import method_registry

    blockers = [r.message for r in compute_blockers(project)]
    blockers += list(check_analysis_settings(project))
    if blockers:
        raise NotConfigured(
            "The model cannot be analysed as configured: "
            + " ".join(blockers),
            details={"problems": blockers},
            hint="Fix these, or see project_validate.")
    if methods is None:
        return list(project.settings.methods.enabled_methods) or [
            "bishop_simplified"]
    methods = coerce_value(methods, list[str], "methods")
    known = method_registry()
    for mid in methods:
        if mid not in known:
            raise unknown("method", mid, sorted(known))
    if not methods:
        raise InvalidArgument("methods is empty.")
    return methods


def _job_answer(ws, job, *, raise_on_failure: bool) -> dict:
    """What a caller sees of a job, storing its result the first time."""
    st = job.status()
    state = st["state"]
    out = {"job_id": job.id, "state": state,
           "elapsed_s": st.get("elapsed_s")}
    if state == "running":
        out["progress"] = st.get("progress")
        out["hint"] = (f"Still running; call job_get('{job.id}', "
                       f"wait_seconds=30) to wait, or job_cancel to stop.")
        return out
    if state == "done":
        summary = job.summary() or {}
        handle = ws.projects.get(job.project_id)
        if job.result_id is None and handle is not None:
            # Once: what a kind does with its result (a groundwater field
            # is also written back into the model) must not happen again
            # on every job_get.
            job.finished_with = JOB_FINISHERS[job.kind](ws, job, handle,
                                                        summary)
        out["result_id"] = job.result_id
        out["summary"] = summary
        out.update(getattr(job, "finished_with", None) or {})
        if handle is not None:
            # Against the result's own fingerprint: a written-back field
            # updates it, because the model now IS the one it describes.
            res = handle.results.get(job.result_id)
            fingerprint = res.model_hash if res is not None \
                else job.model_hash
            out["stale"] = model_hash(handle.project) != fingerprint
        return out
    out["error"] = st.get("error")
    if st.get("problems"):
        out["problems"] = st["problems"]
    if st.get("log_tail"):
        out["log_tail"] = st["log_tail"]
    if raise_on_failure and state in ("failed", "crashed"):
        what = JOB_WORDS.get(job.kind, job.kind)
        raise JobFailed(f"The {what} {state}: {st.get('error')}",
                        details=json_safe(out))
    return out


@operation("analysis_run", toolset="analysis")
def analysis_run(ws, project_id: Optional[str] = None,
                 methods: Optional[list] = None,
                 wait_seconds: float = 30.0) -> dict:
    """Run the configured search for each method, as a background job."""
    wait = coerce_value(wait_seconds, float, "wait_seconds")
    if wait < 0:
        raise InvalidArgument("wait_seconds cannot be negative.")
    handle = ws.get(project_id)
    with ws.reading(handle.id, "analysis_run") as project:
        method_ids = _check_runnable(project, methods)
        copy = detached_copy(project)
        fingerprint = model_hash(project)
        saved = project.results_path is not None
    params = {"method_ids": method_ids}
    if saved and not _on_the_window(ws, handle):    # the window writes its own
        params["results_file_of"] = fingerprint
    job = ws.jobs.start("analysis", copy, handle.id, fingerprint, params)
    job.wait(wait)
    return _job_answer(ws, job, raise_on_failure=True)


@operation("job_get", toolset="analysis")
def job_get(ws, job_id: str, wait_seconds: float = 0.0) -> dict:
    """A job's state, waiting up to wait_seconds for it to finish."""
    wait = coerce_value(wait_seconds, float, "wait_seconds")
    job = ws.jobs.get(job_id)
    job.wait(max(0.0, wait))
    return _job_answer(ws, job, raise_on_failure=False)


@operation("job_cancel", toolset="analysis")
def job_cancel(ws, job_id: str) -> dict:
    """Stop a running job and every process it started."""
    job = ws.jobs.get(job_id)
    job.cancel()
    return _job_answer(ws, job, raise_on_failure=False)


@operation("job_list", toolset="analysis")
def job_list(ws) -> dict:
    """Every job of this session and its state."""
    if ws._jobs is None:
        return {"jobs": []}
    return {"jobs": [{"job_id": j.id, "project_id": j.project_id,
                      "state": j.status()["state"],
                      "result_id": j.result_id}
                     for j in ws.jobs.jobs.values()]}


# ----------------------------------------------------------------------
@operation("results_get", toolset="analysis")
def results_get(ws, result_id: str, method_id: Optional[str] = None,
                view: str = "summary", n: int = 10) -> dict:
    """Read a stored result: summary, critical (with slices), top, minima,
    warnings."""
    if view not in _VIEWS:
        raise unknown("view", view, _VIEWS)
    n = coerce_value(n, int, "n")
    if not 1 <= n <= 100:
        raise InvalidArgument("n must be between 1 and 100.")
    handle, res = ws.find_result(result_id)
    if res.kind not in ("analysis", "surface", "optimized") and view not in (
            "summary", "warnings"):
        # v0.1.200 — a groundwater field or a drawdown sweep has no
        # critical surface per method to show; this used to answer with
        # "unknown method" and an empty list.
        from ..errors import Conflict
        raise Conflict(f"{result_id} is a {res.kind} result; its views "
                       f"here are 'summary' and 'warnings'.",
                       hint=("Read the field with groundwater_results."
                             if res.kind == "groundwater" else None))
    out = {"result_id": res.id, "kind": res.kind,
           "project_id": handle.id,
           "stale": model_hash(handle.project) != res.model_hash}
    if view == "summary":
        out["summary"] = res.summary
        return out
    if view == "warnings":
        out["warnings"] = res.summary.get("warnings", [])
        # v0.1.347 (D335) -- the codes go where the warnings go
        if res.summary.get("warning_codes"):
            out["warning_codes"] = res.summary["warning_codes"]
        return out
    payload = res.payload().get("results", {})
    mids = [method_id] if method_id else list(payload)
    for mid in mids:
        if mid not in payload:
            raise unknown("method in this result", mid, list(payload))
    per = {}
    for mid in mids:
        r = payload[mid]
        is_search = hasattr(r, "evaluations")
        crit = r.critical if is_search else r
        # v0.1.442 (D400) -- the surfaces of a search say whose they are,
        # as in the summary of the run; one evaluated surface is nobody's.
        if view == "critical":
            per[mid] = summary_in_search(r, crit, with_slices=True) \
                if is_search else lem_summary(crit, with_slices=True)
        elif view == "top":
            per[mid] = [summary_in_search(r, x) for x in r.top_n(n)] \
                if is_search else [lem_summary(r)]
        elif view == "minima":
            per[mid] = [lem_summary(x) for x in
                        (getattr(r, "minima", None) or [])[:n]]
    out[view] = per
    return out


def surface_from_spec(spec):
    """A ``SlipCircle`` or ``SlipSurface`` from a small JSON spec."""
    from ogr_core.geometry import Polyline, Vertex
    from ogr_slip2d.surface import SlipCircle, SlipSurface

    if not isinstance(spec, dict):
        raise InvalidArgument("surface must be an object with a 'type'.")
    kind = spec.get("type")
    if kind == "circle":
        def g(*names):
            for nm in names:
                if nm in spec:
                    return coerce_value(spec[nm], float, nm)
            raise InvalidArgument(f"A circle needs {names[0]}.")
        r = g("radius", "r")
        if r <= 0:
            raise InvalidArgument("radius must be positive.")
        return SlipCircle(centre_x=g("centre_x", "center_x", "xc"),
                          centre_y=g("centre_y", "center_y", "yc"),
                          radius=r)
    if kind == "three_points":
        pts = points(spec.get("points"), "points", minimum=3)
        if len(pts) != 3:
            raise InvalidArgument("three_points needs exactly 3 points.")
        try:
            return SlipCircle.from_three_points(*(Vertex(x, y)
                                                  for x, y in pts))
        except (ValueError, ZeroDivisionError) as exc:
            raise InvalidArgument(f"No circle through those points: "
                                  f"{exc}") from None
    if kind == "polyline":
        pts = points(spec.get("points"), "points", minimum=2)
        # v0.1.427 (D357) — the rule of every door that takes a hand-made
        # polyline. Until this version a polyline that stepped back in x was
        # accepted here and priced SORTED, as another surface, without a
        # word (``SlipSurface`` sorts its vertices by x): [[19, 25],
        # [31, 14.5], [25, 18], [37, 15]] gave 1.178925 on the demo slope,
        # the factor of the sorted one. A polyline given from right to left
        # is the same surface and is still accepted.
        from ogr_core.geometry.user_polyline import (checked_points,
                                                     checked_vertex_data)
        from ogr_slip2d.surface import attach_vertex_data
        try:
            pts = checked_points(pts)
            # v0.1.465 (D357) -- Sarma's data per vertex, by the one rule
            data = checked_vertex_data(pts, spec.get("sarma"))
        except ValueError as exc:
            raise InvalidArgument(str(exc)) from None
        out = SlipSurface(polyline=Polyline(
            vertices=[Vertex(x, y) for x, y in pts], closed=False))
        attach_vertex_data(out, data)
        return out
    raise unknown("surface type", kind, ["circle", "three_points",
                                         "polyline"])


@operation("surface_evaluate", toolset="analysis")
def surface_evaluate(ws, surface: dict, project_id: Optional[str] = None,
                     methods: Optional[list] = None) -> dict:
    """The factor of safety of ONE given slip surface, per method."""
    from ogr_slip2d.analysis_runner import (AnalysisNotConfigured,
                                            evaluate_surfaces)

    surf = surface_from_spec(surface)
    handle = ws.get(project_id)
    with ws.reading(handle.id, "surface_evaluate") as project:
        method_ids = _check_runnable(project, methods)
        copy = detached_copy(project)
        fingerprint = model_hash(project)
    snapped = _snap_polyline_ends(copy, surf)
    try:
        outcome = evaluate_surfaces(copy, surf, method_ids)
    except AnalysisNotConfigured as exc:  # pragma: no cover - checked above
        raise NotConfigured(str(exc),
                            details={"problems": exc.problems}) from None
    per = {mid: lem_summary(r) for mid, r in outcome.results.items()}
    from ..results import with_warning_codes
    summary = with_warning_codes(
        {"methods": per,
         "factor_report": factor_report_summary(outcome.factor_report),
         "warnings": list(outcome.warnings)})
    res = ws.store_result(handle, "surface", summary,
                          model_hash=fingerprint,
                          payload={"results": outcome.results,
                                   "factor_report": outcome.factor_report})
    notes = list(snapped)
    none = [mid for mid, r in outcome.results.items() if r is None]
    if none:
        # v0.1.258 (D244) — the reason of each refusal, which the analysis
        # now gives per method, instead of one sentence for all of them.
        why = [w for w in outcome.warnings
               if any(w.startswith(f"{mid}: ") for mid in none)]
        notes.extend(why or [f"{', '.join(none)}: the surface does not cut "
                             f"the model, so there is nothing to price."])
    if notes:
        summary["notes"] = notes
    return {"result_id": res.id, **summary}


def _snap_polyline_ends(project, surf) -> list:
    """Put a polyline's two ends on the External Boundary, and say so.

    v0.1.258 (D244); see :func:`ogr_slip2d.surface.snap_polyline_ends`, where
    the rule lives since v0.1.427 (D357) so that the run, which analyses the
    user's stored polylines, applies the same one. This door keeps its own
    words: one note per end moved farther than the slicer's own tolerance,
    and ``InvalidArgument`` when the move would make x stop increasing.
    """
    from ogr_slip2d.surface import snap_polyline_ends

    try:
        moves = snap_polyline_ends(project, surf)
    except ValueError as exc:
        raise InvalidArgument(str(exc)) from None
    notes = []
    for m in moves:
        if not m.worth_saying:
            continue
        name = "first" if m.index == 0 else "last"
        notes.append(
            f"The {name} vertex ({m.old[0]:g}, {m.old[1]:g}) is not on the "
            f"External Boundary; it was moved to the nearest point of it, "
            f"({m.new[0]:g}, {m.new[1]:g}), {m.distance:g} away, as the "
            f"reference does with a slip surface entered by hand.")
    return notes
