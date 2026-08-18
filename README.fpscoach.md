# fpscoach — FPS録画コーチング

FPSゲームの**録画(mp4など)を渡すと、上達のためのアドバイスとスコアを返す**
コマンドラインツールです。プレイ動画から視点の動き・発砲・(任意で)体力・残弾を
自動計測し、エイム/動き/立ち回り/リソース管理の観点で講評します。

> このリポジトリには別ツール **svtracker**(Shadowverse 対戦記録)も同居しています。
> fpscoach はそれとは独立した、`src/fpscoach/` 以下の新しいパッケージです。

## 何をどう見ているか

特定ゲーム専用のAIモデルは使わず、**どのFPS録画でも共通して観測できる手がかり**から
指標を作ります。これにより、対応ゲームを限定せずに動きます。

| 観測 | 方法 | そこから分かること |
|---|---|---|
| 視点の移動量 | 連続フレームの明暗プロファイルを1次元相互相関でずらし合わせ、ヨー/ピッチ量(px)を推定 | フリック、視点の振り回しすぎ、クロスヘアの安定度 |
| 発砲 | 画面中央の輝度がベースラインより跳ね上がった瞬間(マズルフラッシュ)を検出 | 発砲回数、撃つときに止まれているか(動きながら撃つと弾がブレる) |
| 体力・残弾(任意) | HUDの数値をTesseractでOCR | デス数、低体力での無理な交戦、弾切れでの交戦 |

これらを時系列→イベント→指標→**コーチングルール**の順に通し、各アドバイスには
必ず「根拠となった数値」を添えます(ブラックボックスにしない方針)。

## できること / できないこと

- **できる**: 視点移動と発砲だけなら**追加設定なし・どのFPS録画でも**解析でき、
  「撃ち合いで止まれているか」「視点を振り回しすぎていないか」「クロスヘアが
  落ち着いているか」を講評します。
- **任意**: 体力・残弾はHUDの位置(`--hud` プリセット)を与え、かつTesseractが
  入っているときだけ読み取ります。位置はゲーム・解像度で異なるため
  `fpscoach/hud.py` の `PRESETS` を実機に合わせて調整してください。
- **できない/苦手**: 敵の頭に合っていたか等の「照準の正確さそのもの」は、敵検出を
  行わないため測れません。指標は**絶対値の良し悪しより、同じ設定での録画間の変化**を
  追うのに向いています(数値は解像度・HUD・ゲームに依存)。

## インストール

解析ロジック本体は **numpy だけ**で動きます。動画のデコードには OpenCV、
数値OCRには Tesseract が追加で必要です(いずれも任意)。

```bash
pip install -e .            # numpy を含む基本依存
pip install -e ".[video]"   # 動画デコード(OpenCV)を追加
pip install -e ".[ocr]"     # 体力/残弾OCR(pytesseract)を追加。別途 Tesseract 本体も要
```

## 使い方

```bash
# 録画を解析して Markdown レポートを表示
fpscoach analyze clip.mp4

# ファイルへ保存
fpscoach analyze clip.mp4 -o report.md

# 体力・残弾も読む(HUDプリセットを指定, Tesseract 必須)
fpscoach analyze clip.mp4 --hud generic-bottom

# JSON で出力(他ツール連携用)
fpscoach analyze clip.mp4 --format json -o report.json

# 解析fpsを下げて高速化(既定12。録画は間引いて解析される)
fpscoach analyze clip.mp4 --fps 8

# 利用可能なHUDプリセット一覧
fpscoach layouts
```

### Python から使う

```python
from fpscoach.pipeline import analyze_video
from fpscoach.coaching.report import render_markdown

report = analyze_video("clip.mp4")
print(report.score)                         # 0-100 の総合スコア
for a in report.advice:
    print(a.severity.value, a.title)        # 重要度順のアドバイス
print(render_markdown(report))              # 整形レポート
```

## 出力レポートの構成

- **総合スコア(0–100)** … 検出した課題の重大度から算出。
- **アドバイス** … 重要度順。カテゴリ(エイム/動き/立ち回り/リソース管理)・
  具体的な直し方・根拠数値付き。
- **計測指標** … 平均視点速度、フリック回数、静止発砲率、(OCR時)デス数など。
- **主なイベント** … フリック/旋回/発砲/リロード/デス/低体力交戦を時刻付きで。

## 構成

```
src/fpscoach/
  models.py           データモデル(Region/FrameSample/GameEvent/Advice/CoachingReport 等)
  ingest/sources.py   フレーム供給(OpenCVの VideoFrameSource / 合成用 ArrayFrameSource)
  vision/core.py      画像処理プリミティブ(視点移動推定・中央輝度 など。純numpy)
  hud.py              HUDレイアウトと数値OCR(Tesseract 任意)
  analysis/
    config.py         解析しきい値
    timeline.py       フレーム→計測時系列
    events.py         時系列→イベント抽出
    metrics.py        イベント→集計指標
  coaching/
    rules.py          指標→アドバイス+スコア
    report.py         Markdown / JSON 整形
  pipeline.py         録画→レポートの一気通貫
  cli.py              `fpscoach` コマンド
```

解析の中核は numpy のみで完結させているため、OpenCV/Tesseract が無い環境でも
合成フレーム(`ArrayFrameSource`)でロジックを単体テストできます。

## テスト

```bash
pip install numpy pytest
python -m pytest tests/test_fps_vision.py tests/test_fps_pipeline.py tests/test_fps_coaching.py
```

## 制限と今後

- 敵検出を行わないため、命中精度・クロスヘア配置(頭の高さに置けているか)の直接評価は
  未対応。将来的に軽量な物体検出を足せば拡張可能。
- HUD OCR のプリセットは汎用の当たり値のみ。実ゲームでは座標調整が必要。
- 発砲検出は中央輝度ベースのため、明るいエフェクトの多い場面では過検出しうる。
