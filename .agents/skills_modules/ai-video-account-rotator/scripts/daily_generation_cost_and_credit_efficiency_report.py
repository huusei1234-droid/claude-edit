#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""daily_generation_cost_and_credit_efficiency_report.py — Báo Cáo Hiệu Suất Tiết Kiệm Điểm & Chi Phí Tạo AI Hằng Ngày (Chuẩn V26 Sovereign).

Thống kê chi tiết theo từng ngày hiệu suất tiết kiệm điểm tín dụng (credits) và chi phí (USD / VNĐ)
của hệ thống Full Studio nhờ 2 cơ chế cốt lõi:
  1. **Bào sạch 100% 10 nick `Gemini Web Pro u/0..u/9` (0 điểm Flow)** trước khi mở khóa Tầng 2
     `Google Flow Thành phần` (`flow::flow-omni-1.2-flash`), Tầng 3 `Sora` và Tầng 4 `Muse`.
  2. **Cắt khít giây thực tế `calc_optimal_flow_seconds`** trên `Google Flow` (3s/4s/5s... vừa khít
     nhu cầu timeline thay vì sinh mặc định 10s lãng phí), cộng thêm tầng ảnh miễn phí điểm Flow
     `ChatGPT Plus Dự án HTPM` (tự xóa chat tạm).

Đồng thời kiểm định toàn bộ hàng rào tuân thủ V26 Sovereign trên nhật ký chạy (`--run-logs-json`):
  - Chặn phát hiện rò rỉ điểm do gọi tắt Google Flow / Sora / Muse khi `u/0..u/9` chưa cạn `10/10`
    (`NO_PREMATURE_FLOW_CALL`).
  - Khóa chế độ `Thành phần` (`videoMode: "reference"`), tối đa `3` `@[node:...]` Ingredients,
    ngưỡng xoay nick Flow (`video_credits < 20` hoặc `image_credits < 5`).
  - Khóa Dự án `HTPM` & tự xóa chat tạm (`deleteCurrentConversation`) + dọn bảng Infinite Canvas.
  - Kiểm định 5 Vùng Đen Cấm `9:16` (`1080×1920`, vùng an toàn `X=54..884, Y=250..1545`).
  - Khóa ảnh tách nền thật `SP_*_CUTOUT.png` cho mọi cảnh chứa bao bì/hộp/lọ/chai.
  - Luật `0% Bling` cho `AVPM` (`An Vượng Pharma`).
  - Chuẩn tên `<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4` & tách riêng bản ngang `16:9`
    trong thư mục con `Ngang\\`.
  - Kiểm định tab ngầm `createBackgroundPage` (`2–5` tab, `0%` cướp chuột, Brave `:9333`).

Chỉ dùng thư viện chuẩn Python 3.11+ (UTF-8).
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from contextlib import redirect_stderr, redirect_stdout
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import io
import json
import math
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
# Constants — Full Studio V26 Sovereign Standards
# ---------------------------------------------------------------------------

SCHEMA_VERSION = "ai-video-account-rotator/v26-daily-cost-credit-efficiency-report@1"

EXIT_OK = 0
EXIT_INPUT_ERROR = 1
EXIT_COMPLIANCE_VIOLATION = 2

VN_TZ = timezone(timedelta(hours=7))

# Account & Tier Policies
GEMINI_PROFILE_IDS: tuple[str, ...] = tuple(f"u/{idx}" for idx in range(10))
GEMINI_SUPPORTED_DURATIONS: tuple[int, ...] = (10, 15)

FLOW_MIN_DURATION_S = 1
FLOW_MAX_DURATION_S = 15
DEFAULT_NAIVE_VIDEO_SECONDS = 10
DEFAULT_FLOW_CREDITS_PER_SECOND = 2.0   # 5s = 10 credits, 10s = 20 credits, 15s = 30 credits
DEFAULT_SORA_CREDITS_PER_SECOND = 3.0
DEFAULT_MUSE_VIDEO_CREDITS = 0.0

DEFAULT_FLOW_IMAGE_CREDITS = 2.0        # Baseline Flow Nano Banana Pro
DEFAULT_GEMINI_IMAGE_CREDITS = 1.0      # Tier 2 Gemini Image 2.1
DEFAULT_CHATGPT_IMAGE_CREDITS = 0.0     # Tier 1 ChatGPT Plus HTPM (included in Plus)
DEFAULT_MUSE_IMAGE_CREDITS = 0.0

DEFAULT_USD_PER_CREDIT = 0.01           # $0.01 / credit ($10 per 1,000 Flow credits)
DEFAULT_VND_PER_USD = 25500.0

FLOW_SWITCH_THRESHOLD_VIDEO = 20
FLOW_SWITCH_THRESHOLD_IMAGE = 5
MAX_FLOW_INGREDIENTS = 3
FORCED_FLOW_VIDEO_MODE = "reference"

CHATGPT_HTPM_PROJECT_ID = "g-p-6b093335deb88191accc76e34088233f"
CHATGPT_HTPM_PROJECT_URL = f"https://chatgpt.com/g/{CHATGPT_HTPM_PROJECT_ID}/project"

BRAVE_CDP_PORT = 9333
TAB_OPEN_METHOD = "createBackgroundPage"
MIN_PARALLEL_TABS = 2
MAX_PARALLEL_TABS = 5

# 5 Forbidden Black Zones 9:16 (1080x1920)
SAFE_9X16_WIDTH = 1080
SAFE_9X16_HEIGHT = 1920
SAFE_9X16_X_MIN = 54
SAFE_9X16_X_MAX_STRICT = 884
SAFE_9X16_X_MAX_UPPER = 1024
SAFE_9X16_Y_MIN = 250
SAFE_9X16_Y_MAX = 1545
SAFE_9X16_BUTTON_COL_Y_START = 860

# Compliance Error Codes
ERR_PREMATURE_FLOW = "NO_PREMATURE_FLOW_CALL"
ERR_FLOW_MODE = "FLOW_NON_REFERENCE_MODE"
ERR_FLOW_REFS = "FLOW_INGREDIENTS_OVERFLOW"
ERR_FLOW_THRESHOLD = "FLOW_ROTATION_THRESHOLD_BREACH"
ERR_HTPM_URL = "HTPM_PROJECT_URL_VIOLATION"
ERR_HTPM_DELETE = "HTPM_TEMP_CHAT_NOT_DELETED"
ERR_CANVAS_CLEANUP = "CANVAS_CLEANUP_MISSING"
ERR_SKU_MISSING = "SKU_CUTOUT_MISSING"
ERR_AVPM_BLING = "AVPM_BLING_FORBIDDEN"
ERR_SAFE_ZONE = "SAFE_ZONE_9X16_VIOLATION"
ERR_FILENAME = "FILENAME_STANDARD_VIOLATION"
ERR_NGANG_DIR = "NGANG_SUBDIR_REQUIRED"
ERR_DUAL_FORMAT = "DUAL_FORMAT_INCOMPLETE"
ERR_TAB_POLICY = "TAB_POOL_POLICY_VIOLATION"

# Rework-risk codes (renders that likely must be redone if violated)
REWORK_RISK_CODES: frozenset[str] = frozenset({
    ERR_FLOW_MODE,
    ERR_SKU_MISSING,
    ERR_AVPM_BLING,
    ERR_SAFE_ZONE,
})

# Regex Matchers
GEMINI_ID_RE = re.compile(
    r"^(?:gemini[-_/]*)?(?:https?://gemini\.google\.com/)?(?:u/)?([0-9])(?:/.*)?$",
    re.IGNORECASE,
)
PACKAGING_KEYWORDS_RE = re.compile(
    r"(?:bao\s*bì|hộp\s*sản\s*phẩm|vỏ\s*hộp|nhãn\s*sản\s*phẩm|\bhộp\b|\blọ\b|\bchai\b|"
    r"\btuýp\b|\bpackage\b|\bpackaging\b|\bproduct\s*box\b|\bbottle\b|\bjar\b|\btube\b)",
    re.IGNORECASE,
)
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
DATE_YYYYMMDD_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})")
DATE_YYMMDD_RE = re.compile(r"^(\d{2})(\d{2})(\d{2})$")


class ReportInputError(ValueError):
    """Lỗi tham số CLI hoặc cấu trúc dữ liệu đầu vào không hợp lệ."""


# ---------------------------------------------------------------------------
# Data Models
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class PricingModel:
    """Mô hình quy đổi điểm tín dụng & chi phí USD / VNĐ."""

    flow_credits_per_second: float = DEFAULT_FLOW_CREDITS_PER_SECOND
    default_naive_video_seconds: int = DEFAULT_NAIVE_VIDEO_SECONDS
    sora_credits_per_second: float = DEFAULT_SORA_CREDITS_PER_SECOND
    muse_video_credits: float = DEFAULT_MUSE_VIDEO_CREDITS
    flow_image_credits: float = DEFAULT_FLOW_IMAGE_CREDITS
    gemini_image_credits: float = DEFAULT_GEMINI_IMAGE_CREDITS
    chatgpt_image_credits: float = DEFAULT_CHATGPT_IMAGE_CREDITS
    muse_image_credits: float = DEFAULT_MUSE_IMAGE_CREDITS
    usd_per_credit: float = DEFAULT_USD_PER_CREDIT
    vnd_per_usd: float = DEFAULT_VND_PER_USD

    def to_dict(self) -> dict[str, Any]:
        return {
            "flow_credits_per_second": self.flow_credits_per_second,
            "default_naive_video_seconds": self.default_naive_video_seconds,
            "sora_credits_per_second": self.sora_credits_per_second,
            "muse_video_credits": self.muse_video_credits,
            "flow_image_credits": self.flow_image_credits,
            "gemini_image_credits": self.gemini_image_credits,
            "chatgpt_image_credits": self.chatgpt_image_credits,
            "muse_image_credits": self.muse_image_credits,
            "usd_per_credit": self.usd_per_credit,
            "vnd_per_usd": self.vnd_per_usd,
        }


@dataclass
class RunLogRecord:
    """Một bản ghi thực thi tạo ảnh/video AI trong nhật ký hằng ngày."""

    run_id: str
    date: str                         # YYYY-MM-DD
    kind: str                         # "video" | "image"
    provider: str                     # canonical provider key
    tier: int                         # 1..4
    account: str
    status: str = "success"           # "success" | "failed"
    brand: str = "HTPM"
    scene_id: str = ""
    aspect: str = "9:16"
    dual_format_expected: bool = False
    timeline_needed_s: float = 10.0
    actual_seconds: float = 10.0
    naive_seconds_override: float | None = None
    explicit_credits_used: float | None = None
    gemini_exhausted_count: int | None = None
    gemini_alive_profiles: list[str] = field(default_factory=list)
    gemini_profile_exhausted_after: bool = False
    video_mode: str = FORCED_FLOW_VIDEO_MODE
    reference_ids: list[str] = field(default_factory=list)
    requires_sku: bool = False
    prompt: str = ""
    style_tags: list[str] = field(default_factory=list)
    overlay_boxes: list[dict[str, Any]] = field(default_factory=list)
    flow_video_credits_before: int | None = None
    flow_image_credits_before: int | None = None
    flow_video_credits_after: int | None = None
    flow_image_credits_after: int | None = None
    project_url: str = ""
    temp_chat_deleted: bool | None = None
    canvas_cleaned: bool | None = None
    output_filename: str = ""
    output_path: str = ""
    horizontal_output_path: str = ""
    tab_method: str = ""
    parallel_tabs: int | None = None
    mouse_steal_pct: float | None = None


# ---------------------------------------------------------------------------
# Normalization & Core Formulas
# ---------------------------------------------------------------------------


def _nfc(val: Any) -> str:
    return normalize("NFC", val.strip()) if isinstance(val, str) else ""


def _to_float_or_none(val: Any) -> float | None:
    if isinstance(val, bool) or val is None:
        return None
    if isinstance(val, (int, float)):
        f = float(val)
        return None if (math.isnan(f) or math.isinf(f)) else f
    if isinstance(val, str):
        s = val.strip()
        if not s:
            return None
        try:
            f = float(s)
            return None if (math.isnan(f) or math.isinf(f)) else f
        except ValueError:
            return None
    return None


def _to_int_or_none(val: Any) -> int | None:
    f = _to_float_or_none(val)
    if f is None:
        return None
    return int(round(f)) if abs(f - round(f)) < 1e-9 else int(f)


def _now_iso_vn() -> str:
    return datetime.now(VN_TZ).isoformat(timespec="seconds")


def _today_iso_vn() -> str:
    return datetime.now(VN_TZ).strftime("%Y-%m-%d")


def _r2(val: float) -> float:
    return round(float(val), 2)


def _r4(val: float) -> float:
    return round(float(val), 4)


def calc_optimal_flow_seconds(
    timeline_needed_s: float | int,
    min_seconds: int = FLOW_MIN_DURATION_S,
    max_seconds: int = FLOW_MAX_DURATION_S,
    pad_seconds: float = 0.0,
) -> int:
    """Tính số giây Google Flow tối ưu vừa khít thời lượng thực tế trên timeline.

    - Làm tròn lên (`math.ceil`) sau khi cộng đệm `pad_seconds` (mặc định `0.0s`)
      để clip không bị hụt hình trên timeline.
    - Kẹp chặt trong phạm vi `[min_seconds..max_seconds]` (mặc định `[1..15]`).
    - Tương thích ngược 100% với `multi_account_quota_scheduler.calc_optimal_flow_seconds(int)`.
    """
    needed = _to_float_or_none(timeline_needed_s)
    if needed is None:
        return min_seconds
    pad = max(0.0, _to_float_or_none(pad_seconds) or 0.0)
    raw = needed + pad
    if raw <= 0:
        return min_seconds
    ceiled = int(math.ceil(raw - 1e-9))
    return max(min_seconds, min(max_seconds, ceiled))


def normalize_gemini_profile_id(raw: Any) -> str | None:
    """Chuẩn hóa mã profile Gemini Web Pro về dạng `u/0` .. `u/9`."""
    s = _nfc(str(raw)) if raw is not None else ""
    if not s:
        return None
    m = GEMINI_ID_RE.match(s)
    if not m:
        return None
    idx = int(m.group(1))
    return f"u/{idx}" if 0 <= idx <= 9 else None


def normalize_date_str(raw_date: Any, fallback_date: str = "") -> str:
    """Chuẩn hóa ngày sang `YYYY-MM-DD` từ ISO timestamp, `YYYY-MM-DD`, hoặc `YYMMDD`."""
    s = _nfc(str(raw_date)) if raw_date is not None else ""
    if s:
        m_iso = DATE_YYYYMMDD_RE.match(s)
        if m_iso:
            y, mo, d = int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3))
            if 1 <= mo <= 12 and 1 <= d <= 31:
                return f"{y:04d}-{mo:02d}-{d:02d}"
        m_short = DATE_YYMMDD_RE.match(s)
        if m_short:
            yy, mo, d = int(m_short.group(1)), int(m_short.group(2)), int(m_short.group(3))
            if 1 <= mo <= 12 and 1 <= d <= 31:
                return f"{2000 + yy:04d}-{mo:02d}-{d:02d}"
    return fallback_date or _today_iso_vn()


def canonicalize_provider(raw_provider: Any, kind: str) -> tuple[str, int]:
    """Chuẩn hóa tên nhà cung cấp và tầng (1..4) cho cả video & ảnh."""
    s = _nfc(str(raw_provider)).casefold() if raw_provider is not None else ""
    if kind == "image":
        if any(k in s for k in ("chatgpt", "htpm", "gpt")):
            return "chatgpt-plus-htpm", 1
        if any(k in s for k in ("nano-banana-2", "gemini-image", "gemini_image", "gemini::gemini-image")):
            return "gemini-image-2.1", 2
        if any(k in s for k in ("nano-banana-pro", "flow-image", "flow_image", "flow::")):
            return "flow-nano-banana-pro", 3
        if "muse" in s:
            return "muse-image", 4
        return "chatgpt-plus-htpm", 1

    # Video providers
    if any(k in s for k in ("gemini-web", "gemini_web", "gemini-pro", "gemini_pro", "gemini::gemini-video")) or s == "gemini":
        return "gemini-web-pro", 1
    if any(k in s for k in ("flow", "veo", "ingredients", "omni")):
        return "google-flow-ingredients", 2
    if "sora" in s:
        return "sora", 3
    if "muse" in s:
        return "muse-video", 4
    return "gemini-web-pro", 1


# ---------------------------------------------------------------------------
# V26 Sovereign Compliance Validators
# ---------------------------------------------------------------------------


def is_avpm_brand(brand: str, prompt: str = "") -> bool:
    """Nhận diện thương hiệu An Vượng Pharma (`AVPM`) để thực thi luật `0% Bling`."""
    return bool(AVPM_BRAND_RE.search(_nfc(brand)) or AVPM_BRAND_RE.search(_nfc(prompt)))


def validate_safe_zone_9x16(boxes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Kiểm tra hộp chữ/overlay 9:16 (1080×1920) chống xâm phạm 5 Vùng Đen Cấm.

    5 Vùng Đen Cấm:
      1. Đỉnh: Y < 250 (0..248px)
      2. Đáy: Y > 1545 (1548..1920px)
      3. Lề trái: X < 54 (0..52px)
      4. Lề phải nửa trên (Y < 860): X > 1024 (1026..1080px)
      5. Cột nút tương tác Phải-Dưới (Y >= 860): X > 884 (886..1080px)
         -> Khung an toàn chuẩn bắt buộc: X=54..884, Y=250..1545.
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
                "detail": f"Hộp '{bid}' thiếu tọa độ hợp lệ (x1,y1,x2,y2).",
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
        if box.get("strict_safe_box", True) and x2 > SAFE_9X16_X_MAX_STRICT:
            if not any("RIGHT_BOTTOM_INTERACTION_COL" in z for z in zones):
                zones.append(f"STRICT_SAFE_X_OVERFLOW(x2={x2}>{SAFE_9X16_X_MAX_STRICT})")

        if zones:
            violations.append({
                "box_id": bid,
                "rect": [x1, y1, x2, y2],
                "zones": zones,
                "detail": (
                    f"Hộp '{bid}' [{x1},{y1},{x2},{y2}] xâm phạm 5 Vùng Đen Cấm 9:16 "
                    f"(X={SAFE_9X16_X_MIN}..{SAFE_9X16_X_MAX_STRICT}, "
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
    if not title or (title == title.upper() and any(ch.isalpha() for ch in title) and len(title) > 6):
        return False, f"Phần tiêu đề '{title}' không được viết IN HOA toàn bộ."
    return True, fn


def validate_horizontal_ngang_path(path_str: str) -> bool:
    """Kiểm tra bản ngang `16:9` bắt buộc nằm trong thư mục con `Ngang\\`."""
    norm = _nfc(path_str).replace("/", "\\")
    if not norm:
        return True
    parts = [p for p in norm.split("\\") if p]
    return len(parts) >= 2 and parts[-2].casefold() == "ngang"


# ---------------------------------------------------------------------------
# Input Parsing
# ---------------------------------------------------------------------------


def parse_pricing_overrides(raw_obj: Any, cli_pricing: PricingModel | None = None) -> PricingModel:
    """Hợp nhất cấu hình đơn giá mặc định, cấu hình trong JSON và cờ CLI."""
    base = cli_pricing or PricingModel()
    if not isinstance(raw_obj, dict):
        return base
    cfg = raw_obj.get("pricing") or raw_obj.get("pricing_model") or raw_obj.get("config")
    if not isinstance(cfg, dict):
        return base

    def _f(key: str, default: float) -> float:
        val = _to_float_or_none(cfg.get(key))
        return val if (val is not None and val >= 0.0) else default

    def _i(key: str, default: int) -> int:
        val = _to_int_or_none(cfg.get(key))
        return val if (val is not None and val >= 1) else default

    return PricingModel(
        flow_credits_per_second=_f("flow_credits_per_second", base.flow_credits_per_second),
        default_naive_video_seconds=_i("default_naive_video_seconds", base.default_naive_video_seconds),
        sora_credits_per_second=_f("sora_credits_per_second", base.sora_credits_per_second),
        muse_video_credits=_f("muse_video_credits", base.muse_video_credits),
        flow_image_credits=_f("flow_image_credits", base.flow_image_credits),
        gemini_image_credits=_f("gemini_image_credits", base.gemini_image_credits),
        chatgpt_image_credits=_f("chatgpt_image_credits", base.chatgpt_image_credits),
        muse_image_credits=_f("muse_image_credits", base.muse_image_credits),
        usd_per_credit=_f("usd_per_credit", base.usd_per_credit),
        vnd_per_usd=_f("vnd_per_usd", base.vnd_per_usd),
    )


def normalize_run_logs(raw_data: Any) -> tuple[list[RunLogRecord], dict[str, dict[str, Any]]]:
    """Chuẩn hóa danh sách nhật ký chạy AI từ `--run-logs-json` và trạng thái sổ cái theo ngày."""
    default_date = ""
    default_brand = "HTPM"
    daily_gemini_hints: dict[str, dict[str, Any]] = {}

    if isinstance(raw_data, list):
        items = raw_data
    elif isinstance(raw_data, dict):
        default_date = normalize_date_str(
            raw_data.get("date") or raw_data.get("report_date") or raw_data.get("date_yymmdd"),
            fallback_date="",
        )
        default_brand = _nfc(raw_data.get("brand") or "HTPM") or "HTPM"
        raw_hints = raw_data.get("daily_gemini_status") or raw_data.get("gemini_daily_status") or {}
        if isinstance(raw_hints, dict):
            for k, v in raw_hints.items():
                if isinstance(v, dict):
                    daily_gemini_hints[normalize_date_str(k, default_date)] = v
        items = None
        for key in ("runs", "logs", "records", "events", "generations", "items"):
            val = raw_data.get(key)
            if isinstance(val, list):
                items = val
                break
        if items is None:
            raise ReportInputError(
                "JSON nhật ký phải là mảng hoặc object chứa một trong các khóa: "
                "runs, logs, records, events, generations, items."
            )
    else:
        raise ReportInputError("Dữ liệu --run-logs-json phải là JSON object hoặc array.")

    if not items:
        raise ReportInputError("Danh sách nhật ký trong --run-logs-json đang rỗng.")

    records: list[RunLogRecord] = []
    for idx, entry in enumerate(items, start=1):
        if not isinstance(entry, dict):
            raise ReportInputError(f"Bản ghi thứ {idx} không phải JSON object.")

        run_id = _nfc(str(entry.get("run_id") or entry.get("id") or entry.get("task_id") or f"RUN-{idx:04d}"))
        raw_kind = _nfc(str(entry.get("kind") or entry.get("mode") or entry.get("type") or "video")).casefold()
        kind = "image" if raw_kind in {"image", "img", "ref", "photo"} else "video"

        raw_prov = (
            entry.get("provider")
            or entry.get("provider_id")
            or entry.get("engine")
            or ("chatgpt::chatgpt-image" if kind == "image" else "gemini-web-pro")
        )
        provider, tier = canonicalize_provider(raw_prov, kind)

        raw_acc = (
            entry.get("account")
            or entry.get("profile")
            or entry.get("account_id")
            or entry.get("email")
            or entry.get("gemini_profile")
            or ""
        )
        account = _nfc(str(raw_acc))
        if provider == "gemini-web-pro":
            pid = normalize_gemini_profile_id(account)
            account = pid or (account or "u/0")
        elif not account:
            account = f"{provider}-default"

        date_str = normalize_date_str(
            entry.get("date")
            or entry.get("timestamp")
            or entry.get("created_at")
            or entry.get("started_at")
            or entry.get("date_yymmdd"),
            fallback_date=default_date,
        )

        raw_status = _nfc(str(entry.get("status") or "success")).casefold()
        status = "failed" if raw_status in {"failed", "error", "timeout", "cancelled", "rejected"} else "success"

        raw_needed = (
            entry.get("timeline_needed_s")
            if "timeline_needed_s" in entry
            else entry.get("needed_s")
            if "needed_s" in entry
            else entry.get("target_duration_s")
            if "target_duration_s" in entry
            else entry.get("duration_hint_s")
            if "duration_hint_s" in entry
            else entry.get("duration_s")
        )
        needed_val = _to_float_or_none(raw_needed)
        if needed_val is None or needed_val <= 0:
            needed_val = float(DEFAULT_NAIVE_VIDEO_SECONDS) if kind == "video" else 0.0

        raw_actual_s = (
            entry.get("actual_seconds")
            if "actual_seconds" in entry
            else entry.get("generated_seconds")
            if "generated_seconds" in entry
            else entry.get("seconds")
            if "seconds" in entry
            else entry.get("duration_s")
        )
        actual_s = _to_float_or_none(raw_actual_s)
        if actual_s is None or actual_s <= 0:
            if kind == "video":
                if provider == "gemini-web-pro":
                    actual_s = 15.0 if needed_val >= 12.0 else 10.0
                else:
                    actual_s = float(calc_optimal_flow_seconds(needed_val))
            else:
                actual_s = 0.0

        naive_override = _to_float_or_none(
            entry.get("naive_seconds") if "naive_seconds" in entry else entry.get("baseline_seconds")
        )
        explicit_credits = _to_float_or_none(
            entry.get("credits_used") if "credits_used" in entry else entry.get("actual_credits")
        )
        if explicit_credits is not None and explicit_credits < 0:
            explicit_credits = 0.0

        gem_exh_cnt = _to_int_or_none(entry.get("gemini_exhausted_count"))
        raw_alive = entry.get("gemini_alive_profiles") or entry.get("alive_gemini_profiles") or []
        alive_profiles: list[str] = []
        if isinstance(raw_alive, list):
            for a in raw_alive:
                pid = normalize_gemini_profile_id(a)
                if pid and pid not in alive_profiles:
                    alive_profiles.append(pid)

        raw_refs = entry.get("reference_ids") or entry.get("ingredients") or entry.get("refs") or []
        refs = [_nfc(str(r)) for r in raw_refs if r is not None and _nfc(str(r))] if isinstance(raw_refs, list) else []

        raw_tags = entry.get("style_tags") or entry.get("effects") or []
        tags = [_nfc(str(t)) for t in raw_tags if t is not None and _nfc(str(t))] if isinstance(raw_tags, list) else []

        raw_boxes = entry.get("overlay_boxes") or entry.get("text_boxes") or []
        boxes = [b for b in raw_boxes if isinstance(b, dict)] if isinstance(raw_boxes, list) else []

        raw_vmode = _nfc(str(entry.get("videoMode") or entry.get("video_mode") or FORCED_FLOW_VIDEO_MODE))
        aspect = _nfc(str(entry.get("aspect") or ("9:16" if kind == "video" else "N/A")))

        temp_del = entry.get("temp_chat_deleted")
        if temp_del is None and "auto_delete_chat" in entry:
            temp_del = entry.get("auto_delete_chat")
        canvas_cln = entry.get("canvas_cleaned")
        if canvas_cln is None and "cleanup_canvas_nodes" in entry:
            canvas_cln = entry.get("cleanup_canvas_nodes")

        records.append(
            RunLogRecord(
                run_id=run_id,
                date=date_str,
                kind=kind,
                provider=provider,
                tier=tier,
                account=account,
                status=status,
                brand=_nfc(str(entry.get("brand") or default_brand)) or default_brand,
                scene_id=_nfc(str(entry.get("scene_id") or entry.get("shot_id") or "")),
                aspect=aspect,
                dual_format_expected=bool(entry.get("dual_format_expected", False)),
                timeline_needed_s=needed_val,
                actual_seconds=actual_s,
                naive_seconds_override=naive_override,
                explicit_credits_used=explicit_credits,
                gemini_exhausted_count=gem_exh_cnt,
                gemini_alive_profiles=alive_profiles,
                gemini_profile_exhausted_after=bool(
                    entry.get("profile_exhausted_after") or entry.get("gemini_exhausted_after") or False
                ),
                video_mode=raw_vmode,
                reference_ids=refs,
                requires_sku=bool(entry.get("requires_sku", False)),
                prompt=_nfc(str(entry.get("prompt", ""))),
                style_tags=tags,
                overlay_boxes=boxes,
                flow_video_credits_before=_to_int_or_none(entry.get("flow_video_credits_before")),
                flow_image_credits_before=_to_int_or_none(entry.get("flow_image_credits_before")),
                flow_video_credits_after=_to_int_or_none(entry.get("flow_video_credits_after")),
                flow_image_credits_after=_to_int_or_none(entry.get("flow_image_credits_after")),
                project_url=_nfc(str(entry.get("project_url", ""))),
                temp_chat_deleted=bool(temp_del) if isinstance(temp_del, bool) else None,
                canvas_cleaned=bool(canvas_cln) if isinstance(canvas_cln, bool) else None,
                output_filename=_nfc(str(entry.get("output_filename", ""))),
                output_path=_nfc(str(entry.get("output_path", ""))),
                horizontal_output_path=_nfc(str(entry.get("horizontal_output_path", ""))),
                tab_method=_nfc(str(entry.get("tab_method", ""))),
                parallel_tabs=_to_int_or_none(entry.get("parallel_tabs")),
                mouse_steal_pct=_to_float_or_none(entry.get("mouse_steal_pct")),
            )
        )

    return records, daily_gemini_hints


# ---------------------------------------------------------------------------
# Per-Record Accounting & Compliance Evaluation
# ---------------------------------------------------------------------------


def evaluate_record(rec: RunLogRecord, pricing: PricingModel) -> dict[str, Any]:
    """Tính toán điểm tín dụng, tiết kiệm, rò rỉ và kiểm định V26 cho 1 bản ghi chạy."""
    violations: list[dict[str, Any]] = []

    def add_violation(code: str, detail: str, severity: str = "ERROR") -> None:
        violations.append({
            "run_id": rec.run_id,
            "date": rec.date,
            "brand": rec.brand,
            "provider": rec.provider,
            "account": rec.account,
            "code": code,
            "severity": severity,
            "detail": detail,
        })

    # ------------------------------------------------------------------
    # 1. Credit & Duration Accounting (Exact Additive Identity)
    # ------------------------------------------------------------------
    optimal_s = calc_optimal_flow_seconds(rec.timeline_needed_s) if rec.kind == "video" else 0
    naive_s = 0.0
    naive_credits = 0.0
    actual_credits = 0.0
    gemini_drain_saved = 0.0
    gemini_drain_conservative = 0.0
    optimal_trim_saved = 0.0
    chatgpt_img_saved = 0.0
    lower_img_tier_saved = 0.0
    over_naive_excess = 0.0
    failed_wasted = 0.0
    flow_seconds_trimmed = 0.0
    overgenerated_seconds = 0.0
    overgenerated_credits = 0.0

    if rec.kind == "video":
        base_naive = (
            rec.naive_seconds_override
            if (rec.naive_seconds_override is not None and rec.naive_seconds_override > 0)
            else float(max(pricing.default_naive_video_seconds, optimal_s))
        )
        naive_s = base_naive

        if rec.status == "failed":
            # Failed attempt creates no deliverable value; any credits spent are pure waste
            if rec.explicit_credits_used is not None:
                actual_credits = rec.explicit_credits_used
            elif rec.provider == "gemini-web-pro":
                actual_credits = 0.0
            elif rec.provider == "google-flow-ingredients":
                actual_credits = rec.actual_seconds * pricing.flow_credits_per_second
            elif rec.provider == "sora":
                actual_credits = rec.actual_seconds * pricing.sora_credits_per_second
            else:
                actual_credits = pricing.muse_video_credits
            naive_credits = 0.0
            failed_wasted = actual_credits
        else:
            naive_credits = naive_s * pricing.flow_credits_per_second
            optimal_flow_credits = optimal_s * pricing.flow_credits_per_second

            if rec.provider == "gemini-web-pro":
                actual_credits = rec.explicit_credits_used if rec.explicit_credits_used is not None else 0.0
                gemini_drain_saved = max(0.0, naive_credits - actual_credits)
                gemini_drain_conservative = max(0.0, optimal_flow_credits - actual_credits)
                if actual_credits > naive_credits:
                    over_naive_excess = actual_credits - naive_credits
            elif rec.provider == "google-flow-ingredients":
                actual_credits = (
                    rec.explicit_credits_used
                    if rec.explicit_credits_used is not None
                    else rec.actual_seconds * pricing.flow_credits_per_second
                )
                if actual_credits <= naive_credits:
                    optimal_trim_saved = naive_credits - actual_credits
                else:
                    over_naive_excess = actual_credits - naive_credits

                flow_seconds_trimmed = max(0.0, naive_s - rec.actual_seconds)
                if rec.actual_seconds > optimal_s:
                    overgenerated_seconds = rec.actual_seconds - optimal_s
                    overgenerated_credits = overgenerated_seconds * pricing.flow_credits_per_second
            elif rec.provider == "sora":
                actual_credits = (
                    rec.explicit_credits_used
                    if rec.explicit_credits_used is not None
                    else rec.actual_seconds * pricing.sora_credits_per_second
                )
                if actual_credits <= naive_credits:
                    optimal_trim_saved = naive_credits - actual_credits
                else:
                    over_naive_excess = actual_credits - naive_credits
                if rec.actual_seconds > optimal_s:
                    overgenerated_seconds = rec.actual_seconds - optimal_s
                    overgenerated_credits = overgenerated_seconds * pricing.sora_credits_per_second
            else:
                # Muse fallback video
                actual_credits = (
                    rec.explicit_credits_used
                    if rec.explicit_credits_used is not None
                    else pricing.muse_video_credits
                )
                if actual_credits <= naive_credits:
                    optimal_trim_saved = naive_credits - actual_credits
                else:
                    over_naive_excess = actual_credits - naive_credits
    else:
        # Image record
        if rec.status == "failed":
            if rec.explicit_credits_used is not None:
                actual_credits = rec.explicit_credits_used
            elif rec.provider == "chatgpt-plus-htpm":
                actual_credits = pricing.chatgpt_image_credits
            elif rec.provider == "gemini-image-2.1":
                actual_credits = pricing.gemini_image_credits
            elif rec.provider == "flow-nano-banana-pro":
                actual_credits = pricing.flow_image_credits
            else:
                actual_credits = pricing.muse_image_credits
            naive_credits = 0.0
            failed_wasted = actual_credits
        else:
            naive_credits = pricing.flow_image_credits
            if rec.provider == "chatgpt-plus-htpm":
                actual_credits = (
                    rec.explicit_credits_used
                    if rec.explicit_credits_used is not None
                    else pricing.chatgpt_image_credits
                )
                if actual_credits <= naive_credits:
                    chatgpt_img_saved = naive_credits - actual_credits
                else:
                    over_naive_excess = actual_credits - naive_credits
            elif rec.provider == "gemini-image-2.1":
                actual_credits = (
                    rec.explicit_credits_used
                    if rec.explicit_credits_used is not None
                    else pricing.gemini_image_credits
                )
                if actual_credits <= naive_credits:
                    lower_img_tier_saved = naive_credits - actual_credits
                else:
                    over_naive_excess = actual_credits - naive_credits
            elif rec.provider == "flow-nano-banana-pro":
                actual_credits = (
                    rec.explicit_credits_used
                    if rec.explicit_credits_used is not None
                    else pricing.flow_image_credits
                )
                if actual_credits <= naive_credits:
                    lower_img_tier_saved = naive_credits - actual_credits
                else:
                    over_naive_excess = actual_credits - naive_credits
            else:
                actual_credits = (
                    rec.explicit_credits_used
                    if rec.explicit_credits_used is not None
                    else pricing.muse_image_credits
                )
                if actual_credits <= naive_credits:
                    lower_img_tier_saved = naive_credits - actual_credits
                else:
                    over_naive_excess = actual_credits - naive_credits

    net_credits_saved = naive_credits - actual_credits

    # ------------------------------------------------------------------
    # 2. V26 Sovereign Guardrail Compliance Audits
    # ------------------------------------------------------------------
    premature_flow_wasted = 0.0
    is_premature_flow = False

    # (A) Premature Flow / Sora / Muse before 10/10 Gemini u/0..u/9 exhausted
    if rec.kind == "video" and rec.tier >= 2:
        has_alive_list = len(rec.gemini_alive_profiles) > 0
        under_ten_exh = rec.gemini_exhausted_count is not None and rec.gemini_exhausted_count < 10
        if has_alive_list or under_ten_exh:
            is_premature_flow = True
            premature_flow_wasted = actual_credits
            alive_desc = (
                f"còn nick sống ({', '.join(rec.gemini_alive_profiles)})"
                if has_alive_list
                else f"mới cạn {rec.gemini_exhausted_count}/10 nick u/0..u/9"
            )
            add_violation(
                ERR_PREMATURE_FLOW,
                f"Gọi tắt '{rec.provider}' (tiêu {actual_credits:.1f} điểm) khi Gemini Web Pro {alive_desc}.",
            )

    # (B) Google Flow Thành phần (videoMode=reference), <= 3 refs & credit thresholds
    if rec.kind == "video" and rec.provider == "google-flow-ingredients":
        vmode_norm = rec.video_mode.casefold()
        if vmode_norm not in {"reference", "ingredients", "thành phần", "thanh phan"}:
            add_violation(
                ERR_FLOW_MODE,
                f"Google Flow dùng chế độ '{rec.video_mode}'; bắt buộc khóa 'reference' (Thành phần).",
            )
        if len(rec.reference_ids) > MAX_FLOW_INGREDIENTS:
            add_violation(
                ERR_FLOW_REFS,
                f"Truyền {len(rec.reference_ids)} reference_ids vượt mức tối đa {MAX_FLOW_INGREDIENTS} Ingredients.",
            )
        if rec.flow_video_credits_before is not None and rec.flow_video_credits_before < FLOW_SWITCH_THRESHOLD_VIDEO:
            add_violation(
                ERR_FLOW_THRESHOLD,
                f"Nick Flow '{rec.account}' còn {rec.flow_video_credits_before} video credits (< {FLOW_SWITCH_THRESHOLD_VIDEO}) vẫn bị gọi thay vì xoay nick.",
            )
        if rec.flow_image_credits_before is not None and rec.flow_image_credits_before < FLOW_SWITCH_THRESHOLD_IMAGE:
            add_violation(
                ERR_FLOW_THRESHOLD,
                f"Nick Flow '{rec.account}' còn {rec.flow_image_credits_before} image credits (< {FLOW_SWITCH_THRESHOLD_IMAGE}) vẫn bị gọi thay vì xoay nick.",
            )

    # (C) ChatGPT Plus HTPM Project URL + Auto-Delete Temp Chat + Canvas Cleanup
    if rec.kind == "image" and rec.provider == "chatgpt-plus-htpm":
        if rec.project_url and CHATGPT_HTPM_PROJECT_ID not in rec.project_url:
            add_violation(
                ERR_HTPM_URL,
                f"Ảnh ChatGPT mở sai URL '{rec.project_url}'; bắt buộc trong Dự án HTPM ({CHATGPT_HTPM_PROJECT_URL}).",
            )
        if rec.temp_chat_deleted is False:
            add_violation(
                ERR_HTPM_DELETE,
                "Không chạy deleteCurrentConversation xóa chat tạm Dự án HTPM sau khi tải ảnh.",
            )
        if rec.canvas_cleaned is False:
            add_violation(
                ERR_CANVAS_CLEANUP,
                "Chưa gọi cleanup_exported_canvas_nodes() dọn bảng Infinite Canvas sau khi xuất ảnh.",
                severity="WARN",
            )

    # (D) Real SKU Cutout Lock (SP_*_CUTOUT.png)
    mentions_packaging = bool(PACKAGING_KEYWORDS_RE.search(rec.prompt))
    if rec.requires_sku or mentions_packaging:
        has_sku = any(SKU_CUTOUT_ANYWHERE_RE.search(r) for r in rec.reference_ids) or bool(
            SKU_CUTOUT_ANYWHERE_RE.search(rec.prompt)
        )
        if not has_sku:
            add_violation(
                ERR_SKU_MISSING,
                "Cảnh có bao bì/hộp sản phẩm nhưng thiếu ảnh tách nền thật 'SP_*_CUTOUT.png' trong reference_ids.",
            )

    # (E) 0% Bling for AVPM / An Vượng Pharma
    if is_avpm_brand(rec.brand, rec.prompt):
        haystack = " ".join([rec.prompt] + rec.style_tags)
        if BLING_FORBIDDEN_RE.search(haystack):
            add_violation(
                ERR_AVPM_BLING,
                f"Thương hiệu '{rec.brand}' (AVPM) cấm tuyệt đối hiệu ứng Bling/Glitter/Kim tuyến (0% Bling).",
            )

    # (F) 5 Forbidden Black Zones 9:16 (X=54..884, Y=250..1545)
    if rec.aspect == "9:16" and rec.overlay_boxes:
        sz_viols = validate_safe_zone_9x16(rec.overlay_boxes)
        for v in sz_viols:
            add_violation(ERR_SAFE_ZONE, v["detail"])

    # (G) Standard Final Filename & Horizontal 16:9 Ngang\ Subdir
    if rec.output_filename:
        fn_ok, fn_msg = validate_final_filename(rec.output_filename)
        if not fn_ok:
            add_violation(ERR_FILENAME, fn_msg)
    if rec.horizontal_output_path and not validate_horizontal_ngang_path(rec.horizontal_output_path):
        add_violation(
            ERR_NGANG_DIR,
            f"Đường dẫn bản ngang 16:9 '{rec.horizontal_output_path}' không nằm trong thư mục con 'Ngang\\'.",
        )
    if rec.kind == "video" and rec.aspect == "16:9" and rec.output_path:
        if not validate_horizontal_ngang_path(rec.output_path):
            add_violation(
                ERR_NGANG_DIR,
                f"Video 16:9 '{rec.output_path}' phải xuất vào thư mục con 'Ngang\\'.",
            )

    # (H) Background Tab Pool Policy (Brave :9333 createBackgroundPage, 2..5 tabs, 0% mouse steal)
    if rec.tab_method and rec.tab_method != TAB_OPEN_METHOD:
        add_violation(
            ERR_TAB_POLICY,
            f"Phương thức mở tab '{rec.tab_method}' vi phạm chuẩn '{TAB_OPEN_METHOD}' trên Brave :{BRAVE_CDP_PORT}.",
        )
    if rec.mouse_steal_pct is not None and rec.mouse_steal_pct > 0:
        add_violation(
            ERR_TAB_POLICY,
            f"mouse_steal_pct={rec.mouse_steal_pct}% > 0%; bắt buộc 0% cướp chuột.",
        )
    if rec.parallel_tabs is not None and not (MIN_PARALLEL_TABS <= rec.parallel_tabs <= MAX_PARALLEL_TABS):
        add_violation(
            ERR_TAB_POLICY,
            f"parallel_tabs={rec.parallel_tabs} ngoài dải chuẩn [{MIN_PARALLEL_TABS}..{MAX_PARALLEL_TABS}].",
        )

    has_rework_risk = any(v["code"] in REWORK_RISK_CODES for v in violations)
    rework_risk_credits = actual_credits if (has_rework_risk and rec.status == "success") else 0.0

    return {
        "record": rec,
        "optimal_s": optimal_s,
        "naive_s": naive_s,
        "actual_s": rec.actual_seconds if rec.kind == "video" else 0.0,
        "naive_credits": naive_credits,
        "actual_credits": actual_credits,
        "net_credits_saved": net_credits_saved,
        "gemini_drain_saved": gemini_drain_saved,
        "gemini_drain_conservative": gemini_drain_conservative,
        "optimal_trim_saved": optimal_trim_saved,
        "chatgpt_img_saved": chatgpt_img_saved,
        "lower_img_tier_saved": lower_img_tier_saved,
        "over_naive_excess": over_naive_excess,
        "failed_wasted": failed_wasted,
        "flow_seconds_trimmed": flow_seconds_trimmed,
        "overgenerated_seconds": overgenerated_seconds,
        "overgenerated_credits": overgenerated_credits,
        "is_premature_flow": is_premature_flow,
        "premature_flow_wasted": premature_flow_wasted,
        "rework_risk_credits": rework_risk_credits,
        "violations": violations,
    }


# ---------------------------------------------------------------------------
# Aggregation & Efficiency Scoring
# ---------------------------------------------------------------------------


def _compute_efficiency_score(
    naive_credits: float,
    net_credits_saved: float,
    total_runs: int,
    failed_runs: int,
    premature_flow_calls: int,
    flow_optimal_s: float,
    flow_overgen_s: float,
    compliance_violations: int,
) -> float:
    """Tính điểm hiệu suất tổng hợp [0.0 .. 100.0] phản ánh tiết kiệm + kỷ luật vận hành."""
    if total_runs <= 0:
        return 0.0

    # Thành phần 1 (50đ): Tỷ lệ tiết kiệm điểm thực tế so với baseline Naive Flow
    savings_ratio = max(0.0, min(1.0, (net_credits_saved / naive_credits) if naive_credits > 0 else 0.0))
    score_savings = 50.0 * savings_ratio

    # Thành phần 2 (20đ): Kỷ luật cắt khít giây trên Flow (0 dư giây = 20đ)
    flow_denom = flow_optimal_s + flow_overgen_s
    trim_precision = (flow_optimal_s / flow_denom) if flow_denom > 0 else 1.0
    score_trim = 20.0 * max(0.0, min(1.0, trim_precision))

    # Thành phần 3 (15đ): Độ thành công lượt chạy (không đốt điểm cho lượt lỗi)
    success_rate = (total_runs - failed_runs) / total_runs
    score_reliability = 15.0 * max(0.0, min(1.0, success_rate))

    # Thành phần 4 (15đ): Kỷ luật hàng rào V26 (trừ mạnh nếu gọi tắt Flow hoặc lỗi tuân thủ)
    penalty = (premature_flow_calls * 5.0) + (compliance_violations * 2.5)
    score_compliance = max(0.0, 15.0 - penalty)

    return round(max(0.0, min(100.0, score_savings + score_trim + score_reliability + score_compliance)), 1)


def _new_bucket() -> dict[str, Any]:
    return {
        "runs": 0,
        "success_runs": 0,
        "failed_runs": 0,
        "video_runs": 0,
        "image_runs": 0,
        "naive_credits": 0.0,
        "actual_credits": 0.0,
        "net_credits_saved": 0.0,
        "gemini_drain_saved": 0.0,
        "optimal_trim_saved": 0.0,
        "chatgpt_img_saved": 0.0,
        "lower_img_tier_saved": 0.0,
        "violations": 0,
    }


def _accumulate_bucket(bucket: dict[str, Any], ev: dict[str, Any]) -> None:
    rec: RunLogRecord = ev["record"]
    bucket["runs"] += 1
    if rec.status == "success":
        bucket["success_runs"] += 1
    else:
        bucket["failed_runs"] += 1
    if rec.kind == "video":
        bucket["video_runs"] += 1
    else:
        bucket["image_runs"] += 1
    bucket["naive_credits"] += ev["naive_credits"]
    bucket["actual_credits"] += ev["actual_credits"]
    bucket["net_credits_saved"] += ev["net_credits_saved"]
    bucket["gemini_drain_saved"] += ev["gemini_drain_saved"]
    bucket["optimal_trim_saved"] += ev["optimal_trim_saved"]
    bucket["chatgpt_img_saved"] += ev["chatgpt_img_saved"]
    bucket["lower_img_tier_saved"] += ev["lower_img_tier_saved"]
    bucket["violations"] += len(ev["violations"])


def _finalize_bucket(b: dict[str, Any], pricing: PricingModel) -> dict[str, Any]:
    naive = b["naive_credits"]
    saved = b["net_credits_saved"]
    pct = round((saved / naive) * 100.0, 2) if naive > 0 else 0.0
    return {
        "runs": b["runs"],
        "success_runs": b["success_runs"],
        "failed_runs": b["failed_runs"],
        "video_runs": b["video_runs"],
        "image_runs": b["image_runs"],
        "naive_credits": _r2(naive),
        "actual_credits": _r2(b["actual_credits"]),
        "net_credits_saved": _r2(saved),
        "savings_pct": pct,
        "saved_usd": _r4(saved * pricing.usd_per_credit),
        "saved_vnd": _r2(saved * pricing.usd_per_credit * pricing.vnd_per_usd),
        "violations": b["violations"],
    }


def build_efficiency_report(
    records: list[RunLogRecord],
    pricing: PricingModel | None = None,
    daily_gemini_hints: dict[str, dict[str, Any]] | None = None,
    filter_date: str | None = None,
) -> dict[str, Any]:
    """Tổng hợp báo cáo hiệu suất tiết kiệm điểm & chi phí hằng ngày chuẩn V26 Sovereign."""
    pm = pricing or PricingModel()
    hints = daily_gemini_hints or {}

    selected = records
    if filter_date:
        norm_f = normalize_date_str(filter_date)
        selected = [r for r in records if r.date == norm_f]
        if not selected:
            raise ReportInputError(f"Không có bản ghi nào cho ngày {norm_f}.")

    evals = [evaluate_record(r, pm) for r in selected]

    # Dual-format completeness check per (date, brand, scene_id)
    scene_aspects: dict[tuple[str, str, str], set[str]] = defaultdict(set)
    scene_expects_dual: set[tuple[str, str, str]] = set()
    for ev in evals:
        rec: RunLogRecord = ev["record"]
        if rec.kind == "video" and rec.scene_id and rec.status == "success":
            key = (rec.date, rec.brand, rec.scene_id)
            scene_aspects[key].add(rec.aspect)
            if rec.dual_format_expected:
                scene_expects_dual.add(key)

    dual_format_warnings: list[dict[str, Any]] = []
    for key in sorted(scene_expects_dual):
        aspects = scene_aspects.get(key, set())
        missing = [a for a in ("9:16", "16:9") if a not in aspects]
        if missing:
            dt, brand, sid = key
            dual_format_warnings.append({
                "run_id": f"{sid}-DUAL",
                "date": dt,
                "brand": brand,
                "provider": "dual-format-check",
                "account": "-",
                "code": ERR_DUAL_FORMAT,
                "severity": "WARN",
                "detail": (
                    f"Cảnh '{sid}' ({brand}, {dt}) yêu cầu xuất kép 9:16 + 16:9 (Ngang\\) "
                    f"nhưng đang thiếu định dạng: {', '.join(missing)}."
                ),
            })

    # Group by date
    by_date: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for ev in evals:
        by_date[ev["record"].date].append(ev)

    # Global accumulators
    provider_buckets: dict[str, dict[str, Any]] = defaultdict(_new_bucket)
    brand_buckets: dict[str, dict[str, Any]] = defaultdict(_new_bucket)
    gemini_heatmap: dict[str, dict[str, Any]] = {
        pid: {
            "profile": pid,
            "videos_generated": 0,
            "failed_attempts": 0,
            "days_active": set(),
            "days_exhausted": set(),
            "credits_saved": 0.0,
            "conservative_credits_saved": 0.0,
        }
        for pid in GEMINI_PROFILE_IDS
    }
    flow_accounts_agg: dict[str, dict[str, Any]] = defaultdict(
        lambda: {
            "account": "",
            "runs": 0,
            "success_runs": 0,
            "failed_runs": 0,
            "actual_credits": 0.0,
            "naive_credits": 0.0,
            "trim_saved_credits": 0.0,
            "overgenerated_seconds": 0.0,
            "min_video_credits_seen": None,
            "min_image_credits_seen": None,
            "threshold_breaches": 0,
        }
    )

    all_violations: list[dict[str, Any]] = []
    daily_breakdown: list[dict[str, Any]] = []

    tot_naive = 0.0
    tot_actual = 0.0
    tot_net_saved = 0.0
    tot_gem_saved = 0.0
    tot_gem_cons = 0.0
    tot_trim_saved = 0.0
    tot_chatgpt_saved = 0.0
    tot_lower_img_saved = 0.0
    tot_over_naive = 0.0
    tot_failed_wasted = 0.0
    tot_premature_wasted = 0.0
    tot_premature_calls = 0
    tot_flow_trimmed_s = 0.0
    tot_flow_actual_s = 0.0
    tot_flow_optimal_s = 0.0
    tot_flow_naive_s = 0.0
    tot_flow_video_runs = 0
    tot_overgen_s = 0.0
    tot_overgen_credits = 0.0
    tot_rework_credits = 0.0
    tot_video_runs = 0
    tot_image_runs = 0
    tot_success = 0
    tot_failed = 0

    for dt in sorted(by_date.keys()):
        day_evals = by_date[dt]
        d_naive = 0.0
        d_actual = 0.0
        d_net_saved = 0.0
        d_gem_saved = 0.0
        d_gem_cons = 0.0
        d_trim_saved = 0.0
        d_chatgpt_saved = 0.0
        d_lower_img_saved = 0.0
        d_failed_wasted = 0.0
        d_premature_wasted = 0.0
        d_premature_calls = 0
        d_overgen_s = 0.0
        d_overgen_credits = 0.0
        d_rework_credits = 0.0
        d_flow_runs = 0
        d_flow_naive_s = 0.0
        d_flow_opt_s = 0.0
        d_flow_act_s = 0.0
        d_flow_trimmed_s = 0.0
        d_vid_runs = 0
        d_vid_success = 0
        d_img_runs = 0
        d_success = 0
        d_failed = 0
        d_gem_videos = 0

        d_profiles_used: set[str] = set()
        d_profiles_exhausted: set[str] = set()
        d_provider_buckets: dict[str, dict[str, Any]] = defaultdict(_new_bucket)
        d_brand_buckets: dict[str, dict[str, Any]] = defaultdict(_new_bucket)
        d_violations: list[dict[str, Any]] = []

        # Merge optional daily Gemini status hint
        hint = hints.get(dt, {})
        for raw_p in hint.get("exhausted_profiles", []) if isinstance(hint.get("exhausted_profiles"), list) else []:
            pid = normalize_gemini_profile_id(raw_p)
            if pid:
                d_profiles_exhausted.add(pid)
                gemini_heatmap[pid]["days_exhausted"].add(dt)

        for ev in day_evals:
            rec: RunLogRecord = ev["record"]
            _accumulate_bucket(provider_buckets[rec.provider], ev)
            _accumulate_bucket(brand_buckets[rec.brand], ev)
            _accumulate_bucket(d_provider_buckets[rec.provider], ev)
            _accumulate_bucket(d_brand_buckets[rec.brand], ev)

            d_naive += ev["naive_credits"]
            d_actual += ev["actual_credits"]
            d_net_saved += ev["net_credits_saved"]
            d_gem_saved += ev["gemini_drain_saved"]
            d_gem_cons += ev["gemini_drain_conservative"]
            d_trim_saved += ev["optimal_trim_saved"]
            d_chatgpt_saved += ev["chatgpt_img_saved"]
            d_lower_img_saved += ev["lower_img_tier_saved"]
            d_failed_wasted += ev["failed_wasted"]
            d_premature_wasted += ev["premature_flow_wasted"]
            d_overgen_s += ev["overgenerated_seconds"]
            d_overgen_credits += ev["overgenerated_credits"]
            d_rework_credits += ev["rework_risk_credits"]

            tot_over_naive += ev["over_naive_excess"]

            if ev["is_premature_flow"]:
                d_premature_calls += 1

            if rec.status == "success":
                d_success += 1
            else:
                d_failed += 1

            if rec.kind == "video":
                d_vid_runs += 1
                if rec.status == "success":
                    d_vid_success += 1
            else:
                d_img_runs += 1

            if rec.kind == "video" and rec.provider == "gemini-web-pro":
                pid = normalize_gemini_profile_id(rec.account)
                if pid:
                    d_profiles_used.add(pid)
                    hm = gemini_heatmap[pid]
                    hm["days_active"].add(dt)
                    if rec.status == "success":
                        d_gem_videos += 1
                        hm["videos_generated"] += 1
                        hm["credits_saved"] += ev["gemini_drain_saved"]
                        hm["conservative_credits_saved"] += ev["gemini_drain_conservative"]
                    else:
                        hm["failed_attempts"] += 1
                    if rec.gemini_profile_exhausted_after:
                        d_profiles_exhausted.add(pid)
                        hm["days_exhausted"].add(dt)

            # Infer 10/10 exhaustion if a valid non-premature Tier 2+ record explicitly logged gemini_exhausted_count == 10
            if rec.kind == "video" and rec.tier >= 2 and rec.gemini_exhausted_count == 10 and not rec.gemini_alive_profiles:
                for pid in GEMINI_PROFILE_IDS:
                    d_profiles_exhausted.add(pid)
                    gemini_heatmap[pid]["days_exhausted"].add(dt)

            if rec.kind == "video" and rec.provider == "google-flow-ingredients":
                fa = flow_accounts_agg[rec.account]
                fa["account"] = rec.account
                fa["runs"] += 1
                if rec.status == "success":
                    fa["success_runs"] += 1
                    d_flow_runs += 1
                    d_flow_naive_s += ev["naive_s"]
                    d_flow_opt_s += ev["optimal_s"]
                    d_flow_act_s += ev["actual_s"]
                    d_flow_trimmed_s += ev["flow_seconds_trimmed"]
                else:
                    fa["failed_runs"] += 1
                fa["actual_credits"] += ev["actual_credits"]
                fa["naive_credits"] += ev["naive_credits"]
                fa["trim_saved_credits"] += ev["optimal_trim_saved"]
                fa["overgenerated_seconds"] += ev["overgenerated_seconds"]
                for v_val in (rec.flow_video_credits_before, rec.flow_video_credits_after):
                    if v_val is not None:
                        if fa["min_video_credits_seen"] is None or v_val < fa["min_video_credits_seen"]:
                            fa["min_video_credits_seen"] = v_val
                for i_val in (rec.flow_image_credits_before, rec.flow_image_credits_after):
                    if i_val is not None:
                        if fa["min_image_credits_seen"] is None or i_val < fa["min_image_credits_seen"]:
                            fa["min_image_credits_seen"] = i_val
                if any(v["code"] == ERR_FLOW_THRESHOLD for v in ev["violations"]):
                    fa["threshold_breaches"] += 1

            d_violations.extend(ev["violations"])

        # Add day-level dual-format warnings
        day_dual_warns = [w for w in dual_format_warnings if w["date"] == dt]
        d_violations.extend(day_dual_warns)
        all_violations.extend(d_violations)

        # Accumulate global totals
        tot_naive += d_naive
        tot_actual += d_actual
        tot_net_saved += d_net_saved
        tot_gem_saved += d_gem_saved
        tot_gem_cons += d_gem_cons
        tot_trim_saved += d_trim_saved
        tot_chatgpt_saved += d_chatgpt_saved
        tot_lower_img_saved += d_lower_img_saved
        tot_failed_wasted += d_failed_wasted
        tot_premature_wasted += d_premature_wasted
        tot_premature_calls += d_premature_calls
        tot_flow_trimmed_s += d_flow_trimmed_s
        tot_flow_actual_s += d_flow_act_s
        tot_flow_optimal_s += d_flow_opt_s
        tot_flow_naive_s += d_flow_naive_s
        tot_flow_video_runs += d_flow_runs
        tot_overgen_s += d_overgen_s
        tot_overgen_credits += d_overgen_credits
        tot_rework_credits += d_rework_credits
        tot_video_runs += d_vid_runs
        tot_image_runs += d_img_runs
        tot_success += d_success
        tot_failed += d_failed

        used_sorted = [p for p in GEMINI_PROFILE_IDS if p in d_profiles_used]
        exh_sorted = [p for p in GEMINI_PROFILE_IDS if p in d_profiles_exhausted]
        untapped = [p for p in GEMINI_PROFILE_IDS if p not in d_profiles_used and p not in d_profiles_exhausted]
        full_10_drained = len(exh_sorted) == 10

        d_savings_pct = round((d_net_saved / d_naive) * 100.0, 2) if d_naive > 0 else 0.0
        d_gem_share = round((d_gem_videos / d_vid_success) * 100.0, 2) if d_vid_success > 0 else 0.0
        d_trim_eff = (
            round((d_flow_trimmed_s / d_flow_naive_s) * 100.0, 2)
            if d_flow_naive_s > 0
            else 0.0
        )
        d_score = _compute_efficiency_score(
            naive_credits=d_naive,
            net_credits_saved=d_net_saved,
            total_runs=len(day_evals),
            failed_runs=d_failed,
            premature_flow_calls=d_premature_calls,
            flow_optimal_s=d_flow_opt_s,
            flow_overgen_s=d_overgen_s,
            compliance_violations=len(d_violations),
        )

        daily_breakdown.append({
            "date": dt,
            "total_runs": len(day_evals),
            "success_runs": d_success,
            "failed_runs": d_failed,
            "video_runs": d_vid_runs,
            "image_runs": d_img_runs,
            "gemini_u0_u9_coverage": {
                "profiles_used": used_sorted,
                "profiles_used_count": len(used_sorted),
                "profiles_exhausted": exh_sorted,
                "profiles_exhausted_count": len(exh_sorted),
                "untapped_profiles": untapped,
                "full_10_drained": full_10_drained,
                "gemini_videos_generated": d_gem_videos,
                "gemini_share_of_videos_pct": d_gem_share,
                "gemini_drain_saved_credits": _r2(d_gem_saved),
                "gemini_drain_conservative_credits": _r2(d_gem_cons),
            },
            "flow_seconds_efficiency": {
                "flow_video_runs": d_flow_runs,
                "naive_seconds_total": _r2(d_flow_naive_s),
                "optimal_seconds_total": _r2(d_flow_opt_s),
                "actual_seconds_total": _r2(d_flow_act_s),
                "seconds_saved_vs_naive": _r2(d_flow_trimmed_s),
                "overgenerated_seconds": _r2(d_overgen_s),
                "trim_efficiency_pct": d_trim_eff,
                "trim_saved_credits": _r2(d_trim_saved),
            },
            "credits": {
                "naive_baseline": _r2(d_naive),
                "actual_used": _r2(d_actual),
                "net_saved": _r2(d_net_saved),
                "savings_pct": d_savings_pct,
                "chatgpt_htpm_image_saved": _r2(d_chatgpt_saved),
                "premature_flow_wasted": _r2(d_premature_wasted),
                "overgeneration_wasted": _r2(d_overgen_credits),
                "failed_run_wasted": _r2(d_failed_wasted),
                "rework_risk": _r2(d_rework_credits),
            },
            "cost_usd": {
                "naive": _r4(d_naive * pm.usd_per_credit),
                "actual": _r4(d_actual * pm.usd_per_credit),
                "saved": _r4(d_net_saved * pm.usd_per_credit),
            },
            "cost_vnd": {
                "naive": _r2(d_naive * pm.usd_per_credit * pm.vnd_per_usd),
                "actual": _r2(d_actual * pm.usd_per_credit * pm.vnd_per_usd),
                "saved": _r2(d_net_saved * pm.usd_per_credit * pm.vnd_per_usd),
            },
            "provider_breakdown": {
                k: _finalize_bucket(v, pm) for k, v in sorted(d_provider_buckets.items())
            },
            "brand_breakdown": {
                k: _finalize_bucket(v, pm) for k, v in sorted(d_brand_buckets.items())
            },
            "compliance_violations_count": len(d_violations),
            "efficiency_score_0_100": d_score,
        })

    # Exact accounting identity check
    reconstructed_net = (
        tot_gem_saved
        + tot_trim_saved
        + tot_chatgpt_saved
        + tot_lower_img_saved
        - tot_over_naive
        - tot_failed_wasted
    )
    accounting_delta = round(abs(reconstructed_net - tot_net_saved), 6)

    total_runs = len(evals)
    overall_savings_pct = round((tot_net_saved / tot_naive) * 100.0, 2) if tot_naive > 0 else 0.0
    positive_savings_denom = tot_gem_saved + tot_trim_saved + tot_chatgpt_saved + tot_lower_img_saved
    gem_share_of_savings = (
        round((tot_gem_saved / positive_savings_denom) * 100.0, 2) if positive_savings_denom > 0 else 0.0
    )
    trim_share_of_savings = (
        round((tot_trim_saved / positive_savings_denom) * 100.0, 2) if positive_savings_denom > 0 else 0.0
    )
    img_share_of_savings = (
        round(((tot_chatgpt_saved + tot_lower_img_saved) / positive_savings_denom) * 100.0, 2)
        if positive_savings_denom > 0
        else 0.0
    )

    overall_score = _compute_efficiency_score(
        naive_credits=tot_naive,
        net_credits_saved=tot_net_saved,
        total_runs=total_runs,
        failed_runs=tot_failed,
        premature_flow_calls=tot_premature_calls,
        flow_optimal_s=tot_flow_optimal_s,
        flow_overgen_s=tot_overgen_s,
        compliance_violations=len(all_violations),
    )

    # Guardrail summary counts
    guardrail_counts: dict[str, int] = defaultdict(int)
    for v in all_violations:
        guardrail_counts[v["code"]] += 1
    error_codes = sorted(guardrail_counts.keys())
    hard_error_count = sum(1 for v in all_violations if v["severity"] == "ERROR")

    # Serialize Gemini heatmap & Flow account breakdown
    gemini_ledger_rows = [
        {
            "profile": pid,
            "videos_generated": gemini_heatmap[pid]["videos_generated"],
            "failed_attempts": gemini_heatmap[pid]["failed_attempts"],
            "days_active_count": len(gemini_heatmap[pid]["days_active"]),
            "days_exhausted_count": len(gemini_heatmap[pid]["days_exhausted"]),
            "credits_saved": _r2(gemini_heatmap[pid]["credits_saved"]),
            "conservative_credits_saved": _r2(gemini_heatmap[pid]["conservative_credits_saved"]),
            "saved_usd": _r4(gemini_heatmap[pid]["credits_saved"] * pm.usd_per_credit),
        }
        for pid in GEMINI_PROFILE_IDS
    ]

    flow_account_rows = []
    for acc_name in sorted(flow_accounts_agg.keys()):
        fa = flow_accounts_agg[acc_name]
        needs_rotation = (
            (fa["min_video_credits_seen"] is not None and fa["min_video_credits_seen"] < FLOW_SWITCH_THRESHOLD_VIDEO)
            or (fa["min_image_credits_seen"] is not None and fa["min_image_credits_seen"] < FLOW_SWITCH_THRESHOLD_IMAGE)
        )
        flow_account_rows.append({
            "account": acc_name,
            "runs": fa["runs"],
            "success_runs": fa["success_runs"],
            "failed_runs": fa["failed_runs"],
            "naive_credits": _r2(fa["naive_credits"]),
            "actual_credits": _r2(fa["actual_credits"]),
            "trim_saved_credits": _r2(fa["trim_saved_credits"]),
            "overgenerated_seconds": _r2(fa["overgenerated_seconds"]),
            "min_video_credits_seen": fa["min_video_credits_seen"],
            "min_image_credits_seen": fa["min_image_credits_seen"],
            "threshold_breaches": fa["threshold_breaches"],
            "rotation_recommended": needs_rotation,
        })

    # Dynamic Vietnamese recommendations
    recommendations: list[str] = []
    if tot_premature_calls > 0:
        recommendations.append(
            f"[ƯU TIÊN CAO] Phát hiện {tot_premature_calls} lượt gọi tắt Google Flow/Sora/Muse khi dàn 10 nick "
            f"Gemini Web Pro u/0..u/9 chưa cạn — lãng phí {_r2(tot_premature_wasted)} điểm "
            f"(${_r4(tot_premature_wasted * pm.usd_per_credit)}). Bắt buộc chạy qua cổng khóa "
            f"`gemini_u0_u9_exhaustion_tracker.py` trước khi mở Flow."
        )
    untapped_global = [r["profile"] for r in gemini_ledger_rows if r["videos_generated"] == 0]
    if untapped_global and tot_flow_video_runs > 0:
        recommendations.append(
            f"Các hồ sơ Gemini Web Pro chưa được khai thác ({', '.join(untapped_global)}) trong khi vẫn tốn điểm "
            f"trên Google Flow — bật xoay vòng đủ 10/10 nick u/0..u/9 để giảm chi phí Flow về 0 cho các cảnh đầu."
        )
    if tot_overgen_s > 0:
        recommendations.append(
            f"Phát hiện {_r2(tot_overgen_s)}s sinh dư trên Google Flow so với nhu cầu timeline "
            f"(lãng phí {_r2(tot_overgen_credits)} điểm) — ép gọi `calc_optimal_flow_seconds(timeline_needed_s)` "
            f"để cắt khít 3s/4s/5s theo kịch bản."
        )
    if guardrail_counts.get(ERR_SKU_MISSING, 0) > 0:
        recommendations.append(
            f"Có {guardrail_counts[ERR_SKU_MISSING]} cảnh bao bì/sản phẩm thiếu ảnh tách nền thật `SP_*_CUTOUT.png` "
            f"— bắt buộc truyền `SP_*_CUTOUT.png` ở chế độ Thành phần để tránh sinh hộp sai chữ phải làm lại."
        )
    if guardrail_counts.get(ERR_AVPM_BLING, 0) > 0:
        recommendations.append(
            f"Phát hiện {guardrail_counts[ERR_AVPM_BLING]} lượt của An Vượng Pharma (AVPM) dính hiệu ứng Bling/Glitter "
            f"— giữ cứng chuẩn `0% Bling` cho toàn bộ video & poster AVPM."
        )
    if guardrail_counts.get(ERR_SAFE_ZONE, 0) > 0:
        recommendations.append(
            f"Có {guardrail_counts[ERR_SAFE_ZONE]} lỗi tràn 5 Vùng Đen Cấm 9:16 (chuẩn X=54..884, Y=250..1545) "
            f"— rà lại bằng `safe_zone_9x16.py` trước khi render."
        )
    if guardrail_counts.get(ERR_HTPM_DELETE, 0) > 0 or guardrail_counts.get(ERR_HTPM_URL, 0) > 0:
        recommendations.append(
            "Một số lượt tạo ảnh ChatGPT chưa nằm đúng Dự án HTPM hoặc chưa gọi `deleteCurrentConversation` — "
            "bắt buộc bật tự xóa chat tạm sau mỗi ảnh để sạch bộ nhớ."
        )
    if guardrail_counts.get(ERR_FILENAME, 0) > 0 or guardrail_counts.get(ERR_NGANG_DIR, 0) > 0:
        recommendations.append(
            "Chuẩn hóa tên xuất `<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4` và đặt toàn bộ bản 16:9 "
            "vào thư mục con `Ngang\\`."
        )
    if not recommendations:
        recommendations.append(
            "Hệ thống vận hành tối ưu chuẩn V26 Sovereign: bào sạch 10/10 Gemini Web Pro u/0..u/9, "
            "cắt khít giây Flow bằng `calc_optimal_flow_seconds` và 0 vi phạm hàng rào tuân thủ."
        )

    total_recoverable = tot_premature_wasted + tot_overgen_credits + tot_failed_wasted + tot_rework_credits
    status = "VIOLATIONS_DETECTED" if hard_error_count > 0 else ("WARN" if len(all_violations) > 0 else "OK")

    return {
        "schema": SCHEMA_VERSION,
        "generated_at": _now_iso_vn(),
        "status": status,
        "period": {
            "start_date": daily_breakdown[0]["date"],
            "end_date": daily_breakdown[-1]["date"],
            "total_days": len(daily_breakdown),
        },
        "pricing_model": pm.to_dict(),
        "overall_summary": {
            "total_runs": total_runs,
            "success_runs": tot_success,
            "failed_runs": tot_failed,
            "video_runs": tot_video_runs,
            "image_runs": tot_image_runs,
            "naive_baseline_credits": _r2(tot_naive),
            "actual_credits_used": _r2(tot_actual),
            "total_net_credits_saved": _r2(tot_net_saved),
            "credit_savings_pct": overall_savings_pct,
            "efficiency_score_0_100": overall_score,
            "savings_breakdown": {
                "gemini_u0_u9_drain_saved_credits": _r2(tot_gem_saved),
                "gemini_u0_u9_drain_conservative_credits": _r2(tot_gem_cons),
                "gemini_u0_u9_share_of_savings_pct": gem_share_of_savings,
                "optimal_flow_seconds_trim_saved_credits": _r2(tot_trim_saved),
                "optimal_flow_seconds_share_of_savings_pct": trim_share_of_savings,
                "chatgpt_htpm_image_saved_credits": _r2(tot_chatgpt_saved),
                "lower_image_tier_saved_credits": _r2(tot_lower_img_saved),
                "image_tier_share_of_savings_pct": img_share_of_savings,
                "over_naive_excess_credits": _r2(tot_over_naive),
                "failed_run_wasted_credits": _r2(tot_failed_wasted),
                "accounting_check_delta": accounting_delta,
            },
            "flow_seconds_summary": {
                "flow_video_runs": tot_flow_video_runs,
                "naive_seconds_total": _r2(tot_flow_naive_s),
                "optimal_seconds_total": _r2(tot_flow_optimal_s),
                "actual_seconds_total": _r2(tot_flow_actual_s),
                "total_flow_seconds_trimmed": _r2(tot_flow_trimmed_s),
                "avg_flow_seconds_naive": _r2(tot_flow_naive_s / tot_flow_video_runs) if tot_flow_video_runs else 0.0,
                "avg_flow_seconds_optimal": _r2(tot_flow_optimal_s / tot_flow_video_runs) if tot_flow_video_runs else 0.0,
                "avg_flow_seconds_actual": _r2(tot_flow_actual_s / tot_flow_video_runs) if tot_flow_video_runs else 0.0,
                "overgenerated_seconds": _r2(tot_overgen_s),
            },
            "cost_usd": {
                "naive_baseline": _r4(tot_naive * pm.usd_per_credit),
                "actual_used": _r4(tot_actual * pm.usd_per_credit),
                "total_saved": _r4(tot_net_saved * pm.usd_per_credit),
            },
            "cost_vnd": {
                "naive_baseline": _r2(tot_naive * pm.usd_per_credit * pm.vnd_per_usd),
                "actual_used": _r2(tot_actual * pm.usd_per_credit * pm.vnd_per_usd),
                "total_saved": _r2(tot_net_saved * pm.usd_per_credit * pm.vnd_per_usd),
            },
            "waste_and_leakage": {
                "premature_flow_calls": tot_premature_calls,
                "premature_flow_wasted_credits": _r2(tot_premature_wasted),
                "premature_flow_wasted_usd": _r4(tot_premature_wasted * pm.usd_per_credit),
                "overgeneration_wasted_seconds": _r2(tot_overgen_s),
                "overgeneration_wasted_credits": _r2(tot_overgen_credits),
                "failed_run_wasted_credits": _r2(tot_failed_wasted),
                "rework_risk_credits": _r2(tot_rework_credits),
                "total_recoverable_credits": _r2(total_recoverable),
                "total_recoverable_usd": _r4(total_recoverable * pm.usd_per_credit),
            },
        },
        "daily_breakdown": daily_breakdown,
        "gemini_u0_u9_ledger_heatmap": gemini_ledger_rows,
        "flow_account_breakdown": flow_account_rows,
        "provider_breakdown": {
            k: _finalize_bucket(v, pm) for k, v in sorted(provider_buckets.items())
        },
        "brand_breakdown": {
            k: _finalize_bucket(v, pm) for k, v in sorted(brand_buckets.items())
        },
        "compliance_audit": {
            "total_violations": len(all_violations),
            "hard_errors": hard_error_count,
            "warnings": len(all_violations) - hard_error_count,
            "error_codes": error_codes,
            "guardrail_counts": dict(sorted(guardrail_counts.items())),
            "v26_guardrails_config": {
                "gemini_profiles_required_before_flow": list(GEMINI_PROFILE_IDS),
                "flow_video_mode": FORCED_FLOW_VIDEO_MODE,
                "flow_max_ingredients": MAX_FLOW_INGREDIENTS,
                "flow_switch_thresholds": {
                    "min_video_credits": FLOW_SWITCH_THRESHOLD_VIDEO,
                    "min_image_credits": FLOW_SWITCH_THRESHOLD_IMAGE,
                },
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
                "tab_policy": {
                    "cdp_port": BRAVE_CDP_PORT,
                    "method": TAB_OPEN_METHOD,
                    "parallel_tabs_range": [MIN_PARALLEL_TABS, MAX_PARALLEL_TABS],
                    "mouse_steal_pct": 0,
                },
            },
            "violations": all_violations,
        },
        "recommendations": recommendations,
    }


# ---------------------------------------------------------------------------
# Markdown Report Renderer
# ---------------------------------------------------------------------------


def _fmt_vnd(amount: float) -> str:
    return f"{amount:,.0f} đ".replace(",", ".")


def render_markdown_report(report: dict[str, Any]) -> str:
    """Xuất báo cáo Markdown chi tiết tiếng Việt chuẩn Full Studio V26 Sovereign."""
    ov = report["overall_summary"]
    sb = ov["savings_breakdown"]
    fs = ov["flow_seconds_summary"]
    wl = ov["waste_and_leakage"]
    ca = report["compliance_audit"]
    period = report["period"]
    pm = report["pricing_model"]

    lines: list[str] = [
        "# Báo Cáo Hiệu Suất Tiết Kiệm Điểm & Chi Phí Tạo AI Hằng Ngày (V26 Sovereign)",
        "",
        f"- **Kỳ báo cáo**: `{period['start_date']}` → `{period['end_date']}` (`{period['total_days']}` ngày)",
        f"- **Thời điểm lập báo cáo**: `{report['generated_at']}`",
        f"- **Trạng thái tuân thủ**: `{report['status']}` · **Điểm hiệu suất tổng hợp**: **`{ov['efficiency_score_0_100']} / 100`**",
        f"- **Đơn giá quy chuẩn**: Flow Video `{pm['flow_credits_per_second']} điểm/giây` (mặc định Naive `{pm['default_naive_video_seconds']}s`) · "
        f"Flow Ảnh `{pm['flow_image_credits']} điểm/ảnh` · `${pm['usd_per_credit']}/điểm` (`{_fmt_vnd(pm['vnd_per_usd'])}/USD`)",
        "",
        "---",
        "",
        "## 1. Tổng Quan Tiết Kiệm Điểm & Chi Phí",
        "",
        "| Chỉ số | Giá trị |",
        "|---|---|",
        f"| Tổng lượt tạo AI (Thành công / Lỗi) | **{ov['total_runs']}** ({ov['success_runs']} thành công / {ov['failed_runs']} lỗi — {ov['video_runs']} video, {ov['image_runs']} ảnh) |",
        f"| Điểm gốc nếu chạy thẳng Flow Naive (10s) | `{ov['naive_baseline_credits']}` điểm (`${ov['cost_usd']['naive_baseline']}` / {_fmt_vnd(ov['cost_vnd']['naive_baseline'])}) |",
        f"| Điểm thực tiêu hao | `{ov['actual_credits_used']}` điểm (`${ov['cost_usd']['actual_used']}` / {_fmt_vnd(ov['cost_vnd']['actual_used'])}) |",
        f"| **Tổng điểm tiết kiệm ròng** | **`{ov['total_net_credits_saved']}` điểm (`{ov['credit_savings_pct']}%`)** |",
        f"| **Tổng chi phí tiết kiệm ròng** | **`${ov['cost_usd']['total_saved']}` (~{_fmt_vnd(ov['cost_vnd']['total_saved'])})** |",
        f"| ↳ Nhờ bào sạch `Gemini Web Pro u/0..u/9` | `{sb['gemini_u0_u9_drain_saved_credits']}` điểm ({sb['gemini_u0_u9_share_of_savings_pct']}%; cận dưới theo giây tối ưu: `{sb['gemini_u0_u9_drain_conservative_credits']}` điểm) |",
        f"| ↳ Nhờ cắt khít giây Flow `calc_optimal_flow_seconds` | `{sb['optimal_flow_seconds_trim_saved_credits']}` điểm ({sb['optimal_flow_seconds_share_of_savings_pct']}%; cắt gọn `{fs['total_flow_seconds_trimmed']}s` trên `{fs['flow_video_runs']}` clip Flow) |",
        f"| ↳ Nhờ tầng ảnh `ChatGPT Plus HTPM` & dự phòng thấp điểm | `{sb['chatgpt_htpm_image_saved_credits'] + sb['lower_image_tier_saved_credits']:.2f}` điểm ({sb['image_tier_share_of_savings_pct']}%) |",
        f"| Sai số kiểm toán kế toán (`accounting_check_delta`) | `{sb['accounting_check_delta']}` |",
        "",
        "---",
        "",
        "## 2. Thống Kê Theo Từng Ngày",
        "",
        "| Ngày | Video / Ảnh | Gemini `u/0..u/9` (Đã dùng / Cạn) | Giây Flow cắt gọn | Điểm gốc | Điểm thực | Tiết kiệm | % Tiết kiệm | USD Tiết kiệm | Vi phạm | Điểm HQ |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]

    for day in report["daily_breakdown"]:
        gc = day["gemini_u0_u9_coverage"]
        fse = day["flow_seconds_efficiency"]
        cr = day["credits"]
        drain_badge = "10/10 CẠN" if gc["full_10_drained"] else f"{gc['profiles_used_count']}/10 dùng · {gc['profiles_exhausted_count']}/10 cạn"
        lines.append(
            f"| `{day['date']}` | {day['video_runs']} / {day['image_runs']} | {drain_badge} ({gc['gemini_videos_generated']} clip) | "
            f"`{fse['seconds_saved_vs_naive']}s` (dư `{fse['overgenerated_seconds']}s`) | "
            f"`{cr['naive_baseline']}` | `{cr['actual_used']}` | **`{cr['net_saved']}`** | `{cr['savings_pct']}%` | "
            f"`${day['cost_usd']['saved']}` | `{day['compliance_violations_count']}` | **`{day['efficiency_score_0_100']}`** |"
        )

    lines.extend([
        "",
        "---",
        "",
        "## 3. Bản Đồ Khai Thác 10 Tài Khoản `Gemini Web Pro u/0..u/9`",
        "",
        "| Hồ sơ | Số clip thành công | Lượt lỗi | Số ngày hoạt động | Số ngày bào cạn | Điểm Flow tiết kiệm | USD tiết kiệm |",
        "|---|---|---|---|---|---|---|",
    ])
    for row in report["gemini_u0_u9_ledger_heatmap"]:
        lines.append(
            f"| `{row['profile']}` | `{row['videos_generated']}` | `{row['failed_attempts']}` | "
            f"`{row['days_active_count']}` | `{row['days_exhausted_count']}` | "
            f"`{row['credits_saved']}` | `${row['saved_usd']}` |"
        )

    lines.extend([
        "",
        "---",
        "",
        "## 4. Hiệu Suất Cắt Khít Giây `Google Flow` & Xoay Nick",
        "",
        f"- Tổng số clip `Google Flow` thành công: **`{fs['flow_video_runs']}`**",
        f"- Thời lượng trung bình: Naive **`{fs['avg_flow_seconds_naive']}s`** → Tối ưu `calc_optimal_flow_seconds`: **`{fs['avg_flow_seconds_optimal']}s`** → Thực tế sinh: **`{fs['avg_flow_seconds_actual']}s`**",
        f"- Tổng số giây cắt tiết kiệm so với Naive: **`{fs['total_flow_seconds_trimmed']}s`** · Tổng số giây sinh dư so với tối ưu: **`{fs['overgenerated_seconds']}s`**",
        "",
    ])

    if report["flow_account_breakdown"]:
        lines.extend([
            "| Tài khoản Flow | Lượt chạy (OK/Lỗi) | Điểm gốc | Điểm thực | Tiết kiệm cắt giây | Dư giây | Min Video Cr | Min Image Cr | Cần xoay nick |",
            "|---|---|---|---|---|---|---|---|---|",
        ])
        for fa in report["flow_account_breakdown"]:
            min_v = str(fa["min_video_credits_seen"]) if fa["min_video_credits_seen"] is not None else "—"
            min_i = str(fa["min_image_credits_seen"]) if fa["min_image_credits_seen"] is not None else "—"
            rot_flag = "CÓ (<20v / <5i)" if fa["rotation_recommended"] else "Ổn định"
            lines.append(
                f"| `{fa['account']}` | {fa['runs']} ({fa['success_runs']}/{fa['failed_runs']}) | "
                f"`{fa['naive_credits']}` | `{fa['actual_credits']}` | `{fa['trim_saved_credits']}` | "
                f"`{fa['overgenerated_seconds']}s` | `{min_v}` | `{min_i}` | {rot_flag} |"
            )
        lines.append("")

    lines.extend([
        "---",
        "",
        "## 5. Phân Bổ Theo Nhà Cung Cấp & Nhãn Hàng",
        "",
        "### Theo Nhà Cung Cấp",
        "",
        "| Nhà cung cấp | Tổng lượt | Điểm gốc | Điểm thực | Tiết kiệm | % Tiết kiệm | Vi phạm |",
        "|---|---|---|---|---|---|---|",
    ])
    for prov, b in report["provider_breakdown"].items():
        lines.append(
            f"| `{prov}` | `{b['runs']}` | `{b['naive_credits']}` | `{b['actual_credits']}` | "
            f"`{b['net_credits_saved']}` | `{b['savings_pct']}%` | `{b['violations']}` |"
        )

    lines.extend([
        "",
        "### Theo Nhãn Hàng",
        "",
        "| Nhãn hàng | Tổng lượt (Video/Ảnh) | Điểm gốc | Điểm thực | Tiết kiệm | VNĐ tiết kiệm | Vi phạm |",
        "|---|---|---|---|---|---|---|",
    ])
    for brand, b in report["brand_breakdown"].items():
        lines.append(
            f"| **{brand}** | {b['runs']} ({b['video_runs']}/{b['image_runs']}) | `{b['naive_credits']}` | "
            f"`{b['actual_credits']}` | `{b['net_credits_saved']}` | {_fmt_vnd(b['saved_vnd'])} | `{b['violations']}` |"
        )

    lines.extend([
        "",
        "---",
        "",
        "## 6. Kiểm Toán Rò Rỉ Điểm & Hàng Rào Tuân Thủ V26 Sovereign",
        "",
        "| Hạng mục rò rỉ / rủi ro | Điểm bị lãng phí | Ghi chú |",
        "|---|---|---|",
        f"| Gọi tắt Flow/Sora/Muse khi `u/0..u/9` chưa cạn (`NO_PREMATURE_FLOW_CALL`) | `{wl['premature_flow_wasted_credits']}` điểm | {wl['premature_flow_calls']} lượt gọi tắt |",
        f"| Sinh dư giây trên Flow so với `calc_optimal_flow_seconds` | `{wl['overgeneration_wasted_credits']}` điểm | Dư `{wl['overgeneration_wasted_seconds']}s` |",
        f"| Lượt lỗi bị đốt điểm | `{wl['failed_run_wasted_credits']}` điểm | {ov['failed_runs']} lượt lỗi |",
        f"| Rủi ro phải làm lại (thiếu `SP_*_CUTOUT.png`, `AVPM` dính Bling, tràn Vùng Đen `9:16`, sai chế độ Flow) | `{wl['rework_risk_credits']}` điểm | Cần khắc phục triệt để |",
        f"| **Tổng điểm có thể thu hồi thêm** | **`{wl['total_recoverable_credits']}` điểm** | **`${wl['total_recoverable_usd']}`** |",
        "",
        f"- Tổng vi phạm hàng rào V26: **`{ca['total_violations']}`** (`{ca['hard_errors']}` lỗi cứng / `{ca['warnings']}` cảnh báo).",
    ])

    if ca["violations"]:
        lines.extend([
            "",
            "| Run ID | Ngày | Mã lỗi | Mức | Chi tiết |",
            "|---|---|---|---|---|",
        ])
        for v in ca["violations"]:
            lines.append(
                f"| `{v['run_id']}` | `{v['date']}` | `{v['code']}` | `{v['severity']}` | {v['detail']} |"
            )

    lines.extend([
        "",
        "---",
        "",
        "## 7. Khuyến Nghị Tối Ưu Hóa",
        "",
    ])
    for idx, rec_txt in enumerate(report["recommendations"], start=1):
        lines.append(f"{idx}. {rec_txt}")

    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Self-Test (20 Comprehensive Real-World Verification Cases)
# ---------------------------------------------------------------------------


def run_self_test() -> tuple[bool, list[tuple[str, bool, str]]]:
    """Chạy 20 ca kiểm thử thực tế cho báo cáo hiệu suất điểm & chi phí V26 Sovereign."""
    results: list[tuple[str, bool, str]] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        results.append((name, bool(cond), detail))

    pm = PricingModel()

    def _from_raw(raw_obj: Any, pricing_cfg: PricingModel = pm) -> dict[str, Any]:
        recs, hints = normalize_run_logs(raw_obj)
        return build_efficiency_report(recs, pricing=pricing_cfg, daily_gemini_hints=hints)

    # T01: calc_optimal_flow_seconds exact clamping, ceiling, and padding
    t01_ok = (
        calc_optimal_flow_seconds(0) == 1
        and calc_optimal_flow_seconds(-3.5) == 1
        and calc_optimal_flow_seconds(1) == 1
        and calc_optimal_flow_seconds(2.3) == 3
        and calc_optimal_flow_seconds(3.0) == 3
        and calc_optimal_flow_seconds(4.2) == 5
        and calc_optimal_flow_seconds(10) == 10
        and calc_optimal_flow_seconds(15) == 15
        and calc_optimal_flow_seconds(22) == 15
        and calc_optimal_flow_seconds(3.6, pad_seconds=0.3) == 4
        and calc_optimal_flow_seconds(3.8, pad_seconds=0.5) == 5
    )
    check("T01: calc_optimal_flow_seconds làm tròn lên, cộng đệm & kẹp chặt [1..15]s", t01_ok)

    # T02: Full 10/10 Gemini Web Pro u/0..u/9 drain before Flow -> 100% credit savings, 0 violations
    logs_t02 = [
        {
            "run_id": f"GEM-{i}",
            "date": "2026-11-28",
            "kind": "video",
            "provider": "gemini-web-pro",
            "account": f"u/{i}",
            "timeline_needed_s": 8.0,
            "actual_seconds": 10.0,
            "profile_exhausted_after": True,
            "brand": "HTPM",
            "prompt": "Chuyên gia ngồi bàn tư vấn chăm sóc sức khỏe",
        }
        for i in range(10)
    ]
    r02 = _from_raw(logs_t02)
    ov02 = r02["overall_summary"]
    d02 = r02["daily_breakdown"][0]
    check(
        "T02: Bào sạch 10/10 nick Gemini Web Pro u/0..u/9 -> tiết kiệm 200/200 điểm (100%), full_10_drained=True",
        r02["status"] == "OK"
        and ov02["naive_baseline_credits"] == 200.0
        and ov02["actual_credits_used"] == 0.0
        and ov02["total_net_credits_saved"] == 200.0
        and ov02["credit_savings_pct"] == 100.0
        and d02["gemini_u0_u9_coverage"]["full_10_drained"] is True
        and d02["gemini_u0_u9_coverage"]["profiles_exhausted_count"] == 10
        and ov02["savings_breakdown"]["accounting_check_delta"] == 0.0,
        f"saved={ov02['total_net_credits_saved']}, score={ov02['efficiency_score_0_100']}",
    )

    # T03: Google Flow calc_optimal_flow_seconds trimming (3s, 4s, 5s vs 10s naive) -> exact savings & accounting identity
    logs_t03 = [
        {
            "run_id": "FL-3S",
            "date": "2026-11-28",
            "kind": "video",
            "provider": "flow::flow-omni-1.2-flash",
            "account": "capcutvid274@gmail.com",
            "timeline_needed_s": 2.6,
            "actual_seconds": 3,
            "gemini_exhausted_count": 10,
            "videoMode": "reference",
            "reference_ids": ["CH-1"],
            "flow_video_credits_before": 100,
            "flow_image_credits_before": 30,
        },
        {
            "run_id": "FL-4S",
            "date": "2026-11-28",
            "kind": "video",
            "provider": "flow::flow-omni-1.2-flash",
            "account": "capcutvid274@gmail.com",
            "timeline_needed_s": 3.5,
            "actual_seconds": 4,
            "gemini_exhausted_count": 10,
            "videoMode": "reference",
            "reference_ids": ["CH-1"],
            "flow_video_credits_before": 94,
            "flow_image_credits_before": 30,
        },
        {
            "run_id": "FL-5S",
            "date": "2026-11-28",
            "kind": "video",
            "provider": "flow::flow-omni-1.2-flash",
            "account": "capcutvid274@gmail.com",
            "timeline_needed_s": 4.8,
            "actual_seconds": 5,
            "gemini_exhausted_count": 10,
            "videoMode": "reference",
            "reference_ids": ["CH-1"],
            "flow_video_credits_before": 86,
            "flow_image_credits_before": 30,
        },
    ]
    r03 = _from_raw(logs_t03)
    ov03 = r03["overall_summary"]
    fs03 = ov03["flow_seconds_summary"]
    # Naive: 30s * 2 = 60 credits; Actual: (3+4+5)=12s * 2 = 24 credits; Saved = 36 credits (60.0%)
    check(
        "T03: Cắt khít giây Flow (3s/4s/5s thay vì 10s) -> tiết kiệm 36/60 điểm (60%), cắt gọn 18s, delta=0",
        r03["status"] == "OK"
        and ov03["naive_baseline_credits"] == 60.0
        and ov03["actual_credits_used"] == 24.0
        and ov03["total_net_credits_saved"] == 36.0
        and ov03["credit_savings_pct"] == 60.0
        and fs03["total_flow_seconds_trimmed"] == 18.0
        and fs03["overgenerated_seconds"] == 0.0
        and ov03["savings_breakdown"]["accounting_check_delta"] == 0.0,
        f"saved={ov03['total_net_credits_saved']}, trimmed={fs03['total_flow_seconds_trimmed']}s",
    )

    # T04: Multi-day chronological aggregation (Day 1 optimal vs Day 2 mixed)
    logs_t04 = [
        {"run_id": "D2-1", "date": "2026-11-29", "kind": "video", "provider": "gemini-web-pro", "account": "u/0", "timeline_needed_s": 10},
        {"run_id": "D1-1", "date": "2026-11-28", "kind": "video", "provider": "gemini-web-pro", "account": "u/0", "timeline_needed_s": 15, "actual_seconds": 15},
        {"run_id": "D1-2", "date": "2026-11-28", "kind": "video", "provider": "google-flow-ingredients", "account": "hangndna@gmail.com", "timeline_needed_s": 4, "actual_seconds": 4, "gemini_exhausted_count": 10},
    ]
    r04 = _from_raw(logs_t04)
    # D1: 15s Gemini (naive 30, saved 30) + 4s Flow (naive 20, actual 8, saved 12) => naive 50, saved 42
    # D2: 10s Gemini (naive 20, saved 20) => Total naive 70, actual 8, saved 62
    check(
        "T04: Gom nhóm đa ngày theo thứ tự thời gian (2026-11-28 -> 2026-11-29) & cộng dồn chính xác 15s Gemini + 4s Flow",
        r04["period"]["total_days"] == 2
        and [d["date"] for d in r04["daily_breakdown"]] == ["2026-11-28", "2026-11-29"]
        and r04["daily_breakdown"][0]["credits"]["net_saved"] == 42.0
        and r04["daily_breakdown"][1]["credits"]["net_saved"] == 20.0
        and r04["overall_summary"]["total_net_credits_saved"] == 62.0
        and r04["overall_summary"]["savings_breakdown"]["accounting_check_delta"] == 0.0,
    )

    # T05: Premature Flow/Sora call while u/7..u/9 still alive -> NO_PREMATURE_FLOW_CALL & wasted credits
    logs_t05 = [
        {
            "run_id": "PRE-FLOW",
            "date": "2026-11-28",
            "kind": "video",
            "provider": "google-flow-ingredients",
            "account": "capcutvid274@gmail.com",
            "timeline_needed_s": 5,
            "actual_seconds": 5,
            "gemini_exhausted_count": 7,
            "gemini_alive_profiles": ["u/7", "u/8", "u/9"],
        },
        {
            "run_id": "PRE-SORA",
            "date": "2026-11-28",
            "kind": "video",
            "provider": "sora::sora-video",
            "account": "sora-plus",
            "timeline_needed_s": 5,
            "actual_seconds": 5,
            "gemini_exhausted_count": 8,
        },
    ]
    r05 = _from_raw(logs_t05)
    wl05 = r05["overall_summary"]["waste_and_leakage"]
    check(
        "T05: Phát hiện gọi tắt Flow & Sora khi u/7..u/9 còn lượt -> NO_PREMATURE_FLOW_CALL & tính đúng 25 điểm rò rỉ",
        r05["status"] == "VIOLATIONS_DETECTED"
        and ERR_PREMATURE_FLOW in r05["compliance_audit"]["error_codes"]
        and wl05["premature_flow_calls"] == 2
        and wl05["premature_flow_wasted_credits"] == 25.0  # Flow 5s*2=10 + Sora 5s*3=15
        and wl05["premature_flow_wasted_usd"] == 0.25,
        f"wasted={wl05['premature_flow_wasted_credits']}",
    )

    # T06: Flow over-generation leakage (needed 3.5s -> optimal 4s, but ran 10s & 15s)
    logs_t06 = [
        {
            "run_id": "OV-10",
            "date": "2026-11-28",
            "kind": "video",
            "provider": "google-flow-ingredients",
            "account": "hangndna@gmail.com",
            "timeline_needed_s": 3.5,
            "actual_seconds": 10,
            "gemini_exhausted_count": 10,
        },
        {
            "run_id": "OV-15",
            "date": "2026-11-28",
            "kind": "video",
            "provider": "google-flow-ingredients",
            "account": "hangndna@gmail.com",
            "timeline_needed_s": 3.5,
            "actual_seconds": 15,
            "gemini_exhausted_count": 10,
        },
    ]
    r06 = _from_raw(logs_t06)
    ov06 = r06["overall_summary"]
    wl06 = ov06["waste_and_leakage"]
    # Naive: 20 + 20 = 40; Actual: 20 + 30 = 50 -> net saved = -10; overgen_s = (10-4)+(15-4) = 17s -> 34 credits
    check(
        "T06: Phát hiện sinh dư giây trên Flow (10s & 15s khi cần 3.5s) -> dư 17s (34 điểm), tiết kiệm ròng -10, delta=0",
        ov06["total_net_credits_saved"] == -10.0
        and wl06["overgeneration_wasted_seconds"] == 17.0
        and wl06["overgeneration_wasted_credits"] == 34.0
        and ov06["savings_breakdown"]["over_naive_excess_credits"] == 10.0
        and ov06["savings_breakdown"]["accounting_check_delta"] == 0.0,
        f"net={ov06['total_net_credits_saved']}, overgen={wl06['overgeneration_wasted_credits']}",
    )

    # T07: Failed runs handling (Gemini failed = 0 burned & 0 fake savings; Flow failed = burned waste)
    logs_t07 = [
        {"run_id": "FAIL-GEM", "date": "2026-11-28", "kind": "video", "provider": "gemini-web-pro", "account": "u/1", "status": "failed", "timeline_needed_s": 10},
        {"run_id": "FAIL-FL", "date": "2026-11-28", "kind": "video", "provider": "google-flow-ingredients", "account": "hangndna@gmail.com", "status": "failed", "timeline_needed_s": 5, "actual_seconds": 5, "gemini_exhausted_count": 10},
        {"run_id": "OK-GEM", "date": "2026-11-28", "kind": "video", "provider": "gemini-web-pro", "account": "u/0", "status": "success", "timeline_needed_s": 10},
    ]
    r07 = _from_raw(logs_t07)
    ov07 = r07["overall_summary"]
    # Naive: 0 + 0 + 20 = 20; Actual: 0 + 10 + 0 = 10 -> Net saved = 10; failed_wasted = 10
    check(
        "T07: Xử lý lượt lỗi chuẩn xác (Gemini lỗi không cộng ảo, Flow lỗi tính 10 điểm lãng phí, delta=0)",
        ov07["failed_runs"] == 2
        and ov07["naive_baseline_credits"] == 20.0
        and ov07["actual_credits_used"] == 10.0
        and ov07["total_net_credits_saved"] == 10.0
        and ov07["waste_and_leakage"]["failed_run_wasted_credits"] == 10.0
        and ov07["savings_breakdown"]["accounting_check_delta"] == 0.0,
    )

    # T08: Image tier savings + ChatGPT HTPM project URL & deleteCurrentConversation audit
    logs_t08 = [
        {"run_id": "IMG-OK", "date": "2026-11-28", "kind": "image", "provider": "chatgpt::chatgpt-image", "project_url": CHATGPT_HTPM_PROJECT_URL, "temp_chat_deleted": True, "canvas_cleaned": True},
        {"run_id": "IMG-G2", "date": "2026-11-28", "kind": "image", "provider": "flow::flow-nano-banana-2-1"},
        {"run_id": "IMG-BAD", "date": "2026-11-28", "kind": "image", "provider": "chatgpt::chatgpt-image", "project_url": "https://chatgpt.com/g/wrong-project", "temp_chat_deleted": False, "canvas_cleaned": False},
    ]
    r08 = _from_raw(logs_t08)
    ca08 = r08["compliance_audit"]
    sb08 = r08["overall_summary"]["savings_breakdown"]
    # 2 ChatGPT images save 2*2=4 credits + 1 Gemini 2.1 saves 1 credit = 5 credits saved out of 6 naive
    check(
        "T08: Tính tiết kiệm tầng ảnh (ChatGPT HTPM + Gemini 2.1 = 5/6 điểm) & bắt lỗi sai URL/chưa xóa chat tạm HTPM",
        sb08["chatgpt_htpm_image_saved_credits"] == 4.0
        and sb08["lower_image_tier_saved_credits"] == 1.0
        and ERR_HTPM_URL in ca08["error_codes"]
        and ERR_HTPM_DELETE in ca08["error_codes"]
        and ERR_CANVAS_CLEANUP in ca08["error_codes"]
        and sb08["accounting_check_delta"] == 0.0,
    )

    # T09: Flow videoMode='frames' & >3 Ingredients detection + rework risk accounting
    logs_t09 = [
        {
            "run_id": "FL-BADMODE",
            "date": "2026-11-28",
            "kind": "video",
            "provider": "google-flow-ingredients",
            "account": "hangndna@gmail.com",
            "timeline_needed_s": 5,
            "actual_seconds": 5,
            "gemini_exhausted_count": 10,
            "videoMode": "frames",
            "reference_ids": ["A", "B", "C", "D"],
        }
    ]
    r09 = _from_raw(logs_t09)
    ca09 = r09["compliance_audit"]
    check(
        "T09: Chặn Google Flow dùng chế độ 'frames' & >3 Ingredients + hạch toán 10 điểm rủi ro làm lại",
        ERR_FLOW_MODE in ca09["error_codes"]
        and ERR_FLOW_REFS in ca09["error_codes"]
        and r09["overall_summary"]["waste_and_leakage"]["rework_risk_credits"] == 10.0,
    )

    # T10: Flow account rotation & threshold breach (<20 video or <5 image)
    logs_t10 = [
        {
            "run_id": "ROT-1",
            "date": "2026-11-28",
            "kind": "video",
            "provider": "google-flow-ingredients",
            "account": "capcutvid274@gmail.com",
            "timeline_needed_s": 5,
            "actual_seconds": 5,
            "gemini_exhausted_count": 10,
            "flow_video_credits_before": 18,
            "flow_image_credits_before": 10,
            "flow_video_credits_after": 8,
            "flow_image_credits_after": 10,
        },
        {
            "run_id": "ROT-2",
            "date": "2026-11-28",
            "kind": "video",
            "provider": "google-flow-ingredients",
            "account": "hangndna@gmail.com",
            "timeline_needed_s": 5,
            "actual_seconds": 5,
            "gemini_exhausted_count": 10,
            "flow_video_credits_before": 200,
            "flow_image_credits_before": 4,
            "flow_video_credits_after": 190,
            "flow_image_credits_after": 4,
        },
    ]
    r10 = _from_raw(logs_t10)
    check(
        "T10: Phát hiện vi phạm ngưỡng xoay nick Flow (video<20 ở capcutvid274 & image<5 ở hangndna) & gợi ý xoay nick",
        r10["compliance_audit"]["guardrail_counts"].get(ERR_FLOW_THRESHOLD) == 2
        and all(fa["rotation_recommended"] is True for fa in r10["flow_account_breakdown"]),
    )

    # T11: Dual-format 9:16 + 16:9 Ngang\ completeness & Ngang\ directory check
    logs_t11 = [
        {"run_id": "DF-1V", "date": "2026-11-28", "kind": "video", "provider": "gemini-web-pro", "account": "u/0", "scene_id": "S01", "aspect": "9:16", "dual_format_expected": True, "output_path": r"D:\XUẤT CAPCUT\HTPM\261128 HTPM cảnh một final.mp4"},
        {"run_id": "DF-1H", "date": "2026-11-28", "kind": "video", "provider": "gemini-web-pro", "account": "u/1", "scene_id": "S01", "aspect": "16:9", "dual_format_expected": True, "output_path": r"D:\XUẤT CAPCUT\HTPM\Ngang\261128 HTPM cảnh một final.mp4"},
        {"run_id": "DF-2V", "date": "2026-11-28", "kind": "video", "provider": "gemini-web-pro", "account": "u/2", "scene_id": "S02", "aspect": "9:16", "dual_format_expected": True},
        {"run_id": "DF-3H", "date": "2026-11-28", "kind": "video", "provider": "gemini-web-pro", "account": "u/3", "scene_id": "S03", "aspect": "16:9", "output_path": r"D:\XUẤT CAPCUT\HTPM\261128 HTPM sai thu muc final.mp4"},
    ]
    r11 = _from_raw(logs_t11)
    ca11 = r11["compliance_audit"]
    check(
        "T11: Kiểm định xuất kép 9:16 + 16:9 (duyệt S01 đủ cặp, cảnh báo S02 thiếu 16:9, bắt lỗi S03 thiếu thư mục Ngang\\)",
        ca11["guardrail_counts"].get(ERR_DUAL_FORMAT) == 1
        and ca11["guardrail_counts"].get(ERR_NGANG_DIR) == 1,
    )

    # T12: 5 Forbidden Black Zones 9:16 (X=54..884, Y=250..1545)
    sz_ok = validate_safe_zone_9x16([{"id": "clean", "x1": 60, "y1": 260, "x2": 870, "y2": 1530}])
    logs_t12 = [{
        "run_id": "SZ-TEST",
        "date": "2026-11-28",
        "kind": "video",
        "provider": "gemini-web-pro",
        "account": "u/0",
        "aspect": "9:16",
        "overlay_boxes": [
            {"id": "top_bad", "x1": 100, "y1": 210, "x2": 700, "y2": 320},
            {"id": "bot_bad", "x1": 100, "y1": 1460, "x2": 700, "y2": 1580},
            {"id": "left_bad", "x1": 30, "y1": 400, "x2": 500, "y2": 600},
            {"id": "right_up_bad", "x1": 500, "y1": 300, "x2": 1040, "y2": 500},
            {"id": "right_btn_bad", "x1": 200, "y1": 900, "x2": 930, "y2": 1200},
        ],
    }]
    r12 = _from_raw(logs_t12)
    check(
        "T12: Kiểm soát đủ 5 Vùng Đen Cấm 9:16 (X=54..884, Y=250..1545) — duyệt hộp sạch & bắt đủ 5 lỗi",
        len(sz_ok) == 0 and r12["compliance_audit"]["guardrail_counts"].get(ERR_SAFE_ZONE) == 5,
    )

    # T13: Real SKU cutout lock SP_*_CUTOUT.png
    logs_t13 = [
        {"run_id": "SKU-BAD", "date": "2026-11-28", "kind": "video", "provider": "google-flow-ingredients", "account": "hangndna@gmail.com", "timeline_needed_s": 4, "actual_seconds": 4, "gemini_exhausted_count": 10, "prompt": "Cận cảnh hộp sản phẩm collagen đặt trên bàn", "reference_ids": ["bg.png"]},
        {"run_id": "SKU-OK", "date": "2026-11-28", "kind": "video", "provider": "google-flow-ingredients", "account": "hangndna@gmail.com", "timeline_needed_s": 4, "actual_seconds": 4, "gemini_exhausted_count": 10, "prompt": "Cận cảnh hộp sản phẩm collagen đặt trên bàn", "reference_ids": ["SP_COLLAGEN_CUTOUT.png"]},
    ]
    r13 = _from_raw(logs_t13)
    check(
        "T13: Khóa ảnh sản phẩm thật SP_*_CUTOUT.png (bắt SKU-BAD + 8 điểm rủi ro làm lại, duyệt SKU-OK)",
        r13["compliance_audit"]["guardrail_counts"].get(ERR_SKU_MISSING) == 1
        and r13["overall_summary"]["waste_and_leakage"]["rework_risk_credits"] == 8.0,
    )

    # T14: 0% Bling rule for AVPM / An Vượng Pharma (allowed for HTPM)
    logs_t14 = [
        {"run_id": "AVPM-BAD", "date": "2026-11-28", "kind": "video", "provider": "google-flow-ingredients", "account": "hangndna@gmail.com", "brand": "AVPM", "timeline_needed_s": 5, "actual_seconds": 5, "gemini_exhausted_count": 10, "prompt": "Chị Hậu xuất hiện với chữ 3D Gold Glitter Bling lấp lánh vàng kim"},
        {"run_id": "AVPM-OK", "date": "2026-11-28", "kind": "video", "provider": "gemini-web-pro", "account": "u/0", "brand": "An Vượng Pharma", "prompt": "Chị Hậu tư vấn sản phẩm ánh sáng tự nhiên sạch sẽ"},
        {"run_id": "HTPM-OK", "date": "2026-11-28", "kind": "video", "provider": "gemini-web-pro", "account": "u/1", "brand": "HTPM", "prompt": "End-card chữ 3D Gold Glitter Bling sang trọng"},
    ]
    r14 = _from_raw(logs_t14)
    check(
        "T14: Luật 0% Bling cho AVPM/An Vượng Pharma (chặn AVPM-BAD + 10 điểm rủi ro, duyệt AVPM-OK & HTPM-OK)",
        r14["compliance_audit"]["guardrail_counts"].get(ERR_AVPM_BLING) == 1
        and r14["overall_summary"]["waste_and_leakage"]["rework_risk_credits"] == 10.0,
    )

    # T15: Final filename standard <YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4
    fn_ok, _ = validate_final_filename("261128 HTPM 5 sản phẩm tuổi 25 final.mp4")
    fn_caps, _ = validate_final_filename("HTPM_5_SAN_PHAM_FINAL.mp4")
    fn_date, _ = validate_final_filename("261335 HTPM sai ngày tháng final.mp4")
    logs_t15 = [
        {"run_id": "FN-OK", "date": "2026-11-28", "kind": "video", "provider": "gemini-web-pro", "account": "u/0", "output_filename": "261128 AVPM bổ sung nội tiết tố nữ final.mp4", "horizontal_output_path": r"Z:\AVPM\Ngang\261128 AVPM bổ sung nội tiết tố nữ final.mp4"},
        {"run_id": "FN-BAD", "date": "2026-11-28", "kind": "video", "provider": "gemini-web-pro", "account": "u/1", "output_filename": "AVPM_NOI_TIET_FINAL.mp4"},
    ]
    r15 = _from_raw(logs_t15)
    check(
        "T15: Chuẩn tên '<YYMMDD> <Thương hiệu> <tên tiếng Việt> final.mp4' & chặn IN_HOA_GACH_DUOI / ngày sai",
        fn_ok is True
        and fn_caps is False
        and fn_date is False
        and r15["compliance_audit"]["guardrail_counts"].get(ERR_FILENAME) == 1,
    )

    # T16: Brave :9333 createBackgroundPage tab pool telemetry check
    logs_t16 = [
        {"run_id": "TAB-OK", "date": "2026-11-28", "kind": "video", "provider": "gemini-web-pro", "account": "u/0", "tab_method": "createBackgroundPage", "parallel_tabs": 4, "mouse_steal_pct": 0},
        {"run_id": "TAB-BAD", "date": "2026-11-28", "kind": "video", "provider": "gemini-web-pro", "account": "u/1", "tab_method": "foregroundWindow", "parallel_tabs": 7, "mouse_steal_pct": 15},
    ]
    r16 = _from_raw(logs_t16)
    check(
        "T16: Kiểm định tab ngầm Brave :9333 createBackgroundPage (2..5 tab, 0% cướp chuột) — bắt đủ 3 lỗi ở TAB-BAD",
        r16["compliance_audit"]["guardrail_counts"].get(ERR_TAB_POLICY) == 3,
    )

    # T17: Custom pricing overrides (USD & VND conversion)
    raw_t17 = {
        "pricing": {
            "flow_credits_per_second": 2.5,
            "usd_per_credit": 0.02,
            "vnd_per_usd": 25000.0,
        },
        "runs": [
            {"run_id": "PR-1", "date": "2026-11-28", "kind": "video", "provider": "gemini-web-pro", "account": "u/0", "timeline_needed_s": 10},
        ],
    }
    pm17 = parse_pricing_overrides(raw_t17)
    r17 = _from_raw(raw_t17, pricing_cfg=pm17)
    # 10s * 2.5 = 25 credits -> $0.50 -> 12,500 VND
    check(
        "T17: Ghi đè đơn giá tùy chỉnh (2.5 điểm/s, $0.02/điểm, 25.000đ/USD) -> 25 điểm = $0.5 = 12.500 đ",
        r17["overall_summary"]["total_net_credits_saved"] == 25.0
        and r17["overall_summary"]["cost_usd"]["total_saved"] == 0.5
        and r17["overall_summary"]["cost_vnd"]["total_saved"] == 12500.0,
    )

    # T18: Markdown report rendering completeness (Vietnamese sections, all 10 u/0..u/9 rows, UTF-8 NFC)
    md18 = render_markdown_report(r02)
    check(
        "T18: Xuất báo cáo Markdown tiếng Việt đầy đủ 7 mục & đủ 10 dòng hồ sơ Gemini u/0..u/9",
        "# Báo Cáo Hiệu Suất Tiết Kiệm Điểm & Chi Phí Tạo AI Hằng Ngày" in md18
        and "## 2. Thống Kê Theo Từng Ngày" in md18
        and "## 3. Bản Đồ Khai Thác 10 Tài Khoản `Gemini Web Pro u/0..u/9`" in md18
        and all(f"| `{pid}` |" in md18 for pid in GEMINI_PROFILE_IDS)
        and "200.0" in md18,
    )

    # T19: End-to-end CLI main() with --run-logs-json, --out-report-md, --out-summary-json, --strict-compliance
    cli_ok = False
    with TemporaryDirectory() as tmpd:
        tmp = Path(tmpd)
        in_ok = tmp / "logs_clean.json"
        out_md = tmp / "daily_report.md"
        out_json = tmp / "daily_summary.json"
        in_ok.write_text(json.dumps({"runs": logs_t02 + logs_t03}, ensure_ascii=False), encoding="utf-8")

        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            rc_clean = main([
                "--run-logs-json", str(in_ok),
                "--out-report-md", str(out_md),
                "--out-summary-json", str(out_json),
                "--strict-compliance",
            ])

        loaded_summary = json.loads(out_json.read_text(encoding="utf-8"))
        loaded_md = out_md.read_text(encoding="utf-8")

        in_bad = tmp / "logs_bad.json"
        in_bad.write_text(json.dumps(logs_t05, ensure_ascii=False), encoding="utf-8")
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            rc_strict_fail = main([
                "--run-logs-json", str(in_bad),
                "--strict-compliance",
            ])
            rc_missing = main(["--run-logs-json", str(tmp / "not_found.json")])

        cli_ok = (
            rc_clean == EXIT_OK
            and loaded_summary["overall_summary"]["total_net_credits_saved"] == 236.0
            and loaded_summary["overall_summary"]["savings_breakdown"]["accounting_check_delta"] == 0.0
            and "Báo Cáo Hiệu Suất" in loaded_md
            and rc_strict_fail == EXIT_COMPLIANCE_VIOLATION
            and rc_missing == EXIT_INPUT_ERROR
        )
    check("T19: CLI main() end-to-end (--run-logs-json, --out-report-md, --out-summary-json, --strict-compliance & exit 1/2)", cli_ok)

    # T20: Unicode NFC normalization preserves Vietnamese diacritics cleanly
    nfd_brand = "Ha\u0306\u0300ng Thu Pharma"
    nfd_file = "261128 HTPM 5 sa\u0309n pha\u0302\u0309m tuo\u0302\u0309i 25 final.mp4"
    recs20, _ = normalize_run_logs([{
        "run_id": "VN-NFC",
        "date": "261128",
        "kind": "video",
        "provider": "gemini-web-pro",
        "account": "u/0",
        "brand": nfd_brand,
        "output_filename": nfd_file,
    }])
    r20 = build_efficiency_report(recs20, pricing=pm)
    check(
        "T20: Chuẩn hóa Unicode NFC giữ trọn 100% dấu tiếng Việt & chuyển ngày YYMMDD -> 2026-11-28",
        recs20[0].brand == normalize("NFC", nfd_brand)
        and recs20[0].date == "2026-11-28"
        and r20["status"] == "OK"
        and normalize("NFC", nfd_brand) in r20["brand_breakdown"],
    )

    all_passed = all(ok for _, ok, _ in results)
    return all_passed, results


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "V26 Sovereign Daily Generation Cost & Credit Efficiency Report — Thống kê hiệu suất tiết kiệm điểm "
            "hằng ngày nhờ bào sạch 10 nick Gemini Web Pro u/0..u/9 trước khi sang Google Flow và cắt khít giây "
            "calc_optimal_flow_seconds, kèm kiểm toán tuân thủ toàn hệ thống."
        ),
    )
    parser.add_argument(
        "--run-logs-json",
        type=str,
        default=None,
        help="Đường dẫn file JSON nhật ký chạy tạo ảnh/video AI hằng ngày.",
    )
    parser.add_argument(
        "--out-report-md",
        type=str,
        default=None,
        help="Đường dẫn xuất báo cáo chi tiết định dạng Markdown (.md).",
    )
    parser.add_argument(
        "--out-summary-json",
        type=str,
        default=None,
        help="Đường dẫn xuất bảng tổng hợp KPI & kiểm toán dạng JSON (.json).",
    )
    parser.add_argument(
        "--date",
        type=str,
        default=None,
        help="Tùy chọn lọc riêng 1 ngày cụ thể (YYYY-MM-DD hoặc YYMMDD).",
    )
    parser.add_argument(
        "--flow-credit-rate-per-sec",
        type=float,
        default=DEFAULT_FLOW_CREDITS_PER_SECOND,
        help=f"Đơn giá điểm Google Flow mỗi giây video (mặc định: {DEFAULT_FLOW_CREDITS_PER_SECOND}).",
    )
    parser.add_argument(
        "--default-naive-seconds",
        type=int,
        default=DEFAULT_NAIVE_VIDEO_SECONDS,
        help=f"Thời lượng baseline Naive nếu không cắt giây (mặc định: {DEFAULT_NAIVE_VIDEO_SECONDS}s).",
    )
    parser.add_argument(
        "--usd-per-credit",
        type=float,
        default=DEFAULT_USD_PER_CREDIT,
        help=f"Giá trị quy đổi USD/điểm tín dụng (mặc định: {DEFAULT_USD_PER_CREDIT}).",
    )
    parser.add_argument(
        "--vnd-per-usd",
        type=float,
        default=DEFAULT_VND_PER_USD,
        help=f"Tỷ giá quy đổi VNĐ/USD (mặc định: {DEFAULT_VND_PER_USD}).",
    )
    parser.add_argument(
        "--strict-compliance",
        action="store_true",
        help="Trả mã thoát 2 nếu phát hiện bất kỳ lỗi tuân thủ hàng rào V26 nào trong nhật ký.",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Chạy bộ 20 ca kiểm thử thực tế V26, in SELF_TEST_OK và trả exit 0.",
    )
    return parser


def _load_json_file(path_str: str, label: str) -> Any:
    p = Path(path_str)
    if not p.is_file():
        raise ReportInputError(f"Không tìm thấy tệp {label}: {p}")
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except Exception as exc:
        raise ReportInputError(f"Lỗi giải mã JSON ở {label} ({p}): {exc}") from exc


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

    if not args.run_logs_json:
        print("ERROR: --run-logs-json là bắt buộc (trừ khi dùng --self-test).", file=sys.stderr)
        return EXIT_INPUT_ERROR

    try:
        if args.flow_credit_rate_per_sec < 0 or args.usd_per_credit < 0 or args.vnd_per_usd <= 0:
            raise ReportInputError("Tham số đơn giá không hợp lệ (không được âm).")
        if args.default_naive_seconds < 1 or args.default_naive_seconds > FLOW_MAX_DURATION_S:
            raise ReportInputError(
                f"--default-naive-seconds phải trong dải [1..{FLOW_MAX_DURATION_S}]."
            )

        raw_logs = _load_json_file(args.run_logs_json, "--run-logs-json")
        cli_pricing = PricingModel(
            flow_credits_per_second=args.flow_credit_rate_per_sec,
            default_naive_video_seconds=args.default_naive_seconds,
            usd_per_credit=args.usd_per_credit,
            vnd_per_usd=args.vnd_per_usd,
        )
        pricing = parse_pricing_overrides(raw_logs, cli_pricing=cli_pricing)
        records, daily_hints = normalize_run_logs(raw_logs)
        report = build_efficiency_report(
            records=records,
            pricing=pricing,
            daily_gemini_hints=daily_hints,
            filter_date=args.date,
        )
        markdown_text = render_markdown_report(report)
    except ReportInputError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return EXIT_INPUT_ERROR

    if args.out_summary_json:
        out_json_path = Path(args.out_summary_json)
        out_json_path.parent.mkdir(parents=True, exist_ok=True)
        out_json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    if args.out_report_md:
        out_md_path = Path(args.out_report_md)
        out_md_path.parent.mkdir(parents=True, exist_ok=True)
        out_md_path.write_text(markdown_text, encoding="utf-8")

    print(json.dumps(report["overall_summary"], ensure_ascii=False, indent=2))

    if args.strict_compliance and report["compliance_audit"]["hard_errors"] > 0:
        for v in report["compliance_audit"]["violations"]:
            if v["severity"] == "ERROR":
                print(f"VIOLATION [{v['run_id']}][{v['code']}]: {v['detail']}", file=sys.stderr)
        return EXIT_COMPLIANCE_VIOLATION

    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
