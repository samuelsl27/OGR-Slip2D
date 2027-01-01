# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
Two messages that were badly put together (v0.1.651, D574).

INVARIANT.

* What the operating system refuses is said in the reader's language, with
  the path as it is written: never its English text, nor the backslashes of
  Python's ``repr``. On Windows «no permission» and «open in another program»
  are one code, and the sentence does not choose between them.
* A code nobody listed keeps the system's text: nothing is hidden.
* The agent still gets the exception as it is, with its name.
* *Optimize Surfaces* separates its two sentences with a full stop, and the
  summary the agent reads is the one it was.
"""
from __future__ import annotations

import contextlib
import errno
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

PATH = r"C:\models\north wall\slope.ogr"


@contextlib.contextmanager
def _language(lang):
    from ogr_gui.i18n import current_language, set_language
    was = current_language()
    set_language(lang)
    try:
        yield
    finally:
        set_language(was)


def _both(exc) -> tuple:
    from ogr_gui.core_messages import error_text
    out = []
    for lang in ("en", "es"):
        with _language(lang):
            out.append(error_text(exc))
    return tuple(out)


def _raised(f, *args):
    try:
        f(*args)
    except OSError as exc:
        return exc
    raise AssertionError("nothing was refused")


class TestTheSystemsRefusals:
    def test_no_permission(self):
        for code in (errno.EACCES, errno.EPERM):
            en, es = _both(OSError(code, "Permission denied", PATH))
            assert en == ("There is no permission, or another program has it "
                          "open: " + PATH)
            assert es == ("No hay permiso, o lo tiene abierto otro programa: "
                          + PATH)

    def test_open_in_another_program(self):
        """The code only a renaming gives: two paths, and the second is the
        file the user knows."""
        exc = PermissionError(errno.EACCES, "used by another process",
                              PATH + ".tmp")
        if os.name == "nt":
            exc = PermissionError(errno.EACCES, "used by another process",
                                  PATH + ".tmp", 32, PATH)
            assert exc.winerror == 32
            assert _both(exc) == ("Another program has it open: " + PATH,
                                  "Lo tiene abierto otro programa: " + PATH)
        else:
            assert "another program" in _both(exc)[0]

    def test_a_full_disk(self):
        assert _both(OSError(errno.ENOSPC, "No space left", PATH)) == (
            "The disk is full: " + PATH, "El disco está lleno: " + PATH)
        # and without a path, which a write gives
        assert _both(OSError(errno.ENOSPC, "No space left")) == (
            "The disk is full", "El disco está lleno")

    def test_the_real_ones(self):
        """Raised by the system, not built here."""
        with tempfile.TemporaryDirectory() as tmp:
            lost = os.path.join(tmp, "lost.ogr")
            assert _both(_raised(open, lost)) == (
                "The file does not exist: " + lost,
                "El archivo no existe: " + lost)
            deep = os.path.join(tmp, "no folder", "a.ogr")
            assert _both(_raised(open, deep, "w")) == (
                "The folder does not exist: " + os.path.dirname(deep),
                "La carpeta no existe: " + os.path.dirname(deep))
            assert _both(_raised(open, tmp)) == (
                "It is a folder, not a file: " + tmp,
                "Es una carpeta, no un archivo: " + tmp)

    def test_a_code_not_listed_keeps_the_systems_text(self):
        for exc in (OSError(errno.EMFILE, "Too many open files", PATH),
                    OSError("no process pool on this host")):
            assert _both(exc) == (str(exc),) * 2

    def test_a_refusal_of_the_core_is_still_the_cores(self):
        from ogr_core.project import Project
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "list.ogr")
            Path(path).write_text("[1]", encoding="utf-8")
            try:
                Project.load(path)
            except ValueError as exc:
                en, es = _both(exc)
                assert en == str(exc) and es != en
            else:
                raise AssertionError("a list was loaded as a project")


class TestTheAgent:
    def test_project_save_gives_the_exception_as_it_is(self):
        from ogr_api import Workspace, call
        with tempfile.TemporaryDirectory() as tmp:
            ws = Workspace(workdir=tmp)
            pid = call(ws, "project_new", name="x")["project_id"]
            blocked = os.path.join(tmp, "taken.ogr")
            os.mkdir(blocked)
            try:
                call(ws, "project_save", project_id=pid, path=blocked,
                     overwrite=True)
            except OSError as exc:
                said = "%s: %s" % (type(exc).__name__, exc)
            else:
                raise AssertionError("a folder was written over")
            assert "[Errno " in said and "It is a folder" not in said, said


class TestOptimizeSurfaces:
    def test_two_sentences(self):
        from ogr_gui.main_window import no_improvement_text
        from test_optimize_silent_walk_v1532 import _walk
        _s, _r, silent = _walk(False, 0.0)
        assert not silent.summary().endswith(".")
        for lang, second in (("en", "did not evaluate"), ("es", "no evalu")):
            with _language(lang):
                said = no_improvement_text(silent)
            head, stop, tail = said.partition(". ")
            assert stop and second in tail, said
            assert tail[0].isupper(), said
            assert ".." not in said, said

    def test_one_sentence_is_what_it_was(self):
        from ogr_gui.main_window import no_improvement_text
        from test_optimize_silent_walk_v1532 import _walk
        _s, _r, walked = _walk(True, 0.0)
        with _language("en"):
            assert no_improvement_text(walked) == (
                "No improvement found: " + str(walked.summary()))
