# ==============================================================================
# 06_build_making_of_7m.py
# 「もし全工程を人力でやったらどうなるか？」を解説する約7分間（目標 ~420秒）の
# メイキング比較動画を自動生成するスクリプト。
#
# このスクリプトで行うこと:
#   1. 全12チャプターの日本語ナレーションを Windows標準 TTS (Microsoft Haruka Desktop) で生成
#   2. 各チャプターの音声長さを実測し、合計が約7分00秒（420秒前後）に収まるよう
#      前後余白（パディング）を自動配分する
#   3. Pillow (PIL) と 游明朝／游ゴシック を使って、既存スクリーンショット・
#      比較バーチャート・工程図・コード抜粋を組み込んだ1280×720スライド画像を生成する
#   4. 全編にわたる約7分間のステレオ・アンビエントBGM（コード進行＋ベル音）を合成し、
#      ナレーション区間はダッキング（音量を自動低減）してミックスする
#   5. ffmpeg で各チャプター動画を作成→連結し、1本の H.264/AAC MP4 に書き出す
#      （出力: output/making_of_manual_vs_ai_7m.mp4）
#   6. 検証用スクリーンショットを screenshots/ に保存する
# ==============================================================================

import json
import math
import os
import random
import struct
import subprocess
import wave
from PIL import Image, ImageDraw, ImageFilter, ImageFont

# ------------------------------------------------------------------------------
# パス定義
# ------------------------------------------------------------------------------
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
SHOT_DIR = os.path.join(PROJECT_DIR, "screenshots")
OUTPUT_DIR = os.path.join(PROJECT_DIR, "output")
WORK_DIR = os.path.join(PROJECT_DIR, "renders", "making_of_tmp")
os.makedirs(WORK_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)

WIDTH, HEIGHT = 1280, 720
FPS = 24
SAMPLE_RATE = 44100
TARGET_TOTAL_SECONDS = 420.0  # 目標: 7分00秒ちょうど

# フォント設定
FONT_MINCHO_BOLD = r"C:\Windows\Fonts\yumindb.ttf"
FONT_GOTHIC_BOLD = r"C:\Windows\Fonts\YuGothB.ttc"
FONT_GOTHIC_REG = r"C:\Windows\Fonts\meiryo.ttc"
FONT_MONO = r"C:\Windows\Fonts\consola.ttf"

# カラーパレット（幻想世界のトワイライト配色をドキュメント動画にも継承）
BG_TOP = (8, 11, 26)
BG_BOT = (18, 14, 38)
ACCENT_CYAN = (66, 214, 255)
ACCENT_MAGENTA = (232, 92, 224)
ACCENT_GOLD = (255, 208, 96)
TEXT_WHITE = (242, 246, 255)
TEXT_SUB = (182, 198, 228)
PANEL_BG = (16, 21, 44, 225)
PANEL_BORDER = (80, 140, 210, 115)


# ==============================================================================
# チャプター定義（全12章・実作業データと人力試算を収録）
# ==============================================================================

CHAPTERS = [
    {
        "id": "01_opening",
        "tag": "OPENING",
        "title": "Blender × Python vs 人力",
        "subtitle": "幻想風景ができるまでの全工程を徹底比較",
        "layout": "hero",
        "image": "07_titled_02s.png",
        "manual_time": "—",
        "ai_time": "—",
        "bullets": [
            "Blender 5.3.1 の導入から 20秒の映像・音楽・ナレーション完成まで",
            "実際に残した10枚のスクリーンショットと工程ログをもとに振り返る",
            "「もしすべてを人力のGUI手作業でやったら？」を約7分で完全解説",
        ],
        "narration": (
            "こんにちは。この動画では、ブレンダー ゴーテンサンテンイチ とパイソンを使って、"
            "幻想的な浮遊島の風景動画、音声、テロップ、そしてギットハブ公開までを自動で行った全工程を、"
            "もしすべて人力の手作業で進めたらどうなるのか、という視点で約七分間かけて徹底比較していきます。"
            "実際のスクリーンショットと作業ログをもとに、手順の差と時間の違いを順番に見ていきましょう。"
        ),
    },
    {
        "id": "02_overview",
        "tag": "OVERVIEW",
        "title": "ゴールと全9工程マップ",
        "subtitle": "1枚の企画から完成動画・リポジトリ公開までの道のり",
        "layout": "overview",
        "images": ["04_keyframe_start_00s.png", "05_keyframe_mid_10s.png"],
        "manual_time": "約 11〜16 時間",
        "ai_time": "約 15 分",
        "bullets": [
            "① 環境構築（Blender導入・Git初期化）",
            "② ブロッキング ③ ディテール配置 ④ 質感＆光",
            "⑤ Blender 5.3 仕様変更トラブル修正",
            "⑥ 20秒アニメ ⑦ 480枚レンダリング",
            "⑧ BGM＆日本語ナレーション ⑨ テロップ統合＆公開",
        ],
        "narration": (
            "まずは全体のゴールと工程マップです。今回は、浮遊島と光るクリスタルの聖域をテーマに、"
            "二十秒間のアニメーション動画、プロジェクトファイル、BGM、日本語ナレーション、テロップ、"
            "そして工程を記録したギットハブのリポジトリまでを作成しました。"
            "大きく分けると、環境構築から動画統合・公開までの九つの工程になります。"
            "手作業でゼロから丁寧に進めれば、慣れていても丸一日以上、初心者なら数日かかる規模の作業です。"
        ),
    },
    {
        "id": "03_install",
        "tag": "STEP 01",
        "title": "Blender 5.3.1 導入と環境構築",
        "subtitle": "winget 自動導入 vs 手動ダウンロード・競合エラー対処",
        "layout": "terminal_compare",
        "manual_time": "約 25〜45 分",
        "ai_time": "約 1 分",
        "code_lines": [
            "$ winget install --id BlenderFoundation.Blender --exact --silent",
            "-> 1回目: exit code 1618 (msiexec 競合エラー)",
            "-> 待機・再実行: Blender 5.3.1 インストール完了!",
            "$ git init -b main && gh auth status",
            "-> david-daisuke 認証済み / プロジェクト構成を作成",
        ],
        "manual_steps": [
            "公式サイトから OS に合うインストーラを探してダウンロード",
            "ウィザードを開き、保存先や関連付けを設定してインストール",
            "別アプリの更新中（1618エラー）に当たると原因調査＆再起動",
            "コマンド実行用のパス確認・作業フォルダ作成・Git 初期化",
            "GPU（AMD Radeon 内蔵）や CPU・メモリ容量を確認",
        ],
        "narration": (
            "最初の工程は環境構築です。今回はウィンゲットを使って、最新版のブレンダー ゴーテンサンテンイチ を自動で導入しました。"
            "途中で、ほかのインストーラーと重なって終了コード いちろくいちはち というエラーが出ましたが、すぐに原因を切り分けて再実行し、一分ほどで完了しています。"
            "これを人力で行う場合、公式サイトからのダウンロード、インストール設定、もしエラーが出た際の検索と再実行、さらにギットの初期設定やフォルダ整理まで含めると、二十五分から四十五分ほどかかります。"
        ),
    },
    {
        "id": "04_blocking",
        "tag": "STEP 02",
        "title": "ブロッキング（基本レイアウト）",
        "subtitle": "浮遊島6つと鏡の湖面を bmesh で一括生成",
        "layout": "split_shot",
        "image": "01_blocking.png",
        "manual_time": "約 1.5〜2 時間",
        "ai_time": "約 10 秒",
        "bullets": [
            "中央の浮遊島（半径6.4 / 深さ7.5）＋衛星島5つを配置",
            "逆円錐の岩盤は7リング×24分割の頂点に有機的なノイズを付与",
            "人力ならスカルプトや比例編集で1島ずつ形を整える作業",
            "眼下に広大な湖面を配置し、構図と影の落ち方を確認",
            "Python ならシード値固定で何度でも再現可能",
        ],
        "narration": (
            "続いてブロッキング、基本レイアウトの工程です。こちらが実際に撮影した最初のスクリーンショットです。"
            "中央の大きな浮遊島と、周囲に漂う五つの衛星島、そして眼下に広がる湖面を配置しました。"
            "パイソンではビーメッシュを使い、七段のリングと二十四分割の頂点に計算で揺らぎを加えているため、六つの島を数秒で生成できます。"
            "もし人力で同じシルエットを作るなら、メッシュの細分化、比例編集での引き延ばし、岩の凹凸づけを島ごとに繰り返す必要があり、一時間半から二時間はかかる工程です。"
        ),
    },
    {
        "id": "05_props",
        "tag": "STEP 03",
        "title": "ディテール配置（330点以上の要素）",
        "subtitle": "古代の門・結晶群・幻想樹・満天の星・ホタルオーブ",
        "layout": "split_shot",
        "image": "02_environment_and_props.png",
        "manual_time": "約 2〜3 時間",
        "ai_time": "約 15 秒",
        "bullets": [
            "古代の石門（柱・土台・上下の梁・中央の光リング）を組立て",
            "六角柱クリスタルを大小14本、傾きと高さを変えて配置",
            "幻想樹を6本作成し、各浮遊島の上面へ正確に親子付け",
            "夜空の星 260個 ＋ 周囲を漂うホタルオーブ 55個を3D空間に散布",
            "人力だと複製・回転・接地確認・コレクション整理が膨大",
        ],
        "narration": (
            "三つ目の工程はディテール配置です。中央島の上に古代の石門と光のリングを組み立て、周囲に大小十四本の六角柱クリスタルと六本の幻想樹を配置しました。"
            "さらに夜空の星を二百六十個、島の周りを漂うホタルのオーブを五十五個、空間全体にバランスよく散りばめています。"
            "人力で三百三十点を超えるオブジェクトをモデリングし、一つずつ地面にめり込まないよう高さを合わせ、親子関係とフォルダ分けまで行うと、二時間から三時間ほどかかる地道な作業になります。"
        ),
    },
    {
        "id": "06_materials",
        "tag": "STEP 04",
        "title": "マテリアルとライティング設計",
        "subtitle": "10種のシェーダー・夜空グラデーション・5灯ライティング",
        "layout": "split_shot",
        "image": "03_lighting_and_materials.png",
        "manual_time": "約 1.5〜2.5 時間",
        "ai_time": "約 20 秒",
        "bullets": [
            "岩・鏡湖・石門・シアン結晶・マゼンタ結晶・樹冠・星など10種",
            "湖面にはノイズテクスチャとBumpノードで微細な波紋を追加",
            "ワールド背景に濃紺→紫→青のトワイライト・グラデーションを構築",
            "月光・クリスタル光・ポータル光・下部リム・背面補助の5灯配置",
            "人力ならノード画面を何度も往復して色と強さを目視調整",
        ],
        "narration": (
            "四つ目はマテリアルとライティングです。岩盤、波紋の入った鏡の湖面、シアンとマゼンタの結晶、発光する樹冠や星など、全部で十種類のマテリアルを作成しました。"
            "背景の世界ノードでは、濃い紺色から紫、青へと溶け込むトワイライトの夜空グラデーションを組んでいます。"
            "さらに月光やクリスタル光源、下部リムライト、背面補助光など五つのライトを組み合わせて立体感を出しました。"
            "これを人力でシェーダーノードをつなぎながら調整すると、一時間半から二時間半はすぐ過ぎてしまいます。"
        ),
    },
    {
        "id": "07_debug",
        "tag": "STEP 05",
        "title": "実戦トラブル対処と品質改善",
        "subtitle": "Blender 5.3 新コンポジタAPI対応・白飛び・地平線の修正",
        "layout": "debug_compare",
        "image": "03_lighting_and_materials.png",
        "manual_time": "約 1〜2 時間",
        "ai_time": "約 2 分",
        "issues": [
            ("Bloomが出ない", "5.3で node_tree が廃止 → compositing_node_group + ソケット入力型 Glare に対応"),
            ("結晶が白飛び", "AgX トーンマップ特性に合わせ、発光の彩度を深めて強度を調整"),
            ("湖面の角が見える", "正方形平面(180) → 広大な円形(半径420)＋波紋バンプへ変更"),
            ("裏側が真っ暗", "カメラ旋回時に暗くならないよう、背面に青系の補助エリア光を追加"),
        ],
        "narration": (
            "五つ目は、実際に起きたトラブル対処とブラッシュアップです。"
            "初回のプレビューを確認したところ、四つの改善点が見つかりました。"
            "ひとつ目は、ブレンダー ゴーテンサンの仕様変更で旧コンポジタAPIが使えず、光の滲みであるブルームが出ていなかったこと。"
            "ふたつ目は、結晶が強すぎて白飛びしていたこと。みっつ目は、湖面の四角い角が地平線に見えていたこと。そしてよっつ目は、島の裏側が暗かったことです。"
            "人力の場合、特に最新バージョン特有の仕様変更はドキュメントやフォーラムを探すだけでも一時間以上かかることがあります。"
        ),
    },
    {
        "id": "08_animation",
        "tag": "STEP 06",
        "title": "20秒アニメーションとキーフレーム",
        "subtitle": "カメラ旋回・浮遊・回転・ホタル55個・光脈動を完全同期",
        "layout": "triptych",
        "images": ["04_keyframe_start_00s.png", "05_keyframe_mid_10s.png", "06_keyframe_end_20s.png"],
        "manual_time": "約 1.5〜2 時間",
        "ai_time": "約 15 秒",
        "bullets": [
            "カメラ: 20秒で220度旋回しながら距離と高さを滑らかに変化",
            "中央島・衛星島5つ: それぞれ違う位相でゆっくり上下に浮遊",
            "門のリング: 20秒かけて滑らかに回転 / 光源2灯は呼吸するように脈動",
            "ホタル55個 × 9キーフレーム = 約495個のキーフレームを自動打刻",
        ],
        "narration": (
            "六つ目はアニメーション設定です。ゼロ秒、十秒、二十秒の三つの代表フレームをご覧ください。"
            "カメラは中央の聖域を常に捉えながら、二十秒かけておよそ二百二十度旋回します。"
            "同時に、中央島と五つの衛星島がそれぞれ異なるリズムで上下に浮遊し、門の中のリングが回転、クリスタルと門の光も呼吸のように脈動します。"
            "さらに五十五個のホタルすべてに三角関数で軌道を計算しているため、手作業で同じキーフレームを何百個も打ち込んでカーブを整える場合、二時間近くかかります。"
        ),
    },
    {
        "id": "09_render",
        "tag": "STEP 07",
        "title": "レンダリング（480フレーム出力）",
        "subtitle": "EEVEE + 統合GPU で実測 4分41秒（281.0秒）",
        "layout": "stats_shot",
        "image": "06_keyframe_end_20s.png",
        "manual_time": "約 30〜60 分（再試行込み）",
        "ai_time": "約 4分41秒（実測）",
        "stats": [
            ("解像度 / FPS", "1280 × 720 / 24 fps"),
            ("総フレーム数", "480 フレーム（20.00 秒）"),
            ("1フレーム平均", "約 0.58 秒（16サンプル）"),
            ("出力形式 / 容量", "H.264 MP4 / 4.33 MB"),
        ],
        "narration": (
            "七つ目はレンダリングです。千二百八十かける七百二十、二十四フレーム毎秒で、合計四百八十フレームを書き出しました。"
            "内蔵GPU環境でも、イーヴィーに最適化していたため、一フレームあたりおよそ零点五八秒、全体で実測四分四十一秒で完了しました。"
            "ただし人力で作業している場合、設定ミスやカメラのはみ出しに気づいて最初から書き出し直すことが多く、待ち時間と確認を合わせると三十分から一時間ほど見込むのが現実的です。"
        ),
    },
    {
        "id": "10_audio",
        "tag": "STEP 08",
        "title": "BGM合成と日本語ナレーション",
        "subtitle": "プロシージャル和音＋ベル音＋Haruka TTS ダッキング",
        "layout": "audio_diagram",
        "manual_time": "約 1.5〜2.5 時間",
        "ai_time": "約 1 分",
        "bullets": [
            "BGM: Fmaj9 → Dm9 → Bbmaj9 → C6add9 の幻想シンセパッド",
            "煌めくクリスタルベル音を14箇所にステレオ配置",
            "Windows標準 Haruka Desktop で4フレーズを音声合成",
            "声の区間だけBGM音量を約62%へ下げるダッキング処理",
            "初回に発生した0.75秒の重なりを話速・開始時刻調整で解消",
        ],
        "narration": (
            "八つ目は音作りです。外部の素材サイトを探し回る代わりに、パイソンの標準ライブラリだけで幻想的なシンセパッドとクリスタルベル音を合成しました。"
            "さらにウィンドウズ標準の音声合成を使って日本語ナレーションを生成し、声が入っている間だけBGMを少し下げるダッキング処理も自動で行っています。"
            "実は初回はナレーションの三番と四番が零点七五秒ほど重なっていたので、話速と開始タイミングを調整して綺麗に収めました。"
            "人力でBGM探し、録音、カット編集、音量バランスまで整えると、二時間前後はかかります。"
        ),
    },
    {
        "id": "11_compose",
        "tag": "STEP 09",
        "title": "テロップデザインと最終統合",
        "subtitle": "游明朝グロウPNG・フェード・ffmpeg統合・スクショ検証",
        "layout": "quad_grid",
        "images": [
            "07_titled_02s.png",
            "08_titled_07s.png",
            "09_titled_12s.png",
            "10_titled_17s.png",
        ],
        "manual_time": "約 1〜1.5 時間",
        "ai_time": "約 20 秒",
        "bullets": [
            "游明朝＋游ゴシックで4枚のテロップPNGと左上バッジを生成",
            "文字の背後に発光グロウ・影・グラデーション帯を自動合成",
            "ffmpeg で0.5秒フェードイン／アウト＋H.264/AACへ統合",
            "完成動画から4枚の検証フレームを切り出して視認性を確認",
        ],
        "narration": (
            "九つ目はテロップ作成と動画統合です。ピローと游明朝フォントを使って、柔らかい光のにじみと影をつけた日本語テロップ四枚と左上のバッジを生成しました。"
            "それらをエフエフエムペグで零点五秒のフェード付きで重ね合わせ、先ほどの音声と統合して、六点零四メガバイトの完成動画に仕上げています。"
            "人力で動画編集ソフトに読み込み、フォントや余白、フェード時間、書き出し設定、さらに完成チェックまで進めると、一時間から一時間半ほどかかります。"
        ),
    },
    {
        "id": "12_summary",
        "tag": "SUMMARY",
        "title": "人力 vs AI自動化 総合比較",
        "subtitle": "推定 約10.5〜16時間 → 約15分（圧倒的な再現性と記録性）",
        "layout": "summary_chart",
        "manual_time": "約 10.5〜16 時間",
        "ai_time": "約 15 分",
        "bars": [
            ("環境構築・Git", 35, 1),
            ("ブロッキング", 105, 0.2),
            ("ディテール配置", 150, 0.3),
            ("質感・光", 120, 0.4),
            ("トラブル修正", 90, 2),
            ("アニメーション", 105, 0.3),
            ("レンダリング", 45, 4.7),
            ("音作り・TTS", 120, 1),
            ("統合・公開", 75, 0.5),
        ],
        "narration": (
            "最後に全体の所要時間を比較してみましょう。"
            "すべての工程を人力で丁寧に進めた場合、合計でおよそ十時間半から十六時間、丸一日以上の作業になります。"
            "一方、今回のスクリプトと自動実行では、レンダリング時間も含めて約十五分ほどで完成し、そのままギットハブにすべてのコードと工程ログ、スクリーンショットつきで公開できました。"
            "もちろん、細かいアートディレクションや最終的な感性の仕上げには人の力が活きます。"
            "定型作業を自動化して、人間は創造的な部分に集中する。そんな作り方の参考になれば嬉しいです。ご視聴ありがとうございました。"
        ),
    },
]


# ==============================================================================
# フォント・描画ユーティリティ
# ==============================================================================

def load_font(path, size):
    if os.path.exists(path):
        return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def create_base_canvas(chapter_idx, total_chapters, tag, title, subtitle):
    """トワイライト基調の洗練された1280×720背景スライドを描画する"""
    img = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 255))
    draw = ImageDraw.Draw(img)

    # 縦グラデーション背景
    for y in range(HEIGHT):
        t = y / (HEIGHT - 1)
        r = int(BG_TOP[0] * (1 - t) + BG_BOT[0] * t)
        g = int(BG_TOP[1] * (1 - t) + BG_BOT[1] * t)
        b = int(BG_TOP[2] * (1 - t) + BG_BOT[2] * t)
        draw.line([(0, y), (WIDTH, y)], fill=(r, g, b, 255))

    # さりげない背景の光のぼかし（シアン＆マゼンタ）
    orb = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    od = ImageDraw.Draw(orb)
    od.ellipse((880, -140, 1460, 420), fill=(40, 140, 210, 42))
    od.ellipse((-160, 420, 420, 960), fill=(165, 55, 190, 38))
    orb = orb.filter(ImageFilter.GaussianBlur(95))
    img.alpha_composite(orb)

    draw = ImageDraw.Draw(img)
    # 最上部のチャプター進行バー
    progress = (chapter_idx + 1) / total_chapters
    draw.rectangle((0, 0, WIDTH, 6), fill=(30, 38, 72, 255))
    draw.rectangle((0, 0, int(WIDTH * progress), 6), fill=ACCENT_CYAN)

    # チャプタータグバッジ
    f_tag = load_font(FONT_GOTHIC_BOLD, 16)
    f_title = load_font(FONT_MINCHO_BOLD, 34)
    f_sub = load_font(FONT_GOTHIC_REG, 17)
    f_page = load_font(FONT_GOTHIC_BOLD, 16)

    tag_text = f" {tag} "
    tb = draw.textbbox((0, 0), tag_text, font=f_tag)
    tw = tb[2] - tb[0] + 18
    draw.rounded_rectangle((46, 26, 46 + tw, 56), radius=10, fill=(32, 68, 118, 220),
                           outline=(ACCENT_CYAN[0], ACCENT_CYAN[1], ACCENT_CYAN[2], 180), width=1)
    draw.text((55, 32), tag_text, font=f_tag, fill=TEXT_WHITE)

    # 右上のページ番号
    page_text = f"{chapter_idx + 1:02d} / {total_chapters:02d}"
    draw.text((WIDTH - 115, 32), page_text, font=f_page, fill=TEXT_SUB)

    # タイトル＆サブタイトル
    draw.text((46, 66), title, font=f_title, fill=TEXT_WHITE)
    draw.text((48, 112), subtitle, font=f_sub, fill=TEXT_SUB)

    # 区切り線
    draw.line([(46, 144), (WIDTH - 46, 144)], fill=(110, 150, 220, 95), width=1)
    return img


def draw_panel(img, box, border_color=PANEL_BORDER):
    """半透明の角丸パネルを描画する"""
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    d.rounded_rectangle(box, radius=14, fill=PANEL_BG, outline=border_color, width=1)
    img.alpha_composite(overlay)


def paste_fit(img, path, box, radius=12):
    """画像を比率維持またはカバーで角丸枠内に綺麗に貼り込む"""
    x1, y1, x2, y2 = box
    bw, bh = x2 - x1, y2 - y1
    src = Image.open(path).convert("RGBA")
    sw, sh = src.size
    scale = max(bw / sw, bh / sh)
    nw, nh = int(sw * scale), int(sh * scale)
    src = src.resize((nw, nh), Image.Resampling.LANCZOS)
    cx, cy = (nw - bw) // 2, (nh - bh) // 2
    cropped = src.crop((cx, cy, cx + bw, cy + bh))

    mask = Image.new("L", (bw, bh), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, bw, bh), radius=radius, fill=255)
    img.paste(cropped, (x1, y1), mask)

    d = ImageDraw.Draw(img)
    d.rounded_rectangle((x1, y1, x2, y2), radius=radius, outline=(120, 185, 255, 130), width=2)


def draw_time_badges(img, manual_str, ai_str, y=640):
    """下部に「人力目安 vs AI自動実行」の比較バッジを表示する"""
    if manual_str == "—" and ai_str == "—":
        return
    draw_panel(img, (46, y, WIDTH - 46, y + 54), border_color=(120, 175, 255, 120))
    d = ImageDraw.Draw(img)
    f_lbl = load_font(FONT_GOTHIC_BOLD, 18)
    f_val = load_font(FONT_GOTHIC_BOLD, 22)

    d.text((76, y + 15), "人力（手作業）目安:", font=f_lbl, fill=TEXT_SUB)
    d.text((285, y + 12), manual_str, font=f_val, fill=ACCENT_MAGENTA)

    d.line([(WIDTH // 2, y + 12), (WIDTH // 2, y + 42)], fill=(120, 150, 210, 120), width=1)

    d.text((WIDTH // 2 + 40, y + 15), "今回（AI自動化）:", font=f_lbl, fill=TEXT_SUB)
    d.text((WIDTH // 2 + 245, y + 12), ai_str, font=f_val, fill=ACCENT_CYAN)


def wrap_japanese(text, max_chars=26):
    """日本語テキストを文字数ベースで自然に折り返す"""
    lines = []
    while len(text) > max_chars:
        lines.append(text[:max_chars])
        text = text[max_chars:]
    if text:
        lines.append(text)
    return lines


def draw_bullets(img, bullets, start_x, start_y, max_chars=25, line_gap=10, font_size=19, color=TEXT_WHITE):
    d = ImageDraw.Draw(img)
    f = load_font(FONT_GOTHIC_REG, font_size)
    y = start_y
    for b in bullets:
        wrapped = wrap_japanese(b, max_chars=max_chars)
        for i, line in enumerate(wrapped):
            prefix = "▸ " if i == 0 else "   "
            fill_c = ACCENT_CYAN if i == 0 else color
            if i == 0:
                d.text((start_x, y), prefix, font=f, fill=fill_c)
                d.text((start_x + 24, y), line, font=f, fill=color)
            else:
                d.text((start_x + 24, y), line, font=f, fill=color)
            y += font_size + 9
        y += line_gap


def render_slide(ch, idx, total):
    """チャプター定義に応じて1280×720スライドPNGを生成して返す"""
    img = create_base_canvas(idx, total, ch["tag"], ch["title"], ch["subtitle"])
    layout = ch["layout"]
    d = ImageDraw.Draw(img)

    if layout == "hero":
        paste_fit(img, os.path.join(SHOT_DIR, ch["image"]), (46, 170, 796, 592))
        draw_panel(img, (824, 170, WIDTH - 46, 592))
        d = ImageDraw.Draw(img)
        d.text((850, 198), "この動画でわかること", font=load_font(FONT_GOTHIC_BOLD, 21), fill=ACCENT_GOLD)
        draw_bullets(img, ch["bullets"], 850, 248, max_chars=17, line_gap=18, font_size=19)
        d.rounded_rectangle((850, 510, WIDTH - 72, 562), radius=10, fill=(28, 86, 125, 220))
        d.text((878, 524), "全12チャプター  /  約 7 分 00 秒", font=load_font(FONT_GOTHIC_BOLD, 20), fill=TEXT_WHITE)

    elif layout == "overview":
        paste_fit(img, os.path.join(SHOT_DIR, ch["images"][0]), (46, 170, 626, 405))
        paste_fit(img, os.path.join(SHOT_DIR, ch["images"][1]), (46, 422, 626, 616))
        draw_panel(img, (654, 170, WIDTH - 46, 616))
        d = ImageDraw.Draw(img)
        d.text((682, 194), "制作パイプライン（全9工程）", font=load_font(FONT_GOTHIC_BOLD, 21), fill=ACCENT_GOLD)
        draw_bullets(img, ch["bullets"], 682, 244, max_chars=23, line_gap=18, font_size=19)

    elif layout == "terminal_compare":
        # 左: 実際のコマンドログ風パネル
        draw_panel(img, (46, 170, 650, 616), border_color=(70, 210, 255, 130))
        d = ImageDraw.Draw(img)
        d.text((72, 196), "実行ログ（自動化側）", font=load_font(FONT_GOTHIC_BOLD, 20), fill=ACCENT_CYAN)
        f_code = load_font(FONT_MONO if os.path.exists(FONT_MONO) else FONT_GOTHIC_REG, 16)
        y = 248
        for line in ch["code_lines"]:
            col = ACCENT_GOLD if "1618" in line else (ACCENT_CYAN if line.startswith("$") else TEXT_WHITE)
            for wl in wrap_japanese(line, max_chars=48):
                d.text((70, y), wl, font=f_code, fill=col)
                y += 30
            y += 14

        # 右: 人力の場合
        draw_panel(img, (676, 170, WIDTH - 46, 616), border_color=(232, 92, 224, 130))
        d = ImageDraw.Draw(img)
        d.text((704, 196), "もし人力でやるなら…", font=load_font(FONT_GOTHIC_BOLD, 20), fill=ACCENT_MAGENTA)
        draw_bullets(img, ch["manual_steps"], 704, 248, max_chars=22, line_gap=16, font_size=18)

    elif layout == "split_shot":
        paste_fit(img, os.path.join(SHOT_DIR, ch["image"]), (46, 172, 740, 610))
        draw_panel(img, (766, 172, WIDTH - 46, 610))
        d = ImageDraw.Draw(img)
        d.text((792, 196), "ポイント & 人力との違い", font=load_font(FONT_GOTHIC_BOLD, 20), fill=ACCENT_GOLD)
        draw_bullets(img, ch["bullets"], 792, 244, max_chars=19, line_gap=13, font_size=18)

    elif layout == "debug_compare":
        paste_fit(img, os.path.join(SHOT_DIR, ch["image"]), (46, 172, 600, 610))
        draw_panel(img, (626, 172, WIDTH - 46, 610))
        d = ImageDraw.Draw(img)
        d.text((654, 194), "発見した課題と修正内容（4件）", font=load_font(FONT_GOTHIC_BOLD, 20), fill=ACCENT_GOLD)
        y = 242
        f_head = load_font(FONT_GOTHIC_BOLD, 19)
        f_body = load_font(FONT_GOTHIC_REG, 16)
        for head, body in ch["issues"]:
            d.rounded_rectangle((652, y, WIDTH - 70, y + 76), radius=10, fill=(24, 32, 62, 225),
                                outline=(232, 92, 224, 110), width=1)
            d.text((668, y + 10), f"● {head}", font=f_head, fill=ACCENT_MAGENTA)
            for li, bl in enumerate(wrap_japanese(body, max_chars=30)):
                d.text((668, y + 38 + li * 20), bl, font=f_body, fill=TEXT_WHITE)
            y += 88

    elif layout == "triptych":
        w3 = (WIDTH - 92 - 32) // 3
        labels = ["0.0s (Frame 1)", "10.0s (Frame 240)", "20.0s (Frame 480)"]
        f_cap = load_font(FONT_GOTHIC_BOLD, 16)
        for i, p in enumerate(ch["images"]):
            x1 = 46 + i * (w3 + 16)
            paste_fit(img, os.path.join(SHOT_DIR, p), (x1, 172, x1 + w3, 412))
            d = ImageDraw.Draw(img)
            d.text((x1 + 12, 420), labels[i], font=f_cap, fill=ACCENT_CYAN)
        draw_panel(img, (46, 456, WIDTH - 46, 620))
        draw_bullets(img, ch["bullets"], 76, 474, max_chars=56, line_gap=7, font_size=18)

    elif layout == "stats_shot":
        paste_fit(img, os.path.join(SHOT_DIR, ch["image"]), (46, 172, 740, 610))
        draw_panel(img, (766, 172, WIDTH - 46, 610))
        d = ImageDraw.Draw(img)
        d.text((794, 196), "レンダリング実測データ", font=load_font(FONT_GOTHIC_BOLD, 20), fill=ACCENT_GOLD)
        y = 250
        f_k = load_font(FONT_GOTHIC_REG, 16)
        f_v = load_font(FONT_GOTHIC_BOLD, 22)
        for k, v in ch["stats"]:
            d.rounded_rectangle((792, y, WIDTH - 70, y + 72), radius=10, fill=(24, 34, 66, 230))
            d.text((810, y + 10), k, font=f_k, fill=TEXT_SUB)
            d.text((810, y + 36), v, font=f_v, fill=ACCENT_CYAN)
            y += 84

    elif layout == "audio_diagram":
        # 左: コード進行と疑似波形ビジュアル
        draw_panel(img, (46, 172, 650, 610))
        d = ImageDraw.Draw(img)
        d.text((72, 196), "BGMコード進行（20秒サイクル）", font=load_font(FONT_GOTHIC_BOLD, 20), fill=ACCENT_CYAN)
        chords = ["Fmaj9", "Dm9", "Bbmaj9", "C6add9"]
        cw = 128
        for i, ch_name in enumerate(chords):
            cx = 72 + i * (cw + 12)
            d.rounded_rectangle((cx, 248, cx + cw, 318), radius=10,
                                fill=(34, 62, 118, 220), outline=ACCENT_MAGENTA, width=2)
            d.text((cx + 22, 270), ch_name, font=load_font(FONT_GOTHIC_BOLD, 21), fill=TEXT_WHITE)

        # 疑似波形を描画
        d.text((72, 352), "ダッキング処理（声の区間だけBGMを自動低減）", font=load_font(FONT_GOTHIC_BOLD, 17), fill=ACCENT_GOLD)
        rng = random.Random(7)
        for i in range(68):
            bx = 72 + i * 8
            is_voice = (6 <= i <= 15) or (20 <= i <= 31) or (37 <= i <= 49) or (53 <= i <= 63)
            bh = rng.randint(28, 72) if is_voice else rng.randint(10, 32)
            col = ACCENT_MAGENTA if is_voice else ACCENT_CYAN
            d.rounded_rectangle((bx, 470 - bh, bx + 5, 470 + bh), radius=2, fill=col)

        d.text((72, 560), "■ ピンク: ナレーション区間   ■ シアン: アンビエントBGM", font=load_font(FONT_GOTHIC_REG, 15), fill=TEXT_SUB)

        # 右: 説明
        draw_panel(img, (676, 172, WIDTH - 46, 610))
        d = ImageDraw.Draw(img)
        d.text((704, 196), "音作りの工夫と手作業比較", font=load_font(FONT_GOTHIC_BOLD, 20), fill=ACCENT_GOLD)
        draw_bullets(img, ch["bullets"], 704, 246, max_chars=21, line_gap=14, font_size=18)

    elif layout == "quad_grid":
        gw, gh = 330, 195
        for i, p in enumerate(ch["images"]):
            gx = 46 + (i % 2) * (gw + 14)
            gy = 172 + (i // 2) * (gh + 14)
            paste_fit(img, os.path.join(SHOT_DIR, p), (gx, gy, gx + gw, gy + gh))
        draw_panel(img, (744, 172, WIDTH - 46, 576))
        d = ImageDraw.Draw(img)
        d.text((772, 196), "統合パイプライン", font=load_font(FONT_GOTHIC_BOLD, 20), fill=ACCENT_GOLD)
        draw_bullets(img, ch["bullets"], 772, 248, max_chars=19, line_gap=18, font_size=18)

    elif layout == "summary_chart":
        draw_panel(img, (46, 168, WIDTH - 46, 620))
        d = ImageDraw.Draw(img)
        d.text((76, 188), "工程別の所要時間比較（分）  —  ■ 人力目安（中央値）  ■ 今回（AI自動実行）",
               font=load_font(FONT_GOTHIC_BOLD, 18), fill=TEXT_WHITE)

        f_lbl = load_font(FONT_GOTHIC_BOLD, 16)
        f_num = load_font(FONT_GOTHIC_REG, 15)
        max_min = 160.0
        bar_x0 = 250
        bar_max_w = 870
        y = 234
        for name, m_min, a_min in ch["bars"]:
            d.text((76, y + 6), name, font=f_lbl, fill=TEXT_SUB)
            mw = max(8, int(bar_max_w * (m_min / max_min)))
            aw = max(6, int(bar_max_w * (a_min / max_min)))
            # 人力バー（上段）
            d.rounded_rectangle((bar_x0, y, bar_x0 + mw, y + 16), radius=5, fill=ACCENT_MAGENTA)
            d.text((bar_x0 + mw + 8, y - 1), f"{m_min:.0f}分", font=f_num, fill=ACCENT_MAGENTA)
            # 自動バー（下段）
            d.rounded_rectangle((bar_x0, y + 19, bar_x0 + aw, y + 32), radius=4, fill=ACCENT_CYAN)
            d.text((bar_x0 + aw + 8, y + 16), f"{a_min:.1f}分", font=f_num, fill=ACCENT_CYAN)
            y += 42

    draw_time_badges(img, ch["manual_time"], ch["ai_time"], y=640)

    out_png = os.path.join(WORK_DIR, f"slide_{ch['id']}.png")
    img.convert("RGB").save(out_png)
    return out_png


# ==============================================================================
# TTS & アンビエントBGM 生成
# ==============================================================================

def synthesize_tts(text, out_wav, rate=-1):
    """PowerShell 経由で Windows 標準 TTS (Microsoft Haruka Desktop) を実行する"""
    safe_text = text.replace("'", "''")
    ps_script = (
        "Add-Type -AssemblyName System.Speech; "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        "$s.SelectVoice('Microsoft Haruka Desktop'); "
        f"$s.Rate = {rate}; "
        "$s.Volume = 100; "
        f"$s.SetOutputToWaveFile('{out_wav}'); "
        f"$s.Speak('{safe_text}'); "
        "$s.Dispose()"
    )
    subprocess.run(["powershell", "-NoProfile", "-Command", ps_script], check=True)


def normalize_wav(src_wav, dst_wav):
    subprocess.run(
        ["ffmpeg", "-y", "-i", src_wav, "-ar", str(SAMPLE_RATE), "-ac", "1", "-c:a", "pcm_s16le", dst_wav],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def get_wav_duration(filepath):
    with wave.open(filepath, "rb") as wf:
        return wf.getnframes() / wf.getframerate()


def midi_to_hz(midi_note):
    return 440.0 * (2.0 ** ((midi_note - 69) / 12.0))


def synthesize_long_bgm(total_seconds, out_wav):
    """約7分間（20秒サイクルを滑らかに繰り返す）幻想アンビエントBGMを高速生成する"""
    cycle_s = 20.0
    cycle_n = int(SAMPLE_RATE * cycle_s)
    cyc_l = [0.0] * cycle_n
    cyc_r = [0.0] * cycle_n

    chords = [
        (0.0, 6.0, [53, 60, 64, 67, 69]),   # Fmaj9
        (4.5, 11.0, [50, 57, 60, 64, 67]),  # Dm9
        (9.5, 16.0, [46, 53, 57, 60, 64]),  # Bbmaj9
        (14.5, 20.0, [48, 55, 57, 62, 64]), # C6add9
    ]

    for start_s, end_s, notes in chords:
        s_idx = int(start_s * SAMPLE_RATE)
        e_idx = min(cycle_n, int(end_s * SAMPLE_RATE))
        seg_len = max(1, e_idx - s_idx)
        for ni, note in enumerate(notes):
            freq = midi_to_hz(note)
            pan = 0.22 + 0.56 * (ni / max(1, len(notes) - 1))
            lg, rg = math.cos(pan * math.pi / 2.0), math.sin(pan * math.pi / 2.0)
            for i in range(s_idx, e_idx):
                t = i / SAMPLE_RATE
                env = math.sin(((i - s_idx) / seg_len) * math.pi) ** 1.3
                val = (
                    0.58 * math.sin(2.0 * math.pi * freq * t)
                    + 0.26 * math.sin(2.0 * math.pi * (freq * 1.003) * t + 0.5)
                    + 0.10 * math.sin(2.0 * math.pi * (freq * 2.0) * t)
                ) * env * 0.085
                cyc_l[i] += val * lg
                cyc_r[i] += val * rg

    # 煌めくベル音
    rng = random.Random(101)
    bell_notes = [72, 74, 76, 79, 81, 84, 86]
    for bt in [0.6, 2.8, 5.4, 8.1, 10.7, 13.2, 15.8, 18.2]:
        freq = midi_to_hz(rng.choice(bell_notes))
        s_idx = int(bt * SAMPLE_RATE)
        e_idx = min(cycle_n, s_idx + int(2.4 * SAMPLE_RATE))
        pan = rng.uniform(0.18, 0.82)
        lg, rg = math.cos(pan * math.pi / 2.0), math.sin(pan * math.pi / 2.0)
        for i in range(s_idx, e_idx):
            dt = (i - s_idx) / SAMPLE_RATE
            env = math.exp(-dt * 2.5) * (1.0 - math.exp(-dt * 75.0))
            val = (0.72 * math.sin(2.0 * math.pi * freq * dt) + 0.20 * math.sin(2.0 * math.pi * freq * 2.002 * dt)) * env * 0.10
            cyc_l[i] += val * lg
            cyc_r[i] += val * rg

    total_n = int(SAMPLE_RATE * total_seconds)
    fade_in = int(1.5 * SAMPLE_RATE)
    fade_out = int(3.0 * SAMPLE_RATE)

    with wave.open(out_wav, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        chunk = bytearray()
        for i in range(total_n):
            ci = i % cycle_n
            lv, rv = cyc_l[ci], cyc_r[ci]
            if i < fade_in:
                g = i / fade_in
                lv *= g
                rv *= g
            elif i > total_n - fade_out:
                g = max(0.0, (total_n - i) / fade_out)
                lv *= g
                rv *= g
            chunk += struct.pack(
                "<hh",
                int(max(-0.95, min(0.95, lv)) * 32767),
                int(max(-0.95, min(0.95, rv)) * 32767),
            )
            if len(chunk) >= 65536:
                wf.writeframes(chunk)
                chunk.clear()
        if chunk:
            wf.writeframes(chunk)
    print(f"[SAVED] Long ambient BGM ({total_seconds:.1f}s) -> {out_wav}")


def read_mono_samples(filepath):
    with wave.open(filepath, "rb") as wf:
        raw = wf.readframes(wf.getnframes())
    vals = struct.unpack(f"<{len(raw) // 2}h", raw)
    return [v / 32768.0 for v in vals]


# ==============================================================================
# メイン処理
# ==============================================================================

def main():
    print("=== 7分間メイキング比較動画 生成スタート ===")
    total_ch = len(CHAPTERS)

    # 1. 各チャプターのスライド生成 & ナレーション音声合成
    narration_infos = []
    total_speech_s = 0.0
    for idx, ch in enumerate(CHAPTERS):
        slide_png = render_slide(ch, idx, total_ch)
        raw_wav = os.path.join(WORK_DIR, f"tts_raw_{ch['id']}.wav")
        norm_wav = os.path.join(WORK_DIR, f"tts_44k_{ch['id']}.wav")
        synthesize_tts(ch["narration"], raw_wav, rate=2)
        normalize_wav(raw_wav, norm_wav)
        dur = get_wav_duration(norm_wav)
        total_speech_s += dur
        narration_infos.append({
            "chapter": ch,
            "slide": slide_png,
            "wav": norm_wav,
            "speech_dur": dur,
        })
        print(f"[CH {idx+1:02d}] {ch['id']} | speech={dur:.2f}s")

    # 2. 目標 420秒（7分00秒）に合わせて各チャプターの前後余白を自動調整
    remaining = max(total_ch * 1.4, TARGET_TOTAL_SECONDS - total_speech_s)
    pad_each = remaining / total_ch
    print(f"[INFO] Total speech={total_speech_s:.1f}s | pad_each={pad_each:.2f}s")

    timeline = []
    cursor = 0.0
    for info in narration_infos:
        ch_dur = info["speech_dur"] + pad_each
        info["start"] = cursor
        info["duration"] = ch_dur
        info["speech_start"] = cursor + 0.55
        cursor += ch_dur
        timeline.append(info)

    total_duration = cursor
    print(f"[INFO] Final planned duration: {total_duration:.2f}s ({total_duration/60:.2f} min)")

    # 3. 各チャプターの映像クリップ（0.5秒フェードイン／フェードアウト）を作成
    concat_list_path = os.path.join(WORK_DIR, "concat.txt")
    with open(concat_list_path, "w", encoding="utf-8") as cf:
        for info in timeline:
            cid = info["chapter"]["id"]
            seg_mp4 = os.path.join(WORK_DIR, f"seg_{cid}.mp4")
            dur = info["duration"]
            fade_out_st = max(0.2, dur - 0.45)
            vf = (
                f"fade=t=in:st=0:d=0.45,"
                f"fade=t=out:st={fade_out_st:.2f}:d=0.45,"
                f"format=yuv420p"
            )
            subprocess.run(
                [
                    "ffmpeg", "-y",
                    "-loop", "1", "-t", f"{dur:.3f}", "-i", info["slide"],
                    "-vf", vf,
                    "-r", str(FPS),
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "22",
                    "-pix_fmt", "yuv420p",
                    seg_mp4,
                ],
                check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
            cf.write(f"file '{seg_mp4.replace(chr(92), '/')}'\n")
            print(f"[CLIP] {cid} ({dur:.2f}s)")

    # 4. 映像クリップを連結
    video_only = os.path.join(WORK_DIR, "video_only.mp4")
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", concat_list_path, "-c", "copy", video_only],
        check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    # 5. 全編BGM生成＋ナレーション音声をタイムライン配置してffmpegでダッキング統合
    bgm_wav = os.path.join(WORK_DIR, "bgm_7m.wav")
    synthesize_long_bgm(total_duration, bgm_wav)

    narr_track_wav = os.path.join(WORK_DIR, "narr_full.wav")
    total_samples = int(SAMPLE_RATE * total_duration)
    with wave.open(narr_track_wav, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        buf = [0.0] * total_samples
        for info in timeline:
            samples = read_mono_samples(info["wav"])
            s_idx = int(info["speech_start"] * SAMPLE_RATE)
            for j, val in enumerate(samples):
                pos = s_idx + j
                if 0 <= pos < total_samples:
                    buf[pos] += val * 0.90
        packed = struct.pack(f"<{total_samples}h", *[int(max(-0.98, min(0.98, v)) * 32767) for v in buf])
        wf.writeframes(packed)

    # 最終マージ: asplit でナレーションを2系統に分け、sidechaincompress で滑らかにダッキング合成
    final_mp4 = os.path.join(OUTPUT_DIR, "making_of_manual_vs_ai_7m.mp4")
    fc = (
        "[1:a]volume=0.55[bgm];"
        "[2:a]volume=1.15,aformat=channel_layouts=stereo,asplit=2[vox_sc][vox_mix];"
        "[bgm][vox_sc]sidechaincompress=threshold=0.025:ratio=4:attack=120:release=450[bgm_duck];"
        "[bgm_duck][vox_mix]amix=inputs=2:duration=first:dropout_transition=2,alimiter=limit=0.92[aout]"
    )
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", video_only,
            "-i", bgm_wav,
            "-i", narr_track_wav,
            "-filter_complex", fc,
            "-map", "0:v:0",
            "-map", "[aout]",
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "160k", "-ac", "2",
            "-movflags", "+faststart",
            "-shortest",
            final_mp4,
        ],
        check=True,
    )

    # 検証用スクリーンショット抽出
    for ts, name in [
        (3.0, "11_making_of_opening.png"),
        (total_duration * 0.42, "12_making_of_debug.png"),
        (total_duration * 0.95, "13_making_of_summary.png"),
    ]:
        out_p = os.path.join(SHOT_DIR, name)
        subprocess.run(
            ["ffmpeg", "-y", "-ss", f"{ts:.1f}", "-i", final_mp4, "-frames:v", "1", out_p],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        print(f"[SAVED] {out_p}")

    # タイムライン情報をJSONでも残しておく
    meta_path = os.path.join(OUTPUT_DIR, "making_of_timeline.json")
    with open(meta_path, "w", encoding="utf-8") as mf:
        json.dump(
            [
                {
                    "id": i["chapter"]["id"],
                    "title": i["chapter"]["title"],
                    "start_s": round(i["start"], 2),
                    "duration_s": round(i["duration"], 2),
                    "speech_s": round(i["speech_dur"], 2),
                }
                for i in timeline
            ],
            mf,
            ensure_ascii=False,
            indent=2,
        )

    print(f"[DONE] 7-minute making-of video saved -> {final_mp4}")


if __name__ == "__main__":
    main()
