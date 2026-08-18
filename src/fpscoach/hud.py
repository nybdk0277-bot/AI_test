"""HUD(体力・残弾)の読み取り.

FPS の HUD 位置はゲーム/解像度で異なるため、:class:`HudLayout` に体力・残弾の
数値が出る領域を正規化座標で持たせ、差し替え可能にする。数字の読み取りは
Tesseract(pytesseract)を使うが、未インストールなら OCR を無効化して解析を
続行する(視点移動・発砲ベースの指標は OCR 無しでも算出できる)。

レイアウトが分からない録画でも、まず視点・発砲ベースの解析だけで有用な
コーチングは出せる。体力・残弾の指標はレイアウトを与えたときの追加情報。
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

import numpy as np

from fpscoach.models import Region
from fpscoach.vision.core import region_crop, to_gray


@dataclass(frozen=True)
class HudLayout:
    """HUD 上で数値を読む領域の定義(正規化座標)。None の項目は読まない。"""

    name: str = "generic"
    health: Optional[Region] = None
    ammo: Optional[Region] = None

    @property
    def reads_health(self) -> bool:
        return self.health is not None

    @property
    def reads_ammo(self) -> bool:
        return self.ammo is not None


# 汎用プリセット:画面下部の左右に体力・残弾が出る一般的な配置を初期値にする。
# 実ゲームに合わせて config で上書きすることを想定した「当たりを付ける」値。
GENERIC_BOTTOM_HUD = HudLayout(
    name="generic-bottom",
    health=Region(x=0.04, y=0.90, w=0.10, h=0.06),
    ammo=Region(x=0.86, y=0.90, w=0.10, h=0.06),
)

# Overwatch 2:残弾は画面右下に数字で出る。体力はバー表示でOCR向きでないため読まない。
OW2_HUD = HudLayout(
    name="ow2",
    health=None,
    ammo=Region(x=0.82, y=0.86, w=0.12, h=0.09),
)

PRESETS: dict[str, HudLayout] = {
    "none": HudLayout(name="none"),
    "generic-bottom": GENERIC_BOTTOM_HUD,
    "ow2": OW2_HUD,
}


def _tesseract():
    """pytesseract を遅延 import。無ければ None。"""
    try:
        import pytesseract  # type: ignore

        return pytesseract
    except ImportError:  # pragma: no cover - 環境依存
        return None


def _preprocess_digits(crop: np.ndarray) -> np.ndarray:
    """数字認識向けの前処理:グレースケール→大津二値化→拡大.

    HUD の数字は縁取り・半透明背景で読みにくいため、コントラストを立てて拡大する。
    """
    gray = to_gray(crop)
    if gray.size == 0:
        return gray.astype(np.uint8)
    # 大津の閾値(ヒストグラムから分離度最大の閾値を選ぶ)。
    hist, _ = np.histogram(gray, bins=256, range=(0, 255))
    total = gray.size
    sum_all = float((np.arange(256) * hist).sum())
    sum_b = 0.0
    w_b = 0.0
    best_var = -1.0
    threshold = 127
    for t in range(256):
        w_b += hist[t]
        if w_b == 0:
            continue
        w_f = total - w_b
        if w_f == 0:
            break
        sum_b += t * hist[t]
        m_b = sum_b / w_b
        m_f = (sum_all - sum_b) / w_f
        var_between = w_b * w_f * (m_b - m_f) ** 2
        if var_between > best_var:
            best_var = var_between
            threshold = t
    binary = np.where(gray > threshold, 255, 0).astype(np.uint8)
    # 明るい数字/暗い数字どちらでも文字が黒地に白 or 白地に黒で出るので、
    # 文字が少数派になるよう反転を揃える(前景を白に)。
    if binary.mean() > 127:
        binary = 255 - binary
    # 最近傍で3倍に拡大(OCR は小さすぎる文字に弱い)。
    binary = np.repeat(np.repeat(binary, 3, axis=0), 3, axis=1)
    return binary


def read_number(crop: np.ndarray, max_value: Optional[int] = None) -> Optional[int]:
    """領域画像から整数を1つ読む。読めなければ None。

    Tesseract が無い環境では常に None(呼び出し側はそれを許容する設計)。
    """
    pytesseract = _tesseract()
    if pytesseract is None:
        return None
    binary = _preprocess_digits(np.asarray(crop))
    if binary.size == 0:
        return None
    config = "--psm 7 -c tessedit_char_whitelist=0123456789"
    try:
        text = pytesseract.image_to_string(binary, config=config)
    except Exception:  # pragma: no cover - Tesseract 実行時エラー
        return None
    digits = re.sub(r"\D", "", text)
    if not digits:
        return None
    try:
        value = int(digits)
    except ValueError:
        return None
    if max_value is not None and value > max_value:
        return None
    return value


class HudReader:
    """フレームから HUD 数値を読むリーダ。OCR 無効時は常に None を返す。"""

    def __init__(self, layout: HudLayout, enabled: bool = True):
        self.layout = layout
        # レイアウトが読み取り対象を持ち、かつ Tesseract が使えるときだけ有効。
        self.enabled = enabled and _tesseract() is not None

    def read(self, frame: np.ndarray) -> tuple[Optional[int], Optional[int]]:
        """(health, ammo) を返す。無効/未設定は None。"""
        if not self.enabled:
            return None, None
        health = None
        ammo = None
        if self.layout.health is not None:
            health = read_number(region_crop(frame, self.layout.health), max_value=999)
        if self.layout.ammo is not None:
            ammo = read_number(region_crop(frame, self.layout.ammo), max_value=999)
        return health, ammo
