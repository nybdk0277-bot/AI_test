"""Overwatch 2 のヒーロー知識ベース.

コーチングの意味づけはヒーローの **ロール・エイム特性・機動力** で大きく変わる。
例えばヒットスキャン(Cassidy/Ashe など)は「撃つ瞬間に止まる」ことが命中に直結するが、
ビーム(Winston/Moira など)は動きながら当て続けられる。ダイブ/フランカー
(Tracer/Genji など)は常時静止していること自体が悪手になる。

ここではその判断に必要な最小限の属性(role / aim_type / mobility)と、ヒーロー・
ロール・エイム特性ごとの一言ガイドを持つ。ロスターは更新され続けるため網羅性は
保証しないが、代表的なヒーローを収録している。名前は英日どちらでも引ける。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class Role(str, Enum):
    TANK = "tank"
    DAMAGE = "damage"
    SUPPORT = "support"


class AimType(str, Enum):
    HITSCAN = "hitscan"  # 即着弾。止まって撃つと当てやすい(Cassidy/Ashe/Widow…)
    PROJECTILE = "projectile"  # 発射物。偏差・山なりを読む(Pharah/Hanzo/Genji…)
    BEAM = "beam"  # 持続ビーム/近接追尾。動きながら当て続けられる(Winston/Moira/Sym…)
    SHOTGUN = "shotgun"  # 拡散近接。距離管理が命中の主因(Reaper/Roadhog…)
    MELEE = "melee"  # 近接主体(Reinhardt/Brigitte/Doomfist…)


class Mobility(str, Enum):
    LOW = "low"  # 位置取りで戦う。むやみに動くと隙になる
    MEDIUM = "medium"
    HIGH = "high"  # 機動力が武器。静止=読まれる・強みを捨てる


ROLE_LABEL = {Role.TANK: "タンク", Role.DAMAGE: "ダメージ", Role.SUPPORT: "サポート"}
AIM_LABEL = {
    AimType.HITSCAN: "ヒットスキャン",
    AimType.PROJECTILE: "プロジェクタイル",
    AimType.BEAM: "ビーム/追尾",
    AimType.SHOTGUN: "ショットガン",
    AimType.MELEE: "近接",
}
MOBILITY_LABEL = {Mobility.LOW: "低機動", Mobility.MEDIUM: "中機動", Mobility.HIGH: "高機動"}


@dataclass(frozen=True)
class Hero:
    name: str  # 英語表記(正規名)
    jp: str  # 日本語表記
    role: Role
    aim_type: AimType
    mobility: Mobility
    note: str = ""  # そのヒーロー特有の一言ガイド
    aliases: tuple[str, ...] = field(default_factory=tuple)

    @property
    def is_flanker(self) -> bool:
        """高機動のダメージ=フランカー/ダイブ寄りとみなす。"""
        return self.role == Role.DAMAGE and self.mobility == Mobility.HIGH


# 収録ヒーロー(代表的なロスター)。note は日本語の短いコツ。
_HEROES: list[Hero] = [
    # --- タンク ---
    Hero("D.Va", "D.Va", Role.TANK, AimType.SHOTGUN, Mobility.HIGH,
         "ブースターで詰めて拡散を押し付け、マトリックスは相手のクールダウンに合わせる。"),
    Hero("Doomfist", "ドゥームフィスト", Role.TANK, AimType.SHOTGUN, Mobility.HIGH,
         "パンチは孤立した敵を壁に叩き込む。ブロックで被弾を抑えつつ機動力を維持。",
         aliases=("doom",)),
    Hero("Junker Queen", "ジャンカー・クイーン", Role.TANK, AimType.SHOTGUN, Mobility.MEDIUM,
         "ナイフと叫びで出血を維持し、自己回復を回しながら前線を押す。",
         aliases=("junkerqueen", "queen", "jq")),
    Hero("Mauga", "マウガ", Role.TANK, AimType.HITSCAN, Mobility.MEDIUM,
         "二丁機銃で燃焼→暴走のシナジー。過剰な突っ込みは集中砲火を浴びる。"),
    Hero("Orisa", "オリーサ", Role.TANK, AimType.PROJECTILE, Mobility.LOW,
         "フォーティファイと回転で被弾を捌く。ヤリの投げ所を作って圧をかける。"),
    Hero("Ramattra", "ラマットラ", Role.TANK, AimType.MELEE, Mobility.LOW,
         "形態を切り替え、ネメシス時に前へ、通常時にシールドで凌ぐ。",
         aliases=("ram", "ramatra")),
    Hero("Reinhardt", "ラインハルト", Role.TANK, AimType.MELEE, Mobility.LOW,
         "シールドは味方の射線を潰さない角度で。チャージは孤立を狙い単独では振らない。",
         aliases=("rein",)),
    Hero("Roadhog", "ロードホッグ", Role.TANK, AimType.SHOTGUN, Mobility.LOW,
         "フックは確定コンボの間合いで。単独で前に出すぎると focus されやすい。",
         aliases=("hog",)),
    Hero("Sigma", "シグマ", Role.TANK, AimType.PROJECTILE, Mobility.MEDIUM,
         "岩とシールドで射線を作り、被弾はグラスプで回収して耐久に回す。"),
    Hero("Winston", "ウィンストン", Role.TANK, AimType.BEAM, Mobility.HIGH,
         "テスラは外さないので動きながらでOK。飛び込む相手とタイミングを厳選する。",
         aliases=("monkey",)),
    Hero("Wrecking Ball", "レッキング・ボール", Role.TANK, AimType.SHOTGUN, Mobility.HIGH,
         "転がりで裏を乱し、相手のクールダウンを吐かせてから味方と合わせる。",
         aliases=("hammond", "ball")),
    Hero("Zarya", "ザリア", Role.TANK, AimType.BEAM, Mobility.LOW,
         "バリアでチャージを溜め、高チャージ時に前へ。ビームは動きながら当て続けられる。"),
    # --- ダメージ ---
    Hero("Ashe", "アッシュ", Role.DAMAGE, AimType.HITSCAN, Mobility.MEDIUM,
         "スコープは立ち止まって撃つ。ダイナマイトで固めてからボブで詰める。"),
    Hero("Bastion", "バスティオン", Role.DAMAGE, AimType.HITSCAN, Mobility.LOW,
         "アサルトは動きながら、タートル形態は射線と退路を確保してから。"),
    Hero("Cassidy", "キャスディ", Role.DAMAGE, AimType.HITSCAN, Mobility.LOW,
         "撃つ瞬間は必ず静止。至近は右クリック、遠距離は単発の精度で削る。",
         aliases=("mccree", "cass")),
    Hero("Echo", "エコー", Role.DAMAGE, AimType.PROJECTILE, Mobility.HIGH,
         "飛行で高所と射線を取り、粘着→ビームのコンボで確定を取る。"),
    Hero("Genji", "ゲンジ", Role.DAMAGE, AimType.PROJECTILE, Mobility.HIGH,
         "手裏剣は偏差を読む。斬りは deflect と二段ジャンプで詰め、深追いは禁物。"),
    Hero("Hanzo", "ハンゾー", Role.DAMAGE, AimType.PROJECTILE, Mobility.MEDIUM,
         "矢は山なり。プリエイムで角待ちし、ソナーで位置を取ってから撃つ。"),
    Hero("Junkrat", "ジャンクラット", Role.DAMAGE, AimType.PROJECTILE, Mobility.MEDIUM,
         "跳ね返りで射線を曲げる。地雷で自分を飛ばし裏取りと逃げに使う。",
         aliases=("junk",)),
    Hero("Mei", "メイ", Role.DAMAGE, AimType.BEAM, Mobility.LOW,
         "ビームで足を止めてから確定。壁は射線・退路・味方の詰めを作る道具。"),
    Hero("Pharah", "ファラ", Role.DAMAGE, AimType.PROJECTILE, Mobility.HIGH,
         "空中から偏差でロケットを当てる。燃料管理で高度と回避を両立させる。"),
    Hero("Reaper", "リーパー", Role.DAMAGE, AimType.SHOTGUN, Mobility.HIGH,
         "至近距離で真価。シャドウステップ/レイスで裏に回り、タンクを溶かす。"),
    Hero("Sojourn", "ソジョーン", Role.DAMAGE, AimType.HITSCAN, Mobility.HIGH,
         "通常でエナジーを溜め、レールガンは静止して頭を狙う。スライドで機動を確保。"),
    Hero("Soldier: 76", "ソルジャー76", Role.DAMAGE, AimType.HITSCAN, Mobility.MEDIUM,
         "近〜中距離はバースト気味に。撃つ間は止まり、ヘリックスと走りで距離を管理。",
         aliases=("soldier", "soldier76", "76")),
    Hero("Sombra", "ソンブラ", Role.DAMAGE, AimType.HITSCAN, Mobility.HIGH,
         "ステルスで裏に回りハック→バーストで確定。孤立した的だけを狩る。"),
    Hero("Symmetra", "シンメトラ", Role.DAMAGE, AimType.BEAM, Mobility.MEDIUM,
         "ビームはチャージを維持して当て続ける。タレットで射線と情報を作る。",
         aliases=("sym",)),
    Hero("Torbjörn", "トールビョーン", Role.DAMAGE, AimType.PROJECTILE, Mobility.LOW,
         "タレットで射線を増やし、オーバーロードで撃ち合いとしぶとさを両立。",
         aliases=("torb",)),
    Hero("Tracer", "トレーサー", Role.DAMAGE, AimType.HITSCAN, Mobility.HIGH,
         "常に動いてブリンクで距離を詰め、至近で撃ち切り→リコールで生還する。"),
    Hero("Venture", "ヴェンチャー", Role.DAMAGE, AimType.PROJECTILE, Mobility.HIGH,
         "掘って潜行→急襲。ドリルの偏差を読み、地中で位置をリセットする。"),
    Hero("Widowmaker", "ウィドウメイカー", Role.DAMAGE, AimType.HITSCAN, Mobility.MEDIUM,
         "スコープは完全静止でヘッドを狙う。グラップルで角度と退路を確保。",
         aliases=("widow",)),
    # --- サポート ---
    Hero("Ana", "アナ", Role.SUPPORT, AimType.HITSCAN, Mobility.LOW,
         "撃つ瞬間は止まって命中を取る。ナノ/スリープの価値を見て後方から支える。"),
    Hero("Baptiste", "バティスト", Role.SUPPORT, AimType.PROJECTILE, Mobility.MEDIUM,
         "バーストの偏差を合わせ、イモータルは吐きどころを厳選。窓で味方の火力を底上げ。",
         aliases=("bap",)),
    Hero("Brigitte", "ブリギッテ", Role.SUPPORT, AimType.MELEE, Mobility.MEDIUM,
         "近接でパックを維持しつつ、シールドとバッシュでダイブを剥がす。",
         aliases=("brig",)),
    Hero("Illari", "イラリー", Role.SUPPORT, AimType.HITSCAN, Mobility.MEDIUM,
         "撃つ時は止めてチャージを命中に。回復ポッドは射線の通る安全地帯に置く。"),
    Hero("Juno", "ジュノ", Role.SUPPORT, AimType.PROJECTILE, Mobility.HIGH,
         "リングで味方を加速し、機動を活かして高所と射線を取り直す。"),
    Hero("Kiriko", "キリコ", Role.SUPPORT, AimType.PROJECTILE, Mobility.HIGH,
         "お札で回復しつつ、瞬歩で味方に合流。クナイのヘッドで火力にも貢献。",
         aliases=("kiri",)),
    Hero("Lifeweaver", "ライフウィーバー", Role.SUPPORT, AimType.PROJECTILE, Mobility.MEDIUM,
         "グリップで味方の命を拾い、プラットフォームで位置と射線を作る。",
         aliases=("lw", "weaver")),
    Hero("Lúcio", "ルシオ", Role.SUPPORT, AimType.PROJECTILE, Mobility.HIGH,
         "壁走りで動き続け、スピード/ヒールを切り替え。ブープで環境キルと防衛。",
         aliases=("lucio",)),
    Hero("Mercy", "マーシー", Role.SUPPORT, AimType.PROJECTILE, Mobility.HIGH,
         "飛行で射線を切りながらブースト/ヒールを最適化。被ダイブは味方裏へ逃げる。"),
    Hero("Moira", "モイラ", Role.SUPPORT, AimType.BEAM, Mobility.MEDIUM,
         "追尾ビームは動きながらでOK。フェードで出入りし、リソース管理で回復と火力を両立。"),
    Hero("Zenyatta", "ゼニヤッタ", Role.SUPPORT, AimType.PROJECTILE, Mobility.LOW,
         "不和で火力を底上げ。玉は偏差を読み、低機動ゆえ位置取りと味方の壁が命。",
         aliases=("zen",)),
]

# 検索用インデックス(小文字化した英名・日本名・別名 → Hero)。
_INDEX: dict[str, Hero] = {}
for _h in _HEROES:
    _INDEX[_h.name.lower()] = _h
    _INDEX[_h.jp] = _h
    for _a in _h.aliases:
        _INDEX[_a.lower()] = _h


def all_heroes() -> list[Hero]:
    """収録ヒーローをロール順→名前順で返す。"""
    order = {Role.TANK: 0, Role.DAMAGE: 1, Role.SUPPORT: 2}
    return sorted(_HEROES, key=lambda h: (order[h.role], h.name))


def find_hero(name: str) -> Optional[Hero]:
    """英名・日本名・別名(大小文字/前後空白無視)からヒーローを引く。"""
    if not name:
        return None
    key = name.strip()
    return _INDEX.get(key) or _INDEX.get(key.lower())
