"""指標・イベント → コーチング(アドバイス)とスコア.

各ルールは「集計指標(と必要ならイベント)を見て、閾値を超えたら Advice を1件返す」
純関数。閾値と文言はここに集約し、なぜその指摘が出たかを evidence(根拠数値)に
必ず残す。判定に使う指標が OCR 由来(体力・残弾)で欠損している場合、そのルールは
黙ってスキップする。
"""
from __future__ import annotations

from fpscoach.models import (
    SEVERITY_WEIGHT,
    Advice,
    Category,
    CoachingReport,
    GameEvent,
    SessionMetrics,
    Severity,
)

# 発砲がこの回数未満だと撃ち合い系の指標は不安定なので、エイム系ルールは控える。
_MIN_SHOTS_FOR_AIM = 4

# ゲーム固有の層(OW2 など)がヒーローに合わせて差し替える汎用ルールのタイトル。
# 文字列で参照できるよう定数化しておく。
TITLE_MOVING_FIRE = "撃ち合いで止まれていない"
TITLE_TOO_PASSIVE = "動きが少なく交戦も少ない"


def _rule_moving_fire(m: SessionMetrics) -> Advice | None:
    if m.shots_fired < _MIN_SHOTS_FOR_AIM:
        return None
    if m.shots_while_moving_ratio >= 0.5:
        sev = Severity.MAJOR if m.shots_while_moving_ratio >= 0.7 else Severity.MINOR
        return Advice(
            category=Category.AIM,
            severity=sev,
            title=TITLE_MOVING_FIRE,
            message=(
                "発砲の多くが視点を動かしながらで、弾がブレやすい状態です。"
                "撃つ直前に一瞬止まる(カウンターストレイフ/立ち止まり)ことを意識すると、"
                "初弾の精度が大きく上がります。"
            ),
            evidence=(
                f"動きながらの発砲 {m.shots_while_moving_ratio*100:.0f}% "
                f"(静止発砲 {m.stationary_fire_ratio*100:.0f}%, 発砲{m.shots_fired}回)"
            ),
        )
    return None


def _rule_spin(m: SessionMetrics) -> Advice | None:
    if m.spin_ratio >= 0.12:
        sev = Severity.MAJOR if m.spin_ratio >= 0.22 else Severity.MINOR
        return Advice(
            category=Category.MOVEMENT,
            severity=sev,
            title="視点を振り回しすぎ",
            message=(
                "高速で視点を振り回している時間が長く、敵を見失いやすく被弾も増えます。"
                "クリアリングは一度に一方向ずつ、クロスヘアは常に頭の高さのラインへ置いて、"
                "必要な分だけ振るようにしましょう。"
            ),
            evidence=f"高速旋回の時間割合 {m.spin_ratio*100:.0f}%",
        )
    return None


def _rule_jittery_aim(m: SessionMetrics) -> Advice | None:
    # 常時こまかく視点が動いている=クロスヘアが落ち着かない。
    if m.avg_view_speed >= 12.0 and m.spin_ratio < 0.12:
        return Advice(
            category=Category.AIM,
            severity=Severity.MINOR,
            title="クロスヘアが落ち着いていない",
            message=(
                "常に細かく視点が動いており、狙う瞬間にブレやすいです。"
                "移動していないときは視点を止め、角や射線に対して置きエイムを作る練習が有効です。"
            ),
            evidence=f"平均視点速度 {m.avg_view_speed:.1f}px/f",
        )
    return None


def _rule_too_passive(m: SessionMetrics) -> Advice | None:
    if m.idle_ratio >= 0.6 and m.shots_fired <= 3:
        return Advice(
            category=Category.POSITIONING,
            severity=Severity.INFO,
            title=TITLE_TOO_PASSIVE,
            message=(
                "静止している時間が長く、交戦回数も少なめです。守り重視なら悪くありませんが、"
                "情報を取りに行く・有利ポジションを詰めるなど、能動的な行動も混ぜてみましょう。"
            ),
            evidence=f"静止時間割合 {m.idle_ratio*100:.0f}%, 発砲{m.shots_fired}回",
        )
    return None


def _rule_empty_engagements(m: SessionMetrics) -> Advice | None:
    if m.empty_engagements is None:
        return None
    if m.empty_engagements >= 1:
        sev = Severity.MAJOR if m.empty_engagements >= 2 else Severity.MINOR
        return Advice(
            category=Category.RESOURCE,
            severity=sev,
            title="弾切れ状態での交戦",
            message=(
                "残弾が少ない状態での撃ち合いが見られます。交戦が途切れた隙・安全な位置で"
                "こまめにリロードし、撃ち合いに残弾フルで入る癖をつけましょう。"
            ),
            evidence=f"弾切れ交戦 {m.empty_engagements}回",
        )
    return None


def _rule_low_hp_engagements(m: SessionMetrics) -> Advice | None:
    if m.low_hp_engagements is None:
        return None
    if m.low_hp_engagements >= 2:
        return Advice(
            category=Category.POSITIONING,
            severity=Severity.MAJOR,
            title="低体力での無理な交戦",
            message=(
                "体力が減った状態での交戦が多いです。不利な体力では一度引いて回復・リセットし、"
                "有利な状況を作ってから撃ち合う判断を増やすと生存率が上がります。"
            ),
            evidence=f"低体力での交戦 {m.low_hp_engagements}回",
        )
    return None


def _rule_deaths(m: SessionMetrics) -> Advice | None:
    if m.deaths is None or m.deaths == 0 or m.duration_seconds <= 0:
        return None
    per_min = m.deaths / (m.duration_seconds / 60.0)
    if per_min >= 1.0:
        sev = Severity.MAJOR if per_min >= 1.5 else Severity.MINOR
        return Advice(
            category=Category.POSITIONING,
            severity=sev,
            title="デス数が多い",
            message=(
                "単位時間あたりのデスが多めです。射線管理・アングル取り・退き際を見直し、"
                "『撃ち勝てる状況だけで撃つ』意識で不要なデスを減らしましょう。"
            ),
            evidence=f"約 {per_min:.1f} デス/分 (計{m.deaths})",
        )
    return None


# 適用するルール一覧(順序はレポートの基本順序にも使う)。
_RULES = [
    _rule_moving_fire,
    _rule_jittery_aim,
    _rule_spin,
    _rule_low_hp_engagements,
    _rule_empty_engagements,
    _rule_deaths,
    _rule_too_passive,
]


def evaluate(m: SessionMetrics, exclude_titles: frozenset[str] = frozenset()) -> list[Advice]:
    """指標に全ルールを適用し、発火したアドバイスを重要度順に返す.

    exclude_titles にタイトルを渡すと、その汎用ルールの結果を除外できる。
    ゲーム固有の層(OW2 など)がヒーローに合わせて差し替えるときに使う。
    """
    advice = [
        a
        for rule in _RULES
        if (a := rule(m)) is not None and a.title not in exclude_titles
    ]
    advice.sort(key=lambda a: SEVERITY_WEIGHT[a.severity], reverse=True)
    return advice


def sort_advice(advice: list[Advice]) -> list[Advice]:
    """アドバイスを重大度の高い順に並べ替える(ゲーム固有層との合流用)。"""
    return sorted(advice, key=lambda a: SEVERITY_WEIGHT[a.severity], reverse=True)


def compute_score(advice: list[Advice]) -> int:
    """アドバイスの重大度からスコア(0-100, 高いほど良い)を算出する。"""
    penalty = sum(SEVERITY_WEIGHT[a.severity] for a in advice) * 6
    return int(max(0, min(100, 100 - penalty)))


def build_report(
    source: str,
    metrics: SessionMetrics,
    events: list[GameEvent],
) -> CoachingReport:
    """指標・イベントからコーチングレポートを組み立てる。"""
    advice = evaluate(metrics)
    if not advice:
        # 何も指摘が無い=概ね良好。前向きな1件を添える。
        advice = [
            Advice(
                category=Category.GENERAL,
                severity=Severity.INFO,
                title="大きな課題は見当たりません",
                message=(
                    "計測した範囲では目立った悪癖は検出されませんでした。"
                    "この録画からは基礎が安定しています。より長い録画や別の場面でも確認してみましょう。"
                ),
                evidence="",
            )
        ]
    score = compute_score(evaluate(metrics))  # 発火分のみで採点(前向き1件は減点しない)
    return CoachingReport(
        source=source,
        score=score,
        metrics=metrics,
        advice=advice,
        events=events,
    )
