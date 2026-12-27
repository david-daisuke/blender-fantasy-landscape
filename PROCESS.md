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
