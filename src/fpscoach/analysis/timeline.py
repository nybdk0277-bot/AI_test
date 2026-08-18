"""フレームソース → 計測時系列(FrameSample のリスト).

各フレームについて、直前フレームとの視点移動量・中央輝度・(有効なら)HUD の
体力/残弾を読み取り、発砲フラグを立てる。ここでは「観測」だけを行い、良し悪しの
判断は :mod:`fpscoach.analysis.metrics` 以降で行う。
"""
from __future__ import annotations

from collections import deque
from typing import Optional

import numpy as np

from fpscoach.analysis.config import AnalysisConfig
from fpscoach.hud import HudReader
from fpscoach.ingest.sources import FrameSource
from fpscoach.models import FrameSample
from fpscoach.vision.core import center_brightness, estimate_view_shift, to_gray


def build_timeline(
    source: FrameSource,
    config: Optional[AnalysisConfig] = None,
    hud_reader: Optional[HudReader] = None,
) -> list[FrameSample]:
    """フレームソースを走査して :class:`FrameSample` の時系列を作る。"""
    config = config or AnalysisConfig()
    samples: list[FrameSample] = []

    prev_gray: Optional[np.ndarray] = None
    baseline: deque[float] = deque(maxlen=config.fire_baseline_window)

    for index, timestamp, frame in source.frames():
        gray = to_gray(frame)
        bright = center_brightness(gray)

        if prev_gray is not None and prev_gray.shape == gray.shape:
            dx, dy = estimate_view_shift(prev_gray, gray)
        else:
            dx, dy = 0.0, 0.0
        speed = float(np.hypot(dx, dy))

        # 発砲判定:中央輝度が直近ベースライン平均を一定以上上回ったフレーム。
        is_firing = False
        if baseline:
            base = sum(baseline) / len(baseline)
            if bright - base >= config.fire_brightness_delta:
                is_firing = True
        baseline.append(bright)

        health: Optional[int] = None
        ammo: Optional[int] = None
        if hud_reader is not None:
            health, ammo = hud_reader.read(frame)

        samples.append(
            FrameSample(
                index=index,
                timestamp=timestamp,
                view_dx=dx,
                view_dy=dy,
                view_speed=speed,
                center_brightness=bright,
                is_firing=is_firing,
                health=health,
                ammo=ammo,
            )
        )
        prev_gray = gray

    return samples
