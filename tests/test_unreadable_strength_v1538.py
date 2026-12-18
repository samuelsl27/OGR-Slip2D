# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
A strength nobody can read makes the surface invalid, with its own reason,
in every method (v0.1.538, D235).

Until OGR Core 0.2.18 ``local_c_phi`` read ANY shear strength that was not
finite as rigid rock, ``(1e12, 0)``: ``math.isfinite`` is False for +inf,
-inf and NaN alike. A strength model that gave NaN on the bases of a lens
was indistinguishable from Infinite Strength, and on the lens of the ficha
(the slope of ``test_supports_all_methods_v164``, c = 8, phi = 20, circle
(38, 26, 20), 25 slices, a lens [44, 49] x [6, 8.5] under 7 bases) Bishop
published 2.787e10 as a VALID factor of safety; Spencer and GLE said "all
sampled lambda diverged", and the prescribed-inclination methods "no
F-bracket", three reasons and none of them true.

Since 0.2.18 the core raises ``UnreadableStrengthError`` for NaN and -inf
(the owner's option A, 2026-12-03), and the methods turn it into an invalid
surface with ``REASON_UNREADABLE_STRENGTH`` and a message that names the
material, its model and the slices on it (``methods.base.readable_strength``
and, for the five that already had a wrapper, inside
``self_consistent_envelope``).

The anchors are identities, not captured values:

  * D56: a method never hands back a non-number as a factor of safety, and
    every invalid result says why with one of ``ALL_REASONS``;
  * +inf is still Infinite Strength, bit for bit: Bishop on the lens gives
    the same 2.787e10 the ficha measured with 0.1.231 and 0.1.485, before
    any of this existed, and the error is never raised for it;
  * Mohr-Coulomb on the lens is the ficha's 1.5511, which neither version
    touches.

Sarma's method is solved with the faces given their c and phi: with the
faces read from the materials it refuses the lens before reading any base
(``sarma_refused``, "the face crosses a material that is not Mohr-Coulomb"),
which is a true reason and is left as it is.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from test_supports_all_methods_v164 import _circle, _project  # noqa: E402

LENS = ((44, 6), (49, 6), (49, 8.5), (44, 8.5))
N_SLICES = 25
#: The ficha's figures (0.1.231, re-measured with 0.1.485): Bishop on the
#: lens with Infinite Strength, and with Mohr-Coulomb c = 8, phi = 20.
BISHOP_INFINITE = 2.787e10
BISHOP_MC = 1.5511


def _models():
    from ogr_core.materials.strength_model import StrengthModel

    # Not registered: registering would leak into the registry (rule 5).
    class NaNModel(StrengthModel):
        MODEL_ID = "probe_nan_d235"
        DISPLAY_NAME = "NaN (probe)"

        def shear_strength(self, s):
            return float("nan")

    class MinusInfModel(StrengthModel):
        MODEL_ID = "probe_minus_inf_d235"
        DISPLAY_NAME = "-inf (probe)"

        def shear_strength(self, s):
            return -math.inf

    return NaNModel, MinusInfModel


def _lens_project(strength):
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.materials import Material

    p = _project(None)
    p.support_types, p.supports = [], []
    pl = Polyline(vertices=[Vertex(*v) for v in LENS], closed=True)
    pl.ensure_ccw()
    p.add_boundary(Boundary(polyline=pl, btype=BoundaryType.MATERIAL))
    lens = Material(name="lens", unit_weight=18.0, strength=strength)
    p.materials.append(lens)
    p.invalidate_regions_cache()
    assert p.assign_material_at(46.5, 7.0, lens.id)
    return p


_CACHE: dict = {}


def _case(kind):
    """``(project, slices)`` of the lens with ``kind`` in it, built once."""
    if kind not in _CACHE:
        from ogr_core.materials import MohrCoulomb
        from ogr_core.materials.builtin_models import InfiniteStrength
        from ogr_slip2d.slicer import slice_surface
        nan_model, minus_inf_model = _models()
        strength = {"nan": nan_model, "-inf": minus_inf_model,
                    "inf": InfiniteStrength,
                    "mc": lambda: MohrCoulomb(cohesion=8,
                                              friction_angle=20)}[kind]()
        p = _lens_project(strength)
        _CACHE[kind] = (p, slice_surface(p, _circle(), num_slices=N_SLICES))
    return _CACHE[kind]


def _method(mid):
    from ogr_slip2d.methods.base import method_registry
    if mid == "sarma":
        from ogr_slip2d.methods.sarma import SarmaNonVertical
        return SarmaNonVertical(face_strength=(8.0, 20.0))
    return method_registry()[mid]()


def _solve(mid, kind):
    p, sl = _case(kind)
    return _method(mid).compute_fos(p, _circle(), sl)


def _ten():
    from ogr_slip2d.methods.base import method_registry
    ids = sorted(method_registry())
    # v0.1.586 (D501): eleven with Janbu Generalized
    assert len(ids) == 11 and "sarma" in ids, ids
    return ids


def _lens_slices():
    p, sl = _case("nan")
    return [s.index + 1 for s in sl if s.material.name == "lens"]


# ======================================================================
class TestEveryMethodSaysSo:
    def test_nan_is_an_invalid_surface_with_its_reason(self):
        from ogr_slip2d import messages as msg
        from ogr_slip2d.methods.base import (ALL_REASONS,
                                             REASON_UNREADABLE_STRENGTH)
        assert REASON_UNREADABLE_STRENGTH in ALL_REASONS
        bad = []
        for mid in _ten():
            r = _solve(mid, "nan")
            if (r.fos is not None or r.is_valid
                    or r.reason != REASON_UNREADABLE_STRENGTH
                    or r.message_code != msg.UNREADABLE_STRENGTH):
                bad.append((mid, r.fos, r.reason, r.error_message[:60]))
        assert bad == [], bad

    def test_minus_infinity_too(self):
        from ogr_slip2d.methods.base import REASON_UNREADABLE_STRENGTH
        for mid in ("bishop_simplified", "spencer", "ordinary_fellenius"):
            r = _solve(mid, "-inf")
            assert r.fos is None and r.reason == REASON_UNREADABLE_STRENGTH
            assert r.message_args["tau"] == "-inf"

    def test_the_message_names_material_model_and_slices(self):
        r = _solve("bishop_simplified", "nan")
        args = r.message_args
        assert args["material"] == "lens"
        assert args["model"] == "probe_nan_d235"
        assert args["tau"] == "nan"
        assert math.isfinite(args["sigma_n"])
        nums = _lens_slices()
        assert len(nums) == 7, nums     # the ficha's 7 bases in the lens
        assert nums == list(range(nums[0], nums[-1] + 1))
        assert args["slices"] == "%d–%d" % (nums[0], nums[-1])
        assert "'lens'" in r.error_message and args["slices"] in \
            r.error_message

    def test_a_sarma_wedge_names_its_vertical_slices(self):
        r = _solve("sarma", "nan")
        assert r.message_args["slices"] == "%d–%d" % (_lens_slices()[0],
                                                      _lens_slices()[-1])


class TestWhatDoesNotMove:
    def test_infinite_strength_is_still_rigid_rock(self):
        r = _solve("bishop_simplified", "inf")
        assert r.is_valid
        assert abs(r.fos - BISHOP_INFINITE) / BISHOP_INFINITE < 1e-3

    def test_mohr_coulomb_is_the_fichas_number(self):
        r = _solve("bishop_simplified", "mc")
        assert r.is_valid and round(r.fos, 4) == BISHOP_MC

    def test_every_method_solves_the_mohr_coulomb_lens(self):
        bad = [mid for mid in _ten() if not _solve(mid, "mc").is_valid]
        assert bad == [], bad

    def test_sarma_with_the_faces_from_the_materials_refuses_first(self):
        """The face strength is read before any base, and a face crossing
        a model that is not Mohr-Coulomb is refused, as before: true, and
        not this reason."""
        from ogr_slip2d.methods.base import REASON_SARMA_REFUSED
        from ogr_slip2d.methods.sarma import SarmaNonVertical
        p, sl = _case("nan")
        r = SarmaNonVertical().compute_fos(p, _circle(), sl)
        assert r.reason == REASON_SARMA_REFUSED


class TestTheSearchCarriesOn:
    def test_the_search_door_returns_it(self):
        from ogr_slip2d.methods.base import REASON_UNREADABLE_STRENGTH
        from ogr_slip2d.methods.bishop import BishopSimplified
        from ogr_slip2d.search import GridSearch
        p, _sl = _case("nan")
        g = GridSearch(method=BishopSimplified(), num_slices=N_SLICES)
        r = g.evaluate_circle(p, _circle())
        assert r is not None and r.reason == REASON_UNREADABLE_STRENGTH

    def test_the_export_code_is_any_other_rejection(self):
        """-101, not -111: nothing failed to converge."""
        from ogr_slip2d.interpretation import ERROR_OTHER, error_code
        assert error_code(_solve("spencer", "nan")) == ERROR_OTHER


class TestTheReaderSeesItInSpanish:
    def test_engine_and_core_messages_translate(self):
        from ogr_core.materials.messages import (STRENGTH_MESSAGES,
                                                 UNREADABLE_STRENGTH)
        from ogr_core.materials.strength_model import (
            UnreadableStrengthError)
        from ogr_gui import core_messages
        from ogr_gui.i18n import current_language, set_language
        r = _solve("bishop_simplified", "nan")
        lens = next(s.material for s in r.slices if s.material.name == "lens")
        exc = UnreadableStrengthError(lens, "probe_nan_d235", 12.5,
                                      float("nan"))
        assert exc.code == UNREADABLE_STRENGTH
        assert UNREADABLE_STRENGTH in STRENGTH_MESSAGES
        before = current_language()
        set_language("es")
        try:
            said = core_messages.text(r.message_code, r.message_args,
                                      r.error_message)
            core = core_messages.text(exc.code, exc.values, str(exc))
        finally:
            set_language(before)
        assert said.startswith("No se puede leer la resistencia"), said
        assert "probe_nan_d235" in said and "dovelas" in said
        assert core.startswith("No se puede leer la resistencia"), core
