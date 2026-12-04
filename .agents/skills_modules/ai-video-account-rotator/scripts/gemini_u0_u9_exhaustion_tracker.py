#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gemini_u0_u9_exhaustion_tracker.py — Sổ Cái V16 Khóa Thép Gemini Web Pro (u/0..u/9) → Flow → Muse.

Quy chuẩn thép V16 Tối Thượng cho kỹ năng `ai-video-account-rotator`:
1. Theo dõi đủ 10/10 hồ sơ Gemini Web Pro (`u/0 .. u/9`) trong một Sổ Cái (Ledger) thống nhất.
2. **Cổng Chặn Tuyệt Đối (`NO_PREMATURE_FLOW_CALL`, `exit 2`)**:
   - Chỉ cần BẤT KỲ tài khoản nào trong `u/0..u/9` vẫn chưa báo hết lượt (`exhausted: False`),
     tuyệt đối chặn `exit 2` mọi yêu cầu nhảy cóc gọi thẳng `flow-driver.js`, Google Flow, Sora hay Muse.
   - Hồ sơ nào thiếu trong ledger đầu vào tự động được khởi tạo ở trạng thái chưa xác nhận cạn
     (`exhausted: False`, `status: "unverified_alive"`) để không thể lọt lưới bỏ sót `u/8, u/9`.
3. **Điều Phối Song Song `2–5` Tab Ngầm `createBackgroundPage` (`0%` cướp chuột, Brave `:9333`)**:
   - Tự động phân bổ cảnh quay qua `2–5` tab ngầm `createBackgroundPage` (`background=True`,
     `bringToFront=False`, `mouse_steal_pct=0`) trên các profile `u/0..u/9` còn sống.
   - Gemini Web Pro hỗ trợ `10s` / `15s` (nếu `--clip-duration 5` được yêu cầu khi đang ở tầng Gemini,
     tự động quy đổi lên `10s` và lưu nguyên `requested_duration_s: 5`).
4. **Mở Khóa Tầng 2 Google Flow (`10/10` Gemini `exhausted: true`) → Tầng 3 Muse**:
   - Loại vĩnh viễn tài khoản `capcut274` / `capcutvid274` khỏi vòng xoay Flow.
   - Tự động đổi nick Flow ngay khi `video_credits < 20` hoặc `image_credits < 5`.
   - Khóa cứng chế độ `Thành phần` (`videoMode: "reference"`, tối đa `3` `@[node:...]` Ingredients)
     và tách 2 lượt độc lập `9:16` (gốc) + `16:9` (`Ngang\\`).
   - Khi mọi nick Flow hợp lệ đều cạn dưới ngưỡng -> tự động chuyển dự phòng tầng 3 `Muse`
     (`muse::muse-video`, giữ nguyên `referenceNodeIds` `<= 3`).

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
            _stream.reconfigure(encoding="utf-8", errors=_stream.errors)
        except Exception:
            pass

# ---------------------------------------------------------------------------
# Constants — V16 Iron-Lock Rules
# ---------------------------------------------------------------------------

SCHEMA_VERSION = "ai-video-account-rotator/v16-exhaustion-tracker@1"

EXIT_OK = 0
EXIT_INPUT_ERROR = 1
EXIT_BLOCKED_PREMATURE_FLOW = 2
BLOCK_CODE_PREMATURE_FLOW = "NO_PREMATURE_FLOW_CALL"

VN_TZ = timezone(timedelta(hours=7))

BRAVE_CDP_PORT = 9333
BRAVE_CDP_ENDPOINT = f"http://127.0.0.1:{BRAVE_CDP_PORT}"
TAB_OPEN_METHOD = "createBackgroundPage"

GEMINI_PROFILE_IDS: tuple[str, ...] = tuple(f"u/{idx}" for idx in range(10))
GEMINI_SUPPORTED_DURATIONS: tuple[int, ...] = (10, 15)
CLIP_DURATION_CHOICES: tuple[int, ...] = (10, 15, 5)

MIN_PARALLEL_TABS = 2
MAX_PARALLEL_TABS = 5
DEFAULT_PARALLEL_TABS = 4

FLOW_MAX_PARALLEL_TABS = 4
FLOW_MIN_VIDEO_CREDITS = 20
FLOW_MIN_IMAGE_CREDITS = 5
DEFAULT_FLOW_VIDEO_COST = 10
MAX_FLOW_INGREDIENTS = 3
FORCED_FLOW_VIDEO_MODE = "reference"
FORCED_FLOW_VIDEO_MODE_LABEL = "Thành phần"

DEFAULT_MUSE_ACCOUNT = "muse-default"

EXCLUDED_FLOW_ACCOUNT_RE = re.compile(r"capcut(?:vid)?274", re.IGNORECASE)
GEMINI_ID_RE = re.compile(r"^(?:gemini[-_/]*)?(?:https?://gemini\.google\.com/)?(?:u/)?([0-9])(?:/.*)?$", re.IGNORECASE)
PREMATURE_TARGET_RE = re.compile(
    r"(?:flow[-_]?driver(?:\.js)?|google[-_\s]?flow|flow::|^flow$|flow[-_]omni|"
    r"muse::|^muse$|sora::|^sora$)",
    re.IGNORECASE,
)
NODE_MENTION_RE = re.compile(r"^@\[node:([^\]]+)\]$", re.IGNORECASE)
SHORT_NODE_RE = re.compile(r"^@?node:([A-Za-z0-9_.-]+)$", re.IGNORECASE)
SKU_REF_RE = re.compile(r"(?:SP_[A-Z0-9][A-Z0-9_-]*_CUTOUT|SKU_REF)", re.IGNORECASE)

DEFAULT_FLOW_POOL_SEED: tuple[dict[str, Any], ...] = (
    {
        "email": "capcut274@gmail.com",
        "video_credits": 0,
        "image_credits": 0,
        "exhausted": True,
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


class TrackerInputError(ValueError):
    """Lỗi dữ liệu đầu vào hoặc tham số không hợp lệ."""


# ---------------------------------------------------------------------------
# Data Models
# ---------------------------------------------------------------------------


@dataclass
class GeminiProfileState:
    """Trạng thái 1 tài khoản Gemini Web Pro trong dàn u/0..u/9."""

    account_id: str
    prefix: str
    email: str = ""
    exhausted: bool = False
    remaining_videos: int | None = None
    videos_generated: int = 0
    exhausted_reason: str = ""
    exhausted_at: str = ""
    present_in_ledger: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "account_id": self.account_id,
            "prefix": self.prefix,
            "email": self.email,
            "exhausted": self.exhausted,
            "remaining_videos": self.remaining_videos,
            "videos_generated": self.videos_generated,
            "exhausted_reason": self.exhausted_reason,
            "exhausted_at": self.exhausted_at,
            "present_in_ledger": self.present_in_ledger,
            "videos_url": f"https://gemini.google.com/{self.prefix}videos",
        }


@dataclass
class FlowAccountState:
    """Trạng thái 1 tài khoản Google Flow ở tầng dự phòng 2."""

    email: str
    video_credits: int
    image_credits: int
    exhausted: bool = False
    disabled: bool = False
    cost_per_video: int = DEFAULT_FLOW_VIDEO_COST
    permanently_excluded: bool = False
    exclusion_reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "email": self.email,
            "video_credits": self.video_credits,
            "image_credits": self.image_credits,
            "exhausted": self.exhausted,
            "disabled": self.disabled,
            "cost_per_video": self.cost_per_video,
            "permanently_excluded": self.permanently_excluded,
            "exclusion_reason": self.exclusion_reason,
        }


@dataclass
class NormalizedLedger:
    """Sổ cái chuẩn hóa cho cả 3 tầng Gemini Web Pro -> Google Flow -> Muse."""

    gemini_accounts: list[GeminiProfileState]
    flow_accounts: list[FlowAccountState]
    muse_account: str = DEFAULT_MUSE_ACCOUNT
    shots: list[dict[str, Any]] = field(default_factory=list)
    request_meta: dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Normalization & Helper Functions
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


def normalize_gemini_profile_id(raw: Any) -> str | None:
    """Chuẩn hóa định danh hồ sơ Gemini Web Pro về dạng chuẩn `u/0` .. `u/9`."""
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


def is_excluded_capcut274(account_label: Any) -> bool:
    """Trả về True nếu tài khoản thuộc nhóm `capcut274` / `capcutvid274` cần loại vĩnh viễn."""
    s = _nfc(str(account_label)) if account_label is not None else ""
    return bool(s and EXCLUDED_FLOW_ACCOUNT_RE.search(s))


def validate_parallel_tabs(parallel_tabs: int) -> int:
    """Kiểm tra chặt số tab ngầm `createBackgroundPage` phải nằm trong `[2..5]`."""
    if isinstance(parallel_tabs, bool) or not isinstance(parallel_tabs, int):
        raise TrackerInputError("parallel_tabs phải là số nguyên trong khoảng 2..5.")
    if parallel_tabs < MIN_PARALLEL_TABS or parallel_tabs > MAX_PARALLEL_TABS:
        raise TrackerInputError(
            f"parallel_tabs={parallel_tabs} ngoài phạm vi khóa cứng [{MIN_PARALLEL_TABS}..{MAX_PARALLEL_TABS}]."
        )
    return parallel_tabs


def validate_clip_duration(clip_duration: int) -> int:
    """Kiểm tra thời lượng yêu cầu thuộc tập `{10, 15, 5}`."""
    if isinstance(clip_duration, bool) or not isinstance(clip_duration, int):
        raise TrackerInputError("clip_duration phải là số nguyên thuộc {10, 15, 5}.")
    if clip_duration not in CLIP_DURATION_CHOICES:
        raise TrackerInputError(
            f"clip_duration={clip_duration} không hợp lệ; chỉ chấp nhận {CLIP_DURATION_CHOICES}."
        )
    return clip_duration


def resolve_gemini_duration(requested_duration_s: int) -> tuple[int, str | None]:
    """Quy đổi thời lượng về bậc hỗ trợ của Gemini Web Pro (`10s` hoặc `15s`)."""
    if requested_duration_s >= 12:
        return 15, None
    if requested_duration_s == 10:
        return 10, None
    return (
        10,
        f"Gemini Web Pro hỗ trợ 10s/15s -> tự quy đổi requested={requested_duration_s}s lên 10s.",
    )


def sanitize_flow_ingredients(raw_refs: Any) -> dict[str, Any]:
    """Khử trùng và kẹp cứng tối đa 3 `@mention` Ingredients cho chế độ Thành phần."""
    if not isinstance(raw_refs, list):
        items = []
    else:
        items = raw_refs

    deduped: list[str] = []
    seen_lower: set[str] = set()
    duplicates_removed: list[str] = []

    for entry in items:
        s = _nfc(str(entry)) if entry is not None else ""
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
        if key in seen_lower:
            duplicates_removed.append(s)
            continue
        seen_lower.add(key)
        deduped.append(s)

    dropped: list[str] = []
    if len(deduped) > MAX_FLOW_INGREDIENTS:
        # Ưu tiên giữ các SKU_REF / SP_*_CUTOUT nếu tổng số vượt 3
        sku_items = [x for x in deduped if SKU_REF_RE.search(x)]
        non_sku = [x for x in deduped if not SKU_REF_RE.search(x)]
        ordered_priority = non_sku[: max(0, MAX_FLOW_INGREDIENTS - len(sku_items))] + sku_items
        kept = [x for x in deduped if x in set(ordered_priority)][:MAX_FLOW_INGREDIENTS]
        kept_set = set(kept)
        dropped = [x for x in deduped if x not in kept_set]
        deduped = kept

    return {
        "ingredients": deduped,
        "mention_tags": [f"@[node:{x}]" for x in deduped],
        "duplicates_removed": duplicates_removed,
        "dropped_excess_ingredients": dropped,
    }


def _extract_gemini_list(raw: Any) -> list[Any]:
    if isinstance(raw, list):
        return raw
    if not isinstance(raw, dict):
        return []
    for key in ("gemini_accounts", "gemini_web_pro", "gemini_web", "gemini"):
        val = raw.get(key)
        if isinstance(val, list):
            return val
        if isinstance(val, dict) and isinstance(val.get("accounts"), list):
            return val["accounts"]
    accounts_section = raw.get("accounts")
    if isinstance(accounts_section, list):
        return accounts_section
    if isinstance(accounts_section, dict):
        for key in ("gemini_web_pro", "gemini_web", "gemini"):
            val = accounts_section.get(key)
            if isinstance(val, list):
                return val
    return []


def _extract_flow_list(raw: Any) -> list[Any]:
    if not isinstance(raw, dict):
        return []
    for key in ("flow_accounts", "google_flow", "flow"):
        val = raw.get(key)
        if isinstance(val, list):
            return val
        if isinstance(val, dict) and isinstance(val.get("accounts"), list):
            return val["accounts"]
    accounts_section = raw.get("accounts")
    if isinstance(accounts_section, dict):
        for key in ("google_flow", "flow_accounts", "flow"):
            val = accounts_section.get(key)
            if isinstance(val, list):
                return val
    return []


def _parse_gemini_entry(item: Any) -> GeminiProfileState | None:
    if isinstance(item, str):
        pid = normalize_gemini_profile_id(item)
        if not pid:
            return None
        return GeminiProfileState(
            account_id=pid,
            prefix=f"{pid}/",
            exhausted=False,
            present_in_ledger=True,
        )
    if not isinstance(item, dict):
        return None
    raw_id = item.get("account_id") or item.get("id") or item.get("prefix") or item.get("profile") or item.get("account")
    pid = normalize_gemini_profile_id(raw_id)
    if not pid:
        return None

    rem_val = None
    for k in ("remaining_videos", "remaining", "quota", "credits", "remaining_quota"):
        if k in item and item[k] is not None:
            rem_val = _to_int_or_none(item[k])
            if rem_val is not None:
                rem_val = max(0, rem_val)
                break

    if "exhausted" in item and isinstance(item["exhausted"], bool):
        is_exh = item["exhausted"]
    else:
        status_str = _nfc(str(item.get("status", ""))).casefold()
        is_exh = status_str in {"exhausted", "empty", "depleted", "out_of_quota"} or (
            rem_val is not None and rem_val <= 0
        )

    if is_exh and rem_val is None:
        rem_val = 0

    return GeminiProfileState(
        account_id=pid,
        prefix=f"{pid}/",
        email=_nfc(item.get("email", "")),
        exhausted=is_exh,
        remaining_videos=rem_val,
        videos_generated=max(0, _to_int_or_none(item.get("videos_generated")) or 0),
        exhausted_reason=_nfc(item.get("exhausted_reason") or item.get("lastQuotaReason") or ""),
        exhausted_at=_nfc(item.get("exhausted_at", "")),
        present_in_ledger=True,
    )


def _parse_flow_entry(item: Any) -> FlowAccountState | None:
    if isinstance(item, str):
        email = _nfc(item)
        if not email:
            return None
        excluded = is_excluded_capcut274(email)
        return FlowAccountState(
            email=email,
            video_credits=0 if excluded else 1000,
            image_credits=0 if excluded else 100,
            exhausted=excluded,
            permanently_excluded=excluded,
            exclusion_reason="AUTO_EXCLUDED_CAPCUT274" if excluded else "",
        )
    if not isinstance(item, dict):
        return None
    email = _nfc(item.get("email") or item.get("id") or item.get("account") or item.get("name"))
    if not email:
        return None

    excluded = is_excluded_capcut274(email) or is_excluded_capcut274(item.get("id")) or is_excluded_capcut274(item.get("name"))
    generic = _to_int_or_none(item.get("credits"))
    v_cred = None
    for k in ("video_credits", "video", "video_quota", "credits_video", "videoCredits"):
        if k in item and item[k] is not None:
            v_cred = _to_int_or_none(item[k])
            if v_cred is not None:
                break
    if v_cred is None:
        v_cred = generic if generic is not None else (0 if excluded else 0)

    i_cred = None
    for k in ("image_credits", "image", "image_quota", "credits_image", "imageCredits"):
        if k in item and item[k] is not None:
            i_cred = _to_int_or_none(item[k])
            if i_cred is not None:
                break
    if i_cred is None:
        i_cred = generic if generic is not None else (0 if excluded else 0)

    cost = max(1, _to_int_or_none(item.get("cost_per_video") or item.get("cost_per_scene") or item.get("video_cost")) or DEFAULT_FLOW_VIDEO_COST)
    explicit_exh = bool(item.get("exhausted", False))
    disabled = bool(item.get("disabled", False))
    excl_reason = "AUTO_EXCLUDED_CAPCUT274" if excluded else ""

    return FlowAccountState(
        email=email,
        video_credits=max(0, v_cred),
        image_credits=max(0, i_cred),
        exhausted=explicit_exh or excluded,
        disabled=disabled,
        cost_per_video=cost,
        permanently_excluded=excluded,
        exclusion_reason=excl_reason,
    )


def normalize_ledger(raw_ledger: Any = None) -> NormalizedLedger:
    """Chuẩn hóa Sổ Cái đầu vào; bảo đảm luôn đủ 10/10 hồ sơ `u/0..u/9` và danh sách Flow/Muse."""
    if raw_ledger is None:
        raw_obj: Any = {}
    elif isinstance(raw_ledger, (dict, list)):
        raw_obj = raw_ledger
    else:
        raise TrackerInputError("Sổ cái JSON phải là object hoặc array.")

    # Khởi tạo đủ 10/10 nick Gemini u/0..u/9; nick nào thiếu trong input mặc định alive để chặn nhảy cóc
    slot_map: dict[str, GeminiProfileState] = {
        pid: GeminiProfileState(
            account_id=pid,
            prefix=f"{pid}/",
            exhausted=False,
            remaining_videos=None,
            exhausted_reason="unverified_missing_from_ledger",
            present_in_ledger=False,
        )
        for pid in GEMINI_PROFILE_IDS
    }

    for entry in _extract_gemini_list(raw_obj):
        parsed = _parse_gemini_entry(entry)
        if parsed and parsed.account_id in slot_map:
            slot_map[parsed.account_id] = parsed

    gemini_accounts = [slot_map[pid] for pid in GEMINI_PROFILE_IDS]

    raw_flow = _extract_flow_list(raw_obj)
    if not raw_flow:
        raw_flow = [dict(x) for x in DEFAULT_FLOW_POOL_SEED]

    flow_accounts: list[FlowAccountState] = []
    for entry in raw_flow:
        parsed_f = _parse_flow_entry(entry)
        if parsed_f is not None:
            flow_accounts.append(parsed_f)

    muse_acc = DEFAULT_MUSE_ACCOUNT
    shots_list: list[dict[str, Any]] = []
    req_meta: dict[str, Any] = {}

    if isinstance(raw_obj, dict):
        muse_raw = raw_obj.get("muse_account") or raw_obj.get("muse")
        if isinstance(muse_raw, str) and _nfc(muse_raw):
            muse_acc = _nfc(muse_raw)
        elif isinstance(muse_raw, dict):
            muse_acc = _nfc(muse_raw.get("account") or muse_raw.get("id") or DEFAULT_MUSE_ACCOUNT) or DEFAULT_MUSE_ACCOUNT

        raw_shots = raw_obj.get("shots") or raw_obj.get("scenes")
        if isinstance(raw_shots, list):
            shots_list = [dict(s) for s in raw_shots if isinstance(s, dict)]

        req_keys = (
            "requested_provider",
            "target_provider",
            "provider",
            "target_driver",
            "requested_driver",
            "driver",
            "callee",
            "command",
            "force_flow",
            "skip_gemini",
            "bypass_gemini",
            "jump_to_flow",
            "requested_tier",
        )
        for k in req_keys:
            if k in raw_obj:
                req_meta[k] = raw_obj[k]
        for nested_key in ("request", "dispatch_request", "options"):
            nested = raw_obj.get(nested_key)
            if isinstance(nested, dict):
                for k in req_keys:
                    if k in nested and k not in req_meta:
                        req_meta[k] = nested[k]

    return NormalizedLedger(
        gemini_accounts=gemini_accounts,
        flow_accounts=flow_accounts,
        muse_account=muse_acc,
        shots=shots_list,
        request_meta=req_meta,
    )


def mark_gemini_account_exhausted(
    ledger: NormalizedLedger,
    account_id: str,
    reason: str = "GEMINI_QUOTA_EXHAUSTED",
) -> GeminiProfileState:
    """Đánh dấu 1 hồ sơ trong `u/0..u/9` đã hết lượt tạo video (`exhausted = True`)."""
    pid = normalize_gemini_profile_id(account_id)
    if not pid:
        raise TrackerInputError(f"Mã hồ sơ Gemini không hợp lệ: {account_id!r}")
    for acc in ledger.gemini_accounts:
        if acc.account_id == pid:
            acc.exhausted = True
            acc.remaining_videos = 0
            acc.exhausted_reason = _nfc(reason) or "GEMINI_QUOTA_EXHAUSTED"
            acc.exhausted_at = _now_iso_vn()
            acc.present_in_ledger = True
            return acc
    raise TrackerInputError(f"Không tìm thấy hồ sơ {pid} trong sổ cái.")


def summarize_gemini_pool(ledger: NormalizedLedger) -> dict[str, Any]:
    """Tổng hợp trạng thái 10/10 hồ sơ `u/0..u/9`."""
    alive = [a for a in ledger.gemini_accounts if not a.exhausted]
    exhausted = [a for a in ledger.gemini_accounts if a.exhausted]
    all_10_exhausted = (len(exhausted) == len(GEMINI_PROFILE_IDS)) and (len(alive) == 0)
    return {
        "total_profiles": len(GEMINI_PROFILE_IDS),
        "exhausted_count": len(exhausted),
        "alive_count": len(alive),
        "alive_profiles": [a.account_id for a in alive],
        "exhausted_profiles": [a.account_id for a in exhausted],
        "all_10_exhausted": all_10_exhausted,
        "flow_unlocked": all_10_exhausted,
        "accounts": [a.to_dict() for a in ledger.gemini_accounts],
    }


def detect_premature_flow_request(
    ledger: NormalizedLedger,
    target_provider: str = "auto",
    target_driver: str = "",
    force_flow: bool = False,
) -> tuple[bool, str]:
    """Phát hiện mọi yêu cầu nhảy cóc sang `flow-driver.js` / Google Flow / Sora / Muse."""
    if force_flow:
        return True, "force_flow=True"

    meta = ledger.request_meta
    for flag in ("force_flow", "skip_gemini", "bypass_gemini", "jump_to_flow"):
        if meta.get(flag) is True:
            return True, f"{flag}=True"

    req_tier = _to_int_or_none(meta.get("requested_tier"))
    if req_tier is not None and req_tier >= 2:
        return True, f"requested_tier={req_tier}"

    candidates: list[str] = [target_provider, target_driver]
    for key in (
        "requested_provider",
        "target_provider",
        "provider",
        "target_driver",
        "requested_driver",
        "driver",
        "callee",
        "command",
    ):
        val = meta.get(key)
        if isinstance(val, str) and val.strip():
            candidates.append(val)

    for raw_val in candidates:
        s = _nfc(raw_val)
        if not s or s.casefold() in {"auto", "gemini", "gemini-web", "gemini-web-pro", "gemini::gemini-video"}:
            continue
        if PREMATURE_TARGET_RE.search(s):
            return True, s

    return False, ""


def evaluate_flow_account(acc: FlowAccountState) -> tuple[bool, str]:
    """Kiểm tra 1 nick Google Flow: loại `capcut274` và đổi nick khi `video < 20` hoặc `image < 5`."""
    if acc.permanently_excluded or is_excluded_capcut274(acc.email):
        return False, "AUTO_EXCLUDED_CAPCUT274"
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


def audit_flow_pool(flow_accounts: list[FlowAccountState]) -> dict[str, Any]:
    """Phân loại toàn bộ nick Google Flow: loại vĩnh viễn `capcut274`, nick dưới ngưỡng, và nick hợp lệ."""
    excluded_capcut: list[dict[str, Any]] = []
    below_threshold: list[dict[str, Any]] = []
    eligible: list[FlowAccountState] = []

    for acc in flow_accounts:
        ok, reason = evaluate_flow_account(acc)
        if acc.permanently_excluded or is_excluded_capcut274(acc.email):
            excluded_capcut.append({
                "email": acc.email,
                "reason": "AUTO_EXCLUDED_CAPCUT274",
                "reported_video_credits": acc.video_credits,
                "reported_image_credits": acc.image_credits,
            })
        elif not ok:
            below_threshold.append({
                "email": acc.email,
                "reason": reason,
                "video_credits": acc.video_credits,
                "image_credits": acc.image_credits,
            })
        else:
            eligible.append(acc)

    return {
        "thresholds": {
            "min_video_credits": FLOW_MIN_VIDEO_CREDITS,
            "min_image_credits": FLOW_MIN_IMAGE_CREDITS,
            "max_ingredients": MAX_FLOW_INGREDIENTS,
            "forced_video_mode": FORCED_FLOW_VIDEO_MODE,
            "forced_video_mode_label": FORCED_FLOW_VIDEO_MODE_LABEL,
        },
        "permanently_excluded_accounts": excluded_capcut,
        "below_threshold_accounts": below_threshold,
        "eligible_accounts": [a.to_dict() for a in eligible],
        "eligible_objects": eligible,
    }


def _build_shot_specs(
    ledger: NormalizedLedger,
    shots_count: int,
    default_duration: int,
) -> list[dict[str, Any]]:
    if shots_count < 1:
        raise TrackerInputError(f"shots_count phải >= 1 (nhận được {shots_count}).")
    validate_clip_duration(default_duration)

    specs: list[dict[str, Any]] = []
    for idx in range(shots_count):
        if idx < len(ledger.shots):
            src = ledger.shots[idx]
            sid = _nfc(str(src.get("shot_id") or src.get("id") or src.get("scene_id") or f"S{idx + 1:02d}"))
            raw_dur = _to_int_or_none(src.get("duration") or src.get("duration_s") or src.get("seconds"))
            dur = raw_dur if raw_dur in CLIP_DURATION_CHOICES else default_duration
            raw_refs = src.get("ingredients") or src.get("reference_ids") or src.get("refs") or []
            raw_mode = _nfc(str(src.get("videoMode") or src.get("mode") or FORCED_FLOW_VIDEO_MODE))
            specs.append({
                "shot_id": sid,
                "requested_duration_s": dur,
                "raw_refs": raw_refs,
                "raw_video_mode": raw_mode,
                "prompt": _nfc(str(src.get("prompt", ""))),
            })
        else:
            specs.append({
                "shot_id": f"S{idx + 1:02d}",
                "requested_duration_s": default_duration,
                "raw_refs": [],
                "raw_video_mode": FORCED_FLOW_VIDEO_MODE,
                "prompt": "",
            })
    return specs


def _make_tab_worker_meta(worker_slot: int, provider: str) -> dict[str, Any]:
    return {
        "worker_slot": worker_slot,
        "tab_id": f"bg-tab-{worker_slot}",
        "tab_method": TAB_OPEN_METHOD,
        "background": True,
        "bring_to_front": False,
        "mouse_steal_pct": 0,
        "browser": "Brave",
        "cdp_port": BRAVE_CDP_PORT,
        "cdp_endpoint": BRAVE_CDP_ENDPOINT,
        "provider": provider,
        "assigned_profiles": [],
        "shot_ids": [],
        "target_urls": [],
    }


def dispatch_shots(
    ledger: NormalizedLedger,
    shots_count: int = 1,
    clip_duration: int = 10,
    parallel_tabs: int = DEFAULT_PARALLEL_TABS,
    target_provider: str = "auto",
    target_driver: str = "",
    force_flow: bool = False,
) -> dict[str, Any]:
    """Lập kế hoạch & thực thi khóa thép xoay cạn Gemini u/0..u/9 trước khi mở Flow/Muse."""
    tabs = validate_parallel_tabs(parallel_tabs)
    dur = validate_clip_duration(clip_duration)
    shots = _build_shot_specs(ledger, shots_count=shots_count, default_duration=dur)

    gemini_summary = summarize_gemini_pool(ledger)
    all_10_exhausted = gemini_summary["all_10_exhausted"]

    is_premature, premature_target = detect_premature_flow_request(
        ledger,
        target_provider=target_provider,
        target_driver=target_driver,
        force_flow=force_flow,
    )

    if is_premature and not all_10_exhausted:
        alive_list = gemini_summary["alive_profiles"]
        return {
            "schema": SCHEMA_VERSION,
            "generated_at": _now_iso_vn(),
            "status": "BLOCKED",
            "gate_decision": "BLOCKED",
            "error_code": BLOCK_CODE_PREMATURE_FLOW,
            "exit_code": EXIT_BLOCKED_PREMATURE_FLOW,
            "requested_target": premature_target,
            "flow_unlocked": False,
            "flow_gate_status": "LOCKED_GEMINI_STILL_ALIVE",
            "message": (
                f"[{BLOCK_CODE_PREMATURE_FLOW}] CHẶN TUYỆT ĐỐI yêu cầu nhảy cóc gọi '{premature_target}': "
                f"vẫn còn {len(alive_list)}/10 tài khoản Gemini Web Pro chưa cạn ({', '.join(alive_list)}). "
                f"Bắt buộc chạy cạn 100% u/0..u/9 trước khi gọi flow-driver.js!"
            ),
            "brave_cdp": BRAVE_CDP_ENDPOINT,
            "tab_policy": {
                "tab_method": TAB_OPEN_METHOD,
                "configured_parallel_tabs": tabs,
                "mouse_steal_pct": 0,
            },
            "gemini_ledger_summary": gemini_summary,
            "tab_workers": [],
            "dispatches": [],
            "held_pending_gemini_exhaustion": [s["shot_id"] for s in shots],
            "warnings": [
                f"[{BLOCK_CODE_PREMATURE_FLOW}] Từ chối nhảy cóc sang {premature_target} khi còn {', '.join(alive_list)}."
            ],
        }

    warnings: list[str] = []
    dispatches: list[dict[str, Any]] = []
    held_pending: list[str] = []

    # ------------------------------------------------------------------
    # TẦNG 1: GEMINI WEB PRO (u/0..u/9) — CHƯA CẠN 10/10
    # ------------------------------------------------------------------
    if not all_10_exhausted:
        alive_objs = [a for a in ledger.gemini_accounts if not a.exhausted]
        # Theo dõi hạn mức hữu hạn nếu ledger có khai báo số lượt còn lại cụ thể
        working_rem: dict[str, int | None] = {
            a.account_id: a.remaining_videos for a in alive_objs
        }

        effective_tab_count = min(tabs, len(shots), max(1, len(alive_objs)))
        workers = [_make_tab_worker_meta(i + 1, "gemini-web-pro") for i in range(effective_tab_count)]

        shot_idx = 0
        wave = 1
        while shot_idx < len(shots):
            eligible_now = [
                a for a in alive_objs
                if working_rem[a.account_id] is None or working_rem[a.account_id] > 0
            ]
            if not eligible_now:
                break

            wave_slots = min(effective_tab_count, len(eligible_now), len(shots) - shot_idx)
            # Xoay vòng danh sách nick còn sống giữa các wave để tận dụng đều & bảo toàn thứ tự u/0..u/9
            start_offset = ((wave - 1) * effective_tab_count) % len(eligible_now)
            rotated = eligible_now[start_offset:] + eligible_now[:start_offset]

            for slot in range(wave_slots):
                acc = rotated[slot]
                sh = shots[shot_idx]
                shot_idx += 1

                if working_rem[acc.account_id] is not None:
                    working_rem[acc.account_id] -= 1

                gem_sec, dur_note = resolve_gemini_duration(sh["requested_duration_s"])
                if dur_note:
                    warnings.append(f"[{sh['shot_id']}] {dur_note}")

                tab = workers[slot]
                if acc.account_id not in tab["assigned_profiles"]:
                    tab["assigned_profiles"].append(acc.account_id)
                tab["shot_ids"].append(sh["shot_id"])
                url = f"https://gemini.google.com/{acc.prefix}videos"
                if url not in tab["target_urls"]:
                    tab["target_urls"].append(url)

                dispatches.append({
                    "shot_id": sh["shot_id"],
                    "tier": 1,
                    "provider": "gemini-web-pro",
                    "provider_id": "gemini::gemini-video",
                    "account": acc.account_id,
                    "prefix": acc.prefix,
                    "email": acc.email,
                    "target_url": url,
                    "wave": wave,
                    "worker_slot": tab["worker_slot"],
                    "tab_id": tab["tab_id"],
                    "tab_method": TAB_OPEN_METHOD,
                    "background": True,
                    "bring_to_front": False,
                    "mouse_steal_pct": 0,
                    "cdp_port": BRAVE_CDP_PORT,
                    "requested_duration_s": sh["requested_duration_s"],
                    "effective_duration_s": gem_sec,
                    "dual_formats": [dict(f) for f in VIDEO_DUAL_FORMATS],
                })
            wave += 1

        if shot_idx < len(shots):
            held_pending = [s["shot_id"] for s in shots[shot_idx:]]
            warnings.append(
                f"[GEMINI_DRAIN_INCOMPLETE] Đã phân bổ {shot_idx}/{len(shots)} cảnh vào Gemini u/0..u/9; "
                f"{len(held_pending)} cảnh còn lại ({', '.join(held_pending)}) bị giữ sau cổng khóa cho tới khi "
                f"10/10 nick u/0..u/9 báo exhausted=true mới được mở Google Flow."
            )

        return {
            "schema": SCHEMA_VERSION,
            "generated_at": _now_iso_vn(),
            "status": "DISPATCH_GEMINI_TIER1",
            "gate_decision": "ALLOW_TIER1_GEMINI",
            "error_code": "",
            "exit_code": EXIT_OK,
            "flow_unlocked": False,
            "flow_gate_status": "LOCKED_GEMINI_STILL_ALIVE",
            "active_tier": 1,
            "active_provider": "gemini-web-pro",
            "brave_cdp": BRAVE_CDP_ENDPOINT,
            "tab_policy": {
                "tab_method": TAB_OPEN_METHOD,
                "configured_parallel_tabs": tabs,
                "active_parallel_tabs": len(workers),
                "background": True,
                "bring_to_front": False,
                "mouse_steal_pct": 0,
            },
            "gemini_ledger_summary": gemini_summary,
            "flow_pool_audit": audit_flow_pool(ledger.flow_accounts) | {"eligible_objects": []},
            "tab_workers": workers,
            "dispatches": dispatches,
            "held_pending_gemini_exhaustion": held_pending,
            "warnings": warnings,
        }

    # ------------------------------------------------------------------
    # TẦNG 2 -> TẦNG 3: ĐÃ CẠN 10/10 GEMINI -> MỞ KHÓA FLOW -> MUSE
    # ------------------------------------------------------------------
    pool_audit = audit_flow_pool(ledger.flow_accounts)
    eligible_flow: list[FlowAccountState] = pool_audit["eligible_objects"]
    rotation_events: list[dict[str, Any]] = []

    for excl in pool_audit["permanently_excluded_accounts"]:
        warnings.append(f"[FLOW_EXCLUDED] Loại vĩnh viễn '{excl['email']}' ({excl['reason']}).")
    for low in pool_audit["below_threshold_accounts"]:
        warnings.append(f"[FLOW_SKIPPED] Bỏ qua '{low['email']}' ({low['reason']}).")

    # Làm bản sao working credits để tự động xoay nick ngay khi tụt dưới ngưỡng <20 / <5 giữa batch
    working_flow = [
        FlowAccountState(
            email=a.email,
            video_credits=a.video_credits,
            image_credits=a.image_credits,
            exhausted=a.exhausted,
            disabled=a.disabled,
            cost_per_video=a.cost_per_video,
            permanently_excluded=a.permanently_excluded,
            exclusion_reason=a.exclusion_reason,
        )
        for a in eligible_flow
    ]

    flow_tabs = min(tabs, FLOW_MAX_PARALLEL_TABS, len(shots))
    workers = [_make_tab_worker_meta(i + 1, "google-flow-ingredients") for i in range(max(1, flow_tabs))]
    flow_ptr = 0
    muse_count = 0

    for idx, sh in enumerate(shots):
        ing_info = sanitize_flow_ingredients(sh["raw_refs"])
        if ing_info["dropped_excess_ingredients"]:
            warnings.append(
                f"[{sh['shot_id']}] Khóa cứng tối đa {MAX_FLOW_INGREDIENTS} @mention Ingredients; "
                f"đã loại bớt {ing_info['dropped_excess_ingredients']}."
            )
        forced_mode = sh["raw_video_mode"].casefold() in {"frames", "frame", "khung hình", "khung_hinh", "start_end"}
        if forced_mode:
            warnings.append(
                f"[{sh['shot_id']}] Từ chối chế độ Khung hình ('{sh['raw_video_mode']}'); "
                f"ép buộc chế độ '{FORCED_FLOW_VIDEO_MODE_LABEL}' (videoMode='{FORCED_FLOW_VIDEO_MODE}')."
            )

        # Tìm nick Flow hiện tại đạt ngưỡng video >= 20 & image >= 5
        chosen_flow: FlowAccountState | None = None
        while flow_ptr < len(working_flow):
            cand = working_flow[flow_ptr]
            ok, reason = evaluate_flow_account(cand)
            if ok:
                chosen_flow = cand
                break
            rotation_events.append({
                "at_shot": sh["shot_id"],
                "from_account": cand.email,
                "reason": reason,
                "action": "AUTO_ROTATE_BELOW_THRESHOLD",
            })
            flow_ptr += 1

        tab = workers[idx % len(workers)]

        if chosen_flow is not None:
            before_v = chosen_flow.video_credits
            chosen_flow.video_credits = max(0, chosen_flow.video_credits - chosen_flow.cost_per_video)

            if chosen_flow.email not in tab["assigned_profiles"]:
                tab["assigned_profiles"].append(chosen_flow.email)
            tab["shot_ids"].append(sh["shot_id"])
            flow_url = "https://flow.google.com/"
            if flow_url not in tab["target_urls"]:
                tab["target_urls"].append(flow_url)

            dispatches.append({
                "shot_id": sh["shot_id"],
                "tier": 2,
                "provider": "google-flow-ingredients",
                "provider_id": "flow::flow-omni-1.2-flash",
                "account": chosen_flow.email,
                "videoMode": FORCED_FLOW_VIDEO_MODE,
                "videoModeLabel": FORCED_FLOW_VIDEO_MODE_LABEL,
                "forced_reference_mode": forced_mode,
                "ingredients": ing_info["ingredients"],
                "mention_tags": ing_info["mention_tags"],
                "max_ingredients": MAX_FLOW_INGREDIENTS,
                "referenceNodeIds": ing_info["ingredients"],
                "dropped_excess_ingredients": ing_info["dropped_excess_ingredients"],
                "worker_slot": tab["worker_slot"],
                "tab_id": tab["tab_id"],
                "tab_method": TAB_OPEN_METHOD,
                "background": True,
                "bring_to_front": False,
                "mouse_steal_pct": 0,
                "cdp_port": BRAVE_CDP_PORT,
                "requested_duration_s": sh["requested_duration_s"],
                "effective_duration_s": max(1, min(15, sh["requested_duration_s"])),
                "video_credits_before": before_v,
                "video_credits_after": chosen_flow.video_credits,
                "image_credits": chosen_flow.image_credits,
                "dual_formats": [dict(f) for f in VIDEO_DUAL_FORMATS],
            })

            still_ok, after_reason = evaluate_flow_account(chosen_flow)
            if not still_ok:
                next_email = working_flow[flow_ptr + 1].email if (flow_ptr + 1) < len(working_flow) else ledger.muse_account
                rotation_events.append({
                    "after_shot": sh["shot_id"],
                    "from_account": chosen_flow.email,
                    "to_account": next_email,
                    "reason": after_reason,
                    "action": "AUTO_ROTATE_BELOW_THRESHOLD",
                })
                warnings.append(
                    f"[FLOW_ROTATE] Sau {sh['shot_id']}, '{chosen_flow.email}' tụt dưới ngưỡng "
                    f"({after_reason}) -> tự động chuyển sang '{next_email}'."
                )
                flow_ptr += 1
        else:
            muse_count += 1
            if ledger.muse_account not in tab["assigned_profiles"]:
                tab["assigned_profiles"].append(ledger.muse_account)
            tab["shot_ids"].append(sh["shot_id"])
            dispatches.append({
                "shot_id": sh["shot_id"],
                "tier": 3,
                "provider": "muse-video",
                "provider_id": "muse::muse-video",
                "account": ledger.muse_account,
                "videoMode": FORCED_FLOW_VIDEO_MODE,
                "ingredients": ing_info["ingredients"],
                "referenceNodeIds": ing_info["ingredients"],
                "worker_slot": tab["worker_slot"],
                "tab_id": tab["tab_id"],
                "tab_method": TAB_OPEN_METHOD,
                "background": True,
                "bring_to_front": False,
                "mouse_steal_pct": 0,
                "cdp_port": BRAVE_CDP_PORT,
                "requested_duration_s": sh["requested_duration_s"],
                "effective_duration_s": max(1, min(15, sh["requested_duration_s"])),
                "dual_formats": [dict(f) for f in VIDEO_DUAL_FORMATS],
            })

    if muse_count > 0:
        warnings.append(
            f"[MUSE_FALLBACK] {muse_count} cảnh đã chuyển sang tầng 3 Muse ('{ledger.muse_account}') "
            f"do mọi nick Flow hợp lệ đều < {FLOW_MIN_VIDEO_CREDITS} video hoặc < {FLOW_MIN_IMAGE_CREDITS} image."
        )

    active_tier = 3 if muse_count == len(shots) else 2
    active_provider = "muse-video" if active_tier == 3 else "google-flow-ingredients"
    audit_clean = {k: v for k, v in pool_audit.items() if k != "eligible_objects"}

    return {
        "schema": SCHEMA_VERSION,
        "generated_at": _now_iso_vn(),
        "status": "DISPATCH_MUSE_TIER3" if active_tier == 3 else "DISPATCH_FLOW_TIER2",
        "gate_decision": "UNLOCK_FLOW_AFTER_10_OF_10_GEMINI",
        "error_code": "",
        "exit_code": EXIT_OK,
        "flow_unlocked": True,
        "flow_gate_status": "UNLOCKED_ALL_10_GEMINI_EXHAUSTED",
        "active_tier": active_tier,
        "active_provider": active_provider,
        "muse_fallback_used": muse_count > 0,
        "muse_shots_count": muse_count,
        "brave_cdp": BRAVE_CDP_ENDPOINT,
        "tab_policy": {
            "tab_method": TAB_OPEN_METHOD,
            "configured_parallel_tabs": tabs,
            "active_parallel_tabs": len(workers),
            "background": True,
            "bring_to_front": False,
            "mouse_steal_pct": 0,
        },
        "gemini_ledger_summary": gemini_summary,
        "flow_pool_audit": audit_clean,
        "flow_rotation_events": rotation_events,
        "tab_workers": workers,
        "dispatches": dispatches,
        "held_pending_gemini_exhaustion": [],
        "warnings": warnings,
    }


# ---------------------------------------------------------------------------
# Self-Test (>= 16 rigorous cases)
# ---------------------------------------------------------------------------


def run_self_test() -> tuple[bool, list[tuple[str, bool, str]]]:
    """Chạy tối thiểu 18 test cases kiểm chứng toàn bộ luật khóa thép V16."""
    results: list[tuple[str, bool, str]] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        results.append((name, bool(cond), detail))

    # T01: Default fresh ledger initializes 10/10 u/0..u/9 alive, Flow locked
    l01 = normalize_ledger()
    s01 = summarize_gemini_pool(l01)
    check(
        "T01: Sổ cái mặc định có đủ 10/10 hồ sơ u/0..u/9, Flow bị khóa",
        s01["total_profiles"] == 10
        and s01["alive_count"] == 10
        and s01["exhausted_count"] == 0
        and s01["flow_unlocked"] is False
        and s01["alive_profiles"] == list(GEMINI_PROFILE_IDS),
        f"alive={s01['alive_count']}, unlocked={s01['flow_unlocked']}",
    )

    # T02: Block calling flow-driver.js when ONLY u/7 still has quota (exit 2, NO_PREMATURE_FLOW_CALL)
    raw02 = {
        "gemini_accounts": [
            {"id": f"u/{i}", "exhausted": (i != 7), "remaining_videos": (2 if i == 7 else 0)}
            for i in range(10)
        ]
    }
    l02 = normalize_ledger(raw02)
    r02 = dispatch_shots(l02, shots_count=2, clip_duration=10, parallel_tabs=4, target_driver="flow-driver.js")
    check(
        "T02: Chặn exit 2 NO_PREMATURE_FLOW_CALL khi u/7 vẫn còn lượt mà gọi flow-driver.js",
        r02["status"] == "BLOCKED"
        and r02["error_code"] == "NO_PREMATURE_FLOW_CALL"
        and r02["exit_code"] == 2
        and r02["flow_unlocked"] is False
        and r02["gemini_ledger_summary"]["alive_profiles"] == ["u/7"],
        f"code={r02.get('error_code')}, exit={r02.get('exit_code')}, alive={r02['gemini_ledger_summary']['alive_profiles']}",
    )

    # T03: Block premature Flow via --force-flow or ledger force_flow/skip_gemini flags
    r03a = dispatch_shots(l01, shots_count=3, force_flow=True)
    l03b = normalize_ledger({"force_flow": True, "gemini_accounts": [{"id": "u/0", "exhausted": False}]})
    r03b = dispatch_shots(l03b, shots_count=1)
    check(
        "T03: Chặn mọi cờ ép Flow (force_flow=True) khi vẫn còn nick Gemini chưa cạn",
        r03a["exit_code"] == 2
        and r03a["error_code"] == "NO_PREMATURE_FLOW_CALL"
        and r03b["exit_code"] == 2
        and r03b["error_code"] == "NO_PREMATURE_FLOW_CALL",
    )

    # T04: Partial ledger (only u/0..u/7 exhausted, u/8 & u/9 omitted) MUST NOT unlock Flow
    raw04 = {"gemini_accounts": [{"id": f"u/{i}", "exhausted": True} for i in range(8)]}
    l04 = normalize_ledger(raw04)
    r04 = dispatch_shots(l04, shots_count=2, target_provider="google-flow")
    check(
        "T04: Thiếu u/8, u/9 trong ledger -> tự động coi chưa cạn 10/10 & chặn Flow (exit 2)",
        r04["exit_code"] == 2
        and r04["error_code"] == "NO_PREMATURE_FLOW_CALL"
        and r04["gemini_ledger_summary"]["alive_profiles"] == ["u/8", "u/9"],
        f"alive={r04['gemini_ledger_summary']['alive_profiles']}",
    )

    # T05: Premature jump to Muse / Sora while Gemini u/3 still alive is also blocked
    raw05 = {"gemini_accounts": [{"id": f"u/{i}", "exhausted": (i != 3)} for i in range(10)]}
    r05 = dispatch_shots(normalize_ledger(raw05), shots_count=1, target_provider="muse::muse-video")
    check(
        "T05: Chặn nhảy cóc sang Muse khi u/3 vẫn còn lượt Gemini Web Pro",
        r05["exit_code"] == 2 and r05["error_code"] == "NO_PREMATURE_FLOW_CALL",
    )

    # T06: Parallel 4-tab createBackgroundPage dispatch across living u/0..u/9
    r06 = dispatch_shots(l01, shots_count=8, clip_duration=10, parallel_tabs=4)
    workers06 = r06["tab_workers"]
    check(
        "T06: Chia 8 cảnh song song qua 4 tab ngầm createBackgroundPage (0% cướp chuột, Brave :9333)",
        r06["exit_code"] == 0
        and r06["active_tier"] == 1
        and len(workers06) == 4
        and all(
            w["tab_method"] == "createBackgroundPage"
            and w["background"] is True
            and w["bring_to_front"] is False
            and w["mouse_steal_pct"] == 0
            and w["cdp_port"] == 9333
            for w in workers06
        )
        and len(r06["dispatches"]) == 8
        and {d["account"] for d in r06["dispatches"]} == {f"u/{i}" for i in range(8)},
        f"workers={len(workers06)}, accounts={sorted({d['account'] for d in r06['dispatches']})}",
    )

    # T07: Parallel tabs boundary validation [2..5]
    ok_2_5 = dispatch_shots(l01, shots_count=5, parallel_tabs=2)["tab_policy"]["active_parallel_tabs"] == 2
    ok_5 = dispatch_shots(l01, shots_count=5, parallel_tabs=5)["tab_policy"]["active_parallel_tabs"] == 5
    rejected_bounds = False
    try:
        validate_parallel_tabs(1)
    except TrackerInputError:
        try:
            validate_parallel_tabs(6)
        except TrackerInputError:
            rejected_bounds = True
    check(
        "T07: Khóa chặt parallel_tabs trong dải 2..5 (từ chối 1 và 6)",
        ok_2_5 and ok_5 and rejected_bounds,
    )

    # T08: Clip duration {10, 15, 5} handling across Gemini (10/15) vs Flow (exact 5/10/15)
    r08_gem5 = dispatch_shots(l01, shots_count=1, clip_duration=5, parallel_tabs=2)
    r08_gem15 = dispatch_shots(l01, shots_count=1, clip_duration=15, parallel_tabs=2)
    all_exh_ledger = normalize_ledger({
        "gemini_accounts": [{"id": f"u/{i}", "exhausted": True} for i in range(10)],
        "flow_accounts": [{"email": "hangndna@gmail.com", "video_credits": 200, "image_credits": 30}],
    })
    r08_flow5 = dispatch_shots(all_exh_ledger, shots_count=1, clip_duration=5, parallel_tabs=4)
    check(
        "T08: Clip duration {10,15,5} -> Gemini ép 5s->10s & giữ 15s; Flow giữ nguyên 5s",
        r08_gem5["dispatches"][0]["requested_duration_s"] == 5
        and r08_gem5["dispatches"][0]["effective_duration_s"] == 10
        and r08_gem15["dispatches"][0]["effective_duration_s"] == 15
        and r08_flow5["dispatches"][0]["tier"] == 2
        and r08_flow5["dispatches"][0]["effective_duration_s"] == 5,
    )

    # T09: Progressive exhaustion mark_gemini_account_exhausted 9/10 -> locked; 10/10 -> Flow unlocked
    l09 = normalize_ledger()
    for i in range(9):
        mark_gemini_account_exhausted(l09, f"u/{i}")
    locked_at_9 = summarize_gemini_pool(l09)["flow_unlocked"] is False
    mark_gemini_account_exhausted(l09, "u/9")
    unlocked_at_10 = summarize_gemini_pool(l09)["flow_unlocked"] is True
    check(
        "T09: Xoay cạn dần từng nick: 9/10 vẫn khóa Flow, đủ 10/10 tự mở khóa Flow",
        locked_at_9 and unlocked_at_10,
    )

    # T10: Finite remaining on u/7 (2 left) + 5 shots -> assigns 2 to u/7 & holds 3 pending Gemini drain
    l10 = normalize_ledger(raw02)
    r10 = dispatch_shots(l10, shots_count=5, clip_duration=10, parallel_tabs=4)
    check(
        "T10: u/7 còn 2 lượt với 5 cảnh -> chạy 2 cảnh trên u/7, giữ 3 cảnh chờ xác nhận cạn (0 lọt Flow)",
        r10["flow_unlocked"] is False
        and len(r10["dispatches"]) == 2
        and all(d["account"] == "u/7" and d["tier"] == 1 for d in r10["dispatches"])
        and r10["held_pending_gemini_exhaustion"] == ["S03", "S04", "S05"],
        f"dispatches={len(r10['dispatches'])}, held={r10['held_pending_gemini_exhaustion']}",
    )

    # T11: Permanent exclusion of capcut274 / capcutvid274 even if ledger reports high credits
    l11 = normalize_ledger({
        "gemini_accounts": [{"id": f"u/{i}", "exhausted": True} for i in range(10)],
        "flow_accounts": [
            {"email": "capcut274@gmail.com", "video_credits": 999, "image_credits": 200},
            {"email": "capcutvid274@gmail.com", "video_credits": 500, "image_credits": 90},
            {"email": "hangndna@gmail.com", "video_credits": 120, "image_credits": 30},
        ],
    })
    r11 = dispatch_shots(l11, shots_count=2, clip_duration=10, parallel_tabs=4)
    excl_emails = {x["email"] for x in r11["flow_pool_audit"]["permanently_excluded_accounts"]}
    check(
        "T11: Loại vĩnh viễn capcut274 & capcutvid274 kể cả khi báo dư điểm -> chọn hangndna@gmail.com",
        r11["flow_unlocked"] is True
        and excl_emails == {"capcut274@gmail.com", "capcutvid274@gmail.com"}
        and all(d["account"] == "hangndna@gmail.com" for d in r11["dispatches"]),
        f"excluded={excl_emails}, used={[d['account'] for d in r11['dispatches']]}",
    )

    # T12: Flow threshold switch: video_credits < 20 or image_credits < 5 skipped; exact 20 & 5 passes
    l12 = normalize_ledger({
        "gemini_accounts": [{"id": f"u/{i}", "exhausted": True} for i in range(10)],
        "flow_accounts": [
            {"email": "low_vid@gmail.com", "video_credits": 19, "image_credits": 50},
            {"email": "low_img@gmail.com", "video_credits": 100, "image_credits": 4},
            {"email": "exact_ok@gmail.com", "video_credits": 20, "image_credits": 5},
        ],
    })
    r12 = dispatch_shots(l12, shots_count=1, clip_duration=10, parallel_tabs=4)
    skipped_emails = {x["email"] for x in r12["flow_pool_audit"]["below_threshold_accounts"]}
    check(
        "T12: Loại nick Flow video < 20 hoặc image < 5; mốc đúng 20 & 5 vẫn hợp lệ",
        skipped_emails == {"low_vid@gmail.com", "low_img@gmail.com"}
        and r12["dispatches"][0]["account"] == "exact_ok@gmail.com",
    )

    # T13: Mid-batch Flow auto-rotation when credits drop below 20 after a shot
    l13 = normalize_ledger({
        "gemini_accounts": [{"id": f"u/{i}", "exhausted": True} for i in range(10)],
        "flow_accounts": [
            {"email": "nick_a@gmail.com", "video_credits": 25, "image_credits": 10, "cost_per_video": 10},
            {"email": "nick_b@gmail.com", "video_credits": 80, "image_credits": 20, "cost_per_video": 10},
        ],
    })
    r13 = dispatch_shots(l13, shots_count=2, clip_duration=10, parallel_tabs=4)
    check(
        "T13: Tự động đổi nick Flow ngay giữa batch khi video_credits tụt xuống < 20 (25 -> 15)",
        r13["dispatches"][0]["account"] == "nick_a@gmail.com"
        and r13["dispatches"][0]["video_credits_after"] == 15
        and r13["dispatches"][1]["account"] == "nick_b@gmail.com"
        and any(ev["action"] == "AUTO_ROTATE_BELOW_THRESHOLD" for ev in r13["flow_rotation_events"]),
    )

    # T14: Tier 3 Muse fallback when all 10 Gemini & all Flow accounts are below threshold/excluded
    l14 = normalize_ledger({
        "gemini_accounts": [{"id": f"u/{i}", "exhausted": True} for i in range(10)],
        "flow_accounts": [
            {"email": "capcut274@gmail.com", "video_credits": 0, "image_credits": 0},
            {"email": "hangndna@gmail.com", "video_credits": 15, "image_credits": 20},
        ],
        "shots": [
            {"shot_id": "M01", "ingredients": ["CH-1", "SP_LTPLUS_CUTOUT.png"]},
        ],
    })
    r14 = dispatch_shots(l14, shots_count=1, clip_duration=10, parallel_tabs=4)
    check(
        "T14: Cạn 10/10 Gemini & mọi Flow < 20 -> mở dự phòng tầng 3 Muse giữ referenceNodeIds",
        r14["active_tier"] == 3
        and r14["muse_fallback_used"] is True
        and r14["dispatches"][0]["provider_id"] == "muse::muse-video"
        and r14["dispatches"][0]["referenceNodeIds"] == ["CH-1", "SP_LTPLUS_CUTOUT.png"],
    )

    # T15: Flow hard-locks <= 3 @mention Ingredients, videoMode='reference' (Thành phần), and dual 9:16 + 16:9
    l15 = normalize_ledger({
        "gemini_accounts": [{"id": f"u/{i}", "exhausted": True} for i in range(10)],
        "flow_accounts": [{"email": "hangndna@gmail.com", "video_credits": 100, "image_credits": 20}],
        "shots": [{
            "shot_id": "F01",
            "videoMode": "frames",
            "ingredients": ["@[node:CH-1]", "ch-1", "CH-2", "BO-1", "EXTRA-5", "SP_GLOW_CUTOUT.png"],
        }],
    })
    r15 = dispatch_shots(l15, shots_count=1, clip_duration=5, parallel_tabs=4)
    d15 = r15["dispatches"][0]
    check(
        "T15: Flow khóa chế độ Thành phần (reference), kẹp <=3 @mention ưu tiên giữ SKU_REF & xuất kép 9:16+16:9",
        d15["videoMode"] == "reference"
        and d15["videoModeLabel"] == "Thành phần"
        and d15["forced_reference_mode"] is True
        and len(d15["ingredients"]) == 3
        and len(d15["mention_tags"]) == 3
        and "SP_GLOW_CUTOUT.png" in d15["ingredients"]
        and [f["aspect"] for f in d15["dual_formats"]] == ["9:16", "16:9"],
        f"ingredients={d15['ingredients']}",
    )

    # T16: CLI main() integration test with temp ledger JSON & out-dispatch-json (blocked exit 2 & unlocked exit 0)
    cli_ok = False
    with TemporaryDirectory() as tmpd:
        tmp = Path(tmpd)
        led_blk = tmp / "ledger_u7_alive.json"
        out_blk = tmp / "out_blk.json"
        led_blk.write_text(json.dumps(raw02, ensure_ascii=False), encoding="utf-8")
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            rc_blk = main([
                "--ledger-json", str(led_blk),
                "--shots-count", "3",
                "--clip-duration", "10",
                "--parallel-tabs", "4",
                "--target-driver", "flow-driver.js",
                "--out-dispatch-json", str(out_blk),
            ])
        blk_json = json.loads(out_blk.read_text(encoding="utf-8"))

        led_unlk = tmp / "ledger_all_exhausted.json"
        out_unlk = tmp / "out_unlk.json"
        led_unlk.write_text(json.dumps({
            "gemini_accounts": [{"id": f"u/{i}", "exhausted": True} for i in range(10)],
            "flow_accounts": [
                {"email": "capcut274@gmail.com", "video_credits": 300, "image_credits": 50},
                {"email": "hangndna@gmail.com", "video_credits": 120, "image_credits": 30},
            ],
        }, ensure_ascii=False), encoding="utf-8")
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            rc_unlk = main([
                "--ledger-json", str(led_unlk),
                "--shots-count", "4",
                "--clip-duration", "5",
                "--parallel-tabs", "4",
                "--out-dispatch-json", str(out_unlk),
            ])
        unlk_json = json.loads(out_unlk.read_text(encoding="utf-8"))
        cli_ok = (
            rc_blk == 2
            and blk_json["error_code"] == "NO_PREMATURE_FLOW_CALL"
            and rc_unlk == 0
            and unlk_json["flow_unlocked"] is True
            and unlk_json["dispatches"][0]["account"] == "hangndna@gmail.com"
            and unlk_json["dispatches"][0]["effective_duration_s"] == 5
        )
    check("T16: CLI main() end-to-end (chặn exit 2 + mở Flow exit 0 + xuất UTF-8 JSON)", cli_ok)

    # T17: Unicode NFC normalization & Vietnamese diacritics preserved
    l17 = normalize_ledger({
        "gemini_accounts": [{"id": "u/0", "exhausted": False, "exhausted_reason": "Co\u0302ng cu\u0323"}],
    })
    reason_nfc = l17.gemini_accounts[0].exhausted_reason
    check(
        "T17: Chuẩn hóa Unicode NFC giữ trọn dấu tiếng Việt",
        reason_nfc == normalize("NFC", "Co\u0302ng cu\u0323") and len(reason_nfc) == len("Công cụ"),
    )

    # T18: Invalid CLI arguments (missing ledger file / shots_count <= 0) return exit 1
    with TemporaryDirectory() as tmpd:
        missing_path = str(Path(tmpd) / "missing_ledger.json")
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            rc_missing = main(["--ledger-json", missing_path, "--shots-count", "2"])
            rc_zero_shots = main(["--shots-count", "0"])
    check(
        "T18: Tham số lỗi (--shots-count 0 hoặc thiếu file --ledger-json) trả mã thoát 1",
        rc_missing == EXIT_INPUT_ERROR and rc_zero_shots == EXIT_INPUT_ERROR,
    )

    all_passed = all(ok for _, ok, _ in results)
    return all_passed, results


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "V16 Sổ Cái Khóa Thép Gemini Web Pro (u/0..u/9) -> Google Flow -> Muse: "
            "Chặn tuyệt đối gọi tắt flow-driver.js khi u/0..u/9 còn lượt."
        ),
    )
    parser.add_argument(
        "--ledger-json",
        type=str,
        default=None,
        help="Đường dẫn file JSON sổ cái trạng thái u/0..u/9 & Google Flow (mặc định: sổ cái sạch 10/10 alive).",
    )
    parser.add_argument(
        "--shots-count",
        type=int,
        default=None,
        help="Tổng số cảnh video cần điều phối (mặc định: theo mảng shots trong ledger hoặc 1).",
    )
    parser.add_argument(
        "--clip-duration",
        type=int,
        choices=CLIP_DURATION_CHOICES,
        default=10,
        help="Thời lượng clip mong muốn tính bằng giây: {10, 15, 5} (mặc định: 10).",
    )
    parser.add_argument(
        "--parallel-tabs",
        type=int,
        choices=[2, 3, 4, 5],
        default=DEFAULT_PARALLEL_TABS,
        help="Số tab ngầm createBackgroundPage chạy song song trên Brave :9333 [2..5] (mặc định: 4).",
    )
    parser.add_argument(
        "--out-dispatch-json",
        type=str,
        default=None,
        help="Đường dẫn file JSON xuất kế hoạch điều phối / báo cáo chặn cổng.",
    )
    parser.add_argument(
        "--target-provider",
        type=str,
        default="auto",
        help="Nhà cung cấp được yêu cầu (ví dụ auto, gemini-web-pro, google-flow, muse).",
    )
    parser.add_argument(
        "--target-driver",
        type=str,
        default="",
        help="Driver đích được gọi (nếu truyền flow-driver.js khi u/0..u/9 còn lượt -> chặn exit 2).",
    )
    parser.add_argument(
        "--force-flow",
        action="store_true",
        help="Cờ kiểm tra nhảy cóc sang Google Flow (bị chặn exit 2 nếu u/0..u/9 chưa cạn 10/10).",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Chạy bộ >= 18 test cases tự kiểm chứng toàn bộ luật thép V16.",
    )
    return parser


def _write_json(path_str: str, payload: dict[str, Any]) -> Path:
    out_path = Path(path_str)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return out_path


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
            print(f"SELF_TEST_OK ({len(checks)}/{len(checks)} cases)")
            return EXIT_OK
        print("SELF_TEST_FAILED", file=sys.stderr)
        return EXIT_INPUT_ERROR

    raw_ledger: Any = None
    if args.ledger_json:
        led_path = Path(args.ledger_json)
        if not led_path.is_file():
            print(f"ERROR: Không tìm thấy file sổ cái: {led_path}", file=sys.stderr)
            return EXIT_INPUT_ERROR
        try:
            raw_ledger = json.loads(led_path.read_text(encoding="utf-8-sig"))
        except Exception as exc:
            print(f"ERROR: Lỗi đọc JSON sổ cái {led_path}: {exc}", file=sys.stderr)
            return EXIT_INPUT_ERROR

    try:
        ledger = normalize_ledger(raw_ledger)
        shots_count = args.shots_count if args.shots_count is not None else (len(ledger.shots) or 1)
        result = dispatch_shots(
            ledger=ledger,
            shots_count=shots_count,
            clip_duration=args.clip_duration,
            parallel_tabs=args.parallel_tabs,
            target_provider=args.target_provider,
            target_driver=args.target_driver,
            force_flow=bool(args.force_flow),
        )
    except TrackerInputError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return EXIT_INPUT_ERROR

    if args.out_dispatch_json:
        _write_json(args.out_dispatch_json, result)

    print(json.dumps(result, ensure_ascii=False, indent=2))

    for warn in result.get("warnings", []):
        print(f"WARN: {warn}", file=sys.stderr)

    if result.get("exit_code") == EXIT_BLOCKED_PREMATURE_FLOW:
        print(f"BLOCKED: {result.get('message', BLOCK_CODE_PREMATURE_FLOW)}", file=sys.stderr)
        return EXIT_BLOCKED_PREMATURE_FLOW

    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
