"""録画の計測・集計・イベント抽出。"""
from __future__ import annotations

from fpscoach.analysis.config import AnalysisConfig
from fpscoach.analysis.events import detect_events
from fpscoach.analysis.metrics import aggregate_metrics
from fpscoach.analysis.timeline import build_timeline

__all__ = [
    "AnalysisConfig",
    "build_timeline",
    "detect_events",
    "aggregate_metrics",
]
