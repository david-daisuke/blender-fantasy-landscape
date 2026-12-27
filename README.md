# 浮遊島と光るクリスタルの聖域（Blender 5.3.1 プロシージャル幻想風景）

Blender 5.3.1 のインストールから、Python スクリプトによる 3D シーン構築、工程ごとのスクリーンショット記録、20秒間アニメーション動画のレンダリングまでをすべて自動化したプロジェクトです。

## 完成プレビュー

| 開始 (0秒 / Frame 1) | 中間 (10秒 / Frame 240) | 終了 (20秒 / Frame 480) |
| --- | --- | --- |
| ![0秒](screenshots/04_keyframe_start_00s.png) | ![10秒](screenshots/05_keyframe_mid_10s.png) | ![20秒](screenshots/06_keyframe_end_20s.png) |

## 成果物一覧

- **`output/fantasy_landscape_20s.mp4`** — 20秒アニメーション動画（1280×720, 24fps, 480フレーム, H.264）
- **`output/fantasy_landscape.blend`** — Blender 5.3.1 プロジェクトファイル（GUIで開いて編集・再レンダリング可能）
- **`screenshots/`** — 各工程のスクリーンショット（6枚）
- **`scripts/`** — 日本語コメント付きの Blender Python スクリプト
  - `scripts/01_build_scene.py` — シーン全体の構築・マテリアル・ライティング・Bloom・20秒アニメーション設定・工程スクショ出力
  - `scripts/02_render_animation.py` — 20秒動画（H.264 MP4）のレンダリング実行スクリプト
- **`PROCESS.md`** — 作業工程・環境・改善履歴の詳細ログ

## 再現方法

```powershell
# 1. シーン構築と工程スクリーンショットの生成
& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --background --python scripts/01_build_scene.py --python-exit-code 1

# 2. 20秒アニメーション動画のレンダリング
& "C:\Program Files\Blender Foundation\Blender 5.3\blender.exe" --background output/fantasy_landscape.blend --python scripts/02_render_animation.py --python-exit-code 1
```
