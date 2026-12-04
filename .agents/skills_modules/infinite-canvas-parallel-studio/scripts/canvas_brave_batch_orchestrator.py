# -*- coding: utf-8 -*-
"""Canvas × Brave batch orchestrator (Skill V9 #53 infinite-canvas-parallel-studio).

Validates a jobs JSON and builds an execution manifest for parallel image/video
generation through Infinite Canvas (127.0.0.1:17371) + Brave CDP (:9333).

Rules enforced:
  - parallel background tabs (workers) <= 5 (ChatGPT HTPM image mode: 3 tabs)
  - <= 3 Ingredients (@mention reference nodes) per scene
  - anti fake-box: has_product=True requires sku_ref (SP_*_CUTOUT.png)
  - video: 2 independent renders per scene (9:16 root + 16:9 in Ngang\\)
  - round-robin distribution over queues gemini-u0..u9 or HTPM-tab1..3

Exit codes: 0 ok, 1 input/arg error, 2 some jobs blocked.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

MAX_TABS = 5
MAX_INGREDIENTS = 3
HTPM_TABS = 3
CANVAS_AGENT = "http://127.0.0.1:17371"
BRAVE_CDP = "http://127.0.0.1:9333"
HTPM_PROJECT_URL = "https://chatgpt.com/g/g-p-6b093335deb88191accc76e34088233f/project"
GEMINI_ACCOUNTS = [f"gemini-u{i}" for i in range(10)]
FLOW_ACCOUNTS = ["flow-capcutvid274", "flow-hangndna"]
IMAGE_FALLBACK = ["chatgpt::chatgpt-image", "gemini::gemini-image",
                  "flow::flow-nano-banana-pro", "muse::muse-image"]
VIDEO_FORMATS = [
    {"aspect": "9:16", "size": "1080x1920", "subdir": ""},
    {"aspect": "16:9", "size": "1920x1080", "subdir": "Ngang"},
]


class InputError(Exception):
    pass


def validate_job(job: dict, mode: str) -> list[str]:
    errs: list[str] = []
    if not isinstance(job, dict):
        return ["JOB_NOT_OBJECT"]
    if not str(job.get("id", "")).strip():
        errs.append("MISSING_ID")
    if not str(job.get("prompt", "")).strip():
        errs.append("MISSING_PROMPT")
    ingredients = job.get("ingredients", []) or []
    if not isinstance(ingredients, list):
        errs.append("INGREDIENTS_NOT_LIST")
    elif len(ingredients) > MAX_INGREDIENTS:
        errs.append(f"TOO_MANY_INGREDIENTS({len(ingredients)}>{MAX_INGREDIENTS})")
    if job.get("has_product"):
        sku = str(job.get("sku_ref", "") or "").strip()
        if not sku:
            errs.append("BLOCKED_NO_SKU_REF")
        elif not Path(sku).name.upper().startswith("SP_") or "CUTOUT" not in sku.upper():
            errs.append("BLOCKED_SKU_REF_NOT_CUTOUT")
    if mode == "video":
        sec = job.get("seconds", 4)
        if not isinstance(sec, (int, float)) or not (1 <= sec <= 10):
            errs.append(f"BAD_SECONDS({sec})")
    return errs


def build_manifest(data: dict, mode: str, workers: int) -> dict:
    if mode not in ("image", "video"):
        raise InputError(f"mode khong hop le: {mode}")
    if not isinstance(workers, int) or workers < 1:
        raise InputError("workers phai >= 1")
    if workers > MAX_TABS:
        raise InputError(f"workers={workers} vuot gioi han {MAX_TABS} tab song song")
    jobs = data.get("jobs") if isinstance(data, dict) else None
    if not isinstance(jobs, list) or not jobs:
        raise InputError("jobs-json phai co mang 'jobs' khong rong")

    eff_workers = min(workers, HTPM_TABS) if mode == "image" else workers
    if mode == "image":
        queues = [f"HTPM-tab{i + 1}" for i in range(eff_workers)]
    else:
        # chia deu 10 nick Gemini cho cac worker (moi worker so huu 1 nhom nick)
        queues = [f"worker{w + 1}" for w in range(eff_workers)]
        gemini_by_worker = {q: GEMINI_ACCOUNTS[i::eff_workers] for i, q in enumerate(queues)}

    out_dir = data.get("out_dir", "")
    planned, blocked, seen = [], [], set()
    for idx, job in enumerate(jobs):
        errs = validate_job(job, mode)
        jid = str(job.get("id", f"#{idx}")) if isinstance(job, dict) else f"#{idx}"
        if jid in seen:
            errs.append("DUPLICATE_ID")
        seen.add(jid)
        if errs:
            blocked.append({"id": jid, "errors": errs})
            continue
        q = queues[len(planned) % eff_workers]
        base = {
            "id": jid,
            "prompt": job["prompt"],
            "worker": q,
            "tab_open": "createBackgroundPage",
            "ingredients": list(job.get("ingredients", []) or []),
            "sku_ref": job.get("sku_ref"),
        }
        if mode == "image":
            base.update({
                "queue": q,
                "provider_chain": IMAGE_FALLBACK,
                "chatgpt_project_url": HTPM_PROJECT_URL,
                "delete_conversation_after_download": True,
            })
            planned.append(base)
        else:
            for fmt in VIDEO_FORMATS:
                item = dict(base)
                item.update({
                    "render_id": f"{jid}_{fmt['aspect'].replace(':', 'x')}",
                    "aspect": fmt["aspect"],
                    "size": fmt["size"],
                    "out_subdir": fmt["subdir"],
                    "out_path": str(Path(out_dir) / fmt["subdir"]) if out_dir else fmt["subdir"],
                    "seconds": job.get("seconds", 4),
                    "videoMode": "reference",
                    "queue": gemini_by_worker[q],
                    "fallback_chain": FLOW_ACCOUNTS + ["muse::muse-video"],
                })
                planned.append(item)

    return {
        "schema": "infinite-canvas-parallel-studio/manifest@v9",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "project": data.get("project", ""),
        "mode": mode,
        "workers": eff_workers,
        "endpoints": {"canvas_agent": CANVAS_AGENT, "brave_cdp": BRAVE_CDP},
        "post_export": "cleanup_exported_canvas_nodes",
        "summary": {"jobs_in": len(jobs), "planned": len(planned), "blocked": len(blocked)},
        "planned": planned,
        "blocked": blocked,
    }


def self_test() -> int:
    data = {
        "project": "selftest",
        "out_dir": "C:\\AI\\full studio\\scratch\\selftest",
        "jobs": [
            {"id": "S01", "prompt": "a", "seconds": 4, "has_product": True,
             "sku_ref": "SP_LTPLUS_CUTOUT.png", "ingredients": ["n1", "n2", "n3"]},
            {"id": "S02", "prompt": "b", "seconds": 3},
            {"id": "S03", "prompt": "c", "has_product": True},                      # no sku
            {"id": "S04", "prompt": "d", "ingredients": ["1", "2", "3", "4"]},      # >3
            {"id": "S05", "prompt": "e", "has_product": True, "sku_ref": "box.png"},  # not cutout
            {"id": "S02", "prompt": "dup"},                                          # duplicate
        ],
    }
    checks = []
    m = build_manifest(data, "video", 3)
    checks.append(("video planned 2 scenes x2 formats", m["summary"]["planned"] == 4))
    checks.append(("video blocked 4", m["summary"]["blocked"] == 4))
    errs = {b["id"]: b["errors"] for b in m["blocked"]}
    checks.append(("no sku blocked", "BLOCKED_NO_SKU_REF" in errs.get("S03", [])))
    checks.append(("ingredients>3 blocked", any("TOO_MANY" in e for e in errs.get("S04", []))))
    checks.append(("fake box blocked", "BLOCKED_SKU_REF_NOT_CUTOUT" in errs.get("S05", [])))
    checks.append(("aspects 9:16 + 16:9", {p["aspect"] for p in m["planned"]} == {"9:16", "16:9"}))
    checks.append(("16:9 into Ngang", all(p["out_subdir"] == "Ngang" for p in m["planned"] if p["aspect"] == "16:9")))
    checks.append(("background tabs only", all(p["tab_open"] == "createBackgroundPage" for p in m["planned"])))
    checks.append(("reference mode", all(p["videoMode"] == "reference" for p in m["planned"])))
    all_q = sorted({a for p in m["planned"] for a in p["queue"]})
    checks.append(("gemini queues subset u0..u9", set(all_q) <= set(GEMINI_ACCOUNTS)))
    m3 = build_manifest({"jobs": [{"id": f"J{i}", "prompt": "x"} for i in range(10)]}, "video", 3)
    union = set()
    for p in m3["planned"]:
        union |= set(p["queue"])
    checks.append(("all 10 gemini accounts covered", union == set(GEMINI_ACCOUNTS)))
    checks.append(("fallback capcutvid274 first", m["planned"][0]["fallback_chain"][0] == "flow-capcutvid274"))

    mi = build_manifest({"jobs": [{"id": f"I{i}", "prompt": "x"} for i in range(9)]}, "image", 5)
    checks.append(("image capped at 3 HTPM tabs", mi["workers"] == 3))
    counts = {}
    for p in mi["planned"]:
        counts[p["queue"]] = counts.get(p["queue"], 0) + 1
    checks.append(("image even split 3/3/3", sorted(counts.values()) == [3, 3, 3]))
    checks.append(("delete chat after download", all(p["delete_conversation_after_download"] for p in mi["planned"])))

    try:
        build_manifest(data, "video", 6)
        checks.append(("workers>5 rejected", False))
    except InputError:
        checks.append(("workers>5 rejected", True))

    # round-trip through CLI main with temp files
    with tempfile.TemporaryDirectory() as td:
        jp = os.path.join(td, "jobs.json")
        mp = os.path.join(td, "manifest.json")
        with open(jp, "w", encoding="utf-8") as f:
            json.dump({"jobs": [{"id": "A", "prompt": "Chị Hằng tư vấn", "seconds": 4}]}, f, ensure_ascii=False)
        rc = run(jp, "video", 2, mp)
        with open(mp, encoding="utf-8") as f:
            mm = json.load(f)
        checks.append(("cli roundtrip exit 0 + utf8", rc == 0 and mm["planned"][0]["prompt"] == "Chị Hằng tư vấn"))

    failed = [n for n, ok in checks if not ok]
    for n, ok in checks:
        print(f"[{'PASS' if ok else 'FAIL'}] {n}")
    if failed:
        print(f"SELF_TEST_FAIL ({len(failed)}/{len(checks)})")
        return 1
    print(f"SELF_TEST_OK ({len(checks)}/{len(checks)} checks)")
    return 0


def run(jobs_json: str, mode: str, workers: int, out_manifest: str | None) -> int:
    with open(jobs_json, encoding="utf-8-sig") as f:
        data = json.load(f)
    manifest = build_manifest(data, mode, workers)
    text = json.dumps(manifest, ensure_ascii=False, indent=2)
    if out_manifest:
        Path(out_manifest).parent.mkdir(parents=True, exist_ok=True)
        Path(out_manifest).write_text(text, encoding="utf-8")
        s = manifest["summary"]
        print(f"MANIFEST_WRITTEN {out_manifest} planned={s['planned']} blocked={s['blocked']}")
    else:
        print(text)
    for b in manifest["blocked"]:
        print(f"BLOCKED {b['id']}: {', '.join(b['errors'])}", file=sys.stderr)
    return 2 if manifest["blocked"] else 0


def main(argv: list[str] | None = None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Infinite Canvas × Brave parallel batch orchestrator (V9)")
    ap.add_argument("--jobs-json", help="duong dan jobs.json")
    ap.add_argument("--workers", type=int, default=3, help="so tab nen song song (1..5, mac dinh 3)")
    ap.add_argument("--mode", choices=["image", "video"], default="video")
    ap.add_argument("--out-manifest", help="ghi manifest thuc thi ra file")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)
    if a.self_test:
        return self_test()
    if not a.jobs_json:
        ap.error("can --jobs-json (hoac --self-test)")
    try:
        return run(a.jobs_json, a.mode, a.workers, a.out_manifest)
    except (InputError, OSError, json.JSONDecodeError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
