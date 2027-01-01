# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
The data of one slice that a reviewer asks for (spec 012, RF-1).

INVARIANT. ``slice_data`` gives a number the method solved, or the reason
there is none, never a zero that stands for «not computed»:

* the interslice forces are those USACE prints slice by slice in the worked
  example of EM 1110-2-1902, Appendix G (Figures G-7a and G-9), and their
  angle the one the example assumes;
* they are the ones the method solved: X/E on every face is the ratio the
  method published, which the sum that gives them never reads, and Spencer's
  and GLE's own E comes back;
* what is shown closes the equilibrium of each slice, written here from its
  definition (N, the mobilised shear, E and X on both faces, the weight, the
  water and the earthquake), for the methods that solve the forces;
* the frictional and the cohesive part add up to the published strength, and
  each is Mohr-Coulomb's own;
* the pore pressure is the initial one plus Skempton's B·Δσ_v.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))


def _solve(mid, project, surface):
    from test_moment_summary_v1624 import _solve as solve
    return solve(mid, project, surface)


def _slope(**kw):
    from test_moment_summary_v1624 import _project
    return _project(**kw)


def _circle():
    from test_moment_summary_v1624 import _circle as circle
    return circle()


class TestAgainstTheManual:
    """EM 1110-2-1902, Appendix G: the published column of Z."""

    def _result(self, rows, water, fos):
        from ogr_slip2d.methods.base import LEMResult
        from ogr_slip2d.slicer import Slices
        from test_modified_swedish_v198 import EM_THETA_PRINTED, _em_slices
        slist, _h = _em_slices(rows, water)
        tan = math.tan(math.radians(EM_THETA_PRINTED))
        n = len(slist)
        if water:
            # the total normals the manual prints, and Mohr-Coulomb on them
            normals = [r[7] for r in rows]
            shears = [(r[7] - r[5] * r[4]) * math.tan(math.radians(30.0))
                      for r in rows]
        else:
            # that stage prints none: with phi = 0 the shear is c*l, and the
            # normal is what turns the resultant of each printed Z to theta
            shears = [r[3] * r[2] for r in rows]
            z = [0.0] + [r[-1] for r in rows]
            sin = math.sin(math.radians(EM_THETA_PRINTED))
            normals = [(r[0] - shears[i] / fos * math.sin(s.base_angle)
                        + (z[i + 1] - z[i]) * -sin)
                       / math.cos(s.base_angle)
                       for i, (r, s) in enumerate(zip(rows, slist))]
        return LEMResult(fos=fos, converged=True, iterations=1,
                         method_id="corps_engineers_2", surface=_circle(),
                         slices=Slices(slices=slist),
                         base_normal_force=normals,
                         base_shear_strength=shears,
                         details={"boundary_ratios": [tan] * (n + 1),
                                  "slide_sign": 1.0})

    def _column(self, rows, water, fos):
        from ogr_slip2d.slice_data import slice_data
        return slice_data(self._result(rows, water, fos))

    def _check(self, rows, water, fos, pub):
        from ogr_slip2d.slice_data import NO_FACE_FORCE
        from test_modified_swedish_v198 import EM_THETA_PRINTED
        data = self._column(rows, water, fos)
        scale = max(pub)
        rounded = 0.0
        for i, (d, z) in enumerate(zip(data[:-1], pub)):
            # what the printed columns can hide: the weight, the water and
            # the normal are whole kips and the angle a whole degree, and
            # the sum carries the half of each from slice to slice
            rounded += 1.5 + rows[i][0] * math.radians(0.5)
            assert abs(d["z_right"].value - z) <= 0.03 * scale, (
                i, d["z_right"], z)
            # at theta: in kips, for one of them turns a small Z degrees
            for part, share in (("e_right", math.cos), ("x_right", math.sin)):
                want = z * share(math.radians(EM_THETA_PRINTED))
                assert abs(abs(d[part].value) - want) <= rounded, (
                    i, part, d[part], want)
            assert data[i + 1]["z_left"] == d["z_right"]
        # nothing pushes on a free end
        for end in (data[0]["z_angle_left"], data[-1]["z_angle_right"]):
            assert end.reason == NO_FACE_FORCE

    def test_second_stage(self):
        from test_modified_swedish_v198 import EM_G9, EM_G9_F
        self._check(EM_G9, False, EM_G9_F, [r[-1] for r in EM_G9])

    def test_first_stage_with_water(self):
        from test_modified_swedish_v198 import EM_G7A, EM_G7A_F
        # The rounded columns of this stage leave 10 kips on the last face,
        # which the manual calls negligible.
        self._check(EM_G7A, True, EM_G7A_F, [r[6] for r in EM_G7A])


class TestTheSliceCloses:
    def test_every_slice_of_the_methods_that_solve_the_forces(self):
        """With the method's tolerance taken down, so what is left is the
        equilibrium and not where its iteration stopped."""
        from ogr_slip2d.methods.base import method_registry
        from ogr_slip2d.slice_data import slice_data
        from ogr_slip2d.slicer import slice_surface
        for mid in ("spencer", "gle_morgenstern_price", "lowe_karafiath",
                    "corps_engineers_2"):
            for kw in ({}, {"water": True}, {"kh": 0.1}):
                p, c = _slope(**kw), _circle()
                method = method_registry()[mid](tolerance=1e-11,
                                                max_iterations=500)
                res = method.compute_fos(
                    p, c, slice_surface(p, c, num_slices=30))
                data = slice_data(res)
                sign = res.details["slide_sign"]
                big = max(d["z_right"].value for d in data)
                assert big > 1.0
                for i, (s, d) in enumerate(zip(res.slices, data)):
                    n = res.base_normal_force[i]
                    t = sign * res.base_shear_strength[i] / res.fos
                    ca, sa = math.cos(s.base_angle), math.sin(s.base_angle)
                    h = d["seismic_h"].value or 0.0
                    fx = (-n * sa + t * ca + h + d["e_left"].value
                          - d["e_right"].value)
                    fy = (n * ca + t * sa - s.weight + d["x_left"].value
                          - d["x_right"].value)
                    assert abs(fx) < 1e-6 * big, (mid, kw, i, fx, big)
                    assert abs(fy) < 1e-6 * big, (mid, kw, i, fy, big)


class TestTheyAreTheMethods:
    """The state shown used to be one marched again, with the ratios of the
    method scaled until it closed: it could close on another state."""

    def _surfaces(self, p):
        from test_moment_summary_v1624 import _polyline
        from ogr_core.geometry import Polyline, Vertex
        from ogr_slip2d.surface import SlipSurface
        plane = SlipSurface(polyline=Polyline(vertices=[
            Vertex(30.0, 0.0), Vertex(55.0, 12.0)]))
        return {"circle": _circle(), "polyline": _polyline(p),
                "plane": plane}

    def test_the_ratio_of_each_face_is_the_one_the_method_published(self):
        from ogr_slip2d.slice_data import slice_data
        for mid in ("janbu_generalized", "corps_engineers_1",
                    "corps_engineers_2", "lowe_karafiath", "spencer",
                    "gle_morgenstern_price"):
            for kw in ({}, {"kh": 0.1}, {"water": True}):
                p = _slope(**kw)
                for name, surface in self._surfaces(p).items():
                    res = _solve(mid, p, surface)
                    if res.fos is None:
                        continue
                    data = slice_data(res)
                    e = [d["e_right"].value for d in data[:-1]]
                    x = [d["x_right"].value for d in data[:-1]]
                    assert None not in e, (mid, kw, name)
                    big = max(abs(v) for v in e)
                    r = res.details["boundary_ratios"][1:-1]
                    # one sign for the whole surface: the method's frame
                    off = min(max(abs(a - s * q * b)
                                  for a, q, b in zip(x, r, e))
                              for s in (1.0, -1.0))
                    assert off < 0.01 * big, (mid, kw, name, off / big)

    def test_the_thrusts_of_spencer_and_gle_come_back(self):
        from ogr_slip2d.slice_data import slice_data
        for mid in ("spencer", "gle_morgenstern_price"):
            for kw in ({}, {"kh": 0.1}, {"mirror": True}):
                p, c = _slope(**kw), _circle()
                if kw.get("mirror"):
                    c.centre_x = 80.0 - c.centre_x
                res = _solve(mid, p, c)
                own = res.details["interslice_e"]
                data = slice_data(res)
                e = [d["e_left"].value for d in data]
                big = max(abs(v) for v in own)
                off = min(max(abs(a - s * b) for a, b in zip(e, own))
                          for s in (1.0, -1.0))
                assert off < 0.01 * big, (mid, kw, off / big)

    def test_a_base_that_does_not_balance_shows_none(self):
        from dataclasses import replace
        from ogr_slip2d.slice_data import NOT_RECOVERED, slice_data
        res = _solve("spencer", _slope(), _circle())
        bad = replace(res, base_normal_force=[
            1.3 * v for v in res.base_normal_force])
        assert {d["e_left"].reason for d in slice_data(bad)} == {
            NOT_RECOVERED}

    def test_sarma_on_the_mirrored_slope_is_the_mirror(self):
        """The mirror of a pair of forces on a face: the same E, the
        opposite X. Its solver works in the frame of one of the two."""
        from ogr_slip2d.slice_data import slice_data
        c, m = _circle(), _circle()
        m.centre_x = 80.0 - m.centre_x
        here = slice_data(_solve("sarma", _slope(), c))
        there = slice_data(_solve("sarma", _slope(mirror=True), m))
        big = max(abs(d["x_right"].value) for d in here)
        assert big > 1.0
        for a, b in zip(here[:-1], reversed(there)):
            assert abs(a["e_right"].value - b["e_left"].value) < 1e-3 * big
            assert abs(a["x_right"].value + b["x_left"].value) < 1e-3 * big


class TestTheStrengthInTwoParts:
    def test_each_part_is_mohr_coulombs(self):
        from ogr_slip2d.slice_data import slice_data
        c, phi = 8.0, math.tan(math.radians(20.0))
        for mid in ("ordinary_fellenius", "bishop_simplified",
                    "janbu_simplified", "janbu_corrected", "spencer",
                    "gle_morgenstern_price", "corps_engineers_1",
                    "lowe_karafiath"):
            res = _solve(mid, _slope(water=True), _circle())
            floored = set(res.details.get("tension_zero_strength") or ())
            for i, (s, d) in enumerate(zip(res.slices, slice_data(res))):
                tau = res.base_shear_strength[i] / s.base_length
                f, k = (d["strength_friction"].value,
                        d["strength_cohesion"].value)
                assert f is not None, (mid, i, d["strength_friction"])
                assert abs(f + k - tau) < 1e-9 * max(1.0, tau), (mid, i)
                if i in floored:
                    assert f == k == 0.0
                    continue
                assert abs(k - c) < 1e-9, (mid, i, k)
                eff = res.base_normal_force[i] / s.base_length \
                    - s.pore_pressure
                assert abs(f - eff * phi) < 0.01 * max(1.0, tau), (mid, i)

    def test_two_parts_that_do_not_add_up_are_refused(self):
        from dataclasses import replace
        from ogr_slip2d.slice_data import NO_SPLIT, slice_data
        res = _solve("bishop_simplified", _slope(), _circle())
        bad = replace(res, base_shear_strength=[
            1.0 + t for t in res.base_shear_strength])
        assert {d["strength_friction"].reason
                for d in slice_data(bad)} == {NO_SPLIT}

    def test_a_curved_envelope_splits_into_its_tangent(self):
        from ogr_core.materials.builtin_models import PowerCurve
        from ogr_slip2d.slice_data import slice_data
        p = _slope()
        p.materials[0].strength = PowerCurve()
        res = _solve("bishop_simplified", p, _circle())
        assert res.fos
        for i, (s, d) in enumerate(zip(res.slices, slice_data(res))):
            assert d["strength_friction"].value is not None, (i, d)
            both = (d["strength_friction"].value
                    + d["strength_cohesion"].value)
            assert abs(both * s.base_length
                       - res.base_shear_strength[i]) < 1e-9


class TestTheEarthquakeAndTheWater:
    def test_the_seismic_forces(self):
        from ogr_slip2d.slice_data import NO_KH, NO_KV, slice_data
        p = _slope(kh=0.15)
        res = _solve("bishop_simplified", p, _circle())
        sign = res.details["slide_sign"]
        for s, d in zip(res.slices, slice_data(res)):
            assert abs(d["seismic_h"].value
                       + sign * 0.15 * s.soil_weight) < 1e-12
            assert d["seismic_v"].reason == NO_KV
        p.seismic.kh, p.seismic.kv = 0.0, 0.05
        res = _solve("bishop_simplified", p, _circle())
        for s, d in zip(res.slices, slice_data(res)):
            assert d["seismic_h"].reason == NO_KH
            assert abs(d["seismic_v"].value - 0.05 * s.soil_weight) < 1e-12

    def test_skemptons_excess(self):
        """Δu = B·Δσ_v (Skempton 1954) under a uniform undrained load."""
        from ogr_core.geometry import Vertex
        from ogr_core.loads import DistributedLoad
        from ogr_slip2d.slice_data import NO_EXCESS, slice_data
        p = _slope(water=True)
        res = _solve("bishop_simplified", p, _circle())
        before = [s.pore_pressure for s in res.slices]
        assert {d["excess_pore_pressure"].reason
                for d in slice_data(res)} == {NO_EXCESS}
        p.distributed_loads.append(DistributedLoad(
            start=Vertex(50.0, 12.0), end=Vertex(60.0, 12.0),
            magnitude_1=40.0, magnitude_2=40.0,
            creates_excess_pore_pressure=True))
        p.settings.groundwater.excess_pore_pressure = True
        p.materials[0].b_bar = 0.6
        res = _solve("bishop_simplified", p, _circle())
        loaded = 0
        for u0, s, d in zip(before, res.slices, slice_data(res)):
            du = d["excess_pore_pressure"].value
            assert abs(d["initial_pore_pressure"].value + du
                       - s.pore_pressure) < 1e-12
            if s.base_x_left >= 50.0:
                loaded += 1
                assert abs(du - 0.6 * 40.0) < 1e-9, du
                assert abs(d["initial_pore_pressure"].value - u0) < 1e-9
            elif s.base_x_right <= 50.0:
                assert abs(du) < 1e-12
        assert loaded > 1

    def test_suction_and_positive_pressure_exclude_each_other(self):
        from ogr_slip2d.slice_data import (NO_PRESSURE, NO_SUCTION,
                                           slice_data)
        res = _solve("bishop_simplified", _slope(water=True), _circle())
        s0, s1 = res.slices[3], res.slices[4]
        s0.raw_pore_pressure, s0.pore_pressure = -12.0, 0.0
        data = slice_data(res)
        assert data[3]["suction"].value == 12.0
        assert data[3]["positive_pore_pressure"].reason == NO_PRESSURE
        assert data[4]["suction"].reason == NO_SUCTION
        assert data[4]["positive_pore_pressure"].value == s1.pore_pressure


class TestTheReasons:
    def test_a_method_that_does_not_resolve_them(self):
        from ogr_slip2d.slice_data import KEYS, NOT_RESOLVED, slice_data
        res = _solve("bishop_simplified", _slope(), _circle())
        for d in slice_data(res):
            assert set(d) == set(KEYS)
            for k in KEYS[:8]:
                assert d[k].value is None and d[k].reason == NOT_RESOLVED
            for datum in d.values():
                assert (datum.value is None) == bool(datum.reason), datum
            assert 0.2 < d["m_alpha"].value < 1.5
