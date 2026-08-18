"""ゲーム固有の知識・コーチング層.

汎用解析(視点移動・発砲・HUD)の上に、タイトル固有の知識を載せて講評を
調整するための名前空間。現在は Overwatch 2(:mod:`fpscoach.games.ow2`)を提供。
"""
from __future__ import annotations

__all__ = ["ow2"]
