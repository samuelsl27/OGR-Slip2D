# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.583 -- after a rapid drawdown the slices weigh what they weighed at the
full reservoir: the soil between the two levels is still saturated
(defect D544).

THE SOURCE (rule 1). USACE EM 1110-2-1902 (2003), Appendix G, step 3(a) of
the Corps' worked example, p. G-13: "the slice weight is calculated using
the total unit weights after drawdown. In this example, the soil is assumed
to be saturated before and after drawdown. Thus the total unit weights and
the weights of the slices are the same as for the first stage." The
reference's result files show the same thing slice by slice (bank 099_1 and
099_3). Until v0.1.582 stage 2 weighed the soil between the levels with its
natural unit weight, because its copy of the project had the water table
moved down to the drawdown line.

THE INVARIANT (an identity, not a captured number). The sliding mass is the
same body at both levels and nothing has drained out of it, so the sum of
the stage-2 slice weights equals the sum of the stage-1 ones, to the
discretisation of two slicings whose cuts differ (0.0008 % with gamma_sat =
gamma, where the level weighs nothing; 0.018 % here). Without the change it
fell short by (gamma_sat - gamma) times the area of the mass between the two
levels: 14.4 % on this fixture. A soil with gamma_sat = gamma has nothing
to change, and the factor is the same either way.

Rule 7: on the Pilarcitos dam of test_rapid_drawdown_v168, with a natural
unit weight below the saturated one, the switch
``rapid_drawdown.STAGE2_SATURATED_WEIGHTS`` moves the factor of every
procedure.

A few single-circle drawdowns, about a second.
"""
from __future__ import annotations

import importlib

CIRCLE = (100.0, 200.0, 160.0)


def _dam(gamma, gamma_sat):
    p = importlib.import_module("test_rapid_drawdown_v168")._pilarcitos()
    for m in p.materials:
        m.unit_weight = gamma
        m.sat_unit_weight = gamma_sat
        m.use_sat_unit_weight = True
    return p


def _circle():
    from ogr_slip2d.surface import SlipCircle
    return SlipCircle(centre_x=CIRCLE[0], centre_y=CIRCLE[1],
                      radius=CIRCLE[2])


def _stage_weights(p, saturated: bool):
    """Sum of the slice weights of stage 1, and of stage 2 as
    ``rapid_drawdown_fos`` builds it."""
    from ogr_slip2d import rapid_drawdown as rd
    from ogr_slip2d.slicer import slice_surface
    p1 = rd._level_project(p, use_drawdown=False)
    p2 = rd._level_project(p, use_drawdown=True)
    sl1 = slice_surface(p1, _circle(), num_slices=25, base_on_contact="above")
    sl2 = slice_surface(p2, _circle(), num_slices=25, base_on_contact="above")
    if saturated:
        rd._weights_at_initial_level(p1, p2, sl2)
    return (sum(s.weight for s in sl1.slices),
            sum(s.weight for s in sl2.slices))


class _Switch:
    def __init__(self, on: bool):
        self.on = on

    def __enter__(self):
        from ogr_slip2d import rapid_drawdown as rd
        self.old = rd.STAGE2_SATURATED_WEIGHTS
        rd.STAGE2_SATURATED_WEIGHTS = self.on
        return self

    def __exit__(self, *exc):
        from ogr_slip2d import rapid_drawdown as rd
        rd.STAGE2_SATURATED_WEIGHTS = self.old
        return False


def _fos(p, procedure):
    from ogr_slip2d.methods.bishop import BishopSimplified
    from ogr_slip2d.rapid_drawdown import rapid_drawdown_fos
    return rapid_drawdown_fos(p, _circle(), BishopSimplified(),
                              num_slices=25, procedure=procedure).fos


class TestTheMassWeighsTheSame:

    def test_stage_two_weighs_what_stage_one_weighed(self):
        w1, w2 = _stage_weights(_dam(115.0, 135.0), saturated=True)
        _w1, old = _stage_weights(_dam(115.0, 135.0), saturated=False)
        assert abs(w2 - w1) < 5e-4 * w1, (w1, w2)
        assert abs(w2 - w1) < 0.01 * (w1 - old), (w1, w2, old)

    def test_without_it_stage_two_was_lighter(self):
        """The guard: the fixture has soil between the levels, so the old
        weighing really was different."""
        w1, w2 = _stage_weights(_dam(115.0, 135.0), saturated=False)
        assert w2 < w1 * (1.0 - 0.05), (w1, w2)

    def test_a_soil_as_heavy_dry_as_wet_has_nothing_to_change(self):
        p = _dam(130.0, 130.0)
        for procedure in ("duncan_wright", "corps_2", "lowe_karafiath"):
            with _Switch(False):
                off = _fos(p, procedure)
            assert _fos(p, procedure) == off, procedure


class TestTheSwitchMovesTheNumber:

    def test_every_procedure_moves(self):
        p = _dam(115.0, 135.0)
        for procedure in ("duncan_wright", "corps_2", "lowe_karafiath"):
            with _Switch(False):
                off = _fos(p, procedure)
            on = _fos(p, procedure)
            assert abs(on - off) > 1e-3 * off, (procedure, on, off)
