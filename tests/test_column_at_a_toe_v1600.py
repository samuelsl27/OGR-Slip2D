# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.600 (D506, with ogr-core 0.2.34) -- a slice with soil in it weighs.

The top of a slice is the MEAN of the ground over it (v0.1.96) and its
material is looked for on the vertical of its centre. With a concave toe
inside, that top is above the ground there: a thin slice found no material and
weighed 0. With one material it did not happen, so the check here is geometry:
every slice weighs the unit weight times the area of its column, by shapely
and, for the slice that holds the toe, by hand.
"""
from __future__ import annotations

from shapely.geometry import Polygon

GAMMA = 25.0
GROUND = [[0, 0], [40, 0], [40, 18], [25, 18], [15, 8], [0, 8]]


def _slices(points, bands):
    """The slices of Bishop on a polyline, with both materials of one weight."""
    from ogr_api import Workspace, call
    ws = Workspace()
    pid = call(ws, "project_new", name="Toe")["project_id"]
    call(ws, "model_define", project_id=pid, spec={
        "external": GROUND, "material_boundaries": bands,
        "materials": [
            {"name": n, "unit_weight": GAMMA, "at": at, "strength": {
                "model": "mohr_coulomb",
                "params": {"cohesion": c, "friction_angle": 25.0}}}
            for n, c, at in (("Rock", 40.0, [30, 14]),
                             ("Layer", 0.0, [30, 8.5]))],
        "settings": {"search.surface_type": "non_circular",
                     "search.search_method": "simulated_annealing",
                     "methods.enabled_methods": ["bishop_simplified"]}})
    out = call(ws, "surface_evaluate", project_id=pid,
               surface={"type": "polyline", "points": points})
    got = call(ws, "results_get", result_id=out["result_id"],
               view="critical")["critical"]["bishop_simplified"]
    return got["slices"]


def _area(s):
    """The ground over the chord of the slice's base."""
    xl, xr = s["base_x_left"], s["base_x_right"]
    column = Polygon([(xl, s["base_y_left"]), (xr, s["base_y_right"]),
                      (xr, 100), (xl, 100)])
    return Polygon(GROUND).intersection(column).area


class TestTheSliceThatHoldsTheToe:
    """Hammah et al. (2005), example 2: a thin weak layer out at the toe."""

    POINTS = [[14.776966, 8], [16.38398, 8.001189], [17.417422, 8.000686],
              [18.833252, 8.365685], [20.188922, 9.004519],
              [21.858202, 10.521161], [22.958372, 11.691311],
              [23.859948, 12.796127], [24.697269, 13.983928],
              [25.554935, 15.402566], [26.390086, 16.884635],
              [27.001937, 18]]

    def test_every_slice_weighs_its_area(self):
        slices = _slices(self.POINTS,
                         [[[15, 8], [40, 8]], [[16, 9], [40, 9]]])
        toe = [s for s in slices
               if s["base_x_left"] < 15 < s["base_x_right"]]
        assert len(toe) == 1, toe
        # by hand: the 45-degree wedge from x = 15 less the triangle under
        # the base, which rises from the level ground
        xl, xr = toe[0]["base_x_left"], toe[0]["base_x_right"]
        rise = (xr - 14.776966) * 0.001189 / (16.38398 - 14.776966)
        hand = GAMMA * ((xr - 15.0) ** 2 / 2.0 - (xr - xl) * rise / 2.0)
        assert 1.2 < hand < 1.24
        assert abs(toe[0]["weight"] - hand) < 0.002, (toe, hand)
        # the results are written with four decimals
        for s in slices:
            assert abs(s["weight"] - GAMMA * _area(s)) < 0.03, (
                s, GAMMA * _area(s))
