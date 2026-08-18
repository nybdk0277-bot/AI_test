"""解析のしきい値・パラメータ.

指標や判定に使う定数を1か所に集め、ゲームやプレイヤーに合わせて調整できるようにする。
値はいずれも「間引き後フレーム」基準(既定 target_fps=12 前後)。
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class AnalysisConfig:
    target_fps: float = 12.0  # 解析に使う実効fps(VideoFrameSource の間引き目標)

    # --- 発砲検出 ---
    # 中央輝度が直近ベースラインをこの値(0-255)以上上回ったら発砲とみなす。
    fire_brightness_delta: float = 14.0
    fire_baseline_window: int = 8  # ベースライン算出の移動窓(フレーム数)

    # --- フリック/スピン ---
    # 視点速度(px/frame)がこの値を超えた瞬間をフリックの立ち上がりとみなす。
    flick_speed_threshold: float = 18.0
    # これを超える速度が続く区間は「振り回しすぎ(スピン)」として悪い時間に数える。
    spin_speed_threshold: float = 32.0
    idle_speed_threshold: float = 2.0  # これ未満はほぼ静止

    # 発砲時、視点速度がこの値以上なら「動きながら撃った(止まれていない)」。
    moving_fire_speed_threshold: float = 10.0

    # --- 体力/残弾(OCR 有効時) ---
    low_hp_threshold: int = 35  # これ以下での交戦を低体力交戦とみなす
    low_ammo_threshold: int = 3  # これ以下での交戦を弾切れ交戦とみなす
    death_hp_threshold: int = 5  # これ以下へ落ちたら死亡とみなす
