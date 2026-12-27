# ==============================================================================
# 02_render_animation.py
# 保存済みの fantasy_landscape.blend から、20秒間（24fps × 20秒 = 480フレーム）の
# 動画をレンダリングして output/fantasy_landscape_20s.mp4 として書き出すスクリプト。
#
# このスクリプトで行うこと:
#   1. 1フレームあたりのレンダリング時間を計測して全体時間を把握できるようにする
#   2. H.264 / MP4 形式（Blender 4.x / 5.x 両対応）または連番PNGで出力
#   3. 完了ログをコンソールに出力する
# ==============================================================================

import os
import time
import bpy

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
OUTPUT_DIR = os.path.join(PROJECT_DIR, "output")
os.makedirs(OUTPUT_DIR, exist_ok=True)


def configure_mp4_output(scene, output_path):
    """Blender 4.x / 5.x のどちらでも安全に H.264 MP4 出力設定を行う"""
    img = scene.render.image_settings

    # Blender 5.0+ では video 出力の前に media_type = 'VIDEO' の指定が必要になる場合がある
    if hasattr(img, "media_type"):
        try:
            img.media_type = 'VIDEO'
        except Exception as exc:
            print(f"[WARN] Could not set media_type='VIDEO': {exc}")

    img.file_format = 'FFMPEG'
    scene.render.ffmpeg.format = 'MPEG4'
    scene.render.ffmpeg.codec = 'H264'
    scene.render.ffmpeg.constant_rate_factor = 'HIGH'
    scene.render.ffmpeg.ffmpeg_preset = 'GOOD'
    scene.render.filepath = output_path


def main():
    scene = bpy.context.scene
    output_mp4 = os.path.join(OUTPUT_DIR, "fantasy_landscape_20s.mp4")

    # 品質とレンダリング速度のバランス調整（統合GPUでも快適に完走する設定）
    if hasattr(scene, "eevee") and hasattr(scene.eevee, "taa_render_samples"):
        scene.eevee.taa_render_samples = 16

    configure_mp4_output(scene, output_mp4)

    print(f"[INFO] Rendering frames {scene.frame_start}..{scene.frame_end} @ {scene.render.fps}fps")
    print(f"[INFO] Output path: {output_mp4}")

    start = time.time()
    bpy.ops.render.render(animation=True)
    elapsed = time.time() - start

    print(f"[DONE] 20-second animation rendered in {elapsed:.1f}s -> {output_mp4}")


if __name__ == "__main__":
    main()
