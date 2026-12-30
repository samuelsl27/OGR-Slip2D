# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
The results file beside a saved project, ``model.h5`` (v0.1.636, D560).

One place writes it, for the window and for an agent without one. The core
writes the format (``ogr_core.project.save_results``); what is added here is
that a write cut short never leaves half a file under the name, and that the
file says of which model it is: the program never reads it back, so a reader
with another tool is the only one who can notice that the model has changed
since.

Author: Samuel Sáez López
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path


def file_meta(fingerprint) -> dict:
    """What the file says of the run: the fingerprint of the model it
    analysed (``snapshot.model_hash``, as the run started) and the program."""
    import ogr_slip2d
    return {"model_hash": fingerprint or "",
            "program_version": ogr_slip2d.__version__}


def _through_tmp(path, fill) -> None:
    """``fill(tmp)``, then ``tmp`` moved over ``path``. A failure removes
    ``tmp``, leaves ``path`` as it was, and is raised."""
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    try:
        fill(tmp)
        os.replace(tmp, path)
    except Exception:
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def write_results(path, result, project_id: str, fingerprint=None) -> None:
    """The results file of ``result``, a ``SearchResult``, at ``path``."""
    from ogr_core.project import save_results
    _through_tmp(path, lambda tmp: save_results(
        tmp, result, project_id=project_id,
        extra_meta=file_meta(fingerprint)))


def place(made, path) -> None:
    """Put the file ``made`` at ``path``, which may be on another disk."""
    _through_tmp(path, lambda tmp: shutil.copyfile(made, tmp))


def shown_result(results: dict):
    """The result of a run its file is of: the first method's, which is the
    one the window shows (D508)."""
    return next((r for r in results.values() if r is not None), None)
