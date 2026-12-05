# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
The ponded water on a stretch of ground, integrated along the ground itself.

v0.1.545 (D469). Sarma's wedges integrated their top's free water this way
since 0.1.463, over the real ground between the ends of the top; the slicer
read it off the CHORD of each slice's top, at the slice centre. Where the
ground bends inside a slice (a step, a corner) the chord passes below the
ground on one side, and a slice could read water standing over a chord
that stands over nothing: 196.2 kN/m on the block of D469 with 97 slices,
with no free water anywhere. The integration moved here, bit for bit, so
that the slicer asks the same question of the same ground (``slicer.
_apply_ponded_water``) and the wedges do not change.

Hydrostatics: still water presses NORMAL to the ground with ``p = γw·d``,
``d`` the depth below the free surface (Duncan, Wright and Brandon 2014,
§3.4.4–3.4.5). On a straight stretch from ``p`` to ``q`` of length ``L``
the resultant of ``∫ p dl`` has the components ``F·Δy/L`` toward +x and
``F·Δx/L`` downward, ``F = ∫ γw·d dl``, at the centroid of the pressure.
The depth is linear between the points where the ground crosses a water
line or passes under one of its vertices, so two-point Gauss–Legendre on
each such stretch is exact (Abramowitz and Stegun 1964, 25.4.29).
"""
from __future__ import annotations

import math

from ogr_core.geometry import BoundaryType
from ogr_core.hydraulic.ponded_water import ponded_depth_at

#: Gauss–Legendre with two points on [0, 1]: exact for a linear integrand
#: (Abramowitz and Stegun 1964, 25.4.29), which is what u is between two
#: of the points where it can bend.
_GL = (0.5 - 0.5 / math.sqrt(3.0), 0.5 + 0.5 / math.sqrt(3.0))
#: Sub-stretches of each stretch where u is a field (a grid, a seepage
#: analysis) and not piecewise linear: an approximation, declared.
_FIELD_PIECES = 16


def _segment_hits(p, q, pts, tol):
    """The parameters t in (0, 1) of segment p→q where it meets the
    polyline ``pts`` (a list of (x, y)), ends of collinear runs included."""
    out = []
    dx, dy = q[0] - p[0], q[1] - p[1]
    for a, b in zip(pts[:-1], pts[1:]):
        sx, sy = b[0] - a[0], b[1] - a[1]
        den = dx * sy - dy * sx
        wx, wy = a[0] - p[0], a[1] - p[1]
        if abs(den) <= 1e-14 * (abs(dx * sy) + abs(dy * sx) + 1e-300):
            if abs(wx * dy - wy * dx) <= tol * math.hypot(dx, dy):
                n2 = dx * dx + dy * dy
                for e in (a, b):
                    out.append(((e[0] - p[0]) * dx + (e[1] - p[1]) * dy)
                               / n2)
            continue
        t = (wx * sy - wy * sx) / den
        u = (wx * dy - wy * dx) / den
        if -1e-12 <= u <= 1.0 + 1e-12:
            out.append(t)
    return [t for t in out if 0.0 < t < 1.0]


def _stretches(p, q, lines, xs, field_water):
    """The parameters splitting p→q into stretches where u is linear: its
    crossings with ``lines`` and the abscissas ``xs`` (see the module)."""
    ts = {0.0, 1.0}
    length = math.hypot(q[0] - p[0], q[1] - p[1])
    if length <= 0.0:
        return [0.0, 1.0]
    tol = 1e-12 * length
    for pts in lines:
        ts.update(_segment_hits(p, q, pts, tol))
    dx = q[0] - p[0]
    if abs(dx) > 1e-12 * length:
        for x in xs:
            t = (x - p[0]) / dx
            if 0.0 < t < 1.0:
                ts.add(t)
    out = sorted(ts)
    out = [out[0]] + [b for a, b in zip(out[:-1], out[1:])
                      if b - a > 1e-12]
    if out[-1] != 1.0:
        out[-1] = 1.0
    if field_water:
        fine = [0.0]
        for a, b in zip(out[:-1], out[1:]):
            fine.extend(a + (b - a) * k / _FIELD_PIECES
                        for k in range(1, _FIELD_PIECES + 1))
        out = fine
    return out


def _gauss_points(p, q, ts):
    """``[(x, y, weight)]`` of two-point Gauss–Legendre on each stretch."""
    length = math.hypot(q[0] - p[0], q[1] - p[1])
    out = []
    for a, b in zip(ts[:-1], ts[1:]):
        w = 0.5 * (b - a) * length
        for g in _GL:
            t = a + (b - a) * g
            out.append((p[0] + t * (q[0] - p[0]),
                        p[1] + t * (q[1] - p[1]), w))
    return out


def water_lines(project):
    """``(lines, xs)``: the water tables and piezometric lines of
    ``project`` as lists of (x, y), and their vertex abscissas, sorted; what
    :func:`segment_ponded_water` splits a stretch of ground at."""
    lines = [[(v.x, v.y) for v in wb.polyline.vertices]
             for wb in project.boundaries
             if wb.btype in (BoundaryType.WATER_TABLE,
                             BoundaryType.PIEZOMETRIC)]
    xs = sorted({x for pts in lines for x, _y in pts})
    return lines, xs


def segment_ponded_water(project, p, q, gamma_w, lines, xs):
    """``(f_h, f_v_down, y)`` of the ponded water on the straight stretch of
    ground from ``p`` to ``q`` (each an (x, y)), or None where there is none:
    ``γw·d`` normal to the ground, integrated on each stretch where the depth
    is linear (see the module). ``f_h`` is toward +x, ``f_v_down`` downward,
    and ``y`` the elevation of the centroid of the pressure."""
    L = math.hypot(q[0] - p[0], q[1] - p[1])
    if L <= 0.0:
        return None
    force = moment = 0.0
    for x, y, wt in _gauss_points(p, q, _stretches(p, q, lines, xs,
                                                   False)):
        d = ponded_depth_at(project, x, y)
        if d > 0.0:
            force += gamma_w * d * wt
            moment += gamma_w * d * wt * y
    if not force:
        return None
    return (force * (q[1] - p[1]) / L, force * (q[0] - p[0]) / L,
            moment / force)
