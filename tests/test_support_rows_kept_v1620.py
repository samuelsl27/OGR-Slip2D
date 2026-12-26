# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""Define Support keeps each type's own values (v0.1.620, D568).

**The invariants**

1. What is edited in a type is there on coming back to it, and is stored on
   accepting: the editor only committed its row on adding, duplicating,
   renaming and accepting, so looking at another type discarded it.
2. Deleting a type leaves the others with their own values. The editor was
   loaded in the middle of the deletion with the wrong row, and OK wrote that
   row's values into another type: a capacity nobody had typed.
3. Passing through a type changes nothing in it, to the last bit (D559), nor
   its identity (D66); and Cancel changes nothing in the project.
"""
from __future__ import annotations

import copy
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication                      # noqa: E402

_app = QApplication.instance() or QApplication([])


def _registry():
    from ogr_gui.dialogs.define_support_dialog import support_registry
    return support_registry()


def _project(*supports):
    from ogr_core.project import Project
    p = Project()
    p.support_types = list(supports)
    return p


def _dialog(p):
    from ogr_gui.dialogs.define_support_dialog import DefineSupportDialog
    return DefineSupportDialog(p)


def _anchors(*capacities):
    cls = _registry()["end_anchored"]
    return _project(*(cls(anchor_capacity=c) for c in capacities))


def _box(d):
    return d.param_panel._editors["anchor_capacity"]


def _capacities(p):
    return [s.anchor_capacity for s in p.support_types]


def _values(s):
    """What a type holds, without the name, the colour and the rest that
    accepting writes beside it (``_extras``)."""
    return {k: copy.deepcopy(v) for k, v in s.to_dict().items()
            if k != "_extras"}


def _close(d):
    d.close()
    d.deleteLater()


class TestWhatIsEditedStays:

    def test_another_type_and_back(self):
        p = _anchors(200.0, 200.0)
        d = _dialog(p)
        try:
            _box(d).setValue(77.5)
            d.list_widget.setCurrentRow(1)
            assert _box(d).value() == 200.0
            d.list_widget.setCurrentRow(0)
            assert _box(d).value() == 77.5
            d.accept()
            assert _capacities(p) == [77.5, 200.0]
        finally:
            _close(d)

    def test_left_and_accepted_from_the_other(self):
        p = _anchors(200.0, 200.0)
        d = _dialog(p)
        try:
            _box(d).setValue(77.5)
            d.list_widget.setCurrentRow(1)
            _box(d).setValue(88.5)
            d.accept()
            assert _capacities(p) == [77.5, 88.5]
        finally:
            _close(d)

    def test_adding_and_duplicating_after_an_edit(self):
        p = _anchors(200.0, 300.0)
        d = _dialog(p)
        try:
            _box(d).setValue(77.5)
            d._duplicate_row()
            assert _box(d).value() == 77.5
            _box(d).setValue(66.5)          # the copy, not the original
            d._add_row()
            d.accept()
            assert _capacities(p)[:3] == [77.5, 300.0, 66.5]
            assert len({s.id for s in p.support_types}) == 4
        finally:
            _close(d)

    def test_an_emptied_table_stays_empty(self):
        cls = _registry()["user_defined"]
        p = _project(cls(), _registry()["end_anchored"]())
        d = _dialog(p)
        try:
            d.param_panel._user_table.setRowCount(0)
            d.list_widget.setCurrentRow(1)
            d.list_widget.setCurrentRow(0)
            assert d.param_panel._user_table.rowCount() == 0
            d.accept()
            assert p.support_types[0].points == []
        finally:
            _close(d)

    def test_cancel_changes_nothing(self):
        p = _anchors(200.0, 300.0)
        held = list(p.support_types)
        before = [_values(s) for s in held]
        d = _dialog(p)
        try:
            _box(d).setValue(77.5)
            d.list_widget.setCurrentRow(1)
            _box(d).setValue(88.5)
            d.list_widget.setCurrentRow(0)
            d.reject()
            assert all(a is b for a, b in zip(p.support_types, held))
            assert [_values(s) for s in p.support_types] == before
        finally:
            _close(d)


class TestDeleting:

    def test_any_row_of_two_three_and_four(self):
        for n in (2, 3, 4):
            values = [10.0 * (i + 1) + 0.123456789 for i in range(n)]
            for cut in range(n):
                p = _anchors(*values)
                ids = [s.id for s in p.support_types]
                d = _dialog(p)
                try:
                    d.list_widget.setCurrentRow(cut)
                    d._delete_row()
                    left = values[:cut] + values[cut + 1:]
                    now = d.list_widget.currentRow()
                    assert d.list_widget.count() == n - 1
                    assert d.param_panel.get_values()[
                        "anchor_capacity"] == left[now], (n, cut)
                    assert d.ed_name.text() == d._rows[now].name
                    d.accept()
                    assert _capacities(p) == left, (n, cut)
                    assert [s.id for s in p.support_types] == \
                        ids[:cut] + ids[cut + 1:]
                finally:
                    _close(d)

    def test_another_class_after_the_deleted_one(self):
        """The row that follows is of another class: its own editor."""
        r = _registry()
        p = _project(r["end_anchored"](), r["soil_nail"](),
                     r["geosynthetic"]())
        want = [_values(s) for s in p.support_types[1:]]
        d = _dialog(p)
        try:
            d._delete_row()
            assert d.cbo_type.currentData() == "soil_nail"
            assert d.param_panel._type_cls is r["soil_nail"]
            d.accept()
            assert [_values(s) for s in p.support_types] == want
        finally:
            _close(d)

    def test_an_edit_of_the_deleted_row_goes_with_it(self):
        p = _anchors(10.0, 20.0, 30.0)
        d = _dialog(p)
        try:
            d.list_widget.setCurrentRow(1)
            _box(d).setValue(99.0)
            d._delete_row()
            d.accept()
            assert _capacities(p) == [10.0, 30.0]
        finally:
            _close(d)


class TestPassingThrough:

    def test_every_class_bit_by_bit(self):
        r = _registry()
        supports = []
        for cls in r.values():
            s = cls()
            for k, (default, _unit, _d) in cls.PARAMETERS.items():
                if isinstance(default, float):
                    setattr(s, k, default + 1.0 / 3.0)
            supports.append(s)
        p = _project(*supports)
        before = [_values(s) for s in supports]
        d = _dialog(p)
        try:
            for _ in range(2):
                for i in range(len(supports)):
                    d.list_widget.setCurrentRow(i)
            d.accept()
            assert [_values(s) for s in p.support_types] == before
        finally:
            _close(d)
