"""fpscoach コマンドラインエントリポイント.

例::

    fpscoach analyze clip.mp4                 # 解析して Markdown レポートを表示
    fpscoach analyze clip.mp4 -o report.md    # ファイルへ保存
    fpscoach analyze clip.mp4 --hud generic-bottom   # 体力/残弾もOCRで読む
    fpscoach analyze clip.mp4 --format json   # JSON で出力
    fpscoach layouts                          # 利用可能なHUDプリセット一覧
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from fpscoach.analysis.config import AnalysisConfig
from fpscoach.coaching.report import render_json, render_markdown
from fpscoach.hud import PRESETS


def _cmd_analyze(args: argparse.Namespace) -> int:
    from fpscoach.pipeline import analyze_video

    video = Path(args.video)
    if not video.exists():
        print(f"動画が見つかりません: {video}", file=sys.stderr)
        return 2

    layout = None
    if args.hud and args.hud != "none":
        layout = PRESETS.get(args.hud)
        if layout is None:
            print(
                f"未知のHUDプリセット: {args.hud}(利用可能: {', '.join(PRESETS)})",
                file=sys.stderr,
            )
            return 2

    hero = None
    if args.hero:
        from fpscoach.games.ow2 import find_hero

        hero = find_hero(args.hero)
        if hero is None:
            print(
                f"未知のOW2ヒーロー: {args.hero}(一覧: `fpscoach heroes`)",
                file=sys.stderr,
            )
            return 2

    config = AnalysisConfig(target_fps=args.fps)
    try:
        report = analyze_video(str(video), config=config, hud_layout=layout, hero=hero)
    except RuntimeError as exc:  # OpenCV 未導入など
        print(str(exc), file=sys.stderr)
        return 3
    except FileNotFoundError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    text = render_json(report) if args.format == "json" else render_markdown(report)
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
        print(f"レポートを書き出しました: {args.output} (スコア {report.score}/100)")
    else:
        print(text)
    return 0


def _cmd_layouts(args: argparse.Namespace) -> int:
    print("利用可能なHUDプリセット:")
    for name, layout in PRESETS.items():
        reads = []
        if layout.reads_health:
            reads.append("体力")
        if layout.reads_ammo:
            reads.append("残弾")
        desc = ("読み取り: " + "/".join(reads)) if reads else "OCRなし(視点・発砲のみ)"
        print(f"  {name:16s} {desc}")
    print("\n注: 数値OCRには Tesseract(pytesseract)が必要です。未導入時は自動でOCRを省きます。")
    return 0


def _cmd_heroes(args: argparse.Namespace) -> int:
    from fpscoach.games.ow2 import all_heroes
    from fpscoach.games.ow2.heroes import AIM_LABEL, MOBILITY_LABEL, ROLE_LABEL

    current = None
    print("Overwatch 2 収録ヒーロー(--hero で英名/日本名/別名が使えます):\n")
    for h in all_heroes():
        if h.role != current:
            current = h.role
            print(f"[{ROLE_LABEL[h.role]}]")
        print(
            f"  {h.name:14s} {h.jp:14s} "
            f"{AIM_LABEL[h.aim_type]}/{MOBILITY_LABEL[h.mobility]}"
        )
    print("\n例: fpscoach analyze clip.mp4 --hero Cassidy")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="fpscoach",
        description="FPSゲームの録画を解析して上達アドバイスを出すコーチングツール",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_analyze = sub.add_parser("analyze", help="録画を解析してレポートを出す")
    p_analyze.add_argument("video", help="解析する動画ファイル(mp4 等)")
    p_analyze.add_argument(
        "--fps", type=float, default=12.0, help="解析に使う実効fps(既定12。小さいほど高速)"
    )
    p_analyze.add_argument(
        "--hud",
        default="none",
        help="体力/残弾を読むHUDプリセット名(既定 none。`fpscoach layouts` で一覧)",
    )
    p_analyze.add_argument(
        "--hero",
        help="OW2ヒーロー名(英名/日本名/別名)。指定するとそのヒーロー文脈で講評し、"
        "HUD未指定なら ow2 プリセットを既定にする(`fpscoach heroes` で一覧)",
    )
    p_analyze.add_argument(
        "--format", choices=["md", "json"], default="md", help="出力形式(既定 md)"
    )
    p_analyze.add_argument("-o", "--output", help="出力先ファイル(省略時は標準出力)")
    p_analyze.set_defaults(func=_cmd_analyze)

    p_layouts = sub.add_parser("layouts", help="HUDプリセット一覧を表示")
    p_layouts.set_defaults(func=_cmd_layouts)

    p_heroes = sub.add_parser("heroes", help="OW2ヒーロー一覧を表示")
    p_heroes.set_defaults(func=_cmd_heroes)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
