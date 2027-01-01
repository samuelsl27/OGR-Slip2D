# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
The resisting and the driving moment of a solved surface (spec 012, RF-10).

The data tip over a factor of safety names the two moments the factor is the
ratio of, and no result kept them: a method sums them, divides, and publishes
the quotient. This reads them back from what the method DID publish -- the
strength and the normal of each base, its loads, the sense of sliding, the
seismic coefficients and what its supports added -- with the sums the methods
themselves are written on:

* a circle: ``M_r = R*(sum S + passive supports)`` and ``M_d = R*D``, with
  ``D`` of :func:`ogr_slip2d.methods.bishop.circle_driving_sum` (Bishop 1955;
  every base shear has the arm R and the base normals none);
* any other surface: :func:`ogr_slip2d.moment_balance.moment_terms`, about the
  axis the method took moments about (Fredlund and Krahn 1977).

``M_d`` is the NET driving moment: an ACTIVE support has already come off it,
as in the equation the methods solve, ``F = M_r / (M_overturning - M_active)``.
The moment of the active supports is given apart, negative when it holds the
mass back.

**Nothing is shown that does not close.** ``M_r / M_d`` has to be the factor
the method reported. Where it is not, within ``CLOSURE``, the answer is a
reason and not two numbers: a pair of moments whose quotient is another
factor is worse than none. The methods that write no moment equation (the
two Janbu, the Corps of Engineers', Lowe-Karafiath, Sarma) have no such pair.

Author: Samuel Sáez López
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Optional

#: How far ``M_r / M_d`` may be from the reported factor. It has to let
#: through what the methods' own tolerance leaves: 0.005 on the factor is the
#: largest the bank's models carry, and Spencer and GLE publish the strengths
#: of their force branch, a tolerance away from those of the moment one.
CLOSURE = 0.01

#: The methods whose factor of safety is a ratio of moments.
MOMENT_METHODS = ("ordinary_fellenius", "bishop_simplified", "spencer",
                  "gle_morgenstern_price")

#: Why there is no pair of moments, in English (the window translates it).
NO_MOMENT_EQUATION = "this method solves no moment equation"
NOT_PUBLISHED = "the result does not carry the forces on the slice bases"
DOES_NOT_CLOSE = ("the forces the result carries do not give back its factor "
                  "of safety")


@dataclass(frozen=True)
class MomentSummary:
    """The moments of one surface, in kN*m per metre of slope, or why not."""

    resisting: Optional[float] = None
    driving: Optional[float] = None
    #: The ACTIVE supports' moment: negative when it opposes the sliding.
    #: None without an active support, or where it cannot be told from the
    #: passive ones'.
    active_support: Optional[float] = None
    reason: str = ""


def _why(reason: str) -> MomentSummary:
    return MomentSummary(reason=reason)


def moment_summary(result, project=None) -> MomentSummary:
    """The :class:`MomentSummary` of ``result``, a solved surface.

    ``project`` is only asked for the axis a user placed by hand, and only
    for a surface with no centre whose method did not publish the axis it
    used.
    """
    if getattr(result, "method_id", "") not in MOMENT_METHODS:
        return _why(NO_MOMENT_EQUATION)
    fos = getattr(result, "fos", None)
    slices = getattr(result, "slices", None)
    s_list = list(slices) if slices is not None else []
    strengths = list(getattr(result, "base_shear_strength", None) or [])
    normals = list(getattr(result, "base_normal_force", None) or [])
    details = getattr(result, "details", None) or {}
    sign = details.get("slide_sign")
    if (not s_list or fos is None or not math.isfinite(fos)
            or len(strengths) != len(s_list) or len(normals) != len(s_list)
            or sign not in (1.0, -1.0)):
        return _why(NOT_PUBLISHED)
    kh = float(details.get("kh") or 0.0)
    kv = float(details.get("kv") or 0.0)
    support = details.get("support_summary") or {}

    from .surface import SlipCircle
    if isinstance(result.surface, SlipCircle):
        out = _circle(result.surface, s_list, strengths, kh, kv, sign,
                      support)
    else:
        out = _general(result, project, s_list, strengths, normals, kh, kv,
                       support, details)
    if out.reason:
        return out
    if (not out.driving
            or abs(out.resisting / out.driving - fos) > CLOSURE * fos):
        return _why(DOES_NOT_CLOSE)
    return out


def _circle(circle, s_list, strengths, kh, kv, sign, support):
    from .methods.bishop import circle_driving_sum
    active = float(support.get("active", 0.0))
    sup = SimpleNamespace(present=bool(support),
                          couple=float(support.get("couple", 0.0)),
                          moment_active=active)
    _bare, net = circle_driving_sum(s_list, circle, kh, kv, sign, sup)
    r = float(circle.radius)
    return MomentSummary(
        resisting=r * (math.fsum(strengths)
                       + float(support.get("passive", 0.0))),
        driving=r * net,
        active_support=(-r * active if support.get("n_active") else None))


def _as_ordinary_took_it(s_list, normals, applied, couple):
    """``(normals, forces, moments)`` per slice, of what the Ordinary method
    takes moments of on a surface that is no circle (v0.1.647, D571).

    Its balance has the normal of the soil alone, ``N' + u*l``
    (``ordinary.MOMENT_NORMAL_OWN``), and of a support its part ALONG the
    base and its couple. The normal it publishes has the support's normal
    part T_N in it (D197), and ``details["support_force"]`` is the whole
    force: read as they come, T_N had a moment twice, at the middle of the
    base and at the point where the support acts. The other methods balance
    the whole force at its own point, with the whole normal."""
    own, along = [], []
    for s, n, f in zip(s_list, normals, applied):
        f_x, f_y = f or (0.0, 0.0)
        tx, ty = math.cos(s.base_angle), math.sin(s.base_angle)
        # against (-ty, tx), which goes into the mass: T_N presses the base
        own.append(n + (-f_x * ty + f_y * tx))
        t = f_x * tx + f_y * ty
        along.append((t * tx, t * ty))
    # a couple has the same moment about any axis: whole, on any slice
    return own, along, [couple] + [0.0] * (len(s_list) - 1)


def _general(result, project, s_list, strengths, normals, kh, kv, support,
             details):
    from .external_forces import slice_forces
    from .moment_balance import axis_for, moment_terms
    axis = details.get("moment_axis")
    if axis is None:
        axis = axis_for(project, result.surface)
    forces = [slice_forces(s, kh, kv) for s in s_list]
    passive_t = dict(support.get("passive_t") or ())
    applied = details.get("support_force")
    about_mid = details.get("support_moment") or [0.0] * len(s_list)
    if applied and result.method_id == "ordinary_fellenius":
        normals, applied, about_mid = _as_ordinary_took_it(
            s_list, normals, applied, float(support.get("couple", 0.0)))
    terms = moment_terms(
        axis, s_list, [f.w_total for f in forces], strengths, normals,
        kh=kh, kv=kv, forces=forces,
        tangential_passive=[passive_t.get(i, 0.0)
                            for i in range(len(s_list))])
    # The supports' part of the driving side: the whole force each slice
    # took, less the mobilised tangential of the passive ones, which
    # ``moment_terms`` has just put on the resisting side.
    m_support = 0.0
    if applied:
        sign = details["slide_sign"]
        for i, (s, f) in enumerate(zip(s_list, applied)):
            if f is None:
                continue
            t = sign * passive_t.get(i, 0.0) / result.fos
            f_x = f[0] - t * math.cos(s.base_angle)
            f_y = f[1] - t * math.sin(s.base_angle)
            x = 0.5 * (s.base_x_left + s.base_x_right)
            y = 0.5 * (s.base_y_left + s.base_y_right)
            m_support += ((x - axis[0]) * f_y - (y - axis[1]) * f_x
                          + about_mid[i])
    driving = terms.driving + m_support
    turn = 1.0 if driving >= 0.0 else -1.0
    only_active = support.get("n_active") and not support.get("n_passive")
    return MomentSummary(resisting=-turn * terms.shear,
                         driving=turn * driving,
                         active_support=(turn * m_support if only_active
                                         else None))
