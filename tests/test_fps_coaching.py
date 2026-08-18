"""コーチングルール・スコア・レポート出力・OCRイベントの検証。"""
from fpscoach.analysis.events import detect_events
from fpscoach.coaching.report import render_json, render_markdown
from fpscoach.coaching.rules import build_report, compute_score, evaluate
from fpscoach.models import (
    Category,
    EventKind,
    FrameSample,
    SessionMetrics,
    Severity,
)


def test_moving_fire_rule_fires():
    m = SessionMetrics(shots_fired=10, shots_while_moving_ratio=0.8, stationary_fire_ratio=0.2)
    advice = evaluate(m)
    assert any(a.category == Category.AIM and "止まれ" in a.title for a in advice)


def test_moving_fire_rule_ignored_with_too_few_shots():
    m = SessionMetrics(shots_fired=2, shots_while_moving_ratio=0.9)
    advice = evaluate(m)
    assert not any("止まれ" in a.title for a in advice)


def test_spin_rule_fires_and_scales_severity():
    minor = evaluate(SessionMetrics(spin_ratio=0.15))
    major = evaluate(SessionMetrics(spin_ratio=0.3))
    assert any(a.category == Category.MOVEMENT for a in minor)
    sev_minor = [a for a in minor if a.category == Category.MOVEMENT][0].severity
    sev_major = [a for a in major if a.category == Category.MOVEMENT][0].severity
    assert sev_minor == Severity.MINOR
    assert sev_major == Severity.MAJOR


def test_ocr_rules_skip_when_no_ocr():
    # 体力/残弾が None(OCR無効)なら該当ルールは発火しない。
    m = SessionMetrics(shots_fired=8, stationary_fire_ratio=1.0)
    advice = evaluate(m)
    assert not any(a.category == Category.RESOURCE for a in advice)
    assert not any("低体力" in a.title for a in advice)


def test_low_hp_and_empty_engagement_rules_fire_with_ocr():
    m = SessionMetrics(
        shots_fired=8,
        stationary_fire_ratio=1.0,
        low_hp_engagements=3,
        empty_engagements=2,
    )
    advice = evaluate(m)
    assert any("低体力" in a.title for a in advice)
    assert any(a.category == Category.RESOURCE for a in advice)


def test_score_decreases_with_more_problems():
    clean = compute_score(evaluate(SessionMetrics(shots_fired=8, stationary_fire_ratio=1.0)))
    bad = compute_score(
        evaluate(
            SessionMetrics(
                shots_fired=12,
                shots_while_moving_ratio=0.9,
                stationary_fire_ratio=0.1,
                spin_ratio=0.3,
                low_hp_engagements=3,
                empty_engagements=2,
            )
        )
    )
    assert clean == 100
    assert bad < clean
    assert 0 <= bad <= 100


def test_build_report_gives_positive_advice_when_clean():
    m = SessionMetrics(
        duration_seconds=30, sample_count=360, sample_fps=12,
        shots_fired=6, stationary_fire_ratio=1.0, idle_ratio=0.3,
    )
    report = build_report("clip.mp4", m, [])
    assert report.score == 100
    assert report.advice
    assert report.advice[0].category == Category.GENERAL


def test_render_markdown_contains_key_sections():
    m = SessionMetrics(duration_seconds=30, sample_count=360, sample_fps=12,
                       shots_fired=10, shots_while_moving_ratio=0.8, stationary_fire_ratio=0.2)
    report = build_report("clip.mp4", m, [])
    md = render_markdown(report)
    assert "総合スコア" in md
    assert "アドバイス" in md
    assert "計測指標" in md
    assert "clip.mp4" in md
    # JSON 出力も壊れていないこと。
    assert '"score"' in render_json(report)


def test_detect_events_reload_and_death_from_ocr_series():
    # 残弾: 減っていって回復(リロード)、体力: 高→0付近(デス)
    samples = [
        FrameSample(index=0, timestamp=0.0, health=100, ammo=30),
        FrameSample(index=1, timestamp=0.5, health=80, ammo=10),
        FrameSample(index=2, timestamp=1.0, health=60, ammo=2),
        FrameSample(index=3, timestamp=1.5, health=60, ammo=30),  # リロード
        FrameSample(index=4, timestamp=2.0, health=3, ammo=28),   # デス
    ]
    events = detect_events(samples)
    assert any(e.kind == EventKind.RELOAD for e in events)
    assert any(e.kind == EventKind.DEATH for e in events)
