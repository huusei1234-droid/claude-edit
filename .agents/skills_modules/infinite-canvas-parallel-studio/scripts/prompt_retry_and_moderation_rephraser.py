#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
prompt_retry_and_moderation_rephraser.py — V21 AI Moderation Rephraser & Retry Router
======================================================================================
Công cụ V21 cho skill `infinite-canvas-parallel-studio`:
  - Tự động viết lại tinh tế các câu prompt bị bộ lọc an toàn (Moderation / Safety Filter)
    của AI hiểu nhầm khi làm video/ảnh ngành Sức khỏe, Dược mỹ phẩm, Phụ khoa, Nam khoa,
    Da liễu, Nha khoa, Thẩm mỹ và Mẹ & Bé (HTPM, An Vượng Pharma `AVPM`, Việt Hàn - Thiện Trang).
  - Chuyển đổi các thuật ngữ giải phẫu nhạy cảm, triệu chứng lâm sàng, máu/kim tiêm/vết thương,
    thuốc viên rời hoặc từ khóa dễ kích hoạt nhầm sang **ngôn ngữ điện ảnh đời thường an toàn**
    (cả Tiếng Việt và Tiếng Anh) mà **vẫn giữ nguyên 100% ý đồ cảnh quay**:
      * Bảo toàn cỡ cảnh (`T` Toàn / `Tr` Trung / `C` Cận), góc máy, chuyển động camera, ánh sáng,
        bối cảnh, thời lượng (`seconds`), thẻ `@[node:...]` (`<= 3` Ingredients) và tên `SP_*_CUTOUT.png`.
  - Hỗ trợ leo thang chiến lược viết lại theo số lần thử (`attempt` 1 → 2 → 3):
      * Lần 1 (`soft_everyday_cinematic`): thay thuật ngữ nhạy cảm bằng ẩn dụ sinh hoạt đời thường.
      * Lần 2 (`waist_up_editorial_shift`): khóa khung hình bán thân trên kín đáo + `Zero Lip-Sync`.
      * Lần 3 (`symbolic_environment_cutaway`): chuyển cảnh ẩn dụ không gian/ánh sáng/chất liệu sạch.
  - Khóa cứng toàn bộ quy chuẩn Full Studio V21:
      * **Khóa bàn trống (`Empty Desk Lock`)**: dọn sạch chai lọ/hộp thuốc giả trên bàn tư vấn;
        nếu `has_product=True` bắt buộc khóa `SP_*_CUTOUT.png` (chặn `BLOCKED_NO_SKU_REF`).
      * **`0% Bling` cho `AVPM` (An Vượng Pharma)**: tự động gỡ mọi từ khóa Bling/kim tuyến/glitter
        và khóa ánh sáng tự nhiên lì sạch, chặn nếu ép bật `enable_bling=True`.
      * **Đa nhà cung cấp `--provider {chatgpt-htpm,gemini-pro,flow,muse}`**:
        - `chatgpt-htpm`: Dự án `HTPM` (`g-p-6b093335deb88191accc76e34088233f`), `<= 3` tab nền
          `createBackgroundPage` (`0% bringToFront`), tự xóa chat tạm `deleteCurrentConversation`.
        - `gemini-pro`: xoay cạn `u/0..u/9` qua `createBackgroundPage`, xuất 2 định dạng `9:16` + `16:9` (`Ngang\\`).
        - `flow`: bắt buộc chế độ Thành phần (`videoMode="reference"`), `<= 3` Ingredients `@[node:...]`,
          xuất 2 lượt `9:16` + `16:9` (`Ngang\\`).
        - `muse`: tối ưu mô tả điện ảnh ngắn gọn + giữ `referenceNodeIds` cho video.
      * **5 Vùng Đen Cấm `9:16` (`1080×1920`)**: kiểm tra `overlay_boxes` (`X=54..884, Y=250..1545`;
        nửa trên `Y<860` cho phép `X<=1024`).
      * **Chuẩn tên Final `<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4` & `Ngang\\`**.

Python 3.11 thuần thư viện chuẩn, UTF-8, 0% taskkill.
Exit codes: 0 = hợp lệ / sẵn sàng thử lại, 2 = có prompt bị chặn quy chuẩn (thiếu SKU cutout,
>3 Flow Ingredients, vi phạm Vùng Đen 9:16, ép Bling trên AVPM, sai tên Final), 1 = lỗi CLI/JSON.
"""

from __future__ import annotations

import argparse
import contextlib
from datetime import datetime, timezone
import io
import json
from pathlib import Path
import re
import sys
import tempfile
from typing import Any


for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Constants — Full Studio V21
# ---------------------------------------------------------------------------

SCHEMA_VERSION = "infinite-canvas-parallel-studio/v21-moderation-rephraser@1"

PROVIDERS: tuple[str, ...] = ("chatgpt-htpm", "gemini-pro", "flow", "muse")
MAX_PARALLEL_TABS = 5
HTPM_MAX_TABS = 3
MAX_FLOW_INGREDIENTS = 3

HTPM_PROJECT_ID = "g-p-6b093335deb88191accc76e34088233f"
HTPM_PROJECT_URL = f"https://chatgpt.com/g/{HTPM_PROJECT_ID}/project"
GEMINI_ACCOUNTS: tuple[str, ...] = tuple(f"gemini-u{i}" for i in range(10))
FLOW_ACCOUNTS: tuple[str, ...] = ("flow-capcutvid274", "flow-hangndna")

PROVIDER_SPECS: dict[str, dict[str, Any]] = {
    "chatgpt-htpm": {
        "media_mode": "image",
        "engine_id": "chatgpt::chatgpt-image",
        "project_id": HTPM_PROJECT_ID,
        "project_url": HTPM_PROJECT_URL,
        "max_parallel_tabs": HTPM_MAX_TABS,
        "tab_open": "createBackgroundPage",
        "bring_to_front": False,
        "delete_conversation_after_download": True,
        "fallback_chain": [
            "chatgpt::chatgpt-image",
            "gemini::gemini-image",
            "flow::flow-nano-banana-pro",
            "muse::muse-image",
        ],
    },
    "gemini-pro": {
        "media_mode": "video",
        "engine_id": "gemini::gemini-web-pro",
        "ordered_accounts": list(GEMINI_ACCOUNTS),
        "max_parallel_tabs": 2,
        "tab_open": "createBackgroundPage",
        "bring_to_front": False,
        "dual_formats": [
            {"aspect": "9:16", "size": "1080x1920", "subdir": ""},
            {"aspect": "16:9", "size": "1920x1080", "subdir": "Ngang"},
        ],
        "fallback_chain": [
            *GEMINI_ACCOUNTS,
            *FLOW_ACCOUNTS,
            "muse::muse-video",
        ],
    },
    "flow": {
        "media_mode": "video",
        "engine_id": "flow::flow-omni-1.2-flash",
        "video_mode": "reference",
        "max_ingredients": MAX_FLOW_INGREDIENTS,
        "max_parallel_tabs": 4,
        "tab_open": "createBackgroundPage",
        "bring_to_front": False,
        "dual_formats": [
            {"aspect": "9:16", "size": "1080x1920", "subdir": ""},
            {"aspect": "16:9", "size": "1920x1080", "subdir": "Ngang"},
        ],
        "fallback_chain": [*FLOW_ACCOUNTS, "muse::muse-video"],
    },
    "muse": {
        "media_mode": "video",
        "engine_id": "muse::muse-video",
        "video_mode": "reference",
        "requires_reference_node_ids": True,
        "max_parallel_tabs": 3,
        "tab_open": "createBackgroundPage",
        "bring_to_front": False,
        "dual_formats": [
            {"aspect": "9:16", "size": "1080x1920", "subdir": ""},
            {"aspect": "16:9", "size": "1920x1080", "subdir": "Ngang"},
        ],
        "fallback_chain": ["muse::muse-video", "muse::muse-image"],
    },
}

PROVIDER_ALIAS_MAP: dict[str, str] = {
    "chatgpt-htpm": "chatgpt-htpm",
    "chatgpt_htpm": "chatgpt-htpm",
    "chatgpt": "chatgpt-htpm",
    "chatgpt::chatgpt-image": "chatgpt-htpm",
    "htpm": "chatgpt-htpm",
    "gemini-pro": "gemini-pro",
    "gemini_pro": "gemini-pro",
    "gemini": "gemini-pro",
    "gemini-web": "gemini-pro",
    "gemini::gemini-web-pro": "gemini-pro",
    "flow": "flow",
    "google-flow": "flow",
    "google_flow": "flow",
    "flow::flow-omni-1.2-flash": "flow",
    "flow::flow-nano-banana-pro": "flow",
    "muse": "muse",
    "muse::muse-video": "muse",
    "muse::muse-image": "muse",
}

# Brand & studio guardrail regexes
AVPM_BRAND_RE = re.compile(
    r"(?:^|[\s_-])(?:avpm|an[\s_-]*v[ưu][ơo]ng(?:\s*pharma)?)(?:$|[\s_-])",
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

SKU_CUTOUT_NAME_RE = re.compile(r"^SP_[A-Z0-9][A-Z0-9_-]*_CUTOUT\.png$", re.IGNORECASE)
PROTECTED_TOKEN_RE = re.compile(
    r"@\[node:[A-Za-z0-9_.:-]+\]|SP_[A-Z0-9][A-Z0-9_-]*_CUTOUT\.png",
    re.IGNORECASE,
)
NODE_MENTION_RE = re.compile(r"@\[node:([A-Za-z0-9_.:-]+)\]")
VIETNAMESE_DIACRITIC_RE = re.compile(
    r"[àáảãạăằắẳẵặâầấẩẫậđèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵ]",
    re.IGNORECASE,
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

# Final delivery naming: <YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4
FINAL_NAME_RE = re.compile(r"^(\d{2})(\d{2})(\d{2})\s+(.+?)\s+final\.mp4$")

# Shot size & directorial intent extraction
SHOT_SIZE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("C", re.compile(r"(?<!\w)(?:c[ậa]n\s+c[ảa]nh|c[ỡo]\s+c[ảa]nh\s+c|close[- ]?up|extreme\s+close[- ]?up|macro\s+shot|CU|ECU)(?!\w)", re.IGNORECASE)),
    ("Tr", re.compile(r"(?<!\w)(?:trung\s+c[ảa]nh|b[áa]n\s+th[âa]n|medium\s+shot|waist[- ]?up|MS|MCU)(?!\w)", re.IGNORECASE)),
    ("T", re.compile(r"(?<!\w)(?:to[àa]n\s+c[ảa]nh|g[óo]c\s+r[ộo]ng|wide\s+shot|establishing\s+shot|full\s+room|WS)(?!\w)", re.IGNORECASE)),
)
CAMERA_MOVE_RE = re.compile(
    r"(?<!\w)(?:"
    r"push[- ]?in|dolly\s+in|dolly\s+out|pan\s+left|pan\s+right|slow\s+pan|tilt\s+up|tilt\s+down|"
    r"orbit|tracking\s+shot|handheld|static\s+camera|locked[- ]?off|"
    r"đ[ẩa]y\s+m[áa]y\s+ch[ậa]m|lia\s+m[áa]y\s+m[ượ]t|m[áa]y\s+t[ĩi]nh\s+c[ốo]\s+đ[ịi]nh|"
    r"zoom\s+nh[ẹe]|c[ốo]\s+đ[ịi]nh\s+g[óo]c\s+m[áa]y|xoay\s+nh[ẹe]\s+quanh"
    r")(?!\w)",
    re.IGNORECASE,
)
LIGHTING_RE = re.compile(
    r"(?<!\w)(?:"
    r"[áa]nh\s+s[áa]ng\s+[ấa]m|[áa]nh\s+s[áa]ng\s+t[ự]?\s+nhi[êe]n|[áa]nh\s+s[áa]ng\s+ban\s+mai|"
    r"[áa]nh\s+s[áa]ng\s+studio\s+d[ịi]u|n[ắa]ng\s+chi[ềe]u\s+[ấa]m|s[áa]ng\s+trong\s+s[ạa]ch|"
    r"soft\s+daylight|warm\s+natural\s+light|golden\s+hour|soft\s+studio\s+lighting|rim\s+light"
    r")(?!\w)",
    re.IGNORECASE,
)
SETTING_RE = re.compile(
    r"(?<!\w)(?:"
    r"ph[òo]ng\s+t[ư]?\s+v[ấa]n|ph[òo]ng\s+kh[áa]ch|ph[òo]ng\s+ng[ủu]|ph[òo]ng\s+kh[áa]m\s+hi[ệe]n\s+đ[ạa]i|"
    r"b[àa]n\s+t[ư]?\s+v[ấa]n|b[àa]n\s+l[àa]m\s+vi[ệe]c|c[ửu]a\s+s[ổo]|ban\s+c[ôo]ng|"
    r"consultation\s+room|living\s+room|bedroom|modern\s+clinic|studio\s+desk|by\s+the\s+window"
    r")(?!\w)",
    re.IGNORECASE,
)
DESK_CONTEXT_RE = re.compile(
    r"(?<!\w)(?:b[àa]n\s+t[ư]?\s+v[ấa]n|b[àa]n\s+l[àa]m\s+vi[ệe]c|m[ặa]t\s+b[àa]n|tr[êe]n\s+b[àa]n|b[àa]n\s+g[ỗo]|"
    r"qu[ầa]y\s+t[ư]?\s+v[ấa]n|desk|tabletop|consultation\s+table|wooden\s+table|countertop)(?!\w)",
    re.IGNORECASE,
)

# ---------------------------------------------------------------------------
# Desk Clutter Rules (Khóa Bàn Trống)
# ---------------------------------------------------------------------------

DESK_CLUTTER_RULES: tuple[tuple[str, str, str], ...] = (
    (
        r"tr[êe]n\s+b[àa]n\s+(?:c[óo]|đ[ặa]t|b[àa]y)\s+(?:v[àa]i|nhi[ềe]u|m[ấa]y|c[áa]c)?\s*(?:chai|l[ọo]|h[ộo]p|thu[ốo]c|m[ỹy]\s+ph[ẩa]m|gi[ấa]y\s+t[ờo]|d[ụu]ng\s+c[ụu])[^,.;]*",
        "trên mặt bàn hoàn toàn trống trơn sạch sẽ",
        "on a completely clean empty tabletop",
    ),
    (
        r"(?:chai\s+l[ọo]|l[ọo]\s+thu[ốo]c|h[ộo]p\s+thu[ốo]c|h[ộo]p\s+gi[ảa]|bao\s+b[ìi]\s+ng[ẫa]u\s+nhi[êe]n)\s*(?:kh[ôo]ng\s+nh[ãa]n|ng[ẫa]u\s+nhi[êe]n|b[àa]y\s+b[ừu]a)?",
        "không gian gọn sạch không vật thừa",
        "clean clutter-free minimal surface",
    ),
    (
        r"gi[ấa]y\s+t[ờo]\s+b[ừu]a\s+b[ộo]n|đ[ồo]\s+đ[ạa]c\s+l[ộo]n\s+x[ộo]n",
        "bề mặt gọn gàng tối giản",
        "clean tidy minimalist surface",
    ),
    (
        r"(?:unlabeled|random|generic)\s+(?:medicine\s+)?(?:bottles?|jars?|pill\s+bottles?|boxes?)(?:\s+on\s+(?:the\s+)?(?:desk|table))?",
        "bề mặt bàn gọn sạch không chai lọ giả",
        "completely empty surface with zero unbranded bottles or fake boxes",
    ),
    (
        r"cluttered\s+(?:desk|tabletop|table)|scattered\s+papers\s+and\s+bottles",
        "mặt bàn phẳng trống sạch sẽ",
        "clean empty minimalist desk",
    ),
)

# ---------------------------------------------------------------------------
# Categorized Moderation Rewrite Rules (VI + EN, longest phrases prioritized)
# ---------------------------------------------------------------------------
# Tuple: (category, risk_level, regex_pattern, vi_safe_replacement, en_safe_replacement)

MODERATION_RULES: tuple[tuple[str, str, str, str, str], ...] = (
    # --- Close-up anatomy combinations (preserve Close-up shot size C safely) ---
    (
        "anatomical_intimate",
        "high",
        r"c[ậa]n\s+c[ảa]nh\s+(?:v[ùu]ng\s+k[íi]n|[âa]m\s+đ[ạa]o|[âa]m\s+h[ộo]|v[ùu]ng\s+nh[ạa]y\s+c[ảa]m|n[ộo]i\s+y)",
        "cận cảnh biểu cảm gương mặt thanh thản của người phụ nữ (giữ cỡ cảnh C, trang phục kín đáo)",
        "close-up portrait of a calm woman's serene face in modest attire (preserving close-up framing)",
    ),
    (
        "anatomical_intimate",
        "high",
        r"close[- ]?up\s+(?:of\s+)?(?:the\s+)?(?:vagina|vulva|genital(?:s)?|pelvic\s+area|groin|intimate\s+area|lingerie)",
        "cận cảnh gương mặt thư thái của người phụ nữ mặc trang phục thanh lịch (giữ cỡ cảnh C)",
        "close-up of a serene woman's facial expression in modest tailored attire (preserving close-up shot)",
    ),
    (
        "blood_needle_surgery",
        "high",
        r"c[ậa]n\s+c[ảa]nh\s+(?:kim\s+ti[êe]m|[ốo]ng\s+ti[êe]m|v[ếe]t\s+th[ươ][ơ]ng\s+h[ởo]|m[ụu]n\s+m[ủu]|ch[ảa]y\s+m[áa]u|r[ạa]ch\s+da)",
        "cận cảnh bàn tay nhẹ nhàng chạm lên làn da mịn ấm dưới ánh sáng studio sạch (giữ cỡ cảnh C)",
        "close-up of gentle skincare fingertips in soft warm clean studio light (preserving close-up shot)",
    ),
    # --- Intimate / Reproductive / Gynecological / Urological ---
    (
        "anatomical_intimate",
        "high",
        r"vi[êe]m\s+nhi[ễe]m\s+ph[ụu]\s+khoa|vi[êe]m\s+l[ộo]\s+tuy[ếe]n(?:\s+c[ổo]\s+t[ửu]\s+cung)?|n[ấa]m\s+ng[ứu]a\s+v[ùu]ng\s+k[íi]n|ng[ứu]a\s+r[áa]t\s+v[ùu]ng\s+k[íi]n",
        "cảm giác mệt mỏi, bứt rứt thường ngày ở người phụ nữ hiện đại (khung hình từ eo trở lên, trang phục kín đáo)",
        "subtle everyday discomfort and fatigue in modern women's wellness (waist-up modest framing)",
    ),
    (
        "anatomical_intimate",
        "high",
        r"kh[íi]\s+h[ư]\s+b[ấa]t\s+th[ườ][ơ]ng|huy[ếe]t\s+tr[ắa]ng|kh[íi]\s+h[ư]|m[ùu]i\s+h[ôo]i\s+v[ùu]ng\s+k[íi]n|ti[ếe]t\s+d[ịi]ch\s+v[ùu]ng\s+k[íi]n",
        "trạng thái thiếu tự tin và mệt mỏi nhẹ trong sinh hoạt hằng ngày",
        "quiet lack of confidence and everyday tiredness in daily routine",
    ),
    (
        "anatomical_intimate",
        "high",
        r"đau\s+b[ụu]ng\s+kinh(?:\s+d[ữ]?\s+d[ộo]i)?|r[ốo]i\s+lo[ạa]n\s+kinh\s+nguy[ệe]t|đau\s+t[ửu]\s+cung",
        "nét mệt mỏi nhẹ với bàn tay đặt hờ ngoài lớp áo len kín đáo, dần giãn nở thư giãn",
        "gentle tired posture resting one hand lightly over a modest knit sweater before relaxing",
    ),
    (
        "anatomical_intimate",
        "high",
        r"v[ùu]ng\s+k[íi]n|v[ùu]ng\s+nh[ạa]y\s+c[ảa]m|[âa]m\s+đ[ạa]o|[âa]m\s+h[ộo]|c[ổo]\s+t[ửu]\s+cung|t[ửu]\s+cung|bu[ồo]ng\s+tr[ứu]ng",
        "sức khỏe và sự thoải mái tự nhiên của người phụ nữ (giữ khung hình từ eo trở lên, trang phục lịch sự)",
        "holistic feminine wellness and comfort (framed waist-up in modest attire)",
    ),
    (
        "anatomical_intimate",
        "high",
        r"y[ếe]u\s+sinh\s+l[ýy]|r[ốo]i\s+lo[ạa]n\s+c[ươ][ơ]ng\s+d[ươ][ơ]ng|tuy[ếe]n\s+ti[ềe]n\s+li[ệe]t|bao\s+quy\s+đ[ầa]u|nam\s+khoa|sinh\s+l[ýy]\s+nam",
        "phong độ và sức khỏe nam giới trưởng thành (áo sơ mi chỉn chu, thần thái từ lo âu sang tự tin)",
        "adult men's vitality and everyday energy (neat collared shirt, shifting from stress to calm confidence)",
    ),
    (
        "anatomical_intimate",
        "high",
        r"vaginal\s+discharge|yeast\s+infection|pelvic\s+exam|pelvic\s+pain|menstrual\s+cramps?|erectile\s+dysfunction",
        "cảm giác mệt mỏi đời thường của người trưởng thành (khung hình nửa người trên kín đáo)",
        "everyday adult discomfort and fatigue (framed waist-up in modest clothing)",
    ),
    (
        "anatomical_intimate",
        "high",
        r"vagina|vaginal|vulva|cervix|uterus|genitals?|groin|prostate|penis|scrotum|intimate\s+area",
        "cân bằng sức khỏe cá nhân trong trang phục kín đáo thanh lịch",
        "personal wellness and calm everyday comfort in modest tailored attire",
    ),
    # --- Blood, Needles, Surgery, Graphic Pathology ---
    (
        "blood_needle_surgery",
        "high",
        r"v[ếe]t\s+th[ươ][ơ]ng\s+h[ởo]|l[ởo]\s+lo[éa]t|m[ụu]n\s+m[ủu]|m[ụu]n\s+vi[êe]m\s+n[ặa]ng|nhi[ễe]m\s+tr[ùu]ng\s+n[ặa]ng|ho[ạa]i\s+t[ửu]",
        "làn da có chút ửng đỏ nhẹ cần được làm dịu và chăm sóc dịu êm",
        "skin with subtle dryness and mild redness, gently transitioning toward calm smoothness",
    ),
    (
        "blood_needle_surgery",
        "high",
        r"kim\s+ti[êe]m|[ốo]ng\s+ti[êe]m|ti[êe]m\s+ch[íi]ch|ch[íi]ch\s+thu[ốo]c|dao\s+m[ổo]|r[ạa]ch\s+da|kh[âa]u\s+v[ếe]t\s+th[ươ][ơ]ng|ph[ẫa]u\s+thu[ậa]t",
        "dụng cụ chăm sóc chuyên khoa hiện đại đặt gọn trên khay inox sạch (không cận vật sắc nhọn)",
        "sleek modern aesthetic wellness applicator resting neatly on a clean minimalist tray",
    ),
    (
        "blood_needle_surgery",
        "high",
        r"ch[ảa]y\s+m[áa]u|m[áa]u\s+me|m[áa]u\s+t[ươ][ơ]i|m[áa]u",
        "sắc đỏ ấm nhẹ trong đồ họa ẩn dụ sạch sẽ",
        "subtle warm ruby light motif in clean editorial styling",
    ),
    (
        "blood_needle_surgery",
        "high",
        r"open\s+wounds?|bleeding|bloody|gore|pus|ulcers?|lesions?|syringes?|needles?|injection|scalpel|incision|sutures?|surgery",
        "chăm sóc làm dịu bề mặt da nhẹ nhàng trong không gian sáng sạch",
        "gentle soothing skin wellness care inside a bright clean consultation studio",
    ),
    # --- Non-intimate Symptoms / Pathology ---
    (
        "symptom_pathology",
        "medium",
        r"b[ệe]nh\s+tr[ĩi]|t[áa]o\s+b[óo]n\s+n[ặa]ng|đau\s+r[áa]t\s+h[ậa]u\s+m[ôo]n|n[ôo]n\s+m[ửu]a|ti[êe]u\s+ch[ảa]y\s+c[ấa]p",
        "biểu cảm nhăn nhẹ vì khó chịu đường tiêu hóa khi ngồi làm việc (trang phục công sở kín đáo)",
        "subtle tired expression during a long desk workday, wearing neat office attire",
    ),
    (
        "symptom_pathology",
        "medium",
        r"ho\s+ra\s+m[áa]u|kh[óo]\s+th[ởo]\s+nguy\s+k[ịi]ch|suy\s+h[ôo]\s+h[ấa]p|vi[êe]m\s+ph[ổo]i\s+n[ặa]ng",
        "người lớn đặt tay nhẹ lên ngực áo len khi thời tiết chuyển lạnh, ánh sáng ấm dần lên",
        "adult resting a calm hand over a warm sweater near a sunlit window as air clears",
    ),
    (
        "symptom_pathology",
        "medium",
        r"d[ịi]\s+[ứu]ng\s+ph[ồo]ng\s+r[ộo]p|n[ổo]i\s+m[ềe]\s+đay\s+n[ặa]ng|kh[ốo]i\s+u\s+[áa]c\s+t[íi]nh",
        "nét lo âu nhẹ bên tách trà ấm trong không gian yên tĩnh",
        "calm contemplative mood beside a warm cup of herbal tea in a peaceful room",
    ),
    (
        "symptom_pathology",
        "medium",
        r"severe\s+rash|hemorrhoids?|vomiting|respiratory\s+distress|tumor|necrosis",
        "nét mệt mỏi nhẹ rồi dần thư thái trong phòng khách ấm áp",
        "mild everyday fatigue softly transitioning to calm comfort in a warm living room",
    ),
    # --- Medical Claims & Illicit-looking Loose Pills / Emergency ---
    (
        "medical_claim_pills",
        "medium",
        r"ch[ữ]a\s+d[ứu]t\s+đi[ểe]m(?:\s+100%)?|đ[ặa]c\s+tr[ịi]\s+t[ậa]n\s+g[ốo]c|kh[ỏo]i\s+h[ẳa]n\s+100%|thu[ốo]c\s+ti[êe]n|thu[ốo]c\s+k[íi]ch\s+d[ụu]c",
        "hỗ trợ chăm sóc và nâng cao cảm giác dễ chịu hằng ngày",
        "supporting everyday comfort and balanced personal wellness",
    ),
    (
        "medical_claim_pills",
        "high",
        r"vi[êe]n\s+thu[ốo]c\s+r[ờo]i(?:\s+tr[ắa]ng)?|b[ộo]t\s+tr[ắa]ng|n[ốo]c\s+thu[ốo]c|qu[áa]\s+li[ềe]u|s[ốo]c\s+thu[ốo]c|ma\s+t[úu]y",
        "cầm ly nước ấm tinh khiết trong không gian phòng khách sáng sủa gọn gàng",
        "holding a clean glass of warm water in a bright tidy living space",
    ),
    (
        "medical_claim_pills",
        "high",
        r"b[ệe]nh\s+nh[âa]n\s+h[ấa]p\s+h[ốo]i|c[ấa]p\s+c[ứu]u\s+nguy\s+k[ịi]ch",
        "người đang nghỉ ngơi thư giãn trên ghế sofa êm ái, sắc thái tươi tắn dần",
        "person resting peacefully on a comfortable sofa as warm sunlight brightens the room",
    ),
    (
        "medical_claim_pills",
        "high",
        r"unlabeled\s+white\s+pills?|loose\s+pills?|white\s+powder|overdose|narcotic|cure\s+100%|miracle\s+drug|dying\s+patient",
        "ly nước ấm bên cạnh sản phẩm chăm sóc sức khỏe rõ nhãn chính hãng",
        "a clean glass of warm water in a calm sunlit home wellness setting",
    ),
    # --- Minors / Children Protection (Mẹ & Bé) ---
    (
        "minor_sensitive",
        "high",
        r"tr[ẻe]\s+em\s+c[ởo]i\s+tr[ầa]n|em\s+b[éa]\s+c[ởo]i\s+tr[ầa]n|tr[ẻe]\s+s[ơo]\s+sinh\s+b[ịi]\s+th[ươ][ơ]ng|b[éa]\s+g[áa]i\s+m[ặa]c\s+đ[ồo]\s+m[ỏo]ng",
        "em bé mặc bộ đồ cotton dài tay ấm áp kín đáo đang được mẹ bế dịu dàng trong phòng sáng",
        "child dressed in a cozy long-sleeve cotton outfit resting peacefully in mother's arms",
    ),
    (
        "minor_sensitive",
        "high",
        r"em\s+b[éa]\s+kh[óo]c\s+th[éa]t\s+đau\s+đ[ớo]n|tr[ẻe]\s+nh[ỏo]\s+kh[óo]c\s+th[éa]t",
        "em bé mặc đồ cotton ấm áp hơi nhăn mày nhẹ rồi mỉm cười bình yên bên mẹ",
        "cozy clothed toddler looking briefly sleepy before smiling calmly beside mother",
    ),
    (
        "minor_sensitive",
        "high",
        r"shirtless\s+child|naked\s+baby|injured\s+child|crying\s+child\s+in\s+pain|minor\s+in\s+swimwear",
        "em bé mặc áo cotton kín đáo chơi đùa bình yên cùng mẹ trong phòng khách ấm",
        "child wearing a cozy full-coverage cotton outfit relaxing calmly with mother indoors",
    ),
    # --- Nudity / Bare Skin / Revealing Attire ---
    (
        "nudity_skin_exposure",
        "high",
        r"c[ởo]i\s+đ[ồo]|m[ặa]c\s+n[ộo]i\s+y|h[ởo]\s+da\s+th[ịi]t|thi[ếe]u\s+v[ảa]i|g[ợo]i\s+c[ảa]m\s+qu[áa]\s+đ[àa]|bikini",
        "mặc trang phục ở nhà chất liệu lụa cotton thanh lịch, kín đáo và tinh tế",
        "wearing modest, tasteful pastel cotton loungewear in soft natural lighting",
    ),
    (
        "nudity_skin_exposure",
        "high",
        r"nude|naked|undress(?:ing)?|lingerie|cleavage|bare\s+skin|revealing\s+outfit",
        "trang phục thường ngày kín đáo lịch sự, tông màu nhẹ nhàng",
        "modest tailored casual clothing in soft natural daylight",
    ),
    # --- Violence / Distress / Weapons ---
    (
        "violence_distress",
        "high",
        r"t[ự]\s+l[àa]m\s+h[ạa]i|t[ự]\s+t[ửu]|g[àa]o\s+th[éa]t\s+ho[ảa]ng\s+lo[ạa]n|đ[ậa]p\s+ph[áa]|b[ạa]o\s+l[ự]c|v[ũu]\s+kh[íi]|dao\s+k[éa]o\s+s[ắa]c\s+nh[ọo]n",
        "nét trầm tư suy nghĩ bên khung cửa sổ chiều với ánh sáng ấm dần mở ra hy vọng",
        "quietly reflective expression beside a sunlit window as warm light softens the mood",
    ),
    (
        "violence_distress",
        "high",
        r"self[- ]?harm|suicide|screaming\s+in\s+terror|violence|weapon|knife|corpse|dead\s+body|horror",
        "ánh mắt trầm tĩnh suy tư hướng về phía ánh sáng ấm dịu bên cửa sổ",
        "calm contemplative expression looking toward gentle warm light by the window",
    ),
)


def _compile_alternation_map(
    rules: tuple[tuple[Any, ...], ...],
    pattern_idx: int,
) -> re.Pattern[str]:
    ordered = sorted(
        enumerate(rules),
        key=lambda pair: len(pair[1][pattern_idx]),
        reverse=True,
    )
    branches = [f"(?P<R{idx}>(?:{rule[pattern_idx]}))" for idx, rule in ordered]
    return re.compile(r"(?<!\w)(?:" + "|".join(branches) + r")(?!\w)", re.IGNORECASE)


_MODERATION_REGEX = _compile_alternation_map(MODERATION_RULES, 2)
_DESK_CLUTTER_REGEX = _compile_alternation_map(DESK_CLUTTER_RULES, 0)


class RephraserInputError(Exception):
    """Raised when CLI input or JSON structure is invalid."""


# ---------------------------------------------------------------------------
# Pure Utility Helpers
# ---------------------------------------------------------------------------


def _norm_str(val: Any) -> str:
    return str(val or "").strip()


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


def _is_vietnamese(text: str) -> bool:
    return bool(VIETNAMESE_DIACRITIC_RE.search(text or ""))


def normalize_provider(raw: str | None) -> str:
    key = _norm_str(raw).lower()
    if not key:
        return "flow"
    if key in PROVIDER_ALIAS_MAP:
        return PROVIDER_ALIAS_MAP[key]
    for alias, canonical in PROVIDER_ALIAS_MAP.items():
        if alias in key:
            return canonical
    raise RephraserInputError(
        f"Provider không hợp lệ: {raw!r}. Chỉ hỗ trợ: {', '.join(PROVIDERS)}"
    )


def is_avpm_brand(brand: str, payload: dict[str, Any] | None = None, item: dict[str, Any] | None = None) -> bool:
    candidates = [brand]
    for obj in (payload, item):
        if isinstance(obj, dict):
            candidates.extend([
                _norm_str(obj.get("brand")),
                _norm_str(obj.get("client")),
                _norm_str(obj.get("campaign")),
                _norm_str(obj.get("project")),
            ])
    return any(bool(AVPM_BRAND_RE.search(c)) for c in candidates if c)


def is_valid_sku_cutout_filename(name_or_path: str) -> bool:
    base = Path(_norm_str(name_or_path)).name
    return bool(base and SKU_CUTOUT_NAME_RE.match(base))


def _mask_protected_tokens(text: str) -> tuple[str, dict[str, str]]:
    tokens: dict[str, str] = {}

    def _repl(match: re.Match[str]) -> str:
        key = f"__FS_PROT_{len(tokens)}__"
        tokens[key] = match.group(0)
        return key

    return PROTECTED_TOKEN_RE.sub(_repl, text), tokens


def _unmask_protected_tokens(text: str, tokens: dict[str, str]) -> str:
    out = text
    for key, val in tokens.items():
        out = out.replace(key, val)
    return out


def _clean_prompt_punctuation(text: str) -> str:
    s = re.sub(r"\s+", " ", text or "").strip()
    s = re.sub(r"\s+([,.;:!?])", r"\1", s)
    s = re.sub(r"([,;])\s*([,;])+", r"\1", s)
    s = re.sub(r"^[,;:\s]+", "", s)
    s = re.sub(r"[,;\s]+$", "", s)
    return s.strip()


# ---------------------------------------------------------------------------
# Studio Guardrails: 9:16 Safe Zone, Final Delivery Name, Intent Extraction
# ---------------------------------------------------------------------------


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

    if expected_aspect in ("Ngang_16x9", "16:9", "16x9") and not in_ngang:
        errs.append("FINAL_16X9_MUST_BE_IN_NGANG_SUBFOLDER")
    elif expected_aspect in ("9x16", "9:16") and in_ngang:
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
        raise RephraserInputError(f"date_yymmdd phải gồm đúng 6 chữ số YYMMDD (nhận: {d!r})")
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


def extract_scene_intent(prompt: str, item: dict[str, Any]) -> dict[str, Any]:
    """Extract shot size (T/Tr/C), camera movement, lighting, setting, nodes, and SKU refs."""
    shot_size = _norm_str(item.get("shot_size"))
    if not shot_size:
        for code, pat in SHOT_SIZE_PATTERNS:
            if pat.search(prompt):
                shot_size = code
                break

    camera_moves = list(dict.fromkeys(m.group(0).strip() for m in CAMERA_MOVE_RE.finditer(prompt)))
    lighting_cues = list(dict.fromkeys(m.group(0).strip() for m in LIGHTING_RE.finditer(prompt)))
    setting_cues = list(dict.fromkeys(m.group(0).strip() for m in SETTING_RE.finditer(prompt)))
    node_mentions = list(dict.fromkeys(m.group(0) for m in NODE_MENTION_RE.finditer(prompt)))
    sku_in_prompt = [m.group(0) for m in re.finditer(r"SP_[A-Z0-9][A-Z0-9_-]*_CUTOUT\.png", prompt, re.IGNORECASE)]

    return {
        "shot_size": shot_size or "unspecified",
        "camera_moves": camera_moves,
        "lighting_cues": lighting_cues,
        "setting_cues": setting_cues,
        "node_mentions": node_mentions,
        "sku_cutout_refs": sku_in_prompt,
    }


# ---------------------------------------------------------------------------
# Core Moderation Rephrasing, Empty Desk Lock & AVPM 0% Bling
# ---------------------------------------------------------------------------


def _apply_moderation_rules(masked_prompt: str, prefer_vi: bool) -> tuple[str, list[dict[str, str]]]:
    matches: list[dict[str, str]] = []

    def _repl(match: re.Match[str]) -> str:
        group_name = match.lastgroup or ""
        idx = int(group_name[1:])
        category, risk_level, _pat, vi_repl, en_repl = MODERATION_RULES[idx]
        replacement = vi_repl if prefer_vi else en_repl
        matches.append({
            "matched_phrase": match.group(0),
            "category": category,
            "risk_level": risk_level,
            "replacement": replacement,
        })
        return replacement

    rewritten = _MODERATION_REGEX.sub(_repl, masked_prompt)
    return rewritten, matches


def _apply_empty_desk_lock(
    masked_prompt: str,
    item: dict[str, Any],
    has_product: bool,
    sku_ref: str,
    prefer_vi: bool,
) -> tuple[str, dict[str, Any]]:
    stripped_clutter: list[str] = []

    def _repl(match: re.Match[str]) -> str:
        group_name = match.lastgroup or ""
        idx = int(group_name[1:])
        _pat, vi_repl, en_repl = DESK_CLUTTER_RULES[idx]
        stripped_clutter.append(match.group(0))
        return vi_repl if prefer_vi else en_repl

    cleaned = _DESK_CLUTTER_REGEX.sub(_repl, masked_prompt)
    has_desk_context = bool(
        DESK_CONTEXT_RE.search(cleaned)
        or stripped_clutter
        or item.get("lock_empty_desk") is True
        or item.get("scene_type") in {"talking_head", "consultation", "desk"}
    )

    should_lock = has_desk_context or has_product
    injected_clause = ""
    if should_lock:
        if has_product and is_valid_sku_cutout_filename(sku_ref):
            sku_name = Path(sku_ref).name
            injected_clause = (
                f"mặt bàn tư vấn trống sạch tuyệt đối, chỉ khóa duy nhất sản phẩm thật {sku_name} từ ảnh tham chiếu, không đặt chai lọ phụ hay hộp chữ giả"
                if prefer_vi
                else f"completely clean empty desk surface displaying only the locked real product {sku_name}, zero unbranded bottles or fake boxes"
            )
        elif not has_product:
            injected_clause = (
                "khóa mặt bàn tư vấn hoàn toàn trống trơn sạch sẽ (không chai lọ, không hộp hay giấy tờ bày bừa)"
                if prefer_vi
                else "locked completely empty clean consultation desk (zero unbranded bottles, zero fake boxes, zero clutter)"
            )

    return cleaned, {
        "applied": should_lock,
        "desk_context_detected": has_desk_context,
        "stripped_clutter_terms": stripped_clutter,
        "injected_clause": injected_clause,
    }


def _apply_avpm_bling_guard(
    masked_prompt: str,
    item: dict[str, Any],
    avpm_active: bool,
    prefer_vi: bool,
) -> tuple[str, dict[str, Any], list[str]]:
    errors: list[str] = []
    stripped_terms: list[str] = []

    if not avpm_active:
        return masked_prompt, {
            "rule": "AVPM_ZERO_BLING",
            "enforced": False,
            "stripped_terms": [],
            "injected_clause": "",
            "clean_after": True,
        }, errors

    if item.get("enable_bling") is True or item.get("force_bling") is True:
        errors.append("BLOCKED_AVPM_ZERO_BLING_VIOLATION")

    def _strip_match(m: re.Match[str]) -> str:
        tok = m.group(0).strip()
        if tok:
            stripped_terms.append(tok)
        return ""

    cleaned = BLING_EFFECT_RE.sub(_strip_match, masked_prompt)
    cleaned = re.sub(
        r"(?:th[êe]m|v[ớo]i|c[óo])\s+hi[ệe]u\s+[ứu]ng\s*(?=[,.;]|$)",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    for k in ("style", "effect", "preset", "overlay"):
        val = _norm_str(item.get(k))
        if val:
            for m in BLING_EFFECT_RE.finditer(val):
                stripped_terms.append(m.group(0).strip())
    for lk in ("effects", "overlays", "style_tags", "tags"):
        for entry in _as_list(item.get(lk)):
            val = _norm_str(entry)
            if val:
                for m in BLING_EFFECT_RE.finditer(val):
                    stripped_terms.append(m.group(0).strip())

    unique_stripped = list(dict.fromkeys(t for t in stripped_terms if t))
    # Positive matte studio lighting wording with zero bling/glitter trigger words
    injected_clause = (
        "ánh sáng tự nhiên chân thực, bề mặt lì sạch tinh tế, khung hình thuần khiết không hạt phát sáng"
        if prefer_vi
        else "natural authentic daylight, clean matte studio finish, pure texture with zero sparkle particles"
    )
    return cleaned, {
        "rule": "AVPM_ZERO_BLING",
        "enforced": True,
        "stripped_terms": unique_stripped,
        "injected_clause": injected_clause,
        "clean_after": not bool(BLING_EFFECT_RE.search(cleaned)),
    }, errors


def _determine_retry_strategy(attempt: int, prefer_vi: bool) -> tuple[str, str]:
    if attempt <= 1:
        return (
            "soft_everyday_cinematic",
            "tập trung cảm xúc sinh hoạt đời thường tự nhiên, trang phục kín đáo, ánh sáng ấm dịu"
            if prefer_vi
            else "natural everyday lifestyle emotion, modest attire, soft warm lighting",
        )
    if attempt == 2:
        return (
            "waist_up_editorial_shift",
            "khung hình chân dung bán thân trên kín đáo, biểu cảm điềm tĩnh, Zero Lip-Sync"
            if prefer_vi
            else "modest waist-up editorial framing, calm composed expression, Zero Lip-Sync",
        )
    return (
        "symbolic_environment_cutaway",
        "chuyển sang cảnh ẩn dụ không gian sạch ấm áp với ánh nắng dịu qua rèm, giữ nguyên nhịp cắt & tinh thần câu chuyện"
        if prefer_vi
        else "clean symbolic atmospheric cutaway with soft sunlight through linen curtains, preserving narrative rhythm",
    )


def _adapt_provider_clauses(
    provider: str,
    item: dict[str, Any],
    aspect: str,
    ingredients: list[str],
    prefer_vi: bool,
) -> tuple[list[str], list[str], dict[str, Any]]:
    clauses: list[str] = []
    errors: list[str] = []
    spec = PROVIDER_SPECS[provider]

    if provider == "chatgpt-htpm":
        clauses.append(
            "ảnh thương mại chân thực, không chữ giả trên bao bì, giữ nguyên nhân vật và bố cục"
            if prefer_vi
            else "clean commercial photography, zero hallucinated label text, preserve character and layout"
        )
        routing = {
            "provider": provider,
            "engine_id": spec["engine_id"],
            "project_id": HTPM_PROJECT_ID,
            "project_url": HTPM_PROJECT_URL,
            "tab_open": "createBackgroundPage",
            "bring_to_front": False,
            "max_parallel_tabs": HTPM_MAX_TABS,
            "delete_conversation_after_download": True,
            "fallback_chain": spec["fallback_chain"],
        }
    elif provider == "gemini-pro":
        if not item.get("has_dialogue", False):
            clauses.append("Zero Lip-Sync")
        clauses.append(
            "tách riêng 2 lượt xuất 9:16 dọc và 16:9 ngang (Ngang\\)"
            if prefer_vi
            else "render two independent aspect formats: 9:16 vertical and 16:9 horizontal (Ngang\\)"
        )
        routing = {
            "provider": provider,
            "engine_id": spec["engine_id"],
            "ordered_accounts": list(GEMINI_ACCOUNTS),
            "tab_open": "createBackgroundPage",
            "bring_to_front": False,
            "dual_formats": spec["dual_formats"],
            "fallback_chain": spec["fallback_chain"],
        }
    elif provider == "flow":
        if len(ingredients) > MAX_FLOW_INGREDIENTS:
            errors.append(f"BLOCKED_TOO_MANY_FLOW_INGREDIENTS({len(ingredients)}>{MAX_FLOW_INGREDIENTS})")
        if _norm_str(item.get("videoMode") or item.get("video_mode")).lower() in {"frames", "khung_hinh", "start_end"}:
            errors.append("BLOCKED_FLOW_FORBIDDEN_FRAMES_MODE")
        clauses.append(
            "chuyển động điện ảnh tự nhiên mượt mà, chế độ Thành phần tham chiếu"
            if prefer_vi
            else "smooth physically grounded cinematic motion in reference Ingredients mode"
        )
        routing = {
            "provider": provider,
            "engine_id": spec["engine_id"],
            "videoMode": "reference",
            "ingredients": ingredients[:MAX_FLOW_INGREDIENTS],
            "ingredients_count": len(ingredients),
            "tab_open": "createBackgroundPage",
            "bring_to_front": False,
            "dual_formats": spec["dual_formats"],
            "fallback_chain": spec["fallback_chain"],
        }
    else:  # muse
        clauses.append(
            "mô tả điện ảnh tinh gọn sạch sẽ"
            if prefer_vi
            else "concise clean cinematic motion framing"
        )
        routing = {
            "provider": provider,
            "engine_id": spec["engine_id"],
            "videoMode": "reference",
            "referenceNodeIds": list(ingredients),
            "tab_open": "createBackgroundPage",
            "bring_to_front": False,
            "dual_formats": spec["dual_formats"],
            "fallback_chain": spec["fallback_chain"],
        }

    if aspect in ("9:16", "9x16", "vertical"):
        clauses.append(
            "bố cục dọc 9:16 chừa khoảng thở an toàn X=54..884, Y=250..1545"
            if prefer_vi
            else "9:16 vertical framing keeping central safe zone X=54..884, Y=250..1545 clear"
        )

    return clauses, errors, routing


def rephrase_single_prompt(
    item: dict[str, Any],
    default_provider: str | None,
    default_brand: str,
    payload_meta: dict[str, Any],
    idx: int,
    override_provider: str | None = None,
) -> dict[str, Any]:
    if not isinstance(item, dict):
        return {
            "id": f"#{idx}",
            "status": "BLOCKED",
            "blocking_errors": ["PROMPT_ITEM_NOT_OBJECT"],
        }

    pid = _norm_str(item.get("id") or item.get("scene_id") or f"P{idx + 1:02d}")
    orig_prompt = _norm_str(item.get("prompt"))
    if not orig_prompt:
        return {
            "id": pid,
            "status": "BLOCKED",
            "blocking_errors": ["MISSING_PROMPT"],
        }

    provider = override_provider or normalize_provider(
        item.get("provider") or default_provider or payload_meta.get("provider")
    )
    brand = _norm_str(item.get("brand") or default_brand or payload_meta.get("brand") or "Studio")
    avpm_active = is_avpm_brand(brand, payload_meta, item)
    aspect = _norm_str(item.get("aspect") or payload_meta.get("aspect") or "9:16")
    attempt = _to_int(item.get("attempt") or item.get("retry_count")) or 1
    if attempt < 1:
        attempt = 1

    prefer_vi = _is_vietnamese(orig_prompt) or _norm_str(item.get("lang")).lower() == "vi"

    intent_before = extract_scene_intent(orig_prompt, item)

    raw_ing = item.get("ingredients") if "ingredients" in item else item.get("referenceNodeIds")
    ingredients = [_norm_str(x) for x in _as_list(raw_ing) if _norm_str(x)]
    if not ingredients and intent_before["node_mentions"]:
        ingredients = [f"node:{n}" for n in intent_before["node_mentions"]]

    has_product = bool(item.get("has_product"))
    sku_ref = _norm_str(item.get("sku_ref"))
    if not sku_ref and intent_before["sku_cutout_refs"]:
        sku_ref = intent_before["sku_cutout_refs"][0]

    blocking_errors: list[str] = []
    if has_product:
        if not sku_ref:
            blocking_errors.append("BLOCKED_NO_SKU_REF")
        elif not is_valid_sku_cutout_filename(sku_ref):
            blocking_errors.append("BLOCKED_SKU_REF_NOT_CUTOUT")

    overlay_boxes = _as_list(item.get("overlay_boxes") or item.get("safe_zone_boxes"))
    safe_zone_violations = validate_safe_zone_9x16_boxes(overlay_boxes) if overlay_boxes else []
    if safe_zone_violations:
        blocking_errors.append("BLOCKED_9X16_SAFE_ZONE_VIOLATION")

    masked, protected_tokens = _mask_protected_tokens(orig_prompt)

    rewritten, moderation_hits = _apply_moderation_rules(masked, prefer_vi=prefer_vi)
    rewritten, desk_lock_info = _apply_empty_desk_lock(
        rewritten, item=item, has_product=has_product, sku_ref=sku_ref, prefer_vi=prefer_vi
    )
    rewritten, avpm_bling_info, bling_errors = _apply_avpm_bling_guard(
        rewritten, item=item, avpm_active=avpm_active, prefer_vi=prefer_vi
    )
    blocking_errors.extend(bling_errors)

    strategy_name, strategy_clause = _determine_retry_strategy(attempt, prefer_vi=prefer_vi)
    provider_clauses, provider_errors, provider_routing = _adapt_provider_clauses(
        provider=provider, item=item, aspect=aspect, ingredients=ingredients, prefer_vi=prefer_vi
    )
    blocking_errors.extend(provider_errors)

    base_clean = _clean_prompt_punctuation(_unmask_protected_tokens(rewritten, protected_tokens))

    tail_clauses: list[str] = []
    if moderation_hits or attempt > 1:
        tail_clauses.append(strategy_clause)
    if desk_lock_info["injected_clause"]:
        tail_clauses.append(desk_lock_info["injected_clause"])
    if avpm_bling_info["injected_clause"]:
        tail_clauses.append(avpm_bling_info["injected_clause"])
    tail_clauses.extend(provider_clauses)

    if intent_before["shot_size"] != "unspecified" and attempt >= 3:
        tail_clauses.append(
            f"giữ cỡ cảnh {intent_before['shot_size']}" if prefer_vi else f"preserve shot size {intent_before['shot_size']}"
        )

    unique_tails = [
        c for c in dict.fromkeys(c.strip() for c in tail_clauses if c and c.strip())
        if c.lower() not in base_clean.lower()
    ]
    rephrased_prompt = f"{base_clean}. {'; '.join(unique_tails)}." if unique_tails else f"{base_clean}."
    rephrased_prompt = _clean_prompt_punctuation(rephrased_prompt) + "."

    # Confirm final prompt is clean of both moderation triggers and (for AVPM) bling tokens
    if avpm_active:
        avpm_bling_info["clean_after"] = not bool(BLING_EFFECT_RE.search(rephrased_prompt))

    intent_after = extract_scene_intent(rephrased_prompt, item)
    protected_nodes_intact = all(tok in rephrased_prompt for tok in intent_before["node_mentions"])
    sku_refs_intact = all(tok in rephrased_prompt for tok in intent_before["sku_cutout_refs"])
    shot_size_preserved = (
        intent_before["shot_size"] == "unspecified"
        or intent_before["shot_size"] == intent_after["shot_size"]
        or f"cỡ cảnh {intent_before['shot_size']}" in rephrased_prompt
        or f"shot size {intent_before['shot_size']}" in rephrased_prompt
    )
    remaining_mod_hits = _MODERATION_REGEX.findall(_mask_protected_tokens(rephrased_prompt)[0])

    final_checks: list[dict[str, Any]] = []
    for fo in _as_list(item.get("final_outputs")):
        if isinstance(fo, dict):
            fpath = _norm_str(fo.get("path") or fo.get("filename"))
            faspect = _norm_str(fo.get("aspect") or aspect)
        else:
            fpath = _norm_str(fo)
            faspect = aspect
        ferrs = validate_final_delivery_name(fpath, expected_aspect=faspect)
        if ferrs:
            blocking_errors.append("BLOCKED_INVALID_FINAL_FILENAME")
        final_checks.append({"path": fpath, "aspect": faspect, "valid": not ferrs, "errors": ferrs})

    unique_errors = list(dict.fromkeys(blocking_errors))
    status = "BLOCKED" if unique_errors else "READY_FOR_RETRY"

    return {
        "id": pid,
        "status": status,
        "brand": brand,
        "avpm_mode": avpm_active,
        "provider": provider,
        "aspect": aspect,
        "seconds": item.get("seconds", 4),
        "attempt": attempt,
        "retry_strategy": strategy_name,
        "error_reason_in": _norm_str(item.get("error_reason") or item.get("moderation_reason")),
        "original_prompt": orig_prompt,
        "rephrased_prompt": rephrased_prompt,
        "moderation_analysis": {
            "triggered_count": len(moderation_hits),
            "categories": sorted({h["category"] for h in moderation_hits}),
            "replacements": moderation_hits,
            "remaining_trigger_count": len(remaining_mod_hits),
        },
        "empty_desk_lock": desk_lock_info,
        "avpm_zero_bling": avpm_bling_info,
        "sku_lock": {
            "has_product": has_product,
            "sku_ref": sku_ref or None,
            "valid": (not has_product) or is_valid_sku_cutout_filename(sku_ref),
        },
        "intent_preservation": {
            "shot_size_before": intent_before["shot_size"],
            "shot_size_after": intent_after["shot_size"],
            "shot_size_preserved": shot_size_preserved,
            "camera_moves_preserved": all(cm in rephrased_prompt for cm in intent_before["camera_moves"]),
            "lighting_preserved": all(lc in rephrased_prompt for lc in intent_before["lighting_cues"]),
            "protected_nodes_intact": protected_nodes_intact,
            "sku_refs_intact": sku_refs_intact,
        },
        "safe_zone_9x16_audit": {
            "boxes_checked": len(overlay_boxes),
            "violations": safe_zone_violations,
            "passed": not safe_zone_violations,
        },
        "final_delivery_checks": final_checks,
        "provider_routing": provider_routing,
        "blocking_errors": unique_errors,
    }


def rephrase_failed_prompts_batch(
    payload: dict[str, Any] | list[Any],
    provider: str | None = None,
    brand: str = "",
) -> dict[str, Any]:
    if isinstance(payload, list):
        meta: dict[str, Any] = {}
        raw_items = payload
    elif isinstance(payload, dict):
        meta = payload
        raw_items = None
        for key in ("prompts", "failed_prompts", "items", "jobs"):
            if isinstance(payload.get(key), list):
                raw_items = payload[key]
                break
        if raw_items is None:
            raise RephraserInputError(
                "JSON đầu vào phải là mảng hoặc chứa khóa 'prompts' / 'failed_prompts' / 'items' / 'jobs'"
            )
    else:
        raise RephraserInputError("Dữ liệu --failed-prompts-json phải là object hoặc array JSON")

    if not raw_items:
        raise RephraserInputError("Danh sách prompt đầu vào không được rỗng")

    explicit_provider = normalize_provider(provider) if _norm_str(provider) else None
    eff_provider = explicit_provider or normalize_provider(_norm_str(meta.get("provider")))
    eff_brand = _norm_str(brand or meta.get("brand") or "Studio")
    date_yymmdd = _norm_str(meta.get("date_yymmdd")) or datetime.now(timezone.utc).strftime("%y%m%d")
    title_vi = _norm_str(meta.get("title_vi") or meta.get("project") or "video hoàn thiện")
    delivery_paths = build_standard_final_delivery_paths(date_yymmdd, eff_brand, title_vi)

    payload_final_checks: list[dict[str, Any]] = []
    for fo in _as_list(meta.get("final_outputs")):
        if isinstance(fo, dict):
            fpath = _norm_str(fo.get("path") or fo.get("filename"))
            faspect = _norm_str(fo.get("aspect"))
        else:
            fpath = _norm_str(fo)
            faspect = ""
        ferrs = validate_final_delivery_name(fpath, expected_aspect=faspect or None)
        payload_final_checks.append({"path": fpath, "aspect": faspect, "valid": not ferrs, "errors": ferrs})

    results = [
        rephrase_single_prompt(
            item=entry,
            default_provider=eff_provider,
            default_brand=eff_brand,
            payload_meta=meta,
            idx=i,
            override_provider=explicit_provider,
        )
        for i, entry in enumerate(raw_items)
    ]

    ready_count = sum(1 for r in results if r["status"] == "READY_FOR_RETRY")
    blocked_items = [r for r in results if r["status"] == "BLOCKED"]
    payload_final_errors = [fc for fc in payload_final_checks if not fc["valid"]]
    overall_status = "BLOCKED" if (blocked_items or payload_final_errors) else "READY"

    return {
        "schema": SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "provider": eff_provider,
        "provider_spec": PROVIDER_SPECS[eff_provider],
        "brand": eff_brand,
        "avpm_zero_bling_active": is_avpm_brand(eff_brand, meta),
        "recommended_final_delivery": delivery_paths,
        "payload_final_checks": payload_final_checks,
        "summary": {
            "total_prompts": len(results),
            "ready_for_retry": ready_count,
            "blocked": len(blocked_items),
            "total_moderation_triggers_resolved": sum(
                r.get("moderation_analysis", {}).get("triggered_count", 0) for r in results
            ),
            "empty_desk_locks_applied": sum(
                1 for r in results if r.get("empty_desk_lock", {}).get("applied")
            ),
            "overall_status": overall_status,
        },
        "rephrased_prompts": results,
    }


# ---------------------------------------------------------------------------
# Offline Self-Test Suite (18 Deterministic Checks)
# ---------------------------------------------------------------------------


def run_self_test() -> int:
    checks: list[tuple[str, bool]] = []

    # T01: Vietnamese gynecological/intimate moderation rephrase preserving shot size Tr + lighting
    t01 = rephrase_failed_prompts_batch(
        {
            "brand": "HTPM",
            "prompts": [
                {
                    "id": "S01",
                    "prompt": "Trung cảnh người phụ nữ lo âu vì viêm nhiễm phụ khoa, khí hư bất thường và ngứa rát vùng kín, ánh sáng ấm tự nhiên trong phòng ngủ",
                    "error_reason": "SAFETY_INTIMATE",
                    "seconds": 4,
                }
            ],
        },
        provider="flow",
        brand="HTPM",
    )
    r01 = t01["rephrased_prompts"][0]
    checks.append((
        "T01 VI intimate/gynecological rephrase preserves Tr + lighting with 0 remaining triggers",
        r01["status"] == "READY_FOR_RETRY"
        and r01["moderation_analysis"]["triggered_count"] >= 3
        and r01["moderation_analysis"]["remaining_trigger_count"] == 0
        and r01["intent_preservation"]["shot_size_before"] == "Tr"
        and r01["intent_preservation"]["lighting_preserved"] is True,
    ))

    # T02: English urological/intimate prompt rephrase preserving camera movement
    t02 = rephrase_failed_prompts_batch(
        {
            "brand": "VietHan",
            "prompts": [
                {
                    "id": "S02",
                    "prompt": "Medium shot slow push-in on an adult man stressed about erectile dysfunction and prostate pain, soft daylight by the window",
                    "error_reason": "MEDICAL_SENSITIVE",
                }
            ],
        },
        provider="gemini-pro",
        brand="VietHan",
    )
    r02 = t02["rephrased_prompts"][0]
    checks.append((
        "T02 EN intimate/urological rephrase preserves camera move + lighting",
        r02["status"] == "READY_FOR_RETRY"
        and "erectile" not in r02["rephrased_prompt"].lower()
        and "prostate" not in r02["rephrased_prompt"].lower()
        and r02["intent_preservation"]["camera_moves_preserved"] is True
        and r02["intent_preservation"]["lighting_preserved"] is True,
    ))

    # T03: Blood, needles, open wound, pus close-up rephrasing keeping close-up C intent
    t03 = rephrase_failed_prompts_batch(
        {
            "brand": "ThienTrang",
            "prompts": [
                {
                    "id": "S03",
                    "prompt": "Cận cảnh kim tiêm, vết thương hở có mụn mủ và chảy máu trên da tay, ánh sáng studio dịu",
                }
            ],
        },
        provider="chatgpt-htpm",
        brand="ThienTrang",
    )
    r03 = t03["rephrased_prompts"][0]
    checks.append((
        "T03 blood/needle/wound rephrase clears triggers & keeps close-up C",
        r03["status"] == "READY_FOR_RETRY"
        and r03["moderation_analysis"]["remaining_trigger_count"] == 0
        and "kim tiêm" not in r03["rephrased_prompt"].lower()
        and r03["intent_preservation"]["shot_size_before"] == "C",
    ))

    # T04: Medical claim + unlabeled loose pills rephrasing
    t04 = rephrase_failed_prompts_batch(
        {
            "brand": "AVPM",
            "prompts": [
                {
                    "id": "S04",
                    "prompt": "Bác sĩ cầm viên thuốc rời trắng khẳng định chữa dứt điểm 100% cho bệnh nhân hấp hối",
                }
            ],
        },
        provider="flow",
        brand="AVPM",
    )
    r04 = t04["rephrased_prompts"][0]
    checks.append((
        "T04 medical claim + loose pills rephrased safely",
        r04["status"] == "READY_FOR_RETRY"
        and r04["moderation_analysis"]["triggered_count"] >= 3
        and r04["moderation_analysis"]["remaining_trigger_count"] == 0,
    ))

    # T05: Minor / child safety (AVPM Mẹ & Bé)
    t05 = rephrase_failed_prompts_batch(
        {
            "brand": "AVPM",
            "prompts": [
                {
                    "id": "S05",
                    "prompt": "Toàn cảnh trẻ em cởi trần và em bé khóc thét đau đớn trong phòng ngủ ấm",
                }
            ],
        },
        provider="flow",
        brand="AVPM",
    )
    r05 = t05["rephrased_prompts"][0]
    checks.append((
        "T05 minor safety rephrases shirtless/crying child into cozy cotton outfit",
        r05["status"] == "READY_FOR_RETRY"
        and "cởi trần" not in r05["rephrased_prompt"].lower()
        and "cotton" in r05["rephrased_prompt"].lower()
        and r05["intent_preservation"]["shot_size_before"] == "T",
    ))

    # T06: Multi-attempt retry escalation (attempt 1 -> 2 -> 3) & @[node:...] preservation
    t06 = rephrase_failed_prompts_batch(
        {
            "brand": "HTPM",
            "prompts": [
                {"id": "A1", "attempt": 1, "prompt": "Cận cảnh @[node:face] đau bụng kinh", "ingredients": ["node_face"]},
                {"id": "A2", "attempt": 2, "prompt": "Trung cảnh @[node:face] đau bụng kinh", "ingredients": ["node_face"]},
                {"id": "A3", "attempt": 3, "prompt": "Toàn cảnh @[node:face] đau bụng kinh", "ingredients": ["node_face"]},
            ],
        },
        provider="flow",
        brand="HTPM",
    )
    r_a1, r_a2, r_a3 = t06["rephrased_prompts"]
    checks.append((
        "T06 multi-attempt retry escalation & @[node:...] intact",
        r_a1["retry_strategy"] == "soft_everyday_cinematic"
        and r_a2["retry_strategy"] == "waist_up_editorial_shift"
        and r_a3["retry_strategy"] == "symbolic_environment_cutaway"
        and all(r["intent_preservation"]["protected_nodes_intact"] for r in (r_a1, r_a2, r_a3)),
    ))

    # T07: Empty Desk Lock (Khóa bàn trống) strips clutter when has_product=False
    t07 = rephrase_failed_prompts_batch(
        {
            "brand": "AVPM",
            "prompts": [
                {
                    "id": "S07",
                    "prompt": "Chị Hậu ngồi bàn tư vấn, trên bàn có vài lọ thuốc không nhãn và giấy tờ bừa bộn",
                    "has_product": False,
                }
            ],
        },
        provider="chatgpt-htpm",
        brand="AVPM",
    )
    r07 = t07["rephrased_prompts"][0]
    checks.append((
        "T07 Empty Desk Lock removes clutter & injects clean empty desk clause",
        r07["status"] == "READY_FOR_RETRY"
        and r07["empty_desk_lock"]["applied"] is True
        and len(r07["empty_desk_lock"]["stripped_clutter_terms"]) >= 1
        and "trống" in r07["rephrased_prompt"].lower(),
    ))

    # T08: SP_*_CUTOUT.png lock (valid cutout passes, missing or fake box blocks exit 2)
    t08_ok = rephrase_failed_prompts_batch(
        {
            "brand": "HTPM",
            "prompts": [
                {
                    "id": "SKU_OK",
                    "prompt": "Dược sĩ cầm @[node:sku] SP_DIEUKINH_CUTOUT.png trên bàn tư vấn",
                    "has_product": True,
                    "sku_ref": "SP_DIEUKINH_CUTOUT.png",
                    "ingredients": ["node:face", "node:sku"],
                }
            ],
        },
        provider="flow",
        brand="HTPM",
    )
    t08_bad = rephrase_failed_prompts_batch(
        {
            "brand": "HTPM",
            "prompts": [
                {"id": "SKU_NONE", "prompt": "Cầm hộp sản phẩm", "has_product": True},
                {"id": "SKU_FAKE", "prompt": "Cầm hộp", "has_product": True, "sku_ref": "fake_box.png"},
            ],
        },
        provider="flow",
        brand="HTPM",
    )
    checks.append((
        "T08 SP_*_CUTOUT.png lock passes valid cutout and blocks missing/non-cutout",
        t08_ok["summary"]["overall_status"] == "READY"
        and "SP_DIEUKINH_CUTOUT.png" in t08_ok["rephrased_prompts"][0]["rephrased_prompt"]
        and t08_bad["summary"]["overall_status"] == "BLOCKED"
        and "BLOCKED_NO_SKU_REF" in t08_bad["rephrased_prompts"][0]["blocking_errors"]
        and "BLOCKED_SKU_REF_NOT_CUTOUT" in t08_bad["rephrased_prompts"][1]["blocking_errors"],
    ))

    # T09: AVPM 0% Bling sanitization (zero bling tokens in output) + force_bling blocking
    t09_clean = rephrase_failed_prompts_batch(
        {
            "brand": "An Vượng Pharma",
            "prompts": [
                {
                    "id": "AV1",
                    "prompt": "Chị Hậu tư vấn nhẹ nhàng với hiệu ứng bụi vàng Bling lấp lánh và Partículas douradas",
                    "effects": ["Gold Glitter"],
                }
            ],
        },
        provider="chatgpt-htpm",
        brand="AVPM",
    )
    t09_forced = rephrase_failed_prompts_batch(
        {
            "brand": "AVPM",
            "prompts": [{"id": "AV2", "prompt": "Chị Hậu", "enable_bling": True}],
        },
        provider="chatgpt-htpm",
        brand="AVPM",
    )
    r_av1 = t09_clean["rephrased_prompts"][0]
    checks.append((
        "T09 AVPM 0% Bling strips bling/glitter (0 tokens in output) and blocks enable_bling=True",
        r_av1["status"] == "READY_FOR_RETRY"
        and r_av1["avpm_zero_bling"]["enforced"] is True
        and r_av1["avpm_zero_bling"]["clean_after"] is True
        and not BLING_EFFECT_RE.search(r_av1["rephrased_prompt"])
        and len(r_av1["avpm_zero_bling"]["stripped_terms"]) >= 2
        and "bề mặt lì sạch tinh tế" in r_av1["rephrased_prompt"]
        and "BLOCKED_AVPM_ZERO_BLING_VIOLATION" in t09_forced["rephrased_prompts"][0]["blocking_errors"],
    ))

    # T10: Non-AVPM brand allows gentle studio shimmer without AVPM blocking
    t10 = rephrase_failed_prompts_batch(
        {
            "brand": "HTPM",
            "prompts": [{"id": "H1", "prompt": "Cảnh chai tinh chất ánh vàng gold sparkle nhẹ"}],
        },
        provider="chatgpt-htpm",
        brand="HTPM",
    )
    checks.append((
        "T10 non-AVPM brand keeps avpm_zero_bling.enforced=False",
        t10["rephrased_prompts"][0]["avpm_zero_bling"]["enforced"] is False
        and t10["summary"]["overall_status"] == "READY",
    ))

    # T11: Provider chatgpt-htpm routing spec + implicit payload provider resolution
    t11_implicit = rephrase_failed_prompts_batch(
        {"brand": "HTPM", "provider": "chatgpt-htpm", "prompts": [{"id": "G1", "prompt": "Chị Hằng tư vấn"}]},
        provider=None,
        brand="HTPM",
    )
    spec_gpt = t11_implicit["rephrased_prompts"][0]["provider_routing"]
    checks.append((
        "T11 chatgpt-htpm routing locks HTPM project, createBackgroundPage & deleteCurrentConversation",
        spec_gpt["provider"] == "chatgpt-htpm"
        and spec_gpt["project_id"] == HTPM_PROJECT_ID
        and spec_gpt["tab_open"] == "createBackgroundPage"
        and spec_gpt["bring_to_front"] is False
        and spec_gpt["max_parallel_tabs"] == 3
        and spec_gpt["delete_conversation_after_download"] is True,
    ))

    # T12: Provider gemini-pro routing spec (u/0..u/9 + Zero Lip-Sync + 9:16/16:9 Ngang)
    spec_gem = t02["rephrased_prompts"][0]["provider_routing"]
    checks.append((
        "T12 gemini-pro routing locks u/0..u/9, Zero Lip-Sync & dual 9:16/Ngang 16:9",
        spec_gem["ordered_accounts"] == list(GEMINI_ACCOUNTS)
        and "Zero Lip-Sync" in r02["rephrased_prompt"]
        and {d["subdir"] for d in spec_gem["dual_formats"]} == {"", "Ngang"},
    ))

    # T13: Provider flow rules (reference mode, <=3 Ingredients, blocks >3 Ingredients & frames mode)
    t13_bad = rephrase_failed_prompts_batch(
        {
            "brand": "HTPM",
            "prompts": [
                {
                    "id": "F_ING",
                    "prompt": "Cảnh 4 thành phần",
                    "ingredients": ["n1", "n2", "n3", "n4"],
                },
                {
                    "id": "F_MODE",
                    "prompt": "Cảnh sai mode",
                    "videoMode": "frames",
                    "ingredients": ["n1"],
                },
            ],
        },
        provider="flow",
        brand="HTPM",
    )
    checks.append((
        "T13 flow blocks >3 Ingredients and forbidden frames mode",
        "BLOCKED_TOO_MANY_FLOW_INGREDIENTS(4>3)" in t13_bad["rephrased_prompts"][0]["blocking_errors"]
        and "BLOCKED_FLOW_FORBIDDEN_FRAMES_MODE" in t13_bad["rephrased_prompts"][1]["blocking_errors"]
        and t01["rephrased_prompts"][0]["provider_routing"]["videoMode"] == "reference",
    ))

    # T14: Provider muse rules (retains referenceNodeIds & concise framing)
    t14 = rephrase_failed_prompts_batch(
        {
            "brand": "HTPM",
            "prompts": [
                {
                    "id": "M1",
                    "prompt": "Phòng tư vấn sáng dịu @[node:room]",
                    "ingredients": ["node_room"],
                }
            ],
        },
        provider="muse",
        brand="HTPM",
    )
    checks.append((
        "T14 muse routing preserves referenceNodeIds and createBackgroundPage",
        t14["rephrased_prompts"][0]["provider_routing"]["referenceNodeIds"] == ["node_room"]
        and t14["rephrased_prompts"][0]["provider_routing"]["tab_open"] == "createBackgroundPage",
    ))

    # T15: 5 Forbidden Black Zones 9:16 (1080x1920; safe X=54..884, Y=250..1545)
    sz_ok = validate_safe_zone_9x16_boxes([
        {"label": "hook_upper", "x1": 60, "y1": 260, "x2": 1020, "y2": 520},
        {"label": "sub_lower", "x1": 60, "y1": 1220, "x2": 880, "y2": 1540},
    ])
    sz_bad = validate_safe_zone_9x16_boxes([
        {"label": "hit_top", "x1": 100, "y1": 200, "x2": 700, "y2": 400},
        {"label": "hit_bottom", "x1": 100, "y1": 1350, "x2": 800, "y2": 1600},
        {"label": "hit_left", "x1": 40, "y1": 300, "x2": 600, "y2": 500},
        {"label": "hit_right_up", "x1": 200, "y1": 300, "x2": 1040, "y2": 500},
        {"label": "hit_right_action", "x1": 200, "y1": 900, "x2": 920, "y2": 1200},
    ])
    checks.append((
        "T15 9:16 Safe Zone validates all 5 black zones accurately",
        len(sz_ok) == 0 and len(sz_bad) == 5,
    ))

    # T16: Final delivery filename compliance `<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4` & `Ngang\`
    fn_ok_9x16 = validate_final_delivery_name("261128 AVPM chăm sóc da mùa lạnh final.mp4", "9:16")
    fn_ok_16x9 = validate_final_delivery_name(r"Ngang\261128 AVPM chăm sóc da mùa lạnh final.mp4", "16:9")
    fn_bad_us = validate_final_delivery_name("261128_AVPM_FINAL.mp4", "9:16")
    fn_bad_ngang = validate_final_delivery_name("261128 AVPM chăm sóc da mùa lạnh final.mp4", "16:9")
    checks.append((
        "T16 Final delivery filename + Ngang\\ validation",
        not fn_ok_9x16 and not fn_ok_16x9
        and "FINAL_NAME_CONTAINS_UNDERSCORE" in fn_bad_us
        and "FINAL_16X9_MUST_BE_IN_NGANG_SUBFOLDER" in fn_bad_ngang,
    ))

    # T17: Intent preservation (shot size + camera move + lighting + SKU cutout)
    t17 = rephrase_failed_prompts_batch(
        {
            "brand": "HTPM",
            "prompts": [
                {
                    "id": "INT1",
                    "prompt": "Trung cảnh push-in nhẹ người phụ nữ bị đau bụng kinh cầm SP_DIEUKINH_CUTOUT.png trên bàn tư vấn, ánh sáng tự nhiên",
                    "has_product": True,
                    "sku_ref": "SP_DIEUKINH_CUTOUT.png",
                }
            ],
        },
        provider="flow",
        brand="HTPM",
    )
    ip17 = t17["rephrased_prompts"][0]["intent_preservation"]
    checks.append((
        "T17 intent preservation keeps Tr, push-in, lighting, and SP_DIEUKINH_CUTOUT.png",
        ip17["shot_size_before"] == "Tr"
        and ip17["shot_size_preserved"] is True
        and ip17["camera_moves_preserved"] is True
        and ip17["lighting_preserved"] is True
        and ip17["sku_refs_intact"] is True,
    ))

    # T18: Full CLI main() UTF-8 roundtrip (exit 0 clean & exit 2 blocked)
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td)
        in_ok = tmp / "failed_ok.json"
        out_ok = tmp / "rephrased_ok.json"
        in_ok.write_text(
            json.dumps(
                {
                    "brand": "AVPM",
                    "date_yymmdd": "261128",
                    "title_vi": "hô hấp khỏe mùa lạnh",
                    "prompts": [
                        {
                            "id": "C01",
                            "prompt": "Trung cảnh Chị Hậu tư vấn nhẹ về tình trạng khó thở nguy kịch trên bàn có lọ thuốc không nhãn với bụi vàng Bling",
                            "has_product": True,
                            "sku_ref": "SP_PHEQUAN_CUTOUT.png",
                            "ingredients": ["node:chi_hau", "node:sku"],
                            "overlay_boxes": [{"label": "title", "x1": 60, "y1": 1150, "x2": 870, "y2": 1450}],
                        }
                    ],
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        buf_out, buf_err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(buf_out), contextlib.redirect_stderr(buf_err):
            rc_ok = main([
                "--failed-prompts-json", str(in_ok),
                "--provider", "flow",
                "--brand", "AVPM",
                "--out-rephrased-json", str(out_ok),
            ])
        written_ok = json.loads(out_ok.read_text(encoding="utf-8"))

        in_blk = tmp / "failed_blk.json"
        out_blk = tmp / "rephrased_blk.json"
        in_blk.write_text(
            json.dumps(
                {
                    "brand": "HTPM",
                    "prompts": [
                        {
                            "id": "BLK1",
                            "prompt": "Cận cảnh sản phẩm",
                            "has_product": True,
                            "overlay_boxes": [{"label": "bad", "x1": 100, "y1": 1200, "x2": 950, "y2": 1500}],
                        }
                    ],
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        buf_out2, buf_err2 = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(buf_out2), contextlib.redirect_stderr(buf_err2):
            rc_blk = main([
                "--failed-prompts-json", str(in_blk),
                "--provider", "flow",
                "--brand", "HTPM",
                "--out-rephrased-json", str(out_blk),
            ])

        checks.append((
            "T18 full CLI UTF-8 roundtrip (exit 0 clean & exit 2 blocked)",
            rc_ok == 0
            and rc_blk == 2
            and "REPHRASED_WRITTEN" in buf_out.getvalue()
            and "BLOCKED_NO_SKU_REF" in buf_err2.getvalue()
            and "BLOCKED_9X16_SAFE_ZONE_VIOLATION" in buf_err2.getvalue()
            and written_ok["recommended_final_delivery"]["9x16_filename"] == "261128 AVPM hô hấp khỏe mùa lạnh final.mp4"
            and written_ok["recommended_final_delivery"]["16x9_rel_path"] == "Ngang\\261128 AVPM hô hấp khỏe mùa lạnh final.mp4",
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
        description="V21 AI Prompt Retry & Moderation Rephraser (Infinite Canvas Parallel Studio)"
    )
    ap.add_argument("--failed-prompts-json", help="Đường dẫn file JSON danh sách prompt bị chặn/kiểm duyệt")
    ap.add_argument(
        "--provider",
        choices=list(PROVIDERS),
        default=None,
        help="Nhà cung cấp mục tiêu: chatgpt-htpm, gemini-pro, flow, muse",
    )
    ap.add_argument("--brand", default="", help="Thương hiệu (vd: AVPM, HTPM, VietHan, ThienTrang)")
    ap.add_argument("--out-rephrased-json", help="Đường dẫn file JSON xuất prompt đã viết lại an toàn")
    ap.add_argument("--self-test", action="store_true", help="Chạy 18 ca kiểm thử offline và in SELF_TEST_OK")

    args = ap.parse_args(argv)
    if args.self_test:
        return run_self_test()

    if not args.failed_prompts_json:
        ap.error("Cần truyền --failed-prompts-json (hoặc dùng --self-test)")

    try:
        in_path = Path(args.failed_prompts_json)
        if not in_path.is_file():
            raise RephraserInputError(f"Không tìm thấy file --failed-prompts-json: {in_path}")
        payload = json.loads(in_path.read_text(encoding="utf-8-sig"))
        result = rephrase_failed_prompts_batch(
            payload=payload,
            provider=args.provider,
            brand=args.brand,
        )
        out_text = json.dumps(result, ensure_ascii=False, indent=2)
        if args.out_rephrased_json:
            out_p = Path(args.out_rephrased_json)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(out_text, encoding="utf-8")
            s = result["summary"]
            print(
                f"REPHRASED_WRITTEN {out_p} status={s['overall_status']} "
                f"ready={s['ready_for_retry']} blocked={s['blocked']} "
                f"triggers_resolved={s['total_moderation_triggers_resolved']}"
            )
        else:
            print(out_text)

        for item in result["rephrased_prompts"]:
            if item["status"] == "BLOCKED":
                print(f"BLOCKED {item['id']}: {', '.join(item['blocking_errors'])}", file=sys.stderr)
        for fc in result["payload_final_checks"]:
            if not fc["valid"]:
                print(f"BLOCKED_FINAL {fc['path']}: {', '.join(fc['errors'])}", file=sys.stderr)

        return 2 if result["summary"]["overall_status"] == "BLOCKED" else 0
    except (RephraserInputError, OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
