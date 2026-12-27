# 浮遊島と光るクリスタルの聖域（Blender 5.3.1 プロシージャル幻想風景）

Blender 5.3.1 のインストールから、Python スクリプトによる 3D シーン構築、工程ごとのスクリーンショット記録、20秒間アニメーション動画のレンダリングまでをすべて自動化したプロジェクトです。

## 完成プレビュー

| 開始 (0秒 / Frame 1) | 中間 (10秒 / Frame 240) | 終了 (20秒 / Frame 480) |
| --- | --- | --- |
| ![0秒](screenshots/04_keyframe_start_00s.png) | ![10秒](screenshots/05_keyframe_mid_10s.png) | ![20秒](screenshots/06_keyframe_end_20s.png) |

## 成果物一覧

- **`output/fantasy_landscape_20s_narrated.mp4`** — **字幕＋BGM＋日本語ナレーション付き完成動画**（1280×720, 24fps, 20秒, H.264 + AAC, 6.04 MB）
- **`output/fantasy_landscape_20s.mp4`** — 映像のみのベース20秒動画（1280×720, 24fps, 480フレーム, H.264, 4.33 MB）
- **`output/fantasy_landscape.blend`** — Blender 5.3.1 プロジェクトファイル（GUIで開いて編集・再レンダリング可能）
- **`output/ambient_bgm.wav` / `output/final_mix.wav`** — プロシージャル生成のアンビエントBGMとナレーション込み最終ミックス音声
- **`screenshots/`** — 各工程のスクリーンショット（計10枚: 3D構築6枚＋テロップ合成後4枚）
- **`scripts/`** — 日本語コメント付きの Python スクリプト
  - `scripts/01_build_scene.py` — シーン全体の構築・マテリアル・ライティング・Bloom・20秒アニメーション設定・工程スクショ出力
  - `scripts/02_render_animation.py` — 20秒動画（H.264 MP4）のレンダリング実行スクリプト
  - `scripts/03_generate_audio.py` — アンビエントBGM（シンセパッド＋ベル音）と日本語ナレーション（SAPI）生成・ダッキングミックス
  - `scripts/04_generate_subtitles.py` — Pillow（游明朝／游ゴシック）で発光グロウ付き日本語タイトル・解説テロップ透過PNG生成
  - `scripts/05_compose_final_video.py` — `ffmpeg` で動画・フェード付きテロップ・音声を統合し確認スクショを抽出
- **`PROCESS.md`** — 作業工程・環境・改善履歴の詳細ログ

## テロップ・演出プレビュー

| タイトル (2.0s) | ストーリー解説 (7.5s) | 演出解説 (12.5s) | クレジット (17.5s) |
| --- | --- | --- | --- |
| ![2s](screenshots/07_titled_02s.png) | ![7.5s](screenshots/08_titled_07s.png) | ![12.5s](screenshots/09_titled_12s.png) | ![17.5s](screenshots/10_titled_17s.png) |

## 再現方法

```powershell
# 1. シーン構築と工程スクリーンショットの生成
& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --background --python scripts/01_build_scene.py --python-exit-code 1

# 2. 20秒アニメーション動画のレンダリング
& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --background output/fantasy_landscape.blend --python scripts/02_render_animation.py --python-exit-code 1

# 3. 音声・テロップ生成と最終動画への統合
python scripts/03_generate_audio.py
python scripts/04_generate_subtitles.py
python scripts/05_compose_final_video.py
```
