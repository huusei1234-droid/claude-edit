#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
batch_asset_naming_and_checksum_router.py — V18 Batch Asset Naming, SHA-256 Dedup & SSD Router
==============================================================================================
Công cụ V18 cho skill `infinite-canvas-parallel-studio`:
  - Định tuyến & chuẩn hóa tên toàn bộ tài sản tải về/xuất ra từ:
      * Ảnh tham chiếu ChatGPT Plus · Dự án HTPM (`g-p-6b093335deb88191accc76e34088233f`, 3 tab //)
      * Ảnh tách nền sản phẩm thật `SP_*_CUTOUT.png` (khóa cứng chống hộp giả)
      * Ảnh dự phòng (Gemini Image / Flow Nano Banana Pro / Muse)
      * Video clip Gemini Web Pro (`u/0..u/9`)
      * Video clip Google Flow chế độ `Thành phần` (`videoMode: "reference"`, <= 3 Ingredients)
      * Video clip dự phòng Muse (`muse::muse-video`)
  - Khử trùng lặp bằng hàm băm mật mã SHA-256 (`hashlib.sha256`), ngăn trùng file tốn dung lượng
    và phát hiện va chạm sai khung hình (`9:16` vs `16:9`) hoặc sai mã SKU.
  - Tự động phân tách kho video trên SSD cục bộ thành 2 kho độc lập:
      * `02_Videos/9x16/` (`1080x1920`, video dọc)
      * `02_Videos/Ngang_16x9/` (`1920x1080`, video ngang)
  - Cổng tiền kiểm quy chuẩn Studio tích hợp:
      * Ép staging trên SSD cục bộ (chặn đường dẫn ổ mạng Google Drive `Z:\`).
      * Khóa `SP_*_CUTOUT.png` cho mọi cảnh có sản phẩm (`has_product=True`).
      * Khóa `0% Bling` cho An Vượng Pharma (`AVPM`).
      * Kiểm tra 5 Vùng Đen Cấm `9:16` (`X=54..884, Y=250..1545`; nửa trên `X<=1024`).
      * Kiểm chuẩn & sinh đường dẫn giao bản Final `<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4`
        (bản ngang bắt buộc trong thư mục con `Ngang\`).
      * Gom sẵn `canvas_cleanup_node_ids` cho `cleanup_exported_canvas_nodes()`.

Python 3.11 thuần thư viện chuẩn, UTF-8, 0% taskkill.
Exit codes: 0 = hợp lệ hoàn toàn, 2 = đã xuất manifest nhưng có item bị chặn/vi phạm, 1 = lỗi CLI/đầu vào.
"""

from __future__ import annotations

import argparse
import contextlib
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import unicodedata
from typing import Any


for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Studio V18 Constants & Hard Rules
# ---------------------------------------------------------------------------

SCHEMA_VERSION = "infinite-canvas-parallel-studio/v18-asset-router-manifest@1"

HTPM_PROJECT_ID = "g-p-6b093335deb88191accc76e34088233f"
HTPM_PROJECT_URL = f"https://chatgpt.com/g/{HTPM_PROJECT_ID}/project"
MAX_FLOW_INGREDIENTS = 3
HASH_CHUNK_BYTES = 65536

GEMINI_VALID_PROFILES: frozenset[str] = frozenset(f"u/{i}" for i in range(10))

IMAGE_EXTS: frozenset[str] = frozenset({".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"})
VIDEO_EXTS: frozenset[str] = frozenset({".mp4", ".mov", ".mkv", ".webm", ".m4v"})

SHA256_RE = re.compile(r"^[0-9a-f]{64}$", re.IGNORECASE)
SKU_CUTOUT_NAME_RE = re.compile(r"^SP_[A-Z0-9][A-Z0-9_-]*_CUTOUT\.png$", re.IGNORECASE)
GEMINI_PROFILE_RE = re.compile(r"(?:gemini[-_/]*)?u/?(-?\d+)", re.IGNORECASE)
CHATGPT_PROJECT_RE = re.compile(r"/g/(g-p-[a-z0-9-]+)", re.IGNORECASE)
TAB_NUM_RE = re.compile(r"(?:tab[-_]?|worker[-_]?)(\d+)", re.IGNORECASE)

# Non-SSD / Google Drive cloud path patterns forbidden for intermediate staging
CLOUD_STAGING_RE = re.compile(
    r"^(?:[Zz]:[\\/]|\\\\.*google|.*(?:drive của tôi|drive cua toi|máy tính khác|may tinh khac|\.shortcut-targets-by-id))",
    re.IGNORECASE,
)

# AVPM (An Vượng Pharma) brand & 0% Bling detection
AVPM_BRAND_RE = re.compile(r"(?:^|[\s_-])(?:avpm|an[\s_-]*v[ưu][ơo]ng)(?:$|[\s_-])", re.IGNORECASE)
BLING_EFFECT_RE = re.compile(
    r"(?:bling|gold[\s_-]*glitter|glitter|kim[\s_-]*tuy[ếe]n|l[ấa]p[\s_-]*l[áa]nh[\s_-]*v[àa]ng|"
    r"part[íi]culas[\s_-]*douradas|sparkle[\s_-]*bling|sao[\s_-]*bling|b[ụu]i[\s_-]*v[àa]ng[\s_-]*bling|"
    r"gold[\s_-]*sparkle|diamond[\s_-]*bling)",
    re.IGNORECASE,
)

# 5 Forbidden Black Zones for Vertical 9:16 (1080x1920 TikTok x Reels Safe Zone)
SAFE_9X16_W = 1080
SAFE_9X16_H = 1920
SAFE_9X16_TOP_MIN_Y = 250       # Top black zone: Y = 0..248
SAFE_9X16_BOTTOM_MAX_Y = 1545   # Bottom black zone: Y = 1548..1920
SAFE_9X16_LEFT_MIN_X = 54       # Left black zone: X = 0..52
SAFE_9X16_RIGHT_UPPER_MAX_X = 1024  # Right upper (Y < 860): X = 1026..1080
SAFE_9X16_RIGHT_LOWER_MAX_X = 884   # Right lower action column (Y >= 860): X = 886..1080
SAFE_9X16_LOWER_SPLIT_Y = 860

# Final delivery naming: <YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4
FINAL_NAME_RE = re.compile(r"^(\d{2})(\d{2})(\d{2})\s+(.+?)\s+final\.mp4$")

# Directory layout constants under <ssd_staging_dir>/<project_slug>/
DIR_LOCKED_SKU = "00_Locked_SKU_Cutouts"
DIR_REF_CHATGPT_HTPM = str(Path("01_Ref_Images") / "ChatGPT_HTPM")
DIR_REF_FALLBACK = str(Path("01_Ref_Images") / "Fallback_Images")
DIR_VIDEOS_9X16 = str(Path("02_Videos") / "9x16")
DIR_VIDEOS_16X9 = str(Path("02_Videos") / "Ngang_16x9")
DIR_FINAL_STAGING = "03_Final_Staging"
DIR_FINAL_NGANG = str(Path("03_Final_Staging") / "Ngang")
DIR_QUARANTINE = "99_Quarantine"


class RouterInputError(Exception):
    """Raised on invalid CLI arguments or unreadable input JSON."""


# ---------------------------------------------------------------------------
# Pure Utility Helpers
# ---------------------------------------------------------------------------


def _norm_str(val: Any) -> str:
    return str(val or "").strip()


def _as_dict(val: Any) -> dict[str, Any]:
    return val if isinstance(val, dict) else {}


def _as_list(val: Any) -> list[Any]:
    return val if isinstance(val, list) else []


def _to_int(val: Any) -> int | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return int(val)
    s = str(val).strip()
    if re.fullmatch(r"-?\d+", s):
        return int(s)
    return None


def _strip_accents(text: str) -> str:
    # Handle Vietnamese Đ/đ specifically before NFKD decomposition
    text = text.replace("Đ", "D").replace("đ", "d")
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def sanitize_slug(slug: str) -> str:
    """Produce a safe single-segment SSD folder slug without path traversal."""
    raw = _norm_str(slug)
    if not raw:
        raise RouterInputError("--project-slug không được để trống")
    if ".." in raw or "/" in raw or "\\" in raw or ":" in raw:
        raise RouterInputError(f"--project-slug chứa ký tự đường dẫn không hợp lệ: {raw!r}")
    ascii_s = _strip_accents(raw).lower()
    clean = re.sub(r"[^a-z0-9_-]+", "_", ascii_s).strip("_-")
    if not clean:
        raise RouterInputError(f"--project-slug không hợp lệ sau khi chuẩn hóa: {raw!r}")
    return clean[:80]


def sanitize_token(text: str, fallback: str = "item", max_len: int = 32) -> str:
    ascii_s = _strip_accents(_norm_str(text))
    clean = re.sub(r"[^A-Za-z0-9-]+", "_", ascii_s).strip("_-")
    return (clean[:max_len] or fallback)


def compute_file_sha256(path: Path) -> tuple[str, int]:
    """Compute SHA-256 hex digest and exact byte size of an existing file."""
    h = hashlib.sha256()
    total = 0
    with path.open("rb") as f:
        while True:
            chunk = f.read(HASH_CHUNK_BYTES)
            if not chunk:
                break
            h.update(chunk)
            total += len(chunk)
    return h.hexdigest().lower(), total


def is_cloud_non_ssd_path(path_str: str) -> bool:
    s = _norm_str(path_str)
    return bool(s and CLOUD_STAGING_RE.match(s))


def is_avpm_brand(brand: str, project_slug: str = "", item: dict[str, Any] | None = None) -> bool:
    candidates = [brand, project_slug]
    if item:
        candidates.extend([
            _norm_str(item.get("brand")),
            _norm_str(item.get("client")),
            _norm_str(item.get("campaign")),
        ])
    return any(bool(AVPM_BRAND_RE.search(c)) for c in candidates if c)


def is_valid_sku_cutout_filename(name_or_path: str) -> bool:
    base = Path(_norm_str(name_or_path)).name
    return bool(base and SKU_CUTOUT_NAME_RE.match(base))


def normalize_sku_cutout_filename(name_or_path: str) -> str:
    base = Path(_norm_str(name_or_path)).name
    stem = Path(base).stem.upper()
    return f"{stem}.png"


# ---------------------------------------------------------------------------
# Validators: Aspect Ratio, 9:16 Safe Zone, AVPM 0% Bling, Final Filenames
# ---------------------------------------------------------------------------


def detect_aspect_bucket(item: dict[str, Any]) -> tuple[str | None, list[str]]:
    """
    Determine canonical aspect bucket: '9x16' or 'Ngang_16x9'.
    Returns (bucket_or_None, error_codes).
    """
    errs: list[str] = []
    raw_aspect = _norm_str(item.get("aspect") or item.get("aspect_ratio") or item.get("orientation")).lower()
    w = _to_int(item.get("width"))
    h = _to_int(item.get("height"))
    src_name = Path(_norm_str(item.get("source_path") or item.get("path") or item.get("filename"))).name.lower()
    subdir_hint = _norm_str(item.get("out_subdir") or item.get("subdir")).lower()

    aspect_from_tag: str | None = None
    if raw_aspect in {"9:16", "9x16", "vertical", "portrait", "doc", "dọc", "shorts", "reels"}:
        aspect_from_tag = "9x16"
    elif raw_aspect in {"16:9", "16x9", "horizontal", "landscape", "ngang", "ngang_16x9"}:
        aspect_from_tag = "Ngang_16x9"
    elif raw_aspect:
        errs.append(f"UNSUPPORTED_ASPECT_TAG({raw_aspect})")

    aspect_from_dim: str | None = None
    if w is not None and h is not None:
        if w <= 0 or h <= 0:
            errs.append(f"INVALID_DIMENSIONS({w}x{h})")
        else:
            ratio = w / h
            if 0.50 <= ratio <= 0.62:  # ~9/16 = 0.5625
                aspect_from_dim = "9x16"
            elif 1.65 <= ratio <= 1.90:  # ~16/9 = 1.7778
                aspect_from_dim = "Ngang_16x9"
            else:
                errs.append(f"UNSUPPORTED_DIMENSION_RATIO({w}x{h})")

    if aspect_from_tag and aspect_from_dim and aspect_from_tag != aspect_from_dim:
        errs.append(f"ASPECT_DIMENSION_MISMATCH(tag={aspect_from_tag},dim={w}x{h})")
        return None, errs

    if aspect_from_dim:
        return aspect_from_dim, errs
    if aspect_from_tag:
        return aspect_from_tag, errs

    # Fallback inference from filename or subdir hint
    if "ngang" in subdir_hint or "16x9" in src_name or "16_9" in src_name or "_ngang" in src_name:
        return "Ngang_16x9", errs
    if "9x16" in src_name or "9_16" in src_name or "_doc" in src_name:
        return "9x16", errs

    return None, errs


def validate_safe_zone_9x16_boxes(boxes: list[Any]) -> list[dict[str, Any]]:
    """
    Validate overlay/text/UI bounding boxes against the 5 Forbidden Black Zones
    of vertical 9:16 (1080x1920):
      1. Top: Y = 0..248 -> requires y1 >= 250
      2. Bottom: Y = 1548..1920 -> requires y2 <= 1545
      3. Left: X = 0..52 -> requires x1 >= 54
      4. Right Upper (Y < 860): X = 1026..1080 -> requires x2 <= 1024
      5. Right Lower Action Column (Y >= 860): X = 886..1080 -> requires x2 <= 884
    """
    violations: list[dict[str, Any]] = []
    for idx, raw_box in enumerate(boxes):
        if not isinstance(raw_box, dict):
            violations.append({
                "index": idx,
                "label": f"box_{idx}",
                "zones": ["MALFORMED_SAFE_ZONE_BOX"],
            })
            continue
        label = _norm_str(raw_box.get("label") or raw_box.get("name") or f"box_{idx + 1}")
        x1 = _to_int(raw_box.get("x1") if "x1" in raw_box else raw_box.get("x"))
        y1 = _to_int(raw_box.get("y1") if "y1" in raw_box else raw_box.get("y"))
        if "x2" in raw_box:
            x2 = _to_int(raw_box.get("x2"))
        else:
            bw = _to_int(raw_box.get("w") if "w" in raw_box else raw_box.get("width"))
            x2 = (x1 + bw) if (x1 is not None and bw is not None) else None
        if "y2" in raw_box:
            y2 = _to_int(raw_box.get("y2"))
        else:
            bh = _to_int(raw_box.get("h") if "h" in raw_box else raw_box.get("height"))
            y2 = (y1 + bh) if (y1 is not None and bh is not None) else None

        if x1 is None or y1 is None or x2 is None or y2 is None or x2 <= x1 or y2 <= y1:
            violations.append({
                "index": idx,
                "label": label,
                "zones": ["INVALID_BOX_COORDINATES"],
            })
            continue

        hit_zones: list[str] = []
        if y1 < SAFE_9X16_TOP_MIN_Y:
            hit_zones.append(f"ZONE1_TOP_FORBIDDEN(y1={y1}<{SAFE_9X16_TOP_MIN_Y})")
        if y2 > SAFE_9X16_BOTTOM_MAX_Y:
            hit_zones.append(f"ZONE2_BOTTOM_FORBIDDEN(y2={y2}>{SAFE_9X16_BOTTOM_MAX_Y})")
        if x1 < SAFE_9X16_LEFT_MIN_X:
            hit_zones.append(f"ZONE3_LEFT_FORBIDDEN(x1={x1}<{SAFE_9X16_LEFT_MIN_X})")
        if y1 < SAFE_9X16_LOWER_SPLIT_Y and x2 > SAFE_9X16_RIGHT_UPPER_MAX_X:
            hit_zones.append(f"ZONE4_RIGHT_UPPER_FORBIDDEN(x2={x2}>{SAFE_9X16_RIGHT_UPPER_MAX_X})")
        if y2 > SAFE_9X16_LOWER_SPLIT_Y and x2 > SAFE_9X16_RIGHT_LOWER_MAX_X:
            hit_zones.append(f"ZONE5_RIGHT_LOWER_ACTION_COLUMN(x2={x2}>{SAFE_9X16_RIGHT_LOWER_MAX_X})")

        if hit_zones:
            violations.append({
                "index": idx,
                "label": label,
                "box": {"x1": x1, "y1": y1, "x2": x2, "y2": y2},
                "zones": hit_zones,
            })
    return violations


def detect_avpm_bling_hits(item: dict[str, Any]) -> list[str]:
    """Return all matched bling keywords/tags on an asset item."""
    fields_to_scan: list[str] = []
    for k in ("prompt", "style", "effect", "preset", "overlay", "filename", "source_path", "title", "notes"):
        v = _norm_str(item.get(k))
        if v:
            fields_to_scan.append(v)
    for list_key in ("effects", "overlays", "style_tags", "tags"):
        for entry in _as_list(item.get(list_key)):
            s = _norm_str(entry)
            if s:
                fields_to_scan.append(s)
    if item.get("enable_bling") is True or item.get("bling") is True:
        fields_to_scan.append("bling")

    hits: list[str] = []
    for text in fields_to_scan:
        for m in BLING_EFFECT_RE.finditer(text):
            tok = m.group(0).strip()
            if tok and tok.lower() not in {h.lower() for h in hits}:
                hits.append(tok)
    return hits


def validate_final_delivery_name(final_path: str, expected_aspect: str | None = None) -> list[str]:
    """
    Validate `<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4` and `Ngang\\` placement.
    """
    errs: list[str] = []
    raw = _norm_str(final_path)
    if not raw:
        return ["FINAL_DELIVERY_PATH_EMPTY"]

    p = Path(raw.replace("\\", "/"))
    name = p.name
    parent_parts = [part.lower() for part in p.parts[:-1]]
    in_ngang = "ngang" in parent_parts

    if "_" in name:
        errs.append("FINAL_NAME_CONTAINS_UNDERSCORE")
    m = FINAL_NAME_RE.match(name)
    if not m:
        errs.append("FINAL_NAME_INVALID_PATTERN")
    else:
        yy, mm, dd, mid = int(m.group(1)), int(m.group(2)), int(m.group(3)), m.group(4).strip()
        if not (1 <= mm <= 12 and 1 <= dd <= 31):
            errs.append(f"FINAL_NAME_INVALID_DATE({yy:02d}{mm:02d}{dd:02d})")
        words = [w for w in mid.split() if w]
        if len(words) < 2:
            errs.append("FINAL_NAME_MISSING_BRAND_OR_TITLE")
        else:
            title_part = " ".join(words[1:])
            letters = [c for c in title_part if c.isalpha()]
            if letters and all(c.isupper() for c in letters):
                errs.append("FINAL_NAME_ALL_UPPERCASE_TITLE")

    if expected_aspect == "Ngang_16x9" and not in_ngang:
        errs.append("FINAL_16X9_MUST_BE_IN_NGANG_SUBFOLDER")
    elif expected_aspect == "9x16" and in_ngang:
        errs.append("FINAL_9X16_MUST_NOT_BE_IN_NGANG_SUBFOLDER")

    return errs


def build_standard_final_delivery_paths(
    date_yymmdd: str,
    brand: str,
    title_vi: str,
) -> dict[str, str]:
    """Build standard Vietnamese Final delivery paths for both 9:16 (root) and 16:9 (Ngang\\)."""
    d = _norm_str(date_yymmdd) or datetime.now(timezone.utc).strftime("%y%m%d")
    if not re.fullmatch(r"\d{6}", d):
        raise RouterInputError(f"date_yymmdd phải gồm đúng 6 chữ số YYMMDD (nhận: {d!r})")
    b = re.sub(r"[_]+", " ", _norm_str(brand) or "Studio").strip()
    t = re.sub(r"[_]+", " ", _norm_str(title_vi) or "video hoàn thiện").strip()
    # Avoid ALL-CAPS title part
    letters = [c for c in t if c.isalpha()]
    if letters and all(c.isupper() for c in letters):
        t = t.lower()
    fname = f"{d} {b} {t} final.mp4"
    return {
        "9x16_filename": fname,
        "9x16_rel_path": fname,
        "16x9_filename": fname,
        "16x9_rel_path": f"Ngang\\{fname}",
    }


# ---------------------------------------------------------------------------
# Provider & Asset Classification
# ---------------------------------------------------------------------------


def _infer_media_type(item: dict[str, Any], ext: str) -> str:
    explicit = _norm_str(item.get("media_type") or item.get("type") or item.get("asset_type")).lower()
    role = _norm_str(item.get("role")).lower()
    name = Path(_norm_str(item.get("source_path") or item.get("path") or item.get("filename"))).name

    if explicit in {"sku_cutout", "cutout", "sku"} or role in {"sku_cutout", "sku"} or is_valid_sku_cutout_filename(name):
        return "sku_cutout"
    if explicit in {"image", "img", "ref_image", "photo"}:
        return "image"
    if explicit in {"video", "clip", "vid"}:
        return "video"
    if ext in VIDEO_EXTS:
        return "video"
    if ext in IMAGE_EXTS:
        return "image"
    return "unknown"


def _classify_provider(item: dict[str, Any], media_type: str) -> tuple[str, str, list[str], list[str]]:
    """
    Classify provider into:
      'sku_cutout' | 'chatgpt_htpm' | 'gemini_pro' | 'google_flow' | 'gemini_image' |
      'flow_image' | 'muse_image' | 'muse_video' | 'other'
    Returns (provider_code, account_tag, blocking_errors, warnings).
    """
    errs: list[str] = []
    warns: list[str] = []

    raw_prov = _norm_str(item.get("provider") or item.get("source") or item.get("engine")).lower()
    raw_acct = _norm_str(item.get("account") or item.get("profile") or item.get("worker") or item.get("queue"))
    proj_url = _norm_str(item.get("project_url") or item.get("url"))
    proj_id = _norm_str(item.get("project_id"))

    if media_type == "sku_cutout":
        return "sku_cutout", "locked_sku", errs, warns

    # ChatGPT Plus HTPM images
    if "chatgpt" in raw_prov or "htpm" in raw_prov or "chatgpt.com" in proj_url.lower():
        detected_pid = proj_id
        if not detected_pid and proj_url:
            m_pid = CHATGPT_PROJECT_RE.search(proj_url)
            if m_pid:
                detected_pid = m_pid.group(1)
        if detected_pid and detected_pid.lower() != HTPM_PROJECT_ID.lower():
            errs.append(f"CHATGPT_WRONG_PROJECT_ID({detected_pid})")
        if item.get("delete_conversation_after_download") is False or item.get("conversation_deleted") is False:
            warns.append("HTPM_TEMP_CHAT_NOT_DELETED")
        m_tab = TAB_NUM_RE.search(raw_acct)
        tab_tag = f"tab{m_tab.group(1)}" if m_tab else "tab1"
        return "chatgpt_htpm", tab_tag, errs, warns

    # Gemini Web Pro video (u/0..u/9)
    if (
        ("gemini" in raw_prov and media_type == "video")
        or ("gemini.google.com" in proj_url.lower() and media_type == "video")
        or (media_type == "video" and GEMINI_PROFILE_RE.search(raw_acct))
    ):
        probe = raw_acct or proj_url or raw_prov
        m_u = GEMINI_PROFILE_RE.search(probe)
        if not m_u:
            errs.append("GEMINI_MISSING_PROFILE_U0_U9")
            return "gemini_pro", "u_unknown", errs, warns
        u_idx = int(m_u.group(1))
        profile = f"u/{u_idx}"
        if profile not in GEMINI_VALID_PROFILES:
            errs.append(f"INVALID_GEMINI_PROFILE({profile})")
            return "gemini_pro", f"u{u_idx}", errs, warns
        return "gemini_pro", f"u{u_idx}", errs, warns

    # Google Flow video (Thành phần / reference mode)
    if ("flow" in raw_prov and media_type == "video") or "flow.google.com" in proj_url.lower():
        vmode = _norm_str(item.get("videoMode") or item.get("video_mode") or "reference").lower()
        if vmode not in {"reference", "ingredients", "thanh_phan", "thành phần"}:
            errs.append(f"FLOW_NON_REFERENCE_MODE({vmode})")
        ingredients = item.get("ingredients")
        if ingredients is not None:
            if not isinstance(ingredients, list):
                errs.append("INGREDIENTS_NOT_LIST")
            elif len(ingredients) > MAX_FLOW_INGREDIENTS:
                errs.append(f"TOO_MANY_INGREDIENTS({len(ingredients)}>{MAX_FLOW_INGREDIENTS})")
        acct_handle = raw_acct.split("@")[0] if "@" in raw_acct else raw_acct
        acct_tag = sanitize_token(acct_handle or "flow", fallback="flow", max_len=20).lower()
        return "google_flow", acct_tag, errs, warns

    # Fallback providers
    if "gemini" in raw_prov and media_type == "image":
        return "gemini_image", "gemini_img", errs, warns
    if "flow" in raw_prov and media_type == "image":
        return "flow_image", "flow_nano", errs, warns
    if "muse" in raw_prov:
        if media_type == "video":
            if not _as_list(item.get("referenceNodeIds") or item.get("ingredients")):
                warns.append("MUSE_VIDEO_MISSING_REFERENCE_NODES")
            return "muse_video", "muse", errs, warns
        return "muse_image", "muse", errs, warns

    return ("other_video" if media_type == "video" else "other_image"), sanitize_token(raw_prov or "src", max_len=16).lower(), errs, warns


# ---------------------------------------------------------------------------
# Core Router & SHA-256 Deduplicator
# ---------------------------------------------------------------------------


def route_and_deduplicate_batch(
    payload: dict[str, Any] | list[Any],
    project_slug: str,
    ssd_staging_dir: str,
    brand_override: str | None = None,
    date_yymmdd_override: str | None = None,
    execute_copy: bool = False,
) -> dict[str, Any]:
    """
    Validate, hash (SHA-256), deduplicate, partition (`9x16` vs `Ngang_16x9`),
    and build SSD routing manifest for a batch of AI-generated assets.
    """
    safe_slug = sanitize_slug(project_slug)
    raw_ssd = _norm_str(ssd_staging_dir)
    if not raw_ssd:
        raise RouterInputError("--ssd-staging-dir không được để trống")

    global_violations: list[dict[str, Any]] = []
    if is_cloud_non_ssd_path(raw_ssd):
        global_violations.append({
            "code": "NON_SSD_CLOUD_STAGING_PATH",
            "message": f"Đường dẫn staging '{raw_ssd}' nằm trên Google Drive/cloud; bắt buộc dùng SSD cục bộ (vd: C:\\AI\\full studio\\scratch).",
        })

    if isinstance(payload, list):
        meta: dict[str, Any] = {}
        raw_items = payload
    elif isinstance(payload, dict):
        meta = payload
        raw_items = payload.get("downloads")
        if raw_items is None:
            raw_items = payload.get("assets")
        if raw_items is None:
            raw_items = payload.get("items")
        if not isinstance(raw_items, list):
            raise RouterInputError("downloads-json phải chứa mảng 'downloads' (hoặc 'assets' / 'items')")
    else:
        raise RouterInputError("downloads-json phải là object hoặc mảng JSON")

    brand = _norm_str(brand_override or meta.get("brand") or "HTPM")
    date_yymmdd = _norm_str(date_yymmdd_override or meta.get("date_yymmdd")) or datetime.now(timezone.utc).strftime("%y%m%d")
    title_vi = _norm_str(meta.get("title_vi") or meta.get("project_title_vi") or safe_slug.replace("_", " "))
    avpm_mode = is_avpm_brand(brand, safe_slug)

    project_root = Path(raw_ssd) / safe_slug
    final_templates = build_standard_final_delivery_paths(date_yymmdd, brand, title_vi)

    # Validate explicit final_outputs if present in payload
    final_delivery_checks: list[dict[str, Any]] = []
    for f_entry in _as_list(meta.get("final_outputs")):
        if isinstance(f_entry, str):
            f_path, f_aspect = f_entry, None
        elif isinstance(f_entry, dict):
            f_path = _norm_str(f_entry.get("path") or f_entry.get("filename"))
            f_aspect, _ = detect_aspect_bucket(f_entry)
        else:
            continue
        f_errs = validate_final_delivery_name(f_path, expected_aspect=f_aspect)
        final_delivery_checks.append({
            "path": f_path,
            "aspect": f_aspect,
            "valid": len(f_errs) == 0,
            "errors": f_errs,
        })
        if f_errs:
            global_violations.append({
                "code": "INVALID_FINAL_DELIVERY_NAMING",
                "path": f_path,
                "errors": f_errs,
            })

    # Per-batch state trackers
    sha256_index: dict[str, dict[str, Any]] = {}
    sku_name_sha_map: dict[str, str] = {}
    routed: list[dict[str, Any]] = []
    deduplicated: list[dict[str, Any]] = []
    blocked: list[dict[str, Any]] = []
    warnings_list: list[dict[str, Any]] = []
    copy_actions: list[dict[str, Any]] = []
    canvas_cleanup_node_ids: list[str] = []
    seen_cleanup_nodes: set[str] = set()

    # Telemetry counters
    gemini_profile_counts: dict[str, int] = {}
    flow_account_counts: dict[str, int] = {}
    chatgpt_htpm_tab_counts: dict[str, int] = {}
    scene_video_aspects: dict[str, set[str]] = {}
    bytes_total_routed = 0
    bytes_saved_dedup = 0

    for idx, raw_item in enumerate(raw_items):
        if not isinstance(raw_item, dict):
            blocked.append({
                "asset_id": f"item_{idx + 1}",
                "errors": ["ITEM_NOT_OBJECT"],
            })
            continue

        asset_id = _norm_str(raw_item.get("asset_id") or raw_item.get("id") or raw_item.get("job_id") or f"A{idx + 1:03d}")
        scene_id = sanitize_token(_norm_str(raw_item.get("scene_id") or raw_item.get("scene") or asset_id), fallback=f"S{idx + 1:02d}", max_len=24)
        source_path_str = _norm_str(raw_item.get("source_path") or raw_item.get("path") or raw_item.get("file"))
        filename_raw = _norm_str(raw_item.get("filename")) or (Path(source_path_str).name if source_path_str else "")
        ext = Path(filename_raw).suffix.lower()

        item_errors: list[str] = []
        item_warnings: list[str] = []

        # Collect canvas node ID for cleanup handoff
        node_id = _norm_str(raw_item.get("canvas_node_id") or raw_item.get("node_id") or raw_item.get("nodeId"))
        if node_id and node_id not in seen_cleanup_nodes:
            seen_cleanup_nodes.add(node_id)
            canvas_cleanup_node_ids.append(node_id)

        media_type = _infer_media_type(raw_item, ext)
        if media_type == "unknown":
            item_errors.append(f"UNKNOWN_MEDIA_TYPE(ext={ext or 'none'})")
        elif not ext:
            ext = ".png" if media_type in {"image", "sku_cutout"} else ".mp4"

        if media_type == "image" and ext not in IMAGE_EXTS:
            item_errors.append(f"CORRUPT_IMAGE_EXTENSION({ext})")
        elif media_type == "video" and ext not in VIDEO_EXTS:
            item_errors.append(f"CORRUPT_VIDEO_EXTENSION({ext})")

        # 1) SHA-256 Checksum computation & integrity verification
        provided_sha = _norm_str(raw_item.get("sha256") or raw_item.get("checksum")).lower()
        if provided_sha and not SHA256_RE.match(provided_sha):
            item_errors.append("INVALID_SHA256_FORMAT")
            provided_sha = ""

        computed_sha = ""
        size_bytes = _to_int(raw_item.get("size_bytes")) or 0
        source_exists = False
        if source_path_str:
            sp = Path(source_path_str)
            if sp.is_file():
                source_exists = True
                computed_sha, size_bytes = compute_file_sha256(sp)
                if size_bytes == 0:
                    item_errors.append("ZERO_BYTE_FILE")
                if provided_sha and provided_sha != computed_sha:
                    item_errors.append(f"CHECKSUM_MISMATCH(expected={provided_sha[:12]},actual={computed_sha[:12]})")
            elif not provided_sha:
                item_errors.append("SOURCE_FILE_NOT_FOUND_AND_NO_SHA256")
        elif not provided_sha:
            item_errors.append("MISSING_SOURCE_PATH_AND_SHA256")

        final_sha = computed_sha or provided_sha
        if size_bytes < 0 or (not source_exists and raw_item.get("size_bytes") == 0):
            item_errors.append("ZERO_BYTE_FILE")

        # 2) Provider classification & policy checks
        provider_code, acct_tag, prov_errs, prov_warns = _classify_provider(raw_item, media_type)
        item_errors.extend(prov_errs)
        item_warnings.extend(prov_warns)

        # 3) Real SKU cutout lock (`SP_*_CUTOUT.png`)
        if media_type == "sku_cutout":
            if not is_valid_sku_cutout_filename(filename_raw):
                item_errors.append(f"BLOCKED_SKU_REF_NOT_CUTOUT({filename_raw})")
        if raw_item.get("has_product") is True:
            sku_ref = _norm_str(raw_item.get("sku_ref") or raw_item.get("product_cutout"))
            if not sku_ref:
                item_errors.append("BLOCKED_NO_SKU_REF")
            elif not is_valid_sku_cutout_filename(sku_ref):
                item_errors.append(f"BLOCKED_SKU_REF_NOT_CUTOUT({sku_ref})")

        # 4) AVPM 0% Bling hard guard
        item_is_avpm = avpm_mode or is_avpm_brand("", "", raw_item)
        if item_is_avpm:
            bling_hits = detect_avpm_bling_hits(raw_item)
            if bling_hits:
                item_errors.append(f"BLOCKED_AVPM_ZERO_BLING_VIOLATION({','.join(bling_hits)})")

        # 5) Aspect bucket detection (`9x16` vs `Ngang_16x9`) + 5 Forbidden Black Zones (9:16)
        aspect_bucket: str | None = None
        if media_type == "video":
            aspect_bucket, asp_errs = detect_aspect_bucket(raw_item)
            item_errors.extend(asp_errs)
            if aspect_bucket is None and not asp_errs:
                item_errors.append("MISSING_VIDEO_ASPECT_OR_DIMENSIONS")
        else:
            aspect_bucket, asp_errs = detect_aspect_bucket(raw_item)
            item_errors.extend([e for e in asp_errs if e.startswith("ASPECT_DIMENSION_MISMATCH") or e.startswith("INVALID_DIMENSIONS")])

        safe_zone_boxes = _as_list(raw_item.get("overlay_boxes") or raw_item.get("safe_zone_boxes"))
        if safe_zone_boxes and (aspect_bucket == "9x16" or raw_item.get("enforce_9x16_safe_zone") is True):
            sz_violations = validate_safe_zone_9x16_boxes(safe_zone_boxes)
            for v in sz_violations:
                item_errors.append(f"SAFE_ZONE_9X16_VIOLATION({v['label']}:{'|'.join(v['zones'])})")

        # 6) Optional item-level final delivery filename check
        item_final = _norm_str(raw_item.get("final_delivery_path") or raw_item.get("final_filename"))
        if item_final:
            f_errs = validate_final_delivery_name(item_final, expected_aspect=aspect_bucket)
            item_errors.extend(f_errs)

        # 7) SKU filename-checksum conflict detection
        canonical_sku_name = ""
        if media_type == "sku_cutout" and is_valid_sku_cutout_filename(filename_raw) and final_sha:
            canonical_sku_name = normalize_sku_cutout_filename(filename_raw)
            prev_sku_sha = sku_name_sha_map.get(canonical_sku_name)
            if prev_sku_sha and prev_sku_sha != final_sha:
                item_errors.append(f"SKU_FILENAME_CHECKSUM_CONFLICT({canonical_sku_name})")

        # 8) Global staging path violation blocks execution
        if global_violations and any(v["code"] == "NON_SSD_CLOUD_STAGING_PATH" for v in global_violations):
            item_errors.append("NON_SSD_CLOUD_STAGING_PATH")

        # 9) Cross-aspect duplicate collision detection before dedup
        if not item_errors and final_sha in sha256_index:
            canon = sha256_index[final_sha]
            if (
                media_type == "video"
                and canon["media_type"] == "video"
                and aspect_bucket
                and canon.get("aspect_bucket")
                and aspect_bucket != canon["aspect_bucket"]
            ):
                item_errors.append(
                    f"DUPLICATE_CROSS_ASPECT_COLLISION(canon={canon['aspect_bucket']},incoming={aspect_bucket})"
                )

        if item_errors:
            blocked.append({
                "asset_id": asset_id,
                "scene_id": scene_id,
                "media_type": media_type,
                "provider": provider_code,
                "aspect_bucket": aspect_bucket,
                "source_path": source_path_str,
                "sha256": final_sha or None,
                "quarantine_dir": str(project_root / DIR_QUARANTINE),
                "errors": item_errors,
                "warnings": item_warnings,
            })
            continue

        if item_warnings:
            warnings_list.append({"asset_id": asset_id, "warnings": item_warnings})

        # Track video dual-format coverage per scene (even if deduplicated)
        if media_type == "video" and aspect_bucket:
            scene_video_aspects.setdefault(scene_id, set()).add(aspect_bucket)

        # Track provider telemetry
        if provider_code == "gemini_pro":
            profile_key = f"u/{acct_tag[1:]}" if acct_tag.startswith("u") and acct_tag[1:].isdigit() else acct_tag
            gemini_profile_counts[profile_key] = gemini_profile_counts.get(profile_key, 0) + 1
        elif provider_code == "google_flow":
            flow_account_counts[acct_tag] = flow_account_counts.get(acct_tag, 0) + 1
        elif provider_code == "chatgpt_htpm":
            chatgpt_htpm_tab_counts[acct_tag] = chatgpt_htpm_tab_counts.get(acct_tag, 0) + 1

        # 10) SHA-256 Deduplication
        if final_sha in sha256_index:
            canon = sha256_index[final_sha]
            bytes_saved_dedup += max(0, size_bytes)
            deduplicated.append({
                "asset_id": asset_id,
                "scene_id": scene_id,
                "media_type": media_type,
                "provider": provider_code,
                "account_tag": acct_tag,
                "aspect_bucket": aspect_bucket,
                "source_path": source_path_str,
                "sha256": final_sha,
                "size_bytes": size_bytes,
                "status": "deduplicated",
                "canonical_asset_id": canon["asset_id"],
                "canonical_target_path": canon["target_path"],
            })
            continue

        # 11) Deterministic Canonical Naming & SSD Target Path
        short8 = final_sha[:8]
        role_tok = sanitize_token(_norm_str(raw_item.get("role") or "ref"), fallback="ref", max_len=16).lower()

        if media_type == "sku_cutout":
            rel_subdir = DIR_LOCKED_SKU
            target_filename = canonical_sku_name or normalize_sku_cutout_filename(filename_raw)
            sku_name_sha_map[target_filename] = final_sha
        elif media_type == "image":
            if provider_code == "chatgpt_htpm":
                rel_subdir = DIR_REF_CHATGPT_HTPM
                target_filename = f"{scene_id}_{role_tok}_HTPM_{acct_tag}_{short8}{ext}"
            else:
                rel_subdir = DIR_REF_FALLBACK
                target_filename = f"{scene_id}_{role_tok}_{provider_code}_{short8}{ext}"
        else:  # video
            assert aspect_bucket in {"9x16", "Ngang_16x9"}
            rel_subdir = DIR_VIDEOS_9X16 if aspect_bucket == "9x16" else DIR_VIDEOS_16X9
            asp_tok = "9x16" if aspect_bucket == "9x16" else "16x9"
            if provider_code == "gemini_pro":
                target_filename = f"{scene_id}_gemini_{acct_tag}_{asp_tok}_{short8}{ext}"
            elif provider_code == "google_flow":
                target_filename = f"{scene_id}_flow_{acct_tag}_{asp_tok}_{short8}{ext}"
            else:
                target_filename = f"{scene_id}_{provider_code}_{asp_tok}_{short8}{ext}"

        target_path = project_root / rel_subdir / target_filename
        copied = False
        verified_after_copy = False
        if execute_copy and source_exists:
            target_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(Path(source_path_str), target_path)
            copied = True
            post_sha, _ = compute_file_sha256(target_path)
            verified_after_copy = (post_sha == final_sha)

        record: dict[str, Any] = {
            "asset_id": asset_id,
            "scene_id": scene_id,
            "media_type": media_type,
            "provider": provider_code,
            "account_tag": acct_tag,
            "aspect_bucket": aspect_bucket,
            "sku_ref": _norm_str(raw_item.get("sku_ref")) or (target_filename if media_type == "sku_cutout" else None),
            "source_path": source_path_str,
            "source_exists_on_disk": source_exists,
            "sha256": final_sha,
            "size_bytes": size_bytes,
            "rel_subdir": rel_subdir.replace("\\", "/"),
            "target_filename": target_filename,
            "target_path": str(target_path),
            "status": "routed_copied" if copied else "routed_planned",
            "verified_after_copy": verified_after_copy,
            "warnings": item_warnings,
        }
        routed.append(record)
        sha256_index[final_sha] = record
        bytes_total_routed += max(0, size_bytes)
        copy_actions.append({
            "asset_id": asset_id,
            "from": source_path_str,
            "to": str(target_path),
            "sha256": final_sha,
            "executed": copied,
            "verified_after_copy": verified_after_copy,
        })

    # Dual-format 9x16 + Ngang_16x9 coverage audit across video scenes
    missing_9x16_scenes = sorted(s for s, buckets in scene_video_aspects.items() if "9x16" not in buckets)
    missing_16x9_scenes = sorted(s for s, buckets in scene_video_aspects.items() if "Ngang_16x9" not in buckets)

    routed_9x16 = [r for r in routed if r["media_type"] == "video" and r["aspect_bucket"] == "9x16"]
    routed_16x9 = [r for r in routed if r["media_type"] == "video" and r["aspect_bucket"] == "Ngang_16x9"]
    routed_htpm_imgs = [r for r in routed if r["provider"] == "chatgpt_htpm"]
    routed_skus = [r for r in routed if r["media_type"] == "sku_cutout"]

    has_blocking_issues = bool(blocked or global_violations)

    return {
        "schema": SCHEMA_VERSION,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "project": {
            "slug": safe_slug,
            "brand": brand,
            "date_yymmdd": date_yymmdd,
            "title_vi": title_vi,
            "avpm_zero_bling_enforced": avpm_mode,
            "ssd_project_root": str(project_root),
            "staging_buckets": {
                "locked_sku_cutouts": str(project_root / DIR_LOCKED_SKU),
                "chatgpt_htpm_images": str(project_root / DIR_REF_CHATGPT_HTPM),
                "fallback_images": str(project_root / DIR_REF_FALLBACK),
                "videos_9x16": str(project_root / DIR_VIDEOS_9X16),
                "videos_ngang_16x9": str(project_root / DIR_VIDEOS_16X9),
                "final_staging_9x16": str(project_root / DIR_FINAL_STAGING),
                "final_staging_ngang_16x9": str(project_root / DIR_FINAL_NGANG),
            },
            "standard_final_delivery": final_templates,
        },
        "studio_compliance": {
            "ssd_only_staging": not is_cloud_non_ssd_path(raw_ssd),
            "safe_zone_9x16_contract": {
                "canvas": f"{SAFE_9X16_W}x{SAFE_9X16_H}",
                "universal_safe_rect": {
                    "x_min": SAFE_9X16_LEFT_MIN_X,
                    "x_max_lower": SAFE_9X16_RIGHT_LOWER_MAX_X,
                    "x_max_upper": SAFE_9X16_RIGHT_UPPER_MAX_X,
                    "y_min": SAFE_9X16_TOP_MIN_Y,
                    "y_max": SAFE_9X16_BOTTOM_MAX_Y,
                    "lower_split_y": SAFE_9X16_LOWER_SPLIT_Y,
                },
            },
            "sku_cutout_lock_pattern": "SP_*_CUTOUT.png",
            "avpm_zero_bling_policy": avpm_mode,
            "zero_taskkill": True,
        },
        "summary": {
            "overall_status": "BLOCKED" if has_blocking_issues else "OK",
            "total_input_items": len(raw_items),
            "routed_unique_count": len(routed),
            "deduplicated_count": len(deduplicated),
            "blocked_count": len(blocked),
            "global_violations_count": len(global_violations),
            "warnings_count": len(warnings_list),
            "routed_by_bucket": {
                "locked_sku_cutouts": len(routed_skus),
                "chatgpt_htpm_images": len(routed_htpm_imgs),
                "fallback_images": len([r for r in routed if r["media_type"] == "image" and r["provider"] != "chatgpt_htpm"]),
                "videos_9x16": len(routed_9x16),
                "videos_ngang_16x9": len(routed_16x9),
            },
            "provider_telemetry": {
                "chatgpt_htpm_tabs": chatgpt_htpm_tab_counts,
                "gemini_pro_profiles": gemini_profile_counts,
                "google_flow_accounts": flow_account_counts,
            },
            "bytes_total_routed": bytes_total_routed,
            "bytes_saved_by_sha256_dedup": bytes_saved_dedup,
            "execute_copy_enabled": execute_copy,
        },
        "dual_format_audit": {
            "scenes_checked": sorted(scene_video_aspects.keys()),
            "all_scenes_have_both_9x16_and_16x9": not (missing_9x16_scenes or missing_16x9_scenes),
            "missing_9x16_scenes": missing_9x16_scenes,
            "missing_16x9_scenes": missing_16x9_scenes,
        },
        "final_delivery_checks": final_delivery_checks,
        "global_violations": global_violations,
        "warnings": warnings_list,
        "routed": routed,
        "deduplicated": deduplicated,
        "blocked": blocked,
        "sha256_index": {
            sha: {
                "asset_id": rec["asset_id"],
                "target_path": rec["target_path"],
                "media_type": rec["media_type"],
                "aspect_bucket": rec["aspect_bucket"],
            }
            for sha, rec in sha256_index.items()
        },
        "copy_actions": copy_actions,
        "canvas_cleanup_handoff": {
            "function": "cleanup_exported_canvas_nodes",
            "node_ids": canvas_cleanup_node_ids,
        },
    }


# ---------------------------------------------------------------------------
# Self-Test Suite (18 deterministic offline tests)
# ---------------------------------------------------------------------------


def _sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest().lower()


def run_self_test() -> int:
    checks: list[tuple[str, bool]] = []

    with tempfile.TemporaryDirectory(prefix="v18_router_selftest_") as td:
        tmp = Path(td)
        dl_dir = tmp / "downloads"
        ssd_dir = tmp / "ssd_staging"
        dl_dir.mkdir(parents=True, exist_ok=True)

        # Create deterministic dummy media files on disk
        img_htpm_bytes = b"\x89PNG\r\n\x1a\nHTPM_REF_SCENE01_UNIQUE_BYTES_V18"
        img1 = dl_dir / "chatgpt_tab1_s01.png"
        img1_dup = dl_dir / "chatgpt_tab2_s01_dup.png"
        img1.write_bytes(img_htpm_bytes)
        img1_dup.write_bytes(img_htpm_bytes)

        vid_9x16_bytes = b"\x00\x00\x00\x18ftypmp42GEMINI_U0_9X16_CLIP_V18"
        vid_9x16_a = dl_dir / "gemini_u0_s01.mp4"
        vid_9x16_dup = dl_dir / "gemini_u1_s01_same.mp4"
        vid_9x16_a.write_bytes(vid_9x16_bytes)
        vid_9x16_dup.write_bytes(vid_9x16_bytes)

        vid_16x9_bytes = b"\x00\x00\x00\x18ftypmp42FLOW_NGANG_16X9_CLIP_V18"
        vid_16x9_a = dl_dir / "flow_s01_ngang.mp4"
        vid_16x9_a.write_bytes(vid_16x9_bytes)

        sku_bytes = b"\x89PNG\r\n\x1a\nREAL_SKU_LTPLUS_CUTOUT_ALPHA_V18"
        sku_file = dl_dir / "SP_LTPLUS_CUTOUT.png"
        sku_file.write_bytes(sku_bytes)

        sku_conflict_file = dl_dir / "SP_LTPLUS_CUTOUT_v2.png"
        sku_conflict_file.write_bytes(b"\x89PNG\r\n\x1a\nDIFFERENT_SKU_BYTES_CONFLICT")

        zero_file = dl_dir / "empty_clip.mp4"
        zero_file.write_bytes(b"")

        # T01: On-disk SHA-256 computation & dedup of ChatGPT HTPM images across tabs
        m1 = route_and_deduplicate_batch(
            {
                "brand": "HTPM",
                "date_yymmdd": "261128",
                "title_vi": "5 sản phẩm tuổi 25",
                "downloads": [
                    {
                        "id": "IMG01", "scene_id": "S01", "provider": "chatgpt::chatgpt-image",
                        "account": "HTPM-tab1", "project_url": HTPM_PROJECT_URL,
                        "delete_conversation_after_download": True,
                        "source_path": str(img1), "canvas_node_id": "node-img-1",
                    },
                    {
                        "id": "IMG02", "scene_id": "S01", "provider": "chatgpt::chatgpt-image",
                        "account": "HTPM-tab2", "project_url": HTPM_PROJECT_URL,
                        "delete_conversation_after_download": True,
                        "source_path": str(img1_dup), "canvas_node_id": "node-img-2",
                    },
                ],
            },
            project_slug="htpm_5_san_pham",
            ssd_staging_dir=str(ssd_dir),
        )
        checks.append((
            "T01 chatgpt HTPM on-disk SHA-256 dedup & routing",
            m1["summary"]["overall_status"] == "OK"
            and m1["summary"]["routed_unique_count"] == 1
            and m1["summary"]["deduplicated_count"] == 1
            and m1["summary"]["bytes_saved_by_sha256_dedup"] == len(img_htpm_bytes)
            and m1["routed"][0]["sha256"] == _sha256_bytes(img_htpm_bytes)
            and "01_Ref_Images/ChatGPT_HTPM" in m1["routed"][0]["rel_subdir"]
            and m1["deduplicated"][0]["canonical_asset_id"] == "IMG01",
        ))

        # T02: On-disk SHA-256 dedup of Gemini Web Pro u/0..u/9 video clips + account telemetry
        m2 = route_and_deduplicate_batch(
            {
                "brand": "HTPM",
                "downloads": [
                    {
                        "id": "V01", "scene_id": "S01", "provider": "gemini_pro",
                        "account": "u/0", "aspect": "9:16", "width": 1080, "height": 1920,
                        "source_path": str(vid_9x16_a),
                    },
                    {
                        "id": "V02", "scene_id": "S01", "provider": "gemini_pro",
                        "account": "gemini-u9", "aspect": "9:16", "width": 1080, "height": 1920,
                        "source_path": str(vid_9x16_dup),
                    },
                ],
            },
            project_slug="htpm_gemini_dedup",
            ssd_staging_dir=str(ssd_dir),
        )
        checks.append((
            "T02 gemini u/0..u/9 video dedup & profile telemetry",
            m2["summary"]["routed_unique_count"] == 1
            and m2["summary"]["deduplicated_count"] == 1
            and m2["summary"]["provider_telemetry"]["gemini_pro_profiles"] == {"u/0": 1, "u/9": 1}
            and m2["routed"][0]["rel_subdir"] == "02_Videos/9x16",
        ))

        # T03: Automatic 9x16 vs Ngang_16x9 partitioning + dual-format scene coverage audit
        m3 = route_and_deduplicate_batch(
            {
                "brand": "HTPM",
                "downloads": [
                    {
                        "id": "V_S01_V", "scene_id": "S01", "provider": "gemini_pro",
                        "account": "u/2", "width": 1080, "height": 1920, "source_path": str(vid_9x16_a),
                    },
                    {
                        "id": "V_S01_H", "scene_id": "S01", "provider": "google_flow",
                        "account": "hangndna@gmail.com", "videoMode": "reference",
                        "ingredients": ["n1", "n2"], "width": 1920, "height": 1080,
                        "source_path": str(vid_16x9_a),
                    },
                    {
                        "id": "V_S02_V", "scene_id": "S02", "provider": "gemini_pro",
                        "account": "u/3", "aspect": "9:16",
                        "filename": "s02_vert.mp4", "sha256": _sha256_bytes(b"S02_VERT_ONLY"),
                        "size_bytes": 1024,
                    },
                ],
            },
            project_slug="htpm_dual_format",
            ssd_staging_dir=str(ssd_dir),
        )
        checks.append((
            "T03 auto partition 9x16 vs Ngang_16x9 & dual-format audit",
            m3["summary"]["routed_by_bucket"]["videos_9x16"] == 2
            and m3["summary"]["routed_by_bucket"]["videos_ngang_16x9"] == 1
            and m3["dual_format_audit"]["all_scenes_have_both_9x16_and_16x9"] is False
            and m3["dual_format_audit"]["missing_16x9_scenes"] == ["S02"]
            and m3["dual_format_audit"]["missing_9x16_scenes"] == [],
        ))

        # T04: Catch aspect-vs-dimension mismatch (aspect=9:16 with 1920x1080)
        m4 = route_and_deduplicate_batch(
            {
                "downloads": [
                    {
                        "id": "BAD_ASP", "scene_id": "S01", "provider": "gemini_pro",
                        "account": "u/0", "aspect": "9:16", "width": 1920, "height": 1080,
                        "source_path": str(vid_16x9_a),
                    }
                ]
            },
            project_slug="test_asp_mismatch",
            ssd_staging_dir=str(ssd_dir),
        )
        checks.append((
            "T04 catch aspect vs pixel dimensions mismatch",
            m4["summary"]["blocked_count"] == 1
            and any("ASPECT_DIMENSION_MISMATCH" in e for e in m4["blocked"][0]["errors"]),
        ))

        # T05: Catch cross-aspect identical SHA-256 collision (same bytes tagged 9:16 & 16:9)
        m5 = route_and_deduplicate_batch(
            {
                "downloads": [
                    {
                        "id": "C1", "scene_id": "S01", "provider": "gemini_pro",
                        "account": "u/0", "aspect": "9:16", "source_path": str(vid_9x16_a),
                    },
                    {
                        "id": "C2", "scene_id": "S01", "provider": "google_flow",
                        "account": "hangndna@gmail.com", "aspect": "16:9", "source_path": str(vid_9x16_dup),
                    },
                ]
            },
            project_slug="test_cross_aspect_dup",
            ssd_staging_dir=str(ssd_dir),
        )
        checks.append((
            "T05 block cross-aspect identical SHA-256 collision",
            m5["summary"]["routed_unique_count"] == 1
            and m5["summary"]["blocked_count"] == 1
            and any("DUPLICATE_CROSS_ASPECT_COLLISION" in e for e in m5["blocked"][0]["errors"]),
        ))

        # T06: Catch SHA-256 checksum mismatch & zero-byte corrupt file
        m6 = route_and_deduplicate_batch(
            {
                "downloads": [
                    {
                        "id": "BAD_SHA", "scene_id": "S01", "provider": "chatgpt_htpm",
                        "source_path": str(img1), "sha256": "0" * 64,
                    },
                    {
                        "id": "ZERO_MP4", "scene_id": "S02", "provider": "gemini_pro",
                        "account": "u/0", "aspect": "9:16", "source_path": str(zero_file),
                    },
                ]
            },
            project_slug="test_integrity",
            ssd_staging_dir=str(ssd_dir),
        )
        errs6 = {b["asset_id"]: b["errors"] for b in m6["blocked"]}
        checks.append((
            "T06 catch SHA-256 mismatch & zero-byte file",
            any("CHECKSUM_MISMATCH" in e for e in errs6.get("BAD_SHA", []))
            and "ZERO_BYTE_FILE" in errs6.get("ZERO_MP4", []),
        ))

        # T07: Lock real SP_*_CUTOUT.png & block fake product boxes / missing sku_ref
        m7 = route_and_deduplicate_batch(
            {
                "brand": "HTPM",
                "downloads": [
                    {"id": "SKU_OK", "scene_id": "S01", "role": "sku_cutout", "source_path": str(sku_file)},
                    {
                        "id": "PROD_OK", "scene_id": "S01", "provider": "gemini_pro",
                        "account": "u/1", "aspect": "9:16", "has_product": True,
                        "sku_ref": "SP_LTPLUS_CUTOUT.png", "source_path": str(vid_9x16_a),
                    },
                    {
                        "id": "PROD_NOSKU", "scene_id": "S02", "provider": "gemini_pro",
                        "account": "u/2", "aspect": "9:16", "has_product": True,
                        "filename": "p2.mp4", "sha256": _sha256_bytes(b"NOSKU"), "size_bytes": 500,
                    },
                    {
                        "id": "PROD_FAKE", "scene_id": "S03", "provider": "gemini_pro",
                        "account": "u/3", "aspect": "9:16", "has_product": True,
                        "sku_ref": "fake_box.png", "filename": "p3.mp4",
                        "sha256": _sha256_bytes(b"FAKEBOX"), "size_bytes": 500,
                    },
                ],
            },
            project_slug="test_sku_lock",
            ssd_staging_dir=str(ssd_dir),
        )
        errs7 = {b["asset_id"]: b["errors"] for b in m7["blocked"]}
        checks.append((
            "T07 lock SP_*_CUTOUT.png & block missing/fake SKU box",
            m7["summary"]["routed_by_bucket"]["locked_sku_cutouts"] == 1
            and m7["routed"][0]["target_filename"] == "SP_LTPLUS_CUTOUT.png"
            and m7["routed"][0]["rel_subdir"] == DIR_LOCKED_SKU
            and "BLOCKED_NO_SKU_REF" in errs7.get("PROD_NOSKU", [])
            and any("BLOCKED_SKU_REF_NOT_CUTOUT" in e for e in errs7.get("PROD_FAKE", [])),
        ))

        # T08: Detect SKU filename collision with different SHA-256 bytes
        m8 = route_and_deduplicate_batch(
            {
                "downloads": [
                    {"id": "SKU1", "role": "sku_cutout", "source_path": str(sku_file)},
                    {
                        "id": "SKU2", "role": "sku_cutout", "filename": "SP_LTPLUS_CUTOUT.png",
                        "source_path": str(sku_conflict_file),
                    },
                ]
            },
            project_slug="test_sku_conflict",
            ssd_staging_dir=str(ssd_dir),
        )
        checks.append((
            "T08 catch SKU filename checksum conflict",
            m8["summary"]["blocked_count"] == 1
            and any("SKU_FILENAME_CHECKSUM_CONFLICT" in e for e in m8["blocked"][0]["errors"]),
        ))

        # T09: ChatGPT HTPM project ID lock + temp chat deletion warning
        m9 = route_and_deduplicate_batch(
            {
                "downloads": [
                    {
                        "id": "GPT_WRONG_PROJ", "provider": "chatgpt_htpm",
                        "project_id": "g-p-wrong-project-id", "source_path": str(img1),
                    },
                    {
                        "id": "GPT_NO_DEL", "provider": "chatgpt_htpm",
                        "project_url": HTPM_PROJECT_URL, "conversation_deleted": False,
                        "source_path": str(img1),
                    },
                ]
            },
            project_slug="test_htpm_guard",
            ssd_staging_dir=str(ssd_dir),
        )
        checks.append((
            "T09 lock ChatGPT HTPM project ID & warn undeleted temp chat",
            m9["summary"]["blocked_count"] == 1
            and any("CHATGPT_WRONG_PROJECT_ID" in e for e in m9["blocked"][0]["errors"])
            and m9["summary"]["warnings_count"] == 1
            and "HTPM_TEMP_CHAT_NOT_DELETED" in m9["warnings"][0]["warnings"],
        ))

        # T10: Google Flow Thành phần (videoMode=reference) & <= 3 Ingredients enforcement
        m10 = route_and_deduplicate_batch(
            {
                "downloads": [
                    {
                        "id": "FL_BAD_MODE", "provider": "google_flow", "account": "hangndna@gmail.com",
                        "videoMode": "frames", "aspect": "16:9", "source_path": str(vid_16x9_a),
                    },
                    {
                        "id": "FL_TOO_MANY_ING", "provider": "google_flow", "account": "hangndna@gmail.com",
                        "videoMode": "reference", "ingredients": ["n1", "n2", "n3", "n4"],
                        "aspect": "16:9", "filename": "f2.mp4", "sha256": _sha256_bytes(b"F2"), "size_bytes": 100,
                    },
                ]
            },
            project_slug="test_flow_rules",
            ssd_staging_dir=str(ssd_dir),
        )
        errs10 = {b["asset_id"]: b["errors"] for b in m10["blocked"]}
        checks.append((
            "T10 enforce Flow reference mode & <= 3 Ingredients",
            any("FLOW_NON_REFERENCE_MODE" in e for e in errs10.get("FL_BAD_MODE", []))
            and any("TOO_MANY_INGREDIENTS" in e for e in errs10.get("FL_TOO_MANY_ING", [])),
        ))

        # T11: Reject invalid Gemini profile (u/10, u/-1) while accepting u/0..u/9
        m11 = route_and_deduplicate_batch(
            {
                "downloads": [
                    {
                        "id": "G_BAD10", "provider": "gemini_pro", "account": "u/10",
                        "aspect": "9:16", "source_path": str(vid_9x16_a),
                    },
                    {
                        "id": "G_OK7", "provider": "gemini_pro", "account": "gemini-u7",
                        "aspect": "9:16", "source_path": str(vid_9x16_a),
                    },
                ]
            },
            project_slug="test_gemini_bounds",
            ssd_staging_dir=str(ssd_dir),
        )
        checks.append((
            "T11 reject Gemini u/10 & normalize gemini-u7",
            m11["summary"]["blocked_count"] == 1
            and any("INVALID_GEMINI_PROFILE" in e for e in m11["blocked"][0]["errors"])
            and m11["summary"]["routed_unique_count"] == 1
            and m11["routed"][0]["account_tag"] == "u7",
        ))

        # T12: Reject Z:\ Google Drive cloud path as SSD staging dir
        m12 = route_and_deduplicate_batch(
            {
                "downloads": [
                    {"id": "Z1", "provider": "chatgpt_htpm", "source_path": str(img1)}
                ]
            },
            project_slug="test_cloud_block",
            ssd_staging_dir=r"Z:\Drive của tôi\AI_Full_Studio\03_Du_An",
        )
        checks.append((
            "T12 reject Z:\\ Google Drive cloud staging path",
            m12["studio_compliance"]["ssd_only_staging"] is False
            and m12["summary"]["overall_status"] == "BLOCKED"
            and any(v["code"] == "NON_SSD_CLOUD_STAGING_PATH" for v in m12["global_violations"]),
        ))

        # T13: 5 Forbidden Black Zones 9:16 (X=54..884, Y=250..1545; upper X<=1024)
        ok_boxes = [
            {"label": "lower_safe", "x1": 54, "y1": 900, "x2": 884, "y2": 1545},
            {"label": "upper_safe", "x1": 54, "y1": 250, "x2": 1024, "y2": 850},
        ]
        bad_boxes = [
            {"label": "hit_top", "x1": 100, "y1": 200, "x2": 500, "y2": 400},
            {"label": "hit_bottom", "x1": 100, "y1": 1400, "x2": 500, "y2": 1600},
            {"label": "hit_left", "x1": 40, "y1": 400, "x2": 500, "y2": 600},
            {"label": "hit_right_upper", "x1": 600, "y1": 300, "x2": 1050, "y2": 500},
            {"label": "hit_right_lower_icons", "x1": 600, "y1": 900, "x2": 950, "y2": 1200},
        ]
        v_ok = validate_safe_zone_9x16_boxes(ok_boxes)
        v_bad = validate_safe_zone_9x16_boxes(bad_boxes)
        all_bad_zones = " ".join(z for v in v_bad for z in v["zones"])
        m13 = route_and_deduplicate_batch(
            {
                "downloads": [
                    {
                        "id": "SZ_BAD", "provider": "gemini_pro", "account": "u/0",
                        "aspect": "9:16", "source_path": str(vid_9x16_a),
                        "overlay_boxes": [bad_boxes[4]],
                    }
                ]
            },
            project_slug="test_safe_zone",
            ssd_staging_dir=str(ssd_dir),
        )
        checks.append((
            "T13 enforce all 5 Forbidden Black Zones on 9:16",
            len(v_ok) == 0
            and len(v_bad) == 5
            and all(
                code in all_bad_zones
                for code in ("ZONE1_TOP", "ZONE2_BOTTOM", "ZONE3_LEFT", "ZONE4_RIGHT_UPPER", "ZONE5_RIGHT_LOWER")
            )
            and m13["summary"]["blocked_count"] == 1
            and any("SAFE_ZONE_9X16_VIOLATION" in e for e in m13["blocked"][0]["errors"]),
        ))

        # T14: Enforce 0% Bling for AVPM while allowing Bling for non-AVPM FMCG TVC
        m14_avpm = route_and_deduplicate_batch(
            {
                "brand": "AVPM",
                "downloads": [
                    {
                        "id": "AV_BLING", "provider": "chatgpt_htpm",
                        "prompt": "Chị Hậu giới thiệu với hiệu ứng Gold Glitter Bling",
                        "effects": ["sao bling"], "source_path": str(img1),
                    }
                ],
            },
            project_slug="avpm_chi_hau_daily",
            ssd_staging_dir=str(ssd_dir),
        )
        m14_fmcg = route_and_deduplicate_batch(
            {
                "brand": "Comfort",
                "downloads": [
                    {
                        "id": "CF_BLING", "provider": "chatgpt_htpm",
                        "prompt": "Thơm Xinh Cứ Bling Gold Glitter",
                        "effects": ["gold glitter"], "source_path": str(img1),
                    }
                ],
            },
            project_slug="comfort_bling_tvc",
            ssd_staging_dir=str(ssd_dir),
        )
        checks.append((
            "T14 enforce 0% Bling for AVPM & allow non-AVPM FMCG",
            m14_avpm["project"]["avpm_zero_bling_enforced"] is True
            and m14_avpm["summary"]["blocked_count"] == 1
            and any("BLOCKED_AVPM_ZERO_BLING_VIOLATION" in e for e in m14_avpm["blocked"][0]["errors"])
            and m14_fmcg["summary"]["overall_status"] == "OK",
        ))

        # T15: Standard Final naming `<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4` & `Ngang\`
        tpl = build_standard_final_delivery_paths("261128", "HTPM", "5 sản phẩm tuổi 25")
        f_ok_v = validate_final_delivery_name(tpl["9x16_rel_path"], expected_aspect="9x16")
        f_ok_h = validate_final_delivery_name(tpl["16x9_rel_path"], expected_aspect="Ngang_16x9")
        f_bad_snake = validate_final_delivery_name("HTPM_5_SAN_PHAM_FINAL.mp4", expected_aspect="9x16")
        f_bad_16x9_no_ngang = validate_final_delivery_name("261128 HTPM 5 sản phẩm tuổi 25 final.mp4", expected_aspect="Ngang_16x9")
        f_bad_9x16_in_ngang = validate_final_delivery_name(r"Ngang\261128 HTPM 5 sản phẩm tuổi 25 final.mp4", expected_aspect="9x16")
        checks.append((
            "T15 standard final filename YYMMDD + Ngang\\ validation",
            tpl["9x16_rel_path"] == "261128 HTPM 5 sản phẩm tuổi 25 final.mp4"
            and tpl["16x9_rel_path"] == r"Ngang\261128 HTPM 5 sản phẩm tuổi 25 final.mp4"
            and len(f_ok_v) == 0
            and len(f_ok_h) == 0
            and "FINAL_NAME_CONTAINS_UNDERSCORE" in f_bad_snake
            and "FINAL_16X9_MUST_BE_IN_NGANG_SUBFOLDER" in f_bad_16x9_no_ngang
            and "FINAL_9X16_MUST_NOT_BE_IN_NGANG_SUBFOLDER" in f_bad_9x16_in_ngang,
        ))

        # T16: Real --execute-copy writes unique files to SSD, verifies post-copy SHA-256, skips dup
        ssd_copy_dir = tmp / "ssd_exec_copy"
        m16 = route_and_deduplicate_batch(
            {
                "brand": "HTPM",
                "downloads": [
                    {"id": "SKU", "role": "sku_cutout", "source_path": str(sku_file), "canvas_node_id": "n-sku"},
                    {"id": "IMG_A", "scene_id": "S01", "provider": "chatgpt_htpm", "account": "HTPM-tab1", "source_path": str(img1), "canvas_node_id": "n-img1"},
                    {"id": "IMG_DUP", "scene_id": "S01", "provider": "chatgpt_htpm", "account": "HTPM-tab2", "source_path": str(img1_dup), "canvas_node_id": "n-img2"},
                    {"id": "VID_V", "scene_id": "S01", "provider": "gemini_pro", "account": "u/0", "aspect": "9:16", "source_path": str(vid_9x16_a), "canvas_node_id": "n-vidv"},
                    {"id": "VID_H", "scene_id": "S01", "provider": "google_flow", "account": "hangndna@gmail.com", "aspect": "16:9", "source_path": str(vid_16x9_a), "canvas_node_id": "n-vidh"},
                ],
            },
            project_slug="htpm_copy_exec",
            ssd_staging_dir=str(ssd_copy_dir),
            execute_copy=True,
        )
        checks.append((
            "T16 execute-copy to SSD + post-copy SHA-256 + cleanup node IDs",
            m16["summary"]["routed_unique_count"] == 4
            and m16["summary"]["deduplicated_count"] == 1
            and all(Path(r["target_path"]).is_file() and r["verified_after_copy"] for r in m16["routed"])
            and len(m16["canvas_cleanup_handoff"]["node_ids"]) == 5,
        ))

        # T17: Full CLI main() UTF-8 roundtrip (exit 0 clean & exit 2 blocked)
        cli_in_ok = tmp / "downloads_ok.json"
        cli_out_ok = tmp / "manifest_ok.json"
        cli_in_ok.write_text(
            json.dumps(
                {
                    "brand": "HTPM",
                    "date_yymmdd": "261128",
                    "title_vi": "5 sản phẩm tuổi 25",
                    "final_outputs": [
                        {"path": "261128 HTPM 5 sản phẩm tuổi 25 final.mp4", "aspect": "9:16"},
                        {"path": r"Ngang\261128 HTPM 5 sản phẩm tuổi 25 final.mp4", "aspect": "16:9"},
                    ],
                    "downloads": [
                        {"id": "R1", "scene_id": "S01", "provider": "chatgpt_htpm", "source_path": str(img1)},
                        {"id": "V1", "scene_id": "S01", "provider": "gemini_pro", "account": "u/4", "aspect": "9:16", "source_path": str(vid_9x16_a)},
                        {"id": "V2", "scene_id": "S01", "provider": "google_flow", "account": "hangndna@gmail.com", "aspect": "16:9", "source_path": str(vid_16x9_a)},
                    ],
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        buf_out, buf_err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(buf_out), contextlib.redirect_stderr(buf_err):
            rc_ok = main([
                "--downloads-json", str(cli_in_ok),
                "--project-slug", "htpm_cli_ok",
                "--ssd-staging-dir", str(ssd_dir),
                "--out-manifest-json", str(cli_out_ok),
            ])
        written_ok = json.loads(cli_out_ok.read_text(encoding="utf-8"))

        cli_in_blk = tmp / "downloads_blk.json"
        cli_out_blk = tmp / "manifest_blk.json"
        cli_in_blk.write_text(
            json.dumps({"brand": "AVPM", "downloads": [{"id": "B1", "provider": "chatgpt_htpm", "prompt": "Bling", "source_path": str(img1)}]}, ensure_ascii=False),
            encoding="utf-8",
        )
        buf_out2, buf_err2 = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(buf_out2), contextlib.redirect_stderr(buf_err2):
            rc_blk = main([
                "--downloads-json", str(cli_in_blk),
                "--project-slug", "avpm_cli_blk",
                "--ssd-staging-dir", str(ssd_dir),
                "--out-manifest-json", str(cli_out_blk),
            ])
        checks.append((
            "T17 CLI roundtrip UTF-8 (exit 0 clean & exit 2 blocked)",
            rc_ok == 0
            and rc_blk == 2
            and "ROUTER_MANIFEST_WRITTEN" in buf_out.getvalue()
            and "BLOCKED_AVPM_ZERO_BLING_VIOLATION" in buf_err2.getvalue()
            and written_ok["project"]["title_vi"] == "5 sản phẩm tuổi 25"
            and written_ok["dual_format_audit"]["all_scenes_have_both_9x16_and_16x9"] is True
            and all(fc["valid"] for fc in written_ok["final_delivery_checks"]),
        ))

        # T18: Path traversal rejection in --project-slug + fallback provider routing (Gemini Img / Muse)
        traversal_rejected = False
        try:
            sanitize_slug("../escape_dir")
        except RouterInputError:
            traversal_rejected = True
        m18 = route_and_deduplicate_batch(
            {
                "downloads": [
                    {
                        "id": "FB_IMG", "scene_id": "S03", "provider": "flow::flow-nano-banana-pro",
                        "filename": "s03_nano.png", "sha256": _sha256_bytes(b"NANO_IMG"), "size_bytes": 2048,
                    },
                    {
                        "id": "FB_MUSE", "scene_id": "S03", "provider": "muse::muse-video",
                        "aspect": "16:9", "filename": "s03_muse.mp4",
                        "sha256": _sha256_bytes(b"MUSE_VID"), "size_bytes": 4096,
                    },
                ]
            },
            project_slug="htpm_fallback_providers",
            ssd_staging_dir=str(ssd_dir),
        )
        checks.append((
            "T18 slug traversal guard + fallback provider routing & Muse ref warning",
            traversal_rejected
            and m18["summary"]["overall_status"] == "OK"
            and m18["summary"]["routed_by_bucket"]["fallback_images"] == 1
            and m18["summary"]["routed_by_bucket"]["videos_ngang_16x9"] == 1
            and any("MUSE_VIDEO_MISSING_REFERENCE_NODES" in w["warnings"] for w in m18["warnings"]),
        ))

    for name, ok in checks:
        print(f"[{'PASS' if ok else 'FAIL'}] {name}")

    failed = [name for name, ok in checks if not ok]
    if failed:
        print(f"SELF_TEST_FAIL ({len(failed)}/{len(checks)})", file=sys.stderr)
        return 1
    print(f"SELF_TEST_OK ({len(checks)}/{len(checks)} checks)")
    return 0


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="V18 Batch Asset Naming, SHA-256 Deduplicator & SSD 9x16/Ngang_16x9 Router"
    )
    ap.add_argument("--downloads-json", help="Đường dẫn file JSON danh sách ảnh/clip đã tải về")
    ap.add_argument("--project-slug", help="Slug dự án trên SSD (vd: htpm_5_san_pham_tuoi_25)")
    ap.add_argument("--ssd-staging-dir", help="Thư mục gốc staging trên SSD cục bộ (cấm ổ mạng Z:\\)")
    ap.add_argument("--out-manifest-json", help="Đường dẫn xuất file JSON manifest định tuyến & SHA-256")
    ap.add_argument("--brand", help="Ghi đè thương hiệu (vd: HTPM, AVPM, VietHan)")
    ap.add_argument("--date-yymmdd", help="Ghi đè ngày YYMMDD cho tên file Final chuẩn")
    ap.add_argument("--execute-copy", action="store_true", help="Thực thi sao chép file duy nhất sang SSD và kiểm tra lại SHA-256")
    ap.add_argument("--self-test", action="store_true", help="Chạy 18 test cases offline tất định")

    args = ap.parse_args(argv)
    if args.self_test:
        return run_self_test()

    missing = [
        flag
        for flag, val in (
            ("--downloads-json", args.downloads_json),
            ("--project-slug", args.project_slug),
            ("--ssd-staging-dir", args.ssd_staging_dir),
        )
        if not val
    ]
    if missing:
        ap.error(f"Thiếu tham số bắt buộc: {', '.join(missing)} (hoặc dùng --self-test)")

    try:
        dl_path = Path(args.downloads_json)
        if not dl_path.is_file():
            raise RouterInputError(f"Không tìm thấy file --downloads-json: {dl_path}")
        payload = json.loads(dl_path.read_text(encoding="utf-8-sig"))
        manifest = route_and_deduplicate_batch(
            payload=payload,
            project_slug=args.project_slug,
            ssd_staging_dir=args.ssd_staging_dir,
            brand_override=args.brand,
            date_yymmdd_override=args.date_yymmdd,
            execute_copy=args.execute_copy,
        )
        out_text = json.dumps(manifest, ensure_ascii=False, indent=2)
        if args.out_manifest_json:
            out_p = Path(args.out_manifest_json)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(out_text, encoding="utf-8")
            s = manifest["summary"]
            print(
                f"ROUTER_MANIFEST_WRITTEN {out_p} status={s['overall_status']} "
                f"routed={s['routed_unique_count']} dedup={s['deduplicated_count']} "
                f"blocked={s['blocked_count']} saved_bytes={s['bytes_saved_by_sha256_dedup']}"
            )
        else:
            print(out_text)

        for b in manifest["blocked"]:
            print(f"BLOCKED {b['asset_id']}: {', '.join(b['errors'])}", file=sys.stderr)
        for gv in manifest["global_violations"]:
            print(f"GLOBAL_VIOLATION {gv['code']}", file=sys.stderr)

        return 2 if manifest["summary"]["overall_status"] == "BLOCKED" else 0
    except (RouterInputError, OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
