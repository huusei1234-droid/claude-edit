#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
multi_account_quota_scheduler.py — AI Video / Image Account Rotator V8
======================================================================
Tự động lập kế hoạch phân bổ batch tạo ảnh & video AI qua nhiều tài khoản
theo đúng thứ tự ưu tiên Full Studio:

  Ảnh : ChatGPT Plus HTPM (3 tab //) → Gemini Image 2.1 → Flow Nano → Muse
  Video: Gemini Web Pro u/0..u/9 (cạn sạch) → Google Flow Thành phần → Sora → Muse

CLI:
  python multi_account_quota_scheduler.py --mode video --scenes-json s.json --out-plan p.json
  python multi_account_quota_scheduler.py --mode image  --scenes-json s.json --out-plan p.json
  python multi_account_quota_scheduler.py --self-test
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Constants — Hard-locked per Full Studio rules
# ---------------------------------------------------------------------------

# --- Image tiers (in priority order) ---
IMAGE_TIERS: list[dict[str, Any]] = [
    {
        "tier": 1,
        "provider": "chatgpt-plus-htpm",
        "provider_id": "chatgpt::chatgpt-image",
        "max_parallel_tabs": 3,
        "accounts": ["chatgpt-plus-htpm"],
        "notes": "Dự án HTPM, tự xóa chat tạm sau mỗi lượt",
    },
    {
        "tier": 2,
        "provider": "gemini-image-2.1",
        "provider_id": "flow::flow-nano-banana-2-1",
        "max_parallel_tabs": 2,
        "accounts": ["gemini-default"],
        "notes": "Gemini Image 2.1",
    },
    {
        "tier": 3,
        "provider": "flow-nano-banana-pro",
        "provider_id": "flow::flow-nano-banana-pro",
        "max_parallel_tabs": 2,
        "accounts": ["flow-default"],
        "notes": "Nano Banana Pro trên Google Flow",
    },
    {
        "tier": 4,
        "provider": "muse-image",
        "provider_id": "muse::muse-image",
        "max_parallel_tabs": 1,
        "accounts": ["muse-default"],
        "notes": "Dự phòng cuối cùng",
    },
]

# --- Video tiers (in priority order) ---
GEMINI_WEB_ACCOUNTS = [f"u/{i}" for i in range(10)]  # u/0 .. u/9

FLOW_ACCOUNTS_ORDERED: list[str] = [
    "capcutvid274@gmail.com",
    "hangndna@gmail.com",
    # Thêm nick dự phòng ở đây khi cần
]

FLOW_SWITCH_THRESHOLD_VIDEO = 20   # Đổi nick khi video quota < 20
FLOW_SWITCH_THRESHOLD_IMAGE = 5    # Đổi nick khi image quota < 5
MAX_FLOW_INGREDIENTS = 3           # Tối đa 3 reference_ids ở chế độ Thành phần
FLOW_MAX_PARALLEL_TABS = 4         # 4 tab × 4 Dự án độc lập (gói AI Ultra)
FLOW_MAX_DURATION_S = 15
FLOW_MIN_DURATION_S = 1

VIDEO_TIERS: list[dict[str, Any]] = [
    {
        "tier": 1,
        "provider": "gemini-web-pro",
        "provider_id": "gemini-web-pro",
        "max_parallel_tabs": 2,
        "accounts": GEMINI_WEB_ACCOUNTS,
        "notes": "Chạy cạn sạch 10 nick u/0..u/9 trước khi sang Flow",
    },
    {
        "tier": 2,
        "provider": "google-flow-ingredients",
        "provider_id": "flow::flow-omni-1.2-flash",
        "max_parallel_tabs": FLOW_MAX_PARALLEL_TABS,
        "accounts": FLOW_ACCOUNTS_ORDERED,
        "notes": "Chế độ Thành phần, tối đa 3 refs, tạo 2 lượt 9:16 + 16:9",
    },
    {
        "tier": 3,
        "provider": "sora",
        "provider_id": "sora::sora-video",
        "max_parallel_tabs": 2,
        "accounts": ["sora-default"],
        "notes": "Sora — dự phòng khi Flow lỗi",
    },
    {
        "tier": 4,
        "provider": "muse-video",
        "provider_id": "muse::muse-video",
        "max_parallel_tabs": 1,
        "accounts": ["muse-default"],
        "notes": "Dự phòng cuối (truyền referenceNodeIds)",
    },
]

# Regex to detect packaging / product-box descriptions without a SKU reference
_PACKAGING_KEYWORDS = re.compile(
    r"(bao bì|hộp sản phẩm|lọ|chai|tuýp|vỏ hộp|nhãn sản phẩm|package|box|bottle|jar|tube)",
    re.IGNORECASE,
)
_SKU_REF_PATTERN = re.compile(r"(SP_\w+_CUTOUT|SKU_REF|reference_id)", re.IGNORECASE)


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------


@dataclass
class SceneSpec:
    """One scene from the input JSON."""
    scene_id: str
    prompt: str
    duration_hint_s: int = 10
    reference_ids: list[str] = field(default_factory=list)
    aspect: str = "9:16"  # "9:16" or "16:9"


@dataclass
class BatchItem:
    """One batch inside the output plan."""
    tier: int
    provider: str
    provider_id: str
    account: str
    scenes: list[str]
    parallel_tabs: int
    aspect: str = "9:16"
    optimal_seconds: list[int] = field(default_factory=list)


@dataclass
class PlanOutput:
    """Full output plan."""
    mode: str
    batches: list[BatchItem]
    warnings: list[str]
    dual_format_batches: list[BatchItem] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Core logic
# ---------------------------------------------------------------------------


def calc_optimal_flow_seconds(hint_s: int) -> int:
    """Clamp duration to [1..15] and round to nearest allowed Flow second."""
    return max(FLOW_MIN_DURATION_S, min(FLOW_MAX_DURATION_S, hint_s))


def validate_scene_refs(scene: SceneSpec) -> list[str]:
    """Return warnings if prompt describes packaging without SKU_REF."""
    warns: list[str] = []
    if _PACKAGING_KEYWORDS.search(scene.prompt):
        has_sku = any(_SKU_REF_PATTERN.search(r) for r in scene.reference_ids)
        if not has_sku and not _SKU_REF_PATTERN.search(scene.prompt):
            warns.append(
                f"[SKU_MISSING] Scene '{scene.scene_id}': Prompt mô tả bao bì "
                f"sản phẩm nhưng KHÔNG có SKU_REF trong reference_ids. "
                f"Dừng tạo video cho cảnh này — bổ sung SP_*_CUTOUT.png!"
            )
    # Enforce max 3 ingredients for Flow
    if len(scene.reference_ids) > MAX_FLOW_INGREDIENTS:
        warns.append(
            f"[REF_OVERFLOW] Scene '{scene.scene_id}': Có {len(scene.reference_ids)} "
            f"reference_ids nhưng chế độ Thành phần chỉ cho phép tối đa "
            f"{MAX_FLOW_INGREDIENTS}. Chỉ dùng {MAX_FLOW_INGREDIENTS} ảnh đầu."
        )
    return warns


def _chunk(lst: list, size: int) -> list[list]:
    """Split list into chunks of given size."""
    return [lst[i : i + size] for i in range(0, len(lst), size)]


def build_plan(mode: str, scenes: list[SceneSpec]) -> PlanOutput:
    """Build a scheduling plan for the given mode and scenes."""
    tiers = IMAGE_TIERS if mode == "image" else VIDEO_TIERS
    warnings: list[str] = []
    batches: list[BatchItem] = []
    dual_batches: list[BatchItem] = []

    # Validate all scenes first
    valid_scenes: list[SceneSpec] = []
    for sc in scenes:
        sc_warns = validate_scene_refs(sc)
        if sc_warns:
            warnings.extend(sc_warns)
            # Scenes with SKU_MISSING are blocked
            if any("[SKU_MISSING]" in w for w in sc_warns):
                continue
        valid_scenes.append(sc)

    if not valid_scenes:
        return PlanOutput(mode=mode, batches=[], warnings=warnings)

    # Distribute scenes across tiers (simulate: all go to tier 1 by default,
    # overflow to next tiers only if accounts are exhausted in real runtime).
    # For planning purposes we assign all to tier 1 accounts in round-robin.
    primary_tier = tiers[0]
    accounts = primary_tier["accounts"]
    max_tabs = primary_tier["max_parallel_tabs"]
    scene_ids = [s.scene_id for s in valid_scenes]

    if mode == "video":
        # Tier 1: Gemini Web Pro — distribute across u/0..u/9
        per_account = math.ceil(len(scene_ids) / len(accounts))
        idx = 0
        for acct in accounts:
            chunk = scene_ids[idx : idx + per_account]
            if not chunk:
                break
            # Compute optimal seconds
            opt_secs = []
            for sid in chunk:
                sc = next(s for s in valid_scenes if s.scene_id == sid)
                opt_secs.append(calc_optimal_flow_seconds(sc.duration_hint_s))
            batches.append(
                BatchItem(
                    tier=1,
                    provider=primary_tier["provider"],
                    provider_id=primary_tier["provider_id"],
                    account=acct,
                    scenes=chunk,
                    parallel_tabs=min(max_tabs, len(chunk)),
                    aspect="9:16",
                    optimal_seconds=opt_secs,
                )
            )
            idx += per_account

        # Dual format: plan 16:9 batches (same distribution, aspect changed)
        for b in batches:
            dual_batches.append(
                BatchItem(
                    tier=b.tier,
                    provider=b.provider,
                    provider_id=b.provider_id,
                    account=b.account,
                    scenes=list(b.scenes),
                    parallel_tabs=b.parallel_tabs,
                    aspect="16:9",
                    optimal_seconds=list(b.optimal_seconds),
                )
            )

        # Note fallback tiers for the plan
        for ft in tiers[1:]:
            warnings.append(
                f"[FALLBACK_READY] Tầng {ft['tier']} ({ft['provider']}): "
                f"sẵn sàng nếu tầng trước cạn điểm."
            )

    elif mode == "image":
        # Tier 1: ChatGPT Plus — batch in groups of max_tabs
        chunks = _chunk(scene_ids, max_tabs)
        for chunk in chunks:
            batches.append(
                BatchItem(
                    tier=1,
                    provider=primary_tier["provider"],
                    provider_id=primary_tier["provider_id"],
                    account=accounts[0],
                    scenes=chunk,
                    parallel_tabs=min(max_tabs, len(chunk)),
                    aspect="N/A",
                )
            )
        for ft in tiers[1:]:
            warnings.append(
                f"[FALLBACK_READY] Tầng {ft['tier']} ({ft['provider']}): "
                f"sẵn sàng nếu tầng trước lỗi."
            )

    # Clamp reference_ids to 3 for Flow scenes
    for sc in valid_scenes:
        if len(sc.reference_ids) > MAX_FLOW_INGREDIENTS:
            sc.reference_ids = sc.reference_ids[:MAX_FLOW_INGREDIENTS]

    return PlanOutput(
        mode=mode,
        batches=batches,
        warnings=warnings,
        dual_format_batches=dual_batches,
    )


def plan_to_dict(plan: PlanOutput) -> dict[str, Any]:
    """Serialize PlanOutput to a JSON-safe dict."""
    return {
        "mode": plan.mode,
        "batches": [asdict(b) for b in plan.batches],
        "dual_format_batches": [asdict(b) for b in plan.dual_format_batches],
        "warnings": plan.warnings,
    }


# ---------------------------------------------------------------------------
# Self-test
# ---------------------------------------------------------------------------


def run_self_test() -> bool:
    """Run internal validation checks. Returns True if all pass."""
    errors: list[str] = []

    # --- Test 1: calc_optimal_flow_seconds clamps correctly ---
    assert calc_optimal_flow_seconds(0) == 1, "clamp min failed"
    assert calc_optimal_flow_seconds(10) == 10, "passthrough failed"
    assert calc_optimal_flow_seconds(20) == 15, "clamp max failed"
    assert calc_optimal_flow_seconds(1) == 1, "edge min failed"
    assert calc_optimal_flow_seconds(15) == 15, "edge max failed"

    # --- Test 2: SKU_MISSING warning fires ---
    bad_scene = SceneSpec(
        scene_id="T01",
        prompt="Zoom vào hộp sản phẩm collagen trên bàn",
        reference_ids=["background.png"],
    )
    warns = validate_scene_refs(bad_scene)
    assert any("[SKU_MISSING]" in w for w in warns), (
        f"Expected SKU_MISSING warning, got: {warns}"
    )

    # --- Test 3: SKU_MISSING does NOT fire when SKU_REF present ---
    good_scene = SceneSpec(
        scene_id="T02",
        prompt="Zoom vào hộp sản phẩm collagen trên bàn",
        reference_ids=["SP_COLLAGEN_CUTOUT.png"],
    )
    warns2 = validate_scene_refs(good_scene)
    assert not any("[SKU_MISSING]" in w for w in warns2), (
        f"Should not warn when SKU present, got: {warns2}"
    )

    # --- Test 4: REF_OVERFLOW warning ---
    overflow_scene = SceneSpec(
        scene_id="T03",
        prompt="Cảnh giới thiệu nhiều sản phẩm",
        reference_ids=["a.png", "b.png", "c.png", "d.png"],
    )
    warns3 = validate_scene_refs(overflow_scene)
    assert any("[REF_OVERFLOW]" in w for w in warns3), (
        f"Expected REF_OVERFLOW, got: {warns3}"
    )

    # --- Test 5: Image plan structure ---
    img_scenes = [
        SceneSpec(scene_id=f"I{i:02d}", prompt="ảnh minh họa")
        for i in range(7)
    ]
    img_plan = build_plan("image", img_scenes)
    assert img_plan.mode == "image"
    assert len(img_plan.batches) == 3  # ceil(7/3) = 3 batches of 3 tabs
    assert img_plan.batches[0].provider == "chatgpt-plus-htpm"
    assert img_plan.batches[0].parallel_tabs <= 3
    total_img = sum(len(b.scenes) for b in img_plan.batches)
    assert total_img == 7, f"Expected 7 image scenes, got {total_img}"

    # --- Test 6: Video plan structure ---
    vid_scenes = [
        SceneSpec(scene_id=f"V{i:02d}", prompt="cảnh video", duration_hint_s=8)
        for i in range(5)
    ]
    vid_plan = build_plan("video", vid_scenes)
    assert vid_plan.mode == "video"
    assert len(vid_plan.batches) > 0
    assert vid_plan.batches[0].provider == "gemini-web-pro"
    assert vid_plan.batches[0].tier == 1
    total_vid = sum(len(b.scenes) for b in vid_plan.batches)
    assert total_vid == 5, f"Expected 5 video scenes, got {total_vid}"
    # Dual format batches exist
    assert len(vid_plan.dual_format_batches) == len(vid_plan.batches)
    for db in vid_plan.dual_format_batches:
        assert db.aspect == "16:9"

    # --- Test 7: Optimal seconds in video plan ---
    for b in vid_plan.batches:
        for s in b.optimal_seconds:
            assert FLOW_MIN_DURATION_S <= s <= FLOW_MAX_DURATION_S

    # --- Test 8: Blocked scene (SKU_MISSING) excluded from plan ---
    blocked_scenes = [
        SceneSpec(
            scene_id="BLK",
            prompt="Hộp sản phẩm trên kệ",
            reference_ids=["bg.jpg"],
        ),
        SceneSpec(scene_id="OK1", prompt="Dược sĩ nói chuyện"),
    ]
    blk_plan = build_plan("video", blocked_scenes)
    all_planned = []
    for b in blk_plan.batches:
        all_planned.extend(b.scenes)
    assert "BLK" not in all_planned, "Blocked scene should be excluded"
    assert "OK1" in all_planned, "Valid scene should remain"
    assert any("[SKU_MISSING]" in w for w in blk_plan.warnings)

    # --- Test 9: Serialization ---
    d = plan_to_dict(vid_plan)
    assert isinstance(d, dict)
    assert "batches" in d
    assert "warnings" in d
    _ = json.dumps(d, ensure_ascii=False)  # Must be JSON-serializable

    # --- Test 10: Constants integrity ---
    assert len(GEMINI_WEB_ACCOUNTS) == 10
    assert GEMINI_WEB_ACCOUNTS[0] == "u/0"
    assert GEMINI_WEB_ACCOUNTS[9] == "u/9"
    assert FLOW_ACCOUNTS_ORDERED[0] == "capcutvid274@gmail.com"
    assert MAX_FLOW_INGREDIENTS == 3
    assert FLOW_MAX_PARALLEL_TABS == 4

    if errors:
        for e in errors:
            print(f"FAIL: {e}", file=sys.stderr)
        return False

    return True


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(
        description="AI Video/Image Account Rotator — Quota Scheduler V8",
    )
    parser.add_argument(
        "--mode",
        choices=["image", "video"],
        help="Loại media cần tạo: image hoặc video",
    )
    parser.add_argument(
        "--scenes-json",
        type=str,
        help="Đường dẫn file JSON danh sách cảnh đầu vào",
    )
    parser.add_argument(
        "--out-plan",
        type=str,
        help="Đường dẫn file JSON kế hoạch đầu ra",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Chạy bộ kiểm thử nội bộ",
    )
    args = parser.parse_args()

    if args.self_test:
        ok = run_self_test()
        if ok:
            print("SELF_TEST_OK")
            sys.exit(0)
        else:
            print("SELF_TEST_FAILED", file=sys.stderr)
            sys.exit(1)

    # Normal plan mode
    if not args.mode:
        parser.error("--mode là bắt buộc (trừ khi dùng --self-test)")
    if not args.scenes_json:
        parser.error("--scenes-json là bắt buộc (trừ khi dùng --self-test)")

    scenes_path = Path(args.scenes_json)
    if not scenes_path.is_file():
        print(f"ERROR: File không tồn tại: {scenes_path}", file=sys.stderr)
        sys.exit(1)

    with open(scenes_path, "r", encoding="utf-8") as f:
        raw = json.load(f)

    scenes = [SceneSpec(**s) for s in raw]
    plan = build_plan(args.mode, scenes)
    result = plan_to_dict(plan)

    if args.out_plan:
        out_path = Path(args.out_plan)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        print(f"Kế hoạch đã lưu tại: {out_path}")
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))

    # Print warnings to stderr
    for w in plan.warnings:
        print(f"⚠ {w}", file=sys.stderr)

    # Exit 1 if any SKU_MISSING blocking warnings
    if any("[SKU_MISSING]" in w for w in plan.warnings):
        sys.exit(1)


if __name__ == "__main__":
    main()
