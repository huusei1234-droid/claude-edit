#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Quét kỹ thuật từng frame, kiểm chuẩn tên file Final và hỗ trợ quét hàng loạt --batch-dir cho kiểm duyệt video V6/V7."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
import datetime
from fractions import Fraction
from itertools import groupby
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unicodedata

import cv2
import numpy as np


for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors=_stream.errors)


BLACK_MAX = 18
WHITE_MIN = 242
BLANK_FRACTION = 0.985
FLASH_MAX_S = 0.125
FLASH_MIN_LUMA_JUMP = 20
BAR_MIN_S = 0.25
BAR_MIN_PX = 2
BAR_TOLERANCE_PX = 2
SIDES = ("top", "bottom", "left", "right")
VERTICAL_SIZE = (1080, 1920)
AV_SYNC_MAX_DELTA_S = 0.12

# [x1, y1, x2, y2), theo mặt nạ audit_rgba_overlay_safe_zone.
ZONES = {
    "top": (0, 0, 1080, 250),
    "bottom": (0, 1545, 1080, 1920),
    "left": (0, 0, 54, 1920),
    "upper_right": (1024, 0, 1080, 860),
    "lower_right": (884, 860, 1080, 1545),
}

BRAND_ALIAS_MAP: dict[str, str] = {
    "htpm": "HTPM",
    "hang thu": "HTPM",
    "hang thu pharma": "HTPM",
    "avpm": "AVPM",
    "an vuong": "AVPM",
    "an vuong pharma": "AVPM",
    "bojomi": "BOJOMI",
    "k4": "K4",
    "me chong nang dau": "K4",
    "k5": "K5",
    "phim an vuong": "K5",
    "f20": "F20",
    "skanest": "F20",
    "feelchicken": "Feel Chicken",
    "feel chicken": "Feel Chicken",
    "ms_noithat": "MS Nội Thất",
    "ms noithat": "MS Nội Thất",
    "ms noi that": "MS Nội Thất",
    "viethan": "Việt Hàn",
    "viet han": "Việt Hàn",
    "kih": "Việt Hàn",
    "thientrang": "Thiện Trang",
    "thien trang": "Thiện Trang",
    "salon": "Salon",
    "win hair": "Salon",
    "win hair salon": "Salon",
    "spa": "Salon",
    "bds": "BĐS",
    "bat dong san": "BĐS",
    "podcast": "BĐS",
    "podcast bds": "BĐS",
}

KNOWN_BRAND_PREFIXES: tuple[str, ...] = tuple(
    sorted(set(BRAND_ALIAS_MAP.values()), key=len, reverse=True)
)

VIETNAMESE_DIACRITIC_CHARS = frozenset(
    "àáảãạăằắẳẵặâầấẩẫậđèéẻẽẹêềếểễệìíỉĩị"
    "òóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵ"
    "ÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬĐÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊ"
    "ÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴ"
)


def _strip_accents_lower(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text.replace("đ", "d").replace("Đ", "D"))
    cleaned = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return re.sub(r"[\s_\-]+", " ", cleaned).strip().lower()


def resolve_brand_prefix(brand_input: str | None) -> str | None:
    if not brand_input:
        return None
    raw = unicodedata.normalize("NFC", brand_input).strip()
    if not raw:
        return None
    norm = _strip_accents_lower(raw)
    return BRAND_ALIAS_MAP.get(norm, raw)


def has_vietnamese_diacritics(text: str) -> bool:
    nfc = unicodedata.normalize("NFC", text)
    return any(ch in VIETNAMESE_DIACRITIC_CHARS for ch in nfc)


def _suggest_final_filename(raw_name: str, brand_prefix: str | None) -> str:
    stem = unicodedata.normalize("NFC", Path(raw_name).stem)
    brand = brand_prefix or "HTPM"
    m_date = re.match(r"^(\d{6})[\s_-]+(.*)$", stem)
    if m_date:
        yymmdd = m_date.group(1)
        rest = m_date.group(2)
    else:
        yymmdd = datetime.date.today().strftime("%y%m%d")
        rest = stem
    rest = re.sub(r"[_-]+", " ", rest).strip()
    rest = re.sub(r"\s+final$", "", rest, flags=re.IGNORECASE).strip()
    if rest.lower().startswith(brand.lower() + " "):
        rest = rest[len(brand):].strip()
    if rest and len([c for c in rest if c.isalpha()]) >= 6 and rest.isupper():
        rest = rest.lower()
    rest = re.sub(r"\s+", " ", rest) or "tên nội dung tiếng Việt có dấu"
    return f"{yymmdd} {brand} {rest} final.mp4"


def validate_final_filename(video: Path, expected_brand: str | None = None) -> dict:
    """Kiểm tra chuẩn đặt tên: `<YYMMDD> <Brand> <tên nội dung tiếng Việt có dấu> final.mp4`."""
    name = unicodedata.normalize("NFC", video.name)
    resolved_brand = resolve_brand_prefix(expected_brand)
    issues: list[dict[str, str]] = []
    parsed_yymmdd: str | None = None
    detected_brand: str | None = None
    title = ""

    def add_issue(code: str, message: str) -> None:
        issues.append({"code": code, "message": message})

    if not name.endswith(".mp4"):
        if name.lower().endswith(".mp4"):
            add_issue(
                "FILENAME_UPPERCASE_EXT",
                f"Đuôi tệp phải là chữ thường '.mp4' (hiện tại: '{Path(name).suffix}').",
            )
        else:
            add_issue("FILENAME_NOT_MP4", f"Tệp '{name}' không có phần mở rộng '.mp4'.")

    if "_" in name or re.search(r"_final\.mp4$", name, re.IGNORECASE):
        add_issue(
            "FILENAME_UNDERSCORE_FORBIDDEN",
            "Cấm dùng dấu gạch dưới '_' hoặc hậu tố '_FINAL.mp4'; bắt buộc khoảng trắng và ' final.mp4'.",
        )

    if "  " in name:
        add_issue("FILENAME_DOUBLE_SPACES", "Tên tệp chứa nhiều khoảng trắng liên tiếp.")

    m_date = re.match(r"^(\d{6}) (.+)$", name)
    if not m_date:
        add_issue(
            "FILENAME_INVALID_DATE_PREFIX",
            "Thiếu tiền tố ngày 6 chữ số '<YYMMDD> ' ở đầu tên tệp (ví dụ: '261128 HTPM 5 sản phẩm tuổi 25 final.mp4').",
        )
        return {
            "filename": name,
            "valid": False,
            "yymmdd": None,
            "brand": None,
            "expected_brand": resolved_brand,
            "title": "",
            "issues": issues,
            "suggested_filename": _suggest_final_filename(name, resolved_brand),
        }

    yymmdd = m_date.group(1)
    after_date = m_date.group(2)
    try:
        datetime.datetime.strptime("20" + yymmdd, "%Y%m%d")
        parsed_yymmdd = yymmdd
    except ValueError:
        add_issue(
            "FILENAME_INVALID_CALENDAR_DATE",
            f"Tiền tố ngày '{yymmdd}' không phải ngày lịch hợp lệ (YYMMDD).",
        )

    if not after_date.endswith(" final.mp4"):
        add_issue(
            "FILENAME_INVALID_FINAL_SUFFIX",
            "Tên tệp phải kết thúc chính xác bằng ' final.mp4' (chữ thường, có 1 khoảng trắng trước 'final.mp4').",
        )
        body = re.sub(r"[\s_]+final\.mp4$", "", after_date, flags=re.IGNORECASE)
        body = re.sub(r"\.mp4$", "", body, flags=re.IGNORECASE).strip()
    else:
        body = after_date[: -len(" final.mp4")]

    if resolved_brand:
        if body.startswith(resolved_brand + " "):
            detected_brand = resolved_brand
            title = body[len(resolved_brand) + 1:].strip()
        elif body.lower().startswith(resolved_brand.lower() + " "):
            actual_tok = body[: len(resolved_brand)]
            detected_brand = actual_tok
            title = body[len(resolved_brand) + 1:].strip()
            add_issue(
                "FILENAME_BRAND_CASING_MISMATCH",
                f"Viết hoa/thường mã thương hiệu chưa chuẩn: '{actual_tok}' (chuẩn: '{resolved_brand}').",
            )
        else:
            add_issue(
                "FILENAME_BRAND_MISMATCH",
                f"Tên tệp không bắt đầu bằng mã thương hiệu '{resolved_brand}' sau '{yymmdd} '.",
            )
            title = body
    else:
        matched_known = None
        for known in KNOWN_BRAND_PREFIXES:
            if body.startswith(known + " "):
                matched_known = known
                title = body[len(known) + 1:].strip()
                break
        if matched_known:
            detected_brand = matched_known
        else:
            parts = body.split(" ", 1)
            if len(parts) == 2 and parts[0]:
                detected_brand = parts[0]
                title = parts[1].strip()
            else:
                add_issue(
                    "FILENAME_MISSING_BRAND_OR_TITLE",
                    "Không tách được cặp '<Brand> <tên nội dung>' sau tiền tố ngày YYMMDD.",
                )
                title = body

    if len(title) < 3:
        add_issue("FILENAME_EMPTY_TITLE", "Phần tên nội dung tiếng Việt quá ngắn hoặc bị trống.")
    else:
        alpha_chars = [c for c in title if c.isalpha()]
        if len(alpha_chars) >= 6 and all(c.isupper() for c in alpha_chars):
            add_issue(
                "FILENAME_ALL_CAPS_TITLE",
                f"Phần tên nội dung '{title}' đang viết IN HOA TOÀN BỘ; phải viết tự nhiên có dấu.",
            )
        if not has_vietnamese_diacritics(title):
            add_issue(
                "FILENAME_NO_VIETNAMESE_DIACRITICS",
                f"Phần tên nội dung '{title}' không có dấu tiếng Việt; bắt buộc đặt tên tiếng Việt có dấu.",
            )

    valid = not issues
    return {
        "filename": name,
        "valid": valid,
        "yymmdd": parsed_yymmdd,
        "brand": detected_brand,
        "expected_brand": resolved_brand,
        "title": title,
        "issues": issues,
        "suggested_filename": None if valid else _suggest_final_filename(name, resolved_brand or detected_brand),
    }


def check_folder_placement(video: Path, width: int, height: int) -> dict:
    """Kiểm tra phân luồng thư mục Ngang\\ đối với video 16:9 và 9:16."""
    orientation = "horizontal" if width > height else ("vertical" if height > width else "square")
    parent_name = video.parent.name
    inside_ngang = parent_name.casefold() == "ngang"
    issue: str | None = None
    if orientation == "horizontal" and not inside_ngang:
        issue = "HORIZONTAL_OUTSIDE_NGANG_DIR"
    elif orientation == "vertical" and inside_ngang:
        issue = "VERTICAL_INSIDE_NGANG_DIR"
    return {
        "orientation": orientation,
        "parent_dir_name": parent_name,
        "inside_ngang_dir": inside_ngang,
        "ngang_rule_ok": issue is None,
        "issue": issue,
    }


def run_tool(command: list[str]) -> subprocess.CompletedProcess:
    result = subprocess.run(command, capture_output=True, encoding="utf-8", errors="replace")
    if result.returncode:
        raise RuntimeError(f"{command[0]} ({result.returncode}): {result.stderr.strip()[-2000:]}")
    return result


def as_fraction(value) -> Fraction | None:
    try:
        return Fraction(str(value))
    except (ValueError, ZeroDivisionError):
        return None


def stream_duration(video: Path, stream: dict) -> float | None:
    time_base = as_fraction(stream.get("time_base"))
    duration_ticks = as_fraction(stream.get("duration_ts"))
    if time_base and duration_ticks and duration_ticks > 0:
        return float(time_base * duration_ticks)

    duration = as_fraction(stream.get("duration"))
    if duration and duration > 0:
        return float(duration)
    if not time_base:
        return None

    # Dùng dòng thời gian của riêng track khi metadata thiếu thời lượng.
    result = run_tool([
        "ffprobe", "-v", "error", "-select_streams", str(stream["index"]),
        "-show_packets", "-show_entries", "packet=pts,duration", "-of", "json", str(video),
    ])
    first_pts = last_pts = last_end = None
    for packet in json.loads(result.stdout).get("packets", []):
        pts = as_fraction(packet.get("pts"))
        length = as_fraction(packet.get("duration"))
        if pts is None:
            continue
        first_pts = pts if first_pts is None else min(first_pts, pts)
        last_pts = pts if last_pts is None else max(last_pts, pts)
        if length and length > 0:
            end = pts + length
            last_end = end if last_end is None else max(last_end, end)
    if last_end is None or last_end <= last_pts:
        return None
    return float((last_end - first_pts) * time_base)


def probe(video: Path) -> tuple[dict, dict | None, tuple[int, int]]:
    result = run_tool(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(video)])
    streams = json.loads(result.stdout).get("streams", [])
    picture = next((
        stream for stream in streams
        if stream["codec_type"] == "video" and not stream.get("disposition", {}).get("attached_pic")
    ), None)
    if picture is None:
        raise ValueError("Không tìm thấy track hình.")
    sound = next((stream for stream in streams if stream["codec_type"] == "audio"), None)
    width, height = picture["width"], picture["height"]
    if min(width, height) <= 0:
        raise ValueError("Track hình thiếu kích thước hợp lệ.")
    rotation = next(
        (side["rotation"] for side in picture.get("side_data_list", []) if "rotation" in side),
        0,
    )
    quarter_turns = round(rotation / 90)
    if abs(rotation - quarter_turns * 90) >= 1:
        raise ValueError(f"Góc xoay {rotation}° cần chuẩn hóa trước khi quét.")
    size = (height, width) if quarter_turns % 2 else (width, height)
    return picture, sound, size


def parse_loudness(log: str) -> dict:
    _, marker, summary = log.rpartition("Summary:")
    integrated = re.search(r"^\s*I:\s*(-?(?:\d+(?:\.\d+)?|inf))\s+LUFS", summary, re.M)
    peak = re.search(
        r"True peak:\s*Peak:\s*(-?(?:\d+(?:\.\d+)?|inf))\s+dB(?:FS|TP)",
        summary,
    )
    if not marker or integrated is None or peak is None:
        raise ValueError("Thiếu Integrated loudness hoặc True peak trong tổng kết ebur128.")
    return {
        "status": "silent" if peak[1] == "-inf" else "measured",
        "integrated_lufs": None if integrated[1] == "-inf" else float(integrated[1]),
        "true_peak_dbtp": None if peak[1] == "-inf" else float(peak[1]),
    }


def measure_loudness(video: Path, sound: dict | None) -> dict:
    if sound is None:
        return {"status": "no_audio", "integrated_lufs": None, "true_peak_dbtp": None}
    result = run_tool([
        "ffmpeg", "-hide_banner", "-nostdin", "-xerror", "-loglevel", "info", "-i", str(video),
        "-map", f"0:{sound['index']}", "-af", "ebur128=peak=true:framelog=verbose",
        "-f", "null", "-",
    ])
    return parse_loudness(result.stderr)


def edge_bar_width(profile: np.ndarray) -> int:
    """Đo dải sát mép có ít nhất 98% pixel đen và ranh giới tương phản."""
    nonblack = profile < 0.98
    if not nonblack.any():
        return 0
    width = int(nonblack.argmax())
    if not BAR_MIN_PX <= width < len(profile) / 2:
        return 0
    inner = profile[width:width + max(2, len(profile) // 100)]
    return width if inner.mean() <= 0.83 else 0


def border_widths(dark: np.ndarray) -> tuple[int, int, int, int]:
    height, width = dark.shape
    # Bỏ góc khỏi phép đo để hai loại viền có thể được nhận diện cùng lúc.
    cols = dark[:, width // 4 : width - width // 4]
    rows = dark[height // 4 : height - height // 4, :]
    vertical = np.count_nonzero(cols, axis=1) / cols.shape[1]
    horizontal = np.count_nonzero(rows, axis=0) / rows.shape[0]
    return tuple(edge_bar_width(profile) for profile in (
        vertical, vertical[::-1], horizontal, horizontal[::-1],
    ))


def blank_kind(gray: np.ndarray, dark: np.ndarray) -> str | None:
    minimum_pixels = gray.size * BLANK_FRACTION
    if cv2.countNonZero(dark) >= minimum_pixels:
        return "black"
    if cv2.countNonZero(cv2.inRange(gray, WHITE_MIN, 255)) >= minimum_pixels:
        return "white"
    return None


@dataclass
class ZoneEdges:
    box: tuple[int, int, int, int]
    densities: list[float] = field(default_factory=list)
    changes: list[float] = field(default_factory=list)
    previous: np.ndarray | None = None

    def update(self, gray: np.ndarray) -> None:
        x1, y1, x2, y2 = self.box
        edges = cv2.Canny(gray[y1:y2, x1:x2], 50, 120)
        self.densities.append(cv2.countNonZero(edges) / edges.size)
        if self.previous is not None:
            changed = cv2.bitwise_xor(edges, self.previous)
            self.changes.append(cv2.countNonZero(changed) / edges.size)
        self.previous = edges

    def report(self, times: list[float]) -> dict:
        def summarize(values: list[float], frame_offset: int) -> dict | None:
            if not values:
                return None
            index = int(np.argmax(values))
            frame = index + frame_offset
            return {
                "mean": round(float(np.mean(values)), 6),
                "max": round(values[index], 6),
                "peak_frame": frame,
                "peak_time_s": round(times[frame], 6),
            }

        return {
            "box_xyxy_exclusive": self.box,
            "edge_density": summarize(self.densities, 0),
            "edge_change_density": summarize(self.changes, 1),
        }


SHOWINFO_BASE = re.compile(rb"config in time_base:\s*(\d+/\d+)")
SHOWINFO_FRAME = re.compile(rb"\bn:\s*(\d+)\s+pts:\s*(-?\d+)\s+.*?\bs:(\d+)x(\d+)")


def frame_times(log, size: tuple[int, int]) -> list[float]:
    time_base = None
    times = []
    for line in log:
        if b"Parsed_showinfo" not in line:
            continue
        config = SHOWINFO_BASE.search(line)
        if config:
            time_base = Fraction(config[1].decode("ascii"))
        frame = SHOWINFO_FRAME.search(line)
        if frame:
            index, pts, width, height = map(int, frame.groups())
            if time_base is None or index != len(times) or (width, height) != size:
                raise ValueError("Dòng thời gian hoặc kích thước frame thay đổi khi giải mã.")
            time_s = float(pts * time_base)
            if times and time_s < times[-1]:
                raise ValueError("PTS video bị đảo thứ tự.")
            times.append(time_s)
    return times


def scan_video(video: Path, stream_index: int, size: tuple[int, int]) -> tuple:
    width, height = size
    frame_size = width * height
    zones = {name: ZoneEdges(box) for name, box in ZONES.items()} if size == VERTICAL_SIZE else {}
    blanks, lumas, borders = [], [], []
    command = [
        "ffmpeg", "-hide_banner", "-nostdin", "-xerror", "-loglevel", "info",
        "-filter_threads", "1", "-i", str(video), "-map", f"0:{stream_index}",
        "-an", "-sn", "-dn", "-vf", "format=gray,showinfo=checksum=0",
        "-fps_mode", "passthrough", "-c:v", "rawvideo", "-threads", "1",
        "-pix_fmt", "gray", "-f", "rawvideo", "pipe:1",
    ]
    with tempfile.TemporaryFile() as log:
        with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=log) as process:
            try:
                while raw := process.stdout.read(frame_size):
                    if len(raw) != frame_size:
                        raise ValueError("FFmpeg trả về một frame thiếu dữ liệu.")
                    gray = np.frombuffer(raw, dtype=np.uint8).reshape(height, width)
                    dark = cv2.inRange(gray, 0, BLACK_MAX)
                    kind = blank_kind(gray, dark)
                    blanks.append(kind)
                    lumas.append(cv2.mean(gray)[0])
                    borders.append(border_widths(dark) if kind is None else (0, 0, 0, 0))
                    for zone in zones.values():
                        zone.update(gray)
                if process.wait():
                    log.seek(0, 2)
                    log.seek(max(0, log.tell() - 2000))
                    raise RuntimeError(f"FFmpeg không giải mã trọn video: {log.read().decode('utf-8', 'replace')}")
            finally:
                if process.poll() is None:
                    process.kill()
        log.seek(0)
        times = frame_times(log, size)
    if not times or len(times) != len(blanks):
        raise ValueError("Số frame và số mốc PTS không khớp hoặc track hình rỗng.")
    return times, blanks, lumas, borders, zones


def frame_span(start: int, stop: int, times: list[float], video_end: float) -> dict:
    end = times[stop] if stop < len(times) else video_end
    return {
        "start_frame": start,
        "end_frame": stop - 1,
        "start_time_s": round(times[start], 6),
        "end_time_s": round(end, 6),
        "duration_s": round(end - times[start], 6),
    }


def blank_events(blanks: list, lumas: list[float], times: list[float], video_end: float) -> tuple:
    ranges = []
    flashes = []
    for kind, group in groupby(enumerate(blanks), key=lambda entry: entry[1]):
        if kind is None:
            continue
        start = next(group)[0]
        stop = start + 1 + sum(1 for _ in group)
        event = {"kind": kind, **frame_span(start, stop, times, video_end)}
        ranges.append(event)

        # Một cú nháy phải ngắn và đổi độ sáng đột ngột ở các mép có frame kề.
        jumps = []
        if start > 0:
            jumps.append(abs(lumas[start] - lumas[start - 1]))
        if stop < len(blanks):
            jumps.append(abs(lumas[stop - 1] - lumas[stop]))
        if jumps and min(jumps) >= FLASH_MIN_LUMA_JUMP and event["duration_s"] <= FLASH_MAX_S:
            flashes.append(event)
    return ranges, flashes


def bar_ranges(widths: tuple, times: list[float], video_end: float) -> list[dict]:
    ranges = []
    start = 0
    for stop in range(1, len(widths) + 1):
        if stop < len(widths) and (
            (widths[start] == widths[stop] == 0)
            or (widths[stop] > 0 and widths[start] > 0
                and abs(widths[start] - widths[stop]) <= BAR_TOLERANCE_PX)
        ):
            continue
        if widths[start]:
            span = frame_span(start, stop, times, video_end)
            if stop - start >= 3 and span["duration_s"] >= BAR_MIN_S:
                ranges.append({**span, "width_px": int(round(np.median(widths[start:stop])))})
        start = stop
    return ranges


def analyze(video: Path, expected_brand: str | None = None) -> dict:
    picture, sound, (width, height) = probe(video)
    video_duration = stream_duration(video, picture)
    audio_duration = stream_duration(video, sound) if sound else None
    times, blanks, lumas, borders, zones = scan_video(video, picture["index"], (width, height))
    avg_rate = as_fraction(picture.get("avg_frame_rate"))
    fps_source = "avg_frame_rate"
    if not avg_rate or avg_rate <= 0:
        if video_duration:
            avg_rate = Fraction(len(times), 1) / Fraction(str(video_duration))
            fps_source = "decoded_frames / video_duration_s"
        else:
            avg_rate = as_fraction(picture.get("r_frame_rate"))
            fps_source = "r_frame_rate"
    fps = float(avg_rate) if avg_rate and avg_rate > 0 else None
    video_end = times[0] + video_duration if video_duration else times[-1]
    if video_end <= times[-1]:
        tail = times[-1] - times[-2] if len(times) > 1 else 0.0
        video_end = times[-1] + (tail or (1 / fps if fps else 0.0))

    blank_ranges, flashes = blank_events(blanks, lumas, times, video_end)
    bars = {
        side: bar_ranges(widths, times, video_end)
        for side, widths in zip(SIDES, zip(*borders, strict=True), strict=True)
    }
    return {
        "schema_version": 6,
        "video_path": str(video),
        "filename_check": validate_final_filename(video, expected_brand=expected_brand),
        "folder_placement": check_folder_placement(video, width, height),
        "width": width,
        "height": height,
        "fps": fps,
        "fps_ratio": f"{avg_rate.numerator}/{avg_rate.denominator}" if fps else None,
        "fps_source": fps_source if fps else None,
        "decoded_frames": len(times),
        "video_duration_s": video_duration,
        "audio_duration_s": audio_duration,
        "av_delta_s": (
            round(abs(audio_duration - video_duration), 9)
            if video_duration is not None and audio_duration is not None else None
        ),
        "audio": measure_loudness(video, sound),
        "letterbox": {"present": bool(bars["top"] or bars["bottom"]), "top": bars["top"], "bottom": bars["bottom"]},
        "pillarbox": {"present": bool(bars["left"] or bars["right"]), "left": bars["left"], "right": bars["right"]},
        "blank_frame_ranges": blank_ranges,
        "boundary_flash_frames": [
            index for event in flashes for index in range(event["start_frame"], event["end_frame"] + 1)
        ],
        "boundary_flash_events": flashes,
        "safe_zone_9x16": {
            "applicable": bool(zones),
            "zones": {name: zone.report(times) for name, zone in zones.items()},
        },
    }


def extract_qc_flags(report: dict) -> list[str]:
    flags: list[str] = []
    fn_check = report.get("filename_check") or {}
    if not fn_check.get("valid", True):
        flags.append("FILENAME_INVALID")
    placement = report.get("folder_placement") or {}
    if placement and not placement.get("ngang_rule_ok", True):
        flags.append(placement.get("issue") or "NGANG_PLACEMENT_ERROR")

    flashes = report.get("boundary_flash_events") or []
    flash_kinds = {ev.get("kind") for ev in flashes}
    if "black" in flash_kinds:
        flags.append("BOUNDARY_FLASH_BLACK")
    if "white" in flash_kinds:
        flags.append("BOUNDARY_FLASH_WHITE")

    blanks = report.get("blank_frame_ranges") or []
    blank_kinds = {ev.get("kind") for ev in blanks}
    if "black" in blank_kinds:
        flags.append("BLANK_FRAMES_BLACK")
    if "white" in blank_kinds:
        flags.append("BLANK_FRAMES_WHITE")

    if (report.get("letterbox") or {}).get("present"):
        flags.append("LETTERBOX_BARS")
    if (report.get("pillarbox") or {}).get("present"):
        flags.append("PILLARBOX_BARS")

    audio_status = (report.get("audio") or {}).get("status")
    if audio_status in ("no_audio", "silent"):
        flags.append(f"AUDIO_{audio_status.upper()}")

    av_delta = report.get("av_delta_s")
    if av_delta is not None and av_delta > AV_SYNC_MAX_DELTA_S:
        flags.append("AV_SYNC_DRIFT_GT_120MS")
    return flags


def discover_batch_videos(batch_dir: Path, recursive: bool = True) -> list[Path]:
    iterator = batch_dir.rglob("*") if recursive else batch_dir.iterdir()
    seen: set[Path] = set()
    videos: list[Path] = []
    for candidate in iterator:
        if not candidate.is_file():
            continue
        if candidate.name.startswith("."):
            continue
        if candidate.suffix.lower() != ".mp4":
            continue
        resolved = candidate.resolve()
        if resolved not in seen:
            seen.add(resolved)
            videos.append(resolved)
    videos.sort(key=lambda p: str(p.relative_to(batch_dir.resolve())).casefold())
    return videos


def analyze_batch(
    batch_dir: Path,
    expected_brand: str | None = None,
    recursive: bool = True,
    workers: int = 2,
    per_video_out_dir: Path | None = None,
    analyzer_fn=None,
) -> dict:
    resolved_dir = batch_dir.resolve()
    videos = discover_batch_videos(resolved_dir, recursive=recursive)
    if not videos:
        raise ValueError(f"Không tìm thấy tệp .mp4 nào trong thư mục: {resolved_dir}")

    run_one = analyzer_fn or (lambda p: analyze(p, expected_brand=expected_brand))
    worker_count = max(1, min(8, workers, len(videos)))

    ordered_reports: list[tuple[Path, dict | None, str | None]] = []
    if worker_count == 1 or len(videos) == 1:
        for video in videos:
            try:
                ordered_reports.append((video, run_one(video), None))
            except Exception as exc:
                ordered_reports.append((video, None, str(exc)))
    else:
        with ThreadPoolExecutor(max_workers=worker_count) as pool:
            futures = {pool.submit(run_one, video): video for video in videos}
            by_path: dict[Path, tuple[dict | None, str | None]] = {}
            for future, video in futures.items():
                try:
                    by_path[video] = (future.result(), None)
                except Exception as exc:
                    by_path[video] = (None, str(exc))
            for video in videos:
                rep, err = by_path[video]
                ordered_reports.append((video, rep, err))

    if per_video_out_dir is not None:
        per_video_out_dir.mkdir(parents=True, exist_ok=True)

    results: list[dict] = []
    errors: list[dict] = []
    filename_valid_count = 0
    filename_invalid_count = 0
    videos_with_flashes = 0
    videos_with_blanks = 0
    videos_with_bars = 0
    videos_with_ngang_err = 0
    videos_clean_count = 0

    for video, report, err in ordered_reports:
        rel_path = str(video.relative_to(resolved_dir))
        if err is not None or report is None:
            errors.append({"video_path": str(video), "relative_path": rel_path, "error": err or "Unknown error"})
            continue

        flags = extract_qc_flags(report)
        fn_check = report.get("filename_check") or {}
        placement = report.get("folder_placement") or {}
        audio = report.get("audio") or {}
        has_flashes = bool(report.get("boundary_flash_events"))
        has_blanks = bool(report.get("blank_frame_ranges"))
        has_bars = bool((report.get("letterbox") or {}).get("present") or (report.get("pillarbox") or {}).get("present"))

        if fn_check.get("valid", True):
            filename_valid_count += 1
        else:
            filename_invalid_count += 1
        if has_flashes:
            videos_with_flashes += 1
        if has_blanks:
            videos_with_blanks += 1
        if has_bars:
            videos_with_bars += 1
        if not placement.get("ngang_rule_ok", True):
            videos_with_ngang_err += 1
        if not flags:
            videos_clean_count += 1

        per_file_json_path: str | None = None
        if per_video_out_dir is not None:
            safe_rel = rel_path.replace("\\", "__").replace("/", "__")
            target_json = per_video_out_dir / f"{Path(safe_rel).stem}.forensic_qc.json"
            write_report(target_json, json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2) + "\n")
            per_file_json_path = str(target_json)

        results.append({
            "video_path": str(video),
            "relative_path": rel_path,
            "filename": video.name,
            "filename_valid": bool(fn_check.get("valid", False)),
            "filename_issues": fn_check.get("issues", []),
            "suggested_filename": fn_check.get("suggested_filename"),
            "orientation": placement.get("orientation"),
            "ngang_rule_ok": bool(placement.get("ngang_rule_ok", True)),
            "width": report.get("width"),
            "height": report.get("height"),
            "fps": report.get("fps"),
            "video_duration_s": report.get("video_duration_s"),
            "av_delta_s": report.get("av_delta_s"),
            "audio_status": audio.get("status"),
            "integrated_lufs": audio.get("integrated_lufs"),
            "true_peak_dbtp": audio.get("true_peak_dbtp"),
            "blank_frame_ranges_count": len(report.get("blank_frame_ranges") or []),
            "boundary_flash_count": len(report.get("boundary_flash_frames") or []),
            "letterbox_present": bool((report.get("letterbox") or {}).get("present")),
            "pillarbox_present": bool((report.get("pillarbox") or {}).get("present")),
            "flags": flags,
            "per_video_report_json": per_file_json_path,
            "report": report,
        })

    return {
        "schema_version": 7,
        "mode": "batch_dir",
        "batch_dir": str(resolved_dir),
        "scanned_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "expected_brand": resolve_brand_prefix(expected_brand),
        "recursive": recursive,
        "total_videos": len(videos),
        "analyzed_ok": len(results),
        "failed_count": len(errors),
        "summary": {
            "filename_valid_count": filename_valid_count,
            "filename_invalid_count": filename_invalid_count,
            "videos_with_boundary_flashes": videos_with_flashes,
            "videos_with_blank_frames": videos_with_blanks,
            "videos_with_bars": videos_with_bars,
            "videos_with_ngang_mismatch": videos_with_ngang_err,
            "videos_clean_zero_flags": videos_clean_count,
        },
        "results": results,
        "errors": errors,
    }


def write_report(output: Path, payload: str) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=output.parent, suffix=".tmp", delete=False,
        ) as temporary:
            temporary_path = Path(temporary.name)
            temporary.write(payload)
        temporary_path.replace(output)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def self_test() -> None:
    gray = np.full((96, 120), 132, dtype=np.uint8)
    gray[:8] = gray[-6:] = 0
    gray[:, :10] = gray[:, -12:] = 0
    dark = cv2.inRange(gray, 0, BLACK_MAX)
    assert border_widths(dark) == (8, 6, 10, 12)
    assert blank_kind(gray, dark) is None
    assert border_widths(cv2.inRange(np.zeros_like(gray), 0, BLACK_MAX)) == (0, 0, 0, 0)
    assert blank_kind(np.zeros_like(gray), np.full_like(gray, 255)) == "black"
    assert blank_kind(np.full_like(gray, 255), np.zeros_like(gray)) == "white"
    assert blank_kind(np.full_like(gray, 230), np.zeros_like(gray)) is None
    times = [0.0, 0.04, 0.075, 0.10, 0.16, 0.20, 0.30, 0.40, 0.50]
    ranges, flashes = blank_events(
        [None, "black", "white", None, None, "black", "black", "black", None],
        [132, 0, 255, 132, 90, 0, 0, 0, 132], times, 0.54,
    )
    assert [event["start_frame"] for event in ranges] == [1, 2, 5]
    assert [event["start_frame"] for event in flashes] == [1, 2]
    assert not blank_events([None, "black", None], [24, 16, 24], [0, 0.04, 0.08], 0.12)[1]
    assert bar_ranges((0, 8, 9, 8, 0), [0, 0.10, 0.20, 0.30, 0.40], 0.50)[0]["width_px"] == 8
    assert not bar_ranges((8, 8, 8), [0, 0.04, 0.08], 0.12)

    canvas = np.full((1920, 1080), 120, dtype=np.uint8)
    monitors = {name: ZoneEdges(box) for name, box in ZONES.items()}
    for monitor in monitors.values():
        monitor.update(canvas)
    canvas[890:920, 890:935] = 250
    for name, monitor in monitors.items():
        monitor.update(canvas)
        result = monitor.report([0, 0.04])
        assert (result["edge_density"]["max"] > 0) == (name == "lower_right")
        assert (result["edge_change_density"]["max"] > 0) == (name == "lower_right")
    assert monitors["lower_right"].report([0, 0.04])["edge_change_density"]["peak_frame"] == 1

    log = [
        b"[Parsed_showinfo_1 @ addr] config in time_base: 1/90000, frame_rate: 30000/1001",
        b"[Parsed_showinfo_1 @ addr] n:  0 pts: -1000 pts_time:-0.0111 fmt:gray s:120x96",
        b"[Parsed_showinfo_1 @ addr] n:  1 pts:  3599 pts_time:0.0399 fmt:gray s:120x96",
    ]
    assert frame_times(log, (120, 96)) == [-1000 / 90000, 3599 / 90000]
    assert as_fraction("30000/1001") == Fraction(30000, 1001) and as_fraction("0/0") is None
    summary = "I: -99 LUFS\nSummary:\n  Integrated loudness:\n    I: -14.0 LUFS\n  True peak:\n    Peak: -1.2 dBFS\n"
    assert parse_loudness(summary) == {"status": "measured", "integrated_lufs": -14.0, "true_peak_dbtp": -1.2}
    assert parse_loudness(summary.replace("-1.2", "-inf"))["true_peak_dbtp"] is None

    # Kiểm thử validate_final_filename (<YYMMDD> <Brand> <tên tiếng Việt có dấu> final.mp4)
    assert validate_final_filename(Path("261128 HTPM 5 sản phẩm tuổi 25 final.mp4"))["valid"] is True
    assert validate_final_filename(Path("261128 Việt Hàn tầm soát sức khỏe tổng quát final.mp4"), expected_brand="Việt Hàn")["valid"] is True
    assert validate_final_filename(Path("261128 Salon phục hồi tóc chuẩn 5 sao final.mp4"))["valid"] is True
    assert validate_final_filename(Path("261128 Feel Chicken gà rán giòn tan final.mp4"))["valid"] is True

    bad_underscore = validate_final_filename(Path("HTPM_5_SAN_PHAM_FINAL.mp4"))
    assert bad_underscore["valid"] is False
    bad_date = validate_final_filename(Path("261345 HTPM sai ngày lịch final.mp4"))
    assert bad_date["valid"] is False
    bad_ascii = validate_final_filename(Path("261128 HTPM 5 san pham tuoi 25 final.mp4"))
    assert bad_ascii["valid"] is False and any(i["code"] == "FILENAME_NO_VIETNAMESE_DIACRITICS" for i in bad_ascii["issues"])
    bad_caps = validate_final_filename(Path("261128 HTPM NGỌC LONG HOÀN final.mp4"))
    assert bad_caps["valid"] is False and any(i["code"] == "FILENAME_ALL_CAPS_TITLE" for i in bad_caps["issues"])

    # Kiểm thử phân luồng thư mục Ngang\ & chế độ --batch-dir trên thư mục tạm
    with tempfile.TemporaryDirectory() as tmpdir:
        root = Path(tmpdir)
        ngang = root / "Ngang"
        ngang.mkdir()
        v1 = root / "261128 HTPM 5 sản phẩm tuổi 25 final.mp4"
        v2 = ngang / "261128 HTPM hành trình chăm sóc sức khỏe final.mp4"
        v3 = root / "HTPM_BAD_NAME_FINAL.mp4"
        for p in (v1, v2, v3):
            p.write_bytes(b"")

        found_all = discover_batch_videos(root, recursive=True)
        assert len(found_all) == 3
        found_top = discover_batch_videos(root, recursive=False)
        assert len(found_top) == 2

        def fake_analyzer(p: Path) -> dict:
            is_horiz = p.parent.name == "Ngang"
            w, h = (1920, 1080) if is_horiz else (1080, 1920)
            has_flash = p.name.startswith("HTPM_BAD")
            return {
                "schema_version": 6,
                "video_path": str(p),
                "filename_check": validate_final_filename(p, expected_brand="HTPM"),
                "folder_placement": check_folder_placement(p, w, h),
                "width": w,
                "height": h,
                "fps": 30.0,
                "video_duration_s": 30.0,
                "av_delta_s": 0.01,
                "audio": {"status": "measured", "integrated_lufs": -14.0, "true_peak_dbtp": -1.2},
                "letterbox": {"present": False, "top": [], "bottom": []},
                "pillarbox": {"present": False, "left": [], "right": []},
                "blank_frame_ranges": [{"kind": "black", "start_frame": 5, "end_frame": 5, "duration_s": 0.033}] if has_flash else [],
                "boundary_flash_frames": [5] if has_flash else [],
                "boundary_flash_events": [{"kind": "black", "start_frame": 5, "end_frame": 5, "duration_s": 0.033}] if has_flash else [],
            }

        out_per_file = root / "qc_out"
        batch_rep = analyze_batch(
            root, expected_brand="HTPM", recursive=True, workers=2,
            per_video_out_dir=out_per_file, analyzer_fn=fake_analyzer,
        )
        assert batch_rep["total_videos"] == 3
        assert batch_rep["analyzed_ok"] == 3
        assert batch_rep["summary"]["filename_valid_count"] == 2
        assert batch_rep["summary"]["filename_invalid_count"] == 1
        assert batch_rep["summary"]["videos_with_boundary_flashes"] == 1
        assert batch_rep["summary"]["videos_clean_zero_flags"] == 2
        assert len(list(out_per_file.glob("*.forensic_qc.json"))) == 3

    print("SELF_TEST_OK")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--video", type=Path, help="Tệp MP4 cần kiểm duyệt.")
    source.add_argument("--batch-dir", type=Path, help="Thư mục chứa 5–10+ video Final cần quét hàng loạt trong 1 lệnh.")
    source.add_argument("--self-test", action="store_true", help="Kiểm tra bằng mảng NumPy giả lập và batch/filename test.")
    parser.add_argument("--json-out", type=Path, help="Tệp UTF-8 nhận báo cáo JSON. Mặc định in ra stdout.")
    parser.add_argument("--out-dir", type=Path, help="Thư mục lưu báo cáo JSON lẻ cho từng video khi chạy --batch-dir.")
    parser.add_argument("--brand", type=str, default=None, help="Mã thương hiệu kỳ vọng (HTPM, AVPM, Việt Hàn, Salon, BĐS...) để kiểm chuẩn tên file.")
    parser.add_argument("--no-recursive", action="store_true", help="Chỉ quét lớp thư mục đầu tiên trong --batch-dir (không quét Ngang\\).")
    parser.add_argument("--workers", type=int, default=min(4, max(1, os.cpu_count() or 2)), help="Số luồng song song khi chạy --batch-dir (mặc định 2–4).")
    parser.add_argument("--strict", action="store_true", help="Trả mã thoát 2 nếu phát hiện lỗi tên file, nháy frame, frame đen, viền thừa hoặc sai Ngang\\.")
    args = parser.parse_args()

    if args.self_test:
        if args.json_out or args.out_dir:
            parser.error("--json-out / --out-dir không dùng cùng --self-test.")
        self_test()
        return 0

    if args.batch_dir:
        try:
            batch_dir = args.batch_dir.resolve(strict=True)
            if not batch_dir.is_dir():
                raise ValueError(f"Đường dẫn --batch-dir không phải thư mục: {batch_dir}")
            report = analyze_batch(
                batch_dir=batch_dir,
                expected_brand=args.brand,
                recursive=not args.no_recursive,
                workers=args.workers,
                per_video_out_dir=args.out_dir.resolve() if args.out_dir else None,
            )
            payload = json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
            if args.json_out:
                write_report(args.json_out.resolve(), payload)
                s = report["summary"]
                print(
                    f"BATCH_QC_DONE dir={batch_dir} total={report['total_videos']} "
                    f"ok={report['analyzed_ok']} err={report['failed_count']} "
                    f"clean={s['videos_clean_zero_flags']} bad_name={s['filename_invalid_count']} "
                    f"flashes={s['videos_with_boundary_flashes']} blanks={s['videos_with_blank_frames']} "
                    f"json={args.json_out.resolve()}"
                )
            else:
                sys.stdout.write(payload)
            if report["failed_count"] > 0:
                return 1
            if args.strict and report["summary"]["videos_clean_zero_flags"] < report["analyzed_ok"]:
                return 2
            return 0
        except (OSError, ValueError, RuntimeError, cv2.error) as error:
            print(f"FORENSIC_QC_ERROR: {error}", file=sys.stderr)
            return 1

    try:
        video = args.video.resolve(strict=True)
        if not video.is_file():
            raise ValueError(f"Đường dẫn video không phải tệp: {video}")
        if args.json_out and args.json_out.exists() and args.json_out.samefile(video):
            raise ValueError("--json-out trùng tệp video.")
        report = analyze(video, expected_brand=args.brand)
        payload = json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
        if args.json_out:
            write_report(args.json_out, payload)
        else:
            sys.stdout.write(payload)
        if args.strict and extract_qc_flags(report):
            return 2
    except (OSError, ValueError, RuntimeError, cv2.error) as error:
        print(f"FORENSIC_QC_ERROR: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
