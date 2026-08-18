"""コーチング判定とレポート出力。"""
from __future__ import annotations

from fpscoach.coaching.report import render_json, render_markdown
from fpscoach.coaching.rules import build_report, compute_score, evaluate

__all__ = [
    "evaluate",
    "compute_score",
    "build_report",
    "render_markdown",
    "render_json",
]
