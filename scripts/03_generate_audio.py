# ==============================================================================
# 03_generate_audio.py
# 幻想的な風景動画（20秒）に合わせた
#   1. プロシージャル・アンビエントBGM（柔らかなパッド和音＋クリスタル風の鈴音）
#   2. 日本語ナレーション（Windows標準 SAPI: Microsoft Haruka Desktop）
# を生成し、BGMにダッキング（声の時に音量を少し下げる処理）をかけて
# output/final_mix.wav にミックス出力するスクリプト。
# ==============================================================================

import math
import os
import random
import struct
import subprocess
import wave

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.abspath(os.path.join(SCRIPT_DIR, ".."))
TMP_DIR = os.path.join(PROJECT_DIR, "renders", "audio_tmp")
OUTPUT_DIR = os.path.join(PROJECT_DIR, "output")

os.makedirs(TMP_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)

SAMPLE_RATE = 44100
DURATION = 20.0
NUM_SAMPLES = int(SAMPLE_RATE * DURATION)


# ------------------------------------------------------------------------------
# 1. アンビエントBGM（幻想的なシンセパッド + クリスタルベル）の合成
# ------------------------------------------------------------------------------

def midi_to_hz(midi_note):
    """MIDIノート番号を周波数（Hz）へ変換する"""
    return 440.0 * (2.0 ** ((midi_note - 69) / 12.0))


def synthesize_ambient_bgm(filepath):
    """
    外部ライブラリ不要（標準ライブラリの math / wave のみ）で
    20秒間の幻想的なステレオ・アンビエントBGMを生成する。
    """
    left = [0.0] * NUM_SAMPLES
    right = [0.0] * NUM_SAMPLES

    # 5秒ごとにゆっくり移り変わる幻想的なコード進行:
    # Fmaj9 -> Dm9 -> Bbmaj9 -> C6add9
    chords = [
        (0.0, 5.8, [53, 60, 64, 67, 69]),   # Fmaj9
        (4.8, 10.8, [50, 57, 60, 64, 67]),  # Dm9
        (9.8, 15.8, [46, 53, 57, 60, 64]),  # Bbmaj9
        (14.8, 20.0, [48, 55, 57, 62, 64]), # C6add9
    ]

    # 温かいシンセパッド（デチューンした正弦波＋倍音＋緩やかなステレオ揺らぎ）
    for start_s, end_s, notes in chords:
        s_idx = max(0, int(start_s * SAMPLE_RATE))
        e_idx = min(NUM_SAMPLES, int(end_s * SAMPLE_RATE))
        seg_len = max(1, e_idx - s_idx)

        for n_i, note in enumerate(notes):
            freq = midi_to_hz(note)
            # ステレオ空間に音を少し左右へ広げる
            pan = 0.25 + 0.50 * (n_i / max(1, len(notes) - 1))
            l_gain = math.cos(pan * math.pi / 2.0)
            r_gain = math.sin(pan * math.pi / 2.0)

            for i in range(s_idx, e_idx):
                t = i / SAMPLE_RATE
                local = (i - s_idx) / seg_len
                # 滑らかなフェードイン＆フェードアウト（sinカーブ）
                env = math.sin(local * math.pi) ** 1.4
                # 微細な揺らぎ（コーラス感）
                val = (
                    0.55 * math.sin(2.0 * math.pi * freq * t)
                    + 0.28 * math.sin(2.0 * math.pi * (freq * 1.003) * t + 0.7)
                    + 0.14 * math.sin(2.0 * math.pi * (freq * 2.0) * t)
                ) * env * 0.10
                # ゆっくりとした呼吸感の LFO
                lfo = 0.85 + 0.15 * math.sin(2.0 * math.pi * 0.22 * t + n_i)
                left[i] += val * lfo * l_gain
                right[i] += val * lfo * r_gain

    # クリスタルのように煌めくハープ・ベルの粒音
    rng = random.Random(42)
    bell_notes = [72, 74, 76, 79, 81, 84, 86, 88]  # ペンタトニック系の透明感ある音階
    bell_times = [0.4, 1.8, 3.1, 4.6, 6.2, 7.7, 9.1, 10.7, 12.0, 13.4, 14.9, 16.3, 17.6, 18.7]
    for bt in bell_times:
        freq = midi_to_hz(rng.choice(bell_notes))
        s_idx = int(bt * SAMPLE_RATE)
        dur = 2.6
        e_idx = min(NUM_SAMPLES, s_idx + int(dur * SAMPLE_RATE))
        pan = rng.uniform(0.15, 0.85)
        l_gain = math.cos(pan * math.pi / 2.0)
        r_gain = math.sin(pan * math.pi / 2.0)
        for i in range(s_idx, e_idx):
            dt = (i - s_idx) / SAMPLE_RATE
            env = math.exp(-dt * 2.4) * (1.0 - math.exp(-dt * 80.0))
            bell = (
                0.70 * math.sin(2.0 * math.pi * freq * dt)
                + 0.22 * math.sin(2.0 * math.pi * (freq * 2.002) * dt)
                + 0.08 * math.sin(2.0 * math.pi * (freq * 3.01) * dt)
            ) * env * 0.14
            left[i] += bell * l_gain
            right[i] += bell * r_gain

    # 全体の上下端に穏やかなフェードイン（1.0秒）／フェードアウト（1.8秒）
    fade_in = int(1.0 * SAMPLE_RATE)
    fade_out = int(1.8 * SAMPLE_RATE)
    for i in range(fade_in):
        g = i / fade_in
        left[i] *= g
        right[i] *= g
    for i in range(fade_out):
        idx = NUM_SAMPLES - 1 - i
        g = i / fade_out
        left[idx] *= g
        right[idx] *= g

    write_stereo_wav(filepath, left, right)
    print(f"[SAVED] Ambient BGM: {filepath}")
    return left, right


def write_stereo_wav(filepath, left, right):
    """float配列（-1.0..1.0）を16bitステレオWAVファイルへ書き出す"""
    with wave.open(filepath, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        frames = bytearray()
        for l_val, r_val in zip(left, right):
            # ソフトクリッピング防止
            l_clamped = max(-0.98, min(0.98, l_val))
            r_clamped = max(-0.98, min(0.98, r_val))
            frames += struct.pack("<hh", int(l_clamped * 32767), int(r_clamped * 32767))
        wf.writeframes(frames)


# ------------------------------------------------------------------------------
# 2. Windows標準 TTS（Microsoft Haruka Desktop）による日本語ナレーション生成
# ------------------------------------------------------------------------------

def synthesize_tts_line(text, out_wav, rate=-1):
    """PowerShell 経由で System.Speech を使い日本語ナレーションWAVを生成する"""
    ps_script = (
        "Add-Type -AssemblyName System.Speech; "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        "$s.SelectVoice('Microsoft Haruka Desktop'); "
        f"$s.Rate = {rate}; "
        "$s.Volume = 100; "
        f"$s.SetOutputToWaveFile('{out_wav}'); "
        f"$s.Speak('{text}'); "
        "$s.Dispose()"
    )
    subprocess.run(["powershell", "-NoProfile", "-Command", ps_script], check=True)


def resample_wav_to_44k(src_wav, dst_wav):
    """ffmpeg を使って TTS のWAVを 44.1kHz モノラル PCM に統一する"""
    subprocess.run(
        ["ffmpeg", "-y", "-i", src_wav, "-ar", str(SAMPLE_RATE), "-ac", "1", "-c:a", "pcm_s16le", dst_wav],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def read_mono_wav_float(filepath):
    """16bitモノラルWAVをfloat配列（-1.0..1.0）として読み込む"""
    with wave.open(filepath, "rb") as wf:
        raw = wf.readframes(wf.getnframes())
    samples = struct.unpack(f"<{len(raw) // 2}h", raw)
    return [s / 32768.0 for s in samples]


# ------------------------------------------------------------------------------
# 3. BGMとナレーションのタイムライン配置＋ダッキングミックス
# ------------------------------------------------------------------------------

def main():
    bgm_wav = os.path.join(OUTPUT_DIR, "ambient_bgm.wav")
    bgm_l, bgm_r = synthesize_ambient_bgm(bgm_wav)

    # 字幕タイミングと一致させた4つのナレーションフレーズ（20秒内に重なり・切れ目なく収める）
    narration_plan = [
        (0.5, "浮遊島と、光るクリスタルの聖域。"),
        (4.6, "静寂の空に浮かぶ島々と、古代の光の門。"),
        (9.5, "シアンとマゼンタの結晶が、夜空と湖面を照らします。"),
        (14.7, "ブレンダーとパイソンで自動生成した幻想の世界です。"),
    ]

    voice_track = [0.0] * NUM_SAMPLES
    voice_env = [0.0] * NUM_SAMPLES

    for idx, (start_s, phrase) in enumerate(narration_plan, start=1):
        raw_wav = os.path.join(TMP_DIR, f"narr_raw_{idx:02d}.wav")
        norm_wav = os.path.join(TMP_DIR, f"narr_44k_{idx:02d}.wav")
        synthesize_tts_line(phrase, raw_wav, rate=0)
        resample_wav_to_44k(raw_wav, norm_wav)
        samples = read_mono_wav_float(norm_wav)

        dur_s = len(samples) / SAMPLE_RATE
        print(f"[TTS] #{idx} @ {start_s:.1f}s ({dur_s:.2f}s): {phrase}")

        s_idx = int(start_s * SAMPLE_RATE)
        for j, val in enumerate(samples):
            pos = s_idx + j
            if 0 <= pos < NUM_SAMPLES:
                voice_track[pos] += val * 0.85
                voice_env[pos] = 1.0

    # ダッキング用エンベロープを滑らかにする（声がある区間はBGMを約60%へ下げる）
    smooth_duck = [1.0] * NUM_SAMPLES
    win = int(0.18 * SAMPLE_RATE)
    active_count = 0
    for i in range(NUM_SAMPLES):
        active_count += 1 if voice_env[i] > 0.0 else 0
        if i >= win:
            active_count -= 1 if voice_env[i - win] > 0.0 else 0
        ratio = active_count / min(i + 1, win)
        smooth_duck[i] = 1.0 - 0.38 * ratio

    final_l = [bgm_l[i] * smooth_duck[i] + voice_track[i] for i in range(NUM_SAMPLES)]
    final_r = [bgm_r[i] * smooth_duck[i] + voice_track[i] for i in range(NUM_SAMPLES)]

    # 音量ノーマライズ（ピークが -1.2dB 程度になるよう調整）
    peak = max(max(abs(v) for v in final_l), max(abs(v) for v in final_r), 1e-6)
    target_peak = 0.87
    gain = target_peak / peak
    final_l = [v * gain for v in final_l]
    final_r = [v * gain for v in final_r]

    final_mix = os.path.join(OUTPUT_DIR, "final_mix.wav")
    write_stereo_wav(final_mix, final_l, final_r)
    print(f"[DONE] Final mixed audio saved -> {final_mix}")


if __name__ == "__main__":
    main()
