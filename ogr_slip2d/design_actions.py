# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
The permanent-action factor of a design standard, applied to the weight of
each slice.

v0.1.242 (D226a). Under Eurocode 7 the weight of the soil is a permanent
action: γG multiplies it where it is unfavourable and γG,fav where it is
favourable (EN 1997-1:2004, Annex A, Table A.3: 1.35 and 1.0 in set A1, 1.0
and 1.0 in A2). In a slope, which slices are which depends on the dip of
their base: a slice whose base drives the sliding is unfavourable, one whose
base climbs against it is favourable (the reference's documentation draws
the split at the dashed line through the lowest point of the surface). Its
single source option applies γG to every slice instead — the soil is one
action from one source (Bond et al. 2013) — and that is the default.

Until v0.1.241 the permanent factor was read and never applied: on the
reference's Eurocode 7 tutorial (Smith 2006, example 5.12) the preset
DA1-C1 gave the characteristic 1.36 where the tutorial publishes 1.207.

What is factored is the SOIL part of the weight (``Slice.soil_weight``):
the vertical component of the loads, which the slicer adds to ``weight``,
and the ponded water (``water_weight``) and the water in a tension crack,
which it keeps apart, are not. Everything that reads the weight follows:
the pseudo-static seismic force acts on ``soil_weight``, and the models that
read the vertical stress at the base (Vertical Stress Ratio, SHANSEP) take
it from ``weight``: one weight per slice feeds every term, as in the
reference.

v0.1.243 (D226b): the LOADS as well. Each load is one action from one
source, so it is classed whole — favourable or unfavourable by what it does
on balance to the sliding of the surface — and multiplied by the factor of
its action: γG or γG,fav if it is permanent, γQ or γQ,fav if it is variable
(γQ,fav = 0 in EN 1997-1, Table A.3: a variable load that would help is left
out). See :func:`load_factors`.

Frank, R. et al. (2004). Designers' Guide to EN 1997-1. Thomas Telford,
§11.5: with the whole weight multiplied by γG, the over-design factor of an
undrained slope is F/(γG·γR;e).

Author: Samuel Sáez López
"""
from __future__ import annotations

import math


def sliding_sense(slices) -> float:
    """+1 or −1: the sign of Σ W·sin α over the UNFACTORED slices.

    The sense the weight drives the mass in, which is what decides whether
    the weight of one slice helps or resists. It is Bishop's own reading of
    the sense of sliding with no seismic coefficient
    (``methods.bishop.slide_sense(slices, 0)``), asked before any slice is
    factored so the factors cannot decide the sense they depend on.
    """
    from .methods.bishop import slide_sense
    return slide_sense(slices, 0.0)


def _load_names(project) -> dict:
    """``{load id: LoadName}`` of ``project``'s loads, the same objects for
    every surface of a run (v0.1.436, D415).

    Each slicing calls :func:`apply_action_factors`, and every evaluation
    keeps its ``load_factors``: a new ``LoadName`` per surface cost about 160
    bytes per load and per stored evaluation (measured in the review of
    0.1.436). They are kept on the analysis copy -- the only project that
    carries ``action_factors`` -- keyed by what they say, so a load the run
    changes (the back analysis moves one) gets a name of its own."""
    from ogr_core.naming import LoadName, load_end_magnitude, load_magnitude
    memo = project.__dict__.setdefault("_load_names", {})
    names = {}
    for ld in (list(getattr(project, "distributed_loads", None) or [])
               + list(getattr(project, "line_loads", None) or [])):
        # by its text: a value read from a hand-edited file may be anything,
        # hashable or not
        key = repr((ld.id, ld.name, load_magnitude(ld),
                    load_end_magnitude(ld)))
        name = memo.get(key)
        if name is None:
            name = memo[key] = LoadName.of(ld)
        names[ld.id] = name
    return names


def apply_action_factors(project, slices, refresh=None) -> None:
    """Multiply the soil weight of each slice by its permanent-action factor,
    and each load by the factor of its action.

    Reads ``project.action_factors`` (``ogr_core.loads.actions``), which only
    the analysis copy of a project with a design standard carries; without
    it, or with factors that change nothing, the slices are left exactly as
    they are. Each slice records the factor its soil took in
    ``weight_factor``, and the set the sense it was decided with in
    ``design_sense`` and how each load was classed in ``load_factors``.

    v0.1.463 (D357) -- ``refresh(project, slices)`` asks the pore pressures
    again once the factors are in (:func:`refresh_pore_pressures` when
    None): Sarma's wedges integrate u along their bases and faces, where
    a slice reads it at the middle of its base.
    """
    actions = getattr(project, "action_factors", None)
    if actions is None or actions.is_identity():
        return
    sense = sliding_sense(slices.slices)
    if not actions.weight_is_identity():
        for s in slices.slices:
            drives = sense * math.sin(s.base_angle) > 0.0
            xi = actions.factor_for(drives)
            soil = s.soil_weight if s.soil_weight is not None else s.weight
            s.weight += (xi - 1.0) * soil
            s.soil_weight = soil * xi
            s.weight_factor = xi
    if not actions.loads_are_identity():
        factors = load_factors(actions, slices.slices, sense)
        for s in slices.slices:
            for load_id, _action, f_v, f_h, y in s.load_parts:
                xi = factors[load_id][2]
                if xi == 1.0:
                    continue
                # What the slicer added for this load, scaled: the vertical
                # part sits in the weight (not in the soil weight, so the
                # seismic coefficients still do not reach it) and the
                # horizontal one in the external channel, moment included.
                s.weight += (xi - 1.0) * f_v
                if f_h:
                    s.add_water_force(f_h=(xi - 1.0) * f_h, y=y)
        # With the load's name, so whatever shows the result can say which
        # load it was without the project in hand.
        # v0.1.436 (D415) -- and what the load was in this run: the text is
        # the same (the agent's JSON reads it), and the window names an
        # unnamed load by the magnitude the run used (the owner's decision,
        # 2026-11-11), not by the one it was created with
        names = _load_names(project)
        slices.load_factors = {
            load_id: (action, drives, xi, names.get(load_id, load_id))
            for load_id, (action, drives, xi) in factors.items()} or None
    from . import slicer as _slicer
    if _slicer.DESIGN_PORE_PRESSURE_FOLLOWS_WEIGHT:
        (refresh_pore_pressures if refresh is None else refresh)(
            project, slices)
    slices.design_sense = sense


def refresh_pore_pressures(project, slices) -> None:
    """Ask the pore pressure at each slice base again where it reads the
    weight, now that the soil and the loads have their factors.

    v0.1.244 (D226c). Ru (u = ru·σv) and the excess of B-bar loading read
    the weight of the soil above the base and the loads on it. The slicer
    computes them before any factor exists (the factors need every slice);
    here they are asked again, through the same function
    (``slicer._base_pore_pressure``), with the factor this slice's soil took
    and the one each load took — one weight per slice for every term, as
    the reference has it. A slice whose material reads no weight, or whose
    factors are all 1, keeps what it had to the last bit.
    """
    import ogr_core.loads.overburden as _overburden
    from .slicer import (_base_pore_pressure, _line_load_shares,
                         _model_grid_tol, negative_pore_pressure_cutoff,
                         reads_the_weight, recorded_excess,
                         water_material_of)
    factors = getattr(slices, "load_factors", None) or {}
    by_load = {load_id: v[2] for load_id, v in factors.items()} or None
    loads_move = any(f != 1.0 for f in (by_load or {}).values())
    cutoff = negative_pore_pressure_cutoff(project)
    # v0.1.459 (D427) -- the line loads each slice carries, asked again with
    # the edges the slice stored (the doubles the slicer used), so the
    # excess pore pressure of a factored load is on the slices its force is.
    shares_on = _overburden.LOAD_SHARE_AT_EDGES
    # the slicer's ``share_tol``: the model's, never over a quarter of the
    # narrowest slice
    tol = (min(_model_grid_tol(project),
               0.25 * min(s.width for s in slices.slices))
           if shares_on and slices.slices else None)
    last = len(slices.slices) - 1
    for k, s in enumerate(slices.slices):
        if s.weight_factor == 1.0 and not loads_move:
            continue
        # v0.1.247 (D230) -- with the material whose water the base read,
        # which a Generalized Anisotropic material may hand to a child.
        wmat = water_material_of(s)
        if not reads_the_weight(project, wmat):
            continue
        # The point the slicer used: the same doubles it stored.
        shares = (_line_load_shares(
            project, s.base_x_left, s.base_x_right, s.base_y_left,
            s.base_y_right, first=k == 0, last=k == last, tol=tol,
            top_left=s.top_y_left, top_right=s.top_y_right)
            if shares_on else None)
        u, u_raw, c_suction = _base_pore_pressure(
            project, wmat, s.x_centre,
            0.5 * (s.base_y_left + s.base_y_right),
            0.5 * (s.top_y_left + s.top_y_right), s.width, cutoff,
            weight_factor=s.weight_factor, load_factors=by_load,
            weight_material=s.material if wmat is not s.material else None,
            line_shares=shares, interval=(s.base_x_left, s.base_x_right))
        s.pore_pressure = u
        s.raw_pore_pressure = u_raw
        s.suction_cohesion = c_suction
        s.excess_pore_pressure = recorded_excess(project, wmat, u, u_raw,
                                                 cutoff)


def load_factors(actions, slices, sense: float) -> dict:
    """``{load_id: (action, drives, factor)}`` for every load on ``slices``.

    v0.1.243 (D226b). A load is classed AS A WHOLE, as one action from one
    source: it drives the sliding when the component of all it puts on the
    mass along the direction of sliding is positive,

        Σ_i s·(f_v,i·sin α_i − f_h,i·cos α_i) > 0,

    with s the sense of sliding (+1 when Σ W·sin α > 0, the mass moving to
    −x), f_v the downward and f_h the +x force it puts on slice i, and α_i
    the base angle — the same reading of "drives" the soil weight gets slice
    by slice. A load that straddles the lowest point of a circle is
    therefore unfavourable or favourable whole, by what it does on balance.
    With the bound of ``rules.design_action_factors_refusal`` (the
    unfavourable factor ≥ 1 ≥ the favourable one ≥ 0) factoring can only
    make that balance larger, so the sense of sliding cannot change.
    """
    driving: dict = {}
    action_of: dict = {}
    for s in slices:
        sin_a, cos_a = math.sin(s.base_angle), math.cos(s.base_angle)
        for load_id, action, f_v, f_h, _y in s.load_parts:
            driving[load_id] = driving.get(load_id, 0.0) + sense * (
                f_v * sin_a - f_h * cos_a)
            action_of[load_id] = action
    out = {}
    for load_id, d in driving.items():
        drives = d > 0.0
        out[load_id] = (action_of[load_id], drives,
                        actions.load_factor_for(action_of[load_id], drives))
    return out
