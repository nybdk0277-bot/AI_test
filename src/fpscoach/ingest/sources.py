"""録画からフレームを供給する仕組み.

解析側は「(index, timestamp, frame)を順に返すイテレータ」だけに依存させ、
実体が本物の動画ファイルなのか、テスト用の合成配列なのかを気にしなくてよい
ようにする(:class:`FrameSource` プロトコル)。

* :class:`VideoFrameSource` … OpenCV で mp4 等をデコードし、目標fpsに間引く。
* :class:`ArrayFrameSource` … 事前に用意した numpy 配列列を返す(テスト・合成用)。

OpenCV は任意依存とし、未インストールなら :func:`open_video` が分かりやすい
エラーを出す。
"""
from __future__ import annotations

from typing import Iterable, Iterator, Protocol, runtime_checkable

import numpy as np


@runtime_checkable
class FrameSource(Protocol):
    """フレーム供給の共通インタフェース。"""

    @property
    def fps(self) -> float:
        """標本化後の実効フレームレート(1秒あたりの供給フレーム数)。"""
        ...

    def frames(self) -> Iterator[tuple[int, float, np.ndarray]]:
        """(index, timestamp秒, frame配列) を先頭から順に返す。"""
        ...


class ArrayFrameSource:
    """メモリ上のフレーム列を供給する(主にテスト・合成映像用)。"""

    def __init__(self, frames: Iterable[np.ndarray], fps: float = 30.0):
        self._frames = [np.asarray(f) for f in frames]
        self._fps = float(fps)

    @property
    def fps(self) -> float:
        return self._fps

    def frames(self) -> Iterator[tuple[int, float, np.ndarray]]:
        dt = 1.0 / self._fps if self._fps > 0 else 0.0
        for i, frame in enumerate(self._frames):
            yield i, i * dt, frame


class VideoFrameSource:
    """OpenCV で動画ファイルをデコードし、目標fpsに間引いて供給する.

    録画は 60fps などで撮られていることが多いが、視点移動やHUDの解析には
    10〜15fps もあれば十分で、間引くことで解析が数倍速くなる。
    """

    def __init__(self, path: str, target_fps: float = 12.0):
        try:
            import cv2  # type: ignore
        except ImportError as exc:  # pragma: no cover - 環境依存
            raise RuntimeError(
                "動画のデコードには OpenCV が必要です。`pip install opencv-python-headless` "
                "を実行してください(テストや合成フレームでの解析は不要)。"
            ) from exc

        self._cv2 = cv2
        self._path = path
        cap = cv2.VideoCapture(path)
        if not cap.isOpened():
            cap.release()
            raise FileNotFoundError(f"動画を開けませんでした: {path}")
        self._cap = cap
        src_fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        self._src_fps = float(src_fps) if src_fps and src_fps > 0 else 30.0
        self._target_fps = float(target_fps)
        # 何フレームに1枚採用するか(1以上)。
        self._stride = max(1, int(round(self._src_fps / self._target_fps)))

    @property
    def fps(self) -> float:
        return self._src_fps / self._stride

    def frames(self) -> Iterator[tuple[int, float, np.ndarray]]:
        cv2 = self._cv2
        cap = self._cap
        try:
            raw_index = 0
            out_index = 0
            while True:
                ret, frame = cap.read()
                if not ret:
                    break
                if raw_index % self._stride == 0:
                    # BGR のまま返す(輝度換算は係数の順に依らずほぼ同じ)。
                    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                    timestamp = raw_index / self._src_fps
                    yield out_index, timestamp, rgb
                    out_index += 1
                raw_index += 1
        finally:
            cap.release()


def open_video(path: str, target_fps: float = 12.0) -> VideoFrameSource:
    """動画ファイルからフレームソースを作るショートカット。"""
    return VideoFrameSource(path, target_fps=target_fps)
