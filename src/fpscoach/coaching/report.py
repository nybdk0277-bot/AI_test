"""コーチングレポートの整形出力(Markdown / JSON)。"""
from __future__ import annotations

import json

from fpscoach.models import Category, CoachingReport, EventKind, Severity

_SEVERITY_LABEL = {
    Severity.CRITICAL: "重大",
    Severity.MAJOR: "要改善",
    Severity.MINOR: "軽微",
    Severity.INFO: "情報",
}

_CATEGORY_LABEL = {
    Category.AIM: "エイム",
    Category.MOVEMENT: "動き",
    Category.POSITIONING: "立ち回り",
    Category.RESOURCE: "リソース管理",
    Category.GENERAL: "総合",
}

_EVENT_LABEL = {
    EventKind.FLICK: "フリック",
    EventKind.SPIN: "旋回",
    EventKind.FIRE: "発砲",
    EventKind.RELOAD: "リロード",
    EventKind.DEATH: "デス",
    EventKind.LOW_HP: "低体力交戦",
}


def _score_comment(score: int) -> str:
    if score >= 85:
        return "基礎が安定しています。細部を詰めてさらに伸ばしましょう。"
    if score >= 70:
        return "おおむね良好。いくつかの癖を直すと勝率に直結します。"
    if score >= 50:
        return "伸びしろが大きい状態。まず要改善の項目から取り組みましょう。"
    return "基礎の立て直しが最優先。要改善項目を1つずつ潰していきましょう。"


def render_markdown(report: CoachingReport) -> str:
    m = report.metrics
    lines: list[str] = []
    lines.append(f"# FPS コーチングレポート")
    lines.append("")
    lines.append(f"- 対象: `{report.source}`")
    if report.game:
        game_label = {"ow2": "Overwatch 2"}.get(report.game, report.game)
        ctx = game_label
        if report.hero:
            ctx += f" / ヒーロー: {report.hero}"
        lines.append(f"- ゲーム: {ctx}")
    lines.append(f"- 解析時間: {m.duration_seconds:.1f} 秒 "
                 f"({m.sample_count} フレーム / {m.sample_fps:.1f} fps 相当)")
    lines.append("")
    lines.append(f"## 総合スコア: {report.score} / 100")
    lines.append("")
    lines.append(_score_comment(report.score))
    lines.append("")

    # --- アドバイス ---
    lines.append("## アドバイス")
    lines.append("")
    for i, a in enumerate(report.advice, 1):
        sev = _SEVERITY_LABEL[a.severity]
        cat = _CATEGORY_LABEL[a.category]
        lines.append(f"### {i}. [{sev}/{cat}] {a.title}")
        lines.append("")
        lines.append(a.message)
        if a.evidence:
            lines.append("")
            lines.append(f"> 根拠: {a.evidence}")
        lines.append("")

    # --- ヒーロー基礎ガイド(録画とは独立した一般知識) ---
    if report.notes:
        lines.append("## ヒーロー基礎ガイド")
        lines.append("")
        lines.append("_※以下は選んだヒーローに基づく一般的な指針で、録画の計測結果ではありません。_")
        lines.append("")
        for note in report.notes:
            lines.append(f"- {note}")
        lines.append("")

    # --- 指標 ---
    lines.append("## 計測指標")
    lines.append("")
    lines.append("| 指標 | 値 | 意味 |")
    lines.append("|---|---|---|")
    lines.append(f"| 平均視点速度 | {m.avg_view_speed:.1f} px/f | 小さいほど視点が安定 |")
    lines.append(f"| 視点速度P95 | {m.p95_view_speed:.1f} px/f | フリックの鋭さの目安 |")
    lines.append(f"| フリック回数 | {m.flick_count} | 急な視点移動の回数 |")
    lines.append(f"| 高速旋回の割合 | {m.spin_ratio*100:.0f}% | 低いほど良い |")
    lines.append(f"| 静止時間の割合 | {m.idle_ratio*100:.0f}% | 高すぎると受け身 |")
    lines.append(f"| 発砲回数 | {m.shots_fired} | 検出した発砲(バースト)数 |")
    lines.append(f"| 静止して発砲 | {m.stationary_fire_ratio*100:.0f}% | 高いほど良い |")
    if m.deaths is not None:
        lines.append(f"| デス数 | {m.deaths} | HUD体力から検出 |")
    if m.reloads is not None:
        lines.append(f"| リロード回数 | {m.reloads} | HUD残弾から検出 |")
    if m.low_hp_engagements is not None:
        lines.append(f"| 低体力交戦 | {m.low_hp_engagements} | 少ないほど良い |")
    if m.empty_engagements is not None:
        lines.append(f"| 弾切れ交戦 | {m.empty_engagements} | 少ないほど良い |")
    lines.append("")

    # --- 主要イベント ---
    if report.events:
        lines.append("## 主なイベント(時刻順)")
        lines.append("")
        lines.append("| 時刻 | 種類 | 詳細 |")
        lines.append("|---|---|---|")
        for e in report.events[:40]:
            label = _EVENT_LABEL.get(e.kind, e.kind.value)
            ts = f"{e.start:.1f}s"
            if e.end > e.start:
                ts = f"{e.start:.1f}–{e.end:.1f}s"
            lines.append(f"| {ts} | {label} | {e.detail} |")
        if len(report.events) > 40:
            lines.append(f"| … | | 他 {len(report.events) - 40} 件 |")
        lines.append("")

    lines.append("---")
    lines.append("")
    lines.append(
        "_この解析は録画から自動計測した傾向です。数値はゲーム・解像度・HUD設定に依存する"
        "ため、絶対値よりも録画間の変化を追うのに向いています。_"
    )
    lines.append("")
    return "\n".join(lines)


def render_json(report: CoachingReport) -> str:
    return json.dumps(report.to_dict(), ensure_ascii=False, indent=2)
