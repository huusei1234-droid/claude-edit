#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Voice Studio OmniVoice Master V7 — Whisper De-Repeat (1-gram..5-gram) & 24fps Beat-Grid Quantizer.

Capabilities:
1. Detect 1-gram through 5-gram speech repetitions/stutters in Whisper word-timestamp JSON
   while protecting legitimate Vietnamese reduplicative words (aligned with video_qc_gate.py).
2. Compute surgical `keep_segments` placed inside breath-silence valleys with 25ms micro-fades
   (`fade_in_ms=25.0`, `fade_out_ms=25.0`) to prevent clicks/pops and word cutoffs, remap
   `cleaned_words` onto the post-cut timeline, and verify 0 remaining repetitions.
3. Quantize sentence start/end timestamps onto exact multiples of 1/24s (`--snap-24fps`),
   prioritizing the 0.25s (6-frame) HyperFrames Beat-Grid, and emit TVC shot-grid schedules
   (normal shot >= 3.0s, End-Card >= 5.25s, checkerboard track 5/6, recommended Flow duration).
4. Emit ready-to-use FFmpeg audio filter_complex targeting broadcast loudness -14.0 LUFS.

Usage:
    python -X utf8 vo_24fps_grid_and_de_repeat.py --self-test
    python -X utf8 vo_24fps_grid_and_de_repeat.py --words-json words.json --strip-repeats --out-json out.json
    python -X utf8 vo_24fps_grid_and_de_repeat.py --words-json words.json --snap-24fps --out-json out.json
    python -X utf8 vo_24fps_grid_and_de_repeat.py --words-json words.json --strip-repeats --snap-24fps --out-json out.json
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
import tempfile
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

# Ensure UTF-8 console output on Windows (cp1252-safe)
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
if hasattr(sys.stderr, "reconfigure"):
    try:
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# Core Vietnamese reduplicative words (từ láy / nhấn đôi tự nhiên)
# Kept strictly aligned with edit/canvas-tools/video_qc_gate.py
ALLOWED_VI_1GRAM = frozenset({
    "từ",
    "đều",
    "luôn",
    "rất",
    "lăm",
    "nhiều",
    "ngày",
    "đời",
    "người",
    "ai",
    "cười",
    "khóc",
    "vừa",
})

# Short conversational filler words allowed as a 1-token bridge inside >=2-gram repeats
VI_FILLER_BRIDGE = frozenset({
    "ờ",
    "à",
    "ừ",
    "ư",
    "ơ",
    "nha",
    "nhé",
    "nhá",
    "ạ",
    "ơi",
    "mà",
    "thì",
    "là",
})

DEFAULT_FPS = 24.0
DEFAULT_GRID_SEC = 0.25  # 6 frames @ 24fps
DEFAULT_FADE_MS = 25.0   # 25ms micro-fade at every cut boundary
DEFAULT_TARGET_LUFS = -14.0
DEFAULT_MAX_GAP_SEC = 1.85
DEFAULT_MAX_1GRAM_GAP_SEC = 1.50
DEFAULT_SENTENCE_GAP_SEC = 0.45
DEFAULT_VOICE_PAD_SEC = 0.035
SENTENCE_END_RE = re.compile(r"[.?!;…]+[\"'”’)\]]*$")


@dataclass(frozen=True)
class WordToken:
    index: int
    text: str
    norm: str
    start: float
    end: float


def normalize_vi_token(text: str) -> str:
    """Normalize a Vietnamese token to lowercase NFC alphanumeric characters."""
    nfc = unicodedata.normalize("NFC", str(text or "")).strip().lower()
    cleaned = re.sub(r"[^\w]", "", nfc, flags=re.UNICODE)
    return cleaned.replace("_", "")


def _parse_single_word(raw: Dict[str, Any], idx: int) -> Optional[WordToken]:
    text = raw.get("word")
    if text is None:
        text = raw.get("w")
    if text is None:
        text = raw.get("text")
    if text is None:
        return None
    text_str = str(text).strip()
    if not text_str:
        return None

    start_val = raw.get("start", raw.get("s"))
    end_val = raw.get("end", raw.get("e"))
    if start_val is None or end_val is None:
        return None

    start = max(0.0, float(start_val))
    end = max(start, float(end_val))
    return WordToken(
        index=idx,
        text=text_str,
        norm=normalize_vi_token(text_str),
        start=round(start, 4),
        end=round(end, 4),
    )


def load_whisper_payload(payload: Any) -> Tuple[List[WordToken], List[Dict[str, Any]], float]:
    """
    Parse multiple Whisper JSON layouts into normalized WordToken list,
    optional segment metadata, and total duration in seconds.
    """
    raw_words: List[Dict[str, Any]] = []
    segments: List[Dict[str, Any]] = []
    explicit_dur: Optional[float] = None

    if isinstance(payload, list):
        raw_words = [x for x in payload if isinstance(x, dict)]
    elif isinstance(payload, dict):
        for key in ("duration", "clean_duration", "total_duration_s", "format_dur", "audio_duration"):
            if key in payload and payload[key] is not None:
                try:
                    explicit_dur = float(payload[key])
                    break
                except (TypeError, ValueError):
                    pass

        if isinstance(payload.get("segments"), list):
            segments = [s for s in payload["segments"] if isinstance(s, dict)]

        if isinstance(payload.get("words"), list) and payload["words"]:
            raw_words = [x for x in payload["words"] if isinstance(x, dict)]
        elif segments:
            for seg in segments:
                seg_words = seg.get("words")
                if isinstance(seg_words, list):
                    raw_words.extend(x for x in seg_words if isinstance(x, dict))
    else:
        raise ValueError("Unsupported JSON root type; expected object or list of word timestamps.")

    parsed: List[WordToken] = []
    for raw in raw_words:
        tok = _parse_single_word(raw, len(parsed))
        if tok is not None:
            parsed.append(tok)

    # Sort monotonically by (start, end) and re-index
    parsed.sort(key=lambda w: (w.start, w.end))
    words = [
        WordToken(index=i, text=w.text, norm=w.norm, start=w.start, end=w.end)
        for i, w in enumerate(parsed)
    ]

    max_word_end = max((w.end for w in words), default=0.0)
    max_seg_end = max(
        (float(s.get("end", 0.0) or 0.0) for s in segments),
        default=0.0,
    )
    total_dur = max(explicit_dur or 0.0, max_word_end, max_seg_end)
    return words, segments, round(total_dur, 4)


def detect_ngram_repetitions(
    words: Sequence[WordToken],
    min_n: int = 1,
    max_n: int = 5,
    max_gap_sec: float = DEFAULT_MAX_GAP_SEC,
    max_1gram_gap_sec: float = DEFAULT_MAX_1GRAM_GAP_SEC,
    prefer_keep: str = "auto",
    allowed_1gram: Optional[Sequence[str]] = None,
) -> Tuple[List[Dict[str, Any]], List[int]]:
    """
    Detect 1-gram through 5-gram repetitions (longest first) and determine dropped word indices.

    Supports:
    - Exact adjacent n-gram repeats (n = 5..1)
    - Triple/multi consecutive repeats (drops every redundant repeat in one pass)
    - Short filler-bridged repeats (1 filler token for n=2; up to 2 filler/false tokens for n>=3)
    - Legitimate Vietnamese reduplication whitelist for 1-gram
    """
    whitelist = set(ALLOWED_VI_1GRAM if allowed_1gram is None else allowed_1gram)
    n_words = len(words)
    if n_words < 2:
        return [], []

    norms = [w.norm for w in words]
    consumed: set[int] = set()
    dropped: set[int] = set()
    detections: List[Dict[str, Any]] = []

    hi_n = max(1, min(5, max_n))
    lo_n = max(1, min(hi_n, min_n))

    for n in range(hi_n, lo_n - 1, -1):
        max_bridge = 0 if n == 1 else (1 if n == 2 else 2)
        gap_limit = max_1gram_gap_sec if n == 1 else max_gap_sec

        k = 0
        while k <= n_words - 2 * n:
            if any(idx in consumed for idx in range(k, k + n)):
                k += 1
                continue

            g1 = norms[k : k + n]
            if not all(g1):
                k += 1
                continue
            if n == 1 and g1[0] in whitelist:
                k += 1
                continue

            matched_j: Optional[int] = None
            matched_bridge = 0
            for bridge in range(0, max_bridge + 1):
                j = k + n + bridge
                if j + n > n_words:
                    break
                if any(idx in consumed for idx in range(k + n, j + n)):
                    continue
                if bridge > 0:
                    bridge_tokens = norms[k + n : j]
                    if n == 2 and not all(bt in VI_FILLER_BRIDGE for bt in bridge_tokens):
                        continue
                    if n >= 3 and not all(
                        (bt in VI_FILLER_BRIDGE or len(bt) <= 3) for bt in bridge_tokens
                    ):
                        continue
                g2 = norms[j : j + n]
                if g1 == g2:
                    gap = words[j].start - words[k + n - 1].end
                    effective_limit = min(gap_limit, 1.25) if (n == 2 and bridge > 0) else gap_limit
                    if gap <= effective_limit:
                        matched_j = j
                        matched_bridge = bridge
                        break

            if matched_j is None:
                k += 1
                continue

            # Collect chained repeats (e.g., 3x in a row)
            chain_starts = [k, matched_j]
            chain_end = matched_j + n
            while chain_end + n <= n_words:
                if any(idx in consumed for idx in range(chain_end, chain_end + n)):
                    break
                if norms[chain_end : chain_end + n] == g1:
                    next_gap = words[chain_end].start - words[chain_end - 1].end
                    if next_gap <= gap_limit:
                        chain_starts.append(chain_end)
                        chain_end += n
                        continue
                break

            first_end_idx = k + n - 1
            last_end_idx = chain_end - 1

            # Choose whether to drop first occurrence or subsequent duplicate(s)
            drop_first = False
            if prefer_keep == "second" and len(chain_starts) == 2:
                drop_first = True
            elif prefer_keep == "auto" and len(chain_starts) == 2 and n == 1:
                # If a 1-gram stutter happens mid-sentence with a noticeable pause after the
                # first token while the second flows smoothly into the following word, drop first.
                is_trailing = last_end_idx >= n_words - 1
                if not is_trailing:
                    gap_between = words[matched_j].start - words[first_end_idx].end
                    gap_after = words[last_end_idx + 1].start - words[last_end_idx].end
                    dur_first = words[first_end_idx].end - words[k].start
                    dur_second = words[last_end_idx].end - words[matched_j].start
                    if gap_between >= 0.14 and gap_after <= 0.08 and dur_first <= dur_second * 0.9:
                        drop_first = True

            if drop_first:
                drop_range = list(range(k, matched_j))
                keep_range = list(range(matched_j, matched_j + n))
                kept_copy = "second"
            else:
                drop_range = list(range(k + n, chain_end))
                keep_range = list(range(k, k + n))
                kept_copy = "first"

            phrase = " ".join(words[idx].text for idx in range(k, k + n))
            first_span = [round(words[k].start, 3), round(words[first_end_idx].end, 3)]
            repeat_span = [round(words[matched_j].start, 3), round(words[last_end_idx].end, 3)]
            drop_span = [round(words[drop_range[0]].start, 3), round(words[drop_range[-1]].end, 3)]
            gap_sec = round(words[matched_j].start - words[first_end_idx].end, 3)

            detections.append({
                "ngram_size": n,
                "type": f"{n}-gram_repeat",
                "phrase": phrase,
                "occurrences": len(chain_starts),
                "bridge_words": matched_bridge,
                "kept_copy": kept_copy,
                "first_span": first_span,
                "repeat_span": repeat_span,
                "drop_span": drop_span,
                "gap_sec": gap_sec,
                "kept_word_indices": keep_range,
                "dropped_word_indices": drop_range,
            })

            consumed.update(range(k, chain_end))
            dropped.update(drop_range)
            k = chain_end

    detections.sort(key=lambda d: (d["drop_span"][0], -d["ngram_size"]))
    return detections, sorted(dropped)


def _merge_intervals(intervals: Sequence[Tuple[float, float]], eps: float = 0.02) -> List[Tuple[float, float]]:
    if not intervals:
        return []
    ordered = sorted((max(0.0, a), max(0.0, b)) for a, b in intervals if b > a)
    if not ordered:
        return []
    merged: List[Tuple[float, float]] = [ordered[0]]
    for a, b in ordered[1:]:
        prev_a, prev_b = merged[-1]
        if a <= prev_b + eps:
            merged[-1] = (prev_a, max(prev_b, b))
        else:
            merged.append((a, b))
    return merged


def build_keep_segments(
    words: Sequence[WordToken],
    dropped_indices: Sequence[int],
    total_duration: float,
    fade_ms: float = DEFAULT_FADE_MS,
    pad_sec: float = DEFAULT_VOICE_PAD_SEC,
) -> Tuple[List[Dict[str, Any]], List[WordToken], List[Tuple[float, float]]]:
    """
    Convert dropped word indices into surgical keep_segments with micro-fade metadata
    and remap surviving words onto the cleaned output timeline.
    """
    fade_s = round(max(0.0, fade_ms) / 1000.0, 4)
    n_words = len(words)

    if total_duration <= 0.0:
        return [], [], []

    if not dropped_indices:
        seg = {
            "index": 1,
            "src_start_s": 0.0,
            "src_end_s": round(total_duration, 3),
            "duration_s": round(total_duration, 3),
            "out_start_s": 0.0,
            "out_end_s": round(total_duration, 3),
            "fade_in_ms": round(fade_ms, 2),
            "fade_out_ms": round(fade_ms, 2),
            "fade_in_s": fade_s,
            "fade_out_s": fade_s,
            "reason": "clean_full_span",
        }
        return [seg], list(words), []

    dropped_set = set(dropped_indices)

    # Group contiguous dropped word indices into blocks
    blocks: List[Tuple[int, int]] = []
    i = 0
    while i < n_words:
        if i in dropped_set:
            start_i = i
            while i + 1 < n_words and (i + 1) in dropped_set:
                i += 1
            blocks.append((start_i, i))
        i += 1

    raw_cut_intervals: List[Tuple[float, float]] = []
    for d_start, d_end in blocks:
        # Left cut boundary inside silence valley after previous kept word
        if d_start == 0:
            cut_start = 0.0
        else:
            prev_end = words[d_start - 1].end
            drop_start = words[d_start].start
            gap_l = max(0.0, drop_start - prev_end)
            left_pad = min(pad_sec, gap_l * 0.5)
            cut_start = min(drop_start, prev_end + left_pad)

        # Right cut boundary inside silence valley before next kept word
        if d_end == n_words - 1:
            cut_end = total_duration
        else:
            drop_end = words[d_end].end
            next_start = words[d_end + 1].start
            gap_r = max(0.0, next_start - drop_end)
            right_pad = min(pad_sec, gap_r * 0.5)
            cut_end = max(drop_end, next_start - right_pad)

        if cut_end > cut_start:
            raw_cut_intervals.append((round(cut_start, 4), round(cut_end, 4)))

    cut_intervals = _merge_intervals(raw_cut_intervals, eps=0.015)

    # Build complementary keep intervals inside [0.0, total_duration]
    keep_raw: List[Tuple[float, float]] = []
    cursor = 0.0
    for c_start, c_end in cut_intervals:
        if c_start - cursor >= 0.04:
            keep_raw.append((cursor, c_start))
        cursor = max(cursor, c_end)
    if total_duration - cursor >= 0.04:
        keep_raw.append((cursor, total_duration))

    keep_segments: List[Dict[str, Any]] = []
    out_cursor = 0.0
    for idx, (s0, s1) in enumerate(keep_raw, start=1):
        dur = round(max(0.0, s1 - s0), 4)
        eff_fade_ms = min(fade_ms, round(dur * 1000.0 * 0.45, 2))
        eff_fade_s = round(eff_fade_ms / 1000.0, 4)
        out_start = round(out_cursor, 4)
        out_end = round(out_cursor + dur, 4)
        keep_segments.append({
            "index": idx,
            "src_start_s": round(s0, 3),
            "src_end_s": round(s1, 3),
            "duration_s": round(dur, 3),
            "out_start_s": round(out_start, 3),
            "out_end_s": round(out_end, 3),
            "fade_in_ms": round(eff_fade_ms, 2),
            "fade_out_ms": round(eff_fade_ms, 2),
            "fade_in_s": eff_fade_s,
            "fade_out_s": eff_fade_s,
            "reason": "initial_segment" if idx == 1 else "post_repeat_cut",
        })
        out_cursor = out_end

    # Remap surviving words onto the cleaned output timeline
    cleaned_words: List[WordToken] = []
    for w in words:
        if w.index in dropped_set:
            continue
        mid = 0.5 * (w.start + w.end)
        mapped_seg = None
        for seg in keep_segments:
            if seg["src_start_s"] - 0.05 <= mid <= seg["src_end_s"] + 0.05:
                mapped_seg = seg
                break
        if mapped_seg is None:
            continue
        new_start = max(
            mapped_seg["out_start_s"],
            mapped_seg["out_start_s"] + (w.start - mapped_seg["src_start_s"]),
        )
        new_end = min(
            mapped_seg["out_end_s"],
            mapped_seg["out_start_s"] + (w.end - mapped_seg["src_start_s"]),
        )
        new_end = max(new_start, new_end)
        cleaned_words.append(
            WordToken(
                index=len(cleaned_words),
                text=w.text,
                norm=w.norm,
                start=round(new_start, 4),
                end=round(new_end, 4),
            )
        )

    return keep_segments, cleaned_words, cut_intervals


def group_words_into_sentences(
    words: Sequence[WordToken],
    segments: Optional[Sequence[Dict[str, Any]]] = None,
    sentence_gap_sec: float = DEFAULT_SENTENCE_GAP_SEC,
    use_segments_hint: bool = True,
) -> List[Dict[str, Any]]:
    """
    Group word tokens into sentence records using punctuation, pause gaps,
    or explicit Whisper segment boundaries when available and unmodified.
    """
    if not words:
        return []

    # Build boundary end-times from Whisper segments if provided and consistent
    seg_breaks: List[float] = []
    if use_segments_hint and segments and len(segments) >= 2:
        for seg in segments[:-1]:
            if seg.get("end") is not None:
                seg_breaks.append(float(seg["end"]))

    sentences: List[Dict[str, Any]] = []
    cur: List[WordToken] = []

    for i, w in enumerate(words):
        cur.append(w)
        is_last = i == len(words) - 1
        if is_last:
            break

        nxt = words[i + 1]
        gap = nxt.start - w.end
        punct_break = bool(SENTENCE_END_RE.search(w.text))
        pause_break = gap >= sentence_gap_sec
        seg_break = any(abs(w.end - sb) <= 0.12 and gap >= 0.08 for sb in seg_breaks)

        if punct_break or pause_break or seg_break:
            sentences.append({
                "id": f"vo_{len(sentences) + 1:02d}",
                "text": " ".join(tok.text for tok in cur),
                "raw_start_s": round(cur[0].start, 4),
                "raw_end_s": round(cur[-1].end, 4),
                "raw_duration_s": round(max(0.0, cur[-1].end - cur[0].start), 4),
                "word_count": len(cur),
            })
            cur = []

    if cur:
        sentences.append({
            "id": f"vo_{len(sentences) + 1:02d}",
            "text": " ".join(tok.text for tok in cur),
            "raw_start_s": round(cur[0].start, 4),
            "raw_end_s": round(cur[-1].end, 4),
            "raw_duration_s": round(max(0.0, cur[-1].end - cur[0].start), 4),
            "word_count": len(cur),
        })

    return sentences


def snap_sentences_to_24fps_grid(
    sentences: Sequence[Dict[str, Any]],
    fps: float = DEFAULT_FPS,
    grid_sec: float = DEFAULT_GRID_SEC,
    normal_pad_s: float = 0.62,
    endcard_pad_s: float = 1.15,
    min_shot_s: float = 3.0,
    min_endcard_s: float = 5.25,
) -> Dict[str, Any]:
    """
    Quantize each sentence's start/end onto exact multiples of 1/fps (default 1/24s),
    prioritizing the 0.25s (6-frame) Beat-Grid, and also generate a contiguous
    HyperFrames 24fps TVC shot schedule.
    """
    fps_int = int(round(fps))
    if fps_int <= 0:
        raise ValueError("fps must be positive")
    grid_frames = max(1, int(round(grid_sec * fps_int)))
    actual_grid_sec = grid_frames / float(fps_int)

    snapped: List[Dict[str, Any]] = []
    prev_end_frame = 0
    shot_cursor_frames = 0
    total_count = len(sentences)

    for idx, sent in enumerate(sentences):
        raw_s = float(sent["raw_start_s"])
        raw_e = max(raw_s, float(sent["raw_end_s"]))
        raw_dur = max(0.0, raw_e - raw_s)
        is_last = idx == total_count - 1
        next_raw_s = float(sentences[idx + 1]["raw_start_s"]) if not is_last else None

        # 1) Start frame: prefer 0.25s (6-frame) grid without cutting into first syllable
        floor_s_frame = max(prev_end_frame, int(math.floor(raw_s * fps_int + 1e-9)))
        grid_s_down = (floor_s_frame // grid_frames) * grid_frames
        grid_s_up = grid_s_down + grid_frames

        if grid_s_down >= prev_end_frame and (raw_s - grid_s_down / fps_int) <= actual_grid_sec:
            s_frame = grid_s_down
        elif grid_s_up >= prev_end_frame and (grid_s_up / fps_int - raw_s) <= 0.03:
            s_frame = grid_s_up
        else:
            s_frame = floor_s_frame

        # 2) End frame: never clip final syllable (add 25ms safety margin), prefer 0.25s grid
        min_e_frame = max(s_frame + 1, int(math.ceil((raw_e + 0.025) * fps_int - 1e-9)))
        grid_e_up = int(math.ceil(min_e_frame / grid_frames)) * grid_frames

        if next_raw_s is not None:
            next_limit_frame = int(math.floor(next_raw_s * fps_int + 1e-9))
            if grid_e_up <= next_limit_frame:
                e_frame = grid_e_up
            else:
                e_frame = min(max(s_frame + 1, min_e_frame), max(s_frame + 1, next_limit_frame))
        else:
            e_frame = grid_e_up

        if e_frame <= s_frame:
            e_frame = s_frame + 1

        prev_end_frame = e_frame
        dur_frames = e_frame - s_frame

        snapped_s = round(s_frame / fps_int, 6)
        snapped_e = round(e_frame / fps_int, 6)
        snapped_dur = round(dur_frames / fps_int, 6)

        # 3) Contiguous TVC HyperFrames 24fps shot Beat-Grid (0.25s = 6 frames)
        if is_last:
            target_shot_s = max(min_endcard_s, raw_dur + endcard_pad_s)
        else:
            target_shot_s = max(min_shot_s, raw_dur + normal_pad_s)
        shot_grid_steps = int(math.ceil(target_shot_s / actual_grid_sec - 1e-9))
        shot_frames = shot_grid_steps * grid_frames
        shot_start_frames = shot_cursor_frames
        shot_end_frames = shot_cursor_frames + shot_frames
        shot_cursor_frames = shot_end_frames

        shot_start_s = round(shot_start_frames / fps_int, 6)
        shot_dur_s = round(shot_frames / fps_int, 6)
        shot_end_s = round(shot_end_frames / fps_int, 6)
        voice_entry_frames = shot_start_frames + grid_frames  # +0.25s = 6 frames after shot cut

        snapped.append({
            "id": sent["id"],
            "text": sent["text"],
            "word_count": sent["word_count"],
            "raw_start_s": round(raw_s, 4),
            "raw_end_s": round(raw_e, 4),
            "raw_duration_s": round(raw_dur, 4),
            "snapped_start_s": snapped_s,
            "snapped_end_s": snapped_e,
            "snapped_duration_s": snapped_dur,
            "start_frame_24fps": s_frame,
            "end_frame_24fps": e_frame,
            "duration_frames_24fps": dur_frames,
            "is_quarter_sec_grid_start": (s_frame % grid_frames) == 0,
            "is_quarter_sec_grid_end": (e_frame % grid_frames) == 0,
            "tvc_shot_grid": {
                "shot_start_s": shot_start_s,
                "shot_end_s": shot_end_s,
                "shot_duration_s": shot_dur_s,
                "shot_start_frame_24fps": shot_start_frames,
                "shot_end_frame_24fps": shot_end_frames,
                "shot_frames_24fps": shot_frames,
                "voice_entry_s": round(voice_entry_frames / fps_int, 6),
                "recommended_flow_gen_s": int(math.ceil(shot_dur_s) + 1),
                "hyperframes_track_index": 5 if idx % 2 == 0 else 6,
                "is_endcard": is_last,
            },
        })

    return {
        "fps": fps_int,
        "frame_duration_s": round(1.0 / fps_int, 6),
        "preferred_grid_sec": round(actual_grid_sec, 6),
        "preferred_grid_frames": grid_frames,
        "total_snapped_voice_frames_24fps": prev_end_frame,
        "total_snapped_voice_duration_s": round(prev_end_frame / fps_int, 6),
        "total_tvc_timeline_frames_24fps": shot_cursor_frames,
        "total_tvc_timeline_duration_s": round(shot_cursor_frames / fps_int, 6),
        "sentences": snapped,
    }


def build_ffmpeg_audio_filter(
    keep_segments: Sequence[Dict[str, Any]],
    target_lufs: float = DEFAULT_TARGET_LUFS,
    true_peak_dbtp: float = -1.2,
    highpass_hz: int = 85,
) -> str:
    """
    Generate an FFmpeg -filter_complex string that trims keep_segments, applies
    micro-fade in/out (default 25ms) to avoid clicks/word cutoffs, concatenates them,
    and finishes with Broadcast EQ + EBU R128 loudnorm (-14.0 LUFS).
    """
    eq_and_loudnorm = (
        f"highpass=f={highpass_hz},"
        f"equalizer=f=210:t=q:w=1.1:g=-1.8,"
        f"equalizer=f=3100:t=q:w=1.0:g=1.8,"
        f"loudnorm=I={target_lufs:.1f}:TP={true_peak_dbtp:.1f}:LRA=11"
    )
    if not keep_segments:
        return f"[0:a]{eq_and_loudnorm}[aout]"

    parts: List[str] = []
    labels: List[str] = []
    for idx, seg in enumerate(keep_segments):
        s0 = float(seg["src_start_s"])
        s1 = float(seg["src_end_s"])
        dur = max(0.01, s1 - s0)
        fi = min(float(seg["fade_in_s"]), dur * 0.45)
        fo = min(float(seg["fade_out_s"]), dur * 0.45)
        fo_st = max(0.0, dur - fo)
        lbl = f"a{idx}"
        parts.append(
            f"[0:a]atrim=start={s0:.3f}:end={s1:.3f},asetpts=PTS-STARTPTS,"
            f"afade=t=in:st=0:d={fi:.4f},afade=t=out:st={fo_st:.4f}:d={fo:.4f}[{lbl}]"
        )
        labels.append(f"[{lbl}]")

    if len(labels) == 1:
        parts.append(f"{labels[0]}{eq_and_loudnorm}[aout]")
    else:
        parts.append(
            f"{''.join(labels)}concat=n={len(labels)}:v=0:a=1,{eq_and_loudnorm}[aout]"
        )
    return ";".join(parts)


def process_whisper_words(
    payload: Any,
    strip_repeats: bool = False,
    snap_24fps: bool = False,
    fps: float = DEFAULT_FPS,
    grid_sec: float = DEFAULT_GRID_SEC,
    fade_ms: float = DEFAULT_FADE_MS,
    max_gap_sec: float = DEFAULT_MAX_GAP_SEC,
    sentence_gap_sec: float = DEFAULT_SENTENCE_GAP_SEC,
    total_duration_override: Optional[float] = None,
    target_lufs: float = DEFAULT_TARGET_LUFS,
    prefer_keep: str = "auto",
) -> Dict[str, Any]:
    """Run the full V7 Voice Studio Whisper pipeline on a parsed JSON payload."""
    words, raw_segments, inferred_dur = load_whisper_payload(payload)
    total_dur = float(total_duration_override) if total_duration_override is not None else inferred_dur

    detected_repeats: List[Dict[str, Any]] = []
    dropped_indices: List[int] = []
    keep_segments: List[Dict[str, Any]] = []
    cleaned_words: List[WordToken] = list(words)
    cut_intervals: List[Tuple[float, float]] = []
    post_clean_repeats: List[Dict[str, Any]] = []

    if strip_repeats:
        detected_repeats, dropped_indices = detect_ngram_repetitions(
            words,
            min_n=1,
            max_n=5,
            max_gap_sec=max_gap_sec,
            prefer_keep=prefer_keep,
        )
        keep_segments, cleaned_words, cut_intervals = build_keep_segments(
            words=words,
            dropped_indices=dropped_indices,
            total_duration=total_dur,
            fade_ms=fade_ms,
        )
        post_clean_repeats, _ = detect_ngram_repetitions(
            cleaned_words,
            min_n=1,
            max_n=5,
            max_gap_sec=max_gap_sec,
            prefer_keep=prefer_keep,
        )
    else:
        keep_segments, cleaned_words, cut_intervals = build_keep_segments(
            words=words,
            dropped_indices=[],
            total_duration=total_dur,
            fade_ms=fade_ms,
        )

    cleaned_dur = keep_segments[-1]["out_end_s"] if keep_segments else 0.0
    eof_tail_sec = round(max(0.0, cleaned_dur - cleaned_words[-1].end), 3) if cleaned_words else round(cleaned_dur, 3)

    snap_result: Optional[Dict[str, Any]] = None
    if snap_24fps:
        sentences = group_words_into_sentences(
            cleaned_words,
            segments=raw_segments,
            sentence_gap_sec=sentence_gap_sec,
            use_segments_hint=not bool(dropped_indices),
        )
        snap_result = snap_sentences_to_24fps_grid(
            sentences=sentences,
            fps=fps,
            grid_sec=grid_sec,
        )

    ffmpeg_filter = build_ffmpeg_audio_filter(
        keep_segments=keep_segments,
        target_lufs=target_lufs,
    )

    result: Dict[str, Any] = {
        "schema_version": "v7-voice-studio-omnivoice-master",
        "voice_profile_default": {
            "name": "THANH THANH TVC",
            "id": "78ef243f",
            "endpoint": "http://127.0.0.1:3900/v1",
            "speed": 1.04,
            "seed": 2026,
            "target_lufs": target_lufs,
            "true_peak_dbtp": -1.2,
        },
        "config": {
            "strip_repeats": strip_repeats,
            "snap_24fps": snap_24fps,
            "fps": fps,
            "grid_sec": grid_sec,
            "fade_ms": fade_ms,
            "max_gap_sec": max_gap_sec,
            "prefer_keep": prefer_keep,
            "target_lufs": target_lufs,
        },
        "summary": {
            "input_word_count": len(words),
            "cleaned_word_count": len(cleaned_words),
            "removed_word_count": len(dropped_indices),
            "detected_repeat_count": len(detected_repeats),
            "post_clean_remaining_repeats": len(post_clean_repeats),
            "keep_segment_count": len(keep_segments),
            "input_duration_s": round(total_dur, 3),
            "cleaned_duration_s": round(cleaned_dur, 3),
            "saved_duration_s": round(max(0.0, total_dur - cleaned_dur), 3),
            "eof_tail_sec": eof_tail_sec,
            "eof_cutoff_risk": bool(cleaned_words and eof_tail_sec < 0.12),
            "micro_fade_ms": round(fade_ms, 2),
        },
        "detected_repeats": detected_repeats,
        "cut_intervals_s": [[round(a, 3), round(b, 3)] for a, b in cut_intervals],
        "keep_segments": keep_segments,
        "cleaned_words": [
            {"word": w.text, "start": round(w.start, 3), "end": round(w.end, 3)}
            for w in cleaned_words
        ],
        "ffmpeg_audio_filter": ffmpeg_filter,
    }

    if snap_result is not None:
        result["grid_24fps"] = snap_result

    return result


def run_self_test() -> None:
    """Comprehensive self-test verifying 1-gram..5-gram detection, 25ms fades, and 24fps snapping."""
    # Construct synthetic Vietnamese Whisper word-timestamps covering:
    # - Legitimate Vietnamese 1-gram reduplication ("từ từ") -> MUST NOT be removed
    # - 1-gram stutter ("thành thành") -> MUST be detected & removed
    # - 2-gram repeat ("kiểm soát kiểm soát") -> MUST be detected & removed
    # - 3-gram repeat ("đừng tự dọa đừng tự dọa") -> MUST be detected & removed
    # - 4-gram repeat ("hãy chăm sóc da hãy chăm sóc da") -> MUST be detected & removed
    # - 5-gram repeat ("nhắn tin ngay hôm nay nhắn tin ngay hôm nay") -> MUST be detected & removed
    sample_seq: List[Tuple[str, float, float]] = [
        # Sentence 1: legitimate reduplication "từ từ" + 1-gram stutter "thành thành"
        ("Chị", 0.08, 0.28),
        ("em", 0.29, 0.45),
        ("làm", 0.46, 0.65),
        ("từ", 0.66, 0.84),
        ("từ", 0.86, 1.04),
        ("sẽ", 1.06, 1.24),
        ("thành", 1.26, 1.48),
        ("thành", 1.56, 1.82),
        ("công.", 1.84, 2.12),
        # Sentence 2: 2-gram repeat "kiểm soát"
        ("Hãy", 2.70, 2.92),
        ("tập", 2.94, 3.14),
        ("kiểm", 3.16, 3.38),
        ("soát", 3.40, 3.66),
        ("kiểm", 3.74, 3.96),
        ("soát", 3.98, 4.24),
        ("hơi", 4.28, 4.48),
        ("thở.", 4.50, 4.78),
        # Sentence 3: 3-gram repeat "đừng tự dọa"
        ("Và", 5.35, 5.55),
        ("đừng", 5.57, 5.80),
        ("tự", 5.82, 6.00),
        ("dọa", 6.02, 6.26),
        ("đừng", 6.38, 6.60),
        ("tự", 6.62, 6.80),
        ("dọa", 6.82, 7.06),
        ("mình.", 7.10, 7.36),
        # Sentence 4: 4-gram repeat "hãy chăm sóc da"
        ("Mỗi", 7.95, 8.15),
        ("tối", 8.17, 8.38),
        ("hãy", 8.40, 8.60),
        ("chăm", 8.62, 8.84),
        ("sóc", 8.86, 9.08),
        ("da", 9.10, 9.30),
        ("hãy", 9.42, 9.62),
        ("chăm", 9.64, 9.86),
        ("sóc", 9.88, 10.10),
        ("da", 10.12, 10.32),
        ("nhé.", 10.36, 10.60),
        # Sentence 5: 5-gram trailing repeat "nhắn tin ngay hôm nay"
        ("Nhắn", 11.20, 11.42),
        ("tin", 11.44, 11.62),
        ("ngay", 11.64, 11.86),
        ("hôm", 11.88, 12.10),
        ("nay", 12.12, 12.36),
        ("nhắn", 12.50, 12.72),
        ("tin", 12.74, 12.92),
        ("ngay", 12.94, 13.16),
        ("hôm", 13.18, 13.40),
        ("nay.", 13.42, 13.68),
    ]
    sample_payload = {
        "duration": 14.0,
        "words": [{"w": w, "s": s, "e": e} for w, s, e in sample_seq],
    }

    # Test CLI end-to-end via temp directory
    with tempfile.TemporaryDirectory() as tmpdir:
        in_path = Path(tmpdir) / "whisper_words.json"
        out_path = Path(tmpdir) / "out_plan.json"
        in_path.write_text(json.dumps(sample_payload, ensure_ascii=False, indent=2), encoding="utf-8")

        report = process_whisper_words(
            payload=json.loads(in_path.read_text(encoding="utf-8")),
            strip_repeats=True,
            snap_24fps=True,
            fps=24.0,
            grid_sec=0.25,
            fade_ms=25.0,
        )
        out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        loaded = json.loads(out_path.read_text(encoding="utf-8"))

    # 1) Verify all 1-gram through 5-gram repeats were detected
    detected_sizes = sorted(d["ngram_size"] for d in loaded["detected_repeats"])
    assert detected_sizes == [1, 2, 3, 4, 5], f"Expected [1,2,3,4,5] repeats, got {detected_sizes}"

    # 2) Verify legitimate Vietnamese reduplication ("từ từ") was preserved
    cleaned_norms = [normalize_vi_token(w["word"]) for w in loaded["cleaned_words"]]
    tu_pairs = sum(
        1 for i in range(len(cleaned_norms) - 1)
        if cleaned_norms[i] == "từ" and cleaned_norms[i + 1] == "từ"
    )
    assert tu_pairs == 1, f"Expected legitimate 'từ từ' to be preserved, got count={tu_pairs}"

    # 3) Verify 0 remaining repetitions after cleaning
    assert loaded["summary"]["post_clean_remaining_repeats"] == 0, (
        f"Expected 0 remaining repeats, got {loaded['summary']['post_clean_remaining_repeats']}"
    )

    # 4) Verify keep_segments have 25ms micro-fades and strictly ordered spans
    segs = loaded["keep_segments"]
    assert len(segs) == 5, f"Expected 5 keep_segments (4 internal cuts + 1 trailing trim), got {len(segs)}"
    for idx, seg in enumerate(segs):
        assert seg["fade_in_ms"] == 25.0 and seg["fade_out_ms"] == 25.0, f"Micro-fade mismatch: {seg}"
        assert seg["src_end_s"] > seg["src_start_s"], f"Invalid keep_segment span: {seg}"
        if idx > 0:
            assert seg["src_start_s"] > segs[idx - 1]["src_end_s"], "Overlapping keep_segments"

    # 5) Verify 24fps quantization & 0.25s Beat-Grid alignment
    grid = loaded["grid_24fps"]
    assert grid["fps"] == 24 and grid["preferred_grid_frames"] == 6
    sentences = grid["sentences"]
    assert len(sentences) == 5, f"Expected 5 sentences, got {len(sentences)}"
    prev_end_f = 0
    prev_shot_end_f = 0
    for idx, s in enumerate(sentences):
        sf = s["start_frame_24fps"]
        ef = s["end_frame_24fps"]
        assert ef > sf and sf >= prev_end_f, f"Invalid 24fps sentence frames: {s}"
        assert abs(s["snapped_start_s"] * 24.0 - sf) < 1e-4
        assert abs(s["snapped_end_s"] * 24.0 - ef) < 1e-4
        prev_end_f = ef

        sg = s["tvc_shot_grid"]
        assert sg["shot_start_frame_24fps"] == prev_shot_end_f, "Non-contiguous TVC shot grid"
        assert sg["shot_frames_24fps"] % 6 == 0, f"Shot duration not on 0.25s grid: {sg}"
        assert sg["shot_duration_s"] >= (5.25 if idx == len(sentences) - 1 else 3.0)
        assert sg["hyperframes_track_index"] == (5 if idx % 2 == 0 else 6)
        prev_shot_end_f = sg["shot_end_frame_24fps"]

    # 6) Verify FFmpeg filter contains 25ms fade and -14.0 LUFS loudnorm
    flt = loaded["ffmpeg_audio_filter"]
    assert "afade=t=in:st=0:d=0.0250" in flt and "loudnorm=I=-14.0:TP=-1.2:LRA=11" in flt

    print("SELF_TEST_OK")


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Voice Studio OmniVoice Master V7: detect & strip 1..5-gram Whisper repetitions "
            "with 25ms micro-fades and snap sentences onto the 24fps (0.25s) HyperFrames Beat-Grid."
        )
    )
    parser.add_argument(
        "--words-json",
        type=str,
        help="Path to Whisper word-timestamps JSON (OpenAI verbose_json, clean_words, or list).",
    )
    parser.add_argument(
        "--snap-24fps",
        action="store_true",
        help="Quantize sentence start/end onto exact 1/24s frames (prioritizing 0.25s = 6-frame Beat-Grid).",
    )
    parser.add_argument(
        "--strip-repeats",
        action="store_true",
        help="Detect 1-gram..5-gram repetitions and output keep_segments with 25ms micro-fades.",
    )
    parser.add_argument(
        "--out-json",
        type=str,
        help="Path to save the output JSON plan (if omitted, prints JSON to stdout).",
    )
    parser.add_argument(
        "--fps",
        type=float,
        default=DEFAULT_FPS,
        help=f"Target video frame rate for quantization (default: {DEFAULT_FPS}).",
    )
    parser.add_argument(
        "--grid-sec",
        type=float,
        default=DEFAULT_GRID_SEC,
        help=f"Preferred Beat-Grid interval in seconds (default: {DEFAULT_GRID_SEC} = 6 frames @ 24fps).",
    )
    parser.add_argument(
        "--fade-ms",
        type=float,
        default=DEFAULT_FADE_MS,
        help=f"Micro-fade duration in milliseconds at each cut edge (default: {DEFAULT_FADE_MS}).",
    )
    parser.add_argument(
        "--max-gap-sec",
        type=float,
        default=DEFAULT_MAX_GAP_SEC,
        help=f"Maximum silence gap (s) between repeated phrases (default: {DEFAULT_MAX_GAP_SEC}).",
    )
    parser.add_argument(
        "--sentence-gap-sec",
        type=float,
        default=DEFAULT_SENTENCE_GAP_SEC,
        help=f"Pause duration (s) to split sentences when punctuation is absent (default: {DEFAULT_SENTENCE_GAP_SEC}).",
    )
    parser.add_argument(
        "--total-duration-sec",
        type=float,
        default=None,
        help="Optional explicit audio duration in seconds (overrides inferred duration).",
    )
    parser.add_argument(
        "--target-lufs",
        type=float,
        default=DEFAULT_TARGET_LUFS,
        help=f"Broadcast loudness target in LUFS for FFmpeg filter hint (default: {DEFAULT_TARGET_LUFS}).",
    )
    parser.add_argument(
        "--prefer-keep",
        choices=("auto", "first", "second"),
        default="auto",
        help="Strategy for choosing which copy of a repeated phrase to keep (default: auto).",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Run built-in verification suite and print SELF_TEST_OK on pass.",
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    if args.self_test:
        run_self_test()
        return 0

    if not args.words_json:
        parser.error("--words-json is required unless --self-test is specified.")

    in_path = Path(args.words_json)
    if not in_path.is_file():
        print(f"ERROR: Input words JSON not found: {in_path}", file=sys.stderr)
        return 2

    payload = json.loads(in_path.read_text(encoding="utf-8"))
    report = process_whisper_words(
        payload=payload,
        strip_repeats=bool(args.strip_repeats),
        snap_24fps=bool(args.snap_24fps),
        fps=args.fps,
        grid_sec=args.grid_sec,
        fade_ms=args.fade_ms,
        max_gap_sec=args.max_gap_sec,
        sentence_gap_sec=args.sentence_gap_sec,
        total_duration_override=args.total_duration_sec,
        target_lufs=args.target_lufs,
        prefer_keep=args.prefer_keep,
    )

    output_text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out_json:
        out_path = Path(args.out_json)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(output_text, encoding="utf-8")
    else:
        print(output_text)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
