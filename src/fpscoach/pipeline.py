"""録画1本を受け取ってコーチングレポートを返す一気通貫の処理.

    analyze_source(...) : フレームソースを直接受け取る(テスト・合成映像向け)
    analyze_video(...)  : 動画ファイルパスを受け取る(OpenCV でデコード)

の2段構えにし、解析ロジック本体はフレームソースにのみ依存させる。
"""
from __future__ import annotations

from typing import Optional

from fpscoach.analysis.config import AnalysisConfig
from fpscoach.analysis.events import detect_events
from fpscoach.analysis.metrics import aggregate_metrics
from fpscoach.analysis.timeline import build_timeline
from fpscoach.coaching.rules import build_report
from fpscoach.hud import HudLayout, HudReader
from fpscoach.ingest.sources import FrameSource, VideoFrameSource
from fpscoach.models import CoachingReport


def analyze_source(
    source: FrameSource,
    source_name: str = "frames",
    config: Optional[AnalysisConfig] = None,
    hud_layout: Optional[HudLayout] = None,
) -> CoachingReport:
    """フレームソースを解析してレポートを返す。"""
    config = config or AnalysisConfig()

    hud_reader: Optional[HudReader] = None
    if hud_layout is not None and (hud_layout.reads_health or hud_layout.reads_ammo):
        hud_reader = HudReader(hud_layout, enabled=True)

    samples = build_timeline(source, config=config, hud_reader=hud_reader)
    events = detect_events(samples, config=config)
    ocr_used = hud_reader is not None and hud_reader.enabled
    metrics = aggregate_metrics(
        samples, events, sample_fps=source.fps, config=config, ocr_used=ocr_used
    )
    return build_report(source_name, metrics, events)


def analyze_video(
    path: str,
    config: Optional[AnalysisConfig] = None,
    hud_layout: Optional[HudLayout] = None,
) -> CoachingReport:
    """動画ファイルを解析してレポートを返す(OpenCV が必要)。"""
    config = config or AnalysisConfig()
    source = VideoFrameSource(path, target_fps=config.target_fps)
    return analyze_source(source, source_name=path, config=config, hud_layout=hud_layout)
