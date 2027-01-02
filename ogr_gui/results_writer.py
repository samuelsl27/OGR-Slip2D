# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
The results file of a Compute, written off the window's thread.

It was in ``background``, which is ``ogr_ui``'s since v0.1.655 (spec 014,
step 2): this part writes the results of the core's ``Project``, so it stays.
``ogr_ui.background.wait_for_results_file`` waits for the thread the window
keeps as ``_results_writer``.
"""
from __future__ import annotations

from PySide6.QtCore import QThread, Signal


def write_results_file(path, result, project_id: str,
                       fingerprint=None) -> str:
    """The results file (``ogr_api.results_file``, v0.1.636): '' when
    written, otherwise what went wrong (v0.1.400, D385)."""
    from ogr_api.results_file import write_results
    try:
        write_results(path, result, project_id, fingerprint)
        return ""
    except Exception as exc:  # noqa: BLE001 - said by the window
        # v0.1.434 (D412) -- its type kept (D74), its text through its code
        from ogr_gui.core_messages import error_text
        return f"{type(exc).__name__}: {error_text(exc)}"


class ResultsWriter(QThread):
    """Writes the results file of a Compute off the window's thread
    (v0.1.400, D385).

    The window wrote it on its own thread when a Compute ended, one HDF5
    group and one compressed dataset per surface: the interface test of
    0.1.397 saw the window "not responding" for one to three minutes after
    a big grid, and the compute audit had measured 47 s for the Bishop of
    K03. Measured on that result, 55 s inline and 55 s on this thread, with
    a 50 ms heartbeat on the window's thread never more than 0.095 s apart,
    and the same bytes (``_auditoria/P8_interfaz/d385_guardado_h5.py``).

    ``written`` carries '' or what went wrong. The window keeps the thread
    until it has finished: a QThread destroyed while it runs aborts the
    process (D362)."""

    written = Signal(str)

    def __init__(self, path, result, project_id: str,
                 fingerprint=None) -> None:
        super().__init__()
        self._job = (path, result, project_id, fingerprint)

    def run(self) -> None:                       # noqa: D102
        job = self._job
        # the result is not kept past the write: the thread can outlive it
        self._job = None
        self.written.emit(write_results_file(*job))
