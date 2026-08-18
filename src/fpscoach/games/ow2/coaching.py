"""Overwatch 2 向けのコーチング調整.

汎用指標(視点移動・発砲・体力/残弾)は変わらないが、その「良し悪し」は
ヒーローで反転する。ここでは選んだヒーローの role / aim_type / mobility に応じて

* 「撃つとき止まれているか」の重みをエイム特性で変える
* 高機動ヒーローの静止しすぎ・低機動ヒーローの位置取りを見る
* タンクの前線維持、サポートの生存を role で見る
* 高機動ヒーローの視点振りは強みなので過剰に減点しない

といった調整を行い、さらにヒーロー/ロールの基礎ガイド(録画とは独立した一般知識)を
付ける。汎用ルールのうち普遍的に正しいもの(細かいエイムのブレ・低体力交戦・弾切れ・
デス過多)はそのまま再利用する。
"""
from __future__ import annotations

from fpscoach.coaching import rules
from fpscoach.games.ow2.heroes import (
    AIM_LABEL,
    MOBILITY_LABEL,
    ROLE_LABEL,
    AimType,
    Hero,
    Mobility,
    Role,
)
from fpscoach.models import (
    Advice,
    Category,
    CoachingReport,
    GameEvent,
    SessionMetrics,
    Severity,
)

_MIN_SHOTS = 4  # 撃ち合い系ルールを働かせる最低発砲数

# 撃つ瞬間の静止が命中にどれだけ効くか(1.0=最重要, 0=ほぼ無関係)。
_STOP_WEIGHT: dict[AimType, float] = {
    AimType.HITSCAN: 1.0,   # 即着弾。止まれないと当たらない
    AimType.PROJECTILE: 0.5,  # 偏差主体。多少動いても当たるが確定は静止が有利
    AimType.SHOTGUN: 0.5,   # 距離が主因だが、置き撃ちは有効
    AimType.BEAM: 0.0,      # 追尾。動きながら当て続けられる
    AimType.MELEE: 0.0,
}


def _rule_moving_fire(m: SessionMetrics, hero: Hero) -> Advice | None:
    """エイム特性を踏まえた「止まって撃てているか」。"""
    weight = _STOP_WEIGHT[hero.aim_type]
    if weight == 0.0 or m.shots_fired < _MIN_SHOTS:
        return None
    if m.shots_while_moving_ratio < 0.5:
        return None
    if hero.aim_type == AimType.HITSCAN:
        sev = Severity.MAJOR if m.shots_while_moving_ratio >= 0.7 else Severity.MINOR
        msg = (
            f"{hero.jp}はヒットスキャンで、撃つ瞬間の静止が命中に直結します。"
            "移動撃ちが多く弾がブレています。撃つ直前にキー入力を切って一瞬止まる"
            "(いわゆる止め撃ち)を徹底しましょう。近距離はストレイフしつつも、"
            "遠距離の確定は必ず静止して頭を狙います。"
        )
    else:
        sev = Severity.MINOR
        msg = (
            f"{hero.jp}は{AIM_LABEL[hero.aim_type]}ですが、確定を取りたい弾は静止して"
            "偏差を合わせると命中が安定します。動きながら撒くのは牽制に留め、"
            "決め所では止めて撃つ意識を持ちましょう。"
        )
    return Advice(
        category=Category.AIM,
        severity=sev,
        title="止め撃ちができていない",
        message=msg,
        evidence=(
            f"動きながらの発砲 {m.shots_while_moving_ratio*100:.0f}% "
            f"(静止発砲 {m.stationary_fire_ratio*100:.0f}%, 発砲{m.shots_fired}回)"
        ),
    )


def _rule_use_mobility(m: SessionMetrics, hero: Hero) -> Advice | None:
    """高機動ヒーローが静止しすぎ=強みを捨てている。"""
    if hero.mobility != Mobility.HIGH:
        return None
    if m.idle_ratio < 0.5:
        return None
    label = "フランカー/ダイブ" if hero.is_flanker else "高機動"
    return Advice(
        category=Category.MOVEMENT,
        severity=Severity.MINOR,
        title="機動力を活かせていない",
        message=(
            f"{hero.jp}は{label}ヒーローで、動き続けて角度と裏を取るのが強みです。"
            "静止している時間が長く、位置が読まれて撃たれやすくなっています。"
            "移動アビリティで射線を切りながら、有利な角度から仕掛けましょう。"
        ),
        evidence=f"静止時間の割合 {m.idle_ratio*100:.0f}%",
    )


def _rule_tank_presence(m: SessionMetrics, hero: Hero) -> Advice | None:
    """タンクが後ろすぎ・交戦不足=前線を作れていない。"""
    if hero.role != Role.TANK:
        return None
    if m.idle_ratio >= 0.6 and m.shots_fired <= 3:
        return Advice(
            category=Category.POSITIONING,
            severity=Severity.MINOR,
            title="前線を作れていない",
            message=(
                f"タンクの{hero.jp}は味方の前でスペースを作る役割です。静止が多く交戦も"
                "少なめで、味方が前に出られていない可能性があります。遮蔽を使って被弾を"
                "抑えつつ、押し引きで相手に圧をかけてスペースを取りに行きましょう。"
            ),
            evidence=f"静止時間 {m.idle_ratio*100:.0f}%, 発砲{m.shots_fired}回",
        )
    return None


def _rule_support_survival(m: SessionMetrics, hero: Hero) -> Advice | None:
    """サポートは生存が最重要。低体力交戦・デスが多いのは位置取りの問題(OCR時のみ)。"""
    if hero.role != Role.SUPPORT:
        return None
    problems = []
    if m.low_hp_engagements is not None and m.low_hp_engagements >= 2:
        problems.append(f"低体力での交戦{m.low_hp_engagements}回")
    if m.deaths is not None and m.duration_seconds > 0:
        per_min = m.deaths / (m.duration_seconds / 60.0)
        if per_min >= 1.0:
            problems.append(f"約{per_min:.1f}デス/分")
    if not problems:
        return None
    return Advice(
        category=Category.POSITIONING,
        severity=Severity.MAJOR,
        title="サポートの位置取りが前・危険寄り",
        message=(
            f"{hero.jp}はサポートで、生存してヒールと火力を出し続けることが最大の仕事です。"
            "危険な位置での交戦やデスが目立ちます。味方タンクの斜め後ろ、遮蔽と退路のある"
            "位置から回復し、ダイブされたら無理に撃ち返さず逃げ切ることを優先しましょう。"
        ),
        evidence=" / ".join(problems),
    )


_OW2_RULES = [
    _rule_moving_fire,
    _rule_use_mobility,
    _rule_tank_presence,
    _rule_support_survival,
]


def _reuse_generic(m: SessionMetrics, hero: Hero) -> list[Advice]:
    """普遍的に正しい汎用ルールを再利用する(ヒーロー差し替え分は除外)。"""
    # 止め撃ち(TITLE_MOVING_FIRE)と受け身(TITLE_TOO_PASSIVE)は OW2 側で差し替える。
    generic = rules.evaluate(
        m, exclude_titles=frozenset({rules.TITLE_MOVING_FIRE, rules.TITLE_TOO_PASSIVE})
    )
    if hero.mobility == Mobility.HIGH:
        # 高機動ヒーローの素早い視点振りは強み。軽微な「振り回しすぎ」は落とす。
        generic = [
            a
            for a in generic
            if not (a.title == "視点を振り回しすぎ" and a.severity == Severity.MINOR)
        ]
    return generic


def evaluate(m: SessionMetrics, hero: Hero) -> list[Advice]:
    """OW2 のヒーロー文脈で計測アドバイスを組み立てる(重大度順)。"""
    advice = [a for rule in _OW2_RULES if (a := rule(m, hero)) is not None]
    advice.extend(_reuse_generic(m, hero))
    return rules.sort_advice(advice)


def hero_guide(hero: Hero) -> list[str]:
    """録画とは独立した、ヒーロー/ロール/エイム特性の基礎ガイド(一般知識)。"""
    stop_note = {
        AimType.HITSCAN: "撃つ瞬間は必ず静止して命中を取る。",
        AimType.PROJECTILE: "偏差(リード)を読み、山なり・発射速度を体で覚える。",
        AimType.BEAM: "追尾ビームは動きながら当て続けられる。距離維持が要。",
        AimType.SHOTGUN: "有効距離まで詰めてから撃つ。距離管理が命中の主因。",
        AimType.MELEE: "間合い管理とアビリティの当て所が全て。",
    }[hero.aim_type]
    mobility_note = {
        Mobility.HIGH: "機動力が武器。動き続けて角度と裏を取り、静止で読まれない。",
        Mobility.MEDIUM: "要所で移動アビリティを温存し、退路を残して仕掛ける。",
        Mobility.LOW: "低機動ゆえ位置取りが命。射線と遮蔽を先に確保する。",
    }[hero.mobility]
    guide = [
        f"ロール({ROLE_LABEL[hero.role]}): "
        + {
            Role.TANK: "前線を作りスペースを管理する。突出と後退の判断が勝敗を分ける。",
            Role.DAMAGE: "キルとプレッシャーで数的有利を作る。無駄死にで火力を止めない。",
            Role.SUPPORT: "生存して回復と火力を継続する。位置取りとダイブ対処が最優先。",
        }[hero.role],
        f"エイム({AIM_LABEL[hero.aim_type]}): {stop_note}",
        f"機動({MOBILITY_LABEL[hero.mobility]}): {mobility_note}",
    ]
    if hero.note:
        guide.append(f"{hero.jp}のコツ: {hero.note}")
    return guide


def build_report(
    source: str,
    metrics: SessionMetrics,
    events: list[GameEvent],
    hero: Hero,
) -> CoachingReport:
    """OW2 ヒーロー文脈でコーチングレポートを組み立てる。"""
    advice = evaluate(metrics, hero)
    score = rules.compute_score(advice)
    if not advice:
        advice = [
            Advice(
                category=Category.GENERAL,
                severity=Severity.INFO,
                title="大きな課題は見当たりません",
                message=(
                    f"計測範囲では{hero.jp}の基礎に目立った悪癖は見られませんでした。"
                    "下のヒーロー基礎ガイドを詰めて、さらに伸ばしましょう。"
                ),
                evidence="",
            )
        ]
    return CoachingReport(
        source=source,
        score=score,
        metrics=metrics,
        advice=advice,
        events=events,
        game="ow2",
        hero=hero.name,
        notes=hero_guide(hero),
    )
