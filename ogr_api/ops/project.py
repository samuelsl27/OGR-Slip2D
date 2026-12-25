# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
Opening, saving, describing and checking a model.

``project_summary`` is the operation a caller should reach for first and
most often: it says what the model contains, which material each region
resolves to — including the ones that get the FIRST material by default,
which is invisible otherwise — and whether the model can be analysed.

Author: Samuel Sáez López (UPCT)
"""
from __future__ import annotations

from typing import Optional

from ..errors import InvalidArgument
from ..results import json_safe
from ..snapshot import document_hash, model_hash
from . import operation


def _r(x, nd=4):
    return None if x is None else round(float(x), nd)


def _point_in(x, y, vertices) -> bool:
    from ogr_core.project.project import _point_in_polygon_verts
    return _point_in_polygon_verts(x, y, vertices)


# ----------------------------------------------------------------------
def boundary_info(b, *, with_vertices: bool) -> dict:
    out = {"id": b.id, "type": b.btype.name.lower(),
           "name": b.name or b.btype.display_name,
           "closed": bool(b.polyline.closed),
           "n_vertices": len(b.polyline.vertices)}
    if b.material_id:
        out["material_id"] = b.material_id
    if b.btype.name == "BLOCK_SEARCH_OBJECT":
        # v0.1.232 (D109) — the kind the search reads, and whether it is
        # stored or inferred from the vertices (an object saved before).
        from ogr_core.geometry import block_spec_of
        spec = block_spec_of(b)
        if spec is not None:
            out["block_object"] = {**spec.to_dict(),
                                   "stored": b.block_object is not None}
    if with_vertices:
        out["vertices"] = [[_r(v.x), _r(v.y)] for v in b.polyline.vertices]
    return out


def material_info(m) -> dict:
    strength = m.strength.to_dict()
    out = {"id": m.id, "name": m.name,
           "strength": {"model": strength.pop("model_id"),
                        "params": json_safe(strength.pop("params")),
                        **json_safe(strength)},
           "unit_weight": m.unit_weight,
           "pore_pressure": m.pore_pressure.value,
           "color": m.color}
    if m.use_sat_unit_weight:
        out["sat_unit_weight"] = m.sat_unit_weight
    if m.water_surface_id:
        out["water_surface_id"] = m.water_surface_id
    if m.pore_pressure.value == "ru":
        out["ru"] = m.ru
    if m.pore_pressure.value == "constant":
        out["constant_u"] = m.constant_u
    for key in ("hu", "phi_b", "air_entry_value", "b_bar",
                "anisotropic_surface_id"):
        v = getattr(m, key)
        if v not in (None, 0.0):
            out[key] = v
    if m.undrained_behaviour:
        out["undrained_behaviour"] = True
    return out


def regions_info(project) -> list[dict]:
    """Every region with the material it RESOLVES to, and how."""
    out = []
    default = project.materials[0] if project.materials else None
    for r in project.resolve_regions():
        mid = getattr(r, "material_id", None)
        mat = project.material_by_id(mid) if mid else default
        cx, cy = r.centroid()
        # v0.1.197 — a click in a lens is in the lens only, not also in
        # the region around it (``contains`` honours the holes).
        clicked = any(r.contains(a["x"], a["y"])
                      for a in project.region_assignments)
        ix, iy = getattr(r, "inside_point", None) or (cx, cy)
        row = {
            "index": r.region_index,
            "material_id": mat.id if mat else None,
            "material": mat.name if mat else None,
            "how": ("assigned" if clicked else
                    "inherited" if mid and default and mid != default.id
                    else "default_first_material"),
            "centroid": [_r(cx), _r(cy)],
            # A point surely IN the region: the centroid of a region with
            # a lens can sit in the lens, and of a non-convex one outside.
            "inside_point": [_r(ix), _r(iy)],
            "area": _r(r.area, 3),
        }
        if getattr(r, "holes", None):
            row["holes"] = len(r.holes)
        out.append(row)
    return out


def settings_highlights(settings) -> dict:
    s = settings
    return {
        "methods": list(s.methods.enabled_methods),
        "num_slices": s.methods.num_slices,
        "tolerance": s.methods.tolerance,
        "surface_type": s.search.surface_type,
        "search_method": s.search.search_method,
        "grid": ("auto" if s.search.grid_x_min is None
                 and s.search.grid_y_min is None else
                 {"x": [s.search.grid_x_min, s.search.grid_x_max],
                  "y": [s.search.grid_y_min, s.search.grid_y_max],
                  "nx": s.search.grid_nx, "ny": s.search.grid_ny}),
        "failure_direction": s.units.failure_direction.value,
        "groundwater_method": s.groundwater.method,
        "groundwater_advanced": s.groundwater.advanced_option(),
        "design_standard": (s.design_standard.standard
                            if s.design_standard.enabled else "off"),
        "seismic_analysis": s.seismic.objective(),
        "units": s.units.system_id,
    }


def status_of(project) -> dict:
    """Refusals and warnings, from the same checks a run makes."""
    from ogr_core.project.rules import compute_blockers
    from ogr_core.geometry import BoundaryType
    from ogr_core.geometry.cleanup import has_self_intersections

    from ..settings_schema import settings_diagnostics

    blockers = [r.message for r in compute_blockers(project)]
    diag = settings_diagnostics(project)
    notes = []
    if project.boundaries and project.external_boundary() is None:
        notes.append("There is no External boundary, so there are no "
                     "regions and no surface can be analysed.")
    for b in project.boundaries:
        if len(b.polyline.vertices) >= 4 and has_self_intersections(
                b.polyline):
            notes.append(f"Boundary {b.id} ({b.btype.name.lower()}) "
                         f"crosses itself.")
    water = [b for b in project.boundaries
             if b.btype in (BoundaryType.WATER_TABLE,
                            BoundaryType.PIEZOMETRIC)]
    from ogr_core.hydraulic.water_surfaces import materials_using_surface
    for w in water:
        if not materials_using_surface(project, w):
            notes.append(
                f"{w.btype.display_name} {w.id} is assigned to no material, "
                f"so it produces no pore pressure. Assign it with "
                f"material_set(water_surface_id=...) or boundary_add("
                f"assign_to=...).")
    used = {r.get("material_id") for r in regions_info(project)}
    for m in project.materials:
        if m.id not in used and not any(
                b.material_id == m.id for b in project.boundaries):
            notes.append(f"Material {m.name!r} is used by no region.")
    # v0.1.306 (D294) — the groundwater refuses a transient with no stages;
    # a note and not a blocker, because the stability analysis is not
    # affected: this is where an agent looks before groundwater_run
    from ogr_core.project.rules import transient_without_stages
    why = transient_without_stages(project)
    if why:
        notes.append(why)
    # v0.1.313 (D313) — a support with no length, from a file or a script:
    # no door places one any more, and the analysis gives it no force
    from ogr_core.project.rules import degenerate_supports
    notes.extend(degenerate_supports(project))
    # v0.1.298 (D298) — a region whose material no longer exists: a
    # warning, not a blocker (the owner's decision: say what is wrong and
    # what to change, and let the user compute anyway).
    from ogr_core.project.rules import orphan_assignment_messages
    # v0.1.507 (D443) -- a material linked to a boundary of a type its
    # reader does not read, which an old file can bring (a conversion before
    # this version left the link): a warning, it computes, with nothing read
    from ogr_core.project.rules import stale_surface_links
    # v0.1.509 (D445) -- ids two boundaries, or two user surfaces, share:
    # whatever refers to them may read either (``duplicate_id_notes``)
    from ogr_core.project.rules import duplicate_id_notes
    # v0.1.511 (D449) -- rule C: two material boundaries the region
    # builder's weld joins, the layer between them lost (``contacts_welded``)
    # v0.1.611 (D520) -- and the ends of a material boundary it extends to
    # the External, through whatever is on the way (``contacts_extended``)
    from ogr_core.project.rules import contacts_extended, contacts_welded
    from ..results import with_warning_codes
    return with_warning_codes(
        {"can_run": not blockers and not diag["problems"],
         "blockers": blockers + diag["problems"],
         "warnings": (orphan_assignment_messages(project)
                      + stale_surface_links(project)
                      + duplicate_id_notes(project)
                      + contacts_welded(project)
                      + contacts_extended(project) + diag["warnings"]),
         "model_notes": notes})


def summary_of(handle, detail: str = "normal") -> dict:
    p = handle.project
    full = detail == "full"
    undo, redo = handle.stack.history()
    bbox = p.bounding_box() if p.boundaries else None
    out = {
        "project_id": handle.id,
        "name": p.name,
        "path": str(handle.path) if handle.path else None,
        "unsaved_changes": handle.saved_hash != document_hash(p),
        "bounding_box": [_r(v) for v in bbox] if bbox else None,
        "boundaries": [boundary_info(
            b, with_vertices=full or len(b.polyline.vertices) <= 40)
            for b in p.boundaries],
        "materials": [material_info(m) for m in p.materials],
        "regions": regions_info(p),
        "loads": {"distributed": len(p.distributed_loads),
                  "line": len(p.line_loads),
                  "seismic": {"enabled": bool(p.seismic.enabled),
                              "kh": p.seismic.kh, "kv": p.seismic.kv}},
        "supports": len(p.supports),
        "settings": settings_highlights(p.settings),
        "status": status_of(p),
        "history": {"undo": undo[-5:], "redo": redo[-5:]},
        "results": [{"result_id": r.id, "kind": r.kind,
                     "stale": r.model_hash != model_hash(p)}
                    for r in handle.results.values()],
    }
    return out


# ----------------------------------------------------------------------
@operation("project_new", toolset="core")
def project_new(ws, name: Optional[str] = None,
                template: str = "empty") -> dict:
    """Create a model (empty, or the demo slope) and return its
    project_id."""
    from ogr_core.project import Project

    if template not in ("empty", "demo"):
        raise InvalidArgument("template is 'empty' or 'demo'.")
    if name is not None and (not isinstance(name, str) or not name.strip()):
        raise InvalidArgument("name must be a non-empty string.")
    if template == "demo":
        # The one demo the interface and the command line load too
        # (ogr_core.project.demo, v0.1.196).
        from ogr_core.project.demo import build_demo_project
        project = build_demo_project(name.strip() if name else
                                     "Demo slope")
    else:
        project = Project(name=(name or "Untitled").strip())
    if ws.host is not None:
        # v0.1.203 — attached to a window: the new model opens THERE.
        ws.host.replace_project(project)
        handle = ws.get(ws.host.handle_id)
        return {"project_id": handle.id, "name": handle.project.name,
                "template": template, "in_window": True}
    handle = ws.add(project)
    return {"project_id": handle.id, "name": handle.project.name,
            "template": template}


def load_ogr(p):
    """The project of the ``.ogr`` at ``p`` (a resolved path), or the
    refusal the agent reads (v0.1.438, D422).

    The one reader of ``project_open`` and ``properties_import``, which
    said the same thing two ways (the second without the exception's type).
    A folder named ``x.ogr`` and a file the system will not hand over are
    said as such; they were a ``PermissionError`` received loose. What
    ``Project.load`` refuses -- the shape of the file, its JSON, its
    encoding, a value its readers do not know -- carries its type and its
    text. So does an ``AttributeError`` or an ``IndexError``: the shape is
    checked down to the items of each section, not inside them, and a null
    where an item holds an object (``random_variables/0/distribution``) or
    a vertex of one coordinate in a footprint still ends in one (the census
    of D414, run on this version: 9 of 5210 copies); and an
    ``ArithmeticError`` (a ``1e999`` where an integer goes: ``int(inf)``) or
    a ``RecursionError`` (a JSON nested too deep to decode). The owner's
    decisions in the review of 0.1.438: the agent receives nothing of these
    loose, and a fault of a reader, said the same way, loses its trace. The
    list stays explicit: what is not on it is not a file's fault."""
    from ogr_core.project import Project

    if not p.is_file():
        raise InvalidArgument(f"{p} is not a file.")
    try:
        return Project.load(p)
    except OSError as exc:
        raise InvalidArgument(f"{p} cannot be read: "
                              f"{type(exc).__name__}: {exc}") from None
    except (ValueError, KeyError, TypeError, AttributeError, IndexError,
            ArithmeticError, RecursionError) as exc:
        raise InvalidArgument(f"{p} is not a readable .ogr file: "
                              f"{type(exc).__name__}: {exc}") from None


@operation("project_open", toolset="core")
def project_open(ws, path: str) -> dict:
    """Open a .ogr file and return its project_id and a summary."""
    p = ws.resolve_path(path, suffix=".ogr")
    project = load_ogr(p)
    if ws.host is not None:
        # v0.1.203 — attached to a window: the file opens THERE.
        ws.host.replace_project(project)
        handle = ws.get(ws.host.handle_id)
    else:
        handle = ws.add(project, path=p)
    notes = list(getattr(project.settings.search, "_migration_notes", [])
                 or [])
    out = {"project_id": handle.id, "summary": summary_of(handle)}
    if notes:
        out["migration_notes"] = notes
    # v0.1.509 (D445) -- what the reading noted (``Project.read_notes``, OGR
    # Core 0.2.14): ids the file repeats, and the polyline ids it renewed;
    # with their codes, as the window says them
    read = list(getattr(project, "read_notes", []) or [])
    if read:
        from ..results import with_warning_codes
        out.update(with_warning_codes({"read_notes": read}, key="read_notes"))
    return out


@operation("project_save", toolset="core")
def project_save(ws, project_id: Optional[str] = None,
                 path: Optional[str] = None,
                 overwrite: bool = False) -> dict:
    """Save the model as .ogr (to its own file, or to path)."""
    handle = ws.get(project_id)
    with ws.reading(handle.id, "project_save") as project:
        if path is None:
            if handle.path is None:
                raise InvalidArgument(
                    "This model has never been saved; give a path.")
            target = handle.path
        else:
            target = ws.resolve_path(path, for_write=True,
                                     overwrite=overwrite, suffix=".ogr",
                                     own_file=handle.path)
        project.save(target)
        handle.path = target
        handle.saved_hash = document_hash(project)
    if ws.host is not None and handle.id == ws.host.handle_id:
        ws.host.after_save()
    return {"project_id": handle.id, "path": str(target)}


@operation("project_close", toolset="core")
def project_close(ws, project_id: Optional[str] = None,
                  discard_changes: bool = False) -> dict:
    """Close a model, refusing to lose unsaved changes unless told to."""
    from ..errors import Conflict

    handle = ws.get(project_id)
    if ws.host is not None and handle.id == ws.host.handle_id:
        raise Conflict("This is the window's model; an agent does not "
                       "close it.",
                       hint="project_new or project_open replace it in "
                            "the window.")
    dirty = handle.unsaved()
    if dirty and not discard_changes:
        raise Conflict(f"Model {handle.id} has unsaved changes.",
                       hint="Save it with project_save, or pass "
                            "discard_changes=true.")
    ws.close(handle.id)
    return {"closed": handle.id, "discarded_changes": bool(dirty)}


@operation("project_list", toolset="core")
def project_list(ws) -> dict:
    """Every open model."""
    return {"projects": [
        {"project_id": h.id, "name": h.project.name,
         "path": str(h.path) if h.path else None,
         "unsaved_changes": h.unsaved(),
         "in_window": bool(ws.host is not None
                           and h.id == ws.host.handle_id)}
        for h in ws.projects.values()]}


@operation("project_summary", toolset="core")
def project_summary(ws, project_id: Optional[str] = None,
                    detail: str = "normal") -> dict:
    """What the model contains, what each region resolves to, and whether
    it can run."""
    if detail not in ("normal", "full"):
        raise InvalidArgument("detail must be 'normal' or 'full'.")
    handle = ws.get(project_id)
    with ws.reading(handle.id, "project_summary"):
        return summary_of(handle, detail)


@operation("project_validate", toolset="core")
def project_validate(ws, project_id: Optional[str] = None) -> dict:
    """The checks a run would make, without running."""
    handle = ws.get(project_id)
    with ws.reading(handle.id, "project_validate") as project:
        return {"project_id": handle.id, **status_of(project)}


#: Model data ``Project.to_dict`` writes only when there is some, and the
#: value that means "none". ``transient_initial_result`` is not here: it is
#: a computed result, with its own reader (``groundwater_results``).
_WRITTEN_ONLY_WHEN_USED = {"user_polylines": []}


@operation("project_get", toolset="core")
def project_get(ws, project_id: Optional[str] = None,
                section: str = "materials") -> dict:
    """One section of the model exactly as the .ogr file stores it."""
    from ..errors import unknown

    handle = ws.get(project_id)
    with ws.reading(handle.id, "project_get") as project:
        data = project.to_dict()
    # v0.1.427 (D357) -- the sections of the model the file writes only
    # when they hold something, so that a model without them keeps its
    # fingerprint: absent, they are empty, not unknown. Without this a model
    # with no hand-drawn polylines answered "Unknown section" for a section
    # the program knows, and left it out of the list of known ones.
    for key, empty in _WRITTEN_ONLY_WHEN_USED.items():
        data.setdefault(key, empty)
    if section not in data:
        raise unknown("section", section, sorted(data))
    return {"project_id": handle.id, "section": section,
            "data": json_safe(data[section])}


@operation("catalog", toolset="core")
def catalog_op(ws, kind: str) -> dict:
    """What the program offers: strength models, methods, searches..."""
    from ..catalog import catalog

    project = None
    if len(ws.projects) == 1:
        project = next(iter(ws.projects.values())).project
    return {"kind": kind, "entries": catalog(kind, project)}
