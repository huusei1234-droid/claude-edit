#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ingredient_ref_image_dedup_and_slot_packer.py — V25 Ingredient Dedup & 3-Slot Packer
====================================================================================
Công cụ V25 cho skill `infinite-canvas-parallel-studio`:
  - Khử trùng lặp thông minh ảnh tham chiếu & thực thể (SHA-256, `node_id`, `ref_image`,
    tên chuẩn hóa & alias Tiếng Việt không dấu) trước khi đẩy vào Google Flow `Thành phần`.
  - Nén thông minh khi 1 cảnh cần `> 3` thực thể vào giới hạn cứng `<= 3 @mention Ingredients`
    (`@[node:<id>]`, `--max-slots 3`, `videoMode: "reference"`):
      1. **Khóa bàn trống (`Empty Desk Lock`) & Tỉa vật thừa**: Tự động dọn chai lọ không nhãn,
         hộp giả, giấy tờ bừa bộn; khóa mặt bàn trống sạch ở cảnh 2–3 người hoặc cảnh bàn tư vấn
         không cầm SKU thật; đẩy các thẻ `lighting`/`mood`/`camera`/`color_palette` sang văn bản
         prompt (`0` slot tiêu tốn).
      2. **Gộp thực thể cùng nhân vật & bối cảnh qua ChatGPT Plus Dự án `HTPM`**:
         - Gộp `face + outfit + hair + pose + phụ kiện` của cùng 1 nhân vật thành `1` ảnh tham chiếu
           hợp nhất (`COMP_CHAR_*`).
         - Gộp `setting + prop` thành `1` ảnh bối cảnh (`COMP_ENV_*`), hoặc gộp `nhân vật + bối cảnh`
           (`COMP_ANCHOR_*`) / `nhóm 2–3 người` (`COMP_GROUP_*`) khi vẫn vượt `--max-slots`.
         - Khử trùng lặp chéo giữa các cảnh (`cross-shot composite dedup`) để nhiều cảnh dùng chung
           1 job tạo ảnh ChatGPT `HTPM` (`g-p-6b093335deb88191accc76e34088233f`, `<= 3` tab nền
           `createBackgroundPage`, tự xóa chat tạm `deleteCurrentConversation`).
      3. **Tự động tách J-Cut cảnh cận có `SKU_REF` & Khóa bàn trống ở cảnh 2–3 người**:
         - Bảo toàn tuyệt đối `SP_*_CUTOUT.png` dưới dạng slot trực tiếp bất biến (không bao giờ
           nén hộp thuốc thật vào ảnh AI tổng hợp).
         - Khi cảnh có sản phẩm (`has_product=True`) vượt `--max-slots` (đặc biệt cảnh 2–3 người +
           bối cảnh + `SP_*_CUTOUT.png`), tự động tách thành 2 cảnh chuẩn dựng phim:
             * `<id>_A_MAIN`: Cảnh 2–3 người thoại (`Tr`/`T`) **khóa bàn trống 100%** (0 hộp giả,
               `has_product=False`, `<= max_slots` Ingredients).
             * `<id>_B_JCUT_SKU`: Cảnh J-Cut cận cảnh (`C`, `jcut_audio_lead_sec=0.4s`, `Zero Lip-Sync`)
               khóa `SP_*_CUTOUT.png` + tay/chủ thể + nền sạch (`<= max_slots` Ingredients).
      4. **Tách Coverage (`coverage_split`) dự phòng**: Nếu sau mọi bước nén mà số thực thể không thể
         gộp vẫn vượt `--max-slots`, tự tách thành các shot nối tiếp để `100%` job Flow luôn `<= max_slots`.
  - Kiểm chuẩn đầy đủ quy chuẩn Studio V25:
      * Khóa `SP_*_CUTOUT.png` (chặn `BLOCKED_NO_SKU_REF` / `BLOCKED_SKU_REF_NOT_CUTOUT` / xung đột SKU).
      * `0% Bling` cho `AVPM` (An Vượng Pharma).
      * 5 Vùng Đen Cấm `9:16` (`1080×1920`, vùng an toàn `X=54..884, Y=250..1545`; nửa trên `X<=1024`).
      * Chuẩn tên bàn giao `<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4` & thư mục `Ngang\`.
      * Xoay vòng tài khoản `Gemini Web Pro u/0..u/9` → `Google Flow Thành phần (capcutvid274 → hangndna)`
        → `Muse`, mỗi cảnh xuất 2 lượt `9:16` + `16:9` (`Ngang\`).

Python 3.11 thuần thư viện chuẩn, UTF-8, 0% taskkill.
Exit codes: 0 = hợp lệ / đóng gói thành công, 2 = có cảnh/quy chuẩn bị chặn, 1 = lỗi CLI/JSON.
"""

from __future__ import annotations

import argparse
import contextlib
from datetime import datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import re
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
# Studio V25 Constants & Guardrails
# ---------------------------------------------------------------------------

SCHEMA_VERSION = "infinite-canvas-parallel-studio/v25-ingredient-slot-packer@1"

FLOW_HARD_MAX_SLOTS = 3
DEFAULT_MAX_SLOTS = 3
DEFAULT_JCUT_AUDIO_LEAD_SEC = 0.4

HTPM_PROJECT_ID = "g-p-6b093335deb88191accc76e34088233f"
HTPM_PROJECT_URL = f"https://chatgpt.com/g/{HTPM_PROJECT_ID}/project"
HTPM_MAX_PARALLEL_TABS = 3

GEMINI_ACCOUNTS: tuple[str, ...] = tuple(f"gemini-u{i}" for i in range(10))
FLOW_ACCOUNTS: tuple[str, ...] = ("flow-capcutvid274", "flow-hangndna")
IMAGE_FALLBACK_CHAIN: tuple[str, ...] = (
    "chatgpt::chatgpt-image",
    "gemini::gemini-image",
    "flow::flow-nano-banana-pro",
    "muse::muse-image",
)
VIDEO_DUAL_FORMATS: tuple[dict[str, str], ...] = (
    {"aspect": "9:16", "size": "1080x1920", "subdir": ""},
    {"aspect": "16:9", "size": "1920x1080", "subdir": "Ngang"},
)

# 5 Forbidden Black Zones for Vertical 9:16 (1080x1920 TikTok x Reels Safe Zone)
SAFE_9X16_W = 1080
SAFE_9X16_H = 1920
SAFE_9X16_TOP_MIN_Y = 250
SAFE_9X16_BOTTOM_MAX_Y = 1545
SAFE_9X16_LEFT_MIN_X = 54
SAFE_9X16_RIGHT_UPPER_MAX_X = 1024
SAFE_9X16_RIGHT_LOWER_MAX_X = 884
SAFE_9X16_LOWER_SPLIT_Y = 860

# Regexes
SKU_CUTOUT_NAME_RE = re.compile(r"^SP_[A-Z0-9][A-Z0-9_-]*_CUTOUT\.png$", re.IGNORECASE)
SKU_ANY_TOKEN_RE = re.compile(r"SP_[A-Z0-9][A-Z0-9_-]*_CUTOUT\.png", re.IGNORECASE)
NODE_MENTION_RE = re.compile(r"@\[node:([A-Za-z0-9_.:-]+)\]")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$", re.IGNORECASE)

AVPM_BRAND_RE = re.compile(
    r"(?:^|[\s_-])(?:avpm|an[\s_-]*vuong(?:\s*pharma)?)(?:$|[\s_-])",
    re.IGNORECASE,
)
BLING_EFFECT_RE = re.compile(
    r"(?:"
    r"b[ụu]i\s+v[àa]ng\s+bling(?:\s+l[ấa]p\s+l[áa]nh)?|"
    r"hi[ệe]u\s+[ứu]ng\s+bling(?:\s+l[ấa]p\s+l[áa]nh)?|"
    r"gold\s+glitter(?:\s+bling)?|"
    r"sparkle\s+bling|"
    r"diamond\s+bling|"
    r"part[íi]culas\s+douradas|"
    r"l[ấa]p\s+l[áa]nh\s+kim\s+tuy[ếe]n|"
    r"l[ấa]p\s+l[áa]nh\s+v[àa]ng|"
    r"kim\s+tuy[ếe]n(?:\s+v[àa]ng)?|"
    r"sao\s+bling|"
    r"nh[ũu]\s+v[àa]ng|"
    r"gold\s+sparkles?|"
    r"glitter|"
    r"bling"
    r")",
    re.IGNORECASE,
)

DESK_CONTEXT_RE = re.compile(
    r"(?<!\w)(?:b[àa]n\s+t[ư]?\s+v[ấa]n|b[àa]n\s+l[àa]m\s+vi[ệe]c|m[ặa]t\s+b[àa]n|tr[êe]n\s+b[àa]n|b[àa]n\s+g[ỗo]|"
    r"qu[ầa]y\s+t[ư]?\s+v[ấa]n|b[àa]n\s+tr[àa]|desk|tabletop|consultation\s+table|wooden\s+table|countertop)(?!\w)",
    re.IGNORECASE,
)
DESK_CLUTTER_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"tr[êe]n\s+b[àa]n\s+(?:c[óo]|đ[ặa]t|b[àa]y)\s+(?:v[àa]i|nhi[ềe]u|m[ấa]y|c[áa]c)?\s*"
        r"(?:chai|l[ọo]|h[ộo]p|thu[ốo]c|m[ỹy]\s+ph[ẩa]m|gi[ấa]y\s+t[ờo]|d[ụu]ng\s+c[ụu])[^,.;]*",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?:chai\s+l[ọo]|l[ọo]\s+thu[ốo]c|h[ộo]p\s+thu[ốo]c|h[ộo]p\s+gi[ảa]|bao\s+b[ìi]\s+ng[ẫa]u\s+nhi[êe]n)"
        r"\s*(?:kh[ôo]ng\s+nh[ãa]n|ng[ẫa]u\s+nhi[êe]n|b[àa]y\s+b[ừu]a)?",
        re.IGNORECASE,
    ),
    re.compile(r"gi[ấa]y\s+t[ờo]\s+b[ừu]a\s+b[ộo]n|đ[ồo]\s+đ[ạa]c\s+l[ộo]n\s+x[ộo]n", re.IGNORECASE),
    re.compile(
        r"(?:unlabeled|random|generic|fake)\s+(?:medicine\s+)?(?:bottles?|jars?|pill\s+bottles?|boxes?)"
        r"(?:\s+on\s+(?:the\s+)?(?:desk|table))?",
        re.IGNORECASE,
    ),
    re.compile(r"cluttered\s+(?:desk|tabletop|table)|scattered\s+papers(?:\s+and\s+bottles)?", re.IGNORECASE),
)
CLUTTER_ENTITY_LABEL_RE = re.compile(
    r"(?:unlabeled|generic|random|fake|clutter|l[ọo]\s+thu[ốo]c\s+kh[ôo]ng\s+nh[ãa]n|"
    r"h[ộo]p\s+gi[ảa]|gi[ấa]y\s+t[ờo]\s+b[ừu]a|chai\s+l[ọo]\s+ng[ẫa]u\s+nhi[êe]n|v[ậa]t\s+th[ừu]a)",
    re.IGNORECASE,
)

PRODUCT_ACTION_PHRASE_RE = re.compile(
    r"(?:c[ầa]m|gi[ơo]\s+l[êe]n|đ[ặa]t\s+tr[êe]n\s+b[àa]n|ch[ỉi]\s+v[àa]o|gi[ớo]i\s+thi[ệe]u\s+h[ộo]p)\s+"
    r"(?:h[ộo]p|l[ọo]|chai|s[ảa]n\s+ph[ẩa]m)?\s*(?:SP_[A-Z0-9_-]+_CUTOUT\.png)?",
    re.IGNORECASE,
)

FINAL_NAME_RE = re.compile(r"^(\d{2})(\d{2})(\d{2})\s+(.+?)\s+final\.mp4$")

SHOT_SIZE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("C", re.compile(r"(?<!\w)(?:c[ậa]n\s+c[ảa]nh|close[- ]?up|CU|ECU)(?!\w)", re.IGNORECASE)),
    ("Tr", re.compile(r"(?<!\w)(?:trung\s+c[ảa]nh|b[áa]n\s+th[âa]n|medium\s+shot|waist[- ]?up|MS|MCU)(?!\w)", re.IGNORECASE)),
    ("T", re.compile(r"(?<!\w)(?:to[àa]n\s+c[ảa]nh|g[óo]c\s+r[ộo]ng|wide\s+shot|establishing\s+shot|WS)(?!\w)", re.IGNORECASE)),
)

KIND_ALIASES: dict[str, str] = {
    "sku": "sku_cutout",
    "sku_cutout": "sku_cutout",
    "cutout": "sku_cutout",
    "product": "sku_cutout",
    "sp_cutout": "sku_cutout",
    "person": "person",
    "character": "person",
    "host": "person",
    "speaker": "person",
    "expert": "person",
    "pharmacist": "person",
    "doctor": "person",
    "guest": "person",
    "customer": "person",
    "patient": "person",
    "model": "person",
    "actor": "person",
    "subject": "person",
    "outfit": "character_subasset",
    "wardrobe": "character_subasset",
    "costume": "character_subasset",
    "hair": "character_subasset",
    "makeup": "character_subasset",
    "face": "character_subasset",
    "pose": "character_subasset",
    "hand": "character_subasset",
    "accessory": "character_subasset",
    "person_detail": "character_subasset",
    "setting": "setting",
    "environment": "setting",
    "room": "setting",
    "background": "setting",
    "location": "setting",
    "interior": "setting",
    "exterior": "setting",
    "scene": "setting",
    "backdrop": "setting",
    "desk": "setting",
    "prop": "prop",
    "object": "prop",
    "tool": "prop",
    "device": "prop",
    "drink": "prop",
    "tea": "prop",
    "document": "prop",
    "furniture": "prop",
    "lighting": "style_note",
    "mood": "style_note",
    "camera": "style_note",
    "color_palette": "style_note",
    "style": "style_note",
    "atmosphere": "style_note",
    "style_note": "style_note",
}


class PackerInputError(Exception):
    """Raised when CLI options or JSON structure are malformed."""


# ---------------------------------------------------------------------------
# Basic Helpers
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
    text = text.replace("Đ", "D").replace("đ", "d")
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def _slug_token(text: str, fallback: str = "item", max_len: int = 40) -> str:
    ascii_s = _strip_accents(_norm_str(text)).lower()
    clean = re.sub(r"[^a-z0-9]+", "_", ascii_s).strip("_")
    return (clean[:max_len] or fallback)


def _norm_node_id(raw: str) -> str:
    s = _norm_str(raw)
    m = NODE_MENTION_RE.fullmatch(s)
    if m:
        s = m.group(1)
    if s.lower().startswith("node:"):
        s = s[5:]
    return s.strip()


def _is_valid_sku_cutout(name_or_path: str) -> bool:
    base = Path(_norm_str(name_or_path).replace("\\", "/")).name
    return bool(base and SKU_CUTOUT_NAME_RE.match(base))


def _sku_basename(name_or_path: str) -> str:
    return Path(_norm_str(name_or_path).replace("\\", "/")).name


def _is_avpm_brand(*candidates: Any) -> bool:
    return any(
        bool(AVPM_BRAND_RE.search(_strip_accents(_norm_str(c))))
        for c in candidates
        if _norm_str(c)
    )


def _strip_bling_text(text: str) -> tuple[str, list[str]]:
    hits: list[str] = []
    seen_lower: set[str] = set()

    def _repl(match: re.Match[str]) -> str:
        tok = match.group(0).strip()
        if tok and tok.lower() not in seen_lower:
            seen_lower.add(tok.lower())
            hits.append(tok)
        return ""

    cleaned = BLING_EFFECT_RE.sub(_repl, text)
    cleaned = re.sub(r"\s{2,}", " ", cleaned)
    cleaned = re.sub(r"\s+([,.;:])", r"\1", cleaned)
    cleaned = re.sub(r"(?:^[,;\s]+|[,;\s]+$)", "", cleaned).strip()
    return cleaned, hits


def _strip_desk_clutter_text(text: str) -> tuple[str, list[str]]:
    stripped: list[str] = []
    cur = text
    for pat in DESK_CLUTTER_PATTERNS:
        def _repl(match: re.Match[str]) -> str:
            tok = match.group(0).strip()
            if tok:
                stripped.append(tok)
            return ""
        cur = pat.sub(_repl, cur)
    cur = re.sub(r"\s{2,}", " ", cur)
    cur = re.sub(r"\s+([,.;:])", r"\1", cur)
    cur = re.sub(r"(?:^[,;\s]+|[,;\s]+$)", "", cur).strip()
    return cur, stripped


def _detect_shot_size(prompt: str, explicit: str = "") -> str:
    exp = _norm_str(explicit)
    if exp in {"T", "Tr", "C"}:
        return exp
    for size_code, pat in SHOT_SIZE_PATTERNS:
        if pat.search(prompt):
            return size_code
    return "Tr"


# ---------------------------------------------------------------------------
# Studio Guardrail Validators (9:16 Safe Zone, Final Delivery Name, AVPM)
# ---------------------------------------------------------------------------


def validate_safe_zone_9x16_boxes(boxes: list[Any]) -> list[dict[str, Any]]:
    """Validate bounding boxes against the 5 Forbidden Black Zones of vertical 9:16 (1080x1920)."""
    violations: list[dict[str, Any]] = []
    for idx, raw_box in enumerate(boxes):
        if not isinstance(raw_box, dict):
            violations.append({"index": idx, "label": f"box_{idx}", "zones": ["MALFORMED_SAFE_ZONE_BOX"]})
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
            violations.append({"index": idx, "label": label, "zones": ["INVALID_BOX_COORDINATES"]})
            continue

        zones: list[str] = []
        if y1 < SAFE_9X16_TOP_MIN_Y:
            zones.append(f"ZONE1_TOP_FORBIDDEN(y1={y1}<{SAFE_9X16_TOP_MIN_Y})")
        if y2 > SAFE_9X16_BOTTOM_MAX_Y:
            zones.append(f"ZONE2_BOTTOM_FORBIDDEN(y2={y2}>{SAFE_9X16_BOTTOM_MAX_Y})")
        if x1 < SAFE_9X16_LEFT_MIN_X:
            zones.append(f"ZONE3_LEFT_FORBIDDEN(x1={x1}<{SAFE_9X16_LEFT_MIN_X})")
        if y1 < SAFE_9X16_LOWER_SPLIT_Y and x2 > SAFE_9X16_RIGHT_UPPER_MAX_X:
            zones.append(f"ZONE4_RIGHT_UPPER_FORBIDDEN(x2={x2}>{SAFE_9X16_RIGHT_UPPER_MAX_X})")
        if y2 > SAFE_9X16_LOWER_SPLIT_Y and x2 > SAFE_9X16_RIGHT_LOWER_MAX_X:
            zones.append(f"ZONE5_RIGHT_LOWER_ACTION_COLUMN(x2={x2}>{SAFE_9X16_RIGHT_LOWER_MAX_X})")

        if zones:
            violations.append({
                "index": idx,
                "label": label,
                "box": {"x1": x1, "y1": y1, "x2": x2, "y2": y2},
                "zones": zones,
            })
    return violations


def validate_final_delivery_name(final_path: str, expected_aspect: str | None = None) -> list[str]:
    """Validate `<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4` and `Ngang\\` placement."""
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

    if expected_aspect == "16:9" and not in_ngang:
        errs.append("FINAL_16X9_MUST_BE_IN_NGANG_SUBFOLDER")
    elif expected_aspect == "9:16" and in_ngang:
        errs.append("FINAL_9X16_MUST_NOT_BE_IN_NGANG_SUBFOLDER")
    return errs


def build_standard_final_delivery_paths(date_yymmdd: str, brand: str, title_vi: str) -> dict[str, str]:
    """Build standard Vietnamese Final delivery paths for 9:16 (root) and 16:9 (`Ngang\\`)."""
    d = _norm_str(date_yymmdd) or datetime.now(timezone.utc).strftime("%y%m%d")
    if not re.fullmatch(r"\d{6}", d):
        raise PackerInputError(f"date_yymmdd phải gồm đúng 6 chữ số YYMMDD (nhận: {d!r})")
    b = re.sub(r"[_]+", " ", _norm_str(brand) or "Studio").strip()
    t = re.sub(r"[_]+", " ", _norm_str(title_vi) or "video hoàn thiện").strip()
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


def _check_final_deliveries(items: list[Any]) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for entry in items:
        if isinstance(entry, str):
            path_s, exp = entry, None
        elif isinstance(entry, dict):
            path_s = _norm_str(entry.get("path") or entry.get("filename"))
            exp = _norm_str(entry.get("aspect")) or None
        else:
            results.append({"path": str(entry), "valid": False, "errors": ["FINAL_ENTRY_INVALID"]})
            continue
        errs = validate_final_delivery_name(path_s, expected_aspect=exp)
        results.append({"path": path_s, "aspect": exp, "valid": not errs, "errors": errs})
    return results


# ---------------------------------------------------------------------------
# Entity Normalization & Deduplication
# ---------------------------------------------------------------------------


def _infer_entity_kind(raw_kind: str, label: str, ref_image: str, node_id: str) -> str:
    k = KIND_ALIASES.get(_norm_str(raw_kind).lower(), "")
    if _is_valid_sku_cutout(ref_image) or _is_valid_sku_cutout(label) or k == "sku_cutout":
        return "sku_cutout"
    if k:
        return k
    hint = f"{label} {ref_image} {node_id}".lower()
    if re.search(r"(?:ch[ịi]|anh|b[áa]c\s+s[ĩi]|d[ươ][ơ]c\s+s[ĩi]|kh[áa]ch|nh[âa]n\s+v[ậa]t|person|host|guest|speaker)", hint):
        return "person"
    if re.search(r"(?:[áa]o|v[áa]y|trang\s+ph[ụu]c|t[óo]c|outfit|wardrobe|costume|hair|pose|m[ặa]t|face)", hint):
        return "character_subasset"
    if re.search(r"(?:ph[òo]ng|b[ốo]i\s+c[ảa]nh|n[ềe]n|room|setting|clinic|living|studio|background|desk|b[àa]n)", hint):
        return "setting"
    if re.search(r"(?:[áa]nh\s+s[áa]ng|lighting|mood|camera|color|m[àa]u\s+s[ắa]c)", hint):
        return "style_note"
    return "prop"


def _normalize_entity(raw: Any, index: int, fallback_sku_ref: str = "") -> dict[str, Any]:
    if isinstance(raw, str):
        tok = _norm_str(raw)
        nid = _norm_node_id(tok) if ("node:" in tok.lower() or tok.startswith("@[")) else ""
        ref = tok if ("." in Path(tok).name and not nid) else ""
        label = tok
        if _is_valid_sku_cutout(tok):
            kind = "sku_cutout"
            ref = _sku_basename(tok)
            nid = nid or f"node_sku_{_slug_token(Path(ref).stem, 'sku')}"
        else:
            kind = _infer_entity_kind("", label, ref, nid)
            if not nid:
                nid = f"node_{_slug_token(label, f'ent_{index + 1}')}"
        return {
            "raw_index": index,
            "entity_id": _slug_token(nid.removeprefix("node_"), f"ent_{index + 1}"),
            "label": label,
            "kind": kind,
            "node_id": nid,
            "needs_canvas_upload": not bool("@[" in tok or tok.lower().startswith("node")),
            "ref_image": ref,
            "sha256": "",
            "owner_id": "",
            "aliases": [],
            "essential": kind in {"sku_cutout", "person", "setting"},
            "priority": 90 if kind == "sku_cutout" else (80 if kind == "person" else 50),
            "is_clutter": bool(CLUTTER_ENTITY_LABEL_RE.search(label)),
            "prompt_only": kind == "style_note",
            "sku_filename": _sku_basename(ref) if kind == "sku_cutout" else "",
        }

    if not isinstance(raw, dict):
        raise PackerInputError(f"Entity tại vị trí {index} phải là object hoặc string")

    label = _norm_str(raw.get("label") or raw.get("name") or raw.get("title") or raw.get("id") or raw.get("entity_id"))
    ref_image = _norm_str(raw.get("ref_image") or raw.get("image_path") or raw.get("asset_path") or raw.get("path") or raw.get("filename"))
    raw_nid = _norm_str(raw.get("node_id") or raw.get("node"))
    nid = _norm_node_id(raw_nid)
    raw_kind = _norm_str(raw.get("kind") or raw.get("type") or raw.get("role") or raw.get("category"))
    kind = _infer_entity_kind(raw_kind, label, ref_image, nid)

    sku_candidate = _norm_str(raw.get("sku_ref") or ref_image or label or fallback_sku_ref)
    sku_filename = _sku_basename(sku_candidate) if kind == "sku_cutout" else ""

    raw_eid = _norm_str(raw.get("entity_id") or raw.get("id"))
    entity_id = _slug_token(raw_eid or label or Path(ref_image).stem or nid, f"ent_{index + 1}")
    if not label:
        label = sku_filename or raw_eid or nid or f"entity_{index + 1}"

    needs_upload = not bool(nid)
    if not nid:
        if kind == "sku_cutout" and sku_filename:
            nid = f"node_sku_{_slug_token(Path(sku_filename).stem, 'sku')}"
        else:
            nid = f"node_{entity_id}"

    sha = _norm_str(raw.get("sha256")).lower()
    if sha and not SHA256_RE.match(sha):
        sha = ""

    owner_id = _slug_token(_norm_str(raw.get("owner_id") or raw.get("character_id") or raw.get("belongs_to") or raw.get("merge_with")), "") if (
        raw.get("owner_id") or raw.get("character_id") or raw.get("belongs_to") or raw.get("merge_with")
    ) else ""

    aliases = [_norm_str(a) for a in _as_list(raw.get("aliases")) if _norm_str(a)]
    is_clutter = bool(
        raw.get("is_clutter")
        or raw.get("unlabeled")
        or raw.get("generic_bottle")
        or (kind != "sku_cutout" and CLUTTER_ENTITY_LABEL_RE.search(label))
    )

    prio = _to_int(raw.get("priority") if "priority" in raw else raw.get("weight"))
    if prio is None:
        prio = 100 if kind == "sku_cutout" else (85 if kind == "person" else (65 if kind == "setting" else 45))

    essential = raw.get("essential")
    if essential is None:
        essential = raw.get("required")
    if essential is None:
        essential = kind in {"sku_cutout", "person"} or prio >= 60

    return {
        "raw_index": index,
        "entity_id": entity_id,
        "label": label,
        "kind": kind,
        "node_id": nid,
        "needs_canvas_upload": needs_upload,
        "ref_image": ref_image,
        "sha256": sha,
        "owner_id": owner_id,
        "aliases": aliases,
        "essential": bool(essential),
        "priority": prio,
        "is_clutter": is_clutter,
        "prompt_only": bool(raw.get("prompt_only")) or kind == "style_note",
        "sku_filename": sku_filename,
        "explicit_node_supplied": bool(raw_nid),
    }


def _entity_identity_keys(ent: dict[str, Any]) -> list[tuple[str, str]]:
    """Produce deterministic deduplication keys for an entity."""
    keys: list[tuple[str, str]] = []
    if ent["sha256"]:
        keys.append(("sha256", ent["sha256"]))
    if ent.get("explicit_node_supplied") and ent["node_id"]:
        keys.append(("node_id", ent["node_id"].lower()))
    if ent["ref_image"]:
        norm_path = ent["ref_image"].replace("\\", "/").lower()
        keys.append(("ref_path", norm_path))
        if ent["kind"] == "sku_cutout" and ent["sku_filename"]:
            keys.append(("sku_file", ent["sku_filename"].lower()))
    if ent["kind"] == "sku_cutout" and ent["sku_filename"]:
        keys.append(("sku_file", ent["sku_filename"].lower()))

    canon_name = _slug_token(ent["label"], "")
    if canon_name:
        keys.append(("kind_name", f"{ent['kind']}::{canon_name}"))
    if ent["entity_id"]:
        keys.append(("kind_id", f"{ent['kind']}::{ent['entity_id']}"))
    for al in ent.get("aliases", []):
        al_tok = _slug_token(al, "")
        if al_tok:
            keys.append(("kind_name", f"{ent['kind']}::{al_tok}"))
    return keys


def _score_entity_richness(ent: dict[str, Any]) -> tuple[int, int, int, int, int]:
    return (
        1 if (ent["kind"] == "sku_cutout" and _is_valid_sku_cutout(ent["sku_filename"])) else 0,
        1 if ent.get("explicit_node_supplied") else 0,
        1 if ent["ref_image"] else 0,
        1 if ent["sha256"] else 0,
        int(ent["priority"]),
    )


def deduplicate_entities(
    raw_entities: list[Any],
    shot_sku_ref: str = "",
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str]]:
    """
    Normalize and deduplicate entities by SHA-256, node_id, ref_image path, SKU name, or alias/name.
    Returns (deduped_entities, dedup_log, conflict_errors).
    """
    normalized = [_normalize_entity(e, idx, shot_sku_ref) for idx, e in enumerate(raw_entities)]

    # Inject shot-level sku_ref if valid and not already represented in entities
    if shot_sku_ref and _is_valid_sku_cutout(shot_sku_ref):
        sku_base = _sku_basename(shot_sku_ref)
        already = any(
            e["kind"] == "sku_cutout" and _sku_basename(e["sku_filename"] or e["ref_image"]).lower() == sku_base.lower()
            for e in normalized
        )
        if not already:
            normalized.append(_normalize_entity(
                {
                    "entity_id": f"sku_{_slug_token(Path(sku_base).stem, 'sku')}",
                    "label": sku_base,
                    "kind": "sku_cutout",
                    "ref_image": shot_sku_ref,
                    "sku_ref": shot_sku_ref,
                    "essential": True,
                    "priority": 100,
                },
                len(normalized),
                shot_sku_ref,
            ))

    conflicts: list[str] = []
    clusters: list[dict[str, Any]] = []
    key_to_cluster: dict[tuple[str, str], int] = {}
    dedup_log: list[dict[str, Any]] = []

    for ent in normalized:
        keys = _entity_identity_keys(ent)
        matched_idx: int | None = None
        matched_reason = ""
        for k in keys:
            if k in key_to_cluster:
                matched_idx = key_to_cluster[k]
                matched_reason = f"{k[0]}:{k[1]}"
                break

        if matched_idx is None:
            idx = len(clusters)
            ent_copy = dict(ent)
            ent_copy["merged_labels"] = [ent["label"]]
            clusters.append(ent_copy)
            for k in keys:
                key_to_cluster[k] = idx
        else:
            existing = clusters[matched_idx]
            # Detect conflicting different SKU cutouts sharing the same node_id or sha256
            if (
                existing["kind"] == "sku_cutout"
                and ent["kind"] == "sku_cutout"
                and existing["sku_filename"]
                and ent["sku_filename"]
                and existing["sku_filename"].lower() != ent["sku_filename"].lower()
            ):
                conflicts.append(
                    f"BLOCKED_SKU_IDENTITY_CONFLICT({existing['sku_filename']} vs {ent['sku_filename']} on {matched_reason})"
                )
                continue

            # Merge richer attributes into winner
            if _score_entity_richness(ent) > _score_entity_richness(existing):
                winner, loser = dict(ent), existing
                winner["merged_labels"] = list(dict.fromkeys([*existing.get("merged_labels", []), ent["label"]]))
            else:
                winner, loser = existing, ent
                winner["merged_labels"] = list(dict.fromkeys([*existing.get("merged_labels", []), ent["label"]]))

            for field in ("sha256", "ref_image", "owner_id", "sku_filename"):
                if not winner.get(field) and loser.get(field):
                    winner[field] = loser[field]
            if not winner.get("explicit_node_supplied") and loser.get("explicit_node_supplied"):
                winner["node_id"] = loser["node_id"]
                winner["explicit_node_supplied"] = True
                winner["needs_canvas_upload"] = False
            winner["essential"] = bool(winner["essential"] or loser["essential"])
            winner["aliases"] = list(dict.fromkeys([*winner.get("aliases", []), *loser.get("aliases", []), loser["label"]]))
            clusters[matched_idx] = winner
            for k in _entity_identity_keys(winner):
                key_to_cluster[k] = matched_idx

            dedup_log.append({
                "kept_entity_id": winner["entity_id"],
                "kept_node_id": winner["node_id"],
                "dropped_label": loser["label"],
                "match_reason": matched_reason,
            })

    return clusters, dedup_log, conflicts


# ---------------------------------------------------------------------------
# Composite Builder (ChatGPT Plus Dự án HTPM)
# ---------------------------------------------------------------------------


def _chatgpt_htpm_routing() -> dict[str, Any]:
    return {
        "provider": "chatgpt-htpm",
        "engine_id": "chatgpt::chatgpt-image",
        "project_id": HTPM_PROJECT_ID,
        "project_url": HTPM_PROJECT_URL,
        "max_parallel_tabs": HTPM_MAX_PARALLEL_TABS,
        "tab_open": "createBackgroundPage",
        "bring_to_front": False,
        "delete_conversation_after_download": True,
        "fallback_chain": list(IMAGE_FALLBACK_CHAIN),
    }


def _video_flow_routing(slot_count: int) -> dict[str, Any]:
    return {
        "primary_queue": list(GEMINI_ACCOUNTS),
        "flow_fallback": {
            "engine_id": "flow::flow-omni-1.2-flash",
            "videoMode": "reference",
            "accounts_order": list(FLOW_ACCOUNTS),
            "ingredients_count": slot_count,
            "tab_open": "createBackgroundPage",
            "bring_to_front": False,
        },
        "final_fallback": "muse::muse-video",
        "dual_formats": [dict(f) for f in VIDEO_DUAL_FORMATS],
    }


def _make_composite_entity(
    comp_kind: str,
    members: list[dict[str, Any]],
    brand: str,
    avpm_enforced: bool,
    empty_desk_lock: bool,
    composite_registry: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Create or reuse a cross-shot deduplicated ChatGPT HTPM composite reference entity."""
    member_sigs = sorted(
        f"{m['kind']}:{m['entity_id']}:{m['node_id']}:{m.get('ref_image', '')}"
        for m in members
    )
    sig_raw = f"{comp_kind}|avpm={avpm_enforced}|desk={empty_desk_lock}|" + "|".join(member_sigs)
    sig_hash = hashlib.sha1(sig_raw.encode("utf-8")).hexdigest()[:10]
    comp_id = f"comp_{comp_kind}_{sig_hash}"
    comp_node_id = f"node_{comp_id}"
    joined_labels = " + ".join(m["label"] for m in members)

    if comp_id not in composite_registry:
        prompt_parts = [
            f"Tạo 1 ảnh tham chiếu hợp nhất ({comp_kind}) gồm: {joined_labels}."
        ]
        if comp_kind == "char_sheet":
            prompt_parts.append("Giữ đồng nhất 100% gương mặt, kiểu tóc, trang phục và phụ kiện trên nền trung tính sạch.")
        elif comp_kind == "env_prop":
            prompt_parts.append("Không gian sạch sẽ gọn gàng đúng tỉ lệ thực tế, không thêm chai lọ giả.")
        elif comp_kind == "char_env_anchor":
            prompt_parts.append("Đặt nhân vật đúng tự nhiên trong bối cảnh này để khóa ánh sáng và tỷ lệ khung hình.")
        elif comp_kind == "group_cast":
            prompt_parts.append("Đặt các nhân vật trong cùng khung hình tự nhiên giữ rõ gương mặt từng người.")
        if empty_desk_lock:
            prompt_parts.append("Khóa mặt bàn hoàn toàn trống trơn sạch sẽ, 0 chai lọ không nhãn, 0 hộp giả.")
        if avpm_enforced:
            prompt_parts.append("Ánh sáng tự nhiên trong sạch, bề mặt lì tinh tế, giữ nguyên độ mộc tự nhiên.")

        comp_prompt = " ".join(prompt_parts)
        if avpm_enforced:
            comp_prompt, _ = _strip_bling_text(comp_prompt)

        composite_registry[comp_id] = {
            "composite_id": comp_id,
            "composite_kind": comp_kind,
            "target_node_id": comp_node_id,
            "label": f"Composite ({joined_labels})",
            "brand": brand,
            "member_entities": [
                {
                    "entity_id": m["entity_id"],
                    "kind": m["kind"],
                    "label": m["label"],
                    "source_node_id": m["node_id"],
                    "ref_image": m.get("ref_image", ""),
                }
                for m in members
            ],
            "prompt": comp_prompt,
            "reused_by_shots": [],
            "provider_routing": _chatgpt_htpm_routing(),
        }

    return {
        "entity_id": comp_id,
        "label": f"[{comp_kind}] {joined_labels}",
        "kind": "person" if comp_kind in {"char_sheet", "char_env_anchor", "group_cast"} else "setting",
        "node_id": comp_node_id,
        "needs_canvas_upload": True,
        "ref_image": f"{comp_id}.png",
        "sha256": "",
        "owner_id": members[0].get("owner_id") or members[0]["entity_id"],
        "aliases": [],
        "essential": True,
        "priority": max(m["priority"] for m in members),
        "is_clutter": False,
        "prompt_only": False,
        "sku_filename": "",
        "is_composite": True,
        "composite_id": comp_id,
        "composite_members": [m["label"] for m in members],
    }


def _pack_non_sku_to_limit(
    entities: list[dict[str, Any]],
    max_slots: int,
    brand: str,
    avpm_enforced: bool,
    empty_desk_lock: bool,
    composite_registry: dict[str, dict[str, Any]],
    compression_actions: list[str],
    shot_id: str,
) -> list[dict[str, Any]]:
    """
    Pack a list of entities (without splitting shot) down toward `max_slots` using:
      1. char_subasset -> owner person (or sole person)
      2. setting + prop -> COMP_ENV (or multiple props -> COMP_ENV)
      3. person + setting -> COMP_ANCHOR when still > max_slots
      4. multi-person group -> COMP_GROUP when len(persons) >= 2 and still > max_slots
    Note: Immutable `sku_cutout` entities are NEVER merged into AI composites.
    """
    cur = list(entities)

    # Step 1: Merge character_subasset (outfit/hair/pose) into its owner person
    persons = [e for e in cur if e["kind"] == "person"]
    subassets = [e for e in cur if e["kind"] == "character_subasset"]
    if subassets and persons:
        by_owner: dict[str, dict[str, Any]] = {p["entity_id"]: p for p in persons}
        by_name: dict[str, dict[str, Any]] = {_slug_token(p["label"], ""): p for p in persons}
        grouped_subs: dict[str, list[dict[str, Any]]] = {}
        unassigned_subs: list[dict[str, Any]] = []
        for sub in subassets:
            oid = sub.get("owner_id", "")
            target = by_owner.get(oid) or by_name.get(oid)
            if target is None and len(persons) == 1:
                target = persons[0]
            if target is not None:
                grouped_subs.setdefault(target["entity_id"], []).append(sub)
            else:
                unassigned_subs.append(sub)

        if grouped_subs:
            new_cur: list[dict[str, Any]] = []
            consumed_sub_ids = {id(s) for subs in grouped_subs.values() for s in subs}
            for item in cur:
                if id(item) in consumed_sub_ids:
                    continue
                if item["kind"] == "person" and item["entity_id"] in grouped_subs:
                    subs = grouped_subs[item["entity_id"]]
                    comp = _make_composite_entity(
                        "char_sheet", [item, *subs], brand, avpm_enforced, empty_desk_lock, composite_registry
                    )
                    composite_registry[comp["composite_id"]]["reused_by_shots"].append(shot_id)
                    compression_actions.append(
                        f"char_subasset_merge:{item['label']}+{[s['label'] for s in subs]}->{comp['composite_id']}"
                    )
                    new_cur.append(comp)
                else:
                    new_cur.append(item)
            cur = new_cur

    if len(cur) <= max_slots:
        return cur

    # Step 2: Merge setting + non-SKU props (or multiple settings/props) into COMP_ENV
    env_items = [e for e in cur if e["kind"] in {"setting", "prop"}]
    if len(env_items) >= 2:
        comp_env = _make_composite_entity(
            "env_prop", env_items, brand, avpm_enforced, empty_desk_lock, composite_registry
        )
        composite_registry[comp_env["composite_id"]]["reused_by_shots"].append(shot_id)
        compression_actions.append(
            f"env_prop_merge:{[e['label'] for e in env_items]}->{comp_env['composite_id']}"
        )
        env_ids = {id(e) for e in env_items}
        kept_env = False
        rebuilt: list[dict[str, Any]] = []
        for item in cur:
            if id(item) in env_ids:
                if not kept_env:
                    rebuilt.append(comp_env)
                    kept_env = True
            else:
                rebuilt.append(item)
        cur = rebuilt

    if len(cur) <= max_slots:
        return cur

    # Step 3: Merge primary person + setting into COMP_ANCHOR (only if non-SKU overflow remains)
    persons_now = [e for e in cur if e["kind"] == "person"]
    settings_now = [e for e in cur if e["kind"] in {"setting", "prop"}]
    if persons_now and settings_now:
        anchor_members = [persons_now[0], settings_now[0]]
        comp_anchor = _make_composite_entity(
            "char_env_anchor", anchor_members, brand, avpm_enforced, empty_desk_lock, composite_registry
        )
        composite_registry[comp_anchor["composite_id"]]["reused_by_shots"].append(shot_id)
        compression_actions.append(
            f"char_env_merge:{[m['label'] for m in anchor_members]}->{comp_anchor['composite_id']}"
        )
        drop_ids = {id(anchor_members[0]), id(anchor_members[1])}
        inserted = False
        rebuilt = []
        for item in cur:
            if id(item) in drop_ids:
                if not inserted:
                    rebuilt.append(comp_anchor)
                    inserted = True
            else:
                rebuilt.append(item)
        cur = rebuilt

    if len(cur) <= max_slots:
        return cur

    # Step 4: Merge multiple persons into COMP_GROUP (pair/group fusion) until <= max_slots
    while len(cur) > max_slots:
        merge_candidates = [e for e in cur if e["kind"] != "sku_cutout"]
        if len(merge_candidates) < 2:
            break
        # Prefer merging last two non-SKU items (e.g. secondary people)
        a, b = merge_candidates[-2], merge_candidates[-1]
        comp_kind = "group_cast" if (a["kind"] == "person" and b["kind"] == "person") else "char_env_anchor"
        comp_grp = _make_composite_entity(
            comp_kind, [a, b], brand, avpm_enforced, empty_desk_lock, composite_registry
        )
        composite_registry[comp_grp["composite_id"]]["reused_by_shots"].append(shot_id)
        compression_actions.append(f"group_merge:{a['label']}+{b['label']}->{comp_grp['composite_id']}")
        drop_ids = {id(a), id(b)}
        inserted = False
        rebuilt = []
        for item in cur:
            if id(item) in drop_ids:
                if not inserted:
                    rebuilt.append(comp_grp)
                    inserted = True
            else:
                rebuilt.append(item)
        cur = rebuilt

    # Finalize unique reused_by_shots lists
    for comp in composite_registry.values():
        comp["reused_by_shots"] = list(dict.fromkeys(comp["reused_by_shots"]))

    return cur


# ---------------------------------------------------------------------------
# Shot Packing & J-Cut / Coverage Splitter
# ---------------------------------------------------------------------------


def _build_ingredient_slots(entities: list[dict[str, Any]]) -> list[dict[str, Any]]:
    slots: list[dict[str, Any]] = []
    for idx, ent in enumerate(entities, start=1):
        nid = ent["node_id"]
        slots.append({
            "slot_index": idx,
            "entity_id": ent["entity_id"],
            "node_id": nid,
            "mention_token": f"@[node:{nid}]",
            "kind": ent["kind"],
            "label": ent["label"],
            "ref_image": ent.get("ref_image", ""),
            "is_composite": bool(ent.get("is_composite", False)),
            "composite_id": ent.get("composite_id"),
            "is_locked_sku": ent["kind"] == "sku_cutout",
            "needs_canvas_upload": bool(ent.get("needs_canvas_upload", False)),
        })
    return slots


def _compose_packed_prompt(
    base_prompt: str,
    slots: list[dict[str, Any]],
    offloaded_notes: list[str],
    empty_desk_lock: bool,
    avpm_enforced: bool,
    zero_lip_sync: bool = False,
) -> str:
    mentions = " ".join(s["mention_token"] for s in slots)
    parts: list[str] = [base_prompt.strip()]
    if offloaded_notes:
        parts.append("Chi tiết ánh sáng/không khí: " + "; ".join(offloaded_notes))
    if empty_desk_lock:
        parts.append("Khóa bàn trống: trên mặt bàn hoàn toàn trống trơn sạch sẽ, 0 chai lọ không nhãn, 0 hộp giả")
    if avpm_enforced:
        parts.append("Ánh sáng tự nhiên trong sạch, bề mặt lì tinh tế, giữ nguyên độ mộc tự nhiên")
    if zero_lip_sync:
        parts.append("Zero Lip-Sync")
    if mentions:
        parts.append(f"Thành phần: {mentions}")
    out = ". ".join(p.rstrip(". ") for p in parts if p.strip()) + "."
    if avpm_enforced:
        out, _ = _strip_bling_text(out)
    return out


def _make_render_shot_entry(
    render_shot_id: str,
    source_shot_id: str,
    split_role: str,
    shot_size: str,
    seconds: float,
    prompt_text: str,
    slots: list[dict[str, Any]],
    max_slots: int,
    has_product: bool,
    sku_ref: str | None,
    empty_desk_lock: bool,
    desk_reason: str,
    stripped_clutter: list[str],
    jcut_info: dict[str, Any],
    avpm_enforced: bool,
    bling_stripped: list[str],
    dedup_log: list[dict[str, Any]],
    offloaded_notes: list[str],
    compression_actions: list[str],
) -> dict[str, Any]:
    return {
        "render_shot_id": render_shot_id,
        "source_shot_id": source_shot_id,
        "split_role": split_role,
        "shot_size": shot_size,
        "seconds": seconds,
        "has_product": has_product,
        "sku_ref": sku_ref,
        "slots_used": len(slots),
        "max_slots": max_slots,
        "ingredient_slots": slots,
        "flow_mentions": [s["mention_token"] for s in slots],
        "referenceNodeIds": [s["node_id"] for s in slots],
        "packed_prompt": prompt_text,
        "jcut": jcut_info,
        "empty_desk_lock": {
            "applied": empty_desk_lock,
            "reason": desk_reason,
            "stripped_clutter": stripped_clutter,
        },
        "avpm_zero_bling": {
            "enforced": avpm_enforced,
            "clean_after": not bool(BLING_EFFECT_RE.search(prompt_text)) if avpm_enforced else True,
            "stripped_terms": bling_stripped,
        },
        "dedup_merged": dedup_log,
        "offloaded_to_prompt": offloaded_notes,
        "compression_actions": compression_actions,
        "video_routing": _video_flow_routing(len(slots)),
    }


def _pack_single_shot(
    raw_shot: dict[str, Any],
    shot_idx: int,
    max_slots: int,
    batch_brand: str,
    allow_jcut_split_default: bool,
    lock_empty_desk_multi_default: bool,
    composite_registry: dict[str, dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    """Process and pack one shot. Returns (packed_render_shots, blocked_record_or_None)."""
    shot_id = _norm_str(raw_shot.get("id") or raw_shot.get("shot_id"))
    raw_prompt = _norm_str(raw_shot.get("prompt") or raw_shot.get("description"))
    brand = _norm_str(raw_shot.get("brand") or batch_brand)
    avpm_enforced = _is_avpm_brand(brand, raw_shot.get("client"), raw_shot.get("campaign"))

    blocking_errors: list[str] = []
    if not shot_id:
        shot_id = f"SHOT_{shot_idx + 1}"
        blocking_errors.append("BLOCKED_MISSING_SHOT_ID")
    if not raw_prompt:
        blocking_errors.append("BLOCKED_MISSING_PROMPT")

    video_mode = _norm_str(raw_shot.get("videoMode") or raw_shot.get("video_mode") or "reference").lower()
    if video_mode in {"frames", "frame", "start_end", "khung_hinh"}:
        blocking_errors.append("BLOCKED_FLOW_FORBIDDEN_FRAMES_MODE")

    seconds = raw_shot.get("seconds", raw_shot.get("duration", 4))
    if isinstance(seconds, bool) or not isinstance(seconds, (int, float)) or not (1 <= seconds <= 10):
        blocking_errors.append(f"BLOCKED_INVALID_SECONDS({seconds})")
        seconds = 4

    # AVPM 0% Bling guard
    if avpm_enforced and (raw_shot.get("enable_bling") is True or raw_shot.get("bling") is True):
        blocking_errors.append("BLOCKED_AVPM_ZERO_BLING_VIOLATION")

    # 9:16 Safe Zone check on shot overlay boxes
    shot_boxes = _as_list(raw_shot.get("overlay_boxes"))
    safe_zone_violations = validate_safe_zone_9x16_boxes(shot_boxes) if shot_boxes else []
    if safe_zone_violations:
        blocking_errors.append(f"BLOCKED_9X16_SAFE_ZONE_VIOLATION({len(safe_zone_violations)})")

    # Final delivery filename check if provided
    shot_finals = _as_list(raw_shot.get("final_deliveries"))
    final_checks = _check_final_deliveries(shot_finals) if shot_finals else []
    if any(not fc["valid"] for fc in final_checks):
        blocking_errors.append("BLOCKED_FINAL_DELIVERY_NAME_INVALID")

    # Gather raw entities + validate SKU cutout rule
    raw_entities = _as_list(raw_shot.get("entities") or raw_shot.get("ingredients") or raw_shot.get("refs"))
    shot_sku_ref = _norm_str(raw_shot.get("sku_ref"))
    has_product_flag = raw_shot.get("has_product")

    # Infer has_product if SKU entities or sku_ref exist
    has_sku_entity_hint = any(
        isinstance(e, dict) and KIND_ALIASES.get(_norm_str(e.get("kind") or e.get("type") or e.get("role")).lower()) == "sku_cutout"
        for e in raw_entities
    ) or any(isinstance(e, str) and _is_valid_sku_cutout(e) for e in raw_entities)

    has_product = bool(has_product_flag or shot_sku_ref or has_sku_entity_hint)
    if has_product_flag is False:
        has_product = False

    deduped, dedup_log, sku_conflicts = deduplicate_entities(raw_entities, shot_sku_ref)
    blocking_errors.extend(sku_conflicts)

    sku_entities = [e for e in deduped if e["kind"] == "sku_cutout"]
    if has_product:
        if not shot_sku_ref and not sku_entities:
            blocking_errors.append("BLOCKED_NO_SKU_REF")
        else:
            invalid_skus = [
                s for s in ([shot_sku_ref] if shot_sku_ref else []) + [e["sku_filename"] or e["ref_image"] or e["label"] for e in sku_entities]
                if s and not _is_valid_sku_cutout(s)
            ]
            if invalid_skus:
                blocking_errors.append(f"BLOCKED_SKU_REF_NOT_CUTOUT({','.join(invalid_skus)})")

    if blocking_errors:
        return [], {
            "shot_id": shot_id,
            "status": "BLOCKED",
            "errors": blocking_errors,
            "safe_zone_violations": safe_zone_violations,
            "final_delivery_checks": final_checks,
        }

    # Sanitize AVPM Bling across prompt & entity labels
    bling_stripped: list[str] = []
    clean_prompt = raw_prompt
    if avpm_enforced:
        clean_prompt, p_bling = _strip_bling_text(clean_prompt)
        bling_stripped.extend(p_bling)
        for ent in deduped:
            ent["label"], e_bling = _strip_bling_text(ent["label"])
            bling_stripped.extend(e_bling)
        for tag_key in ("effects", "overlays", "style_tags", "tags"):
            for entry in _as_list(raw_shot.get(tag_key)):
                _, t_bling = _strip_bling_text(_norm_str(entry))
                bling_stripped.extend(t_bling)
        bling_stripped = list(dict.fromkeys(bling_stripped))

    # Determine person count & desk context
    explicit_persons = _to_int(raw_shot.get("person_count")) or 0
    entity_persons = sum(1 for e in deduped if e["kind"] == "person")
    effective_person_count = max(explicit_persons, entity_persons)

    has_desk_context = bool(
        raw_shot.get("is_consultation_desk")
        or raw_shot.get("has_desk")
        or DESK_CONTEXT_RE.search(clean_prompt)
        or any(DESK_CONTEXT_RE.search(e["label"]) for e in deduped)
        or effective_person_count >= 2
    )

    # Offload style_note entities to prompt text (0 slots)
    offloaded_notes: list[str] = []
    non_style: list[dict[str, Any]] = []
    for ent in deduped:
        if ent.get("prompt_only") or ent["kind"] == "style_note":
            offloaded_notes.append(ent["label"])
        else:
            non_style.append(ent)

    # Prune clutter entities when Empty Desk Lock applies (2-3 person scene OR desk without locked SKU)
    stripped_clutter: list[str] = []
    empty_desk_candidate = (
        (effective_person_count >= 2 and lock_empty_desk_multi_default)
        or (has_desk_context and not has_product)
    )
    filtered: list[dict[str, Any]] = []
    for ent in non_style:
        if ent.get("is_clutter"):
            stripped_clutter.append(ent["label"])
        else:
            filtered.append(ent)
    if stripped_clutter or empty_desk_candidate:
        clean_prompt, p_clutter = _strip_desk_clutter_text(clean_prompt)
        stripped_clutter.extend(p_clutter)
        stripped_clutter = list(dict.fromkeys(stripped_clutter))

    # Decide J-Cut SKU close-up split
    allow_jcut = raw_shot.get("allow_jcut_split")
    if allow_jcut is None:
        allow_jcut = allow_jcut_split_default
    force_jcut = bool(raw_shot.get("force_jcut_sku_split"))
    jcut_lead = float(raw_shot.get("jcut_audio_lead_sec", DEFAULT_JCUT_AUDIO_LEAD_SEC))

    sku_list = [e for e in filtered if e["kind"] == "sku_cutout"]
    non_sku_list = [e for e in filtered if e["kind"] != "sku_cutout"]

    # Estimate slot count after safe Tier-2 merges (char+subasset -> 1/person, setting+props -> 1/env)
    persons_only = [e for e in non_sku_list if e["kind"] == "person"]
    subs_only = [e for e in non_sku_list if e["kind"] == "character_subasset"]
    env_props_only = [e for e in non_sku_list if e["kind"] in {"setting", "prop"}]
    unowned_subs = [s for s in subs_only if not s.get("owner_id") and len(persons_only) != 1]
    estimated_after_safe_merge = (
        len(persons_only)
        + len(unowned_subs)
        + (1 if env_props_only else 0)
        + len(sku_list)
    )

    should_jcut_split = bool(
        has_product
        and sku_list
        and allow_jcut
        and (
            force_jcut
            or (effective_person_count >= 2 and (len(persons_only) + (1 if env_props_only else 0) + len(sku_list)) > max_slots)
            or (estimated_after_safe_merge > max_slots and len(non_sku_list) >= 1 and max_slots >= 2)
        )
    )

    shot_size = _detect_shot_size(clean_prompt, _norm_str(raw_shot.get("shot_size")))
    rendered_shots: list[dict[str, Any]] = []

    if should_jcut_split:
        # 1) Split duration cleanly
        orig_sec = float(seconds)
        jcut_sec = min(3.0, max(2.0, round(orig_sec * 0.35)))
        main_sec = max(2.0, round(orig_sec - jcut_sec, 2))
        if orig_sec < 4:
            main_sec = orig_sec
            jcut_sec = 2.0

        # 2) Shot A: Main multi-person / dialogue scene with Empty Desk Lock (0 fake boxes, 0 SKU)
        main_prompt_base = PRODUCT_ACTION_PHRASE_RE.sub("", clean_prompt).strip()
        main_prompt_base = re.sub(r"\s{2,}", " ", main_prompt_base).strip(" ,.")
        if not main_prompt_base:
            main_prompt_base = clean_prompt

        main_empty_desk = True
        desk_reason = (
            f"empty_desk_lock_{effective_person_count}_person_jcut_sku_split"
            if effective_person_count >= 2
            else "empty_desk_lock_jcut_sku_split"
        )
        main_actions: list[str] = []
        packed_main = _pack_non_sku_to_limit(
            non_sku_list,
            max_slots=max_slots,
            brand=brand,
            avpm_enforced=avpm_enforced,
            empty_desk_lock=main_empty_desk,
            composite_registry=composite_registry,
            compression_actions=main_actions,
            shot_id=f"{shot_id}_A_MAIN",
        )

        # If main shot STILL > max_slots (e.g. max_slots=1 or 4+ distinct non-mergeable subjects), split coverage
        main_chunks = [packed_main[i : i + max_slots] for i in range(0, max(1, len(packed_main)), max_slots)]
        for c_idx, chunk in enumerate(main_chunks):
            sub_id = f"{shot_id}_A_MAIN" if len(main_chunks) == 1 else f"{shot_id}_A{c_idx + 1}_MAIN"
            sub_sec = main_sec if len(main_chunks) == 1 else max(2.0, round(main_sec / len(main_chunks), 2))
            slots_a = _build_ingredient_slots(chunk)
            prompt_a = _compose_packed_prompt(
                main_prompt_base,
                slots_a,
                offloaded_notes,
                empty_desk_lock=main_empty_desk,
                avpm_enforced=avpm_enforced,
                zero_lip_sync=False,
            )
            rendered_shots.append(
                _make_render_shot_entry(
                    render_shot_id=sub_id,
                    source_shot_id=shot_id,
                    split_role="main_dialogue_empty_desk",
                    shot_size="Tr" if shot_size == "C" else shot_size,
                    seconds=sub_sec,
                    prompt_text=prompt_a,
                    slots=slots_a,
                    max_slots=max_slots,
                    has_product=False,
                    sku_ref=None,
                    empty_desk_lock=main_empty_desk,
                    desk_reason=desk_reason,
                    stripped_clutter=stripped_clutter,
                    jcut_info={"enabled": False, "audio_lead_sec": 0.0, "cut_from_shot": None},
                    avpm_enforced=avpm_enforced,
                    bling_stripped=bling_stripped,
                    dedup_log=dedup_log,
                    offloaded_notes=offloaded_notes,
                    compression_actions=main_actions,
                )
            )

        # 3) Shot B: J-Cut Close-up SKU Shot (C) holding locked SP_*_CUTOUT.png
        primary_sku = sku_list[0]
        jcut_entities: list[dict[str, Any]] = [primary_sku]
        presenter_candidates = [e for e in packed_main if e["kind"] == "person"]
        if presenter_candidates and len(jcut_entities) < max_slots:
            jcut_entities.append(presenter_candidates[0])
        surface_candidates = [e for e in packed_main if e["kind"] in {"setting", "prop"}]
        if surface_candidates and len(jcut_entities) < max_slots:
            jcut_entities.append(surface_candidates[0])

        # Include extra SKUs in additional J-cut slots if shot had >1 distinct SKU
        if len(sku_list) > 1:
            for extra_sku in sku_list[1:]:
                if len(jcut_entities) < max_slots:
                    jcut_entities.insert(1, extra_sku)
                    jcut_entities = jcut_entities[:max_slots]

        slots_b = _build_ingredient_slots(jcut_entities)
        sku_name = primary_sku["sku_filename"] or _sku_basename(shot_sku_ref)
        jcut_base_prompt = (
            f"Cận cảnh (C) J-Cut sắc nét sản phẩm thật {sku_name} đặt trang trọng trên bề mặt sạch tối giản "
            f"cùng bàn tay chuyên gia tư vấn, ánh sáng tự nhiên dịu"
        )
        prompt_b = _compose_packed_prompt(
            jcut_base_prompt,
            slots_b,
            offloaded_notes=[],
            empty_desk_lock=False,
            avpm_enforced=avpm_enforced,
            zero_lip_sync=True,
        )
        last_main_id = rendered_shots[-1]["render_shot_id"]
        rendered_shots.append(
            _make_render_shot_entry(
                render_shot_id=f"{shot_id}_B_JCUT_SKU",
                source_shot_id=shot_id,
                split_role="jcut_sku_closeup",
                shot_size="C",
                seconds=jcut_sec,
                prompt_text=prompt_b,
                slots=slots_b,
                max_slots=max_slots,
                has_product=True,
                sku_ref=sku_name,
                empty_desk_lock=False,
                desk_reason="jcut_sku_hero_closeup_clean_surface",
                stripped_clutter=stripped_clutter,
                jcut_info={
                    "enabled": True,
                    "audio_lead_sec": jcut_lead,
                    "cut_from_shot": last_main_id,
                },
                avpm_enforced=avpm_enforced,
                bling_stripped=bling_stripped,
                dedup_log=[],
                offloaded_notes=[],
                compression_actions=["jcut_sku_split_closeup"],
            )
        )
        return rendered_shots, None

    # No J-Cut SKU split needed: compress non-SKU entities to fit with immutable SKU slots
    compression_actions: list[str] = []
    if len(filtered) > max_slots:
        if sku_list and len(sku_list) <= max_slots:
            budget_non_sku = max_slots - len(sku_list)
            if budget_non_sku >= 1 and non_sku_list:
                packed_non_sku = _pack_non_sku_to_limit(
                    non_sku_list,
                    max_slots=budget_non_sku,
                    brand=brand,
                    avpm_enforced=avpm_enforced,
                    empty_desk_lock=empty_desk_candidate,
                    composite_registry=composite_registry,
                    compression_actions=compression_actions,
                    shot_id=shot_id,
                )
                packed_all = [*packed_non_sku, *sku_list]
            else:
                packed_all = [*non_sku_list, *sku_list]
        else:
            packed_all = _pack_non_sku_to_limit(
                filtered,
                max_slots=max_slots,
                brand=brand,
                avpm_enforced=avpm_enforced,
                empty_desk_lock=empty_desk_candidate,
                composite_registry=composite_registry,
                compression_actions=compression_actions,
                shot_id=shot_id,
            )
    else:
        # Still try merging character_subassets cleanly when >0 subassets exist
        if any(e["kind"] == "character_subasset" for e in non_sku_list) and any(e["kind"] == "person" for e in non_sku_list):
            packed_non_sku = _pack_non_sku_to_limit(
                non_sku_list,
                max_slots=max(1, max_slots - len(sku_list)),
                brand=brand,
                avpm_enforced=avpm_enforced,
                empty_desk_lock=empty_desk_candidate,
                composite_registry=composite_registry,
                compression_actions=compression_actions,
                shot_id=shot_id,
            )
            packed_all = [*packed_non_sku, *sku_list]
        else:
            packed_all = list(filtered)

    # Guarantee <= max_slots even in extreme overflow via coverage split
    if len(packed_all) <= max_slots:
        slots = _build_ingredient_slots(packed_all)
        desk_reason = (
            f"empty_desk_lock_{effective_person_count}_person_clean_table"
            if (effective_person_count >= 2 and empty_desk_candidate)
            else ("empty_desk_lock_no_product_desk" if empty_desk_candidate else "sku_locked_single_shot")
        )
        sku_out = sku_list[0]["sku_filename"] if sku_list else (shot_sku_ref or None)
        prompt_out = _compose_packed_prompt(
            clean_prompt,
            slots,
            offloaded_notes,
            empty_desk_lock=empty_desk_candidate,
            avpm_enforced=avpm_enforced,
            zero_lip_sync=False,
        )
        rendered_shots.append(
            _make_render_shot_entry(
                render_shot_id=shot_id,
                source_shot_id=shot_id,
                split_role="single",
                shot_size=shot_size,
                seconds=float(seconds),
                prompt_text=prompt_out,
                slots=slots,
                max_slots=max_slots,
                has_product=bool(sku_list or has_product),
                sku_ref=sku_out,
                empty_desk_lock=empty_desk_candidate,
                desk_reason=desk_reason,
                stripped_clutter=stripped_clutter,
                jcut_info={"enabled": False, "audio_lead_sec": 0.0, "cut_from_shot": None},
                avpm_enforced=avpm_enforced,
                bling_stripped=bling_stripped,
                dedup_log=dedup_log,
                offloaded_notes=offloaded_notes,
                compression_actions=compression_actions,
            )
        )
    else:
        chunks = [packed_all[i : i + max_slots] for i in range(0, len(packed_all), max_slots)]
        per_sec = max(2.0, round(float(seconds) / len(chunks), 2))
        for idx_c, chunk in enumerate(chunks):
            sub_id = f"{shot_id}_P{idx_c + 1}"
            chunk_skus = [e for e in chunk if e["kind"] == "sku_cutout"]
            slots = _build_ingredient_slots(chunk)
            chunk_empty_desk = empty_desk_candidate or (not chunk_skus and has_desk_context)
            prompt_out = _compose_packed_prompt(
                clean_prompt,
                slots,
                offloaded_notes if idx_c == 0 else [],
                empty_desk_lock=chunk_empty_desk,
                avpm_enforced=avpm_enforced,
                zero_lip_sync=False,
            )
            rendered_shots.append(
                _make_render_shot_entry(
                    render_shot_id=sub_id,
                    source_shot_id=shot_id,
                    split_role="coverage_part",
                    shot_size=shot_size,
                    seconds=per_sec,
                    prompt_text=prompt_out,
                    slots=slots,
                    max_slots=max_slots,
                    has_product=bool(chunk_skus),
                    sku_ref=chunk_skus[0]["sku_filename"] if chunk_skus else None,
                    empty_desk_lock=chunk_empty_desk,
                    desk_reason="coverage_split_under_slot_cap",
                    stripped_clutter=stripped_clutter,
                    jcut_info={"enabled": False, "audio_lead_sec": 0.0, "cut_from_shot": None},
                    avpm_enforced=avpm_enforced,
                    bling_stripped=bling_stripped,
                    dedup_log=dedup_log if idx_c == 0 else [],
                    offloaded_notes=offloaded_notes if idx_c == 0 else [],
                    compression_actions=[*compression_actions, f"coverage_split_{idx_c + 1}_of_{len(chunks)}"],
                )
            )

    return rendered_shots, None


# ---------------------------------------------------------------------------
# Batch Entrypoint
# ---------------------------------------------------------------------------


def pack_shot_entities_batch(
    payload: Any,
    max_slots: int = DEFAULT_MAX_SLOTS,
    brand: str = "",
) -> dict[str, Any]:
    """
    Deduplicate & smart-pack all shots in a JSON payload into Google Flow <= max_slots Ingredients.
    """
    if isinstance(max_slots, bool) or not isinstance(max_slots, int) or not (1 <= max_slots <= FLOW_HARD_MAX_SLOTS):
        raise PackerInputError(
            f"--max-slots phải là số nguyên trong khoảng 1..{FLOW_HARD_MAX_SLOTS} (nhận: {max_slots!r})"
        )

    if isinstance(payload, list):
        shots = payload
        root_meta: dict[str, Any] = {}
    elif isinstance(payload, dict):
        root_meta = payload
        if isinstance(payload.get("shots"), list):
            shots = payload["shots"]
        elif isinstance(payload.get("scenes"), list):
            shots = payload["scenes"]
        elif isinstance(payload.get("jobs"), list):
            shots = payload["jobs"]
        elif "prompt" in payload or "entities" in payload or "ingredients" in payload:
            shots = [payload]
        else:
            raise PackerInputError("JSON đầu vào phải chứa mảng 'shots' (hoặc 'scenes'/'jobs') không rỗng")
    else:
        raise PackerInputError("JSON đầu vào phải là object hoặc mảng shots")

    if not shots:
        raise PackerInputError("Danh sách shots rỗng")

    eff_brand = _norm_str(brand or root_meta.get("brand") or root_meta.get("client") or root_meta.get("campaign"))
    allow_jcut_default = root_meta.get("allow_jcut_split", True)
    lock_desk_default = root_meta.get("lock_empty_desk_multi_person", True)

    batch_boxes = _as_list(root_meta.get("overlay_boxes"))
    batch_safe_zone_violations = validate_safe_zone_9x16_boxes(batch_boxes) if batch_boxes else []
    batch_finals = _as_list(root_meta.get("final_deliveries"))
    batch_final_checks = _check_final_deliveries(batch_finals) if batch_finals else []

    composite_registry: dict[str, dict[str, Any]] = {}
    packed_shots: list[dict[str, Any]] = []
    blocked_shots: list[dict[str, Any]] = []
    seen_shot_ids: set[str] = set()

    for idx, raw_shot in enumerate(shots):
        if not isinstance(raw_shot, dict):
            blocked_shots.append({
                "shot_id": f"#{idx}",
                "status": "BLOCKED",
                "errors": ["BLOCKED_SHOT_NOT_OBJECT"],
            })
            continue
        sid = _norm_str(raw_shot.get("id") or raw_shot.get("shot_id")) or f"SHOT_{idx + 1}"
        if sid in seen_shot_ids:
            blocked_shots.append({
                "shot_id": sid,
                "status": "BLOCKED",
                "errors": ["BLOCKED_DUPLICATE_SHOT_ID"],
            })
            continue
        seen_shot_ids.add(sid)

        rendered, blocked = _pack_single_shot(
            raw_shot=raw_shot,
            shot_idx=idx,
            max_slots=max_slots,
            batch_brand=eff_brand,
            allow_jcut_split_default=bool(allow_jcut_default),
            lock_empty_desk_multi_default=bool(lock_desk_default),
            composite_registry=composite_registry,
        )
        if blocked:
            blocked_shots.append(blocked)
        else:
            packed_shots.extend(rendered)

    date_yymmdd = _norm_str(root_meta.get("date_yymmdd")) or datetime.now(timezone.utc).strftime("%y%m%d")
    title_vi = _norm_str(root_meta.get("title_vi") or root_meta.get("project") or "video hoàn thiện")
    recommended_final = build_standard_final_delivery_paths(
        date_yymmdd=date_yymmdd,
        brand=eff_brand or "Studio",
        title_vi=title_vi,
    )

    cleanup_node_ids = sorted({
        slot["node_id"]
        for sh in packed_shots
        for slot in sh["ingredient_slots"]
        if not slot["is_locked_sku"]
    })

    has_batch_guardrail_fail = bool(
        blocked_shots
        or batch_safe_zone_violations
        or any(not fc["valid"] for fc in batch_final_checks)
    )

    for comp in composite_registry.values():
        comp["reused_by_shots"] = list(dict.fromkeys(comp["reused_by_shots"]))

    jcut_count = sum(1 for sh in packed_shots if sh["split_role"] == "jcut_sku_closeup")
    empty_desk_count = sum(1 for sh in packed_shots if sh["empty_desk_lock"]["applied"])
    dedup_collapsed = sum(len(sh["dedup_merged"]) for sh in packed_shots)

    return {
        "schema": SCHEMA_VERSION,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "project": _norm_str(root_meta.get("project")),
        "brand": eff_brand,
        "avpm_zero_bling_mode": _is_avpm_brand(eff_brand),
        "max_slots": max_slots,
        "summary": {
            "overall_status": "BLOCKED" if has_batch_guardrail_fail else "READY",
            "input_shots": len(shots),
            "packed_render_shots": len(packed_shots),
            "blocked_shots": len(blocked_shots),
            "composite_prep_jobs": len(composite_registry),
            "dedup_entities_collapsed": dedup_collapsed,
            "jcut_sku_splits": jcut_count,
            "empty_desk_locked_shots": empty_desk_count,
            "max_slots_observed": max((sh["slots_used"] for sh in packed_shots), default=0),
        },
        "chatgpt_htpm_composite_prep_jobs": list(composite_registry.values()),
        "packed_shots": packed_shots,
        "blocked_shots": blocked_shots,
        "safe_zone_9x16_audit": {
            "safe_bounds": {
                "width": SAFE_9X16_W,
                "height": SAFE_9X16_H,
                "x_range_lower_half": [SAFE_9X16_LEFT_MIN_X, SAFE_9X16_RIGHT_LOWER_MAX_X],
                "x_range_upper_half": [SAFE_9X16_LEFT_MIN_X, SAFE_9X16_RIGHT_UPPER_MAX_X],
                "y_range": [SAFE_9X16_TOP_MIN_Y, SAFE_9X16_BOTTOM_MAX_Y],
            },
            "batch_violations": batch_safe_zone_violations,
        },
        "final_delivery_checks": batch_final_checks,
        "recommended_final_delivery": recommended_final,
        "canvas_cleanup_handoff": {
            "action": "cleanup_exported_canvas_nodes",
            "node_ids": cleanup_node_ids,
        },
    }


# ---------------------------------------------------------------------------
# Offline Deterministic Self-Test (18 Test Cases)
# ---------------------------------------------------------------------------


def run_self_test() -> int:
    checks: list[tuple[str, bool]] = []

    # T01: Dedup collapses duplicate node_id, sha256, ref_image & normalized alias (5 -> 3 slots, no split)
    t01 = pack_shot_entities_batch({
        "brand": "HTPM",
        "shots": [{
            "id": "S01",
            "prompt": "Chị Hằng cầm hộp SP_LTPLUS_CUTOUT.png trong phòng tư vấn",
            "has_product": True,
            "sku_ref": "SP_LTPLUS_CUTOUT.png",
            "entities": [
                {"id": "e1", "label": "Chị Hằng", "kind": "person", "node_id": "node_hang", "sha256": "a" * 64},
                {"id": "e2", "label": "Chi Hang", "kind": "person", "aliases": ["Chị Hằng"]},
                {"id": "e3", "label": "Chị Hằng bản sao", "kind": "person", "sha256": "a" * 64},
                {"id": "e4", "label": "Phòng tư vấn", "kind": "setting", "node_id": "node_room"},
                {"id": "e5", "label": "SP_LTPLUS_CUTOUT.png", "kind": "sku", "node_id": "node_sku_lt"},
            ],
        }],
    })
    s01 = t01["packed_shots"][0]
    checks.append((
        "T01 dedup collapses duplicates (5 -> 3 slots without split)",
        t01["summary"]["overall_status"] == "READY"
        and len(t01["packed_shots"]) == 1
        and s01["slots_used"] == 3
        and t01["summary"]["dedup_entities_collapsed"] == 2,
    ))

    # T02: Single-person >3 entities (person+outfit+hair + room + SKU) -> char_subasset_merge via ChatGPT HTPM
    t02 = pack_shot_entities_batch({
        "brand": "HTPM",
        "shots": [{
            "id": "S02",
            "prompt": "Chị Hậu tư vấn sản phẩm",
            "has_product": True,
            "sku_ref": "SP_DIEUKINH_CUTOUT.png",
            "entities": [
                {"id": "chi_hau", "label": "Chị Hậu", "kind": "person", "node_id": "node_hau"},
                {"id": "ao", "label": "Áo blazer trắng", "kind": "outfit", "owner_id": "chi_hau"},
                {"id": "toc", "label": "Tóc búi gọn", "kind": "hair", "owner_id": "chi_hau"},
                {"id": "room", "label": "Phòng tư vấn", "kind": "setting", "node_id": "node_room"},
            ],
        }],
    })
    s02 = t02["packed_shots"][0]
    checks.append((
        "T02 1-person char+outfit+hair merges to 1 ChatGPT HTPM composite, preserving SKU direct slot (<=3)",
        t02["summary"]["overall_status"] == "READY"
        and len(t02["packed_shots"]) == 1
        and s02["slots_used"] == 3
        and len(t02["chatgpt_htpm_composite_prep_jobs"]) == 1
        and any(sl["is_locked_sku"] and sl["ref_image"] == "SP_DIEUKINH_CUTOUT.png" for sl in s02["ingredient_slots"]),
    ))

    # T03: 2-person shot + room + SKU (>3) -> auto J-Cut SKU close-up split + Empty Desk Lock on A_MAIN
    t03 = pack_shot_entities_batch({
        "brand": "HTPM",
        "shots": [{
            "id": "S03",
            "prompt": "Chị Hằng và khách hàng ngồi bàn tư vấn cầm hộp SP_LTPLUS_CUTOUT.png",
            "seconds": 6,
            "has_product": True,
            "sku_ref": "SP_LTPLUS_CUTOUT.png",
            "entities": [
                {"id": "p1", "label": "Chị Hằng", "kind": "person", "node_id": "node_hang"},
                {"id": "p2", "label": "Khách hàng nữ", "kind": "person", "node_id": "node_guest"},
                {"id": "rm", "label": "Phòng tư vấn", "kind": "setting", "node_id": "node_room"},
            ],
        }],
    })
    sh_a, sh_b = t03["packed_shots"]
    checks.append((
        "T03 2-person + room + SKU auto-splits J-Cut SKU closeup (C) & locks Empty Desk on A_MAIN",
        len(t03["packed_shots"]) == 2
        and sh_a["split_role"] == "main_dialogue_empty_desk"
        and sh_a["empty_desk_lock"]["applied"] is True
        and sh_a["has_product"] is False
        and sh_a["slots_used"] == 3
        and sh_b["split_role"] == "jcut_sku_closeup"
        and sh_b["shot_size"] == "C"
        and sh_b["jcut"]["enabled"] is True
        and sh_b["jcut"]["audio_lead_sec"] == 0.4
        and "Zero Lip-Sync" in sh_b["packed_prompt"]
        and sh_b["sku_ref"] == "SP_LTPLUS_CUTOUT.png"
        and sh_b["slots_used"] <= 3,
    ))

    # T04: 3-person shot + room + clutter + SKU (6 entities) -> clutter pruned + J-Cut split + A_MAIN compressed <=3
    t04 = pack_shot_entities_batch({
        "brand": "AVPM",
        "shots": [{
            "id": "S04",
            "prompt": "Ba người ngồi bàn tư vấn, trên bàn có vài lọ thuốc không nhãn, nói về sản phẩm",
            "seconds": 8,
            "has_product": True,
            "sku_ref": "SP_PHEQUAN_CUTOUT.png",
            "entities": [
                {"id": "p1", "label": "Chị Hậu", "kind": "person"},
                {"id": "p2", "label": "Bác sĩ Nam", "kind": "person"},
                {"id": "p3", "label": "Khách hàng", "kind": "person"},
                {"id": "rm", "label": "Phòng khám hiện đại", "kind": "setting"},
                {"id": "cl", "label": "Lọ thuốc không nhãn", "kind": "prop", "unlabeled": True},
            ],
        }],
    })
    a04, b04 = t04["packed_shots"]
    checks.append((
        "T04 3-person + room + clutter + SKU prunes clutter, splits J-Cut, compresses A_MAIN <=3 with Empty Desk",
        len(t04["packed_shots"]) == 2
        and a04["slots_used"] <= 3
        and b04["slots_used"] <= 3
        and a04["empty_desk_lock"]["applied"] is True
        and "Lọ thuốc không nhãn" in a04["empty_desk_lock"]["stripped_clutter"]
        and any(s["is_composite"] for s in a04["ingredient_slots"])
        and b04["sku_ref"] == "SP_PHEQUAN_CUTOUT.png",
    ))

    # T05: 2-person non-SKU shot with desk clutter & style_note -> offloads style_note & locks empty desk
    t05 = pack_shot_entities_batch({
        "brand": "AVPM",
        "shots": [{
            "id": "S05",
            "prompt": "Hai người ngồi bàn tư vấn, trên bàn có giấy tờ bừa bộn",
            "has_product": False,
            "entities": [
                {"id": "p1", "label": "Chị Hậu", "kind": "person"},
                {"id": "p2", "label": "Khách hàng", "kind": "person"},
                {"id": "rm", "label": "Phòng tư vấn", "kind": "setting"},
                {"id": "lt", "label": "Ánh sáng ban mai ấm", "kind": "lighting"},
                {"id": "gp", "label": "Giấy tờ bừa bộn", "kind": "prop", "is_clutter": True},
            ],
        }],
    })
    s05 = t05["packed_shots"][0]
    checks.append((
        "T05 2-person non-SKU offloads lighting to prompt, strips clutter, locks Empty Desk (3 slots)",
        len(t05["packed_shots"]) == 1
        and s05["slots_used"] == 3
        and s05["empty_desk_lock"]["applied"] is True
        and "Ánh sáng ban mai ấm" in s05["offloaded_to_prompt"]
        and "Ánh sáng ban mai ấm" in s05["packed_prompt"]
        and "trống trơn sạch sẽ" in s05["packed_prompt"],
    ))

    # T06: Extreme overflow (6 entities, max_slots=2) -> coverage split ensures ALL jobs <= max_slots
    t06 = pack_shot_entities_batch(
        {
            "brand": "HTPM",
            "shots": [{
                "id": "S06",
                "prompt": "Họp nhóm 5 người",
                "seconds": 6,
                "has_product": False,
                "entities": [{"id": f"m{i}", "label": f"Nhân vật {i}", "kind": "person"} for i in range(1, 7)],
            }],
        },
        max_slots=2,
    )
    checks.append((
        "T06 max_slots=2 compresses and never exceeds 2 slots on any output shot",
        t06["summary"]["overall_status"] == "READY"
        and all(sh["slots_used"] <= 2 for sh in t06["packed_shots"]),
    ))

    # T07: Cross-shot composite deduplication reuses 1 ChatGPT HTPM prep job across 2 shots
    t07 = pack_shot_entities_batch({
        "brand": "HTPM",
        "shots": [
            {
                "id": "C1",
                "prompt": "Cảnh 1",
                "entities": [
                    {"id": "hau", "label": "Chị Hậu", "kind": "person", "node_id": "n_hau"},
                    {"id": "ao", "label": "Áo trắng", "kind": "outfit", "owner_id": "hau", "node_id": "n_ao"},
                ],
            },
            {
                "id": "C2",
                "prompt": "Cảnh 2",
                "entities": [
                    {"id": "hau", "label": "Chị Hậu", "kind": "person", "node_id": "n_hau"},
                    {"id": "ao", "label": "Áo trắng", "kind": "outfit", "owner_id": "hau", "node_id": "n_ao"},
                ],
            },
        ],
    })
    checks.append((
        "T07 cross-shot composite deduplication shares 1 ChatGPT HTPM job across C1 and C2",
        len(t07["chatgpt_htpm_composite_prep_jobs"]) == 1
        and t07["chatgpt_htpm_composite_prep_jobs"][0]["reused_by_shots"] == ["C1", "C2"],
    ))

    # T08: SP_*_CUTOUT.png lock blocks missing sku_ref and non-cutout filenames
    t08 = pack_shot_entities_batch({
        "brand": "HTPM",
        "shots": [
            {"id": "NO_SKU", "prompt": "Cầm sản phẩm", "has_product": True, "entities": ["node:hang"]},
            {"id": "FAKE", "prompt": "Cầm hộp", "has_product": True, "sku_ref": "hop_gia.png", "entities": ["node:hang"]},
        ],
    })
    err_map = {b["shot_id"]: b["errors"] for b in t08["blocked_shots"]}
    checks.append((
        "T08 SP_*_CUTOUT.png lock blocks missing SKU and non-cutout filenames",
        t08["summary"]["overall_status"] == "BLOCKED"
        and "BLOCKED_NO_SKU_REF" in err_map["NO_SKU"]
        and any("BLOCKED_SKU_REF_NOT_CUTOUT" in e for e in err_map["FAKE"]),
    ))

    # T09: SKU conflict detection when 2 distinct SKUs share the same node_id
    t09 = pack_shot_entities_batch({
        "brand": "HTPM",
        "shots": [{
            "id": "CONFLICT",
            "prompt": "Hai hộp",
            "has_product": True,
            "entities": [
                {"id": "s1", "label": "SP_A_CUTOUT.png", "kind": "sku", "node_id": "same_node"},
                {"id": "s2", "label": "SP_B_CUTOUT.png", "kind": "sku", "node_id": "same_node"},
            ],
        }],
    })
    checks.append((
        "T09 SKU identity conflict on shared node_id blocked",
        t09["summary"]["overall_status"] == "BLOCKED"
        and any("BLOCKED_SKU_IDENTITY_CONFLICT" in e for e in t09["blocked_shots"][0]["errors"]),
    ))

    # T10: Flow frames mode forbidden & reference mode locked
    t10 = pack_shot_entities_batch({
        "brand": "HTPM",
        "shots": [
            {"id": "F1", "prompt": "Test", "videoMode": "frames"},
            {"id": "F2", "prompt": "Test", "videoMode": "reference", "entities": ["node:a"]},
        ],
    })
    checks.append((
        "T10 Flow videoMode=frames blocked and valid job locks videoMode=reference",
        len(t10["blocked_shots"]) == 1
        and "BLOCKED_FLOW_FORBIDDEN_FRAMES_MODE" in t10["blocked_shots"][0]["errors"]
        and t10["packed_shots"][0]["video_routing"]["flow_fallback"]["videoMode"] == "reference",
    ))

    # T11: AVPM 0% Bling sanitization + enable_bling=True blocking
    t11 = pack_shot_entities_batch({
        "brand": "An Vượng Pharma",
        "shots": [
            {
                "id": "AV_OK",
                "prompt": "Chị Hậu tư vấn nhẹ với bụi vàng Bling và Gold Glitter cùng Partículas douradas",
                "entities": [
                    {"id": "p1", "label": "Chị Hậu lấp lánh vàng", "kind": "person"},
                    {"id": "o1", "label": "Áo dài kim tuyến", "kind": "outfit", "owner_id": "p1"},
                ],
            },
            {
                "id": "AV_BAD",
                "prompt": "Chị Hậu",
                "enable_bling": True,
            },
        ],
    })
    av_ok_sh = t11["packed_shots"][0]
    av_comp_prompt = t11["chatgpt_htpm_composite_prep_jobs"][0]["prompt"]
    checks.append((
        "T11 AVPM 0% Bling strips bling across prompts & composites and blocks enable_bling=True",
        av_ok_sh["avpm_zero_bling"]["enforced"] is True
        and av_ok_sh["avpm_zero_bling"]["clean_after"] is True
        and not BLING_EFFECT_RE.search(av_ok_sh["packed_prompt"])
        and not BLING_EFFECT_RE.search(av_comp_prompt)
        and "BLOCKED_AVPM_ZERO_BLING_VIOLATION" in t11["blocked_shots"][0]["errors"],
    ))

    # T12: Non-AVPM brand keeps avpm_zero_bling=False
    t12 = pack_shot_entities_batch({
        "brand": "HTPM",
        "shots": [{"id": "H1", "prompt": "Cảnh chai tinh chất ánh vàng gold sparkle nhẹ"}],
    })
    checks.append((
        "T12 non-AVPM brand allows studio sparkle without AVPM enforcement",
        t12["avpm_zero_bling_mode"] is False and t12["summary"]["overall_status"] == "READY",
    ))

    # T13: 5 Forbidden Black Zones 9:16 (1080x1920)
    v_ok = validate_safe_zone_9x16_boxes([
        {"label": "hook_upper", "x1": 60, "y1": 260, "x2": 1020, "y2": 520},
        {"label": "sub_lower", "x1": 60, "y1": 1200, "x2": 880, "y2": 1540},
    ])
    v_bad = validate_safe_zone_9x16_boxes([
        {"label": "z1_top", "x1": 100, "y1": 200, "x2": 600, "y2": 400},
        {"label": "z2_bot", "x1": 100, "y1": 1300, "x2": 800, "y2": 1590},
        {"label": "z3_left", "x1": 30, "y1": 350, "x2": 600, "y2": 550},
        {"label": "z4_rup", "x1": 200, "y1": 350, "x2": 1040, "y2": 550},
        {"label": "z5_rlow", "x1": 200, "y1": 900, "x2": 930, "y2": 1200},
    ])
    checks.append((
        "T13 9:16 Safe Zone detects all 5 Forbidden Black Zones accurately",
        len(v_ok) == 0 and len(v_bad) == 5,
    ))

    # T14: Final delivery filename `<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4` & `Ngang\`
    f_ok_v = validate_final_delivery_name("261128 AVPM chăm sóc da mùa lạnh final.mp4", "9:16")
    f_ok_h = validate_final_delivery_name(r"Ngang\261128 AVPM chăm sóc da mùa lạnh final.mp4", "16:9")
    f_bad_us = validate_final_delivery_name("261128_AVPM_FINAL.mp4", "9:16")
    f_bad_ng = validate_final_delivery_name("261128 AVPM chăm sóc da mùa lạnh final.mp4", "16:9")
    checks.append((
        "T14 Final delivery naming & Ngang\\ folder enforcement",
        not f_ok_v and not f_ok_h
        and "FINAL_NAME_CONTAINS_UNDERSCORE" in f_bad_us
        and "FINAL_16X9_MUST_BE_IN_NGANG_SUBFOLDER" in f_bad_ng,
    ))

    # T15: Provider routing contracts (ChatGPT HTPM + Gemini u0..u9 + Flow + dual formats)
    comp_rt = t02["chatgpt_htpm_composite_prep_jobs"][0]["provider_routing"]
    vid_rt = t02["packed_shots"][0]["video_routing"]
    checks.append((
        "T15 Provider routing locks HTPM createBackgroundPage/deleteChat & Gemini u/0..u/9 -> Flow -> dual 9:16/16:9",
        comp_rt["project_id"] == HTPM_PROJECT_ID
        and comp_rt["max_parallel_tabs"] == 3
        and comp_rt["tab_open"] == "createBackgroundPage"
        and comp_rt["delete_conversation_after_download"] is True
        and vid_rt["primary_queue"] == list(GEMINI_ACCOUNTS)
        and vid_rt["flow_fallback"]["accounts_order"] == ["flow-capcutvid274", "flow-hangndna"]
        and {d["subdir"] for d in vid_rt["dual_formats"]} == {"", "Ngang"},
    ))

    # T16: Parameter edge cases (--max-slots 4 or 0 rejected; empty entities shot succeeds)
    bad_slots_rejected = False
    for bad_s in (0, 4):
        try:
            pack_shot_entities_batch({"shots": [{"id": "X", "prompt": "ok"}]}, max_slots=bad_s)
        except PackerInputError:
            bad_slots_rejected = True
            continue
        bad_slots_rejected = False
        break
    empty_ent_ok = pack_shot_entities_batch({"shots": [{"id": "E0", "prompt": "Cảnh phòng trống"}]})
    checks.append((
        "T16 invalid max_slots (0 or >3) rejected & empty-entities shot succeeds",
        bad_slots_rejected and empty_ent_ok["packed_shots"][0]["slots_used"] == 0,
    ))

    # T17: Deterministic node synthesis + canvas_cleanup_handoff excludes locked SKU cutouts
    cleanup_ids = t02["canvas_cleanup_handoff"]["node_ids"]
    checks.append((
        "T17 canvas cleanup handoff tracks non-SKU nodes while preserving locked SKU cutout",
        "node_sku_sp_dieukinh_cutout" not in cleanup_ids and len(cleanup_ids) >= 2,
    ))

    # T18: Full CLI main() UTF-8 round-trip (exit 0 ready & exit 2 blocked)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        in_ok = tmp / "shots_ok.json"
        out_ok = tmp / "packed_ok.json"
        in_ok.write_text(
            json.dumps(
                {
                    "brand": "AVPM",
                    "date_yymmdd": "261128",
                    "title_vi": "hô hấp khỏe mùa lạnh",
                    "overlay_boxes": [{"label": "title", "x1": 60, "y1": 1150, "x2": 870, "y2": 1450}],
                    "shots": [{
                        "id": "S01",
                        "prompt": "Chị Hậu và khách hàng ngồi bàn tư vấn, cầm hộp SP_PHEQUAN_CUTOUT.png",
                        "seconds": 6,
                        "has_product": True,
                        "sku_ref": "SP_PHEQUAN_CUTOUT.png",
                        "entities": [
                            {"id": "p1", "label": "Chị Hậu", "kind": "person", "node_id": "node_hau"},
                            {"id": "p2", "label": "Khách hàng", "kind": "person", "node_id": "node_khach"},
                            {"id": "rm", "label": "Phòng tư vấn", "kind": "setting", "node_id": "node_room"},
                        ],
                    }],
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        b_out, b_err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(b_out), contextlib.redirect_stderr(b_err):
            rc_ok = main([
                "--shot-entities-json", str(in_ok),
                "--max-slots", "3",
                "--brand", "AVPM",
                "--out-packed-json", str(out_ok),
            ])
        written = json.loads(out_ok.read_text(encoding="utf-8"))

        in_blk = tmp / "shots_blk.json"
        out_blk = tmp / "packed_blk.json"
        in_blk.write_text(
            json.dumps(
                {
                    "brand": "AVPM",
                    "overlay_boxes": [{"label": "bad_zone5", "x1": 200, "y1": 900, "x2": 950, "y2": 1300}],
                    "shots": [{"id": "BLK", "prompt": "Cầm hộp", "has_product": True}],
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        b_out2, b_err2 = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(b_out2), contextlib.redirect_stderr(b_err2):
            rc_blk = main([
                "--shot-entities-json", str(in_blk),
                "--max-slots", "3",
                "--brand", "AVPM",
                "--out-packed-json", str(out_blk),
            ])
        checks.append((
            "T18 CLI UTF-8 roundtrip (exit 0 packed & exit 2 blocked)",
            rc_ok == 0
            and rc_blk == 2
            and "PACKED_WRITTEN" in b_out.getvalue()
            and "BLOCKED_NO_SKU_REF" in b_err2.getvalue()
            and written["recommended_final_delivery"]["9x16_filename"] == "261128 AVPM hô hấp khỏe mùa lạnh final.mp4"
            and written["recommended_final_delivery"]["16x9_rel_path"] == "Ngang\\261128 AVPM hô hấp khỏe mùa lạnh final.mp4",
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
        description="V25 Ingredient Ref-Image Dedup & 3-Slot Packer (Google Flow Thành phần)"
    )
    ap.add_argument("--shot-entities-json", help="Đường dẫn file JSON danh sách cảnh & thực thể")
    ap.add_argument(
        "--max-slots",
        type=int,
        default=DEFAULT_MAX_SLOTS,
        help="Giới hạn slot @mention Ingredients mỗi cảnh (1..3, mặc định 3)",
    )
    ap.add_argument("--brand", default="", help="Thương hiệu (vd: AVPM, HTPM, VietHan, ThienTrang)")
    ap.add_argument("--out-packed-json", help="Đường dẫn file JSON xuất kế hoạch đã nén slot & tách J-Cut")
    ap.add_argument("--self-test", action="store_true", help="Chạy 18 ca kiểm thử offline và in SELF_TEST_OK")

    args = ap.parse_args(argv)
    if args.self_test:
        return run_self_test()

    if not args.shot_entities_json:
        ap.error("Cần truyền --shot-entities-json (hoặc dùng --self-test)")

    try:
        in_path = Path(args.shot_entities_json)
        if not in_path.is_file():
            raise PackerInputError(f"Không tìm thấy file --shot-entities-json: {in_path}")
        payload = json.loads(in_path.read_text(encoding="utf-8-sig"))
        result = pack_shot_entities_batch(
            payload=payload,
            max_slots=args.max_slots,
            brand=args.brand,
        )
        out_text = json.dumps(result, ensure_ascii=False, indent=2)
        if args.out_packed_json:
            out_p = Path(args.out_packed_json)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(out_text, encoding="utf-8")
            s = result["summary"]
            print(
                f"PACKED_WRITTEN {out_p} status={s['overall_status']} "
                f"in={s['input_shots']} packed={s['packed_render_shots']} "
                f"composites={s['composite_prep_jobs']} jcuts={s['jcut_sku_splits']} "
                f"empty_desk={s['empty_desk_locked_shots']}"
            )
        else:
            print(out_text)

        for b in result["blocked_shots"]:
            print(f"BLOCKED {b['shot_id']}: {', '.join(b['errors'])}", file=sys.stderr)
        if result["safe_zone_9x16_audit"]["batch_violations"]:
            print("BLOCKED_9X16_SAFE_ZONE_VIOLATION", file=sys.stderr)
        for fc in result["final_delivery_checks"]:
            if not fc["valid"]:
                print(f"BLOCKED_FINAL {fc['path']}: {', '.join(fc['errors'])}", file=sys.stderr)

        return 2 if result["summary"]["overall_status"] == "BLOCKED" else 0
    except (PackerInputError, OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
