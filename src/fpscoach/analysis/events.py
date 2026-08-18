"""計測時系列 → イベント抽出.

視点速度・発砲フラグ・体力・残弾の時系列から、フリック/スピン/発砲/リロード/
死亡/低体力交戦といった「出来事」を切り出す。集計指標もコーチングも、この
イベント列を根拠にする。
"""
from __future__ import annotations

from typing import Callable

from fpscoach.analysis.config import AnalysisConfig
from fpscoach.models import EventKind, FrameSample, GameEvent


def _runs(samples: list[FrameSample], predicate: Callable[[FrameSample], bool]):
    """predicate が真になる連続区間を (start_i, end_i)(両端含む)で列挙する。"""
    start = None
    for i, s in enumerate(samples):
        if predicate(s):
            if start is None:
                start = i
        else:
            if start is not None:
                yield start, i - 1
                start = None
    if start is not None:
        yield start, len(samples) - 1


def detect_events(
    samples: list[FrameSample], config: AnalysisConfig | None = None
) -> list[GameEvent]:
    config = config or AnalysisConfig()
    events: list[GameEvent] = []
    if not samples:
        return events

    # --- フリック:速度がしきい値を超える連続区間を1回のフリックとして数える ---
    for a, b in _runs(samples, lambda s: s.view_speed >= config.flick_speed_threshold):
        peak = max(samples[i].view_speed for i in range(a, b + 1))
        events.append(
            GameEvent(
                EventKind.FLICK,
                samples[a].timestamp,
                samples[b].timestamp,
                detail=f"peak={peak:.0f}px/f",
            )
        )

    # --- スピン:さらに速い振り回しが一定時間続く区間 ---
    for a, b in _runs(samples, lambda s: s.view_speed >= config.spin_speed_threshold):
        dur = samples[b].timestamp - samples[a].timestamp
        if dur >= 0.3:  # 一瞬のフリックと区別するため継続時間で絞る
            events.append(
                GameEvent(
                    EventKind.SPIN,
                    samples[a].timestamp,
                    samples[b].timestamp,
                    detail=f"{dur:.1f}s",
                )
            )

    # --- 発砲:is_firing の連続区間を1回の発砲(バースト)として数える ---
    for a, b in _runs(samples, lambda s: s.is_firing):
        max_speed = max(samples[i].view_speed for i in range(a, b + 1))
        moving = max_speed >= config.moving_fire_speed_threshold
        events.append(
            GameEvent(
                EventKind.FIRE,
                samples[a].timestamp,
                samples[b].timestamp,
                detail="moving" if moving else "stationary",
            )
        )

    # --- リロード:残弾が増加した瞬間(前の有効値より大きくなった) ---
    prev_ammo = None
    for s in samples:
        if s.ammo is None:
            continue
        if prev_ammo is not None and s.ammo > prev_ammo + 1:
            events.append(
                GameEvent(
                    EventKind.RELOAD,
                    s.timestamp,
                    s.timestamp,
                    detail=f"{prev_ammo}→{s.ammo}",
                )
            )
        prev_ammo = s.ammo

    # --- 死亡:体力が死亡しきい値以下へ落ちた瞬間(前の有効値は高かった) ---
    prev_hp = None
    for s in samples:
        if s.health is None:
            continue
        if (
            prev_hp is not None
            and prev_hp > config.death_hp_threshold
            and s.health <= config.death_hp_threshold
        ):
            events.append(
                GameEvent(
                    EventKind.DEATH,
                    s.timestamp,
                    s.timestamp,
                    detail=f"{prev_hp}→{s.health}",
                )
            )
        prev_hp = s.health

    # --- 低体力交戦:低体力の連続区間のうち発砲を含むもの ---
    for a, b in _runs(
        samples,
        lambda s: s.health is not None and s.health <= config.low_hp_threshold,
    ):
        if any(samples[i].is_firing for i in range(a, b + 1)):
            min_hp = min(
                samples[i].health for i in range(a, b + 1) if samples[i].health is not None
            )
            events.append(
                GameEvent(
                    EventKind.LOW_HP,
                    samples[a].timestamp,
                    samples[b].timestamp,
                    detail=f"min_hp={min_hp}",
                )
            )

    events.sort(key=lambda e: e.start)
    return events
