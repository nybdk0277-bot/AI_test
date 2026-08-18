"""OW2 知識層(ヒーローDB・ヒーロー別コーチング)の検証。"""
import numpy as np

from fpscoach.games.ow2 import all_heroes, coaching as ow2, find_hero
from fpscoach.games.ow2.heroes import AimType, Mobility, Role
from fpscoach.ingest.sources import ArrayFrameSource
from fpscoach.models import Category, SessionMetrics, Severity
from fpscoach.pipeline import analyze_source


def test_find_hero_by_english_japanese_and_alias():
    assert find_hero("Cassidy").role == Role.DAMAGE
    assert find_hero("cassidy") is find_hero("Cassidy")
    assert find_hero("キャスディ") is find_hero("Cassidy")
    assert find_hero("mccree") is find_hero("Cassidy")  # 別名
    assert find_hero("  ana  ").role == Role.SUPPORT  # 前後空白を無視
    assert find_hero("存在しない") is None


def test_roster_has_all_three_roles():
    roles = {h.role for h in all_heroes()}
    assert roles == {Role.TANK, Role.DAMAGE, Role.SUPPORT}
    assert len(all_heroes()) >= 30


def test_hitscan_moving_fire_is_major():
    cassidy = find_hero("Cassidy")
    assert cassidy.aim_type == AimType.HITSCAN
    m = SessionMetrics(shots_fired=10, shots_while_moving_ratio=0.8, stationary_fire_ratio=0.2)
    advice = ow2.evaluate(m, cassidy)
    stop = [a for a in advice if a.title == "止め撃ちができていない"]
    assert stop and stop[0].severity == Severity.MAJOR


def test_beam_hero_not_penalized_for_moving_fire():
    winston = find_hero("Winston")
    assert winston.aim_type == AimType.BEAM
    m = SessionMetrics(shots_fired=10, shots_while_moving_ratio=0.9, stationary_fire_ratio=0.1)
    advice = ow2.evaluate(m, winston)
    # ビームは動き撃ちOKなので止め撃ち指摘は出ない。
    assert not any(a.title == "止め撃ちができていない" for a in advice)


def test_flanker_penalized_for_standing_still():
    tracer = find_hero("Tracer")
    assert tracer.mobility == Mobility.HIGH
    m = SessionMetrics(shots_fired=6, stationary_fire_ratio=1.0, idle_ratio=0.7)
    advice = ow2.evaluate(m, tracer)
    assert any(a.title == "機動力を活かせていない" for a in advice)


def test_low_mobility_not_flagged_for_standing_still():
    cassidy = find_hero("Cassidy")  # 低機動
    m = SessionMetrics(shots_fired=6, stationary_fire_ratio=1.0, idle_ratio=0.7)
    advice = ow2.evaluate(m, cassidy)
    assert not any(a.title == "機動力を活かせていない" for a in advice)


def test_tank_passive_presence_rule():
    rein = find_hero("Reinhardt")
    assert rein.role == Role.TANK
    m = SessionMetrics(shots_fired=1, idle_ratio=0.7)
    advice = ow2.evaluate(m, rein)
    assert any(a.title == "前線を作れていない" for a in advice)


def test_support_survival_rule_with_ocr():
    ana = find_hero("Ana")
    m = SessionMetrics(
        duration_seconds=120, shots_fired=8, stationary_fire_ratio=1.0,
        low_hp_engagements=3, deaths=3,
    )
    advice = ow2.evaluate(m, ana)
    surv = [a for a in advice if a.category == Category.POSITIONING and "位置取り" in a.title]
    assert surv and surv[0].severity == Severity.MAJOR


def test_flanker_minor_spin_is_dropped():
    genji = find_hero("Genji")  # 高機動
    # spin_ratio 0.15 は汎用ルールだと MINOR の「振り回しすぎ」を出すが、高機動では落とす。
    m = SessionMetrics(shots_fired=8, stationary_fire_ratio=1.0, spin_ratio=0.15)
    advice = ow2.evaluate(m, genji)
    assert not any(a.title == "視点を振り回しすぎ" for a in advice)


def test_build_report_sets_hero_context_and_notes():
    cassidy = find_hero("Cassidy")
    m = SessionMetrics(duration_seconds=30, sample_count=360, sample_fps=12,
                       shots_fired=10, shots_while_moving_ratio=0.8, stationary_fire_ratio=0.2)
    report = ow2.build_report("clip.mp4", m, [], cassidy)
    assert report.game == "ow2"
    assert report.hero == "Cassidy"
    assert report.notes  # ヒーロー基礎ガイドが入る
    assert 0 <= report.score <= 100


def test_pipeline_end_to_end_with_hero():
    frames = [np.full((80, 100, 3), 40, dtype=np.uint8) for _ in range(12)]
    src = ArrayFrameSource(frames, fps=12.0)
    report = analyze_source(src, source_name="synthetic", hero=find_hero("Tracer"))
    assert report.game == "ow2"
    assert report.hero == "Tracer"
    assert report.notes
