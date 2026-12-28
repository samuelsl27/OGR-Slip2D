# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
What a reviewer asks of one slice beyond the columns of the slice table
(spec 012, RF-1): the forces between slices with their resultant, the
earthquake, m-alpha, the strength split into its frictional and its cohesive
part, and the pore pressure split into what made it.

Each datum is a value or **the reason there is none**. A method that never
solved the interslice forces has none to show, and zero would read as a force
that was computed and vanished; a dash, as data that was lost. Nothing is
computed here that the method did not: m-alpha comes from
:func:`ogr_slip2d.checks.base_m_alphas`, the seismic forces from the
coefficients the method applied, on the soil part of the weight.

**The interslice forces** are what the equilibrium of the slices to one side
of a face leaves on it, from the normal and the shear the method published on
their bases and the loads it applied: a sum, with nothing to solve and so
nothing to solve differently. (For Sarma's method, the ones it publishes.)
They are not :func:`ogr_slip2d.postprocess.compute_interslice_state`, which
marches its own state and scales the ratios of the method until it closes:
that closure has several roots, and on the critical circle of a bank model
the one found gave E = -169 where the method has 1916 kN/m. A sum that does
not come back to no force at the far end, within ``END_LEFT``, is not shown.

**The split of the strength** is that of the straight line the method used on
the base, ``tau*l = c*l + (N - u*l)*tan phi`` (Mohr-Coulomb, or the tangent to
a curved envelope at the stress the method resolved): the cohesive part is the
line's intercept, suction cohesion included. A base the method solved with no
strength has both parts zero (``methods.base``, D536). Where the two parts do
not add up to the strength the method published, within ``CLOSURE``, neither
is shown.

Author: Samuel Sáez López
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Optional

#: How far the two parts may be from the published strength, relative.
CLOSURE = 0.005
#: What the sum of the interslice forces may leave on the far free end, of
#: the largest of them: where the iteration of the method stopped.
END_LEFT = 0.05

# Why a datum is missing, in English (the window translates it).
NO_RESULT = "there is no solved result"
NOT_RESOLVED = "this method does not resolve the interslice forces"
NOT_RECOVERED = "the interslice forces could not be recovered"
NO_FACE_FORCE = "no force on this face"
NO_KH = "no horizontal seismic coefficient"
NO_KV = "no vertical seismic coefficient"
WEDGES = "this method does not use vertical slices"
NOT_PUBLISHED = "the result does not carry the forces on the slice bases"
NO_SPLIT = "the strength of this base is not of the form c + σ′·tan φ"
NO_SUCTION = "the pore pressure is not negative"
NO_PRESSURE = "the pore pressure is not positive"
NO_EXCESS = "no pressure of undrained loading was computed"
EXCESS_NOT_KEPT = "the water of a wedge is kept as one resultant"


@dataclass(frozen=True)
class Datum:
    """A number, or why there is none."""

    value: Optional[float] = None
    reason: str = ""


def _why(reason: str) -> Datum:
    return Datum(None, reason)


#: The keys of each slice's dictionary.
KEYS = ("e_left", "e_right", "x_left", "x_right", "z_left", "z_right",
        "z_angle_left", "z_angle_right", "seismic_h", "seismic_v", "m_alpha",
        "strength_friction", "strength_cohesion", "positive_pore_pressure",
        "suction", "initial_pore_pressure", "excess_pore_pressure")


def slice_data(result) -> list:
    """One ``{key: Datum}`` per slice of ``result``, with every key of
    ``KEYS``; forces in kN/m, pressures and strengths in kPa, angles in
    degrees."""
    slices = list(getattr(result, "slices", None) or [])
    details = getattr(result, "details", None) or {}
    out = [dict() for _ in slices]
    solved = getattr(result, "fos", None) is not None
    e, x, why = _face_forces(result, details, slices, solved)
    # below this an E is what the arithmetic leaves, and its angle is noise
    none = 1e-6 * max((abs(v) for v in e or () if v is not None),
                      default=0.0)
    m_alphas, m_why = _m_alphas(result, details, slices, solved)
    split = _strength_parts(result, details, slices, solved)
    for i, (s, d) in enumerate(zip(slices, out)):
        for side, k in (("left", i), ("right", i + 1)):
            d.update(_face(side, None if e is None else e[k],
                           None if x is None else x[k], why, none))
        d.update(_seismic(s, details, solved))
        d["m_alpha"] = Datum(m_alphas[i]) if m_alphas else _why(m_why)
        d["strength_friction"], d["strength_cohesion"] = split[i]
        d.update(_water(s, details))
    return out


# ----------------------------------------------------------------------
def _face_forces(result, details, slices, solved):
    """``(E, X, reason)``: normal and tangential force on the n + 1 faces, X
    positive when it pushes up the slice to the right of the face."""
    n = len(slices)
    if not solved:
        return None, None, NO_RESULT
    if "sarma_kc" in details:
        e = details.get("sarma_face_thrusts")
        x = details.get("sarma_face_shears")
        if not e or not x or len(e) != n + 1 or len(x) != n + 1:
            return None, None, NOT_RECOVERED
        # solved in the frame where the mass slides to the left, and
        # published in the model's order but in that frame's sense
        if details.get("slide_sign") == -1.0:
            x = [None if v is None else -v for v in x]
        return e, x, ""
    if not details.get("boundary_ratios"):
        return None, None, NOT_RESOLVED
    summed = _sum_from_the_left(result, details, slices)
    if summed is None:
        return None, None, NOT_RECOVERED
    return summed + ("",)


def _sum_from_the_left(result, details, slices):
    """``(E, X)`` on the faces, or None when the result does not carry the
    forces on its bases or they do not balance over the whole mass."""
    from .checks import equilibrium_fos
    from .external_forces import slice_forces
    n = len(slices)
    normals = list(getattr(result, "base_normal_force", None) or [])
    strengths = list(getattr(result, "base_shear_strength", None) or [])
    support = details.get("support_force") or [None] * n
    sense, fos = details.get("slide_sign"), equilibrium_fos(result)
    if (not n or len(normals) != n or len(strengths) != n
            or len(support) != n or sense not in (1.0, -1.0) or not fos):
        return None
    kh = float(details.get("kh") or 0.0)
    kv = float(details.get("kv") or 0.0)
    e, x = [0.0], [0.0]
    for s, normal, strength, held in zip(slices, normals, strengths,
                                         support):
        f = slice_forces(s, kh, kv)
        shear = sense * strength / fos
        cos, sin = math.cos(s.base_angle), math.sin(s.base_angle)
        t_x, t_y = held or (0.0, 0.0)
        e.append(e[-1] - normal * sin + shear * cos - sense * f.h_seismic
                 + f.h_water + t_x)
        x.append(x[-1] + normal * cos + shear * sin - f.w_total + t_y)
    left = math.hypot(e[-1], x[-1])
    largest = max(math.hypot(a, b) for a, b in zip(e[:-1], x[:-1]))
    if not left <= END_LEFT * largest:
        return None
    e[-1] = x[-1] = 0.0
    return e, x


def _face(side, e, x, why, none=0.0) -> dict:
    """E, X, their resultant and its angle from the normal to the face, on
    one side. A free end carries none: its angle would be that of 0/0."""
    if e is None or x is None:
        # one face of Sarma's method whose q vanished has None by itself
        gone = _why(why or NOT_RECOVERED)
        return {f"{k}_{side}": gone for k in ("e", "x", "z", "z_angle")}
    z = math.hypot(e, x)
    angle = (Datum(math.degrees(math.atan(x / e))) if abs(e) > none
             else _why(NO_FACE_FORCE))
    return {f"e_{side}": Datum(e), f"x_{side}": Datum(x),
            f"z_{side}": Datum(z), f"z_angle_{side}": angle}


def _seismic(s, details, solved) -> dict:
    """The pseudo-static forces of the slice: the horizontal one signed in
    +x, towards the sliding; the vertical one positive downwards."""
    from .external_forces import seismic_soil_part
    if not solved:
        return {"seismic_h": _why(NO_RESULT), "seismic_v": _why(NO_RESULT)}
    kh = float(details.get("kh") or 0.0)
    kv = float(details.get("kv") or 0.0)
    soil = seismic_soil_part(s)
    sign = details.get("slide_sign")
    towards = -float(sign) if sign in (1.0, -1.0) else 1.0
    return {"seismic_h": Datum(towards * kh * soil) if kh else _why(NO_KH),
            "seismic_v": Datum(kv * soil) if kv else _why(NO_KV)}


def _m_alphas(result, details, slices, solved):
    if not solved:
        return None, NO_RESULT
    if "sarma_kc" in details:
        return None, WEDGES
    from .checks import base_m_alphas
    values = base_m_alphas(result)
    return (values, "") if len(values) == len(slices) else (None, NO_RESULT)


def _strength_parts(result, details, slices, solved) -> list:
    """Per slice ``(friction, cohesion)``, stresses on the base in kPa."""
    n = len(slices)
    strengths = list(getattr(result, "base_shear_strength", None) or [])
    normals = list(getattr(result, "base_normal_force", None) or [])
    if not solved or len(strengths) != n or len(normals) != n:
        why = _why(NOT_PUBLISHED if solved else NO_RESULT)
        return [(why, why)] * n
    from .checks import (_applied_envelope_stress, _applied_kv,
                         _applied_support_load, _base_load_and_sigma,
                         _floored_slices)
    from .methods.bishop import BishopSimplified
    kv = _applied_kv(result)
    load = _applied_support_load(result, n)
    env = _applied_envelope_stress(result, n)
    floored = _floored_slices(result)
    out = []
    for i, s in enumerate(slices):
        length = s.base_length
        if i in floored:
            out.append((Datum(0.0), Datum(0.0)))
            continue
        _w, sigma = _base_load_and_sigma(
            s, kv=kv, support_load=load[i] if load else 0.0)
        if env is not None and env[i] is not None:
            sigma = max(0.0, env[i])
        # a wedge of Sarma's reads its strength at its column, with the
        # suction of its own base (``sarma.wedges.to_solver``)
        column = getattr(s, "column", None)
        at = (s if column is None
              else replace(column, suction_cohesion=s.suction_cohesion))
        c, tan_phi = BishopSimplified._local_c_phi(at, s.material, sigma)
        cohesion = c * length
        friction = (normals[i] - s.pore_pressure * length) * tan_phi
        room = CLOSURE * max(abs(cohesion) + abs(friction), 1e-9)
        # a method may leave a base in tension its cohesion alone
        for part in (friction, max(0.0, friction)):
            if abs(cohesion + part - strengths[i]) <= room:
                out.append((Datum((strengths[i] - cohesion) / length),
                            Datum(cohesion / length)))
                break
        else:
            out.append((_why(NO_SPLIT), _why(NO_SPLIT)))
    return out


def _water(s, details) -> dict:
    """The pore pressure the base was solved with, split. ``suction`` is the
    matric suction the water gave before the unsaturated policy took its
    part of it (Fredlund et al. 1978); ``excess`` the one of undrained
    loading (Skempton 1954), and ``initial`` the pressure before it."""
    u = float(getattr(s, "pore_pressure", 0.0) or 0.0)
    raw = float(getattr(s, "raw_pore_pressure", 0.0) or 0.0)
    excess = getattr(s, "excess_pore_pressure", None)
    if excess is None:
        gone = _why(EXCESS_NOT_KEPT if getattr(s, "polygon", None)
                    else NO_EXCESS)
        initial = made = gone
    else:
        made, initial = Datum(excess), Datum(u - excess)
    return {"positive_pore_pressure": Datum(u) if u > 0.0
            else _why(NO_PRESSURE),
            # a wedge's water is that of its whole base, and its suction
            # that of the column in its middle
            "suction": Datum(-raw) if raw < 0.0 and u <= 0.0
            else _why(NO_SUCTION),
            "excess_pore_pressure": made, "initial_pore_pressure": initial}
