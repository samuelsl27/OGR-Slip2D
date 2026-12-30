# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
Files in and out: DXF geometry, the PDF report, properties from another
project.

A DXF import goes in two steps, as in the interface: ``dxf_inspect`` reads
the file and says which layers it found and what each looks like (touching
nothing), and ``dxf_import`` applies it with the caller's mapping of layers
to boundary types — as ONE undo step, which the interface's import is not.
After applying, references the import left dangling (a material pointing at
a water table the import replaced) are cleared and reported, and a model
left with two External boundaries is refused rather than kept.

Author: Samuel Sáez López
"""
from __future__ import annotations

from typing import Optional

from ..coerce import coerce_enum, coerce_value
from ..errors import Conflict, InvalidArgument, unknown
from ..results import json_safe
from . import operation


def _preview(path, unit, layer_kinds, weld_pct, simplify, simplify_pct,
             replace_model):
    from ogr_core.dxf.importer import ImportOptions, preview
    from ogr_core.dxf.reader import DxfEntityKind

    kinds = {}
    for layer, kind in (layer_kinds or {}).items():
        kinds[str(layer)] = coerce_enum(kind, DxfEntityKind,
                                        f"layer_kinds[{layer!r}]")
    opts = ImportOptions(
        unit=str(unit), weld_pct=coerce_value(weld_pct, float, "weld_pct"),
        simplify=coerce_value(simplify, bool, "simplify"),
        simplify_pct=coerce_value(simplify_pct, float, "simplify_pct"),
        replace_model=coerce_value(replace_model, bool, "replace_model"),
        layer_kinds=kinds)
    return opts, preview(str(path), opts)


def _preview_info(pv) -> dict:
    cat = pv.catalogue
    rep = pv.report
    out = {"ok": pv.ok, "summary": pv.summary(), "error": pv.error,
           "boundaries": dict(pv.boundaries), "regions": pv.regions,
           "areas_match": bool(pv.area_matches)}
    # v0.1.334 (D314) -- the stable code of the error and its values, only
    # when there are any; each problem carries its own ("code", "args").
    if getattr(pv, "error_code", ""):
        out["error_code"] = pv.error_code
        out["error_args"] = dict(getattr(pv, "error_args", None) or {})
    if cat is not None:
        out["suggested_unit"] = cat.suggested_unit()
        out["layers"] = [{"name": lay.name,
                          "entities": lay.entity_count,
                          "vertices": lay.vertex_count,
                          "proposed_kind": lay.proposed_kind.value,
                          "kind": lay.kind.value}
                         for lay in cat.layers]
    if rep is not None:
        out["problems"] = list(getattr(rep, "problems", []) or [])
        out["notes"] = list(getattr(rep, "notes", []) or [])
    return json_safe(out)


@operation("dxf_inspect", toolset="files")
def dxf_inspect(ws, path: str, unit: str = "m",
                layer_kinds: Optional[dict] = None) -> dict:
    """Read a DXF without importing: its layers, the geometry type proposed
    for each, the unit it suggests and the problems found."""
    p = ws.resolve_path(path, suffix=".dxf")
    _opts, pv = _preview(p, unit, layer_kinds, 0.05, True, 0.02, True)
    return {"path": str(p), **_preview_info(pv)}


@operation("dxf_import", toolset="files", mutates=True)
def dxf_import(ws, path: str, project_id: Optional[str] = None,
               unit: str = "m", layer_kinds: Optional[dict] = None,
               weld_pct: float = 0.05, simplify: bool = True,
               simplify_pct: float = 0.02,
               replace_model: bool = True) -> dict:
    """Import DXF geometry into the model (layers mapped to boundary types
    with layer_kinds, e.g. {'TERRENO': 'external'})."""
    from ogr_core.dxf.importer import apply_to_project
    from ogr_core.geometry import BoundaryType

    p = ws.resolve_path(path, suffix=".dxf")
    opts, pv = _preview(p, unit, layer_kinds, weld_pct, simplify,
                        simplify_pct, replace_model)
    if not pv.ok:
        raise InvalidArgument(f"The DXF cannot be imported: {pv.error}",
                              hint="dxf_inspect shows its layers; map them "
                                   "with layer_kinds.")

    def edit(project):
        # v0.1.508 (D444) -- the core's rule (OGR Core 0.2.14), which the
        # window asks too, BEFORE writing: until now this door wrote the
        # import and counted the External boundaries afterwards (the atomic
        # step put it back), and let a second water table, tension crack or
        # drawdown line through
        from ogr_core.project.rules import (IMPORT_TWO, import_hint,
                                            import_refusal)
        why = import_refusal(project, pv, opts)
        if why is not None:
            btype = next((k for k, v in IMPORT_TWO.items()
                          if v == why.message), BoundaryType.EXTERNAL)
            raise Conflict(why.message, hint=import_hint(btype))
        created = apply_to_project(project, pv, opts)
        notes = []
        alive = {b.id for b in project.boundaries}
        for m in project.materials:
            if m.water_surface_id and m.water_surface_id not in alive:
                from ogr_core.project.rules import assign_water_surface
                assign_water_surface(project, m.water_surface_id, [],
                                     [m.id])
                notes.append(f"{m.name!r} pointed at a water surface the "
                             f"import replaced; assign the new one.")
            if m.anisotropic_surface_id and \
                    m.anisotropic_surface_id not in alive:
                m.anisotropic_surface_id = None
                notes.append(f"{m.name!r} lost its anisotropic surface.")
        # Duplicate vertices the drawing itself had. (Until v0.1.197 every
        # imported closed polyline also repeated its first point — the DXF
        # package's ring format leaking into the model; the importer now
        # drops it, so what is counted here is the drawing's own.)
        from ogr_core.geometry.cleanup import inspect_boundaries
        dups = sum(r["duplicate_vertices"] for r in
                   inspect_boundaries(project.boundaries)["boundaries"])
        if dups:
            notes.append(f"{dups} duplicate vertex/vertices in the "
                         f"imported geometry; geometry_cleanup(apply=true) "
                         f"removes them.")
        project.invalidate_regions_cache()
        # v0.1.622 (D526) -- said, not refused: a drawing is imported whole
        # and put right here, as its loose ends are
        from ..self_contact import contact_notes
        notes.extend(contact_notes(project))
        project._notify("geometry_changed")
        return {"created": created, "regions": len(project.resolve_regions()),
                "notes": notes, "preview": _preview_info(pv)}

    return ws.mutate(project_id, "Import DXF", edit)


def _search_results(ws, result_id, project_id):
    handle, res = ws.find_result(result_id)
    if project_id is not None and project_id != handle.id:
        raise InvalidArgument(f"{result_id} belongs to {handle.id}.")
    if res.kind != "analysis":
        what = ("a single evaluated surface" if res.kind == "surface"
                else f"a {res.kind} result")
        raise Conflict(f"{result_id} is {what}, not an analysis.",
                       hint="Use the result_id of analysis_run.")
    from ..snapshot import model_hash
    stale = model_hash(handle.project) != res.model_hash
    return handle, res.payload().get("results", {}), stale


@operation("dxf_export", toolset="files")
def dxf_export(ws, path: str, project_id: Optional[str] = None,
               result_id: Optional[str] = None, overwrite: bool = False,
               unit: str = "m", boundaries: bool = True,
               supports: bool = True, loads: bool = True,
               slip_surface: bool = True,
               annotations: bool = True,
               annotation_layer: bool = True) -> dict:
    """Export the model (and a result's critical surfaces) to DXF.

    ``annotations`` writes the title and the factor-of-safety labels;
    ``annotation_layer`` (v0.1.337) the annotation layer, on OGR_X_DRAWING,
    its dimensions as CAD dimensions in the drawing's unit."""
    from ogr_core.dxf.exporter import ExportOptions, export_dxf

    results, stale = None, False
    if result_id is not None:
        handle, results, stale = _search_results(ws, result_id, project_id)
        project_id = handle.id
    target = ws.resolve_path(path, for_write=True, overwrite=overwrite,
                             suffix=".dxf")
    opts = ExportOptions(unit=str(unit), boundaries=bool(boundaries),
                         supports=bool(supports), loads=bool(loads),
                         slip_surface=bool(slip_surface) and bool(results),
                         annotations=bool(annotations),
                         annotation_layer=bool(annotation_layer))
    with ws.reading(project_id, "dxf_export") as project:
        from ogr_slip2d.interpretation import critical_drawings
        rep = export_dxf(project, str(target), opts,
                         surfaces=critical_drawings(results or {}))
    if not rep.ok:
        raise InvalidArgument(f"DXF export failed: {rep.error}")
    out = {"path": str(target), "summary": rep.summary()}
    if stale:
        out["notes"] = ["The result is stale: the model changed after it "
                        "was computed."]
    return json_safe(out)


@operation("report_generate", toolset="files")
def report_generate(ws, path: str, result_id: str,
                    overwrite: bool = False,
                    author: Optional[str] = None,
                    company: Optional[str] = None,
                    title: Optional[str] = None,
                    figures: bool = True,
                    framing: str = "model",
                    annotations: bool = True,
                    user_surfaces: bool = True,
                    ranks: Optional[list] = None) -> dict:
    """A PDF report of an analysis result.

    v0.1.339 (D336) -- with ``figures``, one figure per method: its critical
    surface, the annotation layer (``annotations``) and the contours of the
    grid of centres, framed on the ``"model"`` or on the ``"search_area"``.

    v0.1.635 (D533) -- the slices of the surfaces the user drew
    (``user_surfaces``) and of the ones at ``ranks`` of each method's order,
    besides the slices of each critical surface, which are always there.
    """
    from ogr_core.report.report_generator import generate_report

    from .. import report_surfaces as RS
    from ..report_figures import FRAMINGS, method_figures
    if framing not in FRAMINGS:
        raise unknown("framing", framing, list(FRAMINGS))

    ranks = [] if ranks is None else coerce_value(ranks, list[int], "ranks")
    user_surfaces = coerce_value(user_surfaces, bool, "user_surfaces")
    if any(not 1 <= k <= 1000 for k in ranks):
        raise InvalidArgument("ranks must be between 1 and 1000.")
    handle, results, stale = _search_results(ws, result_id, None)
    # v0.1.242 (D226a) — the run's own factor report, stored with it: the
    # report says what was factored and calls the number what it is.
    factor_report = ws.find_result(result_id)[1].payload().get(
        "factor_report")
    target = ws.resolve_path(path, for_write=True, overwrite=overwrite,
                             suffix=".pdf")
    with ws.reading(handle.id, "report_generate") as project:
        shown = (method_figures(
            project, results, framing=framing,
            annotations=bool(annotations),
            factored=bool(getattr(factor_report, "applied", False)))
            if figures else None)
        chosen = RS.captioned(
            project, results,
            (RS.user_surfaces(results) if user_surfaces else [])
            + RS.ranked_surfaces(results, ranks),
            factor_report=factor_report)
        missing = RS.without_slices(project, results)
        try:
            written = generate_report(project, results, str(target),
                                      author=author, company=company,
                                      title=title,
                                      factor_report=factor_report,
                                      figures=shown,
                                      surfaces=chosen or None)
        except RuntimeError as exc:  # reportlab missing
            raise Conflict(str(exc)) from None
    out = {"path": str(written),
           "slice_tables": [caption for caption, _ev in chosen]}
    notes = []
    if user_surfaces and not stale:
        # drawn, and with no slices to print: said, or the list would pass
        # for all of them
        notes += ["%d of the surfaces the user drew could not be divided "
                  "into slices with %s and have no table: results_get "
                  "view='warnings' says why." % (n, mid)
                  for mid, n in missing]
    if stale:
        notes.append("The result is stale: the model changed after it "
                     "was computed; the report shows the old numbers.")
    # a place no method has a surface for would be left out in silence
    beyond = [k for k in dict.fromkeys(ranks)
              if not any(len(sr.top_n(k)) >= k for sr in results.values())]
    if beyond:
        notes.append("No method has a surface at rank %s."
                     % ", ".join(str(k) for k in beyond))
    if notes:
        out["notes"] = notes
    return out


@operation("properties_import", toolset="files", mutates=True)
def properties_import(ws, path: str, project_id: Optional[str] = None,
                      what: str = "both",
                      names: Optional[list] = None) -> dict:
    """Copy materials and/or support types from another .ogr file."""
    from ogr_core.project.properties_import import import_properties

    from .project import load_ogr

    kinds = ("materials", "support_types", "both")
    if what not in kinds:
        raise unknown("what", what, kinds)
    p = ws.resolve_path(path, suffix=".ogr")
    # v0.1.438 (D422) -- the reader of project_open, so the two say the same
    source = load_ogr(p)

    def edit(project):
        return import_properties(
            project, source, materials=what in ("materials", "both"),
            support_types=what in ("support_types", "both"),
            names=coerce_value(names, list[str], "names")
            if names is not None else None)

    return ws.mutate(project_id, "Import properties", edit)
