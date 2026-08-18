"""録画のフレーム供給(フレームソース)。"""
from __future__ import annotations

from fpscoach.ingest.sources import (
    ArrayFrameSource,
    FrameSource,
    VideoFrameSource,
    open_video,
)

__all__ = [
    "FrameSource",
    "ArrayFrameSource",
    "VideoFrameSource",
    "open_video",
]
