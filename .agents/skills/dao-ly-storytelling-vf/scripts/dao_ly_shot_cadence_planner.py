#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
dao_ly_shot_cadence_planner.py — Công cụ V7 Tối Thượng lập EDL nhịp cỡ cảnh
Storytelling / Đạo Lý / Chữa Lành cho hệ thống dựng `vf` (Full Studio).

Tính năng cốt lõi:
1. Phân tích nhịp thở cảm xúc từ transcript JSON (Whisper / VoiceStudio / câu thoại).
2. Quy hoạch động phân bổ cỡ cảnh `T -> Tr -> C -> Tr -> T` bám điểm rơi cảm xúc:
   - Khóa cứng 0% jump-cut cùng cỡ cảnh liền kề (`T/T`, `Tr/Tr`, `C/C`).
   - Giữ tỷ lệ cảnh Toàn (`T`) mở không gian trong đúng vùng vàng `25% – 35%`.
   - Mở Toàn – Khép Toàn tạo nhịp thở chữa lành, giữ tốc độ clip `0.70x – 1.25x`.
3. Kiểm định 5 Vùng Đen Cấm `9:16` (`1080x1920`, chuẩn `safe_zone_9x16.py`) cho
   100% phụ đề & tiêu đề (tính tọa độ pixel, CapCut normalized, ASS safe margins).
4. Đo `non-speech RMS (dBFS)` trên khoảng nghỉ thoại (`>= 120ms`):
   - `RMS > -38.0 dBFS` => `has_existing_bgm = True`, `allow_new_bgm = False`.
   - `RMS <= -38.0 dBFS` => cho phép 01 lớp BGM chữa lành + sidechain ducking.
5. Xuất EDL JSON sẵn sàng render kèm lệnh GPU NVIDIA `h264_nvenc` và mẫu `vf` `project.json`.

Chạy kiểm thử:
  C:\\Users\\001\\AppData\\Local\\Programs\\Python\\Python311\\python.exe -X utf8 dao_ly_shot_cadence_planner.py --self-test
"""

from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from typing import Any
import wave


# =============================================================================
# 1. Hằng số chuẩn V7 Full Studio (Safe Zone 9:16, Audio RMS, VF & NVENC)
# =============================================================================

SCHEMA_VERSION = "dao-ly-edl-v7.0"
SIZES = ("T", "Tr", "C")
SIZE_LABELS_VI = {
    "T": "Toàn cảnh (Wide / Mở không gian thở)",
    "Tr": "Trung cảnh (Medium / Nhịp dẫn chuyện)",
    "C": "Cận cảnh (Close-up / Điểm rơi cảm xúc)",
}

# 5 Vùng Đen Cấm TikTok x Reels trên canvas 1080x1920 (khớp edit/canvas-tools/safe_zone_9x16.py)
W_9X16 = 1080
H_9X16 = 1920
SAFE_TOP_Y = 250          # Cấm Y = 0..248 px
SAFE_SPLIT_Y = 860        # Ranh giới nửa trên / nửa dưới
SAFE_BOTTOM_Y = 1545      # Cấm Y = 1548..1920 px
SAFE_LEFT_X = 54          # Cấm X = 0..52 px
SAFE_RIGHT_UPPER_X = 1024 # Cấm X = 1026..1080 px (khi Y < 860)
SAFE_RIGHT_LOWER_X = 884  # Cấm X = 886..1080 px (khi Y = 860..1548, cột nút tương tác)

# Ngưỡng đo nhạc nền có sẵn trong khoảng nghỉ thoại
BGM_THRESHOLD_DBFS = -38.0
MIN_PAUSE_MS = 120
SPEECH_PAD_MS = 64

# Nhịp thở giọng đọc & tốc độ clip Storytelling / Đạo lý
BREATH_GAP_FRAMES = 5          # 5 frames @ 30fps = 0.167s
CLIMAX_BREATH_FRAMES = 8       # 8 frames @ 30fps = 0.267s
MIN_CLIP_SPEED = 0.70
MAX_CLIP_SPEED = 1.25
FLOW_REF_TRIM_IN_SEC = 0.30    # Cắt 0.3s đầu bỏ khung ảnh tham chiếu trắng
FLOW_ALLOWED_SECONDS = (6, 8, 10)
TARGET_LUFS = -14.0
TRUE_PEAK_DBTP = -1.5

# Thông số GPU NVIDIA h264_nvenc chuẩn render nhanh chất lượng cao (khớp vf/render.py)
GPU_NVENC_ARGS = [
    "-c:v", "h264_nvenc",
    "-preset", "p5",
    "-rc", "vbr",
    "-cq", "18",
    "-b:v", "0",
    "-pix_fmt", "yuv420p",
    "-movflags", "+faststart",
]
CPU_FALLBACK_ARGS = [
    "-c:v", "libx264",
    "-crf", "18",
    "-preset", "medium",
    "-pix_fmt", "yuv420p",
    "-movflags", "+faststart",
]

# Từ khóa phân loại điểm rơi cảm xúc Storytelling / Đạo lý / Chữa lành tiếng Việt
ENUM_PREFIX_RE = re.compile(
    r"^\s*(Một|Hai|Ba|Bốn|Năm|Sáu|Bảy|Tám|Chín|Mười|Thứ\s+\w+|Điều\s+thứ\s+\w+)\s*[:.\-–]",
    re.IGNORECASE,
)

EMOTION_PEAK_KEYWORDS = (
    "trái tim", "nước mắt", "lặng im", "im lặng", "tổn thương", "cô đơn",
    "đau lòng", "đau", "thương", "chạm", "run", "ánh mắt", "đôi mắt",
    "bàn tay", "đôi tay", "nhớ", "quên", "mất mạng", "nguy hiểm",
    "chữa lành", "tha thứ", "nhận ra", "thực ra", "sự thật", "quan trọng nhất",
    "một phút", "một giây", "giọt", "hơi thở", "khóc", "mệt mỏi", "kiệt sức",
    "trống rỗng", "nhói", "lặng", "buông", "giữ chặt", "tách trà", "ánh đèn",
)

BREATH_WIDE_KEYWORDS = (
    "bầu trời", "cuộc đời", "thế giới", "ngôi nhà", "trong nhà", "con đường",
    "trên đường", "thời gian", "buổi sáng", "hoàng hôn", "chiều", "bình yên",
    "hôm nay", "chọn một việc", "bước ra", "nhìn lại", "không gian", "căn phòng",
    "căn bếp", "thành phố", "mùa", "gió", "ánh nắng", "mỗi ngày", "cuộc sống",
    "có ba", "có bốn", "có năm", "có hai", "bắt đầu", "khép lại",
)

HOOK_KEYWORDS = (
    "có bao giờ", "đừng đợi", "tại sao", "có ba", "có năm", "có hai",
    "có bốn", "bạn có biết", "điều nhỏ", "việc nhỏ", "bí mật", "nhiều người",
)


# =============================================================================
# 2. Kiểm định 5 Vùng Đen Cấm 9:16 (TikTok x Reels Safe Zone)
# =============================================================================

def max_safe_right_x(y2: float) -> int:
    return SAFE_RIGHT_LOWER_X if y2 > SAFE_SPLIT_Y else SAFE_RIGHT_UPPER_X


def is_box_safe_9x16(x1: float, y1: float, x2: float, y2: float) -> tuple[bool, list[str]]:
    """Kiểm tra khung [x1, y1, x2, y2] trên canvas 1080x1920 theo đủ 5 Vùng Đen Cấm."""
    reasons: list[str] = []
    if x1 < SAFE_LEFT_X:
        reasons.append(f"Vi phạm lề trái đen: x1={x1:.1f} < {SAFE_LEFT_X}px")
    if y1 < SAFE_TOP_Y:
        reasons.append(f"Vi phạm vùng đen đỉnh: y1={y1:.1f} < {SAFE_TOP_Y}px")
    if y2 > SAFE_BOTTOM_Y:
        reasons.append(f"Vi phạm vùng đen đáy (Caption/Nhạc): y2={y2:.1f} > {SAFE_BOTTOM_Y}px")
    lim_rx = max_safe_right_x(y2)
    if x2 > lim_rx:
        zone_name = "cột nút tương tác Phải-Dưới" if y2 > SAFE_SPLIT_Y else "lề phải nửa trên"
        reasons.append(f"Vi phạm {zone_name}: x2={x2:.1f} > {lim_rx}px (tại y2={y2:.1f})")
    return (len(reasons) == 0, reasons)


def px_to_capcut_norm(cx: float, cy: float, w: int = W_9X16, h: int = H_9X16) -> tuple[float, float]:
    nx = (cx / (w / 2.0)) - 1.0
    ny = 1.0 - (cy / (h / 2.0))
    return round(nx, 4), round(ny, 4)


def capcut_norm_to_px(nx: float, ny: float, w: int = W_9X16, h: int = H_9X16) -> tuple[float, float]:
    cx = (nx + 1.0) * (w / 2.0)
    cy = (1.0 - ny) * (h / 2.0)
    return round(cx, 1), round(cy, 1)


# =============================================================================
# 3. Đo non-speech RMS (dBFS) chống đè chồng nhạc nền (> -38 dBFS)
# =============================================================================

def _read_wav_mono_float(wav_path: Path) -> tuple[list[float], int]:
    """Đọc tệp WAV PCM (8/16/24/32-bit) sang mảng mẫu mono chuẩn hóa [-1.0, 1.0]."""
    with wave.open(str(wav_path), "rb") as wf:
        channels = wf.getnchannels()
        sampwidth = wf.getsampwidth()
        sample_rate = wf.getframerate()
        nframes = wf.getnframes()
        raw = wf.readframes(nframes)

    if sample_rate <= 0 or channels <= 0 or nframes == 0:
        return [], max(sample_rate, 16000)

    total_samples = nframes * channels
    if sampwidth == 2:
        ints = struct.unpack(f"<{total_samples}h", raw)
        scale = 32768.0
    elif sampwidth == 1:
        ints = [b - 128 for b in raw]
        scale = 128.0
    elif sampwidth == 4:
        ints = struct.unpack(f"<{total_samples}i", raw)
        scale = 2147483648.0
    elif sampwidth == 3:
        ints = []
        for idx in range(0, len(raw), 3):
            b0, b1, b2 = raw[idx], raw[idx + 1], raw[idx + 2]
            val = b0 | (b1 << 8) | (b2 << 16)
            if val & 0x800000:
                val -= 0x1000000
            ints.append(val)
        scale = 8388608.0
    else:
        raise ValueError(f"Không hỗ trợ WAV sample width = {sampwidth} bytes.")

    if channels == 1:
        samples = [v / scale for v in ints]
    else:
        samples = []
        inv_c = 1.0 / (channels * scale)
        for i in range(0, total_samples, channels):
            s = 0.0
            for c in range(channels):
                s += ints[i + c]
            samples.append(s * inv_c)
    return samples, sample_rate


def _decode_media_to_wav(media_path: Path, tmp_wav: Path) -> Path:
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        raise RuntimeError(
            "Không tìm thấy ffmpeg trên PATH để giải mã tệp không phải WAV."
        )
    subprocess.run(
        [
            ffmpeg_bin, "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(media_path), "-vn", "-ac", "1", "-ar", "16000",
            "-c:a", "pcm_s16le", str(tmp_wav),
        ],
        check=True,
    )
    return tmp_wav


def _compute_pause_intervals(
    total_samples: int,
    sample_rate: int,
    samples: list[float],
    speech_intervals_sec: list[tuple[float, float]] | None = None,
) -> list[tuple[int, int]]:
    """Tìm các khoảng nghỉ vắng lời thoại dài >= MIN_PAUSE_MS (120 ms)."""
    min_pause_samples = int(math.ceil(sample_rate * MIN_PAUSE_MS / 1000.0))
    pad_samples = int(math.ceil(sample_rate * SPEECH_PAD_MS / 1000.0))

    if speech_intervals_sec:
        merged: list[tuple[int, int]] = []
        for s_sec, e_sec in sorted(speech_intervals_sec):
            a = max(0, int(round(s_sec * sample_rate)) - pad_samples)
            b = min(total_samples, int(round(e_sec * sample_rate)) + pad_samples)
            if b <= a:
                continue
            if merged and a <= merged[-1][1]:
                merged[-1] = (merged[-1][0], max(merged[-1][1], b))
            else:
                merged.append((a, b))

        pauses: list[tuple[int, int]] = []
        cursor = 0
        for a, b in merged:
            if a - cursor >= min_pause_samples:
                pauses.append((cursor, a))
            cursor = max(cursor, b)
        if total_samples - cursor >= min_pause_samples:
            pauses.append((cursor, total_samples))
        return pauses

    # Tự tách khoảng nghỉ theo năng lượng khung 30ms khi không có speech_intervals
    frame_len = max(1, int(sample_rate * 0.03))
    frame_rms_db: list[float] = []
    for pos in range(0, total_samples, frame_len):
        chunk = samples[pos : pos + frame_len]
        if not chunk:
            break
        sq = sum(x * x for x in chunk) / len(chunk)
        db = 20.0 * math.log10(math.sqrt(sq)) if sq > 1e-18 else -120.0
        frame_rms_db.append(db)

    if not frame_rms_db:
        return []

    sorted_db = sorted(frame_rms_db)
    p90 = sorted_db[int(0.90 * (len(sorted_db) - 1))]
    # Ngưỡng tách lời nói: thấp hơn đỉnh giọng 10 dB và tối đa -22 dBFS
    speech_thresh = min(p90 - 10.0, -22.0)

    is_speech = [db > speech_thresh for db in frame_rms_db]
    # Nới biên lời nói 2 khung (60ms)
    padded_speech = list(is_speech)
    pad_frames = max(1, int(math.ceil(SPEECH_PAD_MS / 30.0)))
    for i, flag in enumerate(is_speech):
        if flag:
            for j in range(max(0, i - pad_frames), min(len(padded_speech), i + pad_frames + 1)):
                padded_speech[j] = True

    pauses = []
    start_idx: int | None = None
    for i, sp in enumerate(padded_speech):
        if not sp and start_idx is None:
            start_idx = i
        elif sp and start_idx is not None:
            s_samp = start_idx * frame_len
            e_samp = min(total_samples, i * frame_len)
            if e_samp - s_samp >= min_pause_samples:
                pauses.append((s_samp, e_samp))
            start_idx = None
    if start_idx is not None:
        s_samp = start_idx * frame_len
        if total_samples - s_samp >= min_pause_samples:
            pauses.append((s_samp, total_samples))
    return pauses


def probe_non_speech_rms(
    audio_path: str | Path,
    speech_intervals_sec: list[tuple[float, float]] | None = None,
    threshold_dbfs: float = BGM_THRESHOLD_DBFS,
) -> dict[str, Any]:
    """
    Đo mức RMS (dBFS) trong các khoảng nghỉ thoại (>= 120ms) để quyết định có được chèn
    BGM mới hay không theo luật Full Studio (`RMS > -38.0 dBFS` => cấm chèn chồng BGM).
    """
    src = Path(audio_path)
    if not src.is_file():
        raise FileNotFoundError(f"Không tìm thấy tệp âm thanh để đo RMS: {src}")

    if src.suffix.lower() == ".wav":
        samples, sr = _read_wav_mono_float(src)
    else:
        with tempfile.TemporaryDirectory(prefix="dao_ly_rms_") as td:
            tmp_wav = _decode_media_to_wav(src, Path(td) / "probe.wav")
            samples, sr = _read_wav_mono_float(tmp_wav)

    if not samples:
        return {
            "audio_path": str(src),
            "threshold_dbfs": threshold_dbfs,
            "pause_count": 0,
            "pause_total_sec": 0.0,
            "non_speech_rms_dbfs": None,
            "has_existing_bgm": False,
            "allow_new_bgm": True,
            "decision": "ALLOW_SINGLE_HEALING_BGM",
            "mix_guidance": "Track trống/im lặng số; có thể thêm 1 lớp BGM chữa lành + sidechain ducking.",
        }

    pauses = _compute_pause_intervals(len(samples), sr, samples, speech_intervals_sec)
    if not pauses:
        return {
            "audio_path": str(src),
            "threshold_dbfs": threshold_dbfs,
            "pause_count": 0,
            "pause_total_sec": 0.0,
            "non_speech_rms_dbfs": None,
            "has_existing_bgm": False,
            "allow_new_bgm": False,
            "decision": "MANUAL_LISTEN_REQUIRED_NO_PAUSE",
            "mix_guidance": "Không tìm thấy khoảng nghỉ thoại >= 120ms; cần nghe kiểm tra nền trước khi thêm BGM.",
        }

    sum_sq = 0.0
    total_n = 0
    for a, b in pauses:
        chunk = samples[a:b]
        sum_sq += sum(x * x for x in chunk)
        total_n += len(chunk)

    pause_total_sec = round(total_n / float(sr), 3)
    if total_n == 0 or sum_sq <= 1e-18:
        rms_dbfs: float | None = None
        has_bgm = False
    else:
        rms = math.sqrt(sum_sq / total_n)
        rms_dbfs = round(20.0 * math.log10(rms), 2)
        has_bgm = rms_dbfs > threshold_dbfs

    allow_new = not has_bgm
    return {
        "audio_path": str(src),
        "threshold_dbfs": threshold_dbfs,
        "pause_count": len(pauses),
        "pause_total_sec": pause_total_sec,
        "non_speech_rms_dbfs": rms_dbfs,
        "has_existing_bgm": has_bgm,
        "allow_new_bgm": allow_new,
        "decision": "DO_NOT_ADD_BGM_OVERLAP" if has_bgm else "ALLOW_SINGLE_HEALING_BGM",
        "recommended_bgm_gain_db": None if has_bgm else -15.0,
        "sidechain_ducking": None if has_bgm else {
            "threshold": 0.03,
            "ratio": 10,
            "attack_ms": 20,
            "release_ms": 500,
        },
        "sfx_policy": "tactile_micro_sfx_only_at_-20dB" if has_bgm else "gentle_micro_sfx_-16dB_to_-20dB",
        "mix_guidance": (
            f"Phát hiện nhạc nền/tiếng nền sẵn (non-speech RMS = {rms_dbfs} dBFS > {threshold_dbfs} dBFS). "
            "TUYỆT ĐỐI KHÔNG chèn chồng BGM mới; chỉ giữ audio gốc + Tactile Micro-SFX nhẹ -20 dB."
            if has_bgm
            else f"Nền khoảng nghỉ sạch (non-speech RMS = {rms_dbfs} dBFS <= {threshold_dbfs} dBFS). "
            "Được phép thêm 01 lớp BGM chữa lành (-15 dB) kèm sidechain ducking chuẩn -14.0 LUFS."
        ),
    }


# =============================================================================
# 4. Đọc Transcript & Phân đoạn theo nhịp thở cảm xúc
# =============================================================================

def load_transcript_segments(transcript_path: str | Path) -> tuple[str, list[dict[str, Any]]]:
    """
    Hỗ trợ linh hoạt nhiều định dạng transcript JSON:
    - Whisper / VoiceStudio: {"segments": [{"start", "end", "text"}, ...]}
    - Danh sách câu: {"title": "...", "sentences": [...]} hoặc {"items": [...]}
    - Mảng thuần: [{"start", "end", "text"}, ...]
    - Mảng từ Whisper: {"words": [{"word", "start", "end"}, ...]}
    """
    raw = json.loads(Path(transcript_path).read_text(encoding="utf-8"))
    title = Path(transcript_path).stem

    if isinstance(raw, list):
        items = raw
    elif isinstance(raw, dict):
        title = str(raw.get("title") or raw.get("name") or title)
        if "segments" in raw and isinstance(raw["segments"], list):
            items = raw["segments"]
        elif "sentences" in raw and isinstance(raw["sentences"], list):
            items = raw["sentences"]
        elif "items" in raw and isinstance(raw["items"], list):
            items = raw["items"]
        elif "words" in raw and isinstance(raw["words"], list):
            items = _group_words_to_sentences(raw["words"])
        else:
            raise ValueError("JSON transcript phải có trường 'segments', 'sentences', 'items', 'words' hoặc là mảng.")
    else:
        raise ValueError("Định dạng transcript JSON không hợp lệ.")

    cleaned: list[dict[str, Any]] = []
    cursor = 0.0
    for idx, it in enumerate(items):
        text = re.sub(r"\s+", " ", str(it.get("text", "")).strip())
        if not text:
            continue
        start = float(it.get("start", cursor))
        if "end" in it and it["end"] is not None:
            end = float(it["end"])
        elif "dur" in it or "duration" in it:
            end = start + float(it.get("dur", it.get("duration", 3.5)))
        else:
            # Ước lượng tốc độ đọc tiếng Việt trầm ấm (~2.7 từ/giây)
            est_dur = max(2.2, len(text.split()) / 2.7)
            end = start + est_dur
        if end <= start:
            end = start + 1.0
        cleaned.append({
            "orig_idx": idx,
            "start": round(start, 3),
            "end": round(end, 3),
            "text": text,
            "emotion_hint": str(it.get("emotion", "")).strip().lower() or None,
        })
        cursor = end + (BREATH_GAP_FRAMES / 30.0)

    if not cleaned:
        raise ValueError("Transcript không có câu thoại hợp lệ.")
    return title, cleaned


def _group_words_to_sentences(words: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Gom danh sách word-level Whisper thành từng câu dựa vào dấu câu hoặc khoảng lặng >= 0.45s."""
    out: list[dict[str, Any]] = []
    buf: list[str] = []
    st: float | None = None
    en = 0.0
    for w in words:
        tok = str(w.get("word", w.get("text", ""))).strip()
        if not tok:
            continue
        ws = float(w.get("start", en))
        we = float(w.get("end", ws + 0.25))
        if st is not None and (ws - en >= 0.45) and len(buf) >= 5:
            out.append({"start": st, "end": en, "text": " ".join(buf)})
            buf = []
            st = None
        if st is None:
            st = ws
        buf.append(tok)
        en = we
        if tok.endswith((".", "?", "!", "…")) and len(buf) >= 4:
            out.append({"start": st, "end": en, "text": " ".join(buf)})
            buf = []
            st = None
    if buf and st is not None:
        out.append({"start": st, "end": en, "text": " ".join(buf)})
    return out


def classify_emotion_beat(text: str, index: int, total: int, hint: str | None = None) -> tuple[str, str]:
    """
    Phân loại vai trò cảm xúc của từng đoạn thoại -> (emotion_tag, preferred_size).
    """
    if hint in ("hook_open", "breath_wide", "wide", "outro"):
        return ("breath_wide" if hint != "hook_open" else "hook_open", "T")
    if hint in ("emotion_peak", "climax", "closeup", "intimate", "pain"):
        return ("emotion_peak", "C")
    if hint in ("context_bridge", "medium", "action", "explain"):
        return ("context_bridge", "Tr")
    if hint in ("enumeration_anchor", "enum"):
        return ("enumeration_anchor", "T")

    low = text.lower()
    if index == 0:
        return ("hook_open", "T")
    if index == total - 1:
        return ("breath_wide", "T")
    if ENUM_PREFIX_RE.search(text):
        return ("enumeration_anchor", "T" if index % 4 == 0 else "Tr")

    peak_hits = sum(1 for kw in EMOTION_PEAK_KEYWORDS if kw in low)
    wide_hits = sum(1 for kw in BREATH_WIDE_KEYWORDS if kw in low)
    hook_hits = sum(1 for kw in HOOK_KEYWORDS if kw in low)

    if peak_hits > wide_hits and peak_hits >= 1:
        return ("emotion_peak", "C")
    if wide_hits > peak_hits and wide_hits >= 1:
        return ("breath_wide", "T")
    if index == total - 2:
        # Câu áp chót trước lời kết thường là điểm lắng cảm xúc sâu nhất
        return ("emotion_peak", "C")
    if hook_hits >= 1 and index <= 1:
        return ("hook_open", "T")
    return ("context_bridge", "Tr")


def normalize_segments_to_shots(
    segments: list[dict[str, Any]],
    min_shot_sec: float = 2.4,
    max_shot_sec: float = 7.2,
) -> list[dict[str, Any]]:
    """
    Chuẩn hóa danh sách câu thành các đơn vị cảnh (shots) có nhịp thở Storytelling tự nhiên:
    - Tách câu quá dài (> max_shot_sec) theo dấu câu/mệnh đề để không bị đơ hình.
    - Gom câu quá ngắn (< min_shot_sec) vào câu kế nếu không đổi mục liệt kê.
    """
    expanded: list[dict[str, Any]] = []
    for seg in segments:
        dur = seg["end"] - seg["start"]
        text = seg["text"]
        if dur > max_shot_sec:
            clauses = [c.strip() for c in re.split(r"(?<=[.?!;:,])\s+", text) if c.strip()]
            if len(clauses) >= 2:
                # Chia thành 2 phần cân đối theo độ dài ký tự
                total_len = sum(len(c) for c in clauses)
                half = total_len / 2.0
                acc = 0
                split_idx = 1
                best_diff = 1e9
                for idx in range(1, len(clauses)):
                    acc += len(clauses[idx - 1])
                    diff = abs(acc - half)
                    if diff < best_diff:
                        best_diff = diff
                        split_idx = idx
                left_txt = " ".join(clauses[:split_idx])
                right_txt = " ".join(clauses[split_idx:])
                ratio = len(left_txt) / max(1, len(left_txt) + len(right_txt))
                mid_t = round(seg["start"] + dur * ratio, 3)
                expanded.append({
                    "start": seg["start"],
                    "end": mid_t,
                    "text": left_txt,
                    "emotion_hint": seg.get("emotion_hint"),
                    "raw_segments": [dict(seg, end=mid_t, text=left_txt)],
                })
                expanded.append({
                    "start": mid_t,
                    "end": seg["end"],
                    "text": right_txt,
                    "emotion_hint": seg.get("emotion_hint"),
                    "raw_segments": [dict(seg, start=mid_t, text=right_txt)],
                })
                continue
        expanded.append({
            "start": seg["start"],
            "end": seg["end"],
            "text": text,
            "emotion_hint": seg.get("emotion_hint"),
            "raw_segments": [seg],
        })

    # Gom câu cực ngắn (< min_shot_sec) nếu không phải đầu tập, cuối tập hay mục đánh số
    merged: list[dict[str, Any]] = []
    for i, cur in enumerate(expanded):
        cur_dur = cur["end"] - cur["start"]
        is_enum = bool(ENUM_PREFIX_RE.search(cur["text"]))
        is_last = i == len(expanded) - 1
        if (
            merged
            and cur_dur < min_shot_sec
            and not is_enum
            and not is_last
            and (cur["end"] - merged[-1]["start"]) <= max_shot_sec
            and len(expanded) - len(merged) >= 4
        ):
            merged[-1]["end"] = cur["end"]
            merged[-1]["text"] = merged[-1]["text"] + " " + cur["text"]
            merged[-1]["raw_segments"].extend(cur["raw_segments"])
        else:
            merged.append(cur)

    # Làm khít mốc chuyển cảnh (đổi cảnh đúng đầu câu kế tiếp, giữ liền mạch timeline)
    for i in range(len(merged) - 1):
        next_start = merged[i + 1]["start"]
        if next_start > merged[i]["end"]:
            merged[i]["timeline_end"] = next_start
        else:
            merged[i]["timeline_end"] = merged[i]["end"]
    merged[-1]["timeline_end"] = merged[-1]["end"]

    return merged


# =============================================================================
# 5. Bộ Quy Hoạch Động Phân Bổ Cỡ Cảnh T -> Tr -> C -> Tr -> T (0% Jump-Cut)
# =============================================================================

def allocate_shot_sizes_dp(
    shots: list[dict[str, Any]],
    wide_min: float = 0.25,
    wide_max: float = 0.35,
) -> tuple[list[str], dict[str, Any]]:
    """
    Quy hoạch động toàn cục tìm chuỗi cỡ cảnh `T / Tr / C` tối ưu nhất:
    - Khóa CỨNG: `size[i] != size[i-1]` (0% jump-cut cùng cỡ cảnh liền kề).
    - Khóa CỨNG tỷ lệ cảnh Toàn (`T`) trong `[wide_min, wide_max]` (25%–35%) cho mọi N khả thi.
    - Ưu tiên sóng cảm xúc chuẩn `T -> Tr -> C -> Tr -> T` và khớp điểm rơi cảm xúc (`C` ở cao trào).
    """
    n = len(shots)
    if n == 0:
        return [], {"feasible_wide_range": True, "target_wide_counts": [0]}
    if n == 1:
        return ["T"], {"feasible_wide_range": False, "target_wide_counts": [1]}

    # Xác định các số lượng cảnh Toàn (T) khả thi nằm trong [wide_min * n, wide_max * n]
    lo_k = int(math.ceil(wide_min * n - 1e-9))
    hi_k = int(math.floor(wide_max * n + 1e-9))
    max_non_adj_t = (n + 1) // 2

    if lo_k <= hi_k and lo_k <= max_non_adj_t:
        valid_ks = list(range(max(1, lo_k), min(hi_k, max_non_adj_t) + 1))
        feasible = True
    else:
        # Trường hợp hiếm (vd n=2 hoặc n=5 không tồn tại số nguyên trong [0.25n, 0.35n]): chọn k gần 0.30n nhất
        ideal_k = max(1, min(max_non_adj_t, int(round(0.30 * n))))
        valid_ks = [ideal_k]
        feasible = False

    # Chấm điểm độ hợp của mỗi cỡ cảnh tại từng vị trí i
    wave_cycle = ("T", "Tr", "C", "Tr")
    unary: list[dict[str, float]] = []
    for i, sh in enumerate(shots):
        emo = sh["emotion_tag"]
        sc = {"T": 0.0, "Tr": 0.0, "C": 0.0}

        # Prior theo chu kỳ sóng T -> Tr -> C -> Tr -> T (trừ cảnh chốt cuối ưu tiên mở thở T)
        if i < n - 1:
            wave_s = wave_cycle[i % 4]
            sc[wave_s] += 2.2

        # Điểm thưởng mở Toàn – khép Toàn (Bookend breathing shots)
        if i == 0:
            sc["T"] += 8.0
            sc["Tr"] += 1.0
        elif i == n - 1:
            sc["T"] += 10.5 if max(valid_ks) >= 2 else 1.0
            sc["Tr"] += 1.2
        elif i == n - 2:
            # Trước khi mở ra T kết bài, Tr (từ C->Tr->T) hoặc C (nhả hơi trực tiếp C->T) đều đẹp
            sc["Tr"] += 2.2
            sc["C"] += 1.6

        # Điểm bám cảm xúc câu thoại
        if emo == "hook_open":
            sc["T"] += 3.5
            sc["Tr"] += 1.0
        elif emo == "emotion_peak":
            sc["C"] += 4.6
            sc["Tr"] += 0.6
        elif emo == "breath_wide":
            sc["T"] += 3.6
            sc["Tr"] += 1.0
        elif emo == "enumeration_anchor":
            sc["T"] += 2.2
            sc["Tr"] += 2.0
        else:  # context_bridge
            sc["Tr"] += 3.0
            sc["C"] += 0.8

        unary.append(sc)

    # Điểm chuyển tiếp 2 cảnh & 3 cảnh để giữ đường sóng mượt T -> Tr -> C -> Tr -> T
    pair_score = {
        ("T", "Tr"): 3.2,
        ("Tr", "C"): 3.2,
        ("C", "Tr"): 3.2,
        ("Tr", "T"): 3.2,
        ("T", "C"): 0.8,   # Cắt tương phản mạnh (hợp lệ nhưng tiết chế)
        ("C", "T"): 1.0,   # Nhả hơi rộng sau cao trào (hợp lệ)
    }
    triple_score = {
        ("T", "Tr", "C"): 4.2,  # Chuẩn dẫn sâu cảm xúc
        ("C", "Tr", "T"): 4.2,  # Chuẩn lùi mở khoảng thở
        ("Tr", "C", "Tr"): 3.4, # Ôm trọn điểm rơi cảm xúc
        ("Tr", "T", "Tr"): 3.4, # Ôm trọn khoảng thở rộng
        ("T", "Tr", "T"): -1.8, # Hạn chế ping-pong T-Tr-T khi chưa chạm C
        ("C", "Tr", "C"): -1.2, # Hạn chế lặp C quá dày
    }

    # DP state: (prev2, prev1, t_count) -> (best_score, backpointer)
    dp: list[dict[tuple[str | None, str, int], tuple[float, tuple[str | None, str | None, int] | None]]] = []

    # Bước i = 0
    layer0: dict[tuple[str | None, str, int], tuple[float, tuple[str | None, str | None, int] | None]] = {}
    for s in SIZES:
        tc = 1 if s == "T" else 0
        if tc <= max(valid_ks):
            layer0[(None, s, tc)] = (unary[0][s], None)
    dp.append(layer0)

    # Bước i = 1 .. n-1
    max_k = max(valid_ks)
    for i in range(1, n):
        cur_layer: dict[tuple[str | None, str, int], tuple[float, tuple[str | None, str | None, int] | None]] = {}
        prev_layer = dp[i - 1]
        for (p2, p1, tc), (score, _) in prev_layer.items():
            for s in SIZES:
                if s == p1:
                    continue  # KHÓA CỨNG 0% JUMP-CUT CÙNG CỠ CẢNH LIỀN KỀ
                new_tc = tc + (1 if s == "T" else 0)
                if new_tc > max_k:
                    continue
                # Kiểm tra cắt nhánh: liệu còn đủ vị trí để đạt min(valid_ks)?
                remaining = n - 1 - i
                max_more_t = (remaining + (0 if s == "T" else 1)) // 2
                if new_tc + max_more_t < min(valid_ks):
                    continue

                trans = pair_score[(p1, s)]
                tri = triple_score.get((p2, p1, s), 0.0) if p2 is not None else 0.0
                cand = score + unary[i][s] + trans + tri
                state = (p1, s, new_tc)
                if state not in cur_layer or cand > cur_layer[state][0]:
                    cur_layer[state] = (cand, (p2, p1, tc))
        dp.append(cur_layer)

    # Truy vết trạng thái tối ưu đạt t_count in valid_ks
    best_state = None
    best_val = -1e18
    for (p2, p1, tc), (score, _) in dp[n - 1].items():
        if tc in valid_ks and score > best_val:
            best_val = score
            best_state = (p2, p1, tc)

    if best_state is None:
        raise RuntimeError("Không tìm thấy lời giải cỡ cảnh hợp lệ (kiểm tra tham số wide_min/wide_max).")

    seq: list[str] = [""] * n
    cur_st = best_state
    for i in range(n - 1, -1, -1):
        p2, p1, tc = cur_st
        seq[i] = p1
        prev_ptr = dp[i][cur_st][1]
        if prev_ptr is not None:
            cur_st = (prev_ptr[0], prev_ptr[1], prev_ptr[2])  # type: ignore[assignment]

    return seq, {
        "feasible_wide_range": feasible,
        "target_wide_counts": valid_ks,
        "dp_score": round(best_val, 2),
    }


def audit_shot_cadence(
    shots: list[dict[str, Any]],
    wide_min: float = 0.25,
    wide_max: float = 0.35,
) -> dict[str, Any]:
    """Kiểm định độc lập chuỗi cỡ cảnh: phát hiện jump-cut cùng cỡ và kiểm tỷ lệ cảnh Toàn T."""
    jump_cuts: list[dict[str, Any]] = []
    counts = {"T": 0, "Tr": 0, "C": 0}
    dur_by_size = {"T": 0.0, "Tr": 0.0, "C": 0.0}
    total_dur = 0.0
    seq: list[str] = []

    for i, sh in enumerate(shots):
        sz = sh["size"]
        dur = float(sh["duration"])
        seq.append(sz)
        if sz in counts:
            counts[sz] += 1
            dur_by_size[sz] += dur
        total_dur += dur
        if i > 0 and sz in SIZES and shots[i - 1]["size"] == sz:
            jump_cuts.append({
                "prev_shot_id": shots[i - 1]["shot_id"],
                "curr_shot_id": sh["shot_id"],
                "index": i,
                "size": sz,
                "at_sec": sh["start"],
                "reason": f"Lỗi jump-cut: hai cảnh cùng cỡ '{sz}' đặt liền kề nhau.",
            })

    n = len(shots)
    wide_ratio = (counts["T"] / n) if n else 0.0
    wide_dur_ratio = (dur_by_size["T"] / total_dur) if total_dur > 0 else 0.0
    lo_k = int(math.ceil(wide_min * n - 1e-9))
    hi_k = int(math.floor(wide_max * n + 1e-9))
    exact_feasible = (n > 0) and (lo_k <= hi_k)
    wide_ok = (wide_min - 1e-9 <= wide_ratio <= wide_max + 1e-9) if exact_feasible else True

    wave_smooth_pairs = 0
    for i in range(1, len(seq)):
        if (seq[i - 1], seq[i]) in {("T", "Tr"), ("Tr", "C"), ("C", "Tr"), ("Tr", "T")}:
            wave_smooth_pairs += 1
    wave_smooth_pct = round(100.0 * wave_smooth_pairs / max(1, len(seq) - 1), 1)

    return {
        "passed": (len(jump_cuts) == 0) and wide_ok,
        "jump_cut_violations": jump_cuts,
        "shot_count": n,
        "sequence": seq,
        "size_counts": counts,
        "wide_count": counts["T"],
        "wide_ratio": round(wide_ratio, 4),
        "wide_ratio_pct": round(wide_ratio * 100.0, 1),
        "wide_duration_ratio_pct": round(wide_dur_ratio * 100.0, 1),
        "target_wide_range_pct": [round(wide_min * 100.0, 1), round(wide_max * 100.0, 1)],
        "wide_ratio_in_range": wide_ok,
        "wave_smooth_transition_pct": wave_smooth_pct,
    }


# =============================================================================
# 6. Chuẩn hóa phụ đề tiếng Việt & Khóa 5 Vùng Đen Cấm 9:16
# =============================================================================

def format_dao_ly_subtitle_text(text: str) -> str:
    """Đổi mục 'Một:' -> 'Một –' và chuẩn hóa gọn theo phong cách phụ đề Đạo lý."""
    t = re.sub(
        r"^(\s*(?:Một|Hai|Ba|Bốn|Năm|Sáu|Bảy|Tám|Chín|Mười))\s*:\s*",
        r"\1 – ",
        text.strip(),
        flags=re.IGNORECASE,
    )
    t = re.sub(r"\bC\s+O\b", "CO", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def wrap_subtitle_lines(text: str, max_chars: int = 32) -> list[str]:
    """
    Ngắt dòng phụ đề tiếng Việt có nghĩa (<= max_chars/dòng, tối đa 2 dòng/cue,
    không cắt giữa con số và đơn vị, tránh dòng cụt 1 chữ).
    """
    words = text.split()
    if not words:
        return []
    if len(text) <= max_chars:
        return [text]

    # Tìm điểm chia 2 dòng cân bằng nhất ưu tiên sau dấu phẩy / gạch ngang
    best_split = None
    best_cost = 1e9
    for idx in range(1, len(words)):
        l1 = " ".join(words[:idx])
        l2 = " ".join(words[idx:])
        if len(l1) > max_chars or len(l2) > max_chars:
            continue
        cost = abs(len(l1) - len(l2)) * 1.0
        # Tránh dòng cụt 1 chữ
        if len(words[:idx]) == 1 or len(words[idx:]) == 1:
            cost += 18.0
        # Ưu tiên ngắt sau dấu phẩy/chấm/gạch ngang
        if words[idx - 1].endswith((",", ".", ";", "–", "-")):
            cost -= 8.0
        # Tránh cắt giữa số và đơn vị (vd "60 / %" hoặc "5 / ngày")
        if re.fullmatch(r"\d+[.,]?\d*", words[idx - 1]):
            cost += 20.0
        if cost < best_cost:
            best_cost = cost
            best_split = (l1, l2)

    if best_split is not None:
        return [best_split[0], best_split[1]]

    # Greedy fallback nếu câu quá dài (sẽ được tách cue trước khi gọi wrap)
    lines: list[str] = []
    cur = ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > max_chars:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        lines.append(cur)
    return lines[:2]


def split_text_to_subtitle_chunks(text: str, max_chunk_chars: int = 60) -> list[str]:
    """Tách đoạn thoại dài thành các cue phụ đề gọn (<= 2 dòng × ~30 ký tự)."""
    formatted = format_dao_ly_subtitle_text(text)
    if len(formatted) <= max_chunk_chars:
        return [formatted]

    parts = [p.strip() for p in re.split(r"(?<=[.?!;:,])\s+", formatted) if p.strip()]
    chunks: list[str] = []
    cur = ""
    for p in parts:
        if cur and len(cur) + 1 + len(p) > max_chunk_chars:
            chunks.append(cur)
            cur = p
        else:
            cur = (cur + " " + p).strip()
    if cur:
        chunks.append(cur)

    # Nếu vẫn còn phần > max_chunk_chars không có dấu câu, chia đôi theo từ
    final_chunks: list[str] = []
    for ch in chunks:
        if len(ch) <= max_chunk_chars:
            final_chunks.append(ch)
        else:
            ws = ch.split()
            half = max(1, len(ws) // 2)
            final_chunks.append(" ".join(ws[:half]))
            final_chunks.append(" ".join(ws[half:]))
    return [c for c in final_chunks if c]


def build_safe_subtitles(
    shots: list[dict[str, Any]],
    aspect: str = "9:16",
    font_size_px: int = 42,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """
    Sinh danh sách phụ đề căn thời gian theo thoại và khóa 100% trong 5 Vùng Đen Cấm 9:16:
    - Với 9:16 (1080x1920): neo tâm ngang cố định tại X = 469px (CapCut X = -0.1315)
      để hộp phụ đề rộng tối đa 830px nằm gọn trong [54..884px], đáy hộp y2 = 1525px <= 1545px.
    - ASS safe margins: MarginL = 56, MarginR = 198, MarginV = 395.
    """
    canvas_w, canvas_h = (W_9X16, H_9X16) if aspect == "9:16" else (1920, 1080)
    raw_cues: list[dict[str, Any]] = []

    for sh in shots:
        for seg in sh["raw_segments"]:
            s_t = float(seg["start"])
            e_t = float(seg["end"])
            dur = max(0.2, e_t - s_t)
            chunks = split_text_to_subtitle_chunks(seg["text"], max_chunk_chars=58 if aspect == "9:16" else 74)
            tot_chars = max(1, sum(len(c) for c in chunks))
            t = s_t
            for ch in chunks:
                d = dur * len(ch) / tot_chars
                raw_cues.append({
                    "shot_id": sh["shot_id"],
                    "start": round(t, 3),
                    "end": round(t + d, 3),
                    "text": ch,
                })
                t += d

    # Gộp dòng chớp quá ngắn (< 0.40s) vào dòng trước để tránh nhấp nháy
    merged_cues: list[dict[str, Any]] = []
    for cue in raw_cues:
        if merged_cues and (cue["end"] - cue["start"]) < 0.40 and len(merged_cues[-1]["text"]) + len(cue["text"]) <= 62:
            merged_cues[-1]["end"] = cue["end"]
            merged_cues[-1]["text"] = merged_cues[-1]["text"] + " " + cue["text"]
        else:
            merged_cues.append(cue)

    # Tính tọa độ bounding box & kiểm định 5 vùng đen cấm
    subtitles: list[dict[str, Any]] = []
    violations: list[dict[str, Any]] = []

    safe_band_cx = 469.0 if aspect == "9:16" else 960.0
    safe_band_max_w = (SAFE_RIGHT_LOWER_X - SAFE_LEFT_X) if aspect == "9:16" else 1480
    anchor_bottom_y = 1525.0 if aspect == "9:16" else 980.0
    char_w_est = font_size_px * 0.54
    pad_x = 24.0
    pad_y = 14.0
    line_h = font_size_px * 1.32

    for idx, cue in enumerate(merged_cues, start=1):
        lines = wrap_subtitle_lines(cue["text"], max_chars=31 if aspect == "9:16" else 44)
        longest = max((len(ln) for ln in lines), default=1)
        box_w = min(float(safe_band_max_w), round(longest * char_w_est + 2 * pad_x, 1))
        box_h = round(len(lines) * line_h + 2 * pad_y, 1)

        y2 = anchor_bottom_y
        y1 = round(y2 - box_h, 1)
        x1 = round(safe_band_cx - box_w / 2.0, 1)
        x2 = round(safe_band_cx + box_w / 2.0, 1)
        cy = round((y1 + y2) / 2.0, 1)

        if aspect == "9:16":
            safe_ok, reasons = is_box_safe_9x16(x1, y1, x2, y2)
        else:
            safe_ok, reasons = True, []

        if not safe_ok:
            violations.append({
                "cue_index": idx,
                "start": cue["start"],
                "bbox_px": [x1, y1, x2, y2],
                "reasons": reasons,
            })

        nx, ny = px_to_capcut_norm(safe_band_cx, cy, canvas_w, canvas_h)
        subtitles.append({
            "cue_id": f"SUB_{idx:03d}",
            "shot_id": cue["shot_id"],
            "start": cue["start"],
            "end": cue["end"],
            "duration": round(cue["end"] - cue["start"], 3),
            "text": "\n".join(lines),
            "lines": lines,
            "font_size_px": font_size_px,
            "bbox_px": [x1, y1, x2, y2],
            "center_px": [round(safe_band_cx, 1), cy],
            "capcut_norm": {"x": nx, "y": ny},
            "safe_zone_ok": safe_ok,
        })

    ass_margins = (
        {"PlayResX": W_9X16, "PlayResY": H_9X16, "Alignment": 2, "MarginL": 56, "MarginR": 198, "MarginV": 395}
        if aspect == "9:16"
        else {"PlayResX": 1920, "PlayResY": 1080, "Alignment": 2, "MarginL": 220, "MarginR": 220, "MarginV": 90}
    )

    safe_zone_audit = {
        "aspect": aspect,
        "canvas": {"w": canvas_w, "h": canvas_h},
        "passed": len(violations) == 0,
        "cue_count": len(subtitles),
        "violations": violations,
        "forbidden_zones_9x16": {
            "top_black_px": [0, 248],
            "bottom_black_px": [1548, 1920],
            "left_black_px": [0, 52],
            "right_upper_black_px": {"y": [0, 860], "x": [1026, 1080]},
            "right_lower_buttons_black_px": {"y": [860, 1548], "x": [886, 1080]},
        },
        "subtitle_safe_band_9x16": {
            "x_range_px": [SAFE_LEFT_X, SAFE_RIGHT_LOWER_X],
            "y_range_px": [1360, SAFE_BOTTOM_Y],
            "anchor_center_x_px": 469.0,
            "anchor_bottom_y_px": 1525.0,
            "capcut_center_x_norm": -0.1315,
        },
        "ass_safe_margins": ass_margins,
    }
    return subtitles, safe_zone_audit


# =============================================================================
# 7. Tổng hợp EDL JSON & Mẫu vf project.json sẵn sàng Render GPU h264_nvenc
# =============================================================================

def choose_flow_seconds_and_speed(shot_dur: float) -> tuple[int, float, bool]:
    """
    Chọn thời lượng clip Google Flow (`6s / 8s / 10s`) và tốc độ phát an toàn (`0.70x .. 1.25x`)
    có tính sẵn `FLOW_REF_TRIM_IN_SEC = 0.30s` cắt khung trắng tham chiếu đầu clip.
    Trả về: (flow_seconds, recommended_speed, needs_split_two_halves).
    """
    for sec in FLOW_ALLOWED_SECONDS:
        usable = sec - FLOW_REF_TRIM_IN_SEC
        if usable >= shot_dur:
            return sec, 1.0, False
    # Nếu shot_dur > 9.7s, xem có làm chậm mượt trong [0.75..1.0] không
    usable_10 = 10.0 - FLOW_REF_TRIM_IN_SEC
    speed = usable_10 / max(shot_dur, 0.1)
    if speed >= 0.75:
        return 10, round(speed, 3), False
    return 10, 0.85, True


def camera_direction_for_shot(size: str, emotion_tag: str) -> str:
    if size == "T":
        if emotion_tag == "hook_open":
            return "Toàn cảnh mở bối cảnh đời thường, không gian thoáng trên/dưới cho chữ, camera gần như tĩnh (push-in < 3%)."
        return "Toàn cảnh mở không gian thở chữa lành, ánh sáng tự nhiên dịu, bố cục thoáng tạo dư âm bình an."
    if size == "Tr":
        return "Trung cảnh nhân vật gắn với bối cảnh/hành động chậm rãi, đóng vai trò cầu nối mượt giữa Toàn và Cận."
    return "Cận cảnh chi tiết giàu cảm xúc (đôi tay, ánh mắt, tách trà, ánh sáng), giữ tĩnh để câu thoại thấm sâu."


def plan_edl(
    segments: list[dict[str, Any]],
    title: str = "dao-ly-storytelling",
    aspect: str = "9:16",
    fps: int = 30,
    wide_min: float = 0.25,
    wide_max: float = 0.35,
    min_shot_sec: float = 2.4,
    max_shot_sec: float = 7.2,
    audio_probe_path: str | Path | None = None,
) -> dict[str, Any]:
    """Lập trọn bộ EDL JSON chuẩn V7 từ danh sách câu thoại."""
    raw_shots = normalize_segments_to_shots(
        segments, min_shot_sec=min_shot_sec, max_shot_sec=max_shot_sec
    )
    n = len(raw_shots)
    for idx, sh in enumerate(raw_shots):
        emo_tag, pref_sz = classify_emotion_beat(sh["text"], idx, n, sh.get("emotion_hint"))
        sh["emotion_tag"] = emo_tag
        sh["preferred_size"] = pref_sz

    sizes, dp_meta = allocate_shot_sizes_dp(raw_shots, wide_min=wide_min, wide_max=wide_max)

    breath_sec = round(BREATH_GAP_FRAMES / float(fps), 3)
    climax_breath_sec = round(CLIMAX_BREATH_FRAMES / float(fps), 3)

    shots_out: list[dict[str, Any]] = []
    vf_clips: list[dict[str, Any]] = []
    vf_sections: list[dict[str, Any]] = []

    for idx, (sh, sz) in enumerate(zip(raw_shots, sizes)):
        start = round(float(sh["start"]), 3)
        end = round(float(sh["timeline_end"]), 3)
        dur = round(max(0.5, end - start), 3)
        flow_s, rec_speed, needs_split = choose_flow_seconds_and_speed(dur)
        shot_id = f"S{idx + 1:02d}"
        src_rel = f"media/c{idx + 1:02d}.mp4"
        is_pre_outro = (idx == n - 2)
        gap_after = 0.0 if idx == n - 1 else (climax_breath_sec if is_pre_outro else breath_sec)

        # Clip AI giữ camera gần như tĩnh (zoom=None); live-action/tĩnh dùng micro-zoom tối đa [1.0, 1.05]
        vf_clip = {
            "src": src_rel,
            "in": FLOW_REF_TRIM_IN_SEC,
            "dur": round(min(flow_s - FLOW_REF_TRIM_IN_SEC, dur * rec_speed), 3),
            "speed": rec_speed,
            "size": sz,
            "label": f"{shot_id}_{sz}_{sh['emotion_tag']}",
        }
        vf_clips.append(vf_clip)

        shot_rec = {
            "shot_id": shot_id,
            "index": idx,
            "start": start,
            "end": end,
            "duration": dur,
            "size": sz,
            "size_vi": SIZE_LABELS_VI[sz],
            "emotion_tag": sh["emotion_tag"],
            "preferred_size": sh["preferred_size"],
            "text": sh["text"],
            "breath_gap_after_sec": gap_after,
            "recommended_flow_seconds": flow_s,
            "recommended_in_trim_sec": FLOW_REF_TRIM_IN_SEC,
            "recommended_speed": rec_speed,
            "needs_split_clip": needs_split,
            "live_action_micro_zoom": [1.0, 1.05],
            "ai_clip_extra_zoom": None,
            "camera_direction": camera_direction_for_shot(sz, sh["emotion_tag"]),
            "vf_clip": vf_clip,
            "raw_segments": sh["raw_segments"],
        }
        shots_out.append(shot_rec)

        vf_sections.append({
            "id": shot_id.lower(),
            "title": f"{shot_id} ({sz} - {sh['emotion_tag']})",
            "start": start,
            "end": end,
            "script": sh["text"],
            "onscreen": [],
        })

    cadence_audit = audit_shot_cadence(shots_out, wide_min=wide_min, wide_max=wide_max)
    cadence_audit["dp_meta"] = dp_meta

    subtitles, safe_zone_audit = build_safe_subtitles(shots_out, aspect=aspect)

    # Xóa raw_segments nội bộ trước khi xuất JSON gọn sạch
    for sh in shots_out:
        sh.pop("raw_segments", None)

    speech_intervals = [(float(s["start"]), float(s["end"])) for s in segments]
    if audio_probe_path is not None:
        audio_policy = probe_non_speech_rms(audio_probe_path, speech_intervals_sec=speech_intervals)
    else:
        audio_policy = {
            "threshold_dbfs": BGM_THRESHOLD_DBFS,
            "probed": False,
            "decision": "RUN_NON_SPEECH_RMS_PROBE_BEFORE_MIX",
            "rule": (
                "Đo non-speech RMS trên khoảng nghỉ thoại >= 120ms trước khi thêm BGM: "
                "nếu RMS > -38.0 dBFS => TUYỆT ĐỐI KHÔNG chèn chồng BGM mới; "
                "nếu RMS <= -38.0 dBFS => cho phép 01 lớp BGM chữa lành (-15 dB) + sidechain ducking."
            ),
            "target_lufs": TARGET_LUFS,
            "true_peak_dbtp": TRUE_PEAK_DBTP,
        }

    canvas_w, canvas_h = (W_9X16, H_9X16) if aspect == "9:16" else (1920, 1080)
    total_duration = round(shots_out[-1]["end"] if shots_out else 0.0, 3)

    vf_project_template = {
        "name": title,
        "fps": fps,
        "canvas": {"w": canvas_w, "h": canvas_h},
        "clips": vf_clips,
        "sections": vf_sections,
        "voice": {"profile": "70afd348", "pron": []},
        "voiceover": [
            {
                "section": "all",
                "file": "voice/voice_all.wav",
                "start": 0.0,
                "dur": total_duration,
                "speedup": 1.0,
            }
        ],
        "subs": {
            "mode": "sentence",
            "safe_zone_9x16": aspect == "9:16",
            "ass_margins": safe_zone_audit["ass_safe_margins"],
        },
        "rules": {
            "shake_max": 0.5,
            "alternate_sizes": True,
            "shake_exempt": ["media/"],
        },
    }

    gpu_encode_profile = {
        "encoder": "h264_nvenc",
        "ffmpeg_video_args": GPU_NVENC_ARGS,
        "cpu_fallback_args": CPU_FALLBACK_ARGS,
        "fps": fps,
        "vf_render_note": (
            "KHÔNG truyền cờ --vertical cho `vf render` khi nguồn và canvas đã là 9:16 (1080x1920); "
            "chỉ dùng --vertical khi cắt nguồn ngang 16:9 sang 9:16."
        ),
        "example_ffmpeg_cmd": (
            f"ffmpeg -y -i video_concat.mp4 -i voice/voice_all.wav "
            f"-vf subtitles=subs.ass:fontsdir=fonts "
            f"{' '.join(GPU_NVENC_ARGS)} -r {fps} -c:a aac -b:a 192k "
            f"\"{title}_final.mp4\""
        ),
    }

    return {
        "schema_version": SCHEMA_VERSION,
        "project": {
            "title": title,
            "aspect": aspect,
            "canvas": {"w": canvas_w, "h": canvas_h},
            "fps": fps,
            "total_duration_sec": total_duration,
            "breath_gap_sec": breath_sec,
            "climax_breath_gap_sec": climax_breath_sec,
            "target_lufs": TARGET_LUFS,
            "true_peak_dbtp": TRUE_PEAK_DBTP,
        },
        "cadence_audit": cadence_audit,
        "safe_zone_audit": safe_zone_audit,
        "audio_policy": audio_policy,
        "gpu_encode_profile": gpu_encode_profile,
        "shots": shots_out,
        "subtitles": subtitles,
        "vf_project_template": vf_project_template,
    }


# =============================================================================
# 8. Tự kiểm định toàn diện (--self-test)
# =============================================================================

def _write_test_wav(path: Path, floor_dbfs: float, sr: int = 16000) -> None:
    """
    Tạo tệp WAV 3.6 giây có 2 đoạn giọng (-14 dBFS tại [0.6..1.4s] và [2.2..3.0s])
    xen kẽ 3 khoảng nghỉ thoại có mức nền chính xác `floor_dbfs`.
    """
    total_sec = 3.6
    nframes = int(total_sec * sr)
    floor_amp = (10.0 ** (floor_dbfs / 20.0)) * math.sqrt(2.0)
    speech_amp = (10.0 ** (-14.0 / 20.0)) * math.sqrt(2.0)
    pcm = bytearray()
    for i in range(nframes):
        t = i / float(sr)
        in_speech = (0.60 <= t <= 1.40) or (2.20 <= t <= 3.00)
        amp = speech_amp if in_speech else floor_amp
        val = amp * math.sin(2.0 * math.pi * (440.0 if in_speech else 220.0) * t)
        s16 = max(-32767, min(32767, int(round(val * 32767.0))))
        pcm.extend(struct.pack("<h", s16))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(bytes(pcm))


def run_self_test() -> int:
    sample_transcript = {
        "title": "261128 DaoLy ba dieu nho giu binh yen",
        "segments": [
            {"start": 0.00, "end": 4.20, "text": "Có ba việc nhỏ trong nhà giúp bạn giữ lại bình yên giữa những ngày mệt mỏi."},
            {"start": 4.37, "end": 8.60, "text": "Một: buổi sáng thức dậy, đừng chạm ngay vào màn hình điện thoại."},
            {"start": 8.77, "end": 13.10, "text": "Khi đôi mắt vừa mở đã đón quá nhiều tin ồn ào, trái tim rất dễ nặng nề cả ngày."},
            {"start": 13.27, "end": 17.50, "text": "Hãy pha một tách trà ấm và nhìn ra ngoài cửa sổ chừng năm phút."},
            {"start": 17.67, "end": 22.10, "text": "Hai: bớt tranh thắng thua trong những câu chuyện vụn vặt trên đường đời."},
            {"start": 22.27, "end": 26.80, "text": "Phần lớn tổn thương không đến từ việc lớn, mà đến từ một lời nói vội lúc giận."},
            {"start": 26.97, "end": 31.40, "text": "Chỉ cần dừng lại một hơi thở, bạn sẽ thấy mọi chuyện nhẹ đi hơn sáu mươi phần trăm."},
            {"start": 31.57, "end": 36.20, "text": "Ba: buổi tối hãy dọn gọn căn phòng và đặt đôi tay lên ngực để lắng nghe chính mình."},
            {"start": 36.37, "end": 41.00, "text": "Không ai chữa lành được nỗi cô đơn nếu ta cứ chạy trốn khỏi sự im lặng."},
            {"start": 41.17, "end": 45.80, "text": "Thời gian trôi rất nhanh, và điều quan trọng nhất vẫn là sự tử tế với bản thân."},
            {"start": 45.97, "end": 50.40, "text": "Khi bên trong đủ bình tĩnh, ánh mắt bạn nhìn thế giới cũng dịu dàng hơn."},
            {"start": 50.67, "end": 55.20, "text": "Chọn một việc nhỏ trong hôm nay, và bắt đầu thật chậm rãi nhé."},
        ],
    }

    with tempfile.TemporaryDirectory(prefix="dao_ly_selftest_") as td:
        td_path = Path(td)
        tr_path = td_path / "transcript.json"
        edl_path = td_path / "edl_v7.json"
        vf_path = td_path / "project.json"
        clean_wav = td_path / "voice_clean.wav"
        bgm_wav = td_path / "voice_with_bgm.wav"

        tr_path.write_text(json.dumps(sample_transcript, ensure_ascii=False, indent=2), encoding="utf-8")
        _write_test_wav(clean_wav, floor_dbfs=-54.0)
        _write_test_wav(bgm_wav, floor_dbfs=-30.0)

        # 1. Kiểm thử bộ lập EDL đầy đủ
        title, segs = load_transcript_segments(tr_path)
        edl = plan_edl(segs, title=title, aspect="9:16", fps=30, audio_probe_path=clean_wav)

        cad = edl["cadence_audit"]
        sz_audit = edl["safe_zone_audit"]
        assert cad["passed"], f"Cadence audit fail: {cad}"
        assert cad["jump_cut_violations"] == [], f"Phát hiện jump-cut: {cad['jump_cut_violations']}"
        assert 0.25 <= cad["wide_ratio"] <= 0.35, f"Tỷ lệ cảnh Toàn ngoài 25-35%: {cad['wide_ratio_pct']}%"
        assert cad["sequence"][0] == "T", f"Cảnh mở đầu phải là T, nhận {cad['sequence'][0]}"
        assert cad["sequence"][-1] == "T", f"Cảnh kết phải là T, nhận {cad['sequence'][-1]}"

        # 2. Kiểm thử âm bản (negative test): bộ kiểm định phải bắt được lỗi jump-cut
        broken_shots = [
            {"shot_id": "S01", "start": 0.0, "duration": 3.5, "size": "T"},
            {"shot_id": "S02", "start": 3.5, "duration": 3.5, "size": "T"},
            {"shot_id": "S03", "start": 7.0, "duration": 3.5, "size": "C"},
        ]
        broken_audit = audit_shot_cadence(broken_shots)
        assert len(broken_audit["jump_cut_violations"]) == 1, "Bộ audit không bắt được lỗi jump-cut T->T!"

        # 3. Kiểm thử 5 Vùng Đen Cấm 9:16 (dương bản & âm bản)
        assert sz_audit["passed"] and sz_audit["violations"] == [], f"Lỗi Safe Zone: {sz_audit}"
        assert len(edl["subtitles"]) >= 12
        for sub in edl["subtitles"]:
            assert sub["safe_zone_ok"], f"Subtitle vi phạm vùng đen: {sub}"
            x1, y1, x2, y2 = sub["bbox_px"]
            assert x1 >= SAFE_LEFT_X and y1 >= SAFE_TOP_Y and y2 <= SAFE_BOTTOM_Y and x2 <= SAFE_RIGHT_LOWER_X

        # Negative test: vị trí cũ y=-0.86 (Y=1785px) và cột nút phải (x2=960 @ y2=1400) PHẢI bị từ chối
        legacy_ok, _ = is_box_safe_9x16(180, 1740, 820, 1820)
        btn_col_ok, _ = is_box_safe_9x16(180, 1340, 960, 1440)
        assert not legacy_ok, "Safe zone không bắt được lỗi đáy vùng đen cũ y=-0.86!"
        assert not btn_col_ok, "Safe zone không bắt được lỗi cột nút tương tác Phải-Dưới!"

        # 4. Kiểm thử đo non-speech RMS > -38 dBFS
        speech_spans = [(0.60, 1.40), (2.20, 3.00)]
        clean_res = probe_non_speech_rms(clean_wav, speech_intervals_sec=speech_spans)
        bgm_res = probe_non_speech_rms(bgm_wav, speech_intervals_sec=speech_spans)
        assert clean_res["has_existing_bgm"] is False and clean_res["allow_new_bgm"] is True, f"Clean probe sai: {clean_res}"
        assert bgm_res["has_existing_bgm"] is True and bgm_res["allow_new_bgm"] is False, f"BGM probe sai: {bgm_res}"
        assert bgm_res["non_speech_rms_dbfs"] is not None and bgm_res["non_speech_rms_dbfs"] > BGM_THRESHOLD_DBFS

        # 5. Ghi file EDL & vf project.json và kiểm cấu hình GPU h264_nvenc
        edl_path.write_text(json.dumps(edl, ensure_ascii=False, indent=2), encoding="utf-8")
        vf_path.write_text(json.dumps(edl["vf_project_template"], ensure_ascii=False, indent=2), encoding="utf-8")
        reloaded = json.loads(edl_path.read_text(encoding="utf-8"))
        assert reloaded["gpu_encode_profile"]["encoder"] == "h264_nvenc"
        assert "h264_nvenc" in reloaded["gpu_encode_profile"]["ffmpeg_video_args"]
        assert reloaded["vf_project_template"]["rules"]["alternate_sizes"] is True

        print(
            json.dumps(
                {
                    "status": "PASSED",
                    "shot_count": cad["shot_count"],
                    "sequence": cad["sequence"],
                    "wide_ratio_pct": cad["wide_ratio_pct"],
                    "jump_cut_violations": len(cad["jump_cut_violations"]),
                    "safe_zone_cues_passed": len(reloaded["subtitles"]),
                    "clean_rms_dbfs": clean_res["non_speech_rms_dbfs"],
                    "existing_bgm_rms_dbfs": bgm_res["non_speech_rms_dbfs"],
                    "gpu_encoder": reloaded["gpu_encode_profile"]["encoder"],
                },
                ensure_ascii=False,
            )
        )
    print("SELF_TEST_OK")
    return 0


# =============================================================================
# 9. CLI Entrypoint
# =============================================================================

def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description=(
            "Lập EDL phân bổ nhịp cỡ cảnh T -> Tr -> C -> Tr -> T cho video "
            "Storytelling / Đạo Lý / Chữa Lành (0% jump-cut, 25-35% Toàn, "
            "khóa 5 Vùng Đen Cấm 9:16, đo non-speech RMS > -38 dBFS, GPU h264_nvenc)."
        )
    )
    p.add_argument("--transcript-json", type=str, help="Đường dẫn tệp transcript JSON (Whisper / VoiceStudio / danh sách câu).")
    p.add_argument("--out-edl", type=str, help="Đường dẫn tệp EDL JSON đầu ra sẵn sàng render.")
    p.add_argument("--vf-project-out", type=str, help="(Tùy chọn) Xuất thêm tệp project.json tương thích trực tiếp `python -m vf`.")
    p.add_argument("--audio-probe", type=str, help="(Tùy chọn) Đo non-speech RMS (dBFS) từ tệp âm thanh gốc trước khi mix BGM.")
    p.add_argument("--aspect", choices=("9:16", "16:9"), default="9:16", help="Tỷ lệ khung hình đầu ra (mặc định 9:16).")
    p.add_argument("--fps", type=int, default=30, help="Khung hình/giây (mặc định 30).")
    p.add_argument("--title", type=str, default=None, help="Tên dự án / tập.")
    p.add_argument("--wide-min", type=float, default=0.25, help="Tỷ lệ cảnh Toàn (T) tối thiểu (mặc định 0.25).")
    p.add_argument("--wide-max", type=float, default=0.35, help="Tỷ lệ cảnh Toàn (T) tối đa (mặc định 0.35).")
    p.add_argument("--min-shot-sec", type=float, default=2.4, help="Thời lượng cảnh tối thiểu (giây, mặc định 2.4).")
    p.add_argument("--max-shot-sec", type=float, default=7.2, help="Thời lượng cảnh tối đa (giây, mặc định 7.2).")
    p.add_argument("--self-test", action="store_true", help="Chạy bộ tự kiểm định toàn diện và in SELF_TEST_OK.")
    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    if args.self_test:
        return run_self_test()

    if not args.transcript_json:
        parser.error("Cần truyền --transcript-json <file.json> hoặc --self-test.")

    detected_title, segs = load_transcript_segments(args.transcript_json)
    edl = plan_edl(
        segs,
        title=args.title or detected_title,
        aspect=args.aspect,
        fps=args.fps,
        wide_min=args.wide_min,
        wide_max=args.wide_max,
        min_shot_sec=args.min_shot_sec,
        max_shot_sec=args.max_shot_sec,
        audio_probe_path=args.audio_probe,
    )

    if args.out_edl:
        out_path = Path(args.out_edl)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(edl, ensure_ascii=False, indent=2), encoding="utf-8")
    else:
        print(json.dumps(edl, ensure_ascii=False, indent=2))

    if args.vf_project_out:
        vf_out = Path(args.vf_project_out)
        vf_out.parent.mkdir(parents=True, exist_ok=True)
        vf_out.write_text(
            json.dumps(edl["vf_project_template"], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    cad = edl["cadence_audit"]
    sza = edl["safe_zone_audit"]
    if not cad["passed"] or not sza["passed"]:
        print("CANH_BAO: EDL co loi kiem dinh cadence hoac safe zone!", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
