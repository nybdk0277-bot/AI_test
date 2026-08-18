"""fpscoach.vision の基本処理を合成フレームで検証する。"""
import numpy as np

from fpscoach.models import Region
from fpscoach.vision.core import center_brightness, estimate_view_shift, region_crop, to_gray


def _pattern(h=120, w=160):
    """列方向・行方向の両方に構造を持つ合成フレーム(uint8, RGB)。"""
    x = np.arange(w)
    y = np.arange(h)
    col = 60 * np.sin(2 * np.pi * x / w * 4)  # 横方向の縞(列プロファイルに構造)
    row = 40 * np.sin(2 * np.pi * y / h * 3)  # 縦方向の縞(行プロファイルに構造)
    field = 128 + col[None, :] + row[:, None]
    gray = np.clip(field, 0, 255).astype(np.uint8)
    return np.stack([gray, gray, gray], axis=2)


def test_to_gray_shapes():
    color = _pattern()
    gray = to_gray(color)
    assert gray.shape == color.shape[:2]
    # グレースケールは2次元入力もそのまま受ける。
    assert to_gray(gray).shape == gray.shape


def test_estimate_view_shift_recovers_horizontal_pan():
    frame = _pattern()
    shifted = np.roll(frame, 12, axis=1)  # 右へ12px パン相当
    dx, dy = estimate_view_shift(frame, shifted)
    assert abs(abs(dx) - 12) <= 4  # 概ね12pxを復元(downscale=4の粒度)
    assert abs(dy) <= 4  # 縦方向はほぼ動いていない


def test_estimate_view_shift_recovers_vertical_pan():
    frame = _pattern()
    shifted = np.roll(frame, 8, axis=0)  # 下へ8px
    dx, dy = estimate_view_shift(frame, shifted)
    assert abs(abs(dy) - 8) <= 4
    assert abs(dx) <= 4


def test_estimate_view_shift_static_is_zero():
    frame = _pattern()
    dx, dy = estimate_view_shift(frame, frame.copy())
    assert dx == 0 and dy == 0


def test_center_brightness_and_crop():
    h, w = 100, 100
    frame = np.zeros((h, w), dtype=np.uint8)
    frame[40:60, 40:60] = 255  # 中央を明るく
    assert center_brightness(frame) > 200
    dark = np.zeros((h, w), dtype=np.uint8)
    assert center_brightness(dark) == 0

    crop = region_crop(frame, Region(0.4, 0.4, 0.2, 0.2))
    assert crop.shape == (20, 20)
    assert crop.mean() == 255
