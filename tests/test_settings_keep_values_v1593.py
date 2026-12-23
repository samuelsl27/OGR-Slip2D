# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""Opening Project Settings and accepting it changes nothing (v0.1.593, D507).

Invariant: every number the file holds comes back to the last bit from a
dialog nobody touched, whatever the decimals and the range of its box; and a
number that IS changed is written. Sarma's tolerance of 1e-9 came back 1e-8
(a box of 8 decimals with a floor of 1e-8), and the file and the report then
said something the user never wrote. The same as D462 and D470, on numbers.

On 0.1.592 ``test_nothing_untouched_moves`` fails.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from PySide6.QtWidgets import (QAbstractSpinBox, QApplication,  # noqa: E402
                               QDoubleSpinBox)

from ogr_core.project import ProjectSettings  # noqa: E402

_KEEP = []

#: values the boxes round (more decimals than they show) or clipped
_ODD = {
    "max_materials": 800, "max_supports": 900,
    "methods.num_slices": 700, "methods.tolerance": 1.5e-7,
    "methods.max_iterations": 900,
    "sarma.num_slices": 700, "sarma.tolerance": 1e-9,
    "sarma.max_iterations": 2500,
    "sarma.interslice_cohesion": 1.23456, "sarma.interslice_phi": 20.12345,
    "groundwater.pore_fluid_unit_weight": 9.80665,
    "groundwater.default_hu": 1.0 / 3.0,
    "groundwater.negative_pore_pressure_cutoff": 12.34567,
    "groundwater.transient_tolerance": 1.5e-10,
    "seismic.ky_target_fos": 1.23456, "seismic.scale": 0.123456,
    "statistics.sensitivity_intervals": 700,
    "design_standard.factor_cohesion": 1.23456,
    "advanced.initial_fos": 1.23456, "advanced.min_lambda": -0.123456,
    "advanced.max_lambda": 1.23456, "advanced.max_base_angle_deg": 78.4567,
    "advanced.tensile_percent": 33.333, "advanced.corps1_interslice_angle_deg":
    19.44003, "advanced.janbu_gps_thrust_ratio": 1.0 / 3.0,
}


def _odd_settings():
    s = ProjectSettings()
    for path, value in _ODD.items():
        obj = s
        *way, last = path.split(".")
        for name in way:
            obj = getattr(obj, name)
        assert hasattr(obj, last), path
        setattr(obj, last, value)
    return s


def _dialog(s):
    from ogr_gui.dialogs.project_settings_dialog import ProjectSettingsDialog
    QApplication.instance() or QApplication([])
    d = ProjectSettingsDialog(s)
    _KEEP.append(d)
    return d


def _flat(d, at=""):
    out = {}
    for k, v in d.items():
        out.update(_flat(v, at + k + ".") if isinstance(v, dict)
                   else {at + k: v})
    return out


class TestUntouched:

    def test_nothing_untouched_moves(self):
        s = _odd_settings()
        before = _flat(s.to_dict())
        d = _dialog(s)
        for page in d.pages:
            page.apply()
        after = _flat(s.to_dict())
        moved = {k: (before.get(k), after.get(k))
                 for k in set(before) | set(after)
                 if before.get(k) != after.get(k)}
        assert not moved, moved

    def test_the_tolerance_is_shown_as_it_is_stored(self):
        page = _dialog(_odd_settings()).pages[1]
        assert float(page.dsp_sarma_tol.text()) == 1e-9
        assert float(page.dsp_tol.text()) == 1.5e-7

    def test_a_value_out_of_the_range_is_shown_not_clipped(self):
        page = _dialog(_odd_settings()).pages[1]
        assert page.spn_slices.value() == 700


class TestTouched:

    def test_every_box_of_the_dialog_still_writes(self):
        """Rule 7: keeping what is untouched must not make a box dead."""
        s = _odd_settings()
        page = _dialog(s).pages[1]
        page.dsp_sarma_tol.setValue(1e-6)
        page.dsp_tol.setValue(1e-3)
        page.spn_slices.setValue(30)
        page.dsp_sarma_c.setValue(2.5)
        page.apply()
        assert s.sarma.tolerance == 1e-6
        assert s.methods.tolerance == 1e-3
        assert s.methods.num_slices == 30
        assert s.sarma.interslice_cohesion == 2.5

    def test_no_number_box_of_the_dialog_is_loaded_past_the_rule(self):
        """A box loaded with a plain ``setValue`` rewrites what it rounds."""
        d = _dialog(_odd_settings())
        plain = [b for b in d.findChildren(QAbstractSpinBox)
                 if not hasattr(b, "_kept_value")]
        assert d.findChildren(QDoubleSpinBox)
        assert not plain, [(b.toolTip()[:60], b.text()) for b in plain]


class TestWhatTheUserWrites:
    """v0.1.597 -- a number written over the one shown is the user's, also
    when both read the same."""

    def test_the_rounded_number_typed_is_taken(self):
        from PySide6.QtTest import QTest
        from PySide6.QtWidgets import QApplication
        from ogr_gui.widgets.number_box import (NumberBox, keep_value,
                                                kept_value)
        QApplication.instance() or QApplication([])
        box = NumberBox()
        box.setDecimals(3)
        box.setRange(0.0, 50.0)
        keep_value(box, 9.80665)
        assert kept_value(box) == 9.80665
        box.lineEdit().selectAll()
        QTest.keyClicks(box.lineEdit(), "9.807")
        assert kept_value(box) == 9.807
        keep_value(box, 9.80665)
        assert kept_value(box) == 9.80665
