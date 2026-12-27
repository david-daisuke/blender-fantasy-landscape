# ==============================================================================
# 05_compose_final_video.py
# ffmpeg を使って以下を1本の完成動画へ統合するスクリプト:
#   - 元の20秒アニメーション動画 (output/fantasy_landscape_20s.mp4)
#   - 左上の控えめなバッジ (renders/subtitles/badge.png)
#   - フェードイン・フェードアウト付きの4枚の日本語タイトル／解説PNG
#   - アンビエントBGM＋日本語ナレーション音声 (output/final_mix.wav)
# さらに、完成動画から4枚の検証スクリーンショットを screenshots/ に抽出する。
# ==============================================================================

import os
import subprocess

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
OUTPUT_DIR = os.path.join(PROJECT_DIR, "output")
SUB_DIR = os.path.join(PROJECT_DIR, "renders", "subtitles")
SCREENSHOT_DIR = os.path.join(PROJECT_DIR, "screenshots")

BASE_VIDEO = os.path.join(OUTPUT_DIR, "fantasy_landscape_20s.mp4")
AUDIO_MIX = os.path.join(OUTPUT_DIR, "final_mix.wav")
FINAL_VIDEO = os.path.join(OUTPUT_DIR, "fantasy_landscape_20s_narrated.mp4")


def build_filter_complex():
    """
    各PNGオーバーレイを20秒の映像ストリームに順番に合成するffmpegフィルタグラフ。
    各字幕カードは 0.5秒のフェードイン / フェードアウト付きで滑らかに切り替わる。
    """
    cards = [
        # (入力インデックス, 表示開始秒, 表示終了秒)
        (2, 0.3, 4.7),   # card_01: タイトル
        (3, 4.9, 10.0),  # card_02: ストーリー1
        (4, 10.2, 15.0), # card_03: 演出・技術解説
        (5, 15.2, 19.7), # card_04: クレジット
    ]
    fade_d = 0.5

    parts = []
    # 入力1: 左上バッジ（常時表示、0.4秒でフェードイン）
    parts.append("[1:v]format=rgba,fade=t=in:st=0.0:d=0.4:alpha=1[badge]")
    parts.append("[0:v][badge]overlay=0:0:shortest=1[v0]")

    prev = "v0"
    for step, (in_idx, t_start, t_end) in enumerate(cards, start=1):
        c_label = f"c{step}"
        out_label = f"v{step}"
        fade_out_st = round(t_end - fade_d, 2)
        parts.append(
            f"[{in_idx}:v]format=rgba,"
            f"fade=t=in:st={t_start}:d={fade_d}:alpha=1,"
            f"fade=t=out:st={fade_out_st}:d={fade_d}:alpha=1[{c_label}]"
        )
        parts.append(
            f"[{prev}][{c_label}]overlay=0:0:enable='between(t,{t_start},{t_end})':shortest=1[{out_label}]"
        )
        prev = out_label

    return ";".join(parts), prev


def extract_preview_frame(video_path, timestamp_s, out_png):
    """完成動画の指定秒数から静止画PNGを切り出して確認用スクリーンショットにする"""
    subprocess.run(
        ["ffmpeg", "-y", "-ss", str(timestamp_s), "-i", video_path, "-frames:v", "1", out_png],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    print(f"[SAVED] Preview frame @ {timestamp_s}s -> {out_png}")


def main():
    filter_complex, video_out_label = build_filter_complex()

    cmd = [
        "ffmpeg", "-y",
        "-i", BASE_VIDEO,
        "-loop", "1", "-t", "20", "-i", os.path.join(SUB_DIR, "badge.png"),
        "-loop", "1", "-t", "20", "-i", os.path.join(SUB_DIR, "card_01.png"),
        "-loop", "1", "-t", "20", "-i", os.path.join(SUB_DIR, "card_02.png"),
        "-loop", "1", "-t", "20", "-i", os.path.join(SUB_DIR, "card_03.png"),
        "-loop", "1", "-t", "20", "-i", os.path.join(SUB_DIR, "card_04.png"),
        "-i", AUDIO_MIX,
        "-filter_complex", filter_complex,
        "-map", f"[{video_out_label}]",
        "-map", "6:a:0",
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "18",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",
        "-movflags", "+faststart",
        FINAL_VIDEO,
    ]

    print("[INFO] Composing final video with subtitles and audio...")
    subprocess.run(cmd, check=True)
    print(f"[DONE] Final narrated video saved -> {FINAL_VIDEO}")

    # 工程確認・ドキュメント掲載用の代表フレームを切り出し
    for ts, name in [
        (2.0, "07_titled_02s.png"),
        (7.5, "08_titled_07s.png"),
        (12.5, "09_titled_12s.png"),
        (17.5, "10_titled_17s.png"),
    ]:
        extract_preview_frame(FINAL_VIDEO, ts, os.path.join(SCREENSHOT_DIR, name))


if __name__ == "__main__":
    main()
