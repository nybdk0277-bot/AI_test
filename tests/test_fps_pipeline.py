"""時系列生成・発砲/フリック検出・一気通貫パイプラインの検証。"""
import numpy as np

from fpscoach.analysis.config import AnalysisConfig
from fpscoach.analysis.events import detect_events
from fpscoach.analysis.metrics import aggregate_metrics
from fpscoach.analysis.timeline import build_timeline
from fpscoach.ingest.sources import ArrayFrameSource
from fpscoach.models import EventKind
from fpscoach.pipeline import analyze_source


def _pattern(shift=0, h=120, w=160):
    x = np.arange(w)
    y = np.arange(h)
    col = 60 * np.sin(2 * np.pi * x / w * 4)
    row = 40 * np.sin(2 * np.pi * y / h * 3)
    field = 128 + col[None, :] + row[:, None]
    gray = np.clip(field, 0, 255).astype(np.uint8)
    frame = np.stack([gray, gray, gray], axis=2)
    if shift:
        frame = np.roll(frame, shift, axis=1)
    return frame


def test_static_footage_is_idle_no_flicks():
    frames = [_pattern() for _ in range(15)]
    src = ArrayFrameSource(frames, fps=12.0)
    samples = build_timeline(src)
    events = detect_events(samples)
    metrics = aggregate_metrics(samples, events, sample_fps=src.fps)

    assert metrics.sample_count == 15
    assert metrics.avg_view_speed < 2.0
    assert metrics.idle_ratio > 0.9
    assert metrics.flick_count == 0
    assert not any(e.kind == EventKind.FLICK for e in events)


def test_panning_footage_produces_flicks_and_speed():
    # 大きく振る→戻る を繰り返し、視点速度を跳ね上げる。
    frames = []
    for i in range(16):
        frames.append(_pattern(shift=(28 if i % 2 else 0)))
    src = ArrayFrameSource(frames, fps=12.0)
    samples = build_timeline(src)
    events = detect_events(samples)
    metrics = aggregate_metrics(samples, events, sample_fps=src.fps)

    assert metrics.avg_view_speed > 15.0
    assert metrics.flick_count >= 1
    assert any(e.kind == EventKind.FLICK for e in events)


def test_firing_detected_from_center_flash():
    # 8枚の暗いフレームでベースラインを作り、以降で中央を明るく=発砲。
    dim = np.full((100, 100, 3), 40, dtype=np.uint8)
    bright = dim.copy()
    bright[38:62, 38:62] = 220  # 中央フラッシュ
    frames = [dim.copy() for _ in range(8)] + [bright.copy() for _ in range(3)]
    src = ArrayFrameSource(frames, fps=12.0)
    samples = build_timeline(src)
    events = detect_events(samples)
    metrics = aggregate_metrics(samples, events, sample_fps=src.fps)

    assert any(s.is_firing for s in samples)
    assert metrics.shots_fired >= 1
    assert any(e.kind == EventKind.FIRE for e in events)


def test_analyze_source_end_to_end_returns_report():
    frames = [_pattern() for _ in range(12)]
    src = ArrayFrameSource(frames, fps=12.0)
    report = analyze_source(src, source_name="synthetic")

    assert report.source == "synthetic"
    assert 0 <= report.score <= 100
    assert report.advice  # 少なくとも1件(良好時は前向きコメント)
    assert report.metrics.sample_count == 12
