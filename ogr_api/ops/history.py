# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
Undo and redo.

Every edit made through this layer — including a whole ``python_exec``
script — is one step here, and a step restores the model exactly as it
was (``SnapshotCommand``).

Author: Samuel Sáez López (UPCT)
"""
from __future__ import annotations

from typing import Optional

from ogr_core.project.commands import step_description

from ..coerce import coerce_value
from ..errors import Busy, InvalidArgument, unknown
from . import operation


@operation("project_history", toolset="history", mutates=True)
def project_history(ws, project_id: Optional[str] = None,
                    action: str = "list", steps: int = 1) -> dict:
    """List, undo or redo edits."""
    if action not in ("list", "undo", "redo"):
        raise unknown("history action", action, ["list", "undo", "redo"])
    steps = coerce_value(steps, int, "steps")
    if not 1 <= steps <= 200:
        raise InvalidArgument("steps must be between 1 and 200.")
    handle = ws.get(project_id)
    # v0.1.301 (D292) — undoing is an edit: the same refusal as
    # ``Workspace.mutate`` while the window computes or has a step open.
    if action != "list" and ws.host is not None:
        why = ws.host.busy()
        if why:
            raise Busy(why, hint="Retry when the window has finished.")
    done, not_found = [], []
    with ws.reading(handle.id, f"history {action}") as project:
        for _ in range(steps if action != "list" else 0):
            cmd = (handle.stack.undo(project) if action == "undo"
                   else handle.stack.redo(project))
            if cmd is None:
                break
            done.append(step_description(cmd))      # v0.1.434 (D412)
            if cmd.missing:
                not_found.append(done[-1])
        undo, redo = handle.stack.history()
    out = {"project_id": handle.id, "action": action, "done": done,
           "undo": undo[-10:], "redo": redo[-10:]}
    # v0.1.600 (D510) -- only when there is one: a step that left the stack
    # without finding what it had to take away from the model
    if not_found:
        out["not_found"] = not_found
    return out
