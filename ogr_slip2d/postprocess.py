# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
Interslice-force and line-of-thrust post-processing.

Given a converged :class:`LEMResult`, this module recovers the horizontal (E) and vertical (X) interslice forces
and the *line of thrust* — the locus of application points of the
interslice resultants (Fredlund & Krahn, 1977; Abramson et al., 2001).

v0.1.648 (D569) — for a method that resolves the interslice forces
(Spencer, GLE, Lowe-Karafiath, the Corps of Engineers', the generalized
Janbu) they are ITS forces: the sum, slice by slice, of what it published
(``_method_forces``), or none when that does not balance. What follows is the
march of the others, which solves the slice force-equilibrium equations left →
right at the converged factor of safety.

Formulation (per slice, raw signed geometry, no slide-sign flip):

    unknowns:  N   (total base normal),  E_R (right-face horizontal)
    given:     E_L, X_L (from previous slice),  X_R = r_R · E_R

    ΣFx = 0:  N·n_x + s·S·t_x + E_L − E_R + H          = 0
    ΣFy = 0:  N·n_y + s·S·t_y + X_L − X_R − W_eff      = 0

with  t = (cos α, sin α),  n = (−sin α, cos α),
      S = (c·l + (N − u·l)·tanφ)/F = k0 + a·N   (mobilised shear),
      s = ±1 the resisting direction (opposes sliding),
      H  the horizontal seismic pseudo-force (in the sliding direction)
         plus the horizontal water force (signed in +x),
      W_eff the total vertical load of the slice, soil and ponded water.

v0.1.214 (D173) — ``H`` and ``W_eff`` come from
:func:`~ogr_slip2d.external_forces.slice_forces`, the loads every method
applied. They were rebuilt here by hand as ``W·(1 − kv)`` and
``kh·W·(1 − kv)``: no ponded water, no horizontal water force, and the
vertical coefficient in the opposite sense to the solvers' (D170). On the
upstream face of a dam, with four times the soil weight in water standing on
the slices, the march returned exactly the same N and E with the water as
without it. The earthquake itself comes from the result
(``details["kh"]``/``details["kv"]``, what the method applied) unless the
caller passes it, so a caller with no project — the slice-data panel of the
interpretation window — no longer marches without it.

Substituting S the system is linear in (N, E_R) and solved in closed
form. The application height of E_R (line of thrust) then follows from
the moment balance about the base midpoint, where N and S are assumed
to act (standard assumption). Since v0.1.222 (D221) the line is traversed
from both free ends towards the centre slice, and the centre slice's faces
take the average of the two traversals (see ``THRUST_LINE_BALANCED``).

Boundary conditions: E = X = 0 at the left free end. For moment-only methods
(Bishop, Ordinary) a non-zero closure E_n at the right one is expected and
reported, not hidden. The interslice ratios r_i (X/E at each boundary) are
zero for the methods marched here (Bishop, Ordinary, the simplified Janbu).

Author: Samuel Sáez López
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Optional

from .checks import equilibrium_fos
from .external_forces import slice_forces
from .methods.base import LEMResult
from .methods.bishop import BishopSimplified


@dataclass
class InterSliceState:
    """Interslice forces and line of thrust for one LEM result."""

    # n+1 boundary values (index 0 = left free end .. n = right free end)
    E: list[float] = field(default_factory=list)   # horizontal force
    X: list[float] = field(default_factory=list)   # vertical force
    y_thrust: list[float] = field(default_factory=list)  # application y
    # n per-slice values, consistent with the E/X march
    N: list[float] = field(default_factory=list)   # total base normal
    S: list[float] = field(default_factory=list)   # mobilised base shear
    closure: float = math.nan   # |E_n| (should be ~0 for force methods)
    e_max: float = 0.0          # max |E| (for normalising closure)
    ok: bool = False
    # v0.1.221 (D212) -- per slice, the reinforcement the march applied:
    # ``[f_x, f_y]`` and its moment about the base midpoint, as the method
    # published them; empty without a support. The free-body diagram of the
    # interpretation draws the force.
    support_force: list = field(default_factory=list)
    support_moment: list = field(default_factory=list)
    # v0.1.595 (D503) -- per slice, the seismic force the march applied,
    # signed in +x, and the coefficients it marched with
    h_seismic: list = field(default_factory=list)
    kh: float = 0.0
    kv: float = 0.0
    # v0.1.648 (D569) -- why there is no state (``ok`` False), in English,
    # when the method resolved the forces between slices and they cannot be
    # read back; empty otherwise
    reason: str = ""

    @property
    def relative_closure(self) -> float:
        if not math.isfinite(self.closure) or self.e_max <= 0:
            return math.inf
        return self.closure / self.e_max


# ----------------------------------------------------------------------
def _quad_centroid_x(s) -> float:
    """x of the centroid of the slice quadrilateral."""
    xs = (s.base_x_left, s.base_x_right, s.base_x_right, s.base_x_left)
    ys = (s.base_y_left, s.base_y_right, s.top_y_right, s.top_y_left)
    a2 = 0.0
    cx6 = 0.0
    for i in range(4):
        j = (i + 1) % 4
        cross = xs[i] * ys[j] - xs[j] * ys[i]
        a2 += cross
        cx6 += (xs[i] + xs[j]) * cross
    if abs(a2) < 1e-12:
        return 0.5 * (s.base_x_left + s.base_x_right)
    return cx6 / (3.0 * a2)


def _quad_centroid_y(s) -> float:
    xs = (s.base_x_left, s.base_x_right, s.base_x_right, s.base_x_left)
    ys = (s.base_y_left, s.base_y_right, s.top_y_right, s.top_y_left)
    a2 = 0.0
    cy6 = 0.0
    for i in range(4):
        j = (i + 1) % 4
        cross = xs[i] * ys[j] - xs[j] * ys[i]
        a2 += cross
        cy6 += (ys[i] + ys[j]) * cross
    if abs(a2) < 1e-12:
        return 0.5 * (s.base_y_left + s.top_y_left)
    return cy6 / (3.0 * a2)


# ----------------------------------------------------------------------
# v0.1.221 (D212) -- whether the march carries the reinforcement the method
# applied. Until this version it rebuilt each slice's equilibrium with the
# method's loads (``slice_forces``, the water, the earthquake and its sense,
# D173) and NO support force, so on a reinforced slope the interslice forces
# and the line of thrust were those of a bare one, and since v0.1.216 (D196)
# its N parted from the column the method publishes on every crossed slice:
# on the -15 degree nail of ``test_support_normal_v1137`` the march gave
# 6.686 kN/m where Bishop's own normal is 15.607 (6.565 against 15.381 with
# Janbu). Each method now publishes the force it applied per slice
# (``details["support_force"]``: the normal part whole and the tangential
# part mobilised at ``t_active + t_passive/F``, the same vector for every
# family; see ``support_integration.support_force_on_slice``) and its moment
# about the base midpoint (``details["support_moment"]``), and the march adds
# them: the force to the slice's two force balances, the moment to its line
# of thrust. The strength is linearised where the method did, with the
# support load its own estimate carried (``details["sigma_support_load"]``).
# A module switch, like ``bishop.SUPPORT_IN_PUBLISHED_NORMAL``, so an A/B can
# rebuild the bare march and a test can demand that it moves (rule 7).
SUPPORT_IN_MARCH = True

# v0.1.222 (D221) -- the line of thrust balances the moments of each slice.
# The height of each interslice force follows from the moment balance of a
# slice about its base midpoint, where N and S act: the anticlockwise
# moments of its two interslice forces, its weight, the earthquake, the
# water and the support sum to zero (the discrete form of Duncan, Wright &
# Brandon 2014, Eq. 6.82). Until this version the known moments entered
# with the wrong sign, so NO slice was in moment equilibrium: two equal
# horizontal thrusts came out at opposite heights instead of collinear.
#
# With the sign right, a traversal from ONE end is not enough. The line is
# an unknown of the complete-equilibrium procedures (Spencer, Morgenstern-
# Price: DW&B 2014, Table 6.2) and nothing else satisfies the moment balance
# of the whole mass: a force-equilibrium method leaves an imbalance, and so,
# in a small way, does the march of Spencer and GLE, which is not their
# solver. A traversal from the left end carries all of it to the right one,
# where E -> 0 turns it into heights: 2968 slice heights on Corps 1 of
# ``test_support_normal_v1137``, and the right free end of that 12 m slope
# at y = -608 237 m with Spencer. Both free ends are known (E = 0 there),
# so the line is traversed from both, and the two traversals meet at the
# centre slice, whose two faces take their average: every slice is in
# moment equilibrium but the two next to the centre one, which carry half
# of the imbalance each, where the interslice forces are largest.
#
# A march that does not close (Bishop, the Ordinary method: moment-only
# methods, which assume the interslice forces away and have no line of
# thrust) leaves a force at its right end, and the traversal places it at
# the base, as the left one; its imbalance goes to the centre with the rest
# instead of throwing the right-hand heights off (Bishop on the same slope:
# 5th to 95th percentile of the height -0.8 to 1.6 slice heights, against
# -4.6 to 12 from the left end alone). The overlay of the interpretation
# does not offer the line for these methods; their free-body diagram is in
# moment equilibrium all the same. A module switch, like
# ``SUPPORT_IN_MARCH``, so an A/B can rebuild the old line and a test can
# demand that it moves.
THRUST_LINE_BALANCED = True


def _per_slice_list(details, key, n):
    """``details[key]`` when it is a list of ``n`` entries, else None: the
    march reads what the method published and nothing it did not."""
    raw = details.get(key) if details else None
    if raw is None or isinstance(raw, (str, bytes)):
        return None
    try:
        vals = list(raw)
    except TypeError:
        return None
    return vals if len(vals) == n else None


def _right_height(st: InterSliceState, i, s, fx, H_seis, sup_m,
                  other) -> None:
    """The height of the thrust on the RIGHT face of slice ``i``, from the
    moments about its base midpoint and the height on the left one, in
    ``st.y_thrust[i + 1]``; and in ``other[i]`` the moment of everything but
    the two interslice forces. ``st.E`` and ``st.X`` are known at both faces.
    (Out of :func:`_march` in v0.1.648: the two states share it.)"""
    E_R = st.E[i + 1]
    x_cb = 0.5 * (s.base_x_left + s.base_x_right)
    y_cb = 0.5 * (s.base_y_left + s.base_y_right)
    x_g = _quad_centroid_x(s)
    y_g = _quad_centroid_y(s)
    x_L, x_R = s.base_x_left, s.base_x_right
    y_tL = st.y_thrust[i]

    # M_z of F=(Fx,Fy) applied at (px,py) about (x_cb,y_cb):
    #     (px−x_cb)·Fy − (py−y_cb)·Fx
    M_L = (x_L - x_cb) * st.X[i] - (y_tL - y_cb) * st.E[i]
    # The soil at its centroid; the ponded water's vertical resultant
    # at the middle of the slice top, which shares its x with the base
    # midpoint (``slicer._apply_ponded_water``), so it has no arm here;
    # the seismic force at the soil centroid; the horizontal water
    # forces at their own elevation, through the moment the slicer
    # stored about y = 0 because two of them can have opposite signs.
    M_W = -(x_g - x_cb) * fx.w_soil
    M_H = -(y_g - y_cb) * H_seis
    M_Hw = y_cb * fx.h_water - fx.m_water_ref0
    known = M_L + M_W + M_H + M_Hw
    other[i] = M_W + M_H + M_Hw
    # v0.1.221 (D212) -- the reinforcement's moment about this same
    # point, published by the method (its tangential part acts along the
    # chord, so only the normal part and the couples have one).
    if sup_m:
        known += sup_m
        other[i] += sup_m
    if abs(E_R) > 1e-9:
        # v0.1.222 (D221) -- ``known`` is the ANTICLOCKWISE moment of
        # every other force on the slice, and the right face pushes the
        # slice with (-E_R, -X_R), whose moment about this point is
        # -(x_R - x_c)*X_R + (y_R - y_c)*E_R. The balance is their sum
        # equal to zero, so the height takes ``-known``. It took
        # ``+known`` from v0.1.22 to v0.1.221: two equal horizontal
        # thrusts with nothing else on the slice came out at opposite
        # heights instead of collinear, the line sat on the base (with
        # Spencer on ``test_support_normal_v1137``, 5th to 95th
        # percentile of its height 0 to 3 % of the slice, against 8 to
        # 18 % balanced), and every slice missed its moment balance by
        # ``2*known``. See ``THRUST_LINE_BALANCED``.
        sign = -1.0 if THRUST_LINE_BALANCED else 1.0
        y_tR = y_cb + ((x_R - x_cb) * st.X[i + 1] + sign * known) / E_R
    else:
        # Undefined application point when E≈0 → conventional h/3.
        y_tR = s.base_y_right + (s.top_y_right - s.base_y_right) / 3.0
    st.y_thrust[i + 1] = y_tR


def _march(slist, ratios, F, kh, kv,
           envelope_stress=None, slide_sign=None, support_force=None,
           support_moment=None, support_load=None,
           zero_shear=()) -> InterSliceState:
    """Single left→right equilibrium march with the given boundary
    ratios. Returns the full state (E, X, N, S, thrust line).

    ``slide_sign`` is the sense of sliding the method solved with
    (``details["slide_sign"]``); None falls back to the soil-weight sum.

    ``support_force``, ``support_moment`` and ``support_load`` (v0.1.221,
    D212) are the reinforcement the method applied, per slice: the force
    ``[f_x, f_y]`` (+x, +y), its moment about the base midpoint and the load
    the method's stress estimate carried; None without a support.

    ``zero_shear`` (v0.1.560, D536) are the slices the method solved with
    no soil shear on the base because its strength there would have been
    negative (``details["tension_zero_strength"]``); they are marched the
    same way."""
    n = len(slist)
    st = InterSliceState()
    st.E = [0.0] * (n + 1)
    st.X = [0.0] * (n + 1)
    st.N = [0.0] * n
    st.S = [0.0] * n
    st.y_thrust = [0.0] * (n + 1)
    st.h_seismic = [0.0] * n
    st.kh, st.kv = kh, kv

    # Resisting direction: opposes the sliding the METHOD assumed.
    #
    # v0.1.214 (D173) -- read from the method, not re-guessed. The march
    # re-solves the method's own slice equations at its F and its λ, so the
    # shear has to point where the method's did; with X = 0 the N below is
    # then the ``base_normal_force`` Bishop and Janbu publish, exactly. The
    # guess below agrees with every method that derives its sense from
    # ``Σ W·sin α`` (all but the two Janbu), and Janbu derives it from
    # ``Σ w_total·tan α``, which can disagree when water stands on a steep
    # passive base (defect D112's witness). The guess stays as the fallback
    # for a result that does not carry the key.
    if slide_sign in (1.0, -1.0):
        s_dir = float(slide_sign)
    else:
        drive = sum(-s.weight * math.sin(s.base_angle) for s in slist)
        s_dir = -1.0 if drive > 0 else 1.0
    # Horizontal pseudo-force acts in the movement direction (−s_dir·t̄,
    # whose horizontal sign is −s_dir since cos α > 0).
    h_dir = -s_dir

    # Thrust starts at the base end (E=0 there).
    st.y_thrust[0] = slist[0].base_y_left
    # v0.1.222 (D221) -- per slice, the moment about its base midpoint of
    # everything but its two interslice forces, for the traversal from the
    # right end.
    other = [0.0] * n
    if support_force is not None:
        st.support_force = [list(f) if f is not None else [0.0, 0.0]
                            for f in support_force]
        st.support_moment = (list(support_moment)
                             if support_moment is not None
                             else [0.0] * n)

    for i, s in enumerate(slist):
        alpha = s.base_angle
        l = s.base_length
        u = s.pore_pressure
        # v0.1.214 (D173) -- the loads the solver applied, water included.
        fx = slice_forces(s, kh, kv)
        W_eff = fx.w_total
        H_seis = h_dir * fx.h_seismic
        st.h_seismic[i] = H_seis
        H = H_seis + fx.h_water
        # v0.1.221 (D212) -- and the reinforcement it applied.
        sup_x = sup_y = sup_m = 0.0
        if support_force is not None and support_force[i] is not None:
            sup_x, sup_y = support_force[i]
            if support_moment is not None:
                sup_m = support_moment[i]

        W_est = W_eff
        if support_load is not None and support_load[i]:
            W_est = W_eff + support_load[i]
        sigma_est = max(0.0, W_est * math.cos(alpha) - u * l) / max(l, 1e-9)
        # v0.1.213 (D84) -- the stress the method read a curved envelope at,
        # so the displayed state is built from the same straight line.
        if envelope_stress is not None and envelope_stress[i] is not None:
            sigma_est = max(0.0, envelope_stress[i])
        c_loc, tan_phi = BishopSimplified._local_c_phi(s, s.material, sigma_est)

        a = tan_phi / F
        k0 = (c_loc * l - u * l * tan_phi) / F
        if i in zero_shear:
            a = k0 = 0.0
        tx, ty = math.cos(alpha), math.sin(alpha)
        nx, ny = -ty, tx
        r_R = ratios[i + 1]

        # Linear 2x2 in (N, E_R):
        #   A1·N − E_R       + C1 = 0
        #   A2·N − r_R·E_R   + C2 = 0
        A1 = nx + s_dir * a * tx
        A2 = ny + s_dir * a * ty
        C1 = st.E[i] + H + s_dir * k0 * tx
        C2 = st.X[i] - W_eff + s_dir * k0 * ty
        if sup_x or sup_y:
            C1 += sup_x
            C2 += sup_y
        det = A2 - A1 * r_R
        if abs(det) < 1e-9:
            st.ok = False
            st.closure = math.nan
            return st
        N = (C1 * r_R - C2) / det
        E_R = (A2 * C1 - A1 * C2) / det
        S = k0 + a * N

        st.N[i] = N
        st.S[i] = s_dir * S  # signed along t
        st.E[i + 1] = E_R
        st.X[i + 1] = r_R * E_R

        _right_height(st, i, s, fx, H_seis, sup_m, other)

    st.closure = abs(st.E[n])
    st.e_max = max((abs(e) for e in st.E), default=0.0)
    if THRUST_LINE_BALANCED and n:
        _thrust_from_both_ends(st, slist, other)
    st.ok = True
    return st


def _thrust_from_both_ends(st: InterSliceState, slist, other) -> None:
    """v0.1.222 (D221) -- meet the traversal from the left end, already in
    ``st.y_thrust``, with one from the right end at the centre slice.

    The right free end carries no force (only the closure residual of the
    march, which a moment-only method leaves), so the traversal starts at
    its base, as the left one does, and each slice gives the height of its
    LEFT force from its moment balance about the base midpoint. Both
    traversals run through the centre slice ``m = n // 2``, and each of its
    two faces takes the average of the two: the balance of a slice is linear
    in the heights of its two faces, so the centre slice stays in
    equilibrium, and its two neighbours carry half of the imbalance of the
    whole mass each. See ``THRUST_LINE_BALANCED``.
    """
    n = len(slist)
    y_left = st.y_thrust
    y_right = [0.0] * (n + 1)
    y_right[n] = slist[-1].base_y_right
    m = n // 2
    for i in range(n - 1, m - 1, -1):
        s = slist[i]
        x_cb = 0.5 * (s.base_x_left + s.base_x_right)
        y_cb = 0.5 * (s.base_y_left + s.base_y_right)
        # The right face pushes the slice with (-E, -X).
        M_R = (-(s.base_x_right - x_cb) * st.X[i + 1]
               + (y_right[i + 1] - y_cb) * st.E[i + 1])
        if abs(st.E[i]) > 1e-9:
            y_right[i] = y_cb + ((s.base_x_left - x_cb) * st.X[i]
                                 + M_R + other[i]) / st.E[i]
        else:
            # Undefined application point when E≈0 → conventional h/3.
            y_right[i] = (s.base_y_left
                          + (s.top_y_left - s.base_y_left) / 3.0)
    y = list(y_left)
    for j in range(m + 2, n):
        y[j] = y_right[j]
    for j in (m, m + 1):
        if 0 < j < n:
            y[j] = 0.5 * (y_left[j] + y_right[j])
    y[n] = y_right[n]
    st.y_thrust = y


# ----------------------------------------------------------------------
#: Below this the resultant of a face has no point of application to speak
#: of: M/E with E -> 0 (kN/m).
NO_THRUST = 1e-6


def thrust_outside(slist, st: InterSliceState) -> list:
    """Per face (``n + 1``), whether the line of thrust passes outside the
    slice there: below its base or above its top (v0.1.596, D504). A face
    with no thrust, as the two free ends, is not outside: it has no line.

    WHY a face can be outside, checked in D504 on the example slope without
    supports: the traversal is right (the height of each face is the one the
    equilibrium of everything on its side of the mass gives, to rounding),
    and the forces are those of the method. Two causes:

    * tension on the face, which is one of the three ways it appears in a
      limit equilibrium solution (Duncan, Wright & Brandon 2014, p. 235),
      next to the crest where E goes through zero, with every method;
    * a method that does not balance moments. The locations of the
      interslice forces are unknowns of the complete procedures only (Table
      6.2, pp. 106-107); a force equilibrium procedure computes the forces
      "but not their locations" (p. 236), and the ones recovered here from
      the moment balance of each slice take in what the mass lacks. On that
      slope it lacks 0.04 of max(E) times the height of the mass with
      Spencer, 0.27 with Lowe-Karafiath and 0.67 with Corps of Engineers #2,
      whose line runs below the base of seven faces with a large E.
    """
    n = len(slist)
    out = [False] * (n + 1)
    for j in range(1, n):
        if abs(st.E[j]) < NO_THRUST:
            continue
        a, b = slist[j - 1], slist[j]
        lo = min(a.base_y_right, b.base_y_left)
        hi = max(a.top_y_right, b.top_y_left)
        tol = 1e-9 * max(hi - lo, 1e-9)
        out[j] = not (lo - tol <= st.y_thrust[j] <= hi + tol)
    return out


def thrust_line_pieces(slist, st: InterSliceState) -> list:
    """The line of thrust as ``(outside, [(x, y), (x, y)])``, slice by slice
    and cut where it crosses the base or the top of the slice, so that each
    piece is wholly inside the mass or wholly outside (v0.1.596, D504).
    Slices with a face that has no thrust have no piece."""
    pieces = []
    for i, s in enumerate(slist):
        if (abs(st.E[i]) < NO_THRUST or abs(st.E[i + 1]) < NO_THRUST):
            continue
        x0, x1 = s.base_x_left, s.base_x_right
        y0, y1 = st.y_thrust[i], st.y_thrust[i + 1]
        cuts = [0.0, 1.0]
        for e0, e1 in ((s.base_y_left, s.base_y_right),
                       (s.top_y_left, s.top_y_right)):
            d0, d1 = y0 - e0, y1 - e1
            if d0 * d1 < 0.0:
                cuts.append(d0 / (d0 - d1))
        cuts.sort()
        for t0, t1 in zip(cuts[:-1], cuts[1:]):
            if t1 <= t0:
                continue
            m = 0.5 * (t0 + t1)
            y = y0 + (y1 - y0) * m
            lo = s.base_y_left + (s.base_y_right - s.base_y_left) * m
            hi = s.top_y_left + (s.top_y_right - s.top_y_left) * m
            pieces.append((not (lo <= y <= hi),
                           [(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t)
                            for t in (t0, t1)]))
    return pieces


# ----------------------------------------------------------------------
@dataclass
class ForceArrow:
    """One force on a slice or on a wedge of Sarma's, where Interpret draws
    it, in model coordinates (v0.1.467, ``WedgeArrow`` until v0.1.595)."""

    name: str
    face: Optional[int]
    fx: float
    fy: float
    x: float
    y: float
    #: the force with the sign of its convention (``WedgeForce.value``);
    #: None for its magnitude
    value: Optional[float] = None
    #: whether the balance of forces has it as a term of its own: the water
    #: on the base of a slice does not, being part of the total normal N
    balance: bool = True


def sarma_wedge_forces(result: LEMResult) -> Optional[list]:
    """Every force on every wedge of a result of Sarma's method, with the
    point Interpret draws it at, or None when there is nothing to draw: a
    result of another method, one without a factor, or Sarma's method on
    vertical slices handed to it as such (no faces) (v0.1.467, D357).

    The forces are the solver's at the result's factor
    (``solver.wedge_free_bodies``, through ``wedges.to_solver`` with the
    kh, kv and sense of shear the method applied), so each wedge's list
    sums to zero. The POINTS are a convention, not part of the solution,
    which balances the forces of each wedge and not their moments: the
    vertical load, the seismic force and the horizontal external force at
    the centroid of the wedge's polygon, the base forces at the middle of
    its base, and E and X at the middle of their face.

    A spilled population is read back first (``SpilledSlices.materialize``):
    its stand-in has no vertical slices to read the sense of sliding off.
    """
    from shapely.geometry import Polygon

    from ogr_slip2d.sarma import solver as _solver
    from ogr_slip2d.sarma.wedges import Wedges, to_solver

    if (result is None or result.fos is None
            or not math.isfinite(result.fos)):
        return None
    details = result.details or {}
    if "sarma_kc" not in details:
        return None
    wedges = result.slices
    if hasattr(wedges, "materialize") and not isinstance(wedges, Wedges):
        wedges = wedges.materialize()
    if not isinstance(wedges, Wedges) or not wedges.faces:
        return None
    kh = float(details.get("kh", 0.0) or 0.0)
    kv = float(details.get("kv", 0.0) or 0.0)
    s_in = to_solver(wedges, kh, kv)
    forces = _solver.wedge_free_bodies(
        s_in.bases, s_in.faces, result.fos, kh=kh,
        slide_sign=s_in.slide_sign,
        shear_sense=details.get("sarma_shear_sense", _solver.FIXED),
        head_thrust=s_in.head_thrust)
    if forces is None:
        return None
    faces = list(wedges.faces)
    out = []
    for w, items in zip(wedges, forces):
        c = Polygon(w.polygon).centroid
        xb = 0.5 * (w.base_x_left + w.base_x_right)
        yb = w.base_y_mid
        arrows = []
        for f in items:
            if f.face is not None:
                fc = faces[f.face]
                x, y = 0.5 * (fc.x_base + fc.x_top), 0.5 * (fc.y_base + fc.y_top)
            elif f.name in ("N′", "U", "S"):
                x, y = xb, yb
            else:
                x, y = c.x, c.y
            arrows.append(ForceArrow(f.name, f.face, f.fx, f.fy, x, y,
                                     f.value))
        out.append(arrows)
    return out


def slice_forces_drawn(result: LEMResult, idx: int,
                       st: Optional[InterSliceState] = None) -> list:
    """Every force on slice ``idx`` of a method of vertical slices, with the
    point Interpret draws it at (v0.1.595, D503).

    They are the ones the march of :func:`compute_interslice_state` balances,
    so those with ``balance`` sum to zero: the weight with the vertical loads
    folded into it, the vertical and horizontal seismic forces, the ponded
    water on the top and the horizontal water forces, the reinforcement, the
    two interslice resultants, the total base normal and the mobilised shear.
    The seismic and water forces were in the balance and not in the drawing.

    With no state (``st.ok`` False) the statics of the slice alone, whose
    normal and shear carry the weight and nothing else.
    """
    if st is None:
        st = compute_interslice_state(result)
    s = list(result.slices)[idx]
    tx, ty = math.cos(s.base_angle), math.sin(s.base_angle)
    nx, ny = -ty, tx
    x_cb = 0.5 * (s.base_x_left + s.base_x_right)
    y_cb = 0.5 * (s.base_y_left + s.base_y_right)
    x_g, y_g = _quad_centroid_x(s), _quad_centroid_y(s)
    y_top = 0.5 * (s.top_y_left + s.top_y_right)
    b = max(s.width, 1e-9)
    U = getattr(s, "pore_pressure", 0.0) * s.base_length

    # In the order that opens the polygon: the left face, the loads, the
    # right face, the base. The two faces one after the other would lie on
    # each other, being nearly opposite.
    out = []
    if st.ok:
        # The left face pushes with (+E, +X), the right one with (-E, -X).
        out.append(ForceArrow("Z_L", None, st.E[idx], st.X[idx],
                              s.base_x_left, st.y_thrust[idx]))
    out.append(ForceArrow("W", None, 0.0, -s.weight, x_g, y_g))
    if st.ok:
        fx = slice_forces(s, st.kh, st.kv)
        out.append(ForceArrow("kv·W", None, 0.0, s.weight - fx.w_soil,
                              x_g, y_g))
        out.append(ForceArrow("kh·W", None, st.h_seismic[idx], 0.0,
                              x_g, y_g))
        out.append(ForceArrow("Pw", None, 0.0, fx.w_soil - fx.w_total,
                              x_cb, y_top))
        if fx.h_water:
            # at the elevation of its moment, inside the slice: the net of
            # two opposite forces can have it anywhere
            y_h = fx.m_water_ref0 / fx.h_water
            y_h = min(max(y_h, min(s.base_y_left, s.base_y_right)),
                      max(s.top_y_left, s.top_y_right))
            out.append(ForceArrow("Hw", None, fx.h_water, 0.0, x_cb, y_h))
        if st.support_force:
            T_x, T_y = st.support_force[idx]
            T_m = st.support_moment[idx] if st.support_moment else 0.0
            if T_x or T_y:
                # v0.1.221 (D212) -- on its line of action where it meets
                # the base: the point of the chord whose moment about the
                # base midpoint is the published one (the midpoint itself
                # when the force runs along the chord and only a couple is
                # left).
                cross = tx * T_y - ty * T_x
                d = (T_m / cross
                     if abs(cross) > 1e-9 * max(1.0, math.hypot(T_x, T_y))
                     else 0.0)
                out.append(ForceArrow("T", None, T_x, T_y, x_cb + d * tx,
                                      y_cb + d * ty))
        out.append(ForceArrow("Z_R", None, -st.E[idx + 1], -st.X[idx + 1],
                              s.base_x_right, st.y_thrust[idx + 1]))
        N, S = st.N[idx], st.S[idx]
    else:
        N = s.weight * math.cos(s.base_angle)
        S = s.weight * math.sin(s.base_angle)
    out.append(ForceArrow("N", None, N * nx, N * ny, x_cb, y_cb))
    out.append(ForceArrow("S", None, S * tx, S * ty, x_cb, y_cb))
    if U > 0:
        # v0.1.598 -- INTO the slice, the way N goes and Sarma's diagram
        # draws it: the pore water pushes on the base from below. It pointed
        # out of the soil. Beside N, on the chord of the base.
        d = 0.15 * b
        out.append(ForceArrow("U", None, U * nx, U * ny, x_cb - d,
                              y_cb - d * math.tan(s.base_angle),
                              balance=False))
    return out


# ----------------------------------------------------------------------
#: What the sum of the interslice forces may leave on the far free end, of
#: the largest of them: where the iteration of the method stopped.
END_LEFT = 0.05
#: Why a result of a method that resolves the interslice forces shows none,
#: in English (the window translates it).
NOT_RECOVERED = "the interslice forces could not be recovered"


def _sum_from_the_left(result, details, slices, kh=None, kv=None):
    """``(E, X)`` on the faces, or None when the result does not carry the
    forces on its bases or they do not balance over the whole mass."""
    found = _method_forces(result, details, slices, kh, kv)
    return None if found is None else found[:2]


def _method_forces(result, details, slices, kh=None, kv=None):
    """``(E, X, left)``: the normal and tangential force on the n + 1 faces
    that the equilibrium of the slices to their left leaves, from the normal
    and the strength the method published on the bases and the loads it
    applied; ``left`` is the E the sum ends with on the far free end, which
    carries none. None when the result does not carry those forces, or when
    what is left is more than ``END_LEFT`` of the largest.

    A sum, with nothing to solve and so nothing to solve differently. Out of
    ``slice_data`` (spec 012, RF-1) in v0.1.648, for the slice panel, the line
    of thrust and the free body to have one source (D569).
    """
    n = len(slices)
    normals = list(getattr(result, "base_normal_force", None) or [])
    strengths = list(getattr(result, "base_shear_strength", None) or [])
    support = details.get("support_force") or [None] * n
    sense, fos = details.get("slide_sign"), equilibrium_fos(result)
    if (not n or len(normals) != n or len(strengths) != n
            or len(support) != n or sense not in (1.0, -1.0) or not fos):
        return None
    kh = float(details.get("kh") or 0.0) if kh is None else kh
    kv = float(details.get("kv") or 0.0) if kv is None else kv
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
    left = e[-1]
    largest = max(math.hypot(a, b) for a, b in zip(e[:-1], x[:-1]))
    if not math.hypot(e[-1], x[-1]) <= END_LEFT * largest:
        return None
    e[-1] = x[-1] = 0.0
    return e, x, left


def _method_state(result, details, slist, kh, kv) -> InterSliceState:
    """The state of a method that resolved the interslice forces: ITS forces,
    and the heights the moments of each slice give them (v0.1.648, D569)."""
    st = InterSliceState(kh=kh, kv=kv)
    found = _method_forces(result, details, slist, kh, kv)
    if found is None:
        st.reason = NOT_RECOVERED
        return st
    n = len(slist)
    sense, fos = details["slide_sign"], equilibrium_fos(result)
    st.E, st.X, left = found
    st.N = [float(v) for v in result.base_normal_force]
    st.S = [sense * v / fos for v in result.base_shear_strength]
    sup_f = _per_slice_list(details, "support_force", n)
    sup_m = _per_slice_list(details, "support_moment", n) or [0.0] * n
    if sup_f is not None:
        st.support_force = [list(f) if f is not None else [0.0, 0.0]
                            for f in sup_f]
        st.support_moment = list(sup_m)
    st.y_thrust = [0.0] * (n + 1)
    st.y_thrust[0] = slist[0].base_y_left
    other = [0.0] * n
    for i, s in enumerate(slist):
        fx = slice_forces(s, kh, kv)
        h_seismic = -sense * fx.h_seismic
        st.h_seismic.append(h_seismic)
        _right_height(st, i, s, fx, h_seismic,
                      sup_m[i] if sup_f is not None else 0.0, other)
    st.closure = abs(left)
    st.e_max = max(abs(e) for e in st.E)
    if THRUST_LINE_BALANCED:
        _thrust_from_both_ends(st, slist, other)
    st.ok = True
    return st


# ----------------------------------------------------------------------
def compute_interslice_state(result: LEMResult,
                             kh: float | None = None,
                             kv: float | None = None) -> InterSliceState:
    """Interslice forces E/X, base N/S and line of thrust for a
    converged LEM result.

    A method that RESOLVES the interslice forces (it publishes
    ``details["boundary_ratios"]``) gets its own: the sum, face by face, of
    the base forces it published, which is what the slice panel shows
    (v0.1.648, D569). Where they do not balance over the whole mass there is
    no state, and ``reason`` says it: another state that does balance is not
    the method's. Until then its slices were solved again here, trying both
    signs of the ratios and then scaling them until E closed at the far end;
    that closure has several roots, and with Janbu's generalized method on
    problem 59 of the bank's manual 02 the first face got E = -15841 kN/m
    where the method has 1075.

    The others (Bishop, Ordinary, the simplified Janbu) assume those forces
    away: the march below gives what their own equations leave on each face,
    with no interslice shear, and ``closure`` what is missing at the end.

    ``kh``/``kv`` default to the coefficients the method APPLIED,
    ``details["kh"]`` and ``details["kv"]`` (v0.1.214, D173): the loads of
    the march must be the solver's, and a caller that has no project to
    read them from is exactly the one that marched without them.
    """
    st = InterSliceState()
    if (result is None or not result.slices or result.fos is None
            or not math.isfinite(result.fos)):
        return st
    # v0.1.464 (D357) -- Sarma's method: this march assumes vertical faces
    # with E horizontal and X from ``boundary_ratios`` (0 without them), and
    # would draw a state the method did not solve, on wedges or on vertical
    # faces with strength alike. The method publishes its own face forces
    # (``details["sarma_face_thrusts"]``); Interpret draws them in v0.1.467.
    if "sarma_kc" in (result.details or {}) or getattr(
            result.slices, "wedge_fields", None) is not None:
        return st
    details = result.details or {}
    if kh is None:
        kh = float(details.get("kh", 0.0) or 0.0)
    if kv is None:
        kv = float(details.get("kv", 0.0) or 0.0)
    slist = list(result.slices)
    if details.get("boundary_ratios"):
        return _method_state(result, details, slist, kh, kv)
    n = len(slist)
    env = result.details.get("envelope_stress") if result.details else None
    if env is not None and len(env) != n:
        env = None
    sense = details.get("slide_sign")
    if sense not in (1.0, -1.0):
        sense = None
    # v0.1.220 (D211) -- the F the method's state was solved at, which is
    # the reported one for every method but Janbu Corrected.
    F = equilibrium_fos(result)
    # v0.1.221 (D212) -- the reinforcement the method applied, as it
    # published it; the load its stress estimate carried only goes with the
    # force, so a result with one and not the other marches as before.
    sup_f = sup_m = sup_l = None
    if SUPPORT_IN_MARCH:
        sup_f = _per_slice_list(details, "support_force", n)
        if sup_f is not None:
            sup_m = _per_slice_list(details, "support_moment", n)
            sup_l = _per_slice_list(details, "sigma_support_load", n)
    # v0.1.560 (D536) -- the bases the method solved with no soil shear.
    zero_shear = frozenset(
        i for i in (details.get("tension_zero_strength") or ())
        if isinstance(i, int) and 0 <= i < n)
    return _march(slist, [0.0] * (n + 1), F, kh, kv, envelope_stress=env,
                  slide_sign=sense, support_force=sup_f,
                  support_moment=sup_m, support_load=sup_l,
                  zero_shear=zero_shear)
