"""fpscoach — FPS ゲームの録画を解析して上達アドバイスを返すコーチングツール.

録画(mp4 等)を渡すと、視点移動・発砲・(任意で)体力・残弾を計測し、
エイム・動き・立ち回り・リソース管理の観点でアドバイスとスコアを出力する。

代表的な使い方::

    from fpscoach.pipeline import analyze_video
    report = analyze_video("clip.mp4")
    print(report.score, [a.title for a in report.advice])

解析ロジックは numpy のみで完結し、動画デコード(OpenCV)と数値OCR(Tesseract)は
任意依存。詳しくは README を参照。
"""
from __future__ import annotations

from fpscoach.models import (
    Advice,
    Category,
    CoachingReport,
    GameEvent,
    SessionMetrics,
    Severity,
)
from fpscoach.pipeline import analyze_source, analyze_video

__all__ = [
    "analyze_source",
    "analyze_video",
    "CoachingReport",
    "SessionMetrics",
    "Advice",
    "GameEvent",
    "Category",
    "Severity",
]

__version__ = "0.1.0"
