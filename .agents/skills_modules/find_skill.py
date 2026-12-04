#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
find_skill.py — Bộ Tra Cứu Siêu Tốc Kho 138 Mô-Đun / 670+ Công Cụ Full Studio (Zero Token Bloat)

Giúp hệ thống chỉ nạp đúng 4 Siêu Kỹ Năng Cốt Lõi ở frontmatter (~205 token/lượt)
nhưng vẫn tìm và gọi chuẩn xác 100% mọi mô-đun, script (.py/.jsx/.mjs) và cẩm nang
trong `.agents/skills_modules/` trong < 0.08 giây.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
import unicodedata
from typing import Any


for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")


MODULES_DIR = Path(__file__).resolve().parent
INDEX_PATH = MODULES_DIR / "SKILL_INDEX.json"

# Phân vùng 100% khớp kín 4 Trụ Cột Cốt Lõi (không trùng, không sót 1 mô-đun nào)
PILLAR_MAP: dict[str, set[str]] = {
    "studio-video-motion": {
        # Edit / Motion / VFX / Color / Audio / Talking-Head / TVC / Podcast / LED / Drone
        "after-effects-2027-jsx-studio",
        "capcut-pro-editor",
        "client-feedback-timecode-revision-engine",
        "customer-unboxing-asmr-sensory-director",
        "dao-ly-storytelling-vf",
        "ecommerce-product-360-spin-and-zoom-card",
        "event-gala-award-led-backdrop-architect",
        "hyperframes",
        "hyperframes-cli",
        "hyperframes-registry",
        "kobe-motion-talking-head",
        "livestream-highlight-reels-clipper",
        "lut-color-grading-harmonizer",
        "media-use",
        "mini-course-edtech-microlearning-studio",
        "offline-billboard-ooh-elevator-lcd-studio",
        "podcast-doanh-nhan-bds",
        "podcast-guest-remote-riverside-fixer",
        "premiere-aftereffects-dynamic-link-hub",
        "premiere-pro-master-editor",
        "real-estate-3d-drone-callout-studio",
        "remotion-best-practices",
        "remotion-captions",
        "remotion-create",
        "remotion-docs",
        "remotion-interactivity",
        "remotion-license",
        "remotion-maps",
        "remotion-markup",
        "remotion-multimedia",
        "remotion-render",
        "remotion-saas",
        "remotion-studio",
        "remotion-to-hyperframes",
        "remotion-upgrade",
        "reverse-any-video",
        "studio-multi-brand-voice-and-bgm-mastering-hub",
        "style-sampling",
        "tactile-sfx-foley-architect",
        "talking-head-ngoi-ban",
        "talking-head-v3",
        "tlh-3000-media-vault-curator",
        "tvc-khong-gian-dich-vu",
        "tvc-qc-san-pham",
        "vietnamese-3d-gradient-typography",
        "voice-studio-omnivoice-master",
        "youtube-longform-16x9-architect",
        "youtube-shorts-green-screen-news-commentary",
    },
    "studio-cinema-pharma-ads": {
        # Phim AI, Pharma/Y tế 16 chuyên khoa, Thương mại đa ngành, Viral Ads & TMĐT
        "agency-ad-account-appeal-and-policy-shield",
        "ai-video-account-rotator",
        "an-vuong-daily-autopilot",
        "automotive-showroom-delivery-film-director",
        "b2b-corporate-profile-and-factory-pitch-film",
        "b2b-distributor-dealer-recruitment-video",
        "beauty-salon-hair-color-balayage-tvc",
        "before-after-compliant-transformation-studio",
        "blender-3d-ai-cinema",
        "bone-joint-calcium-senior-care-director",
        "brand-documentary-anniversary-film-director",
        "cardiovascular-blood-flow-omega3-coq10-director",
        "coffee-tea-bakery-artisan-beverage-reels",
        "crisis-pr-brand-trust-shield-director",
        "customer-retention-crm-video-gift-card",
        "dental-orthodontic-smile-journey-studio",
        "derma-cosmetic-cellular-3d-visualizer",
        "digestive-stomach-reflux-visual-director",
        "eye-vision-blue-light-lutein-care-director",
        "facebook-reels-andromeda-ads-architect",
        "fashion-lookbook-editorial-reels-studio",
        "fitness-gym-protein-nutrition-reels",
        "flash-sale-livestream-countdown-promo-engine",
        "fnb-culinary-macro-tvc-director",
        "franchise-chain-store-grand-opening-director",
        "hair-loss-scalp-follicle-recovery-studio",
        "htpm-k6-master-producer",
        "immune-respiratory-throat-seasonal-shield",
        "infinite-canvas-parallel-studio",
        "k4-chuyen-trong-nha-director",
        "kids-education-english-center-enrollment-reels",
        "koc-kol-booking-and-review-director",
        "liver-detox-cooling-herbal-tea-director",
        "luxury-interior-architecture-film-studio",
        "maternal-postpartum-wellness-content-guard",
        "medical-clinic-patient-journey-director",
        "men-vitality-urology-discreet-marketing",
        "metabolic-blood-sugar-weight-balance-director",
        "multi-platform-publish-matrix",
        "pediatric-family-nutrition-compliance-guard",
        "personal-brand-founder-ceo-architect",
        "pet-care-vet-clinic-and-nutrition-reels",
        "pharma-clinic-comment-seeding-and-faq",
        "pharmaceutical-ad-compliance-vn",
        "pharmacy-counter-otc-posm-display-studio",
        "phim-ai-flow-prompt",
        "recruitment-employer-branding-culture-reels",
        "salon-fnb-bds-brand-factory",
        "senior-memory-brain-circulation-director",
        "shopee-lazada-ecommerce-video-studio",
        "short-drama-cliffhanger-series-planner",
        "sleep-stress-neuro-relaxation-wellness",
        "sora-veo-cinematic-director",
        "spa-aesthetic-skin-clinic-tvc-director",
        "tiktok-reels-shorts-algorithm-hook",
        "tiktok-shop-gmvmx-conversion-engine",
        "ugc-testimonial-customer-story-director",
        "viet-han-video-ban-hang",
        "vietnam-hospitality-resort-hotel-tvc",
        "vietnam-seasonal-mega-campaign-engine",
        "vietnam-traditional-herbal-storytelling",
        "viral-3hook-script-architect",
        "wedding-bridal-jewelry-luxury-film-director",
        "youtube-community-zalo-oa-broadcast-repurposer",
    },
    "studio-design-docs": {
        # Photoshop, Mizuki, Retouch, Cutout, Canva, Figma & Tài liệu Agency Office
        "agency-client-deliverables",
        "brand-kit-cutout-vault",
        "canva-brand-autofill-bridge",
        "figma",
        "histogram-curves-degray-clarity",
        "openai-docx",
        "openai-excel-live",
        "openai-pdf",
        "openai-pptx",
        "openai-template-creator",
        "openai-xlsx",
        "photoshop-pro-studio",
        "ps",
        "slideshow",
    },
    "studio-qc-ops": {
        # QC Gate, Zalo Shield, Autopilot V39, Phần cứng & Đồng bộ Drive 2 máy
        "chatgpt-remote-bridge-orchestrator",
        "google-drive-two-way-sync",
        "studio-centennial-100skills-health-doctor",
        "studio-cross-machine-drive-sync-verifier",
        "studio-disaster-recovery-and-project-archiver",
        "studio-hardware-ssd-nvenc-profiler",
        "studio-master-end-to-end-autopilot",
        "studio-prompt-benchmark-and-regression-suite",
        "studio-universal-cli-cookbook-generator",
        "video-qc-auditor",
        "zalo-fb-readonly-intel",
        "zalo-strict-whitelist-guard",
    },
}


def _strip_accents(text: str) -> str:
    nfd = unicodedata.normalize("NFD", text.lower())
    return "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")


def _extract_description(skill_md: Path) -> str:
    if not skill_md.exists():
        return ""
    txt = skill_md.read_text(encoding="utf-8", errors="ignore")
    m = re.search(r"description:\s*[\"']?(.+?)[\"']?\s*$", txt, re.M)
    if m:
        return m.group(1).strip().strip('"').strip("'")
    for line in txt.splitlines():
        s = line.strip()
        if s and not s.startswith("#") and s != "---":
            return s[:180]
    return ""


def _pillar_for_module(slug: str) -> str:
    for pillar, slugs in PILLAR_MAP.items():
        if slug in slugs:
            return pillar
    return "studio-video-motion"


def build_index(write_file_out: bool = True) -> dict[str, Any]:
    """Quét 100% thư mục trong skills_modules/ và tạo chỉ mục JSON gọn nhẹ."""
    disk_dirs = sorted([
        p for p in MODULES_DIR.iterdir()
        if p.is_dir() and not p.name.startswith(".") and p.name != "__pycache__"
    ])
    modules: list[dict[str, Any]] = []
    pillar_counts: dict[str, int] = {k: 0 for k in PILLAR_MAP}
    total_scripts = 0
    total_refs = 0

    for d in disk_dirs:
        slug = d.name
        pillar = _pillar_for_module(slug)
        pillar_counts[pillar] = pillar_counts.get(pillar, 0) + 1
        scripts = sorted([
            str(p.relative_to(d)).replace("\\", "/")
            for p in d.rglob("*")
            if p.is_file()
            and p.suffix.lower() in {".py", ".jsx", ".mjs"}
            and "__pycache__" not in p.parts
        ])
        refs = sorted([
            str(p.relative_to(d)).replace("\\", "/")
            for p in (d / "references").rglob("*")
            if p.is_file()
        ]) if (d / "references").exists() else []
        total_scripts += len(scripts)
        total_refs += len(refs)
        modules.append({
            "slug": slug,
            "pillar": pillar,
            "desc": _extract_description(d / "SKILL.md")[:180],
            "scripts": scripts,
            "refs": refs,
        })

    # Kiểm toán khớp kín 100% với PILLAR_MAP
    disk_set = {d.name for d in disk_dirs}
    mapped_set = set().union(*PILLAR_MAP.values())
    unmapped_on_disk = sorted(disk_set - mapped_set)
    ghost_in_map = sorted(mapped_set - disk_set)
    overlaps = []
    seen: dict[str, str] = {}
    for p_name, slugs in PILLAR_MAP.items():
        for s in slugs:
            if s in seen:
                overlaps.append(f"{s} ({seen[s]} & {p_name})")
            seen[s] = p_name

    payload = {
        "schema_version": 40,
        "module_count": len(modules),
        "script_count": total_scripts,
        "ref_count": total_refs,
        "pillar_counts": pillar_counts,
        "integrity": {
            "unmapped_on_disk": unmapped_on_disk,
            "ghost_in_map": ghost_in_map,
            "overlaps": overlaps,
            "zero_loss_ok": len(unmapped_on_disk) == 0 and len(ghost_in_map) == 0 and len(overlaps) == 0,
        },
        "modules": modules,
    }
    if write_file_out:
        INDEX_PATH.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return payload


def search_index(query: str, pillar: str | None = None, limit: int = 8) -> list[dict[str, Any]]:
    """Tra cứu nhanh mô-đun & công cụ theo từ khóa (có dấu hoặc không dấu)."""
    if not INDEX_PATH.exists():
        data = build_index(write_file_out=True)
    else:
        data = json.loads(INDEX_PATH.read_text(encoding="utf-8"))

    q_norm = _strip_accents(query.strip())
    tokens = [t for t in re.split(r"[\s,;/|_-]+", q_norm) if t]
    scored: list[tuple[int, dict[str, Any]]] = []

    for m in data["modules"]:
        if pillar and m["pillar"] != pillar:
            continue
        hay_slug = _strip_accents(m["slug"])
        hay_desc = _strip_accents(m["desc"])
        hay_files = _strip_accents(" ".join(m["scripts"] + m["refs"]))
        score = 0
        if q_norm and q_norm in hay_slug:
            score += 30
        if q_norm and q_norm in hay_files:
            score += 20
        for tok in tokens:
            if tok in hay_slug:
                score += 10
            if tok in hay_files:
                score += 6
            if tok in hay_desc:
                score += 4
        if score > 0:
            scored.append((score, m))

    scored.sort(key=lambda x: (-x[0], x[1]["slug"]))
    return [m for _, m in scored[:limit]]


def run_self_test() -> int:
    data = build_index(write_file_out=True)
    integ = data["integrity"]
    checks = [
        ("01_zero_unmapped_modules", len(integ["unmapped_on_disk"]) == 0, str(integ["unmapped_on_disk"])),
        ("02_zero_ghost_modules", len(integ["ghost_in_map"]) == 0, str(integ["ghost_in_map"])),
        ("03_zero_pillar_overlaps", len(integ["overlaps"]) == 0, str(integ["overlaps"])),
        ("04_all_138_modules_indexed", data["module_count"] >= 138, f"modules={data['module_count']}"),
        ("05_all_650_plus_scripts_indexed", data["script_count"] >= 650, f"scripts={data['script_count']}"),
        ("06_search_dark_amber_v38", any(m["slug"] == "style-sampling" for m in search_index("dark amber")), "style-sampling"),
        ("07_search_director_v39", any(m["slug"] == "studio-master-end-to-end-autopilot" for m in search_index("director brain")), "autopilot"),
        ("08_search_bds_drone_v36", any(m["slug"] == "real-estate-3d-drone-callout-studio" for m in search_index("flycam bds")), "bds_drone"),
        ("09_search_mizuki_ps", any(m["slug"] == "photoshop-pro-studio" for m in search_index("retouch font photoshop")), "ps"),
        ("10_search_avpm_zalo", any(m["slug"] == "an-vuong-daily-autopilot" for m in search_index("an vuong avpm")), "avpm"),
    ]
    passed = sum(1 for _, ok, _ in checks if ok)
    for name, ok, detail in checks:
        print(f"[{'PASS' if ok else 'FAIL'}] {name} :: {detail}")
    print(f"Pillars: {data['pillar_counts']} | Total modules={data['module_count']} | Scripts={data['script_count']} | Refs={data['ref_count']}")
    if passed == len(checks):
        print("SELF_TEST_OK")
        return 0
    return 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Full Studio Compact Skill Indexer & Fast Finder")
    parser.add_argument("query", nargs="?", default="", help="Từ khóa tìm mô-đun/script/bible")
    parser.add_argument("--pillar", choices=sorted(PILLAR_MAP.keys()), default=None)
    parser.add_argument("--rebuild", action="store_true")
    parser.add_argument("--limit", type=int, default=8)
    parser.add_argument("--self-test", action="store_true")
    args = parser.parse_args(argv)

    if args.self_test:
        return run_self_test()
    if args.rebuild or not args.query:
        data = build_index(write_file_out=True)
        print(json.dumps({
            "module_count": data["module_count"],
            "script_count": data["script_count"],
            "ref_count": data["ref_count"],
            "pillar_counts": data["pillar_counts"],
            "integrity": data["integrity"],
        }, ensure_ascii=False, indent=2))
        return 0 if data["integrity"]["zero_loss_ok"] else 1

    hits = search_index(args.query, pillar=args.pillar, limit=args.limit)
    for h in hits:
        print(f"[{h['pillar']}] {h['slug']} ({len(h['scripts'])} scripts, {len(h['refs'])} refs)")
        if h["desc"]:
            print(f"  desc: {h['desc']}")
        if h["scripts"]:
            print(f"  scripts: {', '.join(h['scripts'][:6])}{' ...' if len(h['scripts']) > 6 else ''}")
        if h["refs"]:
            print(f"  refs: {', '.join(h['refs'][:4])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
