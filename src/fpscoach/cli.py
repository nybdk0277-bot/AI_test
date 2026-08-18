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

    config = AnalysisConfig(target_fps=args.fps)
    try:
        report = analyze_video(str(video), config=config, hud_layout=layout)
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
        "--format", choices=["md", "json"], default="md", help="出力形式(既定 md)"
    )
    p_analyze.add_argument("-o", "--output", help="出力先ファイル(省略時は標準出力)")
    p_analyze.set_defaults(func=_cmd_analyze)

    p_layouts = sub.add_parser("layouts", help="HUDプリセット一覧を表示")
    p_layouts.set_defaults(func=_cmd_layouts)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
