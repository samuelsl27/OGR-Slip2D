# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
Rapid drawdown: Lowe-Karafiath, Duncan-Wright-Wong, the Corps of
Engineers two-stage procedure, and the effective-stress B-bar model.

When a reservoir is emptied faster than the embankment can drain, a
low-permeability zone keeps the pore pressures of the full-reservoir state
while losing the stabilising weight of the water. The three procedures
here all answer the same question — what shear strength does that soil
actually have afterwards — and differ only in how they get it.

    Stage 1   Full reservoir, EFFECTIVE stresses. Gives, per slice, the
              consolidation state the soil reached:
                  σ'_fc = N' / Δl                                    (2)
                  τ_fc  = (c' + σ'_fc·tan φ') / FS₁                  (3)
              τ_fc is the MOBILISED shear, not the strength: it follows
              from the definition of the factor of safety, τ = s / FS.
              Since v0.1.212 (D202) the pass has to have CONVERGED: one
              that stopped short is not a consolidation state, and the
              surface is refused with that pass's reason.

    Stage 2   Drawn-down level. Each undrained slice gets an undrained
              strength interpolated between the two physical extremes,
              and is analysed in total stresses (c = τ_ff, φ = 0, u = 0).

    Stage 3   The drained cap. If the DRAINED strength at the
              post-drawdown effective stress is smaller than the undrained
              one, the drained value is used instead and the analysis is
              rerun. An undrained strength above the drained one can only
              be sustained by negative pore pressures, which cavitation or
              partial drainage may not allow. Duncan-Wright-Wong call this
              their third stage; Lowe-Karafiath and the Corps skip it.
              Since v0.1.70 it is iterated to a fixed point rather than
              applied once, because the cap and the stresses it is read
              at depend on each other — see ``CAP_RELAXATION``. Since
              v0.1.588 it reads the EFFECTIVE stress after the drawdown
              (``DRAINED_CAP_EFFECTIVE``).

So what actually separates the three is one thing each:

    Lowe-Karafiath ....... K_c = 1 envelope interpolated by K_c, no cap
    Duncan-Wright-Wong ... the same, capped
    Corps of Engineers ... min(R, S) at the consolidation stress, no cap

The Corps' composite envelope is read at the stage-1 stress since v0.1.589
(``CORPS_1970_COMPOSITE``); from v0.1.69 to v0.1.588 its S half was the
drained cap at the stresses after the drawdown, which is not the source's
procedure.

Because the cap can only ever lower a strength, ``FS_DWW ≤ FS_LK`` holds
for every model by construction — which is why the two share one function
and a flag here instead of being two parallel implementations. A property
test pins it.

The fourth procedure, B-bar, is not multi-stage: it is a single
effective-stress analysis at the drawn-down level in which the undrained
materials carry the pore pressure of the initial state, less whatever
Skempton's coefficient lets them shed as the water load comes off:

    Δu = B̄ · Δσ_v,   Δσ_v = −γ_w·(h_ponded,initial − h_ponded,final)

Δσ_v is the weight of the PONDED COLUMN removed above the point, capped
by the ground surface — not the gap between the two water surfaces. The
difference is the whole slope face, where the ground stands between the
two levels, and that is exactly where the critical surface runs.

Sign and level conventions
--------------------------
The **water table is the INITIAL (full reservoir) level and the drawdown
line is the FINAL, lower one**, following the reference and the published
cases (Pilarcitos 72 → 37 ft, Morgenstern 100 → 50 ft, Appendix G
103 → 24 ft). Until v0.1.69 the B-bar model demanded the opposite and
three further defects cancelled against it, so that at B̄ = 1 the
"drawdown" factor of safety came out equal to the one from before the
drawdown. All four procedures now ask
``ogr_core.hydraulic.drawdown_levels`` which line is which.

References:
    Corps of Engineers (1970). *Stability of Earth and Rock Fill Dams*,
        EM 1110-2-1902.
    Corps of Engineers (2003). *Slope Stability*, EM 1110-2-1902,
        Appendix G: Procedures and Examples for Rapid Drawdown.
    Duncan, J. M., Wright, S. G. y Wong, K. S. (1990). "Slope Stability
        during Rapid Drawdown". H. Bolton Seed Memorial Symposium,
        vol. 2, pp. 253-272.
    Lowe, J. y Karafiath, L. (1960). "Stability of Earth Dams upon
        Drawdown". 1st PanAmerican Conf. on Soil Mechanics and Foundation
        Engineering, Mexico D.F., vol. 2, pp. 537-552.
    Morgenstern, N. (1963). "Stability charts for earth slopes during
        rapid drawdown". Géotechnique 13(2), pp. 121-131. The published
        case the B-bar model is validated against.
    Skempton, A. W. (1954). "The pore-pressure coefficients A and B".
        Géotechnique 4(4), pp. 143-147.
    Wright, S. G. y Duncan, J. M. (1987). *An Examination of Slope
        Stability Computation Procedures for Sudden Drawdown*. Misc.
        Paper GL-87-25, USACE WES.

Author: Samuel Sáez López
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field, fields
from typing import Optional

from ogr_core.geometry import Vertex
from ogr_core.hydraulic.drawdown_levels import (
    drawdown_line_is_inverted,
    level_project,
)
from ogr_core.hydraulic.ponded_water import ponded_depth_at
from ogr_core.hydraulic.pore_pressure import pore_pressure_at
from ogr_core.materials import Material
from ogr_core.materials.drawdown_envelopes import (
    Kc1Envelope,
    REnvelope,
    composite_strength,
)
from ogr_core.messages import nested

from . import messages as msg

# The three procedures, as stored in ``GroundwaterSettings``.
DWW = "duncan_wright"
LOWE_KARAFIATH = "lowe_karafiath"
CORPS_2 = "corps_2"
B_BAR = "b_bar"

MULTISTAGE_METHODS = (DWW, LOWE_KARAFIATH, CORPS_2)

# v0.1.70 — the drained cap is a fixed point, not a single substitution.
# Capping a slice lowers the factor of safety, which moves the base
# normals, which moves the cap; applied once, the answer depends on where
# you happened to stop. Undamped the iteration oscillates, so it is
# under-relaxed. The measurement that licenses the whole thing is not the
# speed but that **the fixed point does not depend on the relaxation**,
# which is what makes the converged value a property of the model:
#
#     omega   Appendix G Corps    Appendix G DWW    Pilarcitos Corps
#     1.00    1.3493 (18 passes)  1.4455 (16)       0.8656 (40, unconverged)
#     0.70    1.3494  (9)         1.4456  (8)       0.8658  (6)
#     0.50    1.3495 (12)         1.4457 (11)       0.8658  (4)
#     0.35    1.3496 (16)         1.4458 (14)       0.8658  (5)
#
# v0.1.71 — that table is why the default was 0.70, and it was the wrong
# reading, because every column of it is the CRITICAL surface. Over the
# whole Pilarcitos grid (729 candidates, 185 valid) the picture inverts:
#
#     omega   DWW passes  stuck   Corps passes  stuck   critical FoS
#     0.70       515        8         613       12      1.0847 / 0.8383
#     0.50       365        0         381        0      1.0847 / 0.8383
#     0.35       453        0         441        1      1.0847 / 0.8383
#
# 0.50 wins on every axis — no surface left unconverged, the same
# critical factors of safety, and 29-38 % less work, because a surface
# that never converges burns the whole budget every time. Note it is NOT
# monotone: 0.35 puts one back. A fixed relaxation is therefore fragile
# by construction, which is why the loop also HALVES it whenever the
# factor of safety reverses direction between passes — a period-2 cycle
# is the failure mode, and halving is what breaks it.
CAP_RELAXATION = 0.50
CAP_RELAXATION_MIN = 0.05    # below this, damping is not the problem
CAP_TOL = 1e-4               # on the factor of safety, between passes
CAP_MAX_PASSES = 20


#: v0.1.210 (D112b) -- the ``details`` keys that every stage-2 and stage-3
#: pass of ONE surface shares, and so the only ones that may travel when no
#: pass produced the reported factor (the cycling drained cap reports the
#: centre of its cycle). The two signs are functions of the slice geometry,
#: the ponded water and kv, and ``_undrained_slices`` changes the material, u
#: and the suction cohesion only; Janbu's sum, sign(sum w_total*tan a), does
#: not see any of those. The two seismic coefficients are the project's, the
#: same in every pass (``kh`` joined in v0.1.214, D173, for the interslice
#: march of the interpretation). Per-slice keys are NOT here on purpose: no
#: pass solved the centre, so no pass's per-slice numbers belong beside it
#: (since v0.1.211 the checks judge the two horns themselves; see D200 in
#: ``MultiStageDrawdownMethod.compute_fos``).
PASS_INVARIANT_KEYS = ("slide_sign", "m_alpha_sign", "kh", "kv")


#: v0.1.247 (D230) -- the rapid drawdown of a Generalized Anisotropic slice
#: is the drawdown of the material its range links: the «Undrained
#: Behaviour» switch, the R or Kc = 1 envelope, the c' and phi' they are
#: read with, and the B-bar of the B-bar procedure (:func:`_drawdown_material`).
#:
#: Until v0.1.246 they were the parent's, the material of the region, so a
#: Generalized parent marked undrained refused every surface ("needs a
#: linear effective envelope") and an undrained child was drained. The
#: reference's «use the parent parameters» option leaves out "rapid
#: drawdown and multi-stage seismic settings", which are the child's
#: whichever way it is set. A range with no link has no material, and the
#: parent stands for it. Off, the v0.1.246 behaviour. No model of the
#: verification bank has a Generalized Anisotropic material.
GA_CHILD_DRAWDOWN = True


def _drawdown_material(project, slice_):
    """The material whose rapid-drawdown parameters ``slice_`` reads: the
    material its Generalized Anisotropic range links, or its own (v0.1.247,
    D230; see ``GA_CHILD_DRAWDOWN``)."""
    mat = slice_.material
    if not GA_CHILD_DRAWDOWN:
        return mat
    from .slicer import _linked_child
    child = _linked_child(project, mat, slice_.base_angle)
    return child if child is not None else mat


#: v0.1.247 (D233) -- the stage-1 state of a base whose material has no
#: linear effective envelope is the strength the stage-1 pass computed with
#: there, tau_fc = s(sigma'_fc)/F1 (:func:`_stage1_own_tau`).
#:
#: Until v0.1.246 ``_stage1_state`` turned the refusal of ``_effective_c_phi``
#: into c' = phi' = 0 without a word: tau_fc = 0, so K1 = 1 for whatever
#: undrained base of stage 2 read it. A material boundary is a mandatory
#: slice cut in both stages (v0.1.66), so an undrained base only ever read a
#: stage-1 base of its own, linear, material, and the zero decided nothing:
#: 0 of 27 configurations of the Appendix G slope with a Power Curve beside
#: the undrained shell. The drawdown of a Generalized Anisotropic slice
#: being its linked material's (``GA_CHILD_DRAWDOWN``) opened a way: the two
#: slicings put the bases of one abscissa on the two sides of a range
#: limit, and a range with no link stands for the parent, which has no
#: linear envelope. Measured on the Appendix G slope with the limit swept
#: by half degrees: 44 of 726 cases moved, up to +0.30 % (Lowe-Karafiath)
#: and +0.25 % (Duncan-Wright-Wong), the unsafe side. Duncan, Wright &
#: Brandon (2014), Eq. 9.3: tau_fc is the shear stress on the failure plane
#: at consolidation, the strength mobilised by the stage-1 solution, which
#: is what this reads for any model. Off, the v0.1.246 zero.
STAGE1_OWN_STRENGTH = True


class RapidDrawdownError(RuntimeError):
    """A modelling error the user has to resolve, not a numerical hiccup.

    v0.1.333 (D314) -- ``code`` and ``values`` are the message's code in
    ``ogr_slip2d.messages`` and what went into it, so the surface it leaves
    invalid can be explained in the reader's language. Empty on a refusal
    raised with a sentence only (the run-level ones, D335).
    """

    def __init__(self, message: str = "", *, code: str = "",
                 values: Optional[dict] = None) -> None:
        super().__init__(message)
        self.code = code
        self.values = dict(values or {})


def _refusal(code: str, **values) -> RapidDrawdownError:
    """A :class:`RapidDrawdownError` for ``code``, its sentence written from
    the catalogue so the code and the words cannot disagree."""
    return RapidDrawdownError(msg.text(code, **values), code=code,
                              values=values)


def _failure_of(exc) -> dict:
    """The ``LEMResult`` keywords of a refused or failed surface: the
    exception's sentence, and its code and values when it has them."""
    return {"error_message": str(exc),
            "message_code": getattr(exc, "code", "") or "",
            "message_args": dict(getattr(exc, "values", None) or {})}


class DrawdownStageFailed(RapidDrawdownError):
    """A stage whose method produced no factor of safety (v0.1.211, D194).

    Not a condition of the procedure but a failure of the calculation, so it
    carries the pass that failed: :class:`MultiStageDrawdownMethod` reports
    that pass's own ``reason`` (an m-alpha collapse, an active support
    beyond the driving moment, no lambda root) instead of "the procedure
    does not apply", which is what every stage without a factor used to
    say. A subclass of :class:`RapidDrawdownError` so that a caller that
    already refuses a drawdown on that error keeps doing so.
    """

    def __init__(self, stage: int, result,
                 cap_pass: Optional[int] = None) -> None:
        self.stage = stage
        self.result = result
        self.cap_pass = cap_pass
        # v0.1.333 (D314) -- the reason is the failed pass's own message,
        # carried whole (code and values) inside this one.
        why = msg.error_of(result)
        if cap_pass is None:
            code, values = msg.DRAWDOWN_STAGE_FAILED, {"stage": stage,
                                                       "why": why}
        else:
            code, values = msg.DRAWDOWN_STAGE_FAILED_CAP, {
                "stage": stage, "cap_pass": cap_pass, "why": why}
        super().__init__(msg.text(code, **values), code=code, values=values)


class DrawdownStageUnconverged(DrawdownStageFailed):
    """A stage whose method returned a factor it did NOT converge to
    (v0.1.212, D202).

    Only stage 1 raises it, for a reason the other two stages do not share:
    stage 1 FIXES the consolidation state, sigma'_fc and tau_fc = s / FS1 on
    every slice (``_stage1_state``), and stage 2 builds its undrained
    strengths from it. Stages 2 and 3 are solved, not fixed, and since D112b
    the one that produced the factor carries its own ``converged`` into the
    surface; a stage 2 that does not converge only seeds the drained cap
    and is not compared with it (D203, v0.1.484). A pass that did not
    converge is where its solver stopped -- the last iterate of an iteration
    that ran out of passes, or the sampled F of smallest residual of the
    prescribed-inclination family -- and not a state of the slope.

    A subclass of :class:`DrawdownStageFailed` because what
    :class:`MultiStageDrawdownMethod` has to say is the same: the surface is
    invalid, in the words of the pass that failed. The message says that
    pass HAD a number, and which, because "produced no factor" would be
    false here.
    """

    def __init__(self, stage: int, result) -> None:
        self.stage = stage
        self.result = result
        self.cap_pass = None
        values = {"stage": stage, "factor": result.fos,
                  "why": msg.error_of(result)}
        RapidDrawdownError.__init__(
            self, msg.text(msg.DRAWDOWN_STAGE_UNCONVERGED, **values),
            code=msg.DRAWDOWN_STAGE_UNCONVERGED, values=values)


@dataclass
class DrawdownResult:
    """Outcome of a multi-stage run, with the intermediate stages kept.

    The stages are returned rather than discarded because the whole point
    of the procedure is that stage 1 conditions stage 2: a factor of
    safety that cannot be traced back to the consolidation state it came
    from is not auditable.
    """

    fos: float
    method: str
    fos_stage1: float
    # v0.1.484 (D203) -- None when the stage-2 pass did not converge: it is
    # then where its solver stopped, not a factor of stage 2, and the number
    # it stopped at is ``stage2_unconverged_fos``.
    fos_stage2: Optional[float]
    fos_stage3: Optional[float] = None
    n_undrained_slices: int = 0
    n_stage3_switched: int = 0
    # v0.1.70 — how many passes the drained cap needed to settle.
    n_cap_passes: int = 0
    # v0.1.71 — and whether it actually settled. False means the factor
    # of safety above is the CENTRE of a cycle the cap never left, not a
    # converged value; ``cap_min_m_alpha`` then carries the diagnostic,
    # because the slice that cycles is always one with a small m-alpha.
    cap_converged: bool = True
    cap_min_m_alpha: Optional[float] = None
    note: str = ""
    # v0.1.107 - the LEMResult the reported factor of safety came from, so
    # the per-slice columns can travel with it. It carries its own slicing
    # too, which is the point: stage 2 is sliced at the DRAWN-DOWN level
    # and has a cut stage 1 does not, so pairing stage-1 slices with a
    # stage-2 normal would silently match up different places on the
    # surface - the same trap ``_stage1_state`` documents.
    #
    # None when no single solve produced the reported factor: a drained
    # cap that never settled is reported at the CENTRE of its cycle, which
    # is not a state any pass computed. Publishing the last iterate's
    # forces beside that number would be worse than publishing none.
    final_result: object = None
    # v0.1.210 (D112b) -- what the wrapper may still say when there is no
    # ``final_result``: the ``PASS_INVARIANT_KEYS`` of the passes, and the
    # two passes whose factors the reported centre averages. A centre is
    # admitted only if both of its horns were; with no per-slice columns in
    # either, on purpose (see ``final_result``). v0.1.211 (D200): the horns
    # are also what the post-analysis checks judge in that branch.
    invariant_details: dict = field(default_factory=dict)
    cycle_horns: tuple = ()
    # v0.1.212 (D202) -- the stage-1 pass itself, so that the wrapper can say
    # what its own method said about it: a stage 1 declared inadmissible
    # (Spencer and GLE with the inter-slice thrust relaxed) makes the answer
    # inadmissible. Kept whole for the reason the docstring gives: stage 1
    # conditions everything after it.
    stage1_result: object = None
    # v0.1.484 (D203) -- whether the stage-2 pass converged, and the factor
    # it stopped at when it did not (None when it did). An unconverged
    # stage 2 only seeds the drained cap: it is never compared with stage 3.
    stage2_converged: bool = True
    stage2_unconverged_fos: Optional[float] = None


# ----------------------------------------------------------------------
def _invariant_details(result) -> dict:
    """The ``PASS_INVARIANT_KEYS`` a pass published, and nothing else."""
    details = getattr(result, "details", None) or {}
    return {k: details[k] for k in PASS_INVARIANT_KEYS if k in details}


def _effective_c_phi(material) -> tuple[float, float]:
    """Effective c' and φ' of a material, in kPa and degrees.

    Only a linear effective envelope makes sense here: the procedure
    overwrites c and φ per slice, so a curved envelope (power, Hoek-Brown)
    would be silently replaced by a straight line rather than honoured.
    Refused explicitly instead.
    """
    strength = getattr(material, "strength", None)
    params = getattr(strength, "params", None) or {}
    mid = getattr(strength, "MODEL_ID", "")
    if mid == "mohr_coulomb":
        return (float(params.get("cohesion", 0.0)),
                float(params.get("friction_angle", 0.0)))
    if mid == "undrained":
        return float(params.get("cohesion", 0.0)), 0.0
    raise _refusal(msg.DRAWDOWN_CURVED_ENVELOPE,
                   material=getattr(material, "name", "?"), model=mid)


def _kc1_of(material, phi_eff_deg: float) -> Kc1Envelope:
    env = getattr(material, "drawdown_envelope", None)
    if isinstance(env, Kc1Envelope):
        return env
    if isinstance(env, REnvelope):
        return env.to_kc1(phi_eff_deg)
    raise _refusal(msg.DRAWDOWN_NO_ENVELOPE,
                   material=getattr(material, "name", "?"))


def _r_of(material, phi_eff_deg: float) -> REnvelope:
    env = getattr(material, "drawdown_envelope", None)
    if isinstance(env, REnvelope):
        return env
    if isinstance(env, Kc1Envelope):
        return env.to_r(phi_eff_deg)
    raise _refusal(msg.DRAWDOWN_NO_ENVELOPE,
                   material=getattr(material, "name", "?"))


# ----------------------------------------------------------------------
def undrained_strength_dww(
    sigma_fc: float,
    tau_fc: float,
    c_eff: float,
    phi_eff_deg: float,
    kc1: Kc1Envelope,
) -> float:
    """Anisotropically-consolidated undrained strength τ_ff of a slice.

    Interpolates linearly in K_c between the two physical extremes,
    both evaluated at the SAME σ'_fc::

        τ_ff|Kc=1  = d + σ'_fc·tan ψ            (IC-U tests, lower bound)
        τ_ff|Kc=Kf = c' + σ'_fc·tan φ'          (drained, upper bound)

        τ_ff = [ (K_f − K_1)·τ_ff|Kc=1 + (K_1 − 1)·τ_ff|Kc=Kf ]
               / (K_f − 1)                                        (5)

    The upper bound is the DRAINED envelope because at K_c = K_f failure
    happens during consolidation itself, so σ'_ff = σ'_fc and τ_fc = τ_ff.

    K_1 is the slice's own consolidation stress ratio and K_f the one that
    would cause failure while consolidating::

        K_1 = [σ'_fc + τ_fc·(sin φ' + 1)/cos φ']
              / [σ'_fc + τ_fc·(sin φ' − 1)/cos φ']                 (4)
        K_f = [(σ'_fc + c'·cos φ')·(1 + sin φ')]
              / [(σ'_fc − c'·cos φ')·(1 − sin φ')]                 (6)

    Where the interpolation is ill-conditioned the fallback is the LOWER
    of the two bounds — never a silent zero, and never an extrapolation.
    """
    phi = math.radians(phi_eff_deg)
    cos_p, sin_p = math.cos(phi), math.sin(phi)
    tau_kc1 = kc1.strength_at(sigma_fc)
    tau_kf = c_eff + max(0.0, sigma_fc) * math.tan(phi)
    floor = min(tau_kc1, tau_kf)

    if abs(cos_p) < 1e-9:
        return max(0.0, floor)

    # (7) and (8): the minor principal stresses of the two states. Zero is
    # excluded as well as negatives — it is the denominator of K_1, and a
    # NaN swallowed by a later max(0, ...) would leave the slice with no
    # strength at all while looking like a legitimate answer.
    s3_1 = sigma_fc + tau_fc * (sin_p - 1.0) / cos_p
    if not (s3_1 > 1e-12):
        return max(0.0, floor)
    denom_kf = (sigma_fc - c_eff * cos_p) * (1.0 - sin_p)
    if abs(denom_kf) < 1e-12:
        return max(0.0, floor)

    s1_1 = sigma_fc + tau_fc * (sin_p + 1.0) / cos_p
    k_1 = s1_1 / s3_1
    k_f = ((sigma_fc + c_eff * cos_p) * (1.0 + sin_p)) / denom_kf

    if not (math.isfinite(k_1) and math.isfinite(k_f)):
        return max(0.0, floor)
    if abs(k_f - 1.0) < 1e-9:
        return max(0.0, tau_kc1)
    # Outside [1, K_f] the formula extrapolates instead of interpolating,
    # which is what produces decreasing and eventually negative strengths.
    k_1 = min(max(k_1, 1.0), k_f)

    tau_ff = ((k_f - k_1) * tau_kc1 + (k_1 - 1.0) * tau_kf) / (k_f - 1.0)
    if not math.isfinite(tau_ff):
        return max(0.0, floor)
    return max(0.0, tau_ff)


# ----------------------------------------------------------------------
# v0.1.69 — the level projection moved to ``ogr_core.hydraulic`` so the
# B-bar model, which lives on the other side of that boundary, asks the
# same function which line is which. Kept under the old private name
# because the call sites here read better for it.
_level_project = level_project


def _stage1_own_tau(slice_, sigma_fc: float) -> float:
    """The shear strength the stage-1 pass computed with on ``slice_``'s
    base, at ``sigma_fc`` (v0.1.247, D233; see ``STAGE1_OWN_STRENGTH``).

    Read as the solvers read it: through the base's context when the model
    needs one (a Generalized Anisotropic material reads the range of the
    base's angle). A model that cannot answer raises: the pass that just
    converged on the same base did not, and a strength nobody computed is
    not put in its place.
    """
    from ogr_core.materials.strength_model import SliceContext
    strength = slice_.material.strength
    if getattr(strength, "needs_context", False):
        return strength.shear_strength_ctx(
            sigma_fc, SliceContext.from_slice(slice_, sigma_fc))
    return strength.shear_strength(sigma_fc)


def _stage1_state(project, surface, slices, result):
    """(σ'_fc, τ_fc) sampled along the surface, from the stage-1 solution.

    Returned as a list of ``(x_left, x_right, σ'_fc, τ_fc)`` rather than
    indexed by slice, because the stage-2 slicing is NOT the same: since
    v0.1.66 the water table is a mandatory slice cut, and the two stages
    have different water tables by construction. Matching by slice index
    would quietly pair up slices from different places on the surface.

    v0.1.108 — a short list of normals is REFUSED and not truncated. Until
    v0.1.107 only Bishop and Fellenius filled the column, so this loop hit
    its ``break`` on the first pass with every other method, returned an
    empty state, and the two-stage procedure degraded into re-solving
    stage 1 at the lower reservoir — no undrained strength on any slice, no
    message. Measured on the Appendix G circle: Spencer reported 2.0773
    where the published answer is 1.347, +54 % and on the unsafe side. The
    silence is what made it survive fifty versions, so what is guarded here
    is not the arithmetic but the degradation: a tenth method that forgets
    the column has to fail loudly rather than quietly analyse something
    else.

    v0.1.212 (D202) — only ever called with a CONVERGED stage-1 pass.
    ``rapid_drawdown_fos`` refuses an unconverged one before this runs: its
    normals come from where the solver stopped, and ``fs1`` below would be
    the top of a sampling grid as readily as a factor of safety.

    v0.1.216 (D197) — the normal read here is the method's OWN, for the
    Ordinary Method too. The stage-1 state is a pair (sigma'_fc, tau_fc) of
    ONE equilibrium solution: Duncan, Wright & Brandon (2014) write it
    either as tau_fc = (c' + sigma'_fc*tan(phi'))/F, Eq. 9.3, or as the
    mobilised shear S/l of the same solution, Eq. 9.4, with sigma'_fc =
    N/l - u from the total normal on the base, Eq. 9.2. The two agree only
    if N is the normal the method built its resistance from. The Ordinary
    Method builds it from N' = W*cos(a) - u*l*cos^2(a) (EM 1110-2-1902,
    Eq. C-12; Duncan, Wright & Brandon, Eq. 6.59), so its total normal is
    N' + u*l. Until v0.1.215 it published the uncorrected W*cos(a), and
    this line turned it into the C-13 form both sources warn "can lead to
    unrealistically low or negative stresses": on the given circle of
    Appendix G the Ordinary Method's drawdown factor came out 1.1456 (Corps
    two stage) and 1.1098 (Duncan-Wright) where its own normal gives 1.2357
    and 1.2799 (published, by other methods, 1.35 and 1.44).
    """
    normals = list(getattr(result, "base_normal_force", ()) or ())
    if len(normals) < len(slices.slices):
        raise _refusal(msg.DRAWDOWN_STAGE1_NORMALS,
                       method=getattr(result, "method_id", "?"),
                       count=len(normals), slices=len(slices.slices))
    # v0.1.220 (D211) -- the F of the solution the normals belong to, which
    # is the reported one for every method but Janbu Corrected.
    from .checks import equilibrium_fos
    fs1 = equilibrium_fos(result)
    out = []
    for i, s in enumerate(slices.slices):
        l = max(s.base_length, 1e-9)
        n_eff = normals[i] - s.pore_pressure * l          # (2)
        sigma_fc = max(0.0, n_eff) / l
        mat = _drawdown_material(project, s)
        try:
            c_eff, phi_eff = _effective_c_phi(mat)
        except RapidDrawdownError:
            if STAGE1_OWN_STRENGTH:
                # v0.1.247 (D233) -- the strength this base was solved
                # with, not a zero. See ``STAGE1_OWN_STRENGTH``.
                out.append((s.base_x_left, s.base_x_right, sigma_fc,
                            _stage1_own_tau(s, sigma_fc) / fs1))
                continue
            c_eff, phi_eff = 0.0, 0.0
        tau_fc = (c_eff + sigma_fc * math.tan(math.radians(phi_eff))) / fs1
        out.append((s.base_x_left, s.base_x_right, sigma_fc, tau_fc))
    return out


def _sample_state(state, x: float):
    """The stage-1 consolidation state at abscissa ``x``."""
    if not state:
        return None
    for x0, x1, sigma, tau in state:
        if x0 <= x <= x1:
            return sigma, tau
    # Outside the stage-1 extent: the surface daylights differently at the
    # two levels. Take the nearest end rather than inventing a state.
    if x < state[0][0]:
        return state[0][2], state[0][3]
    return state[-1][2], state[-1][3]


#: The ``id`` a new :class:`Material` gets (a fresh ``uuid4``), for a
#: stage-2 material copied from another rather than constructed (v0.1.395).
_NEW_MATERIAL_ID = next(f.default_factory for f in fields(Material)
                        if f.name == "id")


#: v0.1.583 (D544) -- after a rapid drawdown the soil between the two
#: levels is still SATURATED: the drawdown is rapid precisely because it
#: leaves the soil no time to drain, and it does not dry it either. So the
#: slices weigh, in stage 2 and in the drained cap, what they weighed at the
#: full reservoir. USACE EM 1110-2-1902 (2003), Appendix G, step 3(a) of the
#: Corps' worked example (p. G-13): "the slice weight is calculated using
#: the total unit weights after drawdown. In this example, the soil is
#: assumed to be saturated before and after drawdown. Thus the total unit
#: weights and the weights of the slices are the same as for the first
#: stage." The reference does exactly that: the slice weights of its final
#: stage are, slice by slice, OGR's stage-1 weights (bank 099_1 and 099_3,
#: ``_auditoria/P11d/d544_dovelas.log``). Until v0.1.582 stage 2 sliced the
#: drawn-down project, whose water table had moved down, and weighed the
#: soil between the levels with its natural unit weight: 4.5 and 4.9 %
#: lighter there. The pore pressures, the ponded load and the mandatory cuts
#: are still those of the drawn-down level; only the weight is the initial
#: one. Measured on the reference's circles: see the changelog of v0.1.583.
#: A module switch, read at call time.
STAGE2_SATURATED_WEIGHTS = True


#: v0.1.588 (D544) -- the drained strength of the cap is read at the
#: EFFECTIVE normal stress after the drawdown, sigma'_d = N/l - u, with N the
#: normal of the last stage-2/3 pass and u the pore pressure of the
#: drawn-down level once steady seepage is re-established: USACE EM
#: 1110-2-1902 (2003), Appendix G, G-3d, Eqs. G-13 and G-14 ("an approximate
#: value of the drained effective stress ... is computed by subtracting the
#: pore water pressure from the total stress"); Duncan, Wright & Wong (1990).
#: Until v0.1.587 the cap read N/l, the TOTAL stress (the undrained slices
#: of stage 2 carry u = 0, so N is total), although ``composite_strength``
#: was documented as taking the post-drawdown effective stress: the drained
#: strength came out high wherever the drawn-down level stays above the base,
#: and the cap bit too little. Measured on the reference's circles of the
#: bank: problem 096 (Appendix G, Bishop) +1.55 -> -0.01 %, 097_3 -1.17 ->
#: -1.36 %, 098_3 unchanged. ``sl2``'s own pore pressure is that level's:
#: ``_undrained_slices`` zeroes it only on the copies it hands the method.
#: A module switch, read at call time.
DRAINED_CAP_EFFECTIVE = True


#: v0.1.589 (D544) -- the Corps of Engineers' 1970 procedure as its source
#: states it: the second-stage strength of an undrained slice is the
#: COMPOSITE envelope, the lower of the R and S envelopes, read at the
#: effective consolidation stress sigma'_fc of the first stage, and there is
#: no third stage. USACE EM 1110-2-1902 (2003), Appendix G, G-2b(2): "Shear
#: strengths are determined for the second-stage computations using the
#: effective normal stress calculated for the first stage (from Equation
#: G-1) and the composite envelope"; G-2 ("two complete sets of stability
#: calculations"); worked example G-5(2)(c)-(d) and Figure G-8 (the two
#: envelopes cross at sigma_i = 4.13 ksf; below it c' and phi' give the
#: strength). The drained check after the drawdown is the improvement of
#: Duncan, Wright & Wong (1990), G-3d, and belongs to that procedure only.
#:
#: From v0.1.69 to v0.1.588 the Corps read the R envelope alone at sigma'_fc
#: and capped it with the drained strength after the drawdown. That was
#: chosen so that Bishop on the given circle of Appendix G would reproduce
#: the 1.35 the appendix publishes, but that 1.35 is the Modified Swedish
#: method with total side forces at the embankment's 19.4 degrees (G-8,
#: example 1), and the appendix itself explains why the two do not agree:
#: the 1970 procedure "under-estimates undrained shear strength", and the
#: Modified Swedish method with inclined total side forces "overestimates
#: factor of safety as compared with ... Simplified Bishop or the Spencer
#: Method"; "these effects nearly balance out for this particular
#: embankment" (G-8). With the composite envelope:
#:
#:     Appendix G, given circle, 50 slices      v0.1.588   composite
#:     Corps #1 at 19.4 deg, total forces        1.4403     1.3347 (pub. 1.35)
#:     Bishop / Spencer / GLE                    ~1.350     1.219 / 1.229 / 1.223
#:
#: and on the reference's circles of the bank, slice by slice the strength
#: of each base is the reference's (problem 095, the toe slice: 80.7 against
#: 79.5 kPa, where the cap left 1.1): 095 +7.22 -> -0.31 %, 099_1 +1.84 ->
#: +0.13 %, 097_1 +1.52 -> +1.13 %, 098_1 +0.56 -> +0.93 %. A module
#: switch, read at call time; off, the v0.1.588 behaviour.
CORPS_1970_COMPOSITE = True


def _weights_at_initial_level(p1, p2, slices) -> None:
    """Give the drawn-down ``slices`` the weight their columns have at the
    INITIAL level (``p1``), in place: the column of each slice is weighed
    with both water tables (``_column_weight``, the slicer's own) and the
    difference added to ``weight`` and ``soil_weight``. Surcharges and line
    loads, already in ``weight``, do not depend on the level."""
    from ogr_core.loads.overburden import _column_weight
    from .slicer import _ground_surface_from_external, _mean_polyline_y

    ext = p2.external_boundary()
    ground = _ground_surface_from_external(ext) if ext is not None else None
    for s in slices.slices:
        xl, xr = s.base_x_left, s.base_x_right
        dx = xr - xl
        if dx <= 0.0:
            continue
        top = _mean_polyline_y(ground, xl, xr) if ground is not None else None
        if top is None:
            top = s.top_y_mid
        w1, _ = _column_weight(p1, s.x_centre, s.base_y_mid, top, dx)
        w2, _ = _column_weight(p2, s.x_centre, s.base_y_mid, top, dx)
        d = w1 - w2
        if d:
            s.weight += d
            if s.soil_weight is not None:
                s.soil_weight += d

def _undrained_slices(slices, tau_by_index: dict):
    """Copy of the slices with the undrained ones in total stresses.

    ``c = τ_ff``, ``φ = 0`` and ``u = 0``: the strength is a total-stress
    one, so feeding it a pore pressure as well would subtract the water
    twice.

    v0.1.395 (V16 of the compute audit) -- the first stage-2 material of
    each base in a call is constructed, as before; the next ones are
    shallow copies of it with their own ``Undrained`` (constructed) and
    their own id, the one the constructor would draw. Every other field is
    one the constructor sets from the same base or a default, and none is
    mutable (``Material`` has no default factory but ``id``, no
    ``__post_init__`` and no ``__slots__``: a test guards that), so each
    copy is field for field, in the same order, the material the
    constructor gives. Bank 097 built 2.41 million of them, 23.5 s of 173,
    one base per call: the constructor assigns its 26 fields through a
    Python ``__setattr__``.
    """
    from ogr_core.materials.builtin_models import Undrained

    out = copy.copy(slices)
    out.slices = []
    firsts: dict = {}           # id(base) -> (base, its first material)
    for i, s in enumerate(slices.slices):
        if i not in tau_by_index:
            out.slices.append(s)
            continue
        s2 = copy.copy(s)
        base = s.material
        first = firsts.get(id(base))
        if first is None or first[0] is not base:
            s2.material = Material(
                name=f"{getattr(base, 'name', 'soil')} (stage 2)",
                strength=Undrained(cohesion=tau_by_index[i]),
                unit_weight=getattr(base, "unit_weight", 20.0),
                sat_unit_weight=getattr(base, "sat_unit_weight", 21.0),
                use_sat_unit_weight=getattr(base, "use_sat_unit_weight",
                                            False),
            )
            firsts[id(base)] = (base, s2.material)
        else:
            mat = copy.copy(first[1])
            mat.strength = Undrained(cohesion=tau_by_index[i])
            mat.id = _NEW_MATERIAL_ID()
            s2.material = mat
        s2.pore_pressure = 0.0
        s2.raw_pore_pressure = 0.0
        s2.suction_cohesion = 0.0
        s2.excess_pore_pressure = None
        out.slices.append(s2)
    return out


# ----------------------------------------------------------------------
def rapid_drawdown_fos(
    project,
    surface,
    method,
    *,
    num_slices: int = 25,
    procedure: str = DWW,
) -> DrawdownResult:
    """Factor of safety after a rapid drawdown, by the chosen procedure.

    ``procedure`` is one of :data:`MULTISTAGE_METHODS`. Lowe-Karafiath and
    Duncan-Wright-Wong run the same code with ``drained_cap`` on or off,
    which is what makes ``FS_DWW ≤ FS_LK`` structural rather than hopeful.

    The Corps took that cap too from v0.1.69 to v0.1.588; since v0.1.589
    it reads its composite envelope at the consolidation stress and has no
    third stage (``CORPS_1970_COMPOSITE``), so what separates the three is
    one thing each:

        Lowe-Karafiath ... K_c = 1 envelope interpolated by K_c, no cap
        Duncan-W-Wong .... the same, capped by the drained strength
        Corps of Eng. .... min(R, S) at sigma'_fc, no cap

    v0.1.211 (D194) -- a pass of ANY stage whose method returns no factor
    (``fos=None``: m-alpha collapsed, an active support beyond the driving
    moment, no lambda root) raises :class:`DrawdownStageFailed`, and the
    surface comes back invalid with that pass's reason. The drained cap used
    to test ``math.isfinite(r3.fos)``, which raises a TypeError on None
    (a factor has been None since D56, v0.1.152), and nothing caught it: one
    such surface ended the whole search. Stopping the cap at the last pass
    that did have a factor was the alternative, and it is not taken on
    purpose: the cap only ever LOWERS the strength (``cur[i] <= tau_ff``
    below), so a pass before the one that failed is an upper bound on the
    capped factor -- the unsafe side -- and reporting it would be reporting
    a factor the procedure did not reach. Stages 1 and 2 follow the same
    rule, because "the procedure does not apply" (``RapidDrawdownError``)
    is for its preconditions -- a slope unstable before the drawdown, an
    envelope it cannot carry, a surface it cannot slice -- and a method that
    fails to produce a number is a different statement.

    v0.1.212 (D202) -- and stage 1 is held to the rule the other two already
    follow. Until now it was asked for a factor and for FS1 >= 1 and nothing
    else, although it is the one stage that FIXES state: sigma'_fc and
    tau_fc = s / FS1 on every slice, from which stage 2 builds its undrained
    strengths. Stages 2 and 3 are solved rather than fixed, and since D112b
    the pass that produced the factor carries its own verdict into the
    surface; stage 1 never produces the factor, so its verdict was always
    dropped. Two rules, both the owner's decision:

    * A stage-1 pass that did NOT converge raises
      :class:`DrawdownStageUnconverged`, and the surface comes back invalid
      with that pass's own reason. Measured on the Appendix G section of
      EM 1110-2-1902, circle (69, 110, 89.159): Corps of Engineers #1 and #2
      cannot bracket it at the full reservoir and hand back F1 = 5.0, the
      top of their own sampling grid; with tau_fc = s / 5.0 the surface came
      back VALID at 1.7093, where Bishop and Spencer, which converge on the
      same circle at F1 ~= 1.85, give 1.947. That error has no fixed sign:
      tau_fc is inversely proportional to FS1, so a fallback BELOW the true
      FS1 raises the undrained strength instead. It is checked before the
      FS1 >= 1 precondition on purpose, because an unconverged factor says
      nothing about the slope: an unconverged FS1 < 1 is a failed
      calculation, not a slope unstable before the drawdown. Keeping the
      surface with a note was the alternative, and it is not taken: the
      factor it would keep is built from a state no pass solved.
    * A stage-1 pass that converged but that its OWN method declared
      inadmissible (Spencer and GLE with the inter-slice thrust relaxed) is
      kept, and ``stage1_result`` lets :class:`MultiStageDrawdownMethod`
      make the answer inadmissible with a note, at the same factor. Here the
      state WAS solved, and the verdict is its method's, carried as an
      ordinary analysis carries it.

    v0.1.484 (D203) -- a stage-2 pass that did NOT converge only SEEDS the
    drained cap. Its factor is not a factor of stage 2 -- for the
    prescribed-inclination family it is 5.0, the top of the F grid it
    samples (``REASON_NO_FORCE_BRACKET``) -- so it is kept out of the
    ``fos_stage3 < fos_stage2`` comparison, ``fos_stage2`` is None and the
    number it stopped at is ``stage2_unconverged_fos``. The answer is then
    the cap's own, with the verdict of the pass that produced it (D112b):
    valid when a capped pass converged, invalid when the cap could not bite
    (the answer would be the unconverged pass itself) or its passes did not
    converge either. Two measurements on the bank's problems 095-098, the
    owner's decision (2026-11-23) between invalidating the surface, this,
    and keeping it with a note:

    * The fixed point does not depend on the seed. On the critical circle
      of problem 096 (Corps of Engineers #1 and #2, Lowe-Karafiath), the cap
      seeded with the unconverged normals, with Bishop's converged ones,
      with those of a stage 2 solved on an F grid extended to 20, and with
      its own scaled by 0.8 and 1.2 lands within 9e-6 of itself, under
      ``CAP_TOL``, in the same 16 passes.
    * The comparison it skips could not have gone the other way. The root
      of an unbracketed stage 2 lies outside the sampled range, and on the
      bank it lies ABOVE it (1061 of 1149 such passes converge between 5.0
      and 20 on the extended grid; 6.40, 6.41 and 6.19 on that circle), so
      a capped pass that converged inside the range is below it.

    Of 1193 unconverged stage-2 passes with a factor in the sixteen searches
    of 095-098, none moved a minimum or a count of valid surfaces: the 530
    valid ones keep their factor, and the 663 where the reserve "won" were
    already invalid and stay so, on the verdict of their own capped pass.
    Invalidating them instead would have raised three minima of 096 by 3.5
    to 5.3 %, for factors the cap does solve.

    v0.1.525 (D448) -- a base that runs along a contact between two
    materials reads the material ABOVE it, in both stages (and in B-bar's
    single slicing), and that is a decision, not a source. Outside rapid
    drawdown the slicer gives such a base the weaker of the two
    (``slicer.BASE_ON_CONTACT``, D447): c' + sigma' tan phi' at its static
    Fellenius stress, with the water of the level being sliced. Here that
    rule compares the wrong strengths, because stage 2 does not compute
    with c', phi' but with the drawdown envelope at the stage-1
    consolidation stress, so it can pick the material that is the
    STRONGER in what stage 2 computes with. The sources only say that the
    strength is the one of the soil at the centre of the base (EM
    1110-2-1902, Eq. C-12), that slice boundaries go where the surface
    crosses a contact (Duncan, Wright & Brandon 2014, 14.5.2), and that in
    a drawdown whether a slice drains is decided by the soil its base lies
    in (EM 1110-2-1902, G-2b): none of them covers a base ALONG a contact,
    and the material immediately above is given only for a boundary nothing
    lies below. No case of the verification bank has a drawdown base on a
    contact (problem 098, five materials: 0 of 3039 slicings of its search
    read another material with the weaker rule).

    Measured on the two-layer slope of ``test_base_on_contact_v1462``
    (Spencer, 40 slices, 25 of them on the contact), the factor of each
    candidate against this rule (a):

    ===============================  ======  =========  =======
    rule (stage 1 / stage 2)          B-bar   DWW = LK   Corps 2
    ===============================  ======  =========  =======
    (b) weaker in 1, same in 2       -0.002    +1.356    +3.124
    (c) weaker by each stage's own   -1.292    -0.032    -0.027
    (d) weaker (D447) in both        -0.002    +4.747    +8.127
    ===============================  ======  =========  =======

    (percent; "Lower" reads 7 and 14 of the 25 bases with the weaker rule
    at the full and the drawn-down level, 0 with this one). (c) compares
    the drawdown envelopes in stage 2 and the drained strength at B-bar's
    own pore pressure in B-bar; on this slope it reads the material above
    on all 25 bases of stage 2, so this rule agreeing with it here is the
    slope's, not a property of the rule. (d) moves the factor to the
    unsafe side, and with no published case none of (b)-(d) could be
    validated against anything external (owner's decision, 2026-11-28).
    """
    from .slicer import slice_surface

    if procedure not in MULTISTAGE_METHODS:
        raise _refusal(msg.DRAWDOWN_UNKNOWN_PROCEDURE, procedure=procedure)
    corps = (procedure == CORPS_2)
    # v0.1.589 (D544) -- the Corps' 1970 procedure has two stages and no
    # drained cap: see ``CORPS_1970_COMPOSITE``.
    drained_cap = procedure == DWW or (corps and not CORPS_1970_COMPOSITE)

    # ---- Stage 1: full reservoir, effective stresses -----------------
    p1 = _level_project(project, use_drawdown=False)
    # v0.1.462 (D447) -- a base along a contact keeps the material ABOVE
    # here, as before v0.1.462. The weaker of the two is decided with the
    # drained c', phi' and the water of the level being sliced, so the two
    # stages decide differently on the same base. v0.1.525 (D448): kept as
    # a decision, with the candidates measured, in the docstring (the "14 to
    # 25 %" of the review of v0.1.462 is not reproduced: +4.7 % and +8.1 %
    # on the slope of the test, and its script was not archived).
    sl1 = slice_surface(p1, surface, num_slices=num_slices,
                        base_on_contact="above")
    if sl1 is None:
        raise _refusal(msg.DRAWDOWN_UNSLICEABLE_INITIAL)
    r1 = method.compute_fos(p1, surface, sl1)
    if r1.fos is None:
        raise DrawdownStageFailed(1, r1)
    # v0.1.212 (D202) -- BEFORE the two checks below, which are claims about
    # the slope that an unconverged factor cannot support. See the docstring.
    if not r1.converged:
        raise DrawdownStageUnconverged(1, r1)
    if not r1.fos > 0.0:
        raise _refusal(msg.DRAWDOWN_STAGE1_UNUSABLE)
    if r1.fos < 1.0:
        # The procedure assumes the slope was stable BEFORE the drawdown.
        # With FS1 < 1 the consolidation state sits above the failure
        # envelope, K_1 comes out greater than K_f and equation (5) stops
        # interpolating and starts extrapolating — giving strengths that
        # fall and eventually go negative. In an automatic search that
        # hands victory to surfaces with a fictitious FoS near zero.
        raise _refusal(msg.DRAWDOWN_STAGE1_UNSTABLE, factor=r1.fos)

    state = _stage1_state(project, surface, sl1, r1)

    # ---- Stage 2: drawn-down level, undrained strengths --------------
    p2 = _level_project(project, use_drawdown=True)
    sl2 = slice_surface(p2, surface, num_slices=num_slices,
                        base_on_contact="above")   # as stage 1 (D447)
    if sl2 is None:
        raise _refusal(msg.DRAWDOWN_UNSLICEABLE_DRAWN_DOWN)
    if STAGE2_SATURATED_WEIGHTS:
        # v0.1.583 (D544) -- still saturated: see the switch.
        _weights_at_initial_level(p1, p2, sl2)

    tau_by_index: dict = {}
    # v0.1.395 (V16 of the compute audit) -- the c', phi' of each undrained
    # slice, which every pass of the drained cap read again with the same
    # call on the same slice of the same project (bank 097: 2.85 million
    # times, 7 s of 173).
    c_phi_by_index: dict = {}
    for i, s in enumerate(sl2.slices):
        mat = _drawdown_material(p2, s)
        if not getattr(mat, "undrained_behaviour", False):
            continue          # freely draining: keeps c', phi' and its u
        sampled = _sample_state(state, s.x_centre)
        if sampled is None:
            continue
        sigma_fc, tau_fc = sampled
        c_eff, phi_eff = _effective_c_phi(mat)
        c_phi_by_index[i] = (c_eff, phi_eff)
        if corps:
            # Corps 1970: the R envelope read at the effective
            # consolidation stress, and since v0.1.589 (D544) capped by
            # the S envelope at that SAME stress, the composite envelope
            # of the source (see ``CORPS_1970_COMPOSITE``). Before, the
            # other half was the drained cap below, at the stresses after
            # the drawdown.
            tau_ff = _r_of(mat, phi_eff).strength_at(sigma_fc)
            if CORPS_1970_COMPOSITE:
                tau_ff = composite_strength(tau_ff, sigma_fc, c_eff, phi_eff)
        else:
            tau_ff = undrained_strength_dww(
                sigma_fc, tau_fc, c_eff, phi_eff,
                _kc1_of(mat, phi_eff))
        tau_by_index[i] = max(0.0, tau_ff)

    sl2u = _undrained_slices(sl2, tau_by_index)
    r2 = method.compute_fos(p2, surface, sl2u)
    if r2.fos is None:
        raise DrawdownStageFailed(2, r2)
    # v0.1.484 (D203) -- an unconverged stage 2 is a seed, not a factor of
    # stage 2: see the docstring. Without a cap to solve it, the answer is
    # that pass and its own verdict makes the surface invalid (D112b).
    stage2_converged = bool(r2.converged)

    res = DrawdownResult(
        fos=r2.fos, method=procedure, fos_stage1=r1.fos,
        fos_stage2=r2.fos if stage2_converged else None,
        n_undrained_slices=len(tau_by_index),
        final_result=r2,
        invariant_details=_invariant_details(r2),
        stage1_result=r1,
        stage2_converged=stage2_converged,
        stage2_unconverged_fos=None if stage2_converged else r2.fos,
    )
    if not drained_cap or not tau_by_index:
        return res

    # ---- The drained cap: DWW's third stage, and the other half of the
    #      Corps' composite envelope. Iterated to a fixed point, because
    #      capping a strength lowers the factor of safety, which moves the
    #      base normals, which moves the cap. See CAP_RELAXATION.
    cur = dict(tau_by_index)
    omega = CAP_RELAXATION      # local: a hard surface must not leak into
                                # the next one through a module constant
    prev_fos = r2.fos
    prev_delta = None
    last = r2
    horn = None                 # the capped pass before ``last`` (D112b)
    recent: list[float] = []    # factors of safety of the CAPPED passes
    passes = 0
    converged = False
    for _ in range(CAP_MAX_PASSES):
        normals2 = list(getattr(last, "base_normal_force", ()) or ())
        # v0.1.108 — same refusal as ``_stage1_state``, and for the same
        # reason: a slice with no normal used to keep its uncapped strength
        # silently, so the drained cap simply did not apply to it. The
        # stage-1 guard already catches every method that omits the column,
        # so reaching this is a NEW way of losing it.
        if len(normals2) < len(sl2.slices):
            raise _refusal(msg.DRAWDOWN_CAP_NORMALS,
                           method=getattr(last, "method_id", "?"),
                           count=len(normals2), slices=len(sl2.slices))
        nxt: dict = {}
        for i, tau_ff in tau_by_index.items():
            l = max(sl2.slices[i].base_length, 1e-9)
            sigma_d = max(0.0, normals2[i]) / l               # (9)
            if DRAINED_CAP_EFFECTIVE:
                # v0.1.588 (D544) -- minus the pore pressure AFTER the
                # drawdown: see the switch.
                sigma_d -= sl2.slices[i].pore_pressure
            c_eff, phi_eff = c_phi_by_index[i]
            # The cap is always taken against the ORIGINAL undrained
            # strength, never against the already-capped value: feeding
            # the capped one back would let it ratchet down without a
            # floor instead of settling on min(undrained, drained).
            target = composite_strength(                      # (10)
                tau_ff, sigma_d, c_eff, phi_eff)
            nxt[i] = (1.0 - omega) * cur[i] + omega * target
        if all(abs(nxt[i] - cur[i]) < 1e-12 for i in nxt):
            # Nothing moved, so re-solving would return the same factor
            # of safety. On the first pass this is the surface where the
            # cap never bites at all, and it must cost no extra solve —
            # that was the whole of the pre-v0.1.70 fast path.
            converged = True
            break
        cur = nxt
        r3 = method.compute_fos(p2, surface, _undrained_slices(sl2, cur))
        if r3.fos is None:
            raise DrawdownStageFailed(3, r3, cap_pass=passes + 1)
        horn = last
        last = r3
        recent.append(r3.fos)
        passes += 1
        delta = r3.fos - prev_fos
        if abs(delta) < CAP_TOL:
            converged = True
            break
        # v0.1.71 — a reversal is the signature of the period-2 cycle
        # that used to leave surfaces unconverged. Halving on each
        # reversal collapses it; a fixed relaxation only works until a
        # model crosses whatever threshold that particular value sits on.
        if prev_delta is not None and delta * prev_delta < 0.0:
            omega = max(CAP_RELAXATION_MIN, 0.5 * omega)
        prev_delta = delta
        prev_fos = r3.fos

    if converged or len(recent) < 2:
        res.fos_stage3 = recent[-1] if recent else r2.fos
        # ``last`` IS the pass that produced that number, so its columns
        # belong beside it.
        res.final_result = last
    else:
        # v0.1.71 — NEVER the last iterate on its own. If the cap is
        # still cycling, the last iterate is one horn of the cycle and
        # the answer would depend on the parity of CAP_MAX_PASSES: the
        # same surface gave 1.2486 at 19 passes and 1.2547 at 20. The
        # midpoint is the cycle centre, and it does not care where the
        # budget ran out.
        res.fos_stage3 = 0.5 * (recent[-1] + recent[-2])
        # No pass computed the midpoint, so there are no per-slice forces
        # that go with it. Reported without them rather than with somebody
        # else's.
        res.final_result = None
        # v0.1.210 (D112b) -- but the two passes the centre averages are
        # kept, so that the wrapper can say whether both were admissible,
        # and so are the keys every pass shares.
        res.cycle_horns = (horn, last)
        res.invariant_details = _invariant_details(last)
    res.n_cap_passes = passes
    res.cap_converged = converged
    if not converged:
        # Report WHY, with the diagnostic that identified the mechanism:
        # the cycling slice is always the steep one at the crest end,
        # where a small m-alpha amplifies dN/dF and closes the loop.
        # Measured on Pilarcitos, the split had no overlap — surfaces
        # that cycled had min m-alpha 0.45-0.72, ones that converged
        # 0.96-1.05. Only computed here, so the normal path pays nothing.
        from .checks import base_m_alphas

        vals = base_m_alphas(last)
        res.cap_min_m_alpha = min(vals) if vals else None
    res.n_stage3_switched = sum(
        1 for i, tau_ff in tau_by_index.items() if cur[i] < tau_ff - 1e-12)
    # Every iterate is a convex combination of the undrained strength and
    # something no larger than it, so cur[i] <= tau_by_index[i] always —
    # which is what keeps FS_DWW <= FS_LoweKarafiath structural.
    if not stage2_converged:
        # v0.1.484 (D203) -- nothing to compare with: the answer is the
        # cap's, and ``final_result`` stays the pass (or the cycle) that
        # produced it. When the cap never bit, that pass IS stage 2.
        res.fos = res.fos_stage3
    elif res.fos_stage3 < res.fos_stage2:
        res.fos = res.fos_stage3
    else:
        # Stage 2 wins, so stage 2's forces are the ones that go with the
        # answer - not stage 3's, which describe a weaker strength field.
        res.fos = res.fos_stage2
        res.final_result = r2
    return res


# ----------------------------------------------------------------------
class MultiStageDrawdownMethod:
    """A LEM method whose factor of safety is the post-drawdown one.

    The search evaluates surfaces through ``compute_fos``, so routing the
    multi-stage procedure through the same call is what makes choosing it
    in the interface actually change the number. Before this existed, the
    drawdown combo offered four entries and only B-bar computed anything.

    The slices the search hands over are ignored on purpose: the procedure
    needs the mass sliced at TWO different reservoir levels, and neither
    of them is the one the caller happened to build.
    """

    #: v0.1.108 — read by :func:`drawdown_gap`. An ATTRIBUTE and not an
    #: ``isinstance`` check, so a fourth procedure that arrives as its own
    #: wrapper class is covered by declaring it rather than by remembering
    #: to widen a tuple somewhere else.
    PERFORMS_DRAWDOWN = True

    def __init__(self, inner, procedure: str, num_slices: int = 25) -> None:
        self.inner = inner
        self.procedure = procedure
        self.num_slices = num_slices

    @property
    def METHOD_ID(self) -> str:          # noqa: N802 (protocol name)
        return getattr(self.inner, "METHOD_ID", "unknown")

    @property
    def DISPLAY_NAME(self) -> str:       # noqa: N802 (protocol name)
        return getattr(self.inner, "DISPLAY_NAME", "?")

    def compute_fos(self, project, surface, slices):
        from .methods.base import LEMResult

        try:
            res = rapid_drawdown_fos(
                project, surface, self.inner,
                num_slices=self.num_slices, procedure=self.procedure)
        except DrawdownStageFailed as exc:
            from .methods.base import (REASON_NON_PHYSICAL_FOS,
                                       REASON_NOT_CONVERGED)
            # v0.1.211 (D194) -- the calculation failed, and it says why in
            # the words of the pass that failed: its own reason, so that the
            # Invalid Surfaces report groups this surface with the same
            # failure of an ordinary analysis. The fallback is for a method
            # that returns no number and no reason, which D56 allows (only
            # the message is compulsory). The slices are that pass's, the
            # state it was asked to solve; the caller's are neither stage's.
            #
            # v0.1.212 (D202) -- a stage-1 pass that DID return a number, but
            # not a converged one, falls back on "not converged", and the
            # number it stopped at is kept in ``drawdown_stage_fos``: the
            # surface is invalid, and it can still be traced to the F1 (5.0,
            # the top of a sampling grid, on the witness) it would have been
            # built from. The D194 path is untouched: no new key, the same
            # fallback.
            inner = exc.result
            unconverged = isinstance(exc, DrawdownStageUnconverged)
            details = {"drawdown_procedure": self.procedure,
                       "drawdown_stage_failed": exc.stage}
            if unconverged:
                details["drawdown_stage_fos"] = inner.fos
            return LEMResult(
                fos=None, converged=False, iterations=0,
                method_id=self.METHOD_ID, surface=surface,
                slices=getattr(inner, "slices", None) or slices,
                **_failure_of(exc),
                reason=(getattr(inner, "reason", "")
                        or (REASON_NOT_CONVERGED if unconverged
                            else REASON_NON_PHYSICAL_FOS)),
                details=details,
            )
        except RapidDrawdownError as exc:
            from .methods.base import REASON_DRAWDOWN_NOT_APPLICABLE
            # A surface the procedure does not apply to is not a failure
            # of the run: in a search most candidates are like that. It
            # comes back invalid with the reason attached, so the Invalid
            # Surfaces report can group them.
            return LEMResult(
                fos=None, converged=False, iterations=0,
                method_id=self.METHOD_ID, surface=surface, slices=slices,
                **_failure_of(exc),
                reason=REASON_DRAWDOWN_NOT_APPLICABLE,
            )
        # v0.1.107 - the per-slice columns of the stage that produced the
        # answer, and ITS slicing with them. Until now this built a result
        # with three empty arrays and the STAGE-1 slices, so a drawdown
        # left the interpretation window blank with every method, Bishop
        # included, and ``checks.base_effective_stresses`` recomputed the
        # normal from stage-1 slices at a stage-2 factor of safety - two
        # different states in one expression.
        final = getattr(res, "final_result", None)
        # v0.1.210 (D112b) -- the wrapper says what the pass that produced
        # the answer said, and nothing it did not. Until now it built this
        # result from a literal: ``m_alpha_sign`` was dropped, so with Janbu
        # inside ``checks._denominator_sign`` fell back to Bishop's sum --
        # D112's own case, reached through the wrapper -- and ``converged``
        # was written True and ``admissible`` left at its default, so a pass
        # the inner method had itself declared inadmissible (Spencer and GLE
        # on a relaxed interslice thrust) or unconverged with a factor came
        # back admitted. The details travel WHOLE rather than by a list of
        # keys: a list is how this came about, one key at a time (``kv`` was
        # added in v0.1.191 and ``m_alpha_sign`` was not).
        #
        # When no pass produced the answer -- the cycling drained cap, whose
        # factor is the centre of its cycle -- only the keys every pass
        # shares travel (``PASS_INVARIANT_KEYS``), and the centre is admitted
        # only if both horns of the cycle were. Per-slice keys do not travel
        # there, because no pass solved the centre.
        #
        # v0.1.211 (D200) -- and the post-analysis checks judge the two
        # horns, each exactly as its pass solved it (``screen_states``), not
        # the result below. Until now they judged the CALLER's slices -- the
        # full reservoir, drained materials, phi' = 30 in problem 096 --
        # with the centre's factor: a pairing no stage computed. Judging the
        # horns is the rule D112b wrote for the inner verdict, carried to the
        # screen: the centre is admissible only if both of the states it
        # averages are. The slices published beside the centre are the last
        # horn's, the drawn-down slicing with stage-3 strengths, with no
        # forces: the caller's belong to no stage of the procedure at all.
        #
        # ``kv`` stays a literal key below. It is the vertical seismic
        # coefficient the checks load each base with (D167); when no pass
        # published it, it is the project's own, which every stage shared --
        # ``level_project`` is a shallow copy and keeps this very SeismicLoad.
        if final is not None:
            inner = dict(getattr(final, "details", None) or {})
            verdict = final
            horns = (final,)
            published = getattr(final, "slices", None) or slices
            judged = ()
        else:
            inner = dict(getattr(res, "invariant_details", None) or {})
            horns = tuple(h for h in (getattr(res, "cycle_horns", ()) or ())
                          if h is not None)
            verdict = next((h for h in horns
                            if not (h.converged and h.admissible
                                    and not h.error_message)), None)
            # The cycling branch is only reached with two capped passes
            # behind it, so there are always two horns; the fallback is
            # for a DrawdownResult built by hand.
            published = (getattr(horns[-1], "slices", None) or slices
                         if horns else slices)
            judged = horns
        kv = inner.get("kv")
        if kv is None:
            seismic = project.seismic
            kv = seismic.kv if seismic.enabled else 0.0
        kh = inner.get("kh")
        if kh is None:
            seismic = project.seismic
            kh = seismic.kh if seismic.enabled else 0.0
        if verdict is None:
            flags = dict(converged=True)
        else:
            flags = dict(
                converged=bool(verdict.converged),
                error_message=verdict.error_message or "",
                reason=verdict.reason or "",
                admissible=bool(verdict.admissible),
                admissibility_note=verdict.admissibility_note or "",
                admissibility_reason=verdict.admissibility_reason or "",
                # v0.1.333 (D314) -- and the codes of the two sentences.
                message_code=getattr(verdict, "message_code", "") or "",
                message_args=dict(getattr(verdict, "message_args", None)
                                  or {}),
                note_code=getattr(verdict, "note_code", "") or "",
                note_args=dict(getattr(verdict, "note_args", None) or {}),
            )
        # v0.1.212 (D202) -- and what stage 1's OWN method said about it. A
        # stage 1 that method declared inadmissible (Spencer and GLE with the
        # inter-slice thrust relaxed) is the consolidation state every later
        # stage stands on, so the answer is inadmissible too: same factor, a
        # note that names the stage, ahead of whatever the verdict above
        # already said. ``admissibility_reason`` is not touched, because this
        # is a method's verdict and not a post-analysis screen (D177). With an
        # admissible stage 1 -- every published case -- nothing here runs.
        stage1 = getattr(res, "stage1_result", None)
        stage1_admissible = bool(getattr(stage1, "admissible", True))
        if not stage1_admissible:
            # v0.1.333 (D314) -- the same sentence as before, written from
            # its codes: stage 1's own note (or "declared inadmissible…")
            # inside "Stage 1 (full reservoir): …", ahead of the verdict's.
            if getattr(stage1, "admissibility_note", ""):
                why = msg.note_of(stage1)
            else:
                why = nested(msg.DECLARED_INADMISSIBLE, {},
                             msg.text(msg.DECLARED_INADMISSIBLE))
            stage_note = {"why": why}
            earlier = flags.get("admissibility_note") or ""
            flags["admissible"] = False
            if earlier:
                flags.update(msg.inadmissible(
                    msg.JOIN,
                    first=nested(msg.DRAWDOWN_STAGE1_INADMISSIBLE,
                                 stage_note,
                                 msg.text(msg.DRAWDOWN_STAGE1_INADMISSIBLE,
                                          **stage_note)),
                    second=nested(flags.get("note_code", ""),
                                  flags.get("note_args"), earlier)))
            else:
                flags.update(msg.inadmissible(
                    msg.DRAWDOWN_STAGE1_INADMISSIBLE, **stage_note))
        return LEMResult(
            fos=res.fos, iterations=3 if res.fos_stage3 else 2,
            method_id=self.METHOD_ID, surface=surface,
            slices=published,
            screen_states=judged,
            base_normal_force=list(getattr(final, "base_normal_force", ())
                                   or ()),
            base_shear_force=list(getattr(final, "base_shear_force", ())
                                  or ()),
            base_shear_strength=list(
                getattr(final, "base_shear_strength", ()) or ()),
            **flags,
            details={
                **inner,
                "drawdown_procedure": res.method,
                "fos_stage1": res.fos_stage1,
                "fos_stage2": res.fos_stage2,
                "fos_stage3": res.fos_stage3,
                "undrained_slices": res.n_undrained_slices,
                "stage3_switched": res.n_stage3_switched,
                # v0.1.70 — reported so a surface whose drained cap did
                # not settle is visible rather than silently taken at
                # wherever the iteration stopped.
                "cap_passes": res.n_cap_passes,
                "cap_converged": res.cap_converged,
                "cap_min_m_alpha": res.cap_min_m_alpha,
                # v0.1.212 (D202) -- the machine-readable half of the note
                # above: ``admissibility_reason`` is for screens only.
                "stage1_admissible": stage1_admissible,
                # v0.1.484 (D203) -- ``fos_stage2`` is None when stage 2 did
                # not converge; the number it stopped at is kept here.
                "stage2_converged": res.stage2_converged,
                "stage2_unconverged_fos": res.stage2_unconverged_fos,
                "kh": kh,
                "kv": kv,
            },
        )


# ----------------------------------------------------------------------
def b_bar_pore_pressures(project, slices) -> int:
    """Overwrite the pore pressure of every undrained slice, in place.

    ``slices`` must have been built on the FINAL level — the copy that
    :func:`level_project` returns with ``use_drawdown=True`` — so that the
    ponding load, the saturated unit weights and the pore pressure of the
    freely draining materials are all the post-drawdown ones already.
    What is left is the excess the undrained materials keep::

        u = u_initial + B̄ · Δσ_v,   Δσ_v = −γ_w·(h_ini − h_fin)

    where ``h`` is the depth of ponded water standing on the ground
    ABOVE the slice, so a point under the slope face — where the ground
    lies between the two levels — sees only the column that was really
    resting on it. Returns how many slices were changed.

    Two details that are decisions, not accidents:

    * the gate is ``undrained_behaviour`` alone, not ``b_bar > 0``. With
      the coefficient as a second gate the model would be discontinuous
      at zero: B̄ = 0.001 keeps essentially the whole initial pore
      pressure while B̄ = 0 would drop to the final level, two very
      different answers either side of nothing. The checkbox says whether
      the soil can drain; B̄ says how much of the unloading its pore
      water follows.
    * the result is clamped at zero. Negative pore pressures here would
      be suction the drawdown created, and leaning on them is precisely
      what the Corps' composite envelope exists to avoid.
    """
    gamma_w = project.settings.groundwater.pore_fluid_unit_weight
    initial = level_project(project, use_drawdown=False)
    final = level_project(project, use_drawdown=True)
    n = 0
    from .slicer import water_material_of
    for s in slices.slices:
        # v0.1.247 (D230) -- whether it drains, and its B-bar, are the
        # drawdown's; the initial pore pressure is the water's.
        mat = (_drawdown_material(project, s) if s.material is not None
               else None)
        if mat is None or not getattr(mat, "undrained_behaviour", False):
            continue
        x = s.x_centre
        y_ground = s.top_y_mid
        u_ini = pore_pressure_at(
            initial, Vertex(x, s.base_y_mid), water_material_of(s),
            ground_surface_y=y_ground, weight_material=s.material)
        delta_sigma_v = -gamma_w * (ponded_depth_at(initial, x, y_ground)
                                    - ponded_depth_at(final, x, y_ground))
        u = max(0.0, u_ini + float(getattr(mat, "b_bar", 0.0))
                * delta_sigma_v)
        s.pore_pressure = u
        s.raw_pore_pressure = u
        # The unsaturated policy already ran on the final-level pressure;
        # this one is clamped non-negative, so there is no suction left
        # for it to turn into cohesion.
        s.suction_cohesion = 0.0
        # the change of pressure the drawdown made (v0.1.624)
        s.excess_pore_pressure = u - u_ini
        n += 1
    return n


class BBarDrawdownMethod:
    """A LEM method whose pore pressures are the post-drawdown B-bar ones.

    Same shape as :class:`MultiStageDrawdownMethod`, and for the same
    reason: the search evaluates surfaces through ``compute_fos``, so the
    only way for the choice made in the interface to reach the number is
    to route it through that call. Until v0.1.69 B-bar instead patched
    the pore-pressure model from inside, where neither the ground surface
    nor the ponding load is visible.
    """

    PERFORMS_DRAWDOWN = True      # see MultiStageDrawdownMethod

    def __init__(self, inner, num_slices: int = 25) -> None:
        self.inner = inner
        self.num_slices = num_slices

    @property
    def METHOD_ID(self) -> str:          # noqa: N802 (protocol name)
        return getattr(self.inner, "METHOD_ID", "unknown")

    @property
    def DISPLAY_NAME(self) -> str:       # noqa: N802 (protocol name)
        return getattr(self.inner, "DISPLAY_NAME", "?")

    def compute_fos(self, project, surface, slices):
        from .methods.base import LEMResult
        from .slicer import slice_surface

        p2 = level_project(project, use_drawdown=True)
        # v0.1.462 (D447) -- the material above on a contact, as the
        # multi-stage procedures (see ``rapid_drawdown_fos``).
        sl2 = slice_surface(p2, surface, num_slices=self.num_slices,
                            base_on_contact="above")
        if sl2 is None:
            from .methods.base import REASON_UNSLICEABLE_AT_DRAWDOWN
            return LEMResult(
                fos=None, converged=False, iterations=0,
                method_id=self.METHOD_ID, surface=surface, slices=slices,
                **msg.failure(msg.DRAWDOWN_UNSLICEABLE_DRAWN_DOWN),
                reason=REASON_UNSLICEABLE_AT_DRAWDOWN,
            )
        n = b_bar_pore_pressures(project, sl2)
        res = self.inner.compute_fos(p2, surface, sl2)
        details = dict(getattr(res, "details", None) or {})
        details["drawdown_procedure"] = B_BAR
        details["undrained_slices"] = n
        res.details = details
        return res


# ----------------------------------------------------------------------
def performs_drawdown(method) -> bool:
    """Whether ``method`` runs a rapid-drawdown procedure of its own."""
    return bool(getattr(method, "PERFORMS_DRAWDOWN", False))


def drawdown_gap(project, method) -> Optional[str]:
    """Why ``method`` would silently skip the drawdown ``project`` asks for.

    ``None`` when there is no gap: either the project asks for no drawdown,
    or the method already performs one.

    v0.1.108, anomaly A98-1. ``build_method`` is the only place that wraps
    the procedure — it says so itself — so instantiating a class out of
    ``method_registry()`` and handing it to a search returned an ordinary
    DRAINED analysis with no exception and no warning. Measured on the
    Appendix G circle with Spencer: 2.2017 by the short path against 1.3498
    by the wrapped one, +63 % and on the unsafe side. It went unnoticed
    because a plausible number came back; in verification problem 98 the
    three procedures agreed to six decimal places, which is what a
    procedure that never ran looks like.

    Stated as a question about the PAIR (project, method) rather than as a
    check inside either one, because neither alone is wrong: the method is
    a perfectly good method and the project is a perfectly good project.
    What cannot be allowed is the two of them meeting quietly.
    """
    gw = getattr(getattr(project, "settings", None), "groundwater", None)
    if gw is None or not getattr(gw, "rapid_drawdown", False):
        return None
    if performs_drawdown(method):
        return None
    from .setting_messages import DRAWDOWN_GAP, setting_note
    return setting_note(
        DRAWDOWN_GAP,
        drawdown=format(getattr(gw, "rapid_drawdown_method", "?"), ""),
        method=format(getattr(method, "METHOD_ID",
                              method.__class__.__name__), ""))


class NonVerticalDrawdownRefusal:
    """A method with non-vertical slices under a rapid drawdown (v0.1.464,
    D357): every surface is refused with ``lem.sarma_drawdown``. The
    procedures of this module rewrite the strength of vertical slices stage
    by stage, and Sarma's wedges are not that."""

    PERFORMS_DRAWDOWN = True
    NON_VERTICAL = True

    def __init__(self, inner):
        self.inner = inner

    @property
    def METHOD_ID(self):
        return self.inner.METHOD_ID

    @property
    def DISPLAY_NAME(self):
        return self.inner.DISPLAY_NAME

    def wedges_for(self, *args, **kwargs):
        return self.inner.wedges_for(*args, **kwargs)

    def compute_fos(self, project, surface, slices):
        from .methods.base import REASON_DRAWDOWN_NOT_APPLICABLE, LEMResult
        return LEMResult(fos=None, converged=False, iterations=0,
                         method_id=self.METHOD_ID, surface=surface,
                         slices=slices,
                         reason=REASON_DRAWDOWN_NOT_APPLICABLE,
                         **msg.failure(msg.SARMA_DRAWDOWN))


def wrap_for_drawdown(method, project, num_slices: int = 25):
    """Wrap ``method`` when the project asks for a rapid drawdown.

    Returns the method unchanged otherwise, so this can be applied
    unconditionally at the one place where methods are instantiated —
    which is the point: a second place that forgot to apply it would give
    a silently different answer.

    v0.1.108 — a project that asks for a drawdown it cannot run is REFUSED
    here rather than analysed. ``check_drawdown_settings`` has spelt out
    every such reason since v0.1.68, but only for callers that thought to
    ask; the interface and the CLI do, and a script does not. Since this
    function is applied at the single instantiation point, checking here
    means the refusal cannot be walked around — and neither door changes,
    because both already call ``check_analysis_settings`` first and show
    the list of problems before they ever get this far.
    """
    gw = project.settings.groundwater
    if not gw.rapid_drawdown:
        return method
    if getattr(method, "NON_VERTICAL", False):
        # v0.1.464 (D357) -- the net: the run skips Sarma under a drawdown
        # with one note, and a door that does not ask gets a refusal with
        # its code, never a drawdown on vertical slices under its name.
        return NonVerticalDrawdownRefusal(method)
    why = check_drawdown_settings(project)
    if why:
        # v0.1.350 (D335) -- the run-level refusal with its code too
        raise RapidDrawdownError(why, code=why.code, values=why.args)
    if gw.rapid_drawdown_method == B_BAR:
        return BBarDrawdownMethod(method, num_slices=num_slices)
    return MultiStageDrawdownMethod(
        method, gw.rapid_drawdown_method, num_slices=num_slices)


def check_drawdown_settings(project) -> Optional[str]:
    """Why this project cannot run a rapid drawdown, or None if it can.

    The procedures define both reservoir levels with water surfaces, so
    they are incompatible with Ru, with a pressure grid and with a
    finite-element seepage field. Checked here rather than only in the
    dialog: a project can be built by the CLI or edited by hand, and an
    analysis that quietly ignores the groundwater method the user chose
    is worse than one that refuses.
    """
    # v0.1.350 (D335) -- each refusal with its code
    from .setting_messages import (DRAWDOWN_LINE_ABOVE, DRAWDOWN_NEEDS_SURFACES,
                                   DRAWDOWN_NO_UNDRAINED, DRAWDOWN_UNKNOWN,
                                   setting_note)

    gw = project.settings.groundwater
    if not gw.rapid_drawdown:
        return None
    if gw.rapid_drawdown_method not in MULTISTAGE_METHODS + (B_BAR,):
        # v0.1.108 — this used to return None, i.e. "nothing wrong here",
        # and ``wrap_for_drawdown`` returned the method unwrapped for the
        # same condition. So a procedure name that was merely misspelt in a
        # .ogr gave a drained analysis without a word: the same silence as
        # A98-1, reached by a typo instead of by an API.
        return setting_note(
            DRAWDOWN_UNKNOWN, method=format(gw.rapid_drawdown_method, ""),
            available=", ".join(MULTISTAGE_METHODS + (B_BAR,)))
    allowed = ("water_table", "piezo_line")
    if gw.method not in allowed:
        return setting_note(DRAWDOWN_NEEDS_SURFACES,
                            method=format(gw.method, ""))
    if not any(getattr(m, "undrained_behaviour", False)
               for m in project.materials):
        return setting_note(DRAWDOWN_NO_UNDRAINED)
    # v0.1.69 — until this version the B-bar model REQUIRED this, and the
    # multi-stage ones required the opposite. Now there is one convention
    # and a line drawn on the wrong side of it is a modelling error with
    # a message, not a silent nothing.
    if drawdown_line_is_inverted(project):
        return setting_note(DRAWDOWN_LINE_ABOVE)
    return None
