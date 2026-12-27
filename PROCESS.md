# 作業工程ログ（PROCESS.md）

Blender 5.3.1 の導入から幻想的な20秒風景動画の完成まで、全工程とスクリーンショット・改善内容を記録しています。

## 実行環境

- **OS**: Windows
- **Blender**: 5.3.1（`winget` で `BlenderFoundation.Blender` をインストール）
- **CPU / RAM**: 16 論理プロセッサ / 28.7 GB RAM
- **GPU**: AMD Radeon(TM) Graphics（統合GPU）
- **レンダリングエンジン**: `BLENDER_EEVEE`（1280×720 / 24fps / 20秒 = 480フレーム）
- **Git / GitHub**: `git 2.52.0`, `gh 2.106.0`

## 工程1: Blender インストール & プロジェクト初期化

1. `winget install --id BlenderFoundation.Blender --exact --accept-package-agreements --accept-source-agreements --silent` を実行
   - 初回は別プロセス（`msiexec`）競合により終了コード `1618` で一時失敗
   - 再実行で `C:\Program Files\Blender Foundation\Blender 5.3\blender.exe` に正常インストール完了
2. プロジェクトフォルダ `blender-fantasy-landscape` を作成し、`git init -b main` を実行

## 工程2: ブロッキング（基本レイアウト）

`scripts/01_build_scene.py` にて、`bmesh` を使って逆円錐形の浮遊島（中央1＋衛星5）と眼下の鏡湖を配置しました。

![工程1 ブロッキング](screenshots/01_blocking.png)

## 工程3: ディテールオブジェクト配置

中央島の上に古代の石門（ゲート）と光のリング、大小の六角柱クリスタル群、幻想樹を配置し、周囲に満天の星（260個）と漂うホタル・オーブ（55個）を散りばめました。

![工程2 ディテール配置](screenshots/02_environment_and_props.png)

## 工程4: マテリアル・ライティング・コンポジタ（Bloom）

トワイライト夜空シェーダー（濃紺 → 紫 → 青）、月光・クリスタル光源・ポータル補助光・下部リムライトを配置し、**Blender 5.x の新コンポジタAPI（`CompositorNodeTree` + `CompositorNodeGlare`）** で柔らかい **Bloom（光の滲み）** を適用しました。

![工程3 マテリアルとライティング](screenshots/03_lighting_and_materials.png)

### 初回プレビューからのブラッシュアップ内容

1. **Bloom が効いていなかった問題の修正**: Blender 5.3 では `scene.node_tree` が廃止され `scene.compositing_node_group` + ソケット入力型の `CompositorNodeGlare` を使う仕様に変わっていたため対応。
2. **クリスタルの白飛び対策**: `AgX` トーンマップ下でも鮮やかなシアン＆マゼンタの宝石色が出るよう、発光の彩度を深め強度を調整。
3. **地平線の角を解消**: 湖面を正方形平面（`size=180`）から広大な円形（`radius=420`）に変更し、プロシージャルノイズによる波紋バンプを追加。
4. **構図と背面ライティングの改善**: 仮カメラを引いてゲート上端を収め、背面補助光を追加してカメラ旋回時の裏側の黒潰れを防止。

## 工程5: 20秒アニメーション（キーフレーム）

- カメラ: 20秒かけて浮遊島の周囲を約220度旋回しながら距離と高さを変化（`TRACK_TO` で常に聖域中央を注視）
- 浮遊島: 中央島・衛星島がそれぞれ非同期な位相でゆっくり上下浮遊
- ポータルリング: 20秒かけて滑らかに回転
- ホタルオーブ: 3Dのサイン・コサイン軌道で優雅に漂う
- ライティング: クリスタル光とポータル光が呼吸するように脈動

| 0秒 (Frame 1) | 10秒 (Frame 240) | 20秒 (Frame 480) |
| --- | --- | --- |
| ![0秒](screenshots/04_keyframe_start_00s.png) | ![10秒](screenshots/05_keyframe_mid_10s.png) | ![20秒](screenshots/06_keyframe_end_20s.png) |

## 工程6: 20秒動画レンダリング結果

- **出力ファイル**: `output/fantasy_landscape_20s.mp4`
- **仕様**: 1280×720 / 24fps / 480フレーム（20秒）/ H.264 MP4
- **ファイルサイズ**: 4.33 MB（`.blend` ファイルは 0.35 MB）
- **レンダリング時間**: 281.0 秒（約 4分41秒 / 16サンプル, EEVEE）
- **ステータス**: 正常完了（終了コード 0）

## 工程7: 文字・解説テロップ＆音声（BGM + 日本語ナレーション）の追加

ベース動画に対し、Python と `ffmpeg` を組み合わせてタイトル・解説テロップ、幻想的なアンビエントBGM、日本語ナレーションを統合しました。

### 7-1. 音声生成（`scripts/03_generate_audio.py`）
- **アンビエントBGM（`output/ambient_bgm.wav`, 3.36 MB）**: 標準ライブラリ（`math` / `wave`）のみでステレオ合成
  - コード進行: `Fmaj9 → Dm9 → Bbmaj9 → C6add9`（柔らかいデチューン・パッド＋緩やかな LFO 揺らぎ）
  - 煌めくクリスタル風ベル音を14箇所にステレオ配置
- **日本語ナレーション**: Windows 標準 TTS（`Microsoft Haruka Desktop`）で4フレーズを生成し、ダッキング（声の区間はBGMを約62%へ下げる処理）とピークノーマライズを適用して `output/final_mix.wav`（3.36 MB）を作成
  - 初回テスト（`rate=-1`）で3番と4番に 0.75秒の重なり・末尾切れを発見したため、`rate=0` と開始時刻調整で完全に解消

| # | 開始〜終了 | ナレーション内容 |
| --- | --- | --- |
| 1 | 0.50s – 4.13s (3.63s) | 「浮遊島と、光るクリスタルの聖域。」 |
| 2 | 4.60s – 9.10s (4.50s) | 「静寂の空に浮かぶ島々と、古代の光の門。」 |
| 3 | 9.50s – 14.16s (4.66s) | 「シアンとマゼンタの結晶が、夜空と湖面を照らします。」 |
| 4 | 14.70s – 19.16s (4.46s) | 「ブレンダーとパイソンで自動生成した幻想の世界です。」 |

### 7-2. 日本語テロップ生成（`scripts/04_generate_subtitles.py`）
- `Pillow` と **游明朝 (`yumindb.ttf`) / 游ゴシック (`YuGothB.ttc`)** を使用し、発光グロウ＋ドロップシャドウ＋下端グラデーション帯付きの透過PNG（1280×720）を4枚＋左上バッジ1枚生成

### 7-3. 最終統合と確認スクリーンショット（`scripts/05_compose_final_video.py`）
- `ffmpeg` の `filter_complex` で各テロップに 0.5秒のフェードイン／フェードアウトを設定し、H.264（CRF 18）＋ AAC（192kbps, stereo）で出力
- **最終動画**: `output/fantasy_landscape_20s_narrated.mp4`（**6.04 MB**, 20.00s）

| 2.0s（タイトル） | 7.5s（ストーリー解説） | 12.5s（演出解説） | 17.5s（クレジット） |
| --- | --- | --- | --- |
| ![2s](screenshots/07_titled_02s.png) | ![7.5s](screenshots/08_titled_07s.png) | ![12.5s](screenshots/09_titled_12s.png) | ![17.5s](screenshots/10_titled_17s.png) |

## 工程8: 「人力 vs AI自動化」7分間メイキング比較動画の制作

全工程を「もし人力（GUI手作業＋手動編集）でやったらどうなるか？」という視点で振り返る、全12チャプター・**7分00秒（420.0秒）** の比較解説動画（`output/making_of_manual_vs_ai_7m.mp4`）を制作しました。

- **スクリプト**: `scripts/06_build_making_of_7m.py`
- **仕様**: 1280×720 / 24fps / **7分00秒（420.0秒）** / H.264 + AAC 160kbps stereo / **12.09 MB**
- **タイムライン記録**: `output/making_of_timeline.json`
- **制作時の調整・修正ログ**:
  1. 初回テスト（`rate=-1`）は合計 **8分59秒** と長めになったため、話速を `rate=2` に調整して目標の **7分00秒** にぴったり収めた
  2. `ffmpeg` の `sidechaincompress` フィルタで `[vox]` を2回参照していた箇所を `asplit=2[vox_sc][vox_mix]` に修正し、声の区間だけBGMを下げる自動ダッキングを正常化

| オープニング (01/12) | 質感・ライティング比較 (06/12) | 所要時間比較チャート (12/12) |
| --- | --- | --- |
| ![Opening](screenshots/11_making_of_opening.png) | ![Materials](screenshots/12_making_of_debug.png) | ![Summary](screenshots/13_making_of_summary.png) |
