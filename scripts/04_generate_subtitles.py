# ==============================================================================
# 04_generate_subtitles.py
# Pillow (PIL) を使って、幻想的な雰囲気に合う日本語タイトル・解説テロップの
# 透過PNG（1280×720 RGBA）を生成するスクリプト。
#
# 使用フォント:
#   - タイトル / 詩的な解説: 游明朝 (yumindb.ttf / yumin.ttf)
#   - 英語サブタイトル / 技術クレジット: 游ゴシック (YuGothB.ttc / meiryo.ttc)
# ==============================================================================

import os
from PIL import Image, ImageDraw, ImageFilter, ImageFont

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
OUT_DIR = os.path.join(PROJECT_DIR, "renders", "subtitles")
os.makedirs(OUT_DIR, exist_ok=True)

WIDTH, HEIGHT = 1280, 720

FONT_MINCHO_BOLD = r"C:\Windows\Fonts\yumindb.ttf"
FONT_MINCHO = r"C:\Windows\Fonts\yumin.ttf"
FONT_GOTHIC = r"C:\Windows\Fonts\YuGothB.ttc"


def load_font(path, size):
    """フォントファイルを読み込む（見つからない場合はデフォルトフォントへフォールバック）"""
    if os.path.exists(path):
        return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def draw_centered_text_with_glow(img, y, text, font, fill=(255, 255, 255, 255),
                                 glow_color=(120, 210, 255, 190), glow_radius=7):
    """文字の背後に柔らかい発光グロウ＋影を描画し、暗部でも明部でも読みやすくする"""
    glow_layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    g_draw = ImageDraw.Draw(glow_layer)
    bbox = g_draw.textbbox((0, 0), text, font=font)
    text_w = bbox[2] - bbox[0]
    x = (WIDTH - text_w) // 2

    # 外側の柔らかな光の滲み
    g_draw.text((x, y), text, font=font, fill=glow_color)
    glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(glow_radius))

    # 視認性を高めるドロップシャドウ
    shadow_layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    s_draw = ImageDraw.Draw(shadow_layer)
    s_draw.text((x + 2, y + 3), text, font=font, fill=(6, 8, 22, 220))
    shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(4))

    img.alpha_composite(shadow_layer)
    img.alpha_composite(glow_layer)

    t_draw = ImageDraw.Draw(img)
    t_draw.text((x, y), text, font=font, fill=fill)


def add_bottom_gradient_band(img, height=210, max_alpha=135):
    """字幕の背後にさりげない暗めのグラデーション帯を敷き、文字を上品に際立たせる"""
    band = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(band)
    for dy in range(height):
        t = dy / max(1, height - 1)
        alpha = int(max_alpha * (t ** 1.6))
        y = HEIGHT - height + dy
        draw.line([(0, y), (WIDTH, y)], fill=(8, 10, 28, alpha))
    img.alpha_composite(band)


def make_badge():
    """左上に常時表示する控えめなタイトルバッジ"""
    img = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    font = load_font(FONT_GOTHIC, 18)
    label = "BLENDER 5.3.1  |  PROCEDURAL FANTASY"
    bbox = draw.textbbox((0, 0), label, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    pad_x, pad_y = 14, 7
    draw.rounded_rectangle(
        (26, 24, 26 + tw + pad_x * 2, 24 + th + pad_y * 2),
        radius=12,
        fill=(12, 16, 40, 115),
        outline=(130, 215, 255, 130),
        width=1,
    )
    draw.text((26 + pad_x, 24 + pad_y - 2), label, font=font, fill=(225, 242, 255, 230))
    path = os.path.join(OUT_DIR, "badge.png")
    img.save(path)
    print(f"[SAVED] {path}")


def make_title_card():
    """0秒〜4.7秒: メインタイトルカード"""
    img = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    add_bottom_gradient_band(img, height=250, max_alpha=145)
    title_font = load_font(FONT_MINCHO_BOLD, 48)
    sub_font = load_font(FONT_GOTHIC, 22)

    draw_centered_text_with_glow(
        img, 548, "浮遊島と光るクリスタルの聖域", title_font,
        fill=(255, 255, 255, 255), glow_color=(90, 215, 255, 200), glow_radius=8
    )

    # 繊細な中央のライン装飾
    draw = ImageDraw.Draw(img)
    draw.line([(WIDTH // 2 - 180, 616), (WIDTH // 2 + 180, 616)], fill=(195, 145, 255, 190), width=2)

    draw_centered_text_with_glow(
        img, 628, "Floating Sanctuary of Glowing Crystals", sub_font,
        fill=(220, 235, 255, 240), glow_color=(220, 100, 255, 140), glow_radius=5
    )
    path = os.path.join(OUT_DIR, "card_01.png")
    img.save(path)
    print(f"[SAVED] {path}")


def make_caption_card(filename, main_text, sub_text=None, glow_color=(120, 215, 255, 180)):
    """下部に表示するストーリー解説・演出キャプションカード"""
    img = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 0))
    add_bottom_gradient_band(img, height=200, max_alpha=135)

    main_font = load_font(FONT_MINCHO_BOLD, 34)
    sub_font = load_font(FONT_GOTHIC, 19)

    y_main = 592 if sub_text else 612
    draw_centered_text_with_glow(img, y_main, main_text, main_font, glow_color=glow_color, glow_radius=6)

    if sub_text:
        draw_centered_text_with_glow(
            img, 646, sub_text, sub_font,
            fill=(205, 225, 255, 230), glow_color=(120, 160, 255, 110), glow_radius=4
        )

    path = os.path.join(OUT_DIR, filename)
    img.save(path)
    print(f"[SAVED] {path}")


def main():
    make_badge()
    make_title_card()
    make_caption_card(
        "card_02.png",
        "静寂の空に浮かぶ島々と、古代の光の門",
        "Floating islands and an ancient luminous gate above the twilight mirror lake",
        glow_color=(230, 120, 255, 170),
    )
    make_caption_card(
        "card_03.png",
        "シアンとマゼンタの結晶が、夜空と湖面をやさしく照らす",
        "Cyan & magenta crystals with Blender 5.3 Compositor Bloom",
        glow_color=(80, 220, 255, 185),
    )
    make_caption_card(
        "card_04.png",
        "Blender 5.3.1 × Python 自動生成",
        "1280×720  ·  24fps  ·  480 frames  ·  EEVEE + Procedural Audio & TTS",
        glow_color=(180, 145, 255, 175),
    )
    print("[DONE] All subtitle overlay PNGs generated.")


if __name__ == "__main__":
    main()
