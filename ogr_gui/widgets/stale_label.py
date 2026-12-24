# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
The notice of statistics computed on an earlier model (v0.1.608, D517).

The results panel and Interpret have said it of a Compute since v0.1.297
(D304) and v0.1.440 (D419). The statistics said nothing: with a variable
deleted or a material changed, the window kept the probability of failure of
the model that was. One label and one sentence for the statistics window and
the statistics charts of Interpret.

Author: Samuel Sáez López (UPCT)
"""
from __future__ import annotations

from PySide6.QtWidgets import QLabel

from ..i18n import tr


def stale_statistics_text() -> str:
    return tr("Statistics of an earlier model: compute them again.")


class StaleStatisticsLabel(QLabel):
    """Hidden until :meth:`compare` finds another model than the one of
    ``fingerprint`` (``ogr_api.snapshot.model_hash``, taken as the run
    started). Without a fingerprint nothing can be compared, and it stays
    hidden."""

    def __init__(self, fingerprint=None, parent=None):
        super().__init__(stale_statistics_text(), parent)
        self.fingerprint = fingerprint
        self.setWordWrap(True)
        # the colours of the results panel's notice, legible in both themes
        self.setStyleSheet("color: #5a3b00; background: #fff1c2; "
                           "padding: 3px; border-radius: 2px;")
        self.setVisible(False)

    def compare(self, model_now) -> None:
        self.setVisible(self.fingerprint is not None
                        and model_now is not None
                        and model_now != self.fingerprint)
