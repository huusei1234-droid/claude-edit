#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""brave_cdp_tab_pool_load_balancer.py — Bộ Cân Bằng Tải Hàng Đợi Tab Ngầm Brave CDP :9333 (Chuẩn V22 Centennial).

Điều phối & cân bằng tải hàng đợi tạo ảnh/video AI song song trên `2–5` tab ngầm
`createBackgroundPage` (`0%` cướp chuột, `background=True`, `bring_to_front=False`)
của trình duyệt Brave `:9333` theo chuẩn khóa thép Full Studio V22:

1. **Khóa Thép Tab Pool Ngầm (`2–5` tabs, mặc định `4`) trên Brave `:9333`**:
   - Mọi tab đều mở bằng `createBackgroundPage` (`Target.createTarget` với `background: true`),
     tuyệt đối `0%` cướp chuột (`mouse_steal_pct = 0`, `bring_to_front = False`, `focus_steal = False`).
   - Cân bằng tải theo thời gian hoàn tất ước tính nhỏ nhất (Earliest-Finish-Time) kết hợp giới hạn
     song song theo từng nhà cung cấp: ChatGPT Plus HTPM tối đa `3` tab, Google Flow AI Ultra tối đa
     `4` tab × `4` dự án độc lập, Gemini Web Pro tối đa `min(pool_size, alive_profiles)` tab và
     **không bao giờ** để 2 tab song song trong cùng 1 wave đụng chung 1 hồ sơ `u/k`.

2. **Kiểm Tra Khóa Cứng Tự Xóa Chat Tạm Dự Án `HTPM` (Tạo Ảnh Tầng 1)**:
   - Bắt buộc mở đúng URL Dự án `HTPM`:
     `https://chatgpt.com/g/g-p-6b093335deb88191accc76e34088233f/project`.
   - Bắt buộc gắn móc tự xóa cuộc trò chuyện tạm (`deleteCurrentConversation`) ngay sau khi tải ảnh
     và dọn bảng Infinite Canvas (`cleanup_exported_canvas_nodes`). Từ chối (`exit 2`) mọi cấu hình
     tắt xóa chat tạm hoặc mở ChatGPT ngoài Dự án `HTPM`.
   - Chuỗi dự phòng 4 tầng tạo ảnh:
     `ChatGPT Plus HTPM (3 tab //) → Gemini Image 2.1 → Flow Nano Banana Pro → Muse Image`.

3. **Khóa Cứng Chuỗi Video `Gemini Pro u/0..u/9 → Google Flow → Muse`**:
   - Chuẩn hóa đủ `10/10` hồ sơ `u/0 .. u/9` (hồ sơ bị bỏ sót tự động đánh dấu `exhausted=False` để
     chống lọt lưới). Chặn tuyệt đối (`NO_PREMATURE_FLOW_CALL`, `exit 2`) mọi yêu cầu gọi tắt
     Google Flow / `flow-driver.js` / Sora / Muse khi bất kỳ nick `u/0..u/9` nào còn lượt.
   - Chỉ khi `10/10` nick `u/0..u/9` đều `exhausted=True` mới mở khóa Tầng 2 Google Flow
     (`videoMode="reference"` / `Thành phần`, kẹp `<= 3` `@[node:...]` ưu tiên giữ `SP_*_CUTOUT.png`,
     tự động xoay nick khi `video_credits < 20` hoặc `image_credits < 5`, xuất kép `9:16` + `16:9`
     vào thư mục con `Ngang\`), và tự động chuyển Tầng 3 `Muse` (`muse::muse-video`) khi mọi nick
     Flow hợp lệ đều cạn dưới ngưỡng.

4. **Kiểm Định Tuân Thủ V22 Centennial Toàn Hệ Thống**:
   - 5 Vùng Đen Cấm `9:16` (`1080×1920`, vùng an toàn chuẩn `X=54..884, Y=250..1545`).
   - Khóa ảnh tách nền sản phẩm thật `SP_*_CUTOUT.png` cho mọi cảnh chứa bao bì/hộp/lọ/chai.
   - Cấm tuyệt đối hiệu ứng Bling/Glitter (`0% Bling`) cho thương hiệu `AVPM` / `An Vượng Pharma`.
   - Chuẩn tên xuất `<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4` & tách riêng bản ngang `Ngang\`.

Chỉ dùng thư viện chuẩn Python 3.11+.
"""

from __future__ import annotations

import argparse
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import io
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from typing import Any
from unicodedata import normalize

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

# ---------------------------------------------------------------------------
# Constants — Full Studio V22 Centennial Hard-Locks
# ---------------------------------------------------------------------------

SCHEMA_VERSION = "ai-video-account-rotator/v22-brave-cdp-load-balancer@1"

EXIT_OK = 0
EXIT_INPUT_ERROR = 1
EXIT_POLICY_BLOCKED = 2

VN_TZ = timezone(timedelta(hours=7))

# Brave CDP & background tab pool limits
BRAVE_CDP_PORT = 9333
BRAVE_CDP_ENDPOINT = f"http://127.0.0.1:{BRAVE_CDP_PORT}"
TAB_OPEN_METHOD = "createBackgroundPage"
CDP_TARGET_CREATE_METHOD = "Target.createTarget"
MIN_POOL_SIZE = 2
MAX_POOL_SIZE = 5
DEFAULT_POOL_SIZE = 4

# ChatGPT Plus Dự án HTPM (Image Tier 1)
CHATGPT_HTPM_PROJECT_ID = "g-p-6b093335deb88191accc76e34088233f"
CHATGPT_HTPM_PROJECT_URL = f"https://chatgpt.com/g/{CHATGPT_HTPM_PROJECT_ID}/project"
CHATGPT_HTPM_MAX_PARALLEL_TABS = 3
CHATGPT_DELETE_CHAT_HOOK = "deleteCurrentConversation"
CANVAS_CLEANUP_HOOK = "cleanup_exported_canvas_nodes"

# Image fallback chain (4 tiers)
IMAGE_PROVIDER_CHAIN: tuple[dict[str, Any], ...] = (
    {
        "tier": 1,
        "key": "chatgpt",
        "provider": "chatgpt-plus-htpm",
        "provider_id": "chatgpt::chatgpt-image",
        "max_parallel_tabs": CHATGPT_HTPM_MAX_PARALLEL_TABS,
        "est_duration_s": 38,
        "cleanup_overhead_s": 4,
        "target_url": CHATGPT_HTPM_PROJECT_URL,
    },
    {
        "tier": 2,
        "key": "gemini_image",
        "provider": "gemini-image-2.1",
        "provider_id": "flow::flow-nano-banana-2-1",
        "max_parallel_tabs": 3,
        "est_duration_s": 22,
        "cleanup_overhead_s": 2,
        "target_url": "https://flow.google.com/",
    },
    {
        "tier": 3,
        "key": "flow_image",
        "provider": "flow-nano-banana-pro",
        "provider_id": "flow::flow-nano-banana-pro",
        "max_parallel_tabs": 4,
        "est_duration_s": 20,
        "cleanup_overhead_s": 2,
        "target_url": "https://flow.google.com/",
    },
    {
        "tier": 4,
        "key": "muse_image",
        "provider": "muse-image",
        "provider_id": "muse::muse-image",
        "max_parallel_tabs": 2,
        "est_duration_s": 28,
        "cleanup_overhead_s": 2,
        "target_url": "https://muse.local/",
    },
)

# Video chain: Gemini Pro u/0..u/9 -> Google Flow Thành phần -> Muse
GEMINI_PROFILE_IDS: tuple[str, ...] = tuple(f"u/{idx}" for idx in range(10))
GEMINI_SUPPORTED_DURATIONS: tuple[int, ...] = (10, 15)

FLOW_MAX_PARALLEL_TABS = 4
FLOW_MIN_VIDEO_CREDITS = 20
FLOW_MIN_IMAGE_CREDITS = 5
DEFAULT_FLOW_VIDEO_COST = 10
MAX_FLOW_INGREDIENTS = 3
FORCED_FLOW_VIDEO_MODE = "reference"
FORCED_FLOW_VIDEO_MODE_LABEL = "Thành phần"
DEFAULT_MUSE_ACCOUNT = "muse-default"

DEFAULT_FLOW_ACCOUNTS_SEED: tuple[dict[str, Any], ...] = (
    {
        "email": "capcutvid274@gmail.com",
        "video_credits": 200,
        "image_credits": 40,
        "exhausted": False,
        "cost_per_video": DEFAULT_FLOW_VIDEO_COST,
    },
    {
        "email": "hangndna@gmail.com",
        "video_credits": 1000,
        "image_credits": 100,
        "exhausted": False,
        "cost_per_video": DEFAULT_FLOW_VIDEO_COST,
    },
)

VIDEO_DUAL_FORMATS: tuple[dict[str, str], ...] = (
    {"aspect": "9:16", "resolution": "1080x1920", "subdir": ""},
    {"aspect": "16:9", "resolution": "1920x1080", "subdir": "Ngang\\"},
)

# 9:16 TikTok x Reels Safe Zone (1080x1920)
SAFE_9X16_WIDTH = 1080
SAFE_9X16_HEIGHT = 1920
SAFE_9X16_X_MIN = 54
SAFE_9X16_X_MAX_STRICT = 884
SAFE_9X16_X_MAX_UPPER = 1024
SAFE_9X16_Y_MIN = 250
SAFE_9X16_Y_MAX = 1545
SAFE_9X16_BUTTON_COL_Y_START = 860

# Error / Block codes
ERR_PREMATURE_FLOW = "NO_PREMATURE_FLOW_CALL"
ERR_HTPM_URL = "HTPM_PROJECT_URL_VIOLATION"
ERR_HTPM_DELETE = "HTPM_TEMP_CHAT_DELETE_REQUIRED"
ERR_SKU_MISSING = "SKU_CUTOUT_MISSING"
ERR_AVPM_BLING = "AVPM_BLING_FORBIDDEN"
ERR_SAFE_ZONE = "SAFE_ZONE_9X16_VIOLATION"
ERR_FILENAME = "FILENAME_STANDARD_VIOLATION"
ERR_NGANG_DIR = "NGANG_SUBDIR_REQUIRED"
ERR_NO_IMAGE_PROVIDER = "NO_AVAILABLE_IMAGE_PROVIDER"

# Regex matchers
GEMINI_ID_RE = re.compile(
    r"^(?:gemini[-_/]*)?(?:https?://gemini\.google\.com/)?(?:u/)?([0-9])(?:/.*)?$",
    re.IGNORECASE,
)
PREMATURE_FLOW_TARGET_RE = re.compile(
    r"(?:flow[-_]?driver(?:\.js)?|google[-_\s]?flow|flow::|^flow$|flow[-_]omni|"
    r"muse::|^muse$|sora::|^sora$)",
    re.IGNORECASE,
)
NODE_MENTION_RE = re.compile(r"^@\[node:([^\]]+)\]$", re.IGNORECASE)
SHORT_NODE_RE = re.compile(r"^@?node:([A-Za-z0-9_.\-/\\]+)$", re.IGNORECASE)
PACKAGING_KEYWORDS_RE = re.compile(
    r"(?:bao\s*bì|hộp\s*sản\s*phẩm|vỏ\s*hộp|nhãn\s*sản\s*phẩm|\bhộp\b|\blọ\b|\bchai\b|"
    r"\btuýp\b|\bpackage\b|\bpackaging\b|\bproduct\s*box\b|\bbottle\b|\bjar\b|\btube\b)",
    re.IGNORECASE,
)
SKU_CUTOUT_RE = re.compile(r"(?:^|[/\\:])SP_[A-Z0-9][A-Z0-9_-]*_CUTOUT\.png$", re.IGNORECASE)
SKU_CUTOUT_ANYWHERE_RE = re.compile(r"SP_[A-Z0-9][A-Z0-9_-]*_CUTOUT\.png", re.IGNORECASE)
AVPM_BRAND_RE = re.compile(r"(?:^|\b)(?:avpm|an\s*vượng(?:\s*pharma)?)(?:\b|$)", re.IGNORECASE)
BLING_FORBIDDEN_RE = re.compile(
    r"(?:bling(?:\s*-?\s*bling)?|gold\s*glitter|glitter|kim\s*tuyến|lấp\s*lánh\s*vàng\s*kim|"
    r"3d\s*gold\s*bling|sparkle\s*bling|hạt\s*vàng\s*bling|ánh\s*kim\s*chói)",
    re.IGNORECASE,
)
FINAL_FILENAME_RE = re.compile(
    r"^(?P<yymmdd>\d{6}) (?P<brand>[A-Za-zÀ-ỹ0-9][A-Za-zÀ-ỹ0-9&\-.]{0,31}) "
    r"(?P<title>[^\r\n/\\:*?\"<>|_]+?) final\.mp4$"
)
EXCLUDED_CAPCUT_RE = re.compile(r"capcut(?:vid)?274", re.IGNORECASE)


class LoadBalancerInputError(ValueError):
    """Lỗi tham số CLI hoặc cấu trúc dữ liệu JSON đầu vào."""


# ---------------------------------------------------------------------------
# Data Models
# ---------------------------------------------------------------------------


@dataclass
class GeminiProfile:
    """Trạng thái 1 tài khoản Gemini Web Pro trong dải u/0..u/9."""

    account_id: str
    prefix: str
    email: str = ""
    exhausted: bool = False
    remaining_videos: int | None = None
    present_in_input: bool = False
    exhausted_reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "account_id": self.account_id,
            "prefix": self.prefix,
            "email": self.email,
            "exhausted": self.exhausted,
            "remaining_videos": self.remaining_videos,
            "present_in_input": self.present_in_input,
            "exhausted_reason": self.exhausted_reason,
            "videos_url": f"https://gemini.google.com/{self.prefix}videos",
        }


@dataclass
class FlowAccount:
    """Trạng thái 1 tài khoản Google Flow ở Tầng 2."""

    email: str
    video_credits: int
    image_credits: int
    exhausted: bool = False
    disabled: bool = False
    excluded: bool = False
    cost_per_video: int = DEFAULT_FLOW_VIDEO_COST

    def to_dict(self) -> dict[str, Any]:
        return {
            "email": self.email,
            "video_credits": self.video_credits,
            "image_credits": self.image_credits,
            "exhausted": self.exhausted,
            "disabled": self.disabled,
            "excluded": self.excluded,
            "cost_per_video": self.cost_per_video,
        }


@dataclass
class ProfilePoolState:
    """Trạng thái đầy đủ của Gemini u/0..u/9, Google Flow, Muse và tình trạng kênh tạo ảnh."""

    gemini_profiles: list[GeminiProfile]
    flow_accounts: list[FlowAccount]
    muse_account: str = DEFAULT_MUSE_ACCOUNT
    image_provider_available: dict[str, bool] = field(
        default_factory=lambda: {
            "chatgpt": True,
            "gemini_image": True,
            "flow_image": True,
            "muse_image": True,
        }
    )
    exclude_capcut274: bool = False


@dataclass
class TaskSpec:
    """Một tác vụ tạo ảnh hoặc video trong hàng đợi."""

    task_id: str
    kind: str  # "image" | "video"
    prompt: str = ""
    brand: str = "HTPM"
    date_yymmdd: str = ""
    title_vi: str = ""
    duration_s: int = 10
    aspect: str = "9:16"
    dual_format: bool = True
    reference_ids: list[str] = field(default_factory=list)
    requires_sku: bool = False
    style_tags: list[str] = field(default_factory=list)
    overlay_boxes: list[dict[str, Any]] = field(default_factory=list)
    target_provider: str = "auto"
    target_driver: str = ""
    force_flow: bool = False
    video_mode: str = FORCED_FLOW_VIDEO_MODE
    project_url: str = ""
    auto_delete_chat: bool = True
    keep_temp_chat: bool = False
    cleanup_canvas_nodes: bool = True
    output_filename: str = ""
    output_dir: str = ""
    horizontal_output_path: str = ""
    priority: int = 0


# ---------------------------------------------------------------------------
# Normalization & Helper Utilities
# ---------------------------------------------------------------------------


def _nfc(val: Any) -> str:
    return normalize("NFC", val.strip()) if isinstance(val, str) else ""


def _to_int_or_none(val: Any) -> int | None:
    if isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return int(val)
    if isinstance(val, str):
        s = val.strip()
        if re.fullmatch(r"-?\d+", s):
            return int(s)
    return None


def _now_iso_vn() -> str:
    return datetime.now(VN_TZ).isoformat(timespec="seconds")


def _today_yymmdd() -> str:
    return datetime.now(VN_TZ).strftime("%y%m%d")


def validate_pool_size(pool_size: int) -> int:
    """Khóa cứng số lượng tab ngầm Brave `:9333` trong khoảng `[2..5]`."""
    if isinstance(pool_size, bool) or not isinstance(pool_size, int):
        raise LoadBalancerInputError("pool_size phải là số nguyên trong khoảng 2..5.")
    if pool_size < MIN_POOL_SIZE or pool_size > MAX_POOL_SIZE:
        raise LoadBalancerInputError(
            f"pool_size={pool_size} vượt phạm vi khóa cứng [{MIN_POOL_SIZE}..{MAX_POOL_SIZE}] tab ngầm."
        )
    return pool_size


def normalize_gemini_profile_id(raw: Any) -> str | None:
    """Chuẩn hóa mã profile Gemini Web Pro về `u/0` .. `u/9`."""
    s = _nfc(str(raw)) if raw is not None else ""
    if not s:
        return None
    m = GEMINI_ID_RE.match(s)
    if not m:
        return None
    idx = int(m.group(1))
    if 0 <= idx <= 9:
        return f"u/{idx}"
    return None


def is_avpm_brand(brand: str, prompt: str = "") -> bool:
    """Nhận diện dự án thuộc An Vượng Pharma (`AVPM`) để áp luật `0% Bling`."""
    return bool(AVPM_BRAND_RE.search(_nfc(brand)) or AVPM_BRAND_RE.search(_nfc(prompt)))


def sanitize_flow_ingredients(raw_refs: list[str]) -> dict[str, Any]:
    """Khử trùng và kẹp cứng tối đa `3` `@[node:...]` Ingredients, luôn ưu tiên giữ `SP_*_CUTOUT.png`."""
    deduped: list[str] = []
    seen: set[str] = set()
    duplicates: list[str] = []

    for raw in raw_refs:
        s = _nfc(str(raw)) if raw is not None else ""
        if not s:
            continue
        m_full = NODE_MENTION_RE.match(s)
        if m_full:
            s = _nfc(m_full.group(1))
        else:
            m_short = SHORT_NODE_RE.match(s)
            if m_short:
                s = _nfc(m_short.group(1))
        if not s:
            continue
        key = s.casefold()
        if key in seen:
            duplicates.append(s)
            continue
        seen.add(key)
        deduped.append(s)

    dropped: list[str] = []
    if len(deduped) > MAX_FLOW_INGREDIENTS:
        sku_items = [x for x in deduped if SKU_CUTOUT_ANYWHERE_RE.search(x)]
        non_sku = [x for x in deduped if not SKU_CUTOUT_ANYWHERE_RE.search(x)]
        selected_set = set(sku_items[:MAX_FLOW_INGREDIENTS])
        remaining_slots = MAX_FLOW_INGREDIENTS - len(selected_set)
        selected_set.update(non_sku[: max(0, remaining_slots)])
        kept = [x for x in deduped if x in selected_set][:MAX_FLOW_INGREDIENTS]
        kept_set = set(kept)
        dropped = [x for x in deduped if x not in kept_set]
        deduped = kept

    return {
        "ingredients": deduped,
        "mention_tags": [f"@[node:{x}]" for x in deduped],
        "duplicates_removed": duplicates,
        "dropped_excess_ingredients": dropped,
    }


def validate_safe_zone_9x16(boxes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Kiểm tra danh sách hộp chữ/overlay 9:16 (1080x1920) chống tràn 5 Vùng Đen Cấm.

    5 Vùng Đen Cấm:
      1. Đỉnh: Y < 250 (0..248px)
      2. Đáy: Y > 1545 (1548..1920px)
      3. Lề trái: X < 54 (0..52px)
      4. Lề phải nửa trên (Y < 860): X > 1024 (1026..1080px)
      5. Cột nút tương tác Phải-Dưới (Y >= 860): X > 884 (886..1080px)
         -> Khung an toàn tổng quát bắt buộc: X=54..884, Y=250..1545.
    """
    violations: list[dict[str, Any]] = []
    for idx, box in enumerate(boxes):
        if not isinstance(box, dict):
            continue
        bid = _nfc(str(box.get("id") or box.get("label") or f"box-{idx + 1}"))
        x1 = _to_int_or_none(box.get("x1") if "x1" in box else box.get("x"))
        y1 = _to_int_or_none(box.get("y1") if "y1" in box else box.get("y"))
        if "x2" in box:
            x2 = _to_int_or_none(box.get("x2"))
        else:
            w = _to_int_or_none(box.get("w") if "w" in box else box.get("width"))
            x2 = (x1 + w) if (x1 is not None and w is not None) else None
        if "y2" in box:
            y2 = _to_int_or_none(box.get("y2"))
        else:
            h = _to_int_or_none(box.get("h") if "h" in box else box.get("height"))
            y2 = (y1 + h) if (y1 is not None and h is not None) else None

        if None in (x1, y1, x2, y2):
            violations.append({
                "box_id": bid,
                "zones": ["INVALID_COORDS"],
                "detail": f"Thiếu tọa độ hợp lệ (x1,y1,x2,y2) cho '{bid}'.",
            })
            continue

        assert x1 is not None and y1 is not None and x2 is not None and y2 is not None
        zones: list[str] = []
        if x2 <= x1 or y2 <= y1:
            zones.append("DEGENERATE_BOX")
        if y1 < SAFE_9X16_Y_MIN:
            zones.append(f"TOP_BLACK_ZONE(y1={y1}<{SAFE_9X16_Y_MIN})")
        if y2 > SAFE_9X16_Y_MAX:
            zones.append(f"BOTTOM_BLACK_ZONE(y2={y2}>{SAFE_9X16_Y_MAX})")
        if x1 < SAFE_9X16_X_MIN:
            zones.append(f"LEFT_MARGIN_ZONE(x1={x1}<{SAFE_9X16_X_MIN})")
        if y1 < SAFE_9X16_BUTTON_COL_Y_START and x2 > SAFE_9X16_X_MAX_UPPER:
            zones.append(f"RIGHT_UPPER_MARGIN(x2={x2}>{SAFE_9X16_X_MAX_UPPER})")
        if y2 > SAFE_9X16_BUTTON_COL_Y_START and x2 > SAFE_9X16_X_MAX_STRICT:
            zones.append(f"RIGHT_BOTTOM_INTERACTION_COL(x2={x2}>{SAFE_9X16_X_MAX_STRICT})")
        # Kiểm tra khung bảo toàn chuẩn X=54..884 cho mọi phần tử yêu cầu strict_safe_box
        if box.get("strict_safe_box", True) and x2 > SAFE_9X16_X_MAX_STRICT:
            tag = f"STRICT_SAFE_X_OVERFLOW(x2={x2}>{SAFE_9X16_X_MAX_STRICT})"
            if not any("RIGHT_BOTTOM_INTERACTION_COL" in z for z in zones):
                zones.append(tag)

        if zones:
            violations.append({
                "box_id": bid,
                "rect": [x1, y1, x2, y2],
                "zones": zones,
                "detail": (
                    f"Hộp '{bid}' [{x1},{y1},{x2},{y2}] xâm phạm vùng đen cấm 9:16 "
                    f"(chuẩn X={SAFE_9X16_X_MIN}..{SAFE_9X16_X_MAX_STRICT}, "
                    f"Y={SAFE_9X16_Y_MIN}..{SAFE_9X16_Y_MAX}): {', '.join(zones)}."
                ),
            })
    return violations


def validate_final_filename(filename: str) -> tuple[bool, str]:
    """Kiểm tra chuẩn đặt tên `<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4`."""
    fn = _nfc(filename)
    if not fn:
        return False, "Tên tệp rỗng."
    if "/" in fn or "\\" in fn:
        fn = Path(fn.replace("\\", "/")).name
    if "_" in fn:
        return False, f"Tên tệp '{fn}' chứa gạch dưới '_'; cấm đặt kiểu IN_HOA_GACH_DUOI."
    m = FINAL_FILENAME_RE.match(fn)
    if not m:
        return (
            False,
            f"Tên tệp '{fn}' không khớp chuẩn '<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4'.",
        )
    yymmdd = m.group("yymmdd")
    month = int(yymmdd[2:4])
    day = int(yymmdd[4:6])
    if not (1 <= month <= 12 and 1 <= day <= 31):
        return False, f"Tiền tố ngày YYMMDD='{yymmdd}' không hợp lệ trong '{fn}'."
    title = m.group("title").strip()
    if not title or title == title.upper() and any(ch.isalpha() for ch in title) and len(title) > 6:
        return False, f"Phần tiêu đề '{title}' không được viết IN HOA toàn bộ."
    return True, fn


def build_canonical_final_paths(task: TaskSpec) -> dict[str, Any]:
    """Tạo bộ đường dẫn chuẩn 9:16 (thư mục gốc nhãn hàng) và 16:9 (thư mục con `Ngang\\`)."""
    yymmdd = _nfc(task.date_yymmdd) or _today_yymmdd()
    brand = _nfc(task.brand) or "HTPM"
    title = _nfc(task.title_vi) or f"video cảnh {task.task_id.lower()}"
    canonical_name = _nfc(task.output_filename) if task.output_filename else f"{yymmdd} {brand} {title} final.mp4"

    base_dir = _nfc(task.output_dir).rstrip("\\/")
    if base_dir:
        v_path = f"{base_dir}\\{canonical_name}"
        h_path = f"{base_dir}\\Ngang\\{canonical_name}"
    else:
        v_path = canonical_name
        h_path = f"Ngang\\{canonical_name}"

    return {
        "canonical_filename": canonical_name,
        "vertical_9x16_path": v_path,
        "horizontal_16x9_path": h_path,
        "horizontal_subdir": "Ngang\\",
    }


def validate_horizontal_ngang_path(path_str: str) -> bool:
    """Kiểm tra bản ngang 16:9 bắt buộc nằm trong thư mục con `Ngang\\`."""
    norm = _nfc(path_str).replace("/", "\\")
    if not norm:
        return True
    parts = [p for p in norm.split("\\") if p]
    return len(parts) >= 2 and parts[-2].casefold() == "ngang"


# ---------------------------------------------------------------------------
# Input Parsing — Profiles Pool & Tasks Queue
# ---------------------------------------------------------------------------


def _extract_list_by_keys(raw: Any, keys: tuple[str, ...]) -> list[Any]:
    if isinstance(raw, list):
        return raw
    if not isinstance(raw, dict):
        return []
    for k in keys:
        val = raw.get(k)
        if isinstance(val, list):
            return val
        if isinstance(val, dict) and isinstance(val.get("accounts"), list):
            return val["accounts"]
    accounts = raw.get("accounts")
    if isinstance(accounts, dict):
        for k in keys:
            val = accounts.get(k)
            if isinstance(val, list):
                return val
    return []


def _parse_gemini_profile(entry: Any) -> GeminiProfile | None:
    if isinstance(entry, str):
        pid = normalize_gemini_profile_id(entry)
        if not pid:
            return None
        return GeminiProfile(account_id=pid, prefix=f"{pid}/", exhausted=False, present_in_input=True)
    if not isinstance(entry, dict):
        return None
    raw_id = (
        entry.get("account_id")
        or entry.get("id")
        or entry.get("profile")
        or entry.get("prefix")
        or entry.get("account")
    )
    pid = normalize_gemini_profile_id(raw_id)
    if not pid:
        return None

    rem: int | None = None
    for k in ("remaining_videos", "remaining", "quota", "credits", "remaining_quota"):
        if k in entry and entry[k] is not None:
            parsed_rem = _to_int_or_none(entry[k])
            if parsed_rem is not None:
                rem = max(0, parsed_rem)
                break

    if "exhausted" in entry and isinstance(entry["exhausted"], bool):
        is_exh = entry["exhausted"]
    else:
        st = _nfc(str(entry.get("status", ""))).casefold()
        is_exh = st in {"exhausted", "empty", "depleted", "out_of_quota"} or (rem is not None and rem <= 0)

    if is_exh and rem is None:
        rem = 0

    return GeminiProfile(
        account_id=pid,
        prefix=f"{pid}/",
        email=_nfc(entry.get("email", "")),
        exhausted=is_exh,
        remaining_videos=rem,
        present_in_input=True,
        exhausted_reason=_nfc(entry.get("exhausted_reason") or entry.get("reason") or ""),
    )


def _parse_flow_account(entry: Any, exclude_capcut274: bool = False) -> FlowAccount | None:
    if isinstance(entry, str):
        email = _nfc(entry)
        if not email:
            return None
        excl = exclude_capcut274 and bool(EXCLUDED_CAPCUT_RE.search(email))
        return FlowAccount(
            email=email,
            video_credits=0 if excl else 200,
            image_credits=0 if excl else 40,
            exhausted=excl,
            excluded=excl,
        )
    if not isinstance(entry, dict):
        return None
    email = _nfc(entry.get("email") or entry.get("id") or entry.get("account") or entry.get("name"))
    if not email:
        return None
    excl = bool(entry.get("excluded", False)) or (exclude_capcut274 and bool(EXCLUDED_CAPCUT_RE.search(email)))
    generic = _to_int_or_none(entry.get("credits"))

    v_cred: int | None = None
    for k in ("video_credits", "video", "video_quota", "credits_video", "videoCredits"):
        if k in entry and entry[k] is not None:
            v_cred = _to_int_or_none(entry[k])
            if v_cred is not None:
                break
    if v_cred is None:
        v_cred = generic if generic is not None else 0

    i_cred: int | None = None
    for k in ("image_credits", "image", "image_quota", "credits_image", "imageCredits"):
        if k in entry and entry[k] is not None:
            i_cred = _to_int_or_none(entry[k])
            if i_cred is not None:
                break
    if i_cred is None:
        i_cred = generic if generic is not None else 0

    cost = max(
        1,
        _to_int_or_none(entry.get("cost_per_video") or entry.get("video_cost") or entry.get("cost"))
        or DEFAULT_FLOW_VIDEO_COST,
    )
    return FlowAccount(
        email=email,
        video_credits=max(0, v_cred),
        image_credits=max(0, i_cred),
        exhausted=bool(entry.get("exhausted", False)) or excl,
        disabled=bool(entry.get("disabled", False)),
        excluded=excl,
        cost_per_video=cost,
    )


def normalize_profile_pool(raw_profiles: Any = None) -> ProfilePoolState:
    """Chuẩn hóa trạng thái 10/10 profile Gemini u/0..u/9, Flow, Muse và trạng thái kênh ảnh."""
    if raw_profiles is None:
        raw_obj: Any = {}
    elif isinstance(raw_profiles, (dict, list)):
        raw_obj = raw_profiles
    else:
        raise LoadBalancerInputError("Dữ liệu --gemini-profiles-json phải là JSON object hoặc array.")

    slot_map: dict[str, GeminiProfile] = {
        pid: GeminiProfile(
            account_id=pid,
            prefix=f"{pid}/",
            exhausted=False,
            remaining_videos=None,
            present_in_input=False,
            exhausted_reason="unverified_missing_from_profiles_json",
        )
        for pid in GEMINI_PROFILE_IDS
    }

    gem_entries = _extract_list_by_keys(
        raw_obj,
        ("gemini_profiles", "gemini_accounts", "gemini_web_pro", "gemini_web", "profiles", "gemini"),
    )
    for item in gem_entries:
        parsed = _parse_gemini_profile(item)
        if parsed and parsed.account_id in slot_map:
            slot_map[parsed.account_id] = parsed

    exclude_capcut = bool(raw_obj.get("exclude_capcut274", False)) if isinstance(raw_obj, dict) else False
    flow_entries = _extract_list_by_keys(raw_obj, ("flow_accounts", "google_flow", "flow"))
    if not flow_entries:
        flow_entries = [dict(x) for x in DEFAULT_FLOW_ACCOUNTS_SEED]

    flow_accounts: list[FlowAccount] = []
    for item in flow_entries:
        fa = _parse_flow_account(item, exclude_capcut274=exclude_capcut)
        if fa is not None:
            flow_accounts.append(fa)

    muse_acc = DEFAULT_MUSE_ACCOUNT
    img_avail = {
        "chatgpt": True,
        "gemini_image": True,
        "flow_image": True,
        "muse_image": True,
    }
    if isinstance(raw_obj, dict):
        muse_raw = raw_obj.get("muse_account") or raw_obj.get("muse")
        if isinstance(muse_raw, str) and _nfc(muse_raw):
            muse_acc = _nfc(muse_raw)
        elif isinstance(muse_raw, dict):
            muse_acc = _nfc(muse_raw.get("account") or muse_raw.get("id") or DEFAULT_MUSE_ACCOUNT) or DEFAULT_MUSE_ACCOUNT

        raw_img_health = raw_obj.get("image_providers") or raw_obj.get("provider_health") or {}
        if isinstance(raw_img_health, dict):
            alias_map = {
                "chatgpt": ("chatgpt", "chatgpt_plus", "chatgpt_htpm", "chatgpt::chatgpt-image"),
                "gemini_image": ("gemini_image", "gemini-image-2.1", "flow::flow-nano-banana-2-1"),
                "flow_image": ("flow_image", "flow-nano-banana-pro", "flow::flow-nano-banana-pro"),
                "muse_image": ("muse_image", "muse-image", "muse::muse-image"),
            }
            for canon_key, aliases in alias_map.items():
                for a in aliases:
                    if a in raw_img_health:
                        val = raw_img_health[a]
                        if isinstance(val, bool):
                            img_avail[canon_key] = val
                        elif isinstance(val, str):
                            img_avail[canon_key] = val.strip().casefold() not in {
                                "down",
                                "offline",
                                "exhausted",
                                "unavailable",
                                "false",
                                "error",
                            }
                        elif isinstance(val, dict):
                            img_avail[canon_key] = bool(val.get("available", True)) and not bool(
                                val.get("exhausted", False)
                            )
                        break

    return ProfilePoolState(
        gemini_profiles=[slot_map[pid] for pid in GEMINI_PROFILE_IDS],
        flow_accounts=flow_accounts,
        muse_account=muse_acc,
        image_provider_available=img_avail,
        exclude_capcut274=exclude_capcut,
    )


def normalize_tasks(raw_tasks: Any) -> list[TaskSpec]:
    """Chuẩn hóa danh sách tác vụ ảnh/video từ `--tasks-json`."""
    default_brand = "HTPM"
    default_date = ""
    default_out_dir = ""

    if isinstance(raw_tasks, list):
        items = raw_tasks
    elif isinstance(raw_tasks, dict):
        default_brand = _nfc(raw_tasks.get("brand") or "HTPM") or "HTPM"
        default_date = _nfc(raw_tasks.get("date_yymmdd") or "")
        default_out_dir = _nfc(raw_tasks.get("output_dir") or "")
        items = raw_tasks.get("tasks") or raw_tasks.get("queue") or raw_tasks.get("items") or raw_tasks.get("scenes")
        if not isinstance(items, list):
            raise LoadBalancerInputError("File --tasks-json phải chứa mảng 'tasks' (hoặc là JSON array).")
    else:
        raise LoadBalancerInputError("File --tasks-json phải là JSON array hoặc object có mảng 'tasks'.")

    if not items:
        raise LoadBalancerInputError("Hàng đợi tác vụ rỗng (cần ít nhất 1 task ảnh hoặc video).")

    tasks: list[TaskSpec] = []
    seen_ids: set[str] = set()
    for idx, entry in enumerate(items):
        if not isinstance(entry, dict):
            raise LoadBalancerInputError(f"Task ở vị trí {idx} phải là JSON object.")

        tid = _nfc(str(entry.get("task_id") or entry.get("id") or entry.get("scene_id") or f"T{idx + 1:02d}"))
        if tid in seen_ids:
            tid = f"{tid}_{idx + 1}"
        seen_ids.add(tid)

        raw_kind = _nfc(str(entry.get("kind") or entry.get("type") or entry.get("mode") or "video")).casefold()
        if raw_kind in {"image", "img", "ref", "reference_image", "photo", "ảnh"}:
            kind = "image"
        elif raw_kind in {"video", "vid", "clip", "shot", "tvc", "reel"}:
            kind = "video"
        else:
            raise LoadBalancerInputError(f"Task '{tid}' có kind='{raw_kind}' không hợp lệ (chỉ nhận 'image' hoặc 'video').")

        dur = _to_int_or_none(entry.get("duration_s") or entry.get("duration") or entry.get("seconds"))
        if dur is None:
            dur = 10 if kind == "video" else 0
        else:
            dur = max(1, min(15, dur)) if kind == "video" else max(0, dur)

        raw_refs = entry.get("reference_ids") or entry.get("ingredients") or entry.get("refs") or []
        refs = [_nfc(str(r)) for r in raw_refs if r is not None and _nfc(str(r))] if isinstance(raw_refs, list) else []

        raw_styles = entry.get("style_tags") or entry.get("effects") or []
        if isinstance(raw_styles, str):
            styles = [_nfc(raw_styles)] if _nfc(raw_styles) else []
        elif isinstance(raw_styles, list):
            styles = [_nfc(str(s)) for s in raw_styles if s is not None and _nfc(str(s))]
        else:
            styles = []

        raw_boxes = entry.get("overlay_boxes") or entry.get("safe_zone_boxes") or []
        boxes = [dict(b) for b in raw_boxes if isinstance(b, dict)] if isinstance(raw_boxes, list) else []

        auto_del = entry.get("auto_delete_chat", True)
        if not isinstance(auto_del, bool):
            auto_del = str(auto_del).strip().casefold() not in {"false", "0", "no"}

        keep_chat = bool(entry.get("keep_temp_chat", False))
        cleanup_canvas = bool(entry.get("cleanup_canvas_nodes", True))
        dual_fmt = bool(entry.get("dual_format", kind == "video"))

        tasks.append(
            TaskSpec(
                task_id=tid,
                kind=kind,
                prompt=_nfc(str(entry.get("prompt", ""))),
                brand=_nfc(str(entry.get("brand") or default_brand)) or default_brand,
                date_yymmdd=_nfc(str(entry.get("date_yymmdd") or default_date)),
                title_vi=_nfc(str(entry.get("title_vi") or entry.get("title") or "")),
                duration_s=dur,
                aspect=_nfc(str(entry.get("aspect") or "9:16")) or "9:16",
                dual_format=dual_fmt,
                reference_ids=refs,
                requires_sku=bool(entry.get("requires_sku", False)),
                style_tags=styles,
                overlay_boxes=boxes,
                target_provider=_nfc(str(entry.get("target_provider") or entry.get("provider") or "auto")) or "auto",
                target_driver=_nfc(str(entry.get("target_driver") or entry.get("driver") or "")),
                force_flow=bool(entry.get("force_flow", False) or entry.get("skip_gemini", False)),
                video_mode=_nfc(str(entry.get("videoMode") or entry.get("video_mode") or FORCED_FLOW_VIDEO_MODE)),
                project_url=_nfc(str(entry.get("project_url") or "")),
                auto_delete_chat=auto_del,
                keep_temp_chat=keep_chat,
                cleanup_canvas_nodes=cleanup_canvas,
                output_filename=_nfc(str(entry.get("output_filename") or "")),
                output_dir=_nfc(str(entry.get("output_dir") or default_out_dir)),
                horizontal_output_path=_nfc(str(entry.get("horizontal_output_path") or "")),
                priority=_to_int_or_none(entry.get("priority")) or 0,
            )
        )
    return tasks


# ---------------------------------------------------------------------------
# Policy Auditing & Provider Selection
# ---------------------------------------------------------------------------


def summarize_gemini_profiles(pool: ProfilePoolState) -> dict[str, Any]:
    """Tổng hợp trạng thái 10/10 tài khoản Gemini Web Pro `u/0..u/9`."""
    alive = [p for p in pool.gemini_profiles if not p.exhausted]
    exhausted = [p for p in pool.gemini_profiles if p.exhausted]
    all_10 = len(exhausted) == len(GEMINI_PROFILE_IDS) and len(alive) == 0
    return {
        "total_profiles": len(GEMINI_PROFILE_IDS),
        "alive_count": len(alive),
        "exhausted_count": len(exhausted),
        "alive_profiles": [p.account_id for p in alive],
        "exhausted_profiles": [p.account_id for p in exhausted],
        "all_10_exhausted": all_10,
        "flow_unlocked": all_10,
        "profiles": [p.to_dict() for p in pool.gemini_profiles],
    }


def evaluate_flow_account(acc: FlowAccount) -> tuple[bool, str]:
    """Đánh giá 1 nick Google Flow: ngưỡng đổi nick `video_credits < 20` hoặc `image_credits < 5`."""
    if acc.excluded:
        return False, "EXCLUDED_ACCOUNT"
    if acc.disabled:
        return False, "ACCOUNT_DISABLED"
    if acc.exhausted:
        return False, "MARKED_EXHAUSTED"
    reasons: list[str] = []
    if acc.video_credits < FLOW_MIN_VIDEO_CREDITS:
        reasons.append(f"video_credits={acc.video_credits} < {FLOW_MIN_VIDEO_CREDITS}")
    if acc.image_credits < FLOW_MIN_IMAGE_CREDITS:
        reasons.append(f"image_credits={acc.image_credits} < {FLOW_MIN_IMAGE_CREDITS}")
    if reasons:
        return False, "; ".join(reasons)
    return True, f"ELIGIBLE(video={acc.video_credits}, image={acc.image_credits})"


def resolve_gemini_duration(requested_s: int) -> tuple[int, str | None]:
    """Gemini Web Pro chỉ chạy 10s/15s; yêu cầu <12s tự quy đổi thành 10s, >=12s thành 15s."""
    if requested_s >= 12:
        return 15, None
    if requested_s == 10:
        return 10, None
    return 10, f"Gemini Web Pro hỗ trợ 10s/15s -> tự quy đổi {requested_s}s thành 10s."


def _is_premature_flow_request(task: TaskSpec) -> tuple[bool, str]:
    if task.force_flow:
        return True, "force_flow=True"
    for cand in (task.target_provider, task.target_driver):
        s = _nfc(cand)
        if not s or s.casefold() in {"auto", "gemini", "gemini-web", "gemini-web-pro", "gemini::gemini-video"}:
            continue
        if PREMATURE_FLOW_TARGET_RE.search(s):
            return True, s
    return False, ""


def audit_task_compliance(
    task: TaskSpec,
    all_10_gemini_exhausted: bool,
) -> tuple[list[dict[str, str]], list[str]]:
    """Kiểm định toàn bộ luật khóa cứng V22 cho 1 tác vụ trước khi đưa vào Tab Pool."""
    blocks: list[dict[str, str]] = []
    warnings: list[str] = []

    # 1. Khóa chuỗi video: Gemini Pro u/0..u/9 -> Flow -> Muse
    if task.kind == "video" and not all_10_gemini_exhausted:
        is_prem, prem_target = _is_premature_flow_request(task)
        if is_prem:
            blocks.append({
                "code": ERR_PREMATURE_FLOW,
                "detail": (
                    f"Task '{task.task_id}' gọi tắt '{prem_target}' khi dàn Gemini Pro u/0..u/9 "
                    f"chưa cạn 10/10. Bắt buộc xoay cạn sạch u/0..u/9 trước khi mở Flow/Muse!"
                ),
            })

    # 2. Khóa Dự án HTPM + Tự xóa chat tạm cho tác vụ tạo ảnh ChatGPT Plus
    if task.kind == "image":
        if task.project_url:
            if CHATGPT_HTPM_PROJECT_ID not in task.project_url:
                blocks.append({
                    "code": ERR_HTPM_URL,
                    "detail": (
                        f"Task '{task.task_id}' mở URL '{task.project_url}' nằm ngoài Dự án HTPM "
                        f"({CHATGPT_HTPM_PROJECT_URL})."
                    ),
                })
        if (not task.auto_delete_chat) or task.keep_temp_chat:
            blocks.append({
                "code": ERR_HTPM_DELETE,
                "detail": (
                    f"Task '{task.task_id}' tắt tự xóa chat tạm (auto_delete_chat={task.auto_delete_chat}, "
                    f"keep_temp_chat={task.keep_temp_chat}). Bắt buộc bật {CHATGPT_DELETE_CHAT_HOOK}!"
                ),
            })

    # 3. Khóa ảnh tách nền sản phẩm thật SP_*_CUTOUT.png
    needs_sku = task.requires_sku or bool(PACKAGING_KEYWORDS_RE.search(task.prompt))
    if needs_sku:
        has_sku_ref = any(SKU_CUTOUT_RE.search(r) or SKU_CUTOUT_ANYWHERE_RE.search(r) for r in task.reference_ids)
        if not has_sku_ref:
            blocks.append({
                "code": ERR_SKU_MISSING,
                "detail": (
                    f"Task '{task.task_id}' mô tả bao bì/sản phẩm nhưng thiếu ảnh tách nền thật "
                    f"SP_*_CUTOUT.png trong reference_ids."
                ),
            })

    # 4. Khóa 0% Bling cho An Vượng Pharma (AVPM)
    if is_avpm_brand(task.brand, task.prompt):
        combined_text = " ".join([task.prompt, *task.style_tags])
        m_bling = BLING_FORBIDDEN_RE.search(combined_text)
        if m_bling:
            blocks.append({
                "code": ERR_AVPM_BLING,
                "detail": (
                    f"Task '{task.task_id}' (thương hiệu {task.brand}) vi phạm luật 0% Bling cho AVPM: "
                    f"phát hiện từ khóa cấm '{m_bling.group(0)}'."
                ),
            })

    # 5. Kiểm tra 5 Vùng Đen Cấm 9:16 (X=54..884, Y=250..1545)
    if task.aspect == "9:16" and task.overlay_boxes:
        sz_violations = validate_safe_zone_9x16(task.overlay_boxes)
        for v in sz_violations:
            blocks.append({
                "code": ERR_SAFE_ZONE,
                "detail": f"Task '{task.task_id}': {v['detail']}",
            })

    # 6. Chuẩn đặt tên <YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4 & thư mục con Ngang\
    if task.kind == "video":
        if task.output_filename:
            ok_fn, msg_fn = validate_final_filename(task.output_filename)
            if not ok_fn:
                blocks.append({
                    "code": ERR_FILENAME,
                    "detail": f"Task '{task.task_id}': {msg_fn}",
                })
        if task.horizontal_output_path and not validate_horizontal_ngang_path(task.horizontal_output_path):
            blocks.append({
                "code": ERR_NGANG_DIR,
                "detail": (
                    f"Task '{task.task_id}': Đường dẫn bản ngang 16:9 '{task.horizontal_output_path}' "
                    f"bắt buộc phải nằm trong thư mục con 'Ngang\\'."
                ),
            })

    # Cảnh báo nhẹ nếu Flow yêu cầu vượt 3 ingredients hoặc chế độ Khung hình
    if task.kind == "video":
        if len(task.reference_ids) > MAX_FLOW_INGREDIENTS:
            warnings.append(
                f"[{task.task_id}] Có {len(task.reference_ids)} reference_ids > {MAX_FLOW_INGREDIENTS}; "
                f"khi chạy Flow/Muse sẽ kẹp tối đa {MAX_FLOW_INGREDIENTS} ảnh (ưu tiên giữ SP_*_CUTOUT.png)."
            )
        if task.video_mode.casefold() in {"frames", "frame", "khung hình", "khung_hinh", "start_end"}:
            warnings.append(
                f"[{task.task_id}] Từ chối videoMode='{task.video_mode}'; ép về chế độ "
                f"'{FORCED_FLOW_VIDEO_MODE_LABEL}' (videoMode='{FORCED_FLOW_VIDEO_MODE}')."
            )

    return blocks, warnings


# ---------------------------------------------------------------------------
# Brave :9333 Background Tab Pool Load Balancer Engine
# ---------------------------------------------------------------------------


def _make_tab_worker(slot: int, cdp_port: int) -> dict[str, Any]:
    return {
        "worker_slot": slot,
        "tab_id": f"brave-bg-tab-{slot}",
        "browser": "Brave",
        "cdp_port": cdp_port,
        "cdp_endpoint": f"http://127.0.0.1:{cdp_port}",
        "open_method": TAB_OPEN_METHOD,
        "cdp_create_target": {
            "method": CDP_TARGET_CREATE_METHOD,
            "params": {"url": "about:blank", "background": True, "newWindow": False},
        },
        "background": True,
        "bring_to_front": False,
        "focus_steal": False,
        "mouse_steal_pct": 0,
        "estimated_load_s": 0,
        "task_count": 0,
        "task_ids": [],
        "providers_used": [],
        "accounts_used": [],
        "htpm_cleanup_ops": 0,
        "canvas_cleanup_ops": 0,
    }


def _select_image_provider(pool: ProfilePoolState) -> dict[str, Any] | None:
    for tier_cfg in IMAGE_PROVIDER_CHAIN:
        if pool.image_provider_available.get(tier_cfg["key"], True):
            return tier_cfg
    return None


def _estimate_video_duration_s(tier: int, eff_sec: int, dual_format: bool) -> int:
    passes = 2 if dual_format else 1
    if tier == 1:
        base = 95 if eff_sec <= 10 else 125
    elif tier == 2:
        base = 45 if eff_sec <= 5 else (65 if eff_sec <= 10 else 85)
    else:
        base = 75
    return base * passes


def _pick_least_loaded_tab(
    workers: list[dict[str, Any]],
    candidate_slots: list[int],
) -> dict[str, Any]:
    """Chọn tab ngầm có tải ước tính nhỏ nhất (phá hòa theo slot nhỏ hơn)."""
    candidates = [workers[s] for s in candidate_slots]
    candidates.sort(key=lambda w: (w["estimated_load_s"], w["task_count"], w["worker_slot"]))
    return candidates[0]


def balance_task_queue(
    tasks: list[TaskSpec],
    pool: ProfilePoolState,
    pool_size: int = DEFAULT_POOL_SIZE,
    cdp_port: int = BRAVE_CDP_PORT,
) -> dict[str, Any]:
    """Cân bằng tải hàng đợi ảnh & video trên `2–5` tab ngầm Brave `:9333` (`createBackgroundPage`)."""
    valid_pool_size = validate_pool_size(pool_size)
    gemini_summary = summarize_gemini_profiles(pool)
    all_10_gemini_exhausted = gemini_summary["all_10_exhausted"]

    workers = [_make_tab_worker(i + 1, cdp_port) for i in range(valid_pool_size)]
    warnings: list[str] = []
    blocked_tasks: list[dict[str, Any]] = []
    held_pending_gemini: list[str] = []
    scheduled: list[dict[str, Any]] = []
    flow_rotation_events: list[dict[str, Any]] = []
    waves: list[dict[str, Any]] = []

    if cdp_port != BRAVE_CDP_PORT:
        warnings.append(
            f"[CDP_PORT_NONSTANDARD] Đang dùng cổng CDP :{cdp_port} (chuẩn Full Studio là Brave :{BRAVE_CDP_PORT})."
        )

    # Bước 1: Kiểm định tuân thủ V22 cho từng task
    image_queue: list[TaskSpec] = []
    video_queue: list[TaskSpec] = []
    for task in tasks:
        blocks, task_warns = audit_task_compliance(task, all_10_gemini_exhausted=all_10_gemini_exhausted)
        warnings.extend(task_warns)
        if blocks:
            blocked_tasks.append({
                "task_id": task.task_id,
                "kind": task.kind,
                "brand": task.brand,
                "status": "BLOCKED",
                "error_codes": [b["code"] for b in blocks],
                "reasons": [b["detail"] for b in blocks],
            })
            continue
        if task.kind == "image":
            image_queue.append(task)
        else:
            video_queue.append(task)

    # Sắp xếp ưu tiên cao trước (priority giảm dần, giữ nguyên thứ tự gốc khi bằng nhau)
    image_queue.sort(key=lambda t: -t.priority)
    video_queue.sort(key=lambda t: -t.priority)

    # Theo dõi trạng thái làm việc của Gemini u/0..u/9 và Google Flow
    alive_gemini = [p for p in pool.gemini_profiles if not p.exhausted]
    gemini_rem: dict[str, int | None] = {p.account_id: p.remaining_videos for p in alive_gemini}

    working_flow = [
        FlowAccount(
            email=a.email,
            video_credits=a.video_credits,
            image_credits=a.image_credits,
            exhausted=a.exhausted,
            disabled=a.disabled,
            excluded=a.excluded,
            cost_per_video=a.cost_per_video,
        )
        for a in pool.flow_accounts
    ]
    flow_ptr = 0
    flow_audit_skipped: list[dict[str, Any]] = []
    for fa in working_flow:
        ok_f, reason_f = evaluate_flow_account(fa)
        if not ok_f:
            flow_audit_skipped.append({
                "email": fa.email,
                "reason": reason_f,
                "video_credits": fa.video_credits,
                "image_credits": fa.image_credits,
            })

    wave_seq = 0
    htpm_tasks_scheduled = 0
    htpm_cleanup_attached = 0

    # ------------------------------------------------------------------
    # Bước 2: Lập lịch Hàng Đợi ẢNH (ChatGPT Plus HTPM 3 tab // -> Fallback 4 tầng)
    # ------------------------------------------------------------------
    if image_queue:
        img_tier = _select_image_provider(pool)
        if img_tier is None:
            for t in image_queue:
                blocked_tasks.append({
                    "task_id": t.task_id,
                    "kind": "image",
                    "brand": t.brand,
                    "status": "BLOCKED",
                    "error_codes": [ERR_NO_IMAGE_PROVIDER],
                    "reasons": ["Cả 4 tầng tạo ảnh (ChatGPT HTPM -> Gemini -> Flow -> Muse) đều không khả dụng."],
                })
        else:
            if img_tier["tier"] > 1:
                warnings.append(
                    f"[IMAGE_FALLBACK_ACTIVE] ChatGPT Plus HTPM không khả dụng -> chuyển sang "
                    f"Tầng {img_tier['tier']} {img_tier['provider']} ({img_tier['provider_id']})."
                )
            max_img_tabs = min(valid_pool_size, img_tier["max_parallel_tabs"])
            # Chia thành từng wave tối đa `max_img_tabs` (ChatGPT HTPM <= 3 tab song song!)
            for start_i in range(0, len(image_queue), max_img_tabs):
                wave_items = image_queue[start_i : start_i + max_img_tabs]
                wave_seq += 1
                used_slots_in_wave: set[int] = set()
                wave_records: list[dict[str, Any]] = []

                for t in wave_items:
                    avail_slots = [i for i in range(valid_pool_size) if i not in used_slots_in_wave]
                    tab = _pick_least_loaded_tab(workers, avail_slots)
                    slot_idx = tab["worker_slot"] - 1
                    used_slots_in_wave.add(slot_idx)

                    start_s = tab["estimated_load_s"]
                    est_s = img_tier["est_duration_s"] + img_tier["cleanup_overhead_s"]
                    end_s = start_s + est_s

                    tab["estimated_load_s"] = end_s
                    tab["task_count"] += 1
                    tab["task_ids"].append(t.task_id)
                    if img_tier["provider"] not in tab["providers_used"]:
                        tab["providers_used"].append(img_tier["provider"])
                    acct_label = "chatgpt-plus-htpm" if img_tier["tier"] == 1 else f"{img_tier['key']}-default"
                    if acct_label not in tab["accounts_used"]:
                        tab["accounts_used"].append(acct_label)

                    is_htpm = img_tier["tier"] == 1
                    if is_htpm:
                        htpm_tasks_scheduled += 1
                        htpm_cleanup_attached += 1
                        tab["htpm_cleanup_ops"] += 1
                    if t.cleanup_canvas_nodes:
                        tab["canvas_cleanup_ops"] += 1

                    ing_info = sanitize_flow_ingredients(t.reference_ids)
                    rec = {
                        "task_id": t.task_id,
                        "kind": "image",
                        "brand": t.brand,
                        "tier": img_tier["tier"],
                        "provider": img_tier["provider"],
                        "provider_id": img_tier["provider_id"],
                        "account": acct_label,
                        "target_url": CHATGPT_HTPM_PROJECT_URL if is_htpm else img_tier["target_url"],
                        "htpm_project_locked": is_htpm,
                        "auto_delete_temp_chat": is_htpm,
                        "delete_chat_hook": CHATGPT_DELETE_CHAT_HOOK if is_htpm else "",
                        "cleanup_canvas_nodes": t.cleanup_canvas_nodes,
                        "canvas_cleanup_hook": CANVAS_CLEANUP_HOOK if t.cleanup_canvas_nodes else "",
                        "reference_ids": ing_info["ingredients"],
                        "wave": wave_seq,
                        "worker_slot": tab["worker_slot"],
                        "tab_id": tab["tab_id"],
                        "open_method": TAB_OPEN_METHOD,
                        "background": True,
                        "bring_to_front": False,
                        "mouse_steal_pct": 0,
                        "cdp_port": cdp_port,
                        "start_s": start_s,
                        "end_s": end_s,
                        "estimated_duration_s": est_s,
                    }
                    scheduled.append(rec)
                    wave_records.append({
                        "task_id": t.task_id,
                        "tab_id": tab["tab_id"],
                        "account": acct_label,
                        "provider": img_tier["provider"],
                        "start_s": start_s,
                        "end_s": end_s,
                    })

                waves.append({
                    "wave": wave_seq,
                    "kind": "image",
                    "provider": img_tier["provider"],
                    "concurrent_tabs": len(wave_records),
                    "max_provider_tabs": max_img_tabs,
                    "tasks": wave_records,
                })

    # ------------------------------------------------------------------
    # Bước 3: Lập lịch Hàng Đợi VIDEO (Gemini Pro u/0..u/9 -> Flow -> Muse)
    # ------------------------------------------------------------------
    muse_used_count = 0
    if video_queue and not all_10_gemini_exhausted:
        # TẦNG 1: GEMINI WEB PRO u/0..u/9
        v_idx = 0
        gemini_round = 0
        while v_idx < len(video_queue):
            eligible_profiles = [
                p for p in alive_gemini if (gemini_rem[p.account_id] is None or gemini_rem[p.account_id] > 0)
            ]
            if not eligible_profiles:
                break

            wave_slots = min(valid_pool_size, len(eligible_profiles), len(video_queue) - v_idx)
            wave_seq += 1
            start_offset = (gemini_round * valid_pool_size) % len(eligible_profiles)
            rotated_profiles = eligible_profiles[start_offset:] + eligible_profiles[:start_offset]
            gemini_round += 1

            used_slots_in_wave: set[int] = set()
            wave_records = []

            for w_slot in range(wave_slots):
                prof = rotated_profiles[w_slot]
                t = video_queue[v_idx]
                v_idx += 1

                if gemini_rem[prof.account_id] is not None:
                    gemini_rem[prof.account_id] -= 1

                eff_sec, dur_note = resolve_gemini_duration(t.duration_s)
                if dur_note:
                    warnings.append(f"[{t.task_id}] {dur_note}")

                avail_slots = [i for i in range(valid_pool_size) if i not in used_slots_in_wave]
                tab = _pick_least_loaded_tab(workers, avail_slots)
                used_slots_in_wave.add(tab["worker_slot"] - 1)

                start_s = tab["estimated_load_s"]
                est_s = _estimate_video_duration_s(tier=1, eff_sec=eff_sec, dual_format=t.dual_format)
                end_s = start_s + est_s

                tab["estimated_load_s"] = end_s
                tab["task_count"] += 1
                tab["task_ids"].append(t.task_id)
                if "gemini-web-pro" not in tab["providers_used"]:
                    tab["providers_used"].append("gemini-web-pro")
                if prof.account_id not in tab["accounts_used"]:
                    tab["accounts_used"].append(prof.account_id)
                if t.cleanup_canvas_nodes:
                    tab["canvas_cleanup_ops"] += 1

                out_paths = build_canonical_final_paths(t)
                ing_info = sanitize_flow_ingredients(t.reference_ids)
                rec = {
                    "task_id": t.task_id,
                    "kind": "video",
                    "brand": t.brand,
                    "tier": 1,
                    "provider": "gemini-web-pro",
                    "provider_id": "gemini::gemini-video",
                    "account": prof.account_id,
                    "prefix": prof.prefix,
                    "email": prof.email,
                    "target_url": f"https://gemini.google.com/{prof.prefix}videos",
                    "requested_duration_s": t.duration_s,
                    "effective_duration_s": eff_sec,
                    "reference_ids": ing_info["ingredients"],
                    "dual_formats": [dict(f) for f in VIDEO_DUAL_FORMATS] if t.dual_format else [dict(VIDEO_DUAL_FORMATS[0])],
                    "output_paths": out_paths,
                    "cleanup_canvas_nodes": t.cleanup_canvas_nodes,
                    "canvas_cleanup_hook": CANVAS_CLEANUP_HOOK if t.cleanup_canvas_nodes else "",
                    "wave": wave_seq,
                    "worker_slot": tab["worker_slot"],
                    "tab_id": tab["tab_id"],
                    "open_method": TAB_OPEN_METHOD,
                    "background": True,
                    "bring_to_front": False,
                    "mouse_steal_pct": 0,
                    "cdp_port": cdp_port,
                    "start_s": start_s,
                    "end_s": end_s,
                    "estimated_duration_s": est_s,
                }
                scheduled.append(rec)
                wave_records.append({
                    "task_id": t.task_id,
                    "tab_id": tab["tab_id"],
                    "account": prof.account_id,
                    "provider": "gemini-web-pro",
                    "start_s": start_s,
                    "end_s": end_s,
                })

            waves.append({
                "wave": wave_seq,
                "kind": "video",
                "provider": "gemini-web-pro",
                "concurrent_tabs": len(wave_records),
                "max_provider_tabs": min(valid_pool_size, len(eligible_profiles)),
                "distinct_profiles": [r["account"] for r in wave_records],
                "tasks": wave_records,
            })

        if v_idx < len(video_queue):
            held_pending_gemini = [t.task_id for t in video_queue[v_idx:]]
            warnings.append(
                f"[GEMINI_DRAIN_INCOMPLETE] Còn {len(held_pending_gemini)} tác vụ video "
                f"({', '.join(held_pending_gemini)}) bị giữ sau cổng khóa cho tới khi đủ 10/10 hồ sơ "
                f"u/0..u/9 xác nhận exhausted=true mới được mở khóa Google Flow."
            )

    elif video_queue and all_10_gemini_exhausted:
        # TẦNG 2 -> TẦNG 3: GOOGLE FLOW THÀNH PHẦN (<= 4 TAB × 4 DỰ ÁN) -> MUSE
        max_flow_tabs = min(valid_pool_size, FLOW_MAX_PARALLEL_TABS)
        for start_i in range(0, len(video_queue), max_flow_tabs):
            wave_items = video_queue[start_i : start_i + max_flow_tabs]
            wave_seq += 1
            used_slots_in_wave = set()
            wave_records = []
            wave_providers: set[str] = set()

            for proj_idx, t in enumerate(wave_items):
                chosen_flow: FlowAccount | None = None
                while flow_ptr < len(working_flow):
                    cand = working_flow[flow_ptr]
                    ok_f, reason_f = evaluate_flow_account(cand)
                    if ok_f:
                        chosen_flow = cand
                        break
                    flow_rotation_events.append({
                        "at_task": t.task_id,
                        "from_account": cand.email,
                        "reason": reason_f,
                        "action": "SKIP_BELOW_THRESHOLD",
                    })
                    flow_ptr += 1

                avail_slots = [i for i in range(valid_pool_size) if i not in used_slots_in_wave]
                tab = _pick_least_loaded_tab(workers, avail_slots)
                used_slots_in_wave.add(tab["worker_slot"] - 1)

                ing_info = sanitize_flow_ingredients(t.reference_ids)
                out_paths = build_canonical_final_paths(t)
                eff_sec = max(1, min(15, t.duration_s))
                forced_ref_mode = t.video_mode.casefold() in {"frames", "frame", "khung hình", "khung_hinh", "start_end"}

                if chosen_flow is not None:
                    before_v = chosen_flow.video_credits
                    chosen_flow.video_credits = max(0, chosen_flow.video_credits - chosen_flow.cost_per_video)

                    start_s = tab["estimated_load_s"]
                    est_s = _estimate_video_duration_s(tier=2, eff_sec=eff_sec, dual_format=t.dual_format)
                    end_s = start_s + est_s
                    tab["estimated_load_s"] = end_s
                    tab["task_count"] += 1
                    tab["task_ids"].append(t.task_id)
                    if "google-flow-ingredients" not in tab["providers_used"]:
                        tab["providers_used"].append("google-flow-ingredients")
                    if chosen_flow.email not in tab["accounts_used"]:
                        tab["accounts_used"].append(chosen_flow.email)
                    if t.cleanup_canvas_nodes:
                        tab["canvas_cleanup_ops"] += 1

                    flow_project_slot = f"flow-project-{(proj_idx % FLOW_MAX_PARALLEL_TABS) + 1}"
                    rec = {
                        "task_id": t.task_id,
                        "kind": "video",
                        "brand": t.brand,
                        "tier": 2,
                        "provider": "google-flow-ingredients",
                        "provider_id": "flow::flow-omni-1.2-flash",
                        "account": chosen_flow.email,
                        "flow_project_slot": flow_project_slot,
                        "target_url": "https://flow.google.com/",
                        "videoMode": FORCED_FLOW_VIDEO_MODE,
                        "videoModeLabel": FORCED_FLOW_VIDEO_MODE_LABEL,
                        "forced_reference_mode": forced_ref_mode,
                        "ingredients": ing_info["ingredients"],
                        "mention_tags": ing_info["mention_tags"],
                        "referenceNodeIds": ing_info["ingredients"],
                        "dropped_excess_ingredients": ing_info["dropped_excess_ingredients"],
                        "requested_duration_s": t.duration_s,
                        "effective_duration_s": eff_sec,
                        "video_credits_before": before_v,
                        "video_credits_after": chosen_flow.video_credits,
                        "image_credits": chosen_flow.image_credits,
                        "dual_formats": [dict(f) for f in VIDEO_DUAL_FORMATS] if t.dual_format else [dict(VIDEO_DUAL_FORMATS[0])],
                        "output_paths": out_paths,
                        "cleanup_canvas_nodes": t.cleanup_canvas_nodes,
                        "canvas_cleanup_hook": CANVAS_CLEANUP_HOOK if t.cleanup_canvas_nodes else "",
                        "wave": wave_seq,
                        "worker_slot": tab["worker_slot"],
                        "tab_id": tab["tab_id"],
                        "open_method": TAB_OPEN_METHOD,
                        "background": True,
                        "bring_to_front": False,
                        "mouse_steal_pct": 0,
                        "cdp_port": cdp_port,
                        "start_s": start_s,
                        "end_s": end_s,
                        "estimated_duration_s": est_s,
                    }
                    scheduled.append(rec)
                    wave_providers.add("google-flow-ingredients")
                    wave_records.append({
                        "task_id": t.task_id,
                        "tab_id": tab["tab_id"],
                        "account": chosen_flow.email,
                        "flow_project_slot": flow_project_slot,
                        "provider": "google-flow-ingredients",
                        "start_s": start_s,
                        "end_s": end_s,
                    })

                    still_ok, after_reason = evaluate_flow_account(chosen_flow)
                    if not still_ok:
                        next_email = (
                            working_flow[flow_ptr + 1].email
                            if (flow_ptr + 1) < len(working_flow)
                            else pool.muse_account
                        )
                        flow_rotation_events.append({
                            "after_task": t.task_id,
                            "from_account": chosen_flow.email,
                            "to_account": next_email,
                            "reason": after_reason,
                            "action": "AUTO_ROTATE_BELOW_THRESHOLD",
                        })
                        warnings.append(
                            f"[FLOW_ROTATE] Sau '{t.task_id}', '{chosen_flow.email}' tụt dưới ngưỡng "
                            f"({after_reason}) -> tự động xoay sang '{next_email}'."
                        )
                        flow_ptr += 1
                else:
                    muse_used_count += 1
                    start_s = tab["estimated_load_s"]
                    est_s = _estimate_video_duration_s(tier=3, eff_sec=eff_sec, dual_format=t.dual_format)
                    end_s = start_s + est_s
                    tab["estimated_load_s"] = end_s
                    tab["task_count"] += 1
                    tab["task_ids"].append(t.task_id)
                    if "muse-video" not in tab["providers_used"]:
                        tab["providers_used"].append("muse-video")
                    if pool.muse_account not in tab["accounts_used"]:
                        tab["accounts_used"].append(pool.muse_account)
                    if t.cleanup_canvas_nodes:
                        tab["canvas_cleanup_ops"] += 1

                    rec = {
                        "task_id": t.task_id,
                        "kind": "video",
                        "brand": t.brand,
                        "tier": 3,
                        "provider": "muse-video",
                        "provider_id": "muse::muse-video",
                        "account": pool.muse_account,
                        "target_url": "https://muse.local/",
                        "videoMode": FORCED_FLOW_VIDEO_MODE,
                        "ingredients": ing_info["ingredients"],
                        "referenceNodeIds": ing_info["ingredients"],
                        "requested_duration_s": t.duration_s,
                        "effective_duration_s": eff_sec,
                        "dual_formats": [dict(f) for f in VIDEO_DUAL_FORMATS] if t.dual_format else [dict(VIDEO_DUAL_FORMATS[0])],
                        "output_paths": out_paths,
                        "cleanup_canvas_nodes": t.cleanup_canvas_nodes,
                        "canvas_cleanup_hook": CANVAS_CLEANUP_HOOK if t.cleanup_canvas_nodes else "",
                        "wave": wave_seq,
                        "worker_slot": tab["worker_slot"],
                        "tab_id": tab["tab_id"],
                        "open_method": TAB_OPEN_METHOD,
                        "background": True,
                        "bring_to_front": False,
                        "mouse_steal_pct": 0,
                        "cdp_port": cdp_port,
                        "start_s": start_s,
                        "end_s": end_s,
                        "estimated_duration_s": est_s,
                    }
                    scheduled.append(rec)
                    wave_providers.add("muse-video")
                    wave_records.append({
                        "task_id": t.task_id,
                        "tab_id": tab["tab_id"],
                        "account": pool.muse_account,
                        "provider": "muse-video",
                        "start_s": start_s,
                        "end_s": end_s,
                    })

            waves.append({
                "wave": wave_seq,
                "kind": "video",
                "provider": "+".join(sorted(wave_providers)),
                "concurrent_tabs": len(wave_records),
                "max_provider_tabs": max_flow_tabs,
                "tasks": wave_records,
            })

        if muse_used_count > 0:
            warnings.append(
                f"[MUSE_FALLBACK] {muse_used_count} tác vụ video chuyển sang Tầng 3 Muse ('{pool.muse_account}') "
                f"vì mọi nick Flow hợp lệ đều < {FLOW_MIN_VIDEO_CREDITS} video hoặc < {FLOW_MIN_IMAGE_CREDITS} image."
            )

    # ------------------------------------------------------------------
    # Bước 4: Tính Chỉ Số Cân Bằng Tải & Kiểm Định Tổng Hợp
    # ------------------------------------------------------------------
    loads = [w["estimated_load_s"] for w in workers]
    total_serial_s = sum(loads)
    makespan_s = max(loads) if loads else 0
    active_tabs = sum(1 for w in workers if w["task_count"] > 0)
    avg_active_load = (total_serial_s / active_tabs) if active_tabs > 0 else 0.0
    imbalance_ratio = round((makespan_s / avg_active_load), 3) if avg_active_load > 0 else 1.0
    speedup_ratio = round((total_serial_s / makespan_s), 3) if makespan_s > 0 else 1.0
    peak_concurrent = max((w["concurrent_tabs"] for w in waves), default=0)

    has_blocks = len(blocked_tasks) > 0
    all_error_codes = sorted({code for b in blocked_tasks for code in b["error_codes"]})
    status = "BLOCKED" if has_blocks else "BALANCED_OK"
    exit_code = EXIT_POLICY_BLOCKED if has_blocks else EXIT_OK

    return {
        "schema": SCHEMA_VERSION,
        "generated_at": _now_iso_vn(),
        "status": status,
        "exit_code": exit_code,
        "error_codes": all_error_codes,
        "brave_cdp": {
            "browser": "Brave",
            "port": cdp_port,
            "endpoint": f"http://127.0.0.1:{cdp_port}",
            "open_method": TAB_OPEN_METHOD,
            "cdp_method": CDP_TARGET_CREATE_METHOD,
            "configured_pool_size": valid_pool_size,
            "active_tabs": active_tabs,
            "peak_concurrent_tabs": peak_concurrent,
            "background": True,
            "bring_to_front": False,
            "focus_steal": False,
            "mouse_steal_pct": 0,
        },
        "htpm_temp_chat_audit": {
            "required_project_url": CHATGPT_HTPM_PROJECT_URL,
            "max_parallel_tabs": min(valid_pool_size, CHATGPT_HTPM_MAX_PARALLEL_TABS),
            "delete_hook": CHATGPT_DELETE_CHAT_HOOK,
            "canvas_cleanup_hook": CANVAS_CLEANUP_HOOK,
            "htpm_tasks_scheduled": htpm_tasks_scheduled,
            "htpm_cleanup_attached": htpm_cleanup_attached,
            "pending_cleanup_count": max(0, htpm_tasks_scheduled - htpm_cleanup_attached),
            "verified_clean": (
                htpm_tasks_scheduled == htpm_cleanup_attached
                and ERR_HTPM_URL not in all_error_codes
                and ERR_HTPM_DELETE not in all_error_codes
            ),
        },
        "video_chain_audit": {
            "chain": ["Gemini Web Pro u/0..u/9", "Google Flow Thành phần", "Muse Video"],
            "flow_unlocked": all_10_gemini_exhausted,
            "flow_gate_status": (
                "UNLOCKED_ALL_10_GEMINI_EXHAUSTED"
                if all_10_gemini_exhausted
                else "LOCKED_GEMINI_U0_U9_STILL_ALIVE"
            ),
            "gemini_summary": gemini_summary,
            "flow_thresholds": {
                "min_video_credits": FLOW_MIN_VIDEO_CREDITS,
                "min_image_credits": FLOW_MIN_IMAGE_CREDITS,
                "max_ingredients": MAX_FLOW_INGREDIENTS,
                "max_parallel_tabs": min(valid_pool_size, FLOW_MAX_PARALLEL_TABS),
                "forced_video_mode": FORCED_FLOW_VIDEO_MODE,
                "forced_video_mode_label": FORCED_FLOW_VIDEO_MODE_LABEL,
            },
            "flow_accounts_skipped": flow_audit_skipped,
            "flow_rotation_events": flow_rotation_events,
            "muse_fallback_used": muse_used_count > 0,
            "muse_tasks_count": muse_used_count,
        },
        "v22_guardrails": {
            "safe_zone_9x16": {
                "canvas": f"{SAFE_9X16_WIDTH}x{SAFE_9X16_HEIGHT}",
                "safe_x": [SAFE_9X16_X_MIN, SAFE_9X16_X_MAX_STRICT],
                "safe_y": [SAFE_9X16_Y_MIN, SAFE_9X16_Y_MAX],
                "upper_safe_x_max": SAFE_9X16_X_MAX_UPPER,
                "button_col_y_start": SAFE_9X16_BUTTON_COL_Y_START,
            },
            "sku_cutout_lock": "SP_*_CUTOUT.png",
            "avpm_bling_pct": 0,
            "final_filename_pattern": "<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4",
            "horizontal_subdir": "Ngang\\",
        },
        "load_metrics": {
            "total_input_tasks": len(tasks),
            "scheduled_tasks_count": len(scheduled),
            "blocked_tasks_count": len(blocked_tasks),
            "held_pending_gemini_count": len(held_pending_gemini),
            "total_serial_s": total_serial_s,
            "makespan_s": makespan_s,
            "speedup_ratio": speedup_ratio,
            "imbalance_ratio": imbalance_ratio,
            "per_tab_loads_s": loads,
        },
        "tab_pool": workers,
        "waves": waves,
        "scheduled_tasks": scheduled,
        "blocked_tasks": blocked_tasks,
        "held_pending_gemini_exhaustion": held_pending_gemini,
        "warnings": warnings,
    }


# ---------------------------------------------------------------------------
# Self-Test (>= 20 Real-World Verification Cases)
# ---------------------------------------------------------------------------


def run_self_test() -> tuple[bool, list[tuple[str, bool, str]]]:
    """Chạy 20 ca kiểm thử thực tế cho Bộ Cân Bằng Tải Tab Pool Brave CDP :9333 V22."""
    results: list[tuple[str, bool, str]] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        results.append((name, bool(cond), detail))

    fresh_pool = normalize_profile_pool()
    all_10_exh_raw = {
        "gemini_profiles": [{"id": f"u/{i}", "exhausted": True} for i in range(10)],
        "flow_accounts": [
            {"email": "capcutvid274@gmail.com", "video_credits": 200, "image_credits": 40, "cost_per_video": 10},
            {"email": "hangndna@gmail.com", "video_credits": 500, "image_credits": 80, "cost_per_video": 10},
        ],
    }

    # T01: Default pool-size 4 Brave :9333 createBackgroundPage with 0% mouse steal
    t01 = normalize_tasks([
        {"task_id": f"V{i:02d}", "kind": "video", "prompt": "Chuyên gia ngồi bàn tư vấn chăm sóc da", "duration_s": 10}
        for i in range(1, 5)
    ])
    p01 = balance_task_queue(t01, fresh_pool, pool_size=4)
    check(
        "T01: Pool mặc định 4 tab ngầm createBackgroundPage trên Brave :9333 (0% cướp chuột)",
        p01["exit_code"] == 0
        and p01["brave_cdp"]["port"] == 9333
        and p01["brave_cdp"]["open_method"] == "createBackgroundPage"
        and p01["brave_cdp"]["mouse_steal_pct"] == 0
        and len(p01["tab_pool"]) == 4
        and all(
            w["background"] is True and w["bring_to_front"] is False and w["focus_steal"] is False and w["mouse_steal_pct"] == 0
            for w in p01["tab_pool"]
        ),
        f"tabs={len(p01['tab_pool'])}, port={p01['brave_cdp']['port']}",
    )

    # T02: Pool size strict bounds [2..5]
    bounds_ok = all(validate_pool_size(n) == n for n in (2, 3, 4, 5))
    rej_1 = rej_6 = False
    try:
        validate_pool_size(1)
    except LoadBalancerInputError:
        rej_1 = True
    try:
        validate_pool_size(6)
    except LoadBalancerInputError:
        rej_6 = True
    check(
        "T02: Khóa chặt --pool-size trong dải [2..5] (chấp nhận 2..5, từ chối 1 và 6)",
        bounds_ok and rej_1 and rej_6,
    )

    # T03: ChatGPT Plus HTPM caps concurrency at 3 tabs even with pool_size=5 & attaches auto-delete chat
    t03 = normalize_tasks([
        {"task_id": f"IMG{i:02d}", "kind": "image", "prompt": "Bối cảnh phòng dược sĩ sáng sạch tự nhiên"}
        for i in range(1, 8)
    ])
    p03 = balance_task_queue(t03, fresh_pool, pool_size=5)
    check(
        "T03: Ảnh ChatGPT Plus Dự án HTPM kẹp tối đa 3 tab // (dù pool=5), gắn deleteCurrentConversation & dọn Canvas",
        p03["exit_code"] == 0
        and p03["htpm_temp_chat_audit"]["verified_clean"] is True
        and p03["htpm_temp_chat_audit"]["htpm_tasks_scheduled"] == 7
        and p03["htpm_temp_chat_audit"]["pending_cleanup_count"] == 0
        and all(w["concurrent_tabs"] <= 3 for w in p03["waves"])
        and all(
            s["target_url"] == CHATGPT_HTPM_PROJECT_URL
            and s["auto_delete_temp_chat"] is True
            and s["delete_chat_hook"] == "deleteCurrentConversation"
            and s["canvas_cleanup_hook"] == "cleanup_exported_canvas_nodes"
            for s in p03["scheduled_tasks"]
        ),
        f"waves={[w['concurrent_tabs'] for w in p03['waves']]}",
    )

    # T04: Block ChatGPT task outside HTPM project OR with auto_delete_chat=False
    t04 = normalize_tasks([
        {
            "task_id": "IMG_BAD_URL",
            "kind": "image",
            "prompt": "Ảnh nền phòng khám",
            "project_url": "https://chatgpt.com/g/g-p-other-project/project",
        },
        {
            "task_id": "IMG_NO_DEL",
            "kind": "image",
            "prompt": "Ảnh nền phòng khám",
            "auto_delete_chat": False,
        },
    ])
    p04 = balance_task_queue(t04, fresh_pool, pool_size=4)
    check(
        "T04: Chặn exit 2 khi mở ChatGPT ngoài Dự án HTPM hoặc tắt tự xóa chat tạm",
        p04["exit_code"] == 2
        and ERR_HTPM_URL in p04["error_codes"]
        and ERR_HTPM_DELETE in p04["error_codes"]
        and p04["htpm_temp_chat_audit"]["verified_clean"] is False,
        f"errors={p04['error_codes']}",
    )

    # T05: Image 4-tier fallback chain ChatGPT -> Gemini 2.1 -> Flow Nano -> Muse Image
    t05 = normalize_tasks([{"task_id": "IMG_FB", "kind": "image", "prompt": "Cảnh ánh nắng cửa sổ nhẹ"}])
    p05_t2 = balance_task_queue(
        t05,
        normalize_profile_pool({"image_providers": {"chatgpt": False}}),
        pool_size=4,
    )
    p05_t3 = balance_task_queue(
        t05,
        normalize_profile_pool({"image_providers": {"chatgpt": False, "gemini_image": False}}),
        pool_size=4,
    )
    p05_t4 = balance_task_queue(
        t05,
        normalize_profile_pool({"image_providers": {"chatgpt": False, "gemini_image": False, "flow_image": False}}),
        pool_size=4,
    )
    check(
        "T05: Chuỗi dự phòng ảnh 4 tầng ChatGPT HTPM -> Gemini Image 2.1 -> Flow Nano Pro -> Muse Image",
        p05_t2["scheduled_tasks"][0]["provider_id"] == "flow::flow-nano-banana-2-1"
        and p05_t3["scheduled_tasks"][0]["provider_id"] == "flow::flow-nano-banana-pro"
        and p05_t4["scheduled_tasks"][0]["provider_id"] == "muse::muse-image",
    )

    # T06: Block premature Flow call when ONLY u/7 still has quota
    pool_u7_alive = normalize_profile_pool({
        "gemini_profiles": [
            {"id": f"u/{i}", "exhausted": (i != 7), "remaining_videos": (2 if i == 7 else 0)}
            for i in range(10)
        ]
    })
    t06 = normalize_tasks([
        {"task_id": "VID_JUMP", "kind": "video", "prompt": "Cảnh dược sĩ trò chuyện", "target_driver": "flow-driver.js"}
    ])
    p06 = balance_task_queue(t06, pool_u7_alive, pool_size=4)
    check(
        "T06: Chặn exit 2 NO_PREMATURE_FLOW_CALL khi u/7 còn lượt mà gọi tắt flow-driver.js",
        p06["exit_code"] == 2
        and ERR_PREMATURE_FLOW in p06["error_codes"]
        and p06["video_chain_audit"]["flow_unlocked"] is False
        and p06["video_chain_audit"]["gemini_summary"]["alive_profiles"] == ["u/7"],
    )

    # T07: Missing u/8, u/9 in --gemini-profiles-json defaults to alive and blocks Flow
    pool_missing_89 = normalize_profile_pool({
        "gemini_profiles": [{"id": f"u/{i}", "exhausted": True} for i in range(8)]
    })
    t07 = normalize_tasks([
        {"task_id": "VID_SKIP89", "kind": "video", "prompt": "Cảnh giới thiệu studio", "force_flow": True}
    ])
    p07 = balance_task_queue(t07, pool_missing_89, pool_size=4)
    check(
        "T07: Thiếu u/8, u/9 trong hồ sơ -> mặc định chưa cạn 10/10 & chặn Flow (exit 2)",
        p07["exit_code"] == 2
        and ERR_PREMATURE_FLOW in p07["error_codes"]
        and p07["video_chain_audit"]["gemini_summary"]["alive_profiles"] == ["u/8", "u/9"],
    )

    # T08: Gemini Web Pro parallel waves keep distinct u/k per wave, map 5s->10s, keep 15s
    t08 = normalize_tasks([
        {"task_id": f"G{i:02d}", "kind": "video", "prompt": "Bác sĩ tư vấn nhẹ nhàng", "duration_s": (5 if i == 1 else 15)}
        for i in range(1, 9)
    ])
    p08 = balance_task_queue(t08, fresh_pool, pool_size=4)
    wave_distinct_ok = all(len(w["distinct_profiles"]) == len(set(w["distinct_profiles"])) for w in p08["waves"])
    check(
        "T08: 4 tab ngầm Gemini Web Pro không trùng nick u/k trong cùng wave; quy đổi 5s->10s & giữ 15s",
        p08["exit_code"] == 0
        and wave_distinct_ok
        and len(p08["waves"]) == 2
        and p08["scheduled_tasks"][0]["effective_duration_s"] == 10
        and p08["scheduled_tasks"][1]["effective_duration_s"] == 15,
    )

    # T09: Finite Gemini remaining quota holds overflow tasks instead of leaking to Flow
    t09 = normalize_tasks([
        {"task_id": f"H{i:02d}", "kind": "video", "prompt": "Cảnh chuyên gia tư vấn sức khỏe"}
        for i in range(1, 6)
    ])
    p09 = balance_task_queue(t09, pool_u7_alive, pool_size=4)
    check(
        "T09: u/7 còn 2 lượt với 5 video -> phân 2 lên u/7, giữ 3 ở held_pending_gemini_exhaustion (0 lọt Flow)",
        p09["exit_code"] == 0
        and len(p09["scheduled_tasks"]) == 2
        and all(s["account"] == "u/7" and s["tier"] == 1 for s in p09["scheduled_tasks"])
        and p09["held_pending_gemini_exhaustion"] == ["H03", "H04", "H05"],
    )

    # T10: Unlock Google Flow after 10/10 Gemini exhausted: Thành phần, <=3 Ingredients keeping SKU, <=4 Flow tabs, exact 5s
    t10 = normalize_tasks([
        {
            "task_id": f"F{i:02d}",
            "kind": "video",
            "prompt": "Cận cảnh tay cầm hộp sản phẩm trên bàn gỗ",
            "duration_s": 5,
            "videoMode": "frames",
            "reference_ids": ["@[node:CH-1]", "ch-1", "BG-1", "LIGHT-2", "EXTRA-3", "SP_LTPLUS_CUTOUT.png"],
        }
        for i in range(1, 6)
    ])
    p10 = balance_task_queue(t10, normalize_profile_pool(all_10_exh_raw), pool_size=5)
    f01 = p10["scheduled_tasks"][0]
    check(
        "T10: Đủ 10/10 Gemini cạn -> mở Flow Thành phần (<=3 @mention giữ SP_*_CUTOUT, <=4 tab Flow dù pool=5, giữ 5s)",
        p10["exit_code"] == 0
        and p10["video_chain_audit"]["flow_unlocked"] is True
        and all(w["concurrent_tabs"] <= 4 for w in p10["waves"])
        and f01["tier"] == 2
        and f01["videoMode"] == "reference"
        and f01["videoModeLabel"] == "Thành phần"
        and f01["forced_reference_mode"] is True
        and len(f01["ingredients"]) == 3
        and "SP_LTPLUS_CUTOUT.png" in f01["ingredients"]
        and f01["effective_duration_s"] == 5,
        f"ing={f01['ingredients']}, waves={[w['concurrent_tabs'] for w in p10['waves']]}",
    )

    # T11: Mid-queue Flow auto-rotation when video_credits < 20 or image_credits < 5
    pool_rot = normalize_profile_pool({
        "gemini_profiles": [{"id": f"u/{i}", "exhausted": True} for i in range(10)],
        "flow_accounts": [
            {"email": "low_img@gmail.com", "video_credits": 120, "image_credits": 4, "cost_per_video": 10},
            {"email": "capcutvid274@gmail.com", "video_credits": 25, "image_credits": 12, "cost_per_video": 10},
            {"email": "hangndna@gmail.com", "video_credits": 200, "image_credits": 50, "cost_per_video": 10},
        ],
    })
    t11 = normalize_tasks([
        {"task_id": "R01", "kind": "video", "prompt": "Cảnh toàn không gian phòng khám"},
        {"task_id": "R02", "kind": "video", "prompt": "Cảnh trung bác sĩ mỉm cười"},
    ])
    p11 = balance_task_queue(t11, pool_rot, pool_size=4)
    check(
        "T11: Tự bỏ nick image<5 và xoay nick Flow giữa hàng đợi khi video_credits tụt 25->15 (<20)",
        p11["exit_code"] == 0
        and p11["scheduled_tasks"][0]["account"] == "capcutvid274@gmail.com"
        and p11["scheduled_tasks"][0]["video_credits_after"] == 15
        and p11["scheduled_tasks"][1]["account"] == "hangndna@gmail.com"
        and any(e["action"] == "AUTO_ROTATE_BELOW_THRESHOLD" for e in p11["video_chain_audit"]["flow_rotation_events"]),
    )

    # T12: Tier 3 Muse fallback when 10/10 Gemini exhausted AND all Flow accounts below threshold
    pool_muse = normalize_profile_pool({
        "gemini_profiles": [{"id": f"u/{i}", "exhausted": True} for i in range(10)],
        "flow_accounts": [
            {"email": "capcutvid274@gmail.com", "video_credits": 19, "image_credits": 20},
            {"email": "hangndna@gmail.com", "video_credits": 100, "image_credits": 4},
        ],
        "muse_account": "muse-backup-01",
    })
    t12 = normalize_tasks([
        {"task_id": "M01", "kind": "video", "prompt": "Cận lọ tinh chất trên mặt bàn kính", "reference_ids": ["CH-1", "SP_SERUM_CUTOUT.png"]}
    ])
    p12 = balance_task_queue(t12, pool_muse, pool_size=4)
    check(
        "T12: Cạn 10/10 Gemini & mọi nick Flow dưới ngưỡng -> tự chuyển Tầng 3 Muse giữ referenceNodeIds",
        p12["exit_code"] == 0
        and p12["video_chain_audit"]["muse_fallback_used"] is True
        and p12["scheduled_tasks"][0]["provider_id"] == "muse::muse-video"
        and p12["scheduled_tasks"][0]["account"] == "muse-backup-01"
        and p12["scheduled_tasks"][0]["referenceNodeIds"] == ["CH-1", "SP_SERUM_CUTOUT.png"],
    )

    # T13: Mixed image + video queue balances smoothly across 4 tabs (speedup > 1.5, imbalance <= 1.5)
    t13 = normalize_tasks([
        {"task_id": f"MIX_I{i}", "kind": "image", "prompt": "Ảnh bối cảnh phòng tư vấn tối giản"} for i in range(1, 5)
    ] + [
        {"task_id": f"MIX_V{i}", "kind": "video", "prompt": "Cảnh dược sĩ trò chuyện thân thiện", "duration_s": 10} for i in range(1, 5)
    ])
    p13 = balance_task_queue(t13, fresh_pool, pool_size=4)
    m13 = p13["load_metrics"]
    check(
        "T13: Hàng đợi hỗn hợp 4 ảnh + 4 video cân bằng tải 4 tab (speedup > 1.5, imbalance <= 1.5)",
        p13["exit_code"] == 0
        and m13["scheduled_tasks_count"] == 8
        and m13["speedup_ratio"] > 1.5
        and m13["imbalance_ratio"] <= 1.5
        and all(s["end_s"] > s["start_s"] for s in p13["scheduled_tasks"]),
        f"speedup={m13['speedup_ratio']}, imbalance={m13['imbalance_ratio']}, loads={m13['per_tab_loads_s']}",
    )

    # T14: 9:16 Safe Zone (X=54..884, Y=250..1545) accepts clean boxes & blocks all 5 forbidden zones
    sz_clean = validate_safe_zone_9x16([{"id": "sub_ok", "x1": 60, "y1": 260, "x2": 860, "y2": 1520}])
    t14_bad = normalize_tasks([{
        "task_id": "SZ_FAIL",
        "kind": "video",
        "prompt": "Chuyên gia chia sẻ kiến thức",
        "aspect": "9:16",
        "overlay_boxes": [
            {"id": "top_bad", "x1": 100, "y1": 200, "x2": 700, "y2": 320},
            {"id": "bot_bad", "x1": 100, "y1": 1450, "x2": 700, "y2": 1600},
            {"id": "left_bad", "x1": 30, "y1": 400, "x2": 500, "y2": 600},
            {"id": "right_btn_bad", "x1": 200, "y1": 900, "x2": 950, "y2": 1200},
            {"id": "right_up_bad", "x1": 500, "y1": 300, "x2": 1050, "y2": 500},
        ],
    }])
    p14 = balance_task_queue(t14_bad, fresh_pool, pool_size=4)
    check(
        "T14: Kiểm soát 5 Vùng Đen Cấm 9:16 (X=54..884, Y=250..1545) — duyệt hộp sạch & chặn đủ 5 vùng cấm",
        len(sz_clean) == 0
        and p14["exit_code"] == 2
        and ERR_SAFE_ZONE in p14["error_codes"]
        and len(p14["blocked_tasks"][0]["reasons"]) == 5,
        f"blocked_reasons={len(p14['blocked_tasks'][0]['reasons'])}",
    )

    # T15: Hard-lock SP_*_CUTOUT.png for packaging/product prompts
    t15 = normalize_tasks([
        {"task_id": "SKU_BAD", "kind": "video", "prompt": "Zoom cận hộp sản phẩm collagen đặt trên bàn", "reference_ids": ["bg.png"]},
        {"task_id": "SKU_OK", "kind": "video", "prompt": "Zoom cận hộp sản phẩm collagen đặt trên bàn", "reference_ids": ["SP_COLLAGEN_CUTOUT.png"]},
    ])
    p15 = balance_task_queue(t15, fresh_pool, pool_size=4)
    check(
        "T15: Khóa ảnh sản phẩm thật SP_*_CUTOUT.png — chặn cảnh thiếu cutout & duyệt cảnh đủ SP_COLLAGEN_CUTOUT.png",
        p15["exit_code"] == 2
        and ERR_SKU_MISSING in p15["error_codes"]
        and [b["task_id"] for b in p15["blocked_tasks"]] == ["SKU_BAD"]
        and [s["task_id"] for s in p15["scheduled_tasks"]] == ["SKU_OK"],
    )

    # T16: 0% Bling enforcement for AVPM (An Vượng Pharma), allowed for HTPM
    t16 = normalize_tasks([
        {
            "task_id": "AVPM_BLING",
            "kind": "video",
            "brand": "AVPM",
            "prompt": "Cảnh Chị Hậu giới thiệu với hiệu ứng 3D Gold Glitter Bling lấp lánh vàng kim",
        },
        {
            "task_id": "AVPM_CLEAN",
            "kind": "video",
            "brand": "An Vượng Pharma",
            "prompt": "Chị Hậu ngồi bàn tư vấn ánh sáng phòng tự nhiên sạch sẽ",
        },
        {
            "task_id": "HTPM_BLING_OK",
            "kind": "video",
            "brand": "HTPM",
            "prompt": "Chữ 3D Gold Glitter Bling sang trọng cuối TVC",
        },
    ])
    p16 = balance_task_queue(t16, fresh_pool, pool_size=4)
    check(
        "T16: Luật 0% Bling cho AVPM/An Vượng Pharma — chặn AVPM có Bling, duyệt AVPM sạch & HTPM có Bling",
        p16["exit_code"] == 2
        and ERR_AVPM_BLING in p16["error_codes"]
        and [b["task_id"] for b in p16["blocked_tasks"]] == ["AVPM_BLING"]
        and {s["task_id"] for s in p16["scheduled_tasks"]} == {"AVPM_CLEAN", "HTPM_BLING_OK"},
    )

    # T17: Standard output naming <YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4 & Ngang\ separation
    ok_name, _ = validate_final_filename("261128 HTPM 5 sản phẩm tuổi 25 final.mp4")
    bad_caps, _ = validate_final_filename("HTPM_5_SAN_PHAM_FINAL.mp4")
    t17 = normalize_tasks([
        {
            "task_id": "NAME_OK",
            "kind": "video",
            "brand": "HTPM",
            "date_yymmdd": "261128",
            "title_vi": "5 sản phẩm tuổi 25",
            "output_filename": "261128 HTPM 5 sản phẩm tuổi 25 final.mp4",
            "output_dir": r"D:\XUẤT CAPCUT\hằng thu pharma",
            "horizontal_output_path": r"D:\XUẤT CAPCUT\hằng thu pharma\Ngang\261128 HTPM 5 sản phẩm tuổi 25 final.mp4",
            "prompt": "Chuyên gia tư vấn nhẹ nhàng",
        },
        {
            "task_id": "NAME_BAD",
            "kind": "video",
            "brand": "HTPM",
            "output_filename": "HTPM_5_SAN_PHAM_FINAL.mp4",
            "horizontal_output_path": r"D:\XUẤT CAPCUT\hằng thu pharma\261128 HTPM sai thu muc final.mp4",
            "prompt": "Chuyên gia tư vấn nhẹ nhàng",
        },
    ])
    p17 = balance_task_queue(t17, fresh_pool, pool_size=4)
    out17 = p17["scheduled_tasks"][0]["output_paths"]
    check(
        "T17: Chuẩn tên '<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4' & tách bản 16:9 vào thư mục 'Ngang\\'",
        ok_name is True
        and bad_caps is False
        and ERR_FILENAME in p17["error_codes"]
        and ERR_NGANG_DIR in p17["error_codes"]
        and out17["horizontal_16x9_path"].endswith(r"\Ngang\261128 HTPM 5 sản phẩm tuổi 25 final.mp4"),
        f"h_path={out17['horizontal_16x9_path']}",
    )

    # T18: Real CLI main() end-to-end with --tasks-json, --pool-size 4, --gemini-profiles-json, --out-plan-json
    cli_ok = False
    with TemporaryDirectory() as tmpd:
        tmp = Path(tmpd)
        tasks_ok_f = tmp / "tasks_ok.json"
        prof_f = tmp / "gemini_profiles.json"
        out_ok_f = tmp / "plan_ok.json"
        tasks_ok_f.write_text(
            json.dumps({
                "brand": "HTPM",
                "date_yymmdd": "261128",
                "tasks": [
                    {"task_id": "I1", "kind": "image", "prompt": "Bối cảnh phòng dược sĩ hiện đại"},
                    {"task_id": "V1", "kind": "video", "prompt": "Dược sĩ cầm lọ sản phẩm giới thiệu", "reference_ids": ["SP_BOJOMI_CUTOUT.png"], "title_vi": "giới thiệu bộ sản phẩm"},
                ],
            }, ensure_ascii=False),
            encoding="utf-8",
        )
        prof_f.write_text(json.dumps(all_10_exh_raw, ensure_ascii=False), encoding="utf-8")
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            rc_ok = main([
                "--tasks-json", str(tasks_ok_f),
                "--pool-size", "4",
                "--gemini-profiles-json", str(prof_f),
                "--out-plan-json", str(out_ok_f),
            ])
        plan_ok = json.loads(out_ok_f.read_text(encoding="utf-8"))

        # Blocked CLI run (premature Flow while u/7 alive)
        tasks_blk_f = tmp / "tasks_blk.json"
        prof_u7_f = tmp / "profiles_u7.json"
        out_blk_f = tmp / "plan_blk.json"
        tasks_blk_f.write_text(
            json.dumps([{"task_id": "V_BLK", "kind": "video", "prompt": "Cảnh tư vấn", "target_driver": "flow-driver.js"}], ensure_ascii=False),
            encoding="utf-8",
        )
        prof_u7_f.write_text(
            json.dumps({"gemini_profiles": [{"id": f"u/{i}", "exhausted": (i != 7)} for i in range(10)]}, ensure_ascii=False),
            encoding="utf-8",
        )
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            rc_blk = main([
                "--tasks-json", str(tasks_blk_f),
                "--pool-size", "4",
                "--gemini-profiles-json", str(prof_u7_f),
                "--out-plan-json", str(out_blk_f),
            ])
        plan_blk = json.loads(out_blk_f.read_text(encoding="utf-8"))
        cli_ok = (
            rc_ok == 0
            and plan_ok["status"] == "BALANCED_OK"
            and plan_ok["htpm_temp_chat_audit"]["verified_clean"] is True
            and plan_ok["video_chain_audit"]["flow_unlocked"] is True
            and rc_blk == 2
            and ERR_PREMATURE_FLOW in plan_blk["error_codes"]
        )
    check("T18: CLI main() end-to-end với --tasks-json, --pool-size 4, --gemini-profiles-json, --out-plan-json", cli_ok)

    # T19: Unicode NFC normalization preserves Vietnamese diacritics
    nfd_brand = "Ha\u0306\u0300ng Thu Pharma"
    nfd_title = "gio\u031b\u0301i thie\u0323\u0302u sa\u0309n pha\u0302\u0309m"
    t19 = normalize_tasks([{
        "task_id": "VN01",
        "kind": "video",
        "brand": nfd_brand,
        "title_vi": nfd_title,
        "prompt": "Chuye\u0302n gia tu\u031b va\u0302\u0301n",
    }])
    check(
        "T19: Chuẩn hóa Unicode NFC bảo toàn 100% dấu tiếng Việt",
        t19[0].brand == normalize("NFC", nfd_brand)
        and t19[0].title_vi == normalize("NFC", nfd_title)
        and t19[0].prompt == normalize("NFC", "Chuye\u0302n gia tu\u031b va\u0302\u0301n"),
    )

    # T20: Invalid CLI arguments (missing file, bad pool-size, empty queue) return exit 1
    with TemporaryDirectory() as tmpd:
        tmp = Path(tmpd)
        missing_f = str(tmp / "no_such_tasks.json")
        empty_f = tmp / "empty_tasks.json"
        empty_f.write_text("[]", encoding="utf-8")
        valid_f = tmp / "one_task.json"
        valid_f.write_text(json.dumps([{"task_id": "X1", "kind": "image", "prompt": "Ảnh nền"}]), encoding="utf-8")
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            rc_missing = main(["--tasks-json", missing_f, "--pool-size", "4"])
            rc_empty = main(["--tasks-json", str(empty_f), "--pool-size", "4"])
            rc_bad_pool = main(["--tasks-json", str(valid_f), "--pool-size", "6"])
    check(
        "T20: Lỗi đầu vào CLI (thiếu file, mảng rỗng, --pool-size 6) trả mã thoát 1 sạch",
        rc_missing == EXIT_INPUT_ERROR and rc_empty == EXIT_INPUT_ERROR and rc_bad_pool == EXIT_INPUT_ERROR,
    )

    all_passed = all(ok for _, ok, _ in results)
    return all_passed, results


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "V22 Brave CDP :9333 Background Tab Pool Load Balancer — Cân bằng tải hàng đợi tạo ảnh/video "
            "trên 2–5 tab ngầm createBackgroundPage (0% cướp chuột), kiểm tra tự xóa chat tạm Dự án HTPM "
            "và khóa chuỗi Gemini Pro u/0..u/9 -> Google Flow -> Muse."
        ),
    )
    parser.add_argument(
        "--tasks-json",
        type=str,
        default=None,
        help="Đường dẫn file JSON danh sách tác vụ ảnh/video cần cân bằng tải.",
    )
    parser.add_argument(
        "--pool-size",
        type=int,
        default=DEFAULT_POOL_SIZE,
        help="Số lượng tab ngầm createBackgroundPage trên Brave :9333 [2..5] (mặc định: 4).",
    )
    parser.add_argument(
        "--gemini-profiles-json",
        type=str,
        default=None,
        help="Đường dẫn file JSON trạng thái 10 hồ sơ Gemini Pro u/0..u/9, tài khoản Flow và trạng thái kênh ảnh.",
    )
    parser.add_argument(
        "--out-plan-json",
        type=str,
        default=None,
        help="Đường dẫn file JSON xuất kế hoạch cân bằng tải & biên bản kiểm định V22.",
    )
    parser.add_argument(
        "--cdp-port",
        type=int,
        default=BRAVE_CDP_PORT,
        help=f"Cổng CDP của trình duyệt Brave (mặc định: {BRAVE_CDP_PORT}).",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Chạy bộ >= 20 ca kiểm thử thực tế V22, in SELF_TEST_OK và thoát 0.",
    )
    return parser


def _load_json_file(path_str: str, label: str) -> Any:
    p = Path(path_str)
    if not p.is_file():
        raise LoadBalancerInputError(f"Không tìm thấy file {label}: {p}")
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        raise LoadBalancerInputError(f"Lỗi giải mã JSON ở {label} ({p}): {exc}") from exc


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.self_test:
        ok, checks = run_self_test()
        for name, passed, detail in checks:
            mark = "PASS" if passed else "FAIL"
            suffix = f" | {detail}" if detail else ""
            print(f"[{mark}] {name}{suffix}")
        if ok:
            print(f"Summary: {len(checks)}/{len(checks)} checks passed.")
            print("SELF_TEST_OK")
            return EXIT_OK
        failed_cnt = sum(1 for _, p, _ in checks if not p)
        print(f"SELF_TEST_FAILED ({failed_cnt}/{len(checks)} failed)", file=sys.stderr)
        return EXIT_INPUT_ERROR

    if not args.tasks_json:
        print("ERROR: --tasks-json là bắt buộc (trừ khi chạy --self-test).", file=sys.stderr)
        return EXIT_INPUT_ERROR

    try:
        validate_pool_size(args.pool_size)
        raw_tasks = _load_json_file(args.tasks_json, "--tasks-json")
        tasks = normalize_tasks(raw_tasks)
        raw_profiles = (
            _load_json_file(args.gemini_profiles_json, "--gemini-profiles-json")
            if args.gemini_profiles_json
            else None
        )
        pool = normalize_profile_pool(raw_profiles)
        plan = balance_task_queue(
            tasks=tasks,
            pool=pool,
            pool_size=args.pool_size,
            cdp_port=args.cdp_port,
        )
    except LoadBalancerInputError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return EXIT_INPUT_ERROR

    if args.out_plan_json:
        out_path = Path(args.out_plan_json)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps(plan, ensure_ascii=False, indent=2))

    for w in plan.get("warnings", []):
        print(f"WARN: {w}", file=sys.stderr)
    for b in plan.get("blocked_tasks", []):
        print(f"BLOCKED [{b['task_id']}]: {'; '.join(b['reasons'])}", file=sys.stderr)

    return int(plan.get("exit_code", EXIT_OK))


if __name__ == "__main__":
    sys.exit(main())
