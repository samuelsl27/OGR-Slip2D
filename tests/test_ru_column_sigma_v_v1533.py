# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.533 (D249) — the σv of the Ru model is the weight of the soil column
over the base, layer by layer, and no longer the unit weight of the base's
material times the whole depth.

THE DEFECT
    u = ru·σv (Bishop and Morgenstern 1960; Duncan, Wright and Brandon 2014,
    eqs. 7.14 and A.12: γ is the total unit weight of the soil over the
    point). Until v0.1.532 ``pore_pressure_at`` (OGR-Core) took σv as
    γ_base·depth, so a base under another layer read the wrong weight both
    ways. On the two-layer slope below (Ru = 0.3 in the lower layer, γ = 20;
    27 bases under the upper one) σv ran from −16 % to −1 % of the column
    with the upper layer at γ = 24, and Bishop came out 3.1 % high: the
    unsafe side (the bench's ``_auditoria/P4_0247/mide_ru_columna.py`` of
    the manual 02). OGR-Core 0.2.17 takes σv from ``_column_weight``, the
    weight the slice itself carries.

THE INVARIANT
    * every base of the lower layer reads u = 0.3·(γ₁h₁ + 20·h₂), the
      column written out by hand from the slice's own top and base, to
      1e-9 (rule 1: an identity of the definition, not a captured value);
    * Bishop's factor of the surface is the one of the same slices with
      that hand-written u put in their place: the column reaches the
      method, and nothing else recomputes u on the way;
    * with ``RU_SIGMA_V_FROM_COLUMN`` off, the base reads 0.3·20·depth
      again and Bishop moves by more than 1 % (rule 7: the switch moves
      the number).

COST
    One circle of 40 slices, sliced a few times: well under a second.
"""
from __future__ import annotations

import contextlib

RU = 0.3
G_LOW = 20.0
G_UP = 24.0          # the heavier top layer: the unsafe side of the defect
Y_CONTACT = 32.0
CIRCLE = dict(centre_x=55.0, centre_y=58.0, radius=34.0)
N = 40


@contextlib.contextmanager
def _switch(value: bool):
    from ogr_core.hydraulic import pore_pressure as pp
    old = pp.RU_SIGMA_V_FROM_COLUMN
    pp.RU_SIGMA_V_FROM_COLUMN = value
    try:
        yield
    finally:
        pp.RU_SIGMA_V_FROM_COLUMN = old


def _slope():
    """The φ = 0 slope of ``test_tension_crack_truncation_v1109`` (ground at
    20 up to x = 30, a 2:3 face to (60, 40), crest at 40), cut by a
    horizontal contact at y = 32: γ = 24 above with no water, γ = 20 below
    with Ru = 0.3."""
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.materials import Material, MohrCoulomb, PorePressureType
    from ogr_core.project import Project
    ext = Polyline(vertices=[Vertex(0, 0), Vertex(100, 0), Vertex(100, 40),
                             Vertex(60, 40), Vertex(30, 20), Vertex(0, 20)],
                   closed=True)
    ext.ensure_ccw()
    p = Project("v1533 two layers")
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    p.add_boundary(Boundary(polyline=Polyline(
        vertices=[Vertex(0, Y_CONTACT), Vertex(100, Y_CONTACT)],
        closed=False), btype=BoundaryType.MATERIAL))
    up = Material(name="up", unit_weight=G_UP,
                  strength=MohrCoulomb(cohesion=10, friction_angle=30))
    lo = Material(name="lo", unit_weight=G_LOW,
                  strength=MohrCoulomb(cohesion=10, friction_angle=30),
                  pore_pressure=PorePressureType.RU_COEFFICIENT)
    lo.ru = RU
    p.materials = [up, lo]
    p.assign_material_at(80, 36, up.id)
    p.assign_material_at(80, 10, lo.id)
    return p, lo


def _column(top, base):
    """σv by hand: γ₁ over the part of the column above the contact, γ₂
    over the part below it."""
    h_up = max(0.0, top - max(base, Y_CONTACT))
    h_low = max(0.0, min(top, Y_CONTACT) - base)
    return G_UP * h_up + G_LOW * h_low


def _sliced(p):
    from ogr_slip2d.slicer import slice_surface
    from ogr_slip2d.surface import SlipCircle
    c = SlipCircle(**CIRCLE)
    return c, slice_surface(p, c, num_slices=N)


def _bishop(p, c, sl):
    from ogr_slip2d.methods import get_method
    return float(get_method("bishop_simplified")(tolerance=1e-10)
                 .compute_fos(p, c, sl).fos)


def _mid(s):
    return (0.5 * (s.top_y_left + s.top_y_right),
            0.5 * (s.base_y_left + s.base_y_right))


class TestTheBaseReadsTheColumn:

    def test_every_ru_base_is_ru_times_the_column(self):
        p, lo = _slope()
        _c, sl = _sliced(p)
        under = 0
        for s in sl.slices:
            if s.material is not lo:
                continue
            top, base = _mid(s)
            want = RU * _column(top, base)
            assert abs(s.pore_pressure - want) <= 1e-9 * max(1.0, want), \
                (s.index, s.pore_pressure, want)
            under += top > Y_CONTACT
        # the case of the defect is there: bases under the other layer
        assert under >= 20, under

    def test_bishop_with_the_column_written_by_hand(self):
        from ogr_slip2d import slicer
        p, lo = _slope()
        c, sl = _sliced(p)
        got = _bishop(p, c, sl)
        orig = slicer._base_pore_pressure

        def by_hand(project, mat, xc, base_y_mid, top_y_mid, *a, **k):
            u, u_raw, cs = orig(project, mat, xc, base_y_mid, top_y_mid,
                                *a, **k)
            if mat is lo:
                u = u_raw = RU * _column(top_y_mid, base_y_mid)
            return u, u_raw, cs
        slicer._base_pore_pressure = by_hand
        try:
            c2, sl2 = _sliced(p)
            want = _bishop(p, c2, sl2)
        finally:
            slicer._base_pore_pressure = orig
        assert abs(got - want) <= 1e-9, (got, want)


class TestTheSwitchMovesTheNumber:

    def test_off_is_the_base_weight_over_the_depth(self):
        p, lo = _slope()
        c, sl = _sliced(p)
        on = _bishop(p, c, sl)
        with _switch(False):
            c2, sl2 = _sliced(p)
            off = _bishop(p, c2, sl2)
            for s in sl2.slices:
                if s.material is lo:
                    top, base = _mid(s)
                    want = RU * G_LOW * (top - base)
                    assert abs(s.pore_pressure - want) <= 1e-9 * want, \
                        (s.index, s.pore_pressure, want)
        # the old σv under the heavier layer is too light: F too high
        assert off > on * 1.01, (on, off)
