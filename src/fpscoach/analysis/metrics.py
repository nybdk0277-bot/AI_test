"""計測時系列・イベント → 集計指標(SessionMetrics)。"""
from __future__ import annotations

from typing import Optional

import numpy as np

from fpscoach.analysis.config import AnalysisConfig
from fpscoach.models import EventKind, FrameSample, GameEvent, SessionMetrics


def aggregate_metrics(
    samples: list[FrameSample],
    events: list[GameEvent],
    sample_fps: float,
    config: Optional[AnalysisConfig] = None,
    ocr_used: bool = False,
) -> SessionMetrics:
    """時系列とイベントから1試合ぶんの指標をまとめる。"""
    config = config or AnalysisConfig()
    m = SessionMetrics()
    if not samples:
        return m

    m.sample_count = len(samples)
    m.sample_fps = sample_fps
    m.duration_seconds = samples[-1].timestamp - samples[0].timestamp

    # 先頭フレームは移動量が定義できない(前フレームが無い)ので速度統計から除く。
    speeds = np.array([s.view_speed for s in samples[1:]], dtype=np.float32)
    if speeds.size:
        m.avg_view_speed = float(speeds.mean())
        m.p95_view_speed = float(np.percentile(speeds, 95))
        m.spin_ratio = float((speeds >= config.spin_speed_threshold).mean())
        m.idle_ratio = float((speeds < config.idle_speed_threshold).mean())

    fire_events = [e for e in events if e.kind == EventKind.FIRE]
    m.flick_count = sum(1 for e in events if e.kind == EventKind.FLICK)
    m.shots_fired = len(fire_events)
    if fire_events:
        moving = sum(1 for e in fire_events if e.detail == "moving")
        m.shots_while_moving_ratio = moving / len(fire_events)
        m.stationary_fire_ratio = 1.0 - m.shots_while_moving_ratio

    if ocr_used:
        m.deaths = sum(1 for e in events if e.kind == EventKind.DEATH)
        m.reloads = sum(1 for e in events if e.kind == EventKind.RELOAD)
        m.low_hp_engagements = sum(1 for e in events if e.kind == EventKind.LOW_HP)
        # 弾切れ交戦:発砲区間の開始時点の残弾が少ないもの。
        m.empty_engagements = _count_empty_engagements(samples, fire_events, config)

    return m


def _count_empty_engagements(
    samples: list[FrameSample],
    fire_events: list[GameEvent],
    config: AnalysisConfig,
) -> int:
    count = 0
    for e in fire_events:
        # 発砲区間に重なるサンプルの残弾の最小値で判定。
        ammos = [
            s.ammo
            for s in samples
            if s.ammo is not None and e.start <= s.timestamp <= e.end
        ]
        if ammos and min(ammos) <= config.low_ammo_threshold:
            count += 1
    return count
