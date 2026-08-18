"""Overwatch 2 のコーチング知識層.

汎用解析の指標をヒーロー(ロール/エイム特性/機動力)に合わせて講評し直し、
ヒーロー基礎ガイドを付ける。
"""
from __future__ import annotations

from fpscoach.games.ow2.coaching import build_report, evaluate, hero_guide
from fpscoach.games.ow2.heroes import (
    AimType,
    Hero,
    Mobility,
    Role,
    all_heroes,
    find_hero,
)

# OW2 の HUD プリセット名(fpscoach.hud.PRESETS に登録済み)。
HUD_PRESET = "ow2"

__all__ = [
    "build_report",
    "evaluate",
    "hero_guide",
    "find_hero",
    "all_heroes",
    "Hero",
    "Role",
    "AimType",
    "Mobility",
    "HUD_PRESET",
]
