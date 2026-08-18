"""FPSコーチングで扱うデータモデル.

映像1本を解析する流れは

    録画 → フレーム標本化 → 各フレームの計測値(FrameSample)
        → 集計(SessionMetrics)+イベント抽出(GameEvent)
        → コーチング判定(Advice)→ レポート(CoachingReport)

となっており、この場に登場する値の型をここでまとめて定義する。
すべて標準ライブラリの dataclass で表現し、numpy 以外の重い依存を持たない。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class Category(str, Enum):
    """アドバイスの分類.

    FPS 上達の柱ごとに分け、レポートで章立てに使う。
    """

    AIM = "aim"  # エイム(視点移動・フリック・リコイル)
    MOVEMENT = "movement"  # 立ち回りの動き(ストッピング・過剰な視点振り)
    POSITIONING = "positioning"  # ポジション・体力管理
    RESOURCE = "resource"  # 弾薬・リロード管理
    GENERAL = "general"  # その他総合


class Severity(str, Enum):
    """指摘の重み。レポートの並び順とスコア減点に使う。"""

    INFO = "info"
    MINOR = "minor"
    MAJOR = "major"
    CRITICAL = "critical"


# 減点・並び替え用の重み(数値が大きいほど深刻)。
SEVERITY_WEIGHT: dict[Severity, int] = {
    Severity.INFO: 0,
    Severity.MINOR: 1,
    Severity.MAJOR: 3,
    Severity.CRITICAL: 6,
}


@dataclass(frozen=True)
class Region:
    """画面上の矩形領域を **0.0〜1.0 の正規化座標** で表す.

    解像度が変わっても同じレイアウトを使い回せるよう、ピクセルではなく割合で
    保持する。実ピクセルへの変換は :meth:`to_pixels` で行う。
    """

    x: float
    y: float
    w: float
    h: float

    def to_pixels(self, width: int, height: int) -> tuple[int, int, int, int]:
        """(left, top, right, bottom) のピクセル座標へ変換する。"""
        left = int(round(self.x * width))
        top = int(round(self.y * height))
        right = int(round((self.x + self.w) * width))
        bottom = int(round((self.y + self.h) * height))
        # 1px 以上・画面内に収める。
        left = max(0, min(left, width - 1))
        top = max(0, min(top, height - 1))
        right = max(left + 1, min(right, width))
        bottom = max(top + 1, min(bottom, height))
        return left, top, right, bottom


@dataclass
class FrameSample:
    """標本化した1フレームから読み取った計測値.

    値は「そのフレーム単体で観測できた事実」だけを持ち、解釈(良し悪し)は
    後段の集計・コーチングに委ねる。OCR が無効/読めなかった項目は None。
    """

    index: int
    timestamp: float  # 動画先頭からの秒数
    view_dx: float = 0.0  # 直前フレームからの水平視点移動量(ピクセル, 右が正)
    view_dy: float = 0.0  # 同・垂直移動量(下が正)
    view_speed: float = 0.0  # sqrt(dx^2 + dy^2)
    center_brightness: float = 0.0  # 画面中央の明るさ(0-255)。発砲/マズルフラッシュの手がかり
    is_firing: bool = False  # 中央の明滅から推定した発砲中フラグ
    health: Optional[int] = None  # HUD からの体力(OCR。無効時 None)
    ammo: Optional[int] = None  # HUD からの残弾(OCR。無効時 None)


class EventKind(str, Enum):
    FLICK = "flick"  # 急な視点移動(フリック)
    SPIN = "spin"  # 過剰に視点を振り回した区間
    FIRE = "fire"  # 発砲(と推定される)区間
    RELOAD = "reload"  # リロード(残弾が回復)
    DEATH = "death"  # 死亡(体力が0付近へ落下)
    LOW_HP = "low_hp"  # 低体力での交戦


@dataclass
class GameEvent:
    """時系列から抽出した出来事。start/end は秒。"""

    kind: EventKind
    start: float
    end: float
    detail: str = ""

    @property
    def duration(self) -> float:
        return max(0.0, self.end - self.start)


@dataclass
class SessionMetrics:
    """映像1本ぶんの集計指標.

    値の意味(良し悪しの向き)はコメントに明記する。
    """

    duration_seconds: float = 0.0
    sample_count: int = 0
    sample_fps: float = 0.0

    avg_view_speed: float = 0.0  # 平均視点移動速度(px/frame)
    p95_view_speed: float = 0.0  # 上位5%の速度。フリックの鋭さの目安
    flick_count: int = 0  # フリック回数
    spin_ratio: float = 0.0  # 過剰に視点を振り回していた時間の割合(高いほど悪い)
    idle_ratio: float = 0.0  # ほぼ静止していた時間の割合

    shots_fired: int = 0
    shots_while_moving_ratio: float = 0.0  # 発砲のうち視点が大きく動いていた割合(高いほど悪い=撃ち合いで止まれていない)
    stationary_fire_ratio: float = 0.0  # 発砲のうち静止して撃てていた割合(高いほど良い)

    # OCR が有効なときだけ埋まる。無効時は None のまま。
    deaths: Optional[int] = None
    reloads: Optional[int] = None
    low_hp_engagements: Optional[int] = None
    empty_engagements: Optional[int] = None  # 残弾0付近での交戦(リロード管理の失敗)

    def to_dict(self) -> dict:
        return {
            "duration_seconds": round(self.duration_seconds, 2),
            "sample_count": self.sample_count,
            "sample_fps": round(self.sample_fps, 2),
            "avg_view_speed": round(self.avg_view_speed, 2),
            "p95_view_speed": round(self.p95_view_speed, 2),
            "flick_count": self.flick_count,
            "spin_ratio": round(self.spin_ratio, 3),
            "idle_ratio": round(self.idle_ratio, 3),
            "shots_fired": self.shots_fired,
            "shots_while_moving_ratio": round(self.shots_while_moving_ratio, 3),
            "stationary_fire_ratio": round(self.stationary_fire_ratio, 3),
            "deaths": self.deaths,
            "reloads": self.reloads,
            "low_hp_engagements": self.low_hp_engagements,
            "empty_engagements": self.empty_engagements,
        }


@dataclass
class Advice:
    """1件のコーチング指摘.

    evidence には根拠となった数値を文字列で入れ、レポートで「なぜそう言えるか」を
    示せるようにする(ブラックボックスにしない)。
    """

    category: Category
    severity: Severity
    title: str
    message: str
    evidence: str = ""

    def to_dict(self) -> dict:
        return {
            "category": self.category.value,
            "severity": self.severity.value,
            "title": self.title,
            "message": self.message,
            "evidence": self.evidence,
        }


@dataclass
class CoachingReport:
    """最終成果物。スコア・指標・アドバイス・イベントを束ねる。"""

    source: str
    score: int  # 0-100(高いほど良い)
    metrics: SessionMetrics
    advice: list[Advice] = field(default_factory=list)
    events: list[GameEvent] = field(default_factory=list)
    # ゲーム固有の文脈(例: OW2)。汎用解析だけのときは None のまま。
    game: Optional[str] = None  # 例 "ow2"
    hero: Optional[str] = None  # 例 "Cassidy"
    # 録画から測ったものではなく、選んだヒーロー/ロールに基づく一般ガイド。
    # 計測アドバイス(advice)とは明確に分けて提示する。
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "source": self.source,
            "score": self.score,
            "game": self.game,
            "hero": self.hero,
            "metrics": self.metrics.to_dict(),
            "advice": [a.to_dict() for a in self.advice],
            "notes": list(self.notes),
            "events": [
                {
                    "kind": e.kind.value,
                    "start": round(e.start, 2),
                    "end": round(e.end, 2),
                    "detail": e.detail,
                }
                for e in self.events
            ],
        }
