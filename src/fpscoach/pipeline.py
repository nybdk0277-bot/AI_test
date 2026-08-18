"""録画1本を受け取ってコーチングレポートを返す一気通貫の処理.

    analyze_source(...) : フレームソースを直接受け取る(テスト・合成映像向け)
    analyze_video(...)  : 動画ファイルパスを受け取る(OpenCV でデコード)

の2段構えにし、解析ロジック本体はフレームソースにのみ依存させる。
`hero`(OW2 のヒーロー)を渡すと、汎用指標をそのヒーロー文脈で講評し直す。
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Optional

from fpscoach.analysis.config import AnalysisConfig
from fpscoach.analysis.events import detect_events
from fpscoach.analysis.metrics import aggregate_metrics
from fpscoach.analysis.timeline import build_timeline
from fpscoach.coaching.rules import build_report
from fpscoach.hud import PRESETS, HudLayout, HudReader
from fpscoach.ingest.sources import FrameSource, VideoFrameSource
from fpscoach.models import CoachingReport

if TYPE_CHECKING:  # 型注釈のためだけの参照(実行時 import は遅延)
    from fpscoach.games.ow2.heroes import Hero


def analyze_source(
    source: FrameSource,
    source_name: str = "frames",
    config: Optional[AnalysisConfig] = None,
    hud_layout: Optional[HudLayout] = None,
    hero: Optional["Hero"] = None,
) -> CoachingReport:
    """フレームソースを解析してレポートを返す.

    hero を与えると OW2 のヒーロー文脈で講評する。その際 HUD レイアウトが
    未指定なら OW2 用プリセットを既定にする(残弾OCR。Tesseract 未導入なら自動で省略)。
    """
    config = config or AnalysisConfig()

    if hero is not None and hud_layout is None:
        hud_layout = PRESETS["ow2"]

    hud_reader: Optional[HudReader] = None
    if hud_layout is not None and (hud_layout.reads_health or hud_layout.reads_ammo):
        hud_reader = HudReader(hud_layout, enabled=True)

    samples = build_timeline(source, config=config, hud_reader=hud_reader)
    events = detect_events(samples, config=config)
    ocr_used = hud_reader is not None and hud_reader.enabled
    metrics = aggregate_metrics(
        samples, events, sample_fps=source.fps, config=config, ocr_used=ocr_used
    )

    if hero is not None:
        from fpscoach.games.ow2 import coaching as ow2_coaching

        return ow2_coaching.build_report(source_name, metrics, events, hero)
    return build_report(source_name, metrics, events)


def analyze_video(
    path: str,
    config: Optional[AnalysisConfig] = None,
    hud_layout: Optional[HudLayout] = None,
    hero: Optional["Hero"] = None,
) -> CoachingReport:
    """動画ファイルを解析してレポートを返す(OpenCV が必要)。"""
    config = config or AnalysisConfig()
    source = VideoFrameSource(path, target_fps=config.target_fps)
    return analyze_source(
        source, source_name=path, config=config, hud_layout=hud_layout, hero=hero
    )
