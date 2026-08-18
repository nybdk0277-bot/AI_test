"""フレーム(numpy 配列)に対する基本的な画像処理.

外部依存は numpy のみ。OpenCV は動画のデコード(:mod:`fpscoach.ingest`)でのみ
任意利用し、ここでの解析は純 numpy で完結させる。こうすることで

* CI 上で OpenCV/Tesseract 無しでも解析ロジックを単体テストできる
* 合成フレーム(既知のズレを与えた配列)で推定器の正しさを検証できる

という利点がある。フレームは形状 (H, W) のグレースケール、または (H, W, 3) の
RGB/BGR uint8 配列を想定する。
"""
from __future__ import annotations

import numpy as np

from fpscoach.models import Region


def to_gray(frame: np.ndarray) -> np.ndarray:
    """フレームをグレースケール float32 (H, W) に変換する.

    (H, W, 3) のカラーは輝度換算(Rec.601 相当)し、(H, W) はそのまま float 化する。
    """
    arr = np.asarray(frame)
    if arr.ndim == 2:
        return arr.astype(np.float32)
    if arr.ndim == 3 and arr.shape[2] >= 3:
        # 係数は R,G,B 順。BGR で渡ってきても輝度としては十分近い。
        r = arr[:, :, 0].astype(np.float32)
        g = arr[:, :, 1].astype(np.float32)
        b = arr[:, :, 2].astype(np.float32)
        return 0.299 * r + 0.587 * g + 0.114 * b
    raise ValueError(f"想定外のフレーム形状です: {arr.shape}")


def region_crop(frame: np.ndarray, region: Region) -> np.ndarray:
    """正規化領域 :class:`Region` で切り出す。"""
    arr = np.asarray(frame)
    h, w = arr.shape[:2]
    left, top, right, bottom = region.to_pixels(w, h)
    return arr[top:bottom, left:right]


def center_brightness(gray: np.ndarray, fraction: float = 0.12) -> float:
    """画面中央 fraction 四方の平均輝度(0-255)。

    発砲時のマズルフラッシュや着弾エフェクトは画面中央付近を明るくするため、
    この値の時間的な跳ね上がりが「撃った」手がかりになる。
    """
    h, w = gray.shape[:2]
    ch = max(1, int(h * fraction))
    cw = max(1, int(w * fraction))
    top = (h - ch) // 2
    left = (w - cw) // 2
    patch = gray[top : top + ch, left : left + cw]
    return float(patch.mean())


def _best_shift_1d(ref: np.ndarray, cur: np.ndarray, max_shift: int) -> int:
    """1次元プロファイル同士の最適な整数シフトを返す.

    cur を右(正方向)へ s だけずらすと ref に最もよく重なる、その s を探す。
    正規化相互相関(NCC)の最大点を採用する。ref/cur は同じ長さの1次元配列。
    """
    ref = ref - ref.mean()
    cur = cur - cur.mean()
    n = ref.shape[0]
    ref_norm = float(np.sqrt(np.dot(ref, ref)))
    if ref_norm == 0.0:
        return 0

    best_score = -np.inf
    best_shift = 0
    for s in range(-max_shift, max_shift + 1):
        # cur を s だけずらして重なる区間だけで相関を取る。
        if s >= 0:
            a = ref[s:n]
            b = cur[0 : n - s]
        else:
            a = ref[0 : n + s]
            b = cur[-s:n]
        if a.shape[0] < max(4, n // 4):
            continue  # 重なりが小さすぎる区間は信頼できないので除外
        b_norm = float(np.sqrt(np.dot(b, b)))
        if b_norm == 0.0:
            continue
        score = float(np.dot(a, b)) / (float(np.sqrt(np.dot(a, a))) * b_norm + 1e-9)
        if score > best_score:
            best_score = score
            best_shift = s
    return best_shift


def estimate_view_shift(
    prev_gray: np.ndarray,
    gray: np.ndarray,
    max_shift: int = 40,
    downscale: int = 4,
) -> tuple[float, float]:
    """連続2フレーム間の視点移動量 (dx, dy) をピクセルで推定する.

    FPS では視点を回すと画面全体が一様に流れる。列平均プロファイル(横方向の
    明暗パターン)の水平シフトが左右の振り(ヨー)、行平均プロファイルの垂直
    シフトが上下の振り(ピッチ)に対応する。これを1次元相互相関で求める。

    返す dx は「新フレームで画面が右へ流れた量」= 視点を左へ振った量の符号付き値。
    大きさ(絶対値)だけを速度・フリック判定に使うので符号規約は緩く扱う。

    downscale で間引いてから相関を取ることで速度と頑健性を上げる(ノイズや
    細部の影響を減らす)。max_shift は間引き後の探索幅。
    """
    pg = to_gray(prev_gray)
    g = to_gray(gray)
    if pg.shape != g.shape:
        raise ValueError("フレームサイズが一致していません")

    if downscale > 1:
        pg = pg[::downscale, ::downscale]
        g = g[::downscale, ::downscale]

    col_ref = pg.mean(axis=0)  # 長さ W'
    col_cur = g.mean(axis=0)
    row_ref = pg.mean(axis=1)  # 長さ H'
    row_cur = g.mean(axis=1)

    dx = _best_shift_1d(col_ref, col_cur, max_shift) * downscale
    dy = _best_shift_1d(row_ref, row_cur, max_shift) * downscale
    return float(dx), float(dy)
