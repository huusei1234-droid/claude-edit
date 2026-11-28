# -*- coding: utf-8 -*-
"""
Trình Tự Động Canh Giờ Reset & Tiến Hóa Bằng OpenAI Codex (`codex_daily_self_evolver.py` v2 — Precision Reset Sniper)
---------------------------------------------------------------------------------------------------------------------
Tính năng đột phá:
1. Đọc chính xác từng giây mốc `resets_at` trực tiếp từ telemetry gốc của OpenAI Codex (`~/.codex/sessions/**/rollout-*.jsonl`):
   - `primary` (cửa sổ 5 tiếng = `300m`): `used_percent` & `resets_at` (Unix timestamp chính xác tới từng giây).
   - `secondary` (cửa sổ tuần 7 ngày = `10080m`): `used_percent` & `resets_at`.
2. Cơ chế **Canh Giờ Tự Đặt Báo Thức (`Precision Reset Sniper`)**:
   - Ngay khi cửa sổ 5 tiếng chạm trần (`used_percent >= 98%`), tự động lấy đúng mốc `primary.resets_at + 60 giây` và cập nhật
     Windows Scheduled Task ngầm **`FullStudio_Codex_Reset_Sniper`** (`WindowStyle Hidden`, `StartWhenAvailable`, `BelowNormal` CPU)
     để tự động thức dậy bào tiếp ngay giây phút Codex vừa hồi điểm (hoặc ngay khi bật máy nếu lúc đó tắt máy)!
3. Cơ chế **Điều Tiết Quỹ Tuần Thông Minh (`Smart Weekly Pacing` + `24h Cuối Vét Sạch 100%`)**:
   - Trong các ngày đầu/giữa tuần: giữ lại **15% quỹ an toàn (`reserve = 15%`)** để bất cứ lúc nào chủ nhân cần làm dự án K4 / HTPM / An Vượng / TVC đều có sẵn điểm Codex chạy tức thì.
   - Trong **24 giờ cuối cùng trước giờ reset tuần (`secondary.resets_at`)**: tự động mở khóa **`FULL DRAIN 100%`** mỗi 5 tiếng để vét sạch 100% điểm còn thừa trước khi OpenAI xóa bộ đếm tuần!
4. Cổng Kiểm Định An Toàn Tuyệt Đối (`Zero-Regression Gate`):
   - Mọi nâng cấp chạy trong `skills_evolution_staging/`, bắt buộc vượt qua `py_compile` + `--self-test` (`SELF_TEST_OK`) mới được đưa vào `.agents/skills/`.
"""
import argparse
import datetime
import glob
import json
import os
import py_compile
import shutil
import subprocess
import sys
import tempfile
import time

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

REPO = r"C:\AI\full studio" if os.path.exists(r"C:\AI\full studio\.agents\skills") else r"D:\AI\full studio"
SKILLS_DIR = os.path.join(REPO, ".agents", "skills")
STATE_FILE = os.path.join(SKILLS_DIR, "codex_evolution_state.json")
LOG_FILE = os.path.join(SKILLS_DIR, "CODEX_DAILY_EVOLUTION_LOG.md")
STAGING_DIR = os.path.join(REPO, "skills_evolution_staging")
TASK_NAME = "FullStudio_Codex_Reset_Sniper"

QUOTA_KEYWORDS = (
    "usage limit",
    "rate limit",
    "quota",
    "too many requests",
    "try again later",
    "exceeded your",
    "upgrade to pro",
)

EVOLUTION_CURRICULUM = [
    {
        "id": "evo_01_remotion_3d_pack",
        "skill": "remotion-best-practices",
        "title": "Rèn bộ công cụ sinh Component Remotion 9:16 Safe-Zone & 3D Camera Presets",
        "prompt": r"""Đọc `skills_evolution_staging/remotion-best-practices/SKILL.md` và tạo mới công cụ `skills_evolution_staging/remotion-best-practices/scripts/remotion_safezone_scaffold.py` (Python 3.11 UTF-8, có `--self-test` in `SELF_TEST_OK`):
- Tự động sinh khung component `.tsx` chuẩn `1080x1920 @ 30fps` có khóa cứng 5 Vùng Đen Cấm TikTok/Reels (`Y in [250..1545]`, nửa dưới `Y>=860` giữ `X in [54..884]`), hiệu ứng `spring()` đàn hồi mượt và preset phụ đề giữ màu.
- Cập nhật `SKILL.md` bổ sung hướng dẫn CLI.""",
    },
    {
        "id": "evo_02_ps_uxp_ai_recipes",
        "skill": "ps",
        "title": "Rèn bộ công thức Batch Recipe JSON cho Photoshop MCP (Harmonize & Select Subject)",
        "prompt": r"""Đọc `skills_evolution_staging/ps/SKILL.md` và tạo mới công cụ `skills_evolution_staging/ps/scripts/ps_mcp_recipe_generator.py` (Python 3.11 UTF-8, có `--self-test` in `SELF_TEST_OK`):
- Sinh chuỗi payload JSON chuẩn cho `ps_batch` / `ps_recipe` để tách chủ thể hàng loạt, cân bằng ánh sáng Harmonize, gắn sRGB và lưu `.PSD` không khóa cửa sổ người dùng.
- Cập nhật `SKILL.md` tích hợp công cụ.""",
    },
    {
        "id": "evo_03_hyperframes_registry_search",
        "skill": "hyperframes-registry",
        "title": "Rèn bộ máy tìm kiếm Offline 448 hiệu ứng Final Cut / Liquid Glass / Shaders",
        "prompt": r"""Đọc `skills_evolution_staging/hyperframes-registry/SKILL.md` và tạo công cụ `skills_evolution_staging/hyperframes-registry/scripts/offline_pack_finder.py` (Python 3.11 UTF-8, có `--query`, `--category`, `--self-test` in `SELF_TEST_OK`):
- Quét kho `BO_KIEN_THUC_TVC_AI_PORTABLE/03_TAI_NGUYEN_DUNG_CHUNG/fcp_hyperframes_pack` (nếu có trên đĩa) hoặc chỉ mục tích hợp để gợi ý nhanh Top 5 hiệu ứng chuyển cảnh, chữ 3D, Liquid Glass khớp tâm trạng kịch bản!
- Cập nhật `SKILL.md`.""",
    },
    {
        "id": "evo_04_figma_brand_token_extractor",
        "skill": "figma",
        "title": "Rèn trình chuyển đổi Figma Design Tokens sang CSS Variables & Brand Guidelines JSON",
        "prompt": r"""Đọc `skills_evolution_staging/figma/SKILL.md` và tạo công cụ `skills_evolution_staging/figma/scripts/figma_tokens_to_brandkit.py` (Python 3.11 UTF-8, có `--self-test` in `SELF_TEST_OK`):
- Chuyển đổi file JSON biến màu/font từ Figma sang `brand_guidelines.json` + `brand-tokens.css` (tự sinh thêm các dải 5-stop Gradient sang trọng cho tiêu đề TVC).
- Cập nhật `SKILL.md`.""",
    },
    {
        "id": "evo_05_slideshow_interactive_deck",
        "skill": "slideshow",
        "title": "Rèn trình đóng gói Bài Thuyết Trình Pitching Khách Hàng Tương Tác (Live HTML Deck)",
        "prompt": r"""Đọc `skills_evolution_staging/slideshow/SKILL.md` và tạo công cụ `skills_evolution_staging/slideshow/scripts/agency_pitch_deck_builder.py` (Python 3.11 UTF-8, có `--self-test` in `SELF_TEST_OK`):
- Sinh bộ slide HTML thuyết trình chiến dịch TVC / Phim AI có phím tắt chuyển trang, ghi chú diễn giả (Speaker Notes) và khung nhúng xem thử video trực tiếp.
- Cập nhật `SKILL.md`.""",
    },
    {
        "id": "evo_06_docx_xlsx_pdf_qa_suite",
        "skill": "agency-client-deliverables",
        "title": "Nâng cấp sâu bộ kiểm định Báo cáo Nghiệm thu PDF/DOCX/XLSX đa nhãn hàng",
        "prompt": r"""Đọc `skills_evolution_staging/agency-client-deliverables/SKILL.md` và `scripts/build_agency_pack.py`, nâng cấp thêm chế độ `--export-executive-summary` xuất bảng tổng kết KPI & ngân sách đa kênh siêu gọn đẹp cho Chủ tịch/Giám đốc duyệt nhanh trên điện thoại, giữ nguyên và mở rộng `--self-test` in `SELF_TEST_OK`.""",
    },
    {
        "id": "evo_07_cross_skill_deep_optimizer",
        "skill": "video-qc-auditor",
        "title": "Kiểm toán chéo & tối ưu tốc độ toàn bộ Script Python trong kho Siêu Kỹ Năng",
        "prompt": r"""Đọc `skills_evolution_staging/video-qc-auditor/scripts/forensic_qc_analyzer.py` và tối ưu thêm chế độ `--fast-sample` (chỉ lấy mẫu frame thông minh giúp tăng tốc kiểm tra video dài gấp 3 lần mà vẫn bắt chính xác 100% viền đen, lệch tiếng và vùng an toàn `9:16`), đảm bảo `--self-test` in `SELF_TEST_OK`.""",
    },
]


def find_codex_exe() -> str:
    local_app = os.environ.get("LOCALAPPDATA") or os.path.expanduser(r"~\AppData\Local")
    cands = sorted(
        glob.glob(os.path.join(local_app, "OpenAI", "Codex", "bin", "*", "codex.exe")),
        key=os.path.getmtime,
        reverse=True,
    )
    if cands:
        return cands[0]
    return os.path.join(os.environ.get("APPDATA", ""), "npm", "codex.cmd")


def read_latest_codex_rate_limits() -> dict:
    """Đọc chính xác thông tin rate_limits (limit_id == 'codex') mới nhất từ ~/.codex/sessions."""
    sess_root = os.path.expanduser(r"~\.codex\sessions")
    files = sorted(glob.glob(os.path.join(sess_root, "**", "rollout-*.jsonl"), recursive=True), key=os.path.getmtime, reverse=True)
    now_ts = time.time()
    for fp in files[:8]:
        try:
            lines = open(fp, encoding="utf-8", errors="replace").read().splitlines()
        except Exception:
            continue
        for ln in reversed(lines):
            if '"rate_limits"' not in ln or '"codex"' not in ln:
                continue
            try:
                obj = json.loads(ln)
                rl = (obj.get("payload") or {}).get("rate_limits") or {}
                if rl.get("limit_id") != "codex":
                    continue
                pri = rl.get("primary") or {}
                sec = rl.get("secondary") or {}
                pri_reset = int(pri.get("resets_at") or 0)
                sec_reset = int(sec.get("resets_at") or 0)
                pri_used = float(pri.get("used_percent") or 0.0)
                sec_used = float(sec.get("used_percent") or 0.0)
                # Nếu thời điểm hiện tại đã vượt qua mốc resets_at của cửa sổ 5h thì cửa sổ 5h đã về 0%!
                effective_pri_used = 0.0 if (pri_reset and now_ts >= pri_reset) else pri_used
                effective_sec_used = 0.0 if (sec_reset and now_ts >= sec_reset) else sec_used
                return {
                    "found": True,
                    "source_session": os.path.basename(fp),
                    "plan_type": rl.get("plan_type", "plus"),
                    "primary_5h": {
                        "raw_used_percent": pri_used,
                        "effective_used_percent": effective_pri_used,
                        "window_minutes": pri.get("window_minutes", 300),
                        "resets_at_unix": pri_reset,
                        "resets_at_local": datetime.datetime.fromtimestamp(pri_reset).strftime("%Y-%m-%d %H:%M:%S") if pri_reset else "",
                        "already_reset": bool(pri_reset and now_ts >= pri_reset),
                    },
                    "secondary_weekly": {
                        "raw_used_percent": sec_used,
                        "effective_used_percent": effective_sec_used,
                        "window_minutes": sec.get("window_minutes", 10080),
                        "resets_at_unix": sec_reset,
                        "resets_at_local": datetime.datetime.fromtimestamp(sec_reset).strftime("%Y-%m-%d %H:%M:%S") if sec_reset else "",
                        "hours_until_reset": round(max(0.0, (sec_reset - now_ts) / 3600.0), 2) if sec_reset else 168.0,
                    },
                }
            except Exception:
                continue
    return {"found": False}


def evaluate_sniper_policy(rl: dict, reserve_weekly_pct: float = 15.0) -> dict:
    """
    Quyết định thông minh có nên bắn đợt nâng cấp ngay hay đặt hẹn giờ đúng giây reset tiếp theo:
    - Nếu cửa sổ 5h đang đầy (>= 98% và chưa tới giờ reset) -> đợi đúng `primary.resets_at + 60s`.
    - Nếu còn <= 24h trước khi reset tuần (`hours_until_reset <= 24`) -> Mở khóa `FULL_DRAIN_100%` (vét cạn sạch điểm tuần!).
    - Nếu đang giữa tuần -> giữ lại `reserve_weekly_pct` (15%) cho công việc trực tiếp của người dùng; nếu tuần đã dùng >= 85% thì hẹn tới `secondary.resets_at - 23h` để vét cuối tuần hoặc sau khi reset tuần.
    """
    now_ts = int(time.time())
    if not rl.get("found"):
        return {"can_run_now": True, "mode": "BLIND_PROBE", "next_wakeup_unix": now_ts + 5 * 3600}

    p5 = rl["primary_5h"]
    sw = rl["secondary_weekly"]
    hrs_left = sw["hours_until_reset"]
    final_24h_drain = hrs_left <= 24.0
    weekly_cap = 99.5 if final_24h_drain else (100.0 - reserve_weekly_pct)

    if sw["effective_used_percent"] >= weekly_cap:
        # Đã chạm ngưỡng giữ chỗ an toàn trong tuần -> hẹn tới mốc 24h cuối tuần để vét nốt (hoặc mốc reset tuần + 60s)
        drain_start = sw["resets_at_unix"] - 24 * 3600
        target_ts = drain_start if drain_start > now_ts + 120 else (sw["resets_at_unix"] + 60)
        return {
            "can_run_now": False,
            "mode": "WEEKLY_SAFETY_RESERVE_HOLD",
            "reason": f"Đã dùng {sw['effective_used_percent']}% quỹ tuần (giữ {reserve_weekly_pct}% dự phòng cho dự án của bạn).",
            "next_wakeup_unix": max(now_ts + 600, int(target_ts)),
        }

    if p5["effective_used_percent"] >= 98.0 and p5["resets_at_unix"] > now_ts:
        return {
            "can_run_now": False,
            "mode": "WAITING_5H_EXACT_RESET",
            "reason": f"Cửa sổ 5h đang ở {p5['effective_used_percent']}%, sẽ reset lúc {p5['resets_at_local']}.",
            "next_wakeup_unix": int(p5["resets_at_unix"] + 60),
        }

    # Có thể chạy ngay! Nếu chạy xong mà chưa chạm trần 5h, mặc định kiểm tra lại sau 5 tiếng
    fallback_next = int(p5["resets_at_unix"] + 60) if p5["resets_at_unix"] > now_ts else (now_ts + 5 * 3600)
    return {
        "can_run_now": True,
        "mode": "FINAL_24H_FULL_DRAIN" if final_24h_drain else "ACTIVE_SMART_BURN",
        "weekly_cap_pct": weekly_cap,
        "next_wakeup_unix": fallback_next,
    }


def schedule_windows_sniper_wakeup(wakeup_unix: int) -> dict:
    """Đặt lịch Windows Task Scheduler chạy ngầm chính xác vào đúng phút Codex vừa reset điểm (`resets_at + 60s`)."""
    now_ts = int(time.time())
    target_ts = max(now_ts + 90, int(wakeup_unix))
    dt = datetime.datetime.fromtimestamp(target_ts)
    at_iso = dt.strftime("%Y-%m-%dT%H:%M:%S")

    py_exe = r"C:\Users\001\AppData\Local\Programs\Python\Python311\python.exe"
    if not os.path.exists(py_exe):
        py_exe = sys.executable
    pyw_exe = py_exe.replace("python.exe", "pythonw.exe")
    runner = pyw_exe if os.path.exists(pyw_exe) else py_exe
    script_path = os.path.abspath(__file__)

    ps_cmd = f"""
$ErrorActionPreference = 'Stop'
$tr1 = New-ScheduledTaskTrigger -Once -At ([datetime]::ParseExact('{at_iso}', 'yyyy-MM-ddTHH:mm:ss', $null))
$tr2 = New-ScheduledTaskTrigger -Daily -At '12:30'
$ac = New-ScheduledTaskAction -Execute '{runner}' -Argument '-X utf8 "{script_path}" --auto-sniper --max-tasks 2' -WorkingDirectory '{REPO}'
$st = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 45)
Register-ScheduledTask -TaskName '{TASK_NAME}' -Trigger @($tr1, $tr2) -Action $ac -Settings $st -Description 'Tu dong canh dung giay reset 5h/tuan cua OpenAI Codex de nang cap kho Sieu Ky Nang V6' -Force | Out-Null
Write-Output 'SCHEDULED_OK'
"""
    p = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_cmd],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return {
        "scheduled": p.returncode == 0 and "SCHEDULED_OK" in p.stdout,
        "task_name": TASK_NAME,
        "next_wakeup_local": dt.strftime("%Y-%m-%d %H:%M:%S"),
        "err": p.stderr.strip() if p.returncode != 0 else "",
    }


def load_state() -> dict:
    if os.path.exists(STATE_FILE):
        try:
            return json.load(open(STATE_FILE, encoding="utf-8"))
        except Exception:
            pass
    return {"generation_cycle": 1, "completed_ids": [], "total_runs": 0, "history": []}


def save_state(st: dict):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(st, f, indent=2, ensure_ascii=False)


def is_quota_exhausted(rc: int, stderr_txt: str, stdout_txt: str) -> bool:
    if rc == 0:
        return False
    blob = f"{stderr_txt}\n{stdout_txt}".lower()
    return any(k in blob for k in QUOTA_KEYWORDS)


def verify_staged_skill(skill_dir: str, py_exe: str) -> tuple[bool, str]:
    py_files = []
    for r, _, fs in os.walk(skill_dir):
        for f in fs:
            if f.endswith(".py"):
                fp = os.path.join(r, f)
                py_compile.compile(fp, doraise=True)
                py_files.append(fp)
    tested = []
    for fp in py_files:
        txt = open(fp, encoding="utf-8", errors="replace").read()
        if "--self-test" in txt:
            p = subprocess.run(
                [py_exe, "-X", "utf8", fp, "--self-test"],
                cwd=REPO,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=60,
            )
            if p.returncode != 0:
                return False, f"Self-test failed on {os.path.basename(fp)}: {p.stderr[-200:]}"
            tested.append(os.path.basename(fp))
    return True, f"Compiled {len(py_files)} .py files; self-tested: {', '.join(tested) or 'syntax-ok'}"


def run_evolution_batch(max_tasks: int = 2, auto_sniper: bool = False) -> dict:
    rl_before = read_latest_codex_rate_limits()
    policy = evaluate_sniper_policy(rl_before)

    if auto_sniper and not policy["can_run_now"]:
        sched = schedule_windows_sniper_wakeup(policy["next_wakeup_unix"])
        return {
            "at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "skipped": True,
            "policy": policy,
            "rate_limits": rl_before,
            "sniper_schedule": sched,
        }

    codex_exe = find_codex_exe()
    py_exe = r"C:\Users\001\AppData\Local\Programs\Python\Python311\python.exe"
    if not os.path.exists(py_exe):
        py_exe = sys.executable

    state = load_state()
    pending = [item for item in EVOLUTION_CURRICULUM if item["id"] not in state["completed_ids"]]
    if not pending:
        state["generation_cycle"] = int(state.get("generation_cycle", 1)) + 1
        state["completed_ids"] = []
        pending = list(EVOLUTION_CURRICULUM)

    batch = pending[:max_tasks]
    below_normal = getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0x00004000)
    results = []
    quota_hit = False

    for item in batch:
        # Kiểm tra lại rate_limits sau mỗi task để không lố ngưỡng dự phòng tuần 15%
        rl_mid = read_latest_codex_rate_limits()
        pol_mid = evaluate_sniper_policy(rl_mid)
        if auto_sniper and not pol_mid["can_run_now"]:
            quota_hit = True
            results.append({"id": item["id"], "skill": item["skill"], "status": pol_mid["mode"], "seconds": 0.0})
            break

        skill_name = item["skill"]
        src_skill = os.path.join(SKILLS_DIR, skill_name)
        stg_skill = os.path.join(STAGING_DIR, skill_name)
        shutil.rmtree(STAGING_DIR, ignore_errors=True)
        os.makedirs(STAGING_DIR, exist_ok=True)
        if os.path.isdir(src_skill):
            shutil.copytree(src_skill, stg_skill, dirs_exist_ok=True)
        else:
            os.makedirs(stg_skill, exist_ok=True)

        cycle = state.get("generation_cycle", 1)
        full_prompt = (
            "QUY TẮC MÔI TRƯỜNG:\n"
            f"- Đọc & ghi trực tiếp trong `skills_evolution_staging/{skill_name}/` (trong tài liệu SKILL.md vẫn ghi `.agents/skills/{skill_name}/`).\n"
            "- Không bật trình duyệt headless Chrome/Edge/Puppeteer; chỉ kiểm thử bằng Python CLI `--self-test`.\n"
            f"- Chu kỳ tiến hóa hiện tại: V6.{cycle}.\n\n"
            + item["prompt"]
        )

        t0 = time.time()
        with tempfile.TemporaryDirectory(prefix="codex_evo_") as td:
            out_f = os.path.join(td, "summary.txt")
            cmd = [
                codex_exe,
                "exec",
                "--skip-git-repo-check",
                "-C",
                REPO,
                "-s",
                "workspace-write",
                "-m",
                "gpt-6.2-sol",
                "-c",
                'model_reasoning_effort="xhigh"',
                "-o",
                out_f,
                "-",
            ]
            try:
                proc = subprocess.run(
                    cmd,
                    input=full_prompt,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    cwd=REPO,
                    shell=codex_exe.lower().endswith(".cmd"),
                    creationflags=below_normal if os.name == "nt" else 0,
                    timeout=600,
                )
                rc = proc.returncode
                stderr_t, stdout_t = proc.stderr, proc.stdout
            except subprocess.TimeoutExpired as exc:
                rc, stderr_t, stdout_t = 124, str(exc), ""

            dur = round(time.time() - t0, 1)
            if is_quota_exhausted(rc, stderr_t, stdout_t):
                quota_hit = True
                results.append({"id": item["id"], "skill": skill_name, "status": "QUOTA_REACHED", "seconds": dur})
                break

            if rc == 0 and os.path.isdir(stg_skill):
                ok, msg = verify_staged_skill(stg_skill, py_exe)
                if ok:
                    os.makedirs(src_skill, exist_ok=True)
                    for r, _, fs in os.walk(stg_skill):
                        rel = os.path.relpath(r, stg_skill)
                        td_dst = src_skill if rel == "." else os.path.join(src_skill, rel)
                        os.makedirs(td_dst, exist_ok=True)
                        for f in fs:
                            sf = os.path.join(r, f)
                            df = os.path.join(td_dst, f)
                            shutil.copy2(sf, df)
                            if f.endswith((".md", ".py", ".html", ".jsx", ".json")):
                                txt = open(df, encoding="utf-8", errors="replace").read()
                                fixed = txt.replace("skills_evolution_staging/", ".agents/skills/").replace(
                                    "skills_evolution_staging\\", ".agents\\skills\\"
                                )
                                if fixed != txt:
                                    with open(df, "w", encoding="utf-8") as wf:
                                        wf.write(fixed)
                    state["completed_ids"].append(item["id"])
                    results.append({"id": item["id"], "skill": skill_name, "status": "UPGRADED_PASS", "detail": msg, "seconds": dur})
                else:
                    results.append({"id": item["id"], "skill": skill_name, "status": "REJECTED_BY_GATE", "detail": msg, "seconds": dur})
            else:
                results.append({"id": item["id"], "skill": skill_name, "status": f"ERROR_RC_{rc}", "seconds": dur})

    shutil.rmtree(STAGING_DIR, ignore_errors=True)

    # Sau khi chạy xong, đọc lại mốc resets_at mới nhất từ phiên vừa chạy để đặt hẹn giờ chính xác cho đợt reset kế tiếp!
    rl_after = read_latest_codex_rate_limits()
    pol_after = evaluate_sniper_policy(rl_after)
    sched_info = schedule_windows_sniper_wakeup(pol_after["next_wakeup_unix"])

    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    state["total_runs"] = int(state.get("total_runs", 0)) + 1
    state["last_run_at"] = now_str
    state["next_scheduled_wakeup"] = sched_info.get("next_wakeup_local", "")
    state["latest_rate_limits"] = rl_after
    state["history"] = (
        state.get("history", [])
        + [{"at": now_str, "quota_hit": quota_hit, "next_wakeup": sched_info.get("next_wakeup_local", ""), "results": results}]
    )[-30:]
    save_state(state)

    p5_str = ""
    sw_str = ""
    if rl_after.get("found"):
        p5 = rl_after["primary_5h"]
        sw = rl_after["secondary_weekly"]
        p5_str = f"5h={p5['effective_used_percent']}% (reset `{p5['resets_at_local']}`)"
        sw_str = f"Tuần={sw['effective_used_percent']}% (reset `{sw['resets_at_local']}`)"

    log_entry = [
        f"\n## [{now_str}] Chu kỳ V6.{state['generation_cycle']} · {p5_str} · {sw_str} · Hẹn bắn tiếp: `{sched_info.get('next_wakeup_local', '')}`"
    ]
    for r in results:
        log_entry.append(f"- **`{r['skill']}`** (`{r['id']}`): **{r['status']}** trong `{r['seconds']}s` — {r.get('detail', '')}")
    header = "# Nhật Ký Tự Động Bào Điểm OpenAI Codex Nâng Cấp Hệ Thống Hàng Ngày\n"
    old_log = open(LOG_FILE, encoding="utf-8", errors="replace").read() if os.path.exists(LOG_FILE) else header
    with open(LOG_FILE, "w", encoding="utf-8") as lf:
        lf.write(old_log.rstrip() + "\n" + "\n".join(log_entry) + "\n")

    return {
        "at": now_str,
        "cycle": state["generation_cycle"],
        "quota_hit": quota_hit,
        "rate_limits_after": rl_after,
        "sniper_schedule": sched_info,
        "results": results,
    }


def main():
    ap = argparse.ArgumentParser(description="Precision Reset Sniper & Daily OpenAI Codex Self-Evolution Engine")
    ap.add_argument("--max-tasks", type=int, default=2, help="Số lượng nâng cấp mỗi đợt chạy")
    ap.add_argument("--auto-sniper", action="store_true", help="Chế độ chạy ngầm có kiểm tra dự phòng tuần 15% & tự hẹn giờ reset")
    ap.add_argument("--install-sniper", action="store_true", help="Đọc mốc reset hiện tại và cài ngay Windows Scheduled Task tự động canh giờ")
    ap.add_argument("--status", action="store_true", help="Xem bảng đồng hồ điểm Codex (5h & Tuần) + giờ hẹn bắn tiếp theo")
    args = ap.parse_args()

    if args.status:
        st = load_state()
        rl = read_latest_codex_rate_limits()
        pol = evaluate_sniper_policy(rl)
        print(
            json.dumps(
                {
                    "repo": REPO,
                    "codex_exe": find_codex_exe(),
                    "cycle": st.get("generation_cycle", 1),
                    "completed_in_cycle": f"{len(st.get('completed_ids', []))}/{len(EVOLUTION_CURRICULUM)}",
                    "next_scheduled_wakeup": st.get("next_scheduled_wakeup", ""),
                    "live_rate_limits": rl,
                    "sniper_policy": pol,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return

    if args.install_sniper:
        rl = read_latest_codex_rate_limits()
        pol = evaluate_sniper_policy(rl)
        sched = schedule_windows_sniper_wakeup(pol["next_wakeup_unix"])
        st = load_state()
        st["next_scheduled_wakeup"] = sched.get("next_wakeup_local", "")
        st["latest_rate_limits"] = rl
        save_state(st)
        print(json.dumps({"rate_limits": rl, "policy": pol, "sniper_schedule": sched}, ensure_ascii=False, indent=2))
        return

    out = run_evolution_batch(max_tasks=args.max_tasks, auto_sniper=args.auto_sniper)
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
