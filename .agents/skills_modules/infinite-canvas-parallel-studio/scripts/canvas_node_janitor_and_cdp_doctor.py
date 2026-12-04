#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
canvas_node_janitor_and_cdp_doctor.py — Infinite Canvas × Brave CDP Doctor & Janitor (V14)
==========================================================================================
Bác sĩ chẩn đoán & lập kế hoạch dọn sạch bảng Infinite Canvas (127.0.0.1:17371),
kiểm toán phiên chạy song song trên Brave CDP (:9333) và kiểm tra sức khỏe dịch vụ
(:17371 / :9333 / :3900) ở CHẾ ĐỘ AN TOÀN TUYỆT ĐỐI:
  - 0% `taskkill` hay `Stop-Process` bất kỳ ứng dụng nào của người dùng.
  - 100% chỉ đọc (read-only HTTP GET timeout 1.5s khi bật `--probe-live`) & lập kế hoạch JSON.
  - Bảo vệ tuyệt đối node đang chạy (`running`/`generating`), node gốc (`export:folder` / `isRoot`)
    và 100% tab cá nhân của người dùng (Zalo, Facebook, Drive, YouTube, Docs...).

Tính năng chính:
  1. Canvas Janitor: phát hiện orphaned exported nodes, error/helper thừa, giữ bảng gọn
     nhẹ đúng 1 node gốc để không nghẽn RAM; sinh lệnh `cleanup_exported_canvas_nodes`
     và payload `canvas_delete_nodes` (`POST http://127.0.0.1:17371/api/tools`).
  2. Brave CDP `:9333` Auditor:
     - Xác minh 100% tab tự động chạy qua `createBackgroundPage` (0% `bringToFront` cướp chuột).
     - Xác minh ChatGPT Plus Dự án `HTPM` (`g-p-6b093335deb88191accc76e34088233f`) và cờ
       tự xóa đoạn chat tạm `deleteCurrentConversation` sau khi tải ảnh.
     - Xác minh thứ tự xoay cạn 100% `Gemini Web Pro` (`u/0..u/9`) trước khi sang `Google Flow`.
     - Tự động loại `capcut274` (`capcut274` / `capcutvid274`) và kích hoạt đổi nick Google Flow
       khi `video < 20` hoặc `image < 5`.
  3. `--probe-live`: đọc HTTP GET timeout 1.5s kiểm tra cổng `127.0.0.1:17371`, `:9333`, `:3900`
     và sinh lệnh khởi động an toàn cho các dịch vụ chưa mở.

CLI:
  python -X utf8 canvas_node_janitor_and_cdp_doctor.py --self-test
  python -X utf8 canvas_node_janitor_and_cdp_doctor.py --snapshot-json snap.json --out-plan-json plan.json
  python -X utf8 canvas_node_janitor_and_cdp_doctor.py --probe-live --max-parallel-tabs 4 --out-plan-json plan.json
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from typing import Any, Callable
import urllib.error
import urllib.request


for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors=_stream.errors)
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Constants — V14 Hard-Locked Rules
# ---------------------------------------------------------------------------

SCHEMA_VERSION = "infinite-canvas-parallel-studio/v14-doctor-plan@1"

CANVAS_AGENT_PORT = 17371
BRAVE_CDP_PORT = 9333
VOICE_STUDIO_PORT = 3900
PROBE_TIMEOUT_S = 1.5

DEFAULT_MAX_PARALLEL_TABS = 4
HARD_MAX_PARALLEL_TABS = 5
HTPM_MAX_PARALLEL_TABS = 3
GEMINI_MAX_PARALLEL_TABS = 2
FLOW_MAX_PARALLEL_TABS = 4

HTPM_PROJECT_ID = "g-p-6b093335deb88191accc76e34088233f"
HTPM_PROJECT_URL = f"https://chatgpt.com/g/{HTPM_PROJECT_ID}/project"

GEMINI_ORDERED_PROFILES: tuple[str, ...] = tuple(f"u/{i}" for i in range(10))

FLOW_VIDEO_MIN_CREDITS = 20
FLOW_IMAGE_MIN_CREDITS = 5
CLEANUP_BATCH_SIZE = 50

IN_FLIGHT_STATUSES: frozenset[str] = frozenset({
    "running", "generating", "queued", "pending", "processing", "in_progress",
})

EXCLUDED_FLOW_ACCOUNT_RE = re.compile(r"capcut(?:vid)?274", re.IGNORECASE)
GEMINI_PREFIX_RE = re.compile(r"(?:gemini[-_/]*)?u/?(\d+)", re.IGNORECASE)
CHATGPT_PROJECT_RE = re.compile(r"/g/(g-p-[a-z0-9-]+)", re.IGNORECASE)
CHATGPT_CONV_RE = re.compile(r"/c/([0-9a-f-]{8,})", re.IGNORECASE)
FORBIDDEN_KILL_CMD_RE = re.compile(
    r"(?i)\b(taskkill|stop-process|tskill|pkill|killall|terminateprocess)\b|wmic\s+.*\s+delete"
)

AGENT_TAB_HOST_RE = re.compile(
    r"^https?://(?:chatgpt\.com|flow\.google\.com|gemini\.google\.com|labs\.google/fx)\b",
    re.IGNORECASE,
)
BLANK_TAB_RE = re.compile(
    r"^(?:(?:chrome|brave)://newtab/?|about:blank)$",
    re.IGNORECASE,
)

SERVICE_SPECS: dict[str, dict[str, Any]] = {
    "canvas_agent": {
        "name": "Infinite Canvas Agent",
        "port": CANVAS_AGENT_PORT,
        "probe_urls": [
            f"http://127.0.0.1:{CANVAS_AGENT_PORT}/health",
            f"http://127.0.0.1:{CANVAS_AGENT_PORT}/config",
        ],
        "safe_start_command": (
            'powershell -NoProfile -ExecutionPolicy Bypass -File "C:\\AI\\full studio\\canvas\\connect-agent.ps1"'
        ),
        "alt_start_command": 'Start-Process "C:\\AI\\full studio\\full studido.exe"',
        "note": "Khởi động an toàn Canvas Agent hoặc mở Full Studio (0% taskkill).",
    },
    "brave_cdp": {
        "name": "Brave CDP",
        "port": BRAVE_CDP_PORT,
        "probe_urls": [f"http://127.0.0.1:{BRAVE_CDP_PORT}/json/version"],
        "tabs_url": f"http://127.0.0.1:{BRAVE_CDP_PORT}/json/list",
        "safe_start_command": (
            'Start-Process "$env:LOCALAPPDATA\\BraveSoftware\\Brave-Browser\\Application\\brave.exe" '
            '-ArgumentList "--remote-debugging-port=9333","--remote-debugging-address=127.0.0.1",'
            '"--restore-last-session","--disable-background-timer-throttling",'
            '"--disable-renderer-backgrounding","--disable-backgrounding-occluded-windows",'
            '"--disable-features=CalculateNativeWinOcclusion"'
        ),
        "alt_start_command": (
            'Start-Process "C:\\Program Files\\BraveSoftware\\Brave-Browser\\Application\\brave.exe" '
            '-ArgumentList "--remote-debugging-port=9333","--remote-debugging-address=127.0.0.1","--restore-last-session"'
        ),
        "note": (
            "Mở Brave gắn cờ --remote-debugging-port=9333 (nếu Brave thường đang mở mà chưa gắn 9333, "
            "nhắc người dùng đóng thủ công hoặc dùng profile riêng; tuyệt đối 0% taskkill)."
        ),
    },
    "voice_studio": {
        "name": "Voice Studio (Omnivoice + Whisper)",
        "port": VOICE_STUDIO_PORT,
        "probe_urls": [
            f"http://127.0.0.1:{VOICE_STUDIO_PORT}/system/info",
            f"http://127.0.0.1:{VOICE_STUDIO_PORT}/v1/models",
        ],
        "safe_start_command": 'Start-Process "C:\\Program Files\\VoiceStudio\\VoiceStudio.exe"',
        "alt_start_command": 'Start-Process "C:\\AI\\full studio\\full studido.exe"',
        "note": "Khởi động Voice Studio API :3900 an toàn (0% Stop-Process).",
    },
}


class DoctorInputError(Exception):
    """Raised when CLI input or snapshot JSON is malformed."""


# ---------------------------------------------------------------------------
# Small pure helpers
# ---------------------------------------------------------------------------


def _as_dict(val: Any) -> dict[str, Any]:
    return val if isinstance(val, dict) else {}


def _as_list(val: Any) -> list[Any]:
    return val if isinstance(val, list) else []


def _norm_str(val: Any) -> str:
    return str(val or "").strip()


def _to_int_or_none(val: Any) -> int | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return int(val)
    s = str(val).strip().replace(",", "").replace(".", "")
    if re.fullmatch(r"-?\d+", s):
        return int(s)
    return None


def _normalize_gemini_prefix(val: Any) -> str | None:
    s = _norm_str(val)
    if not s:
        return None
    m = GEMINI_PREFIX_RE.search(s)
    if not m:
        return None
    idx = int(m.group(1))
    if 0 <= idx <= 9:
        return f"u/{idx}"
    return None


def _is_excluded_capcut274(text: Any) -> bool:
    s = _norm_str(text)
    return bool(s and EXCLUDED_FLOW_ACCOUNT_RE.search(s))


def _chunk_list(items: list[str], size: int) -> list[list[str]]:
    return [items[i : i + size] for i in range(0, len(items), size)]


def _finding(
    code: str,
    severity: str,
    area: str,
    message: str,
    remediation: str = "",
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    item: dict[str, Any] = {
        "code": code,
        "severity": severity,  # "violation" | "warning" | "info"
        "area": area,
        "message": message,
    }
    if remediation:
        item["remediation"] = remediation
    if details:
        item["details"] = details
    return item


# ---------------------------------------------------------------------------
# Part A: Infinite Canvas Node Janitor
# ---------------------------------------------------------------------------


def _extract_canvas_graph(snapshot: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, dict[str, Any]], str | None]:
    canvas = _as_dict(snapshot.get("canvas")) or _as_dict(snapshot.get("canvas_state"))
    if not canvas and ("nodes" in snapshot or "connections" in snapshot):
        canvas = snapshot

    raw_nodes = [n for n in _as_list(canvas.get("nodes")) if isinstance(n, dict) and _norm_str(n.get("id"))]
    raw_conns = [c for c in _as_list(canvas.get("connections")) if isinstance(c, dict)]

    # Export manifest normalization (supports manifest.items and exported_node_ids)
    manifest_map: dict[str, dict[str, Any]] = {}
    for m_key in ("export_manifest", "manifest", "exports"):
        m_obj = _as_dict(snapshot.get(m_key))
        for item in _as_list(m_obj.get("items")):
            if not isinstance(item, dict):
                continue
            nid = _norm_str(item.get("nodeId") or item.get("node_id") or item.get("id"))
            if not nid:
                continue
            explicit_flag = item.get("exported_to_disk")
            if explicit_flag is False:
                continue
            if item.get("exists") is False and not item.get("path"):
                continue
            manifest_map[nid] = {
                "path": _norm_str(item.get("path") or item.get("file")),
                "type": _norm_str(item.get("type")),
                "name": _norm_str(item.get("name")),
            }

    for nid_raw in _as_list(snapshot.get("exported_node_ids")):
        nid = _norm_str(nid_raw)
        if nid and nid not in manifest_map:
            manifest_map[nid] = {"path": "(exported_node_ids)", "type": "", "name": ""}

    root_override = _norm_str(snapshot.get("root_node_id") or canvas.get("root_node_id")) or None
    return raw_nodes, raw_conns, manifest_map, root_override


def _is_node_exported(node: dict[str, Any], manifest_map: dict[str, dict[str, Any]]) -> tuple[bool, str]:
    nid = _norm_str(node.get("id"))
    meta = _as_dict(node.get("metadata"))
    status = _norm_str(meta.get("status") or node.get("status")).lower()
    disk_path = _norm_str(
        meta.get("exportedPath")
        or meta.get("exportPath")
        or meta.get("exported_path")
        or meta.get("disk_path")
        or node.get("disk_path")
    )
    if nid in manifest_map:
        return True, manifest_map[nid].get("path") or disk_path
    if (
        meta.get("exported") is True
        or node.get("exported") is True
        or status == "exported"
        or bool(disk_path)
    ):
        return True, disk_path
    return False, ""


def _is_explicit_root_node(node: dict[str, Any], root_override: str | None) -> bool:
    nid = _norm_str(node.get("id"))
    ntype = _norm_str(node.get("type")).lower()
    meta = _as_dict(node.get("metadata"))
    if root_override and nid == root_override:
        return True
    if ntype == "export:folder":
        return True
    return bool(
        node.get("is_root")
        or node.get("isRoot")
        or node.get("keep_root")
        or node.get("keepRoot")
        or node.get("pinned")
        or meta.get("isRoot")
        or meta.get("is_root")
        or meta.get("keepRoot")
        or meta.get("keep_root")
        or meta.get("pinned")
    )


def diagnose_canvas_nodes(snapshot: dict[str, Any]) -> dict[str, Any]:
    nodes, conns, manifest_map, root_override = _extract_canvas_graph(snapshot)
    node_by_id = {_norm_str(n["id"]): n for n in nodes}

    outgoing: dict[str, list[str]] = {}
    incoming: dict[str, list[str]] = {}
    for c in conns:
        f_id = _norm_str(c.get("fromNodeId") or c.get("from"))
        t_id = _norm_str(c.get("toNodeId") or c.get("to"))
        if f_id and t_id:
            outgoing.setdefault(f_id, []).append(t_id)
            incoming.setdefault(t_id, []).append(f_id)

    findings: list[dict[str, Any]] = []
    root_node_ids: list[str] = []
    in_flight_ids: list[str] = []
    orphaned_exported: list[dict[str, Any]] = []
    error_nodes: list[dict[str, Any]] = []
    inline_content_bytes = 0

    # Identify running nodes & nodes they depend on (protect ingredients feeding running nodes)
    running_ids: set[str] = set()
    for n in nodes:
        nid = _norm_str(n["id"])
        meta = _as_dict(n.get("metadata"))
        status = _norm_str(meta.get("status") or n.get("status")).lower()
        if status in IN_FLIGHT_STATUSES:
            running_ids.add(nid)
        content = meta.get("content")
        if isinstance(content, str):
            inline_content_bytes += len(content.encode("utf-8", errors="ignore"))

    protected_dep_ids: set[str] = set(running_ids)
    for rid in list(running_ids):
        for src_id in incoming.get(rid, []):
            protected_dep_ids.add(src_id)
            for grand_id in incoming.get(src_id, []):
                protected_dep_ids.add(grand_id)

    for n in nodes:
        nid = _norm_str(n["id"])
        if _is_explicit_root_node(n, root_override):
            root_node_ids.append(nid)

    root_set = set(root_node_ids)
    cleanup_set: set[str] = set()

    for n in nodes:
        nid = _norm_str(n["id"])
        ntype = _norm_str(n.get("type")).lower()
        title = _norm_str(n.get("title"))
        meta = _as_dict(n.get("metadata"))
        status = _norm_str(meta.get("status") or n.get("status")).lower()
        exported, disk_path = _is_node_exported(n, manifest_map)

        if nid in root_set:
            continue

        if nid in protected_dep_ids:
            in_flight_ids.append(nid)
            if exported and nid in running_ids:
                findings.append(_finding(
                    "EXPORTED_NODE_STILL_RUNNING",
                    "warning",
                    "canvas_janitor",
                    f"Node '{nid}' ({title or ntype}) có dấu hiệu đã export nhưng status='{status}', giữ bảo vệ không xóa.",
                    details={"node_id": nid, "status": status},
                ))
            continue

        if status == "error":
            error_nodes.append({"id": nid, "type": ntype, "title": title, "error": _norm_str(meta.get("error"))})
            cleanup_set.add(nid)
            continue

        if exported and ntype in {"image", "video", "audio", "media", ""}:
            orphaned_exported.append({
                "id": nid,
                "type": ntype or "unknown",
                "title": title,
                "disk_path": disk_path,
                "reason": "exported_to_disk_not_cleaned",
            })
            cleanup_set.add(nid)

    # Orphaned helper nodes (config / text) connected solely to nodes scheduled for cleanup
    orphaned_helpers: list[dict[str, Any]] = []
    for n in nodes:
        nid = _norm_str(n["id"])
        ntype = _norm_str(n.get("type")).lower()
        if nid in root_set or nid in protected_dep_ids or nid in cleanup_set:
            continue
        if ntype not in {"config", "text"}:
            continue
        outs = [t for t in outgoing.get(nid, []) if t in node_by_id]
        ins = [s for s in incoming.get(nid, []) if s in node_by_id]
        connected = outs + ins
        if connected and all(c in cleanup_set for c in connected):
            orphaned_helpers.append({
                "id": nid,
                "type": ntype,
                "title": _norm_str(n.get("title")),
                "reason": "helper_attached_to_cleaned_nodes",
            })
            cleanup_set.add(nid)

    # Preserve exact node order from snapshot for deterministic output
    cleanup_node_ids = [
        _norm_str(n["id"]) for n in nodes if _norm_str(n["id"]) in cleanup_set
    ]
    unexported_kept_nodes = [
        _norm_str(n["id"])
        for n in nodes
        if _norm_str(n["id"]) not in root_set
        and _norm_str(n["id"]) not in protected_dep_ids
        and _norm_str(n["id"]) not in cleanup_set
    ]

    projected_remaining = len(nodes) - len(cleanup_node_ids)
    is_lean_single_root = projected_remaining == 1 and len(root_node_ids) >= 1

    # RAM bloat risk assessment
    if len(nodes) > 15 or inline_content_bytes > 20 * 1024 * 1024 or len(orphaned_exported) >= 8:
        ram_bloat_risk = "HIGH"
    elif len(nodes) > 4 or inline_content_bytes > 2 * 1024 * 1024 or len(orphaned_exported) >= 1:
        ram_bloat_risk = "MEDIUM"
    else:
        ram_bloat_risk = "LOW"

    if orphaned_exported:
        findings.append(_finding(
            "ORPHANED_EXPORTED_CANVAS_NODES",
            "warning",
            "canvas_janitor",
            f"Phát hiện {len(orphaned_exported)} node ảnh/video đã xuất ra đĩa nhưng chưa dọn khỏi Infinite Canvas.",
            remediation="Gọi cleanup_exported_canvas_nodes() với danh sách cleanup_node_ids để giữ bảng còn đúng 1 node gốc.",
            details={"orphaned_ids": [x["id"] for x in orphaned_exported]},
        ))

    if len(nodes) == 0:
        findings.append(_finding(
            "CANVAS_EMPTY_NO_ROOT_NODE",
            "info",
            "canvas_janitor",
            "Snapshot không có node nào trên Infinite Canvas (chưa phát hiện node gốc export:folder).",
            remediation="Thêm 1 node 'Xuất file' (export:folder) làm node gốc duy nhất trên bảng.",
        ))
    elif len(root_node_ids) == 0:
        findings.append(_finding(
            "NO_ROOT_NODE_ON_CANVAS",
            "warning",
            "canvas_janitor",
            "Không thấy node gốc (export:folder hoặc isRoot) trên bảng Canvas.",
            remediation="Giữ 1 node export:folder duy nhất trên bảng sau khi dọn các node đã xuất.",
            details={"projected_remaining_nodes": projected_remaining},
        ))
    elif projected_remaining > 1:
        findings.append(_finding(
            "CANVAS_ABOVE_SINGLE_ROOT_TARGET",
            "warning",
            "canvas_janitor",
            f"Sau dọn dự kiến còn {projected_remaining} node (mục tiêu chuẩn: đúng 1 node gốc).",
            remediation="Kiểm tra các node chưa xuất còn lại (unexported_kept_nodes) nếu là node tạm đã dùng xong.",
            details={"unexported_kept_nodes": unexported_kept_nodes, "in_flight_protected_nodes": in_flight_ids},
        ))

    python_calls: list[dict[str, Any]] = []
    agent_api_calls: list[dict[str, Any]] = []
    for idx, batch in enumerate(_chunk_list(cleanup_node_ids, CLEANUP_BATCH_SIZE), start=1):
        python_calls.append({
            "batch_index": idx,
            "module": "edit/canvas-tools/ai_ref_video.py",
            "function": "cleanup_exported_canvas_nodes",
            "node_ids": batch,
            "python_snippet": f"cleanup_exported_canvas_nodes({json.dumps(batch, ensure_ascii=False)})",
        })
        agent_api_calls.append({
            "batch_index": idx,
            "method": "POST",
            "url": f"http://127.0.0.1:{CANVAS_AGENT_PORT}/api/tools",
            "headers": {
                "content-type": "application/json",
                "x-canvas-agent-token": "<READ_FROM_%USERPROFILE%/.infinite-canvas/canvas-agent.json>",
            },
            "body": {
                "name": "canvas_delete_nodes",
                "input": {"ids": batch},
            },
        })

    return {
        "total_nodes": len(nodes),
        "root_node_ids": root_node_ids,
        "in_flight_protected_nodes": in_flight_ids,
        "unexported_kept_nodes": unexported_kept_nodes,
        "orphaned_exported_nodes": orphaned_exported,
        "orphaned_helper_nodes": orphaned_helpers,
        "error_nodes_to_clean": error_nodes,
        "cleanup_node_ids": cleanup_node_ids,
        "projected_remaining_nodes": projected_remaining,
        "is_lean_single_root": is_lean_single_root,
        "ram_bloat_risk": ram_bloat_risk,
        "inline_content_bytes": inline_content_bytes,
        "cleanup_commands": {
            "python_calls": python_calls,
            "agent_api_calls": agent_api_calls,
        },
        "findings": findings,
    }


# ---------------------------------------------------------------------------
# Part B1: Brave CDP :9333 Session & Background Tab Auditor
# ---------------------------------------------------------------------------


def _classify_tab_owner(tab: dict[str, Any]) -> str:
    owner = _norm_str(tab.get("owner")).lower()
    if owner in {"user", "personal"} or tab.get("is_user_personal") is True:
        return "user"
    if owner in {"agent", "worker", "automation"} or tab.get("worker_slot") is not None:
        return "agent"
    url = _norm_str(tab.get("url"))
    if BLANK_TAB_RE.match(url):
        return "blank"
    if AGENT_TAB_HOST_RE.match(url):
        return "agent"
    return "user"


def audit_brave_cdp(
    snapshot: dict[str, Any],
    max_parallel_tabs: int,
    live_tabs_observed: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    cdp_obj = _as_dict(snapshot.get("brave_cdp")) or _as_dict(snapshot.get("cdp"))
    driver_audit = _as_dict(snapshot.get("driver_audit")) or _as_dict(cdp_obj.get("driver_audit"))
    manifest = _as_dict(snapshot.get("manifest"))

    findings: list[dict[str, Any]] = []
    if max_parallel_tabs < 1:
        raise DoctorInputError(f"--max-parallel-tabs phải >= 1 (nhận: {max_parallel_tabs})")
    effective_max_tabs = min(max_parallel_tabs, HARD_MAX_PARALLEL_TABS)
    if max_parallel_tabs > HARD_MAX_PARALLEL_TABS:
        findings.append(_finding(
            "HARD_MAX_PARALLEL_TABS_EXCEEDED",
            "violation",
            "brave_cdp",
            f"Cấu hình --max-parallel-tabs={max_parallel_tabs} vượt ngưỡng cứng {HARD_MAX_PARALLEL_TABS} tab Brave.",
            remediation=f"Giới hạn tối đa <= {HARD_MAX_PARALLEL_TABS} tab nền (mặc định chuẩn 3–4).",
        ))

    raw_tabs = _as_list(cdp_obj.get("tabs")) or _as_list(snapshot.get("tabs"))
    tabs_source = "snapshot"
    if not raw_tabs and live_tabs_observed:
        raw_tabs = live_tabs_observed
        tabs_source = "live_cdp_json_list"

    agent_tabs: list[dict[str, Any]] = []
    user_tabs: list[dict[str, Any]] = []
    blank_tabs: list[dict[str, Any]] = []
    non_background_tabs: list[dict[str, Any]] = []
    bring_to_front_offenders: list[dict[str, Any]] = []
    unknown_origin_tabs: list[str] = []

    for idx, tab in enumerate(raw_tabs):
        if not isinstance(tab, dict):
            continue
        tid = _norm_str(tab.get("id") or tab.get("targetId") or tab.get("target_id") or f"tab-{idx + 1}")
        url = _norm_str(tab.get("url"))
        role = _classify_tab_owner(tab)
        if role == "user":
            user_tabs.append({"id": tid, "url": url, "title": _norm_str(tab.get("title"))})
            continue
        if role == "blank":
            blank_tabs.append({"id": tid, "url": url})
            continue

        agent_tabs.append(tab)
        created_via = _norm_str(
            tab.get("created_via") or tab.get("creation_method") or tab.get("tab_open") or tab.get("open_method")
        )
        bg_flag = tab.get("background")
        is_bg_ok = False
        is_bg_bad = False
        if created_via:
            if created_via == "createBackgroundPage" or (
                created_via == "Target.createTarget" and bg_flag is not False
            ):
                is_bg_ok = True
            else:
                is_bg_bad = True
        elif bg_flag is True:
            is_bg_ok = True
        elif bg_flag is False:
            is_bg_bad = True
        else:
            unknown_origin_tabs.append(tid)

        if is_bg_bad:
            non_background_tabs.append({
                "id": tid,
                "url": url,
                "created_via": created_via or "unknown",
                "background": bg_flag,
            })

        btf_count = _to_int_or_none(tab.get("bring_to_front_count")) or 0
        btf_called = bool(
            tab.get("bring_to_front_called")
            or tab.get("bringToFront")
            or tab.get("bring_to_front")
            or btf_count > 0
        )
        if btf_called:
            bring_to_front_offenders.append({
                "id": tid,
                "url": url,
                "bring_to_front_count": max(1, btf_count),
            })

    # Inspect manifest planned items for tab_open != createBackgroundPage
    for item in _as_list(manifest.get("planned")):
        if not isinstance(item, dict):
            continue
        tab_open = _norm_str(item.get("tab_open"))
        if tab_open and tab_open != "createBackgroundPage":
            non_background_tabs.append({
                "id": _norm_str(item.get("render_id") or item.get("id")),
                "url": "manifest.planned",
                "created_via": tab_open,
                "background": False,
            })

    # Inspect driver_audit telemetry (createBackgroundPage vs newPage vs bringToFront)
    btf_driver_calls = _to_int_or_none(driver_audit.get("bring_to_front_calls")) or 0
    if driver_audit.get("bringToFront") is True and btf_driver_calls == 0:
        btf_driver_calls = 1
    new_page_driver_calls = _to_int_or_none(driver_audit.get("new_page_calls")) or 0
    if driver_audit.get("uses_create_background_page") is False:
        new_page_driver_calls = max(1, new_page_driver_calls)

    for ev in _as_list(driver_audit.get("events")) + _as_list(cdp_obj.get("tab_events")):
        if isinstance(ev, str):
            ev_method = ev
            ev_target = "driver_event"
        elif isinstance(ev, dict):
            ev_method = _norm_str(ev.get("method") or ev.get("action") or ev.get("event"))
            ev_target = _norm_str(ev.get("target") or ev.get("tab_id") or "driver_event")
        else:
            continue
        if "bringtofront" in ev_method.lower():
            btf_driver_calls += 1
            bring_to_front_offenders.append({"id": ev_target, "url": ev_method, "bring_to_front_count": 1})
        elif ev_method in {"newPage", "browser.newPage"}:
            new_page_driver_calls += 1
            non_background_tabs.append({"id": ev_target, "url": ev_method, "created_via": ev_method, "background": False})

    total_btf_violations = len(bring_to_front_offenders) + (
        btf_driver_calls if btf_driver_calls > 0 and not bring_to_front_offenders else 0
    )
    if total_btf_violations > 0:
        findings.append(_finding(
            "BRING_TO_FRONT_MOUSE_STEAL_DETECTED",
            "violation",
            "brave_cdp",
            f"Phát hiện {total_btf_violations} lần gọi bringToFront gây cướp chuột/tiêu điểm của người dùng (yêu cầu 0%).",
            remediation="Loại bỏ toàn bộ page.bringToFront() khi mở/điền form tab nền; chỉ dùng createBackgroundPage().",
            details={"offenders": bring_to_front_offenders, "driver_bring_to_front_calls": btf_driver_calls},
        ))

    if non_background_tabs or new_page_driver_calls > 0:
        findings.append(_finding(
            "TAB_NOT_CREATED_VIA_CREATE_BACKGROUND_PAGE",
            "violation",
            "brave_cdp",
            f"Phát hiện {len(non_background_tabs) or new_page_driver_calls} tab không mở qua createBackgroundPage (background: true).",
            remediation="Đổi toàn bộ b.newPage() sang flow.createBackgroundPage(b, url) với Target.createTarget(background=True).",
            details={"non_background_tabs": non_background_tabs, "new_page_calls": new_page_driver_calls},
        ))

    if unknown_origin_tabs and tabs_source == "live_cdp_json_list":
        findings.append(_finding(
            "LIVE_CDP_TAB_CREATION_METHOD_NOT_IN_LIST",
            "info",
            "brave_cdp",
            f"Có {len(unknown_origin_tabs)} tab đọc từ /json/list không mang metadata nguồn gốc createBackgroundPage.",
            details={"tab_ids": unknown_origin_tabs},
        ))

    # Parallel tab limit check (busy or active automation tabs, plus manifest workers)
    busy_agent_tabs = [
        t for t in agent_tabs if bool(t.get("busy") or t.get("generating") or t.get("in_progress"))
    ]
    configured_workers = _to_int_or_none(
        cdp_obj.get("parallel_tabs") or cdp_obj.get("workers") or manifest.get("workers")
    )
    observed_parallel = max(len(agent_tabs), configured_workers or 0)
    if observed_parallel > effective_max_tabs:
        findings.append(_finding(
            "PARALLEL_TABS_EXCEED_LIMIT",
            "violation",
            "brave_cdp",
            f"Số tab tự động song song ({observed_parallel}) vượt giới hạn cho phép ({effective_max_tabs}).",
            remediation=f"Giảm số worker về <= {effective_max_tabs} và đóng bớt các tab nền rảnh trùng lặp.",
            details={"observed_parallel_tabs": observed_parallel, "effective_limit": effective_max_tabs},
        ))

    # Safe idle duplicate tab cleanup via CDP Target.closeTarget (protects busy & user tabs 100%)
    idle_flow: list[dict[str, Any]] = []
    idle_gpt: list[dict[str, Any]] = []
    for t in agent_tabs:
        is_busy = bool(t.get("busy") or t.get("generating") or t.get("in_progress"))
        if is_busy:
            continue
        u = _norm_str(t.get("url"))
        if re.match(r"^https?://flow\.google\.com\b", u, re.IGNORECASE):
            idle_flow.append(t)
        elif re.match(r"^https?://chatgpt\.com\b", u, re.IGNORECASE):
            idle_gpt.append(t)

    keep_flow_id = None
    if idle_flow:
        proj_flow = next((t for t in idle_flow if "/project/" in _norm_str(t.get("url"))), idle_flow[0])
        keep_flow_id = _norm_str(proj_flow.get("id") or proj_flow.get("targetId"))

    keep_gpt_id = None
    if idle_gpt:
        htpm_gpt = next((t for t in idle_gpt if HTPM_PROJECT_ID in _norm_str(t.get("url"))), idle_gpt[0])
        keep_gpt_id = _norm_str(htpm_gpt.get("id") or htpm_gpt.get("targetId"))

    idle_dups_to_close: list[dict[str, Any]] = []
    for t in idle_flow:
        tid = _norm_str(t.get("id") or t.get("targetId"))
        if tid and tid != keep_flow_id:
            idle_dups_to_close.append({"id": tid, "url": _norm_str(t.get("url")), "reason": "idle_duplicate_flow_tab"})
    for t in idle_gpt:
        tid = _norm_str(t.get("id") or t.get("targetId"))
        if tid and tid != keep_gpt_id:
            idle_dups_to_close.append({"id": tid, "url": _norm_str(t.get("url")), "reason": "idle_duplicate_chatgpt_tab"})

    # Keep at least 1 non-blank tab if browser has no user tabs and no kept agent tabs
    has_other_tabs = bool(user_tabs or busy_agent_tabs or keep_flow_id or keep_gpt_id)
    for idx, bt in enumerate(blank_tabs):
        if has_other_tabs or idx > 0:
            idle_dups_to_close.append({"id": bt["id"], "url": bt["url"], "reason": "idle_blank_tab"})

    cdp_close_commands = [
        {
            "cdp_method": "Target.closeTarget",
            "params": {"targetId": item["id"]},
            "note": f"Đóng êm qua Brave CDP (0% taskkill): {item['reason']}",
        }
        for item in idle_dups_to_close
    ]

    checked_tab_count = len(agent_tabs) + len(
        [x for x in non_background_tabs if x.get("url") == "manifest.planned"]
    )
    if checked_tab_count == 0 and new_page_driver_calls == 0:
        compliance_pct = 100.0
    else:
        bad_count = len(non_background_tabs) + (
            1 if (new_page_driver_calls > 0 and not non_background_tabs) else 0
        )
        denom = max(1, checked_tab_count)
        compliance_pct = round(max(0.0, (denom - min(denom, bad_count)) * 100.0 / denom), 2)

    return {
        "cdp_port": BRAVE_CDP_PORT,
        "tabs_source": tabs_source,
        "max_parallel_tabs_requested": max_parallel_tabs,
        "max_parallel_tabs_effective": effective_max_tabs,
        "active_agent_tabs_count": len(agent_tabs),
        "busy_agent_tabs_count": len(busy_agent_tabs),
        "user_personal_tabs_count": len(user_tabs),
        "protected_user_tabs": user_tabs,
        "create_background_page_compliance_pct": compliance_pct,
        "bring_to_front_violation_count": total_btf_violations,
        "non_background_tabs": non_background_tabs,
        "bring_to_front_offenders": bring_to_front_offenders,
        "idle_duplicate_tabs_to_close_cdp": idle_dups_to_close,
        "cdp_close_commands": cdp_close_commands,
        "findings": findings,
    }


# ---------------------------------------------------------------------------
# Part B2: ChatGPT Plus HTPM Project & deleteCurrentConversation Auditor
# ---------------------------------------------------------------------------


def audit_chatgpt_htpm(snapshot: dict[str, Any]) -> dict[str, Any]:
    gpt_cfg = (
        _as_dict(snapshot.get("chatgpt"))
        or _as_dict(snapshot.get("chatgpt_plus"))
        or _as_dict(snapshot.get("image_session"))
    )
    cdp_obj = _as_dict(snapshot.get("brave_cdp")) or _as_dict(snapshot.get("cdp"))
    raw_tabs = _as_list(cdp_obj.get("tabs")) or _as_list(snapshot.get("tabs"))
    manifest = _as_dict(snapshot.get("manifest"))

    gpt_tabs = [
        t for t in raw_tabs
        if isinstance(t, dict)
        and _classify_tab_owner(t) == "agent"
        and re.match(r"^https?://chatgpt\.com\b", _norm_str(t.get("url")), re.IGNORECASE)
    ]
    image_planned = [
        p for p in _as_list(manifest.get("planned"))
        if isinstance(p, dict) and (
            manifest.get("mode") == "image" or "chatgpt::chatgpt-image" in _as_list(p.get("provider_chain"))
        )
    ]

    findings: list[dict[str, Any]] = []
    has_chatgpt_context = bool(gpt_cfg or gpt_tabs or image_planned)

    # 1. Verify HTPM project ID lock
    cfg_pid = _norm_str(gpt_cfg.get("project_id") or gpt_cfg.get("projectId"))
    cfg_url = _norm_str(gpt_cfg.get("project_url") or gpt_cfg.get("projectUrl"))
    if not cfg_pid and cfg_url:
        m = CHATGPT_PROJECT_RE.search(cfg_url)
        if m:
            cfg_pid = m.group(1)

    wrong_projects: list[str] = []
    if cfg_pid and cfg_pid != HTPM_PROJECT_ID:
        wrong_projects.append(cfg_pid)
    if cfg_url and HTPM_PROJECT_ID not in cfg_url:
        wrong_projects.append(cfg_url)

    for p in image_planned:
        purl = _norm_str(p.get("chatgpt_project_url"))
        if not purl or HTPM_PROJECT_ID not in purl:
            wrong_projects.append(purl or f"manifest:{p.get('id')}")

    outside_project_tabs: list[dict[str, Any]] = []
    leftover_temp_chats: list[dict[str, Any]] = []

    for idx, t in enumerate(gpt_tabs):
        tid = _norm_str(t.get("id") or t.get("targetId") or f"gpt-tab-{idx + 1}")
        url = _norm_str(t.get("url"))
        conv_m = CHATGPT_CONV_RE.search(url)
        in_htpm = HTPM_PROJECT_ID in url
        downloaded = bool(t.get("downloaded") or t.get("image_downloaded"))
        deleted = bool(t.get("conversation_deleted") or t.get("deleted"))
        is_busy = bool(t.get("busy") or t.get("generating"))

        if not in_htpm and not conv_m:
            outside_project_tabs.append({"id": tid, "url": url})
        elif conv_m and not in_htpm and t.get("project_id") not in (None, "", HTPM_PROJECT_ID):
            outside_project_tabs.append({"id": tid, "url": url, "project_id": t.get("project_id")})

        if conv_m and downloaded and not deleted and not is_busy:
            leftover_temp_chats.append({
                "id": tid,
                "url": url,
                "conversation_id": conv_m.group(1),
                "remediation": "window.__chatgptUi.deleteCurrentConversation()",
            })

    if gpt_cfg and not cfg_pid and not cfg_url:
        wrong_projects.append("MISSING_PROJECT_ID")

    htpm_locked = not bool(wrong_projects or outside_project_tabs)
    if wrong_projects or outside_project_tabs:
        findings.append(_finding(
            "CHATGPT_NOT_IN_HTPM_PROJECT",
            "violation",
            "chatgpt_htpm",
            f"Phiên ChatGPT Plus chưa khóa đúng Dự án HTPM ({HTPM_PROJECT_ID}).",
            remediation=f"Chỉ chạy trong {HTPM_PROJECT_URL} (projectId='{HTPM_PROJECT_ID}').",
            details={"wrong_projects": wrong_projects, "outside_project_tabs": outside_project_tabs},
        ))

    # 2. Verify deleteCurrentConversation auto-cleanup flag
    del_candidates = [
        gpt_cfg.get("deleteCurrentConversation"),
        gpt_cfg.get("delete_current_conversation"),
        gpt_cfg.get("delete_conversation_after_download"),
        gpt_cfg.get("auto_delete_temp_chat"),
    ]
    explicit_del = next((v for v in del_candidates if v is not None), None)
    keep_chat_flag = gpt_cfg.get("keepChat") is True

    manifest_del_missing = [
        _norm_str(p.get("id")) for p in image_planned if p.get("delete_conversation_after_download") is not True
    ]
    tab_del_disabled = [
        _norm_str(t.get("id") or t.get("url"))
        for t in gpt_tabs
        if t.get("deleteCurrentConversation") is False
        or t.get("delete_current_conversation") is False
        or t.get("keepChat") is True
    ]

    delete_flag_ok = True
    if keep_chat_flag or explicit_del is False or manifest_del_missing or tab_del_disabled:
        delete_flag_ok = False
    elif gpt_cfg and explicit_del is not True:
        delete_flag_ok = False

    if not delete_flag_ok:
        findings.append(_finding(
            "CHATGPT_DELETE_CURRENT_CONVERSATION_NOT_ENABLED",
            "violation",
            "chatgpt_htpm",
            "Chưa bật cờ bắt buộc tự xóa đoạn chat tạm deleteCurrentConversation sau khi tải ảnh trong Dự án HTPM.",
            remediation="Đặt keepChat=false và gọi window.__chatgptUi.deleteCurrentConversation() ngay sau khi tải xong ảnh.",
            details={
                "keepChat": keep_chat_flag,
                "explicit_flag": explicit_del,
                "manifest_missing": manifest_del_missing,
                "tab_disabled": tab_del_disabled,
            },
        ))

    if leftover_temp_chats:
        findings.append(_finding(
            "CHATGPT_TEMP_CHAT_NOT_DELETED",
            "warning",
            "chatgpt_htpm",
            f"Phát hiện {len(leftover_temp_chats)} tab chat tạm /c/<id> đã tải ảnh xong nhưng chưa xóa.",
            remediation="Chạy window.__chatgptUi.deleteCurrentConversation() trên từng tab xong việc.",
            details={"tabs": leftover_temp_chats},
        ))

    if len(gpt_tabs) > HTPM_MAX_PARALLEL_TABS:
        findings.append(_finding(
            "CHATGPT_HTPM_TABS_EXCEED_3",
            "violation",
            "chatgpt_htpm",
            f"Số tab ChatGPT HTPM ({len(gpt_tabs)}) vượt giới hạn chuẩn {HTPM_MAX_PARALLEL_TABS} tab.",
            remediation="Giới hạn tối đa 3 tab song song cho Dự án HTPM.",
        ))

    remediation_calls = [
        {
            "target_tab_id": item["id"],
            "js_evaluate": "window.__chatgptUi?.deleteCurrentConversation?.()",
            "conversation_id": item["conversation_id"],
        }
        for item in leftover_temp_chats
    ]

    return {
        "evaluated": has_chatgpt_context,
        "required_project_id": HTPM_PROJECT_ID,
        "required_project_url": HTPM_PROJECT_URL,
        "htpm_project_locked": htpm_locked,
        "delete_current_conversation_enabled": delete_flag_ok,
        "htpm_parallel_tabs_count": len(gpt_tabs),
        "leftover_temp_chat_tabs": leftover_temp_chats,
        "remediation_calls": remediation_calls,
        "findings": findings,
    }


# ---------------------------------------------------------------------------
# Part B3: Gemini Web Pro (u/0..u/9) -> Google Flow Rotation Auditor
# ---------------------------------------------------------------------------


def _extract_gemini_state(snapshot: dict[str, Any]) -> dict[str, Any]:
    gem = _as_dict(snapshot.get("gemini_web")) or _as_dict(snapshot.get("gemini"))
    raw_accounts = _as_list(gem.get("accounts")) or _as_list(snapshot.get("gemini_accounts"))
    now_ms = _to_int_or_none(snapshot.get("now_ms") or gem.get("now_ms"))

    account_map: dict[str, dict[str, Any]] = {}
    if isinstance(gem.get("accounts"), dict):
        for k, v in gem["accounts"].items():
            pf = _normalize_gemini_prefix(k)
            if pf and isinstance(v, dict):
                account_map[pf] = dict(v)
    for item in raw_accounts:
        if isinstance(item, str):
            pf = _normalize_gemini_prefix(item)
            if pf:
                account_map[pf] = {"prefix": pf, "exhausted": False}
        elif isinstance(item, dict):
            pf = _normalize_gemini_prefix(item.get("prefix") or item.get("account") or item.get("id"))
            if pf:
                account_map[pf] = dict(item)

    healthy: list[str] = []
    exhausted: list[str] = []
    for pf in GEMINI_ORDERED_PROFILES:
        if pf not in account_map:
            continue
        info = account_map[pf]
        ex_until = _to_int_or_none(info.get("exhaustedUntil") or info.get("exhausted_until"))
        rem = _to_int_or_none(info.get("remaining_videos") or info.get("remaining") or info.get("quota"))
        in_cooldown = bool(ex_until and (now_ms is None or ex_until > now_ms))
        is_ex = bool(info.get("exhausted") is True or info.get("available") is False or in_cooldown or (rem is not None and rem <= 0))
        if is_ex:
            exhausted.append(pf)
        else:
            healthy.append(pf)

    active_pf = _normalize_gemini_prefix(gem.get("activePrefix") or gem.get("active_profile") or gem.get("active"))
    return {
        "configured": bool(account_map or gem),
        "known_profiles": [pf for pf in GEMINI_ORDERED_PROFILES if pf in account_map],
        "healthy_profiles": healthy,
        "exhausted_profiles": exhausted,
        "active_profile": active_pf,
    }


def _extract_flow_state(snapshot: dict[str, Any]) -> dict[str, Any]:
    flow_obj = _as_dict(snapshot.get("google_flow")) or _as_dict(snapshot.get("flow"))
    raw_accounts = _as_list(flow_obj.get("accounts")) or _as_list(snapshot.get("flow_accounts"))

    # Also support prefixCredits map from flow-driver.json
    prefix_credits = _as_dict(flow_obj.get("prefixCredits"))
    if not raw_accounts and prefix_credits:
        for pf, info in prefix_credits.items():
            if isinstance(info, dict):
                raw_accounts.append({"prefix": pf, **info})

    min_credits = _as_dict(flow_obj.get("minCredits"))
    cfg_video_min = _to_int_or_none(min_credits.get("video"))
    cfg_image_min = _to_int_or_none(min_credits.get("image"))

    active_raw = _norm_str(flow_obj.get("active") or flow_obj.get("active_account") or flow_obj.get("active_email"))
    preferred_raw = _norm_str(flow_obj.get("preferredEmail") or flow_obj.get("preferred_email"))

    cdp_obj = _as_dict(snapshot.get("brave_cdp")) or _as_dict(snapshot.get("cdp"))
    raw_tabs = _as_list(cdp_obj.get("tabs")) or _as_list(snapshot.get("tabs"))
    flow_tabs_open = any(
        isinstance(t, dict)
        and _classify_tab_owner(t) == "agent"
        and re.match(r"^https?://flow\.google\.com\b", _norm_str(t.get("url")), re.IGNORECASE)
        for t in raw_tabs
    )

    manifest = _as_dict(snapshot.get("manifest"))
    manifest_targets_flow = (
        manifest.get("mode") == "video"
        and any(
            isinstance(p, dict)
            and any("flow" in _norm_str(x).lower() for x in _as_list(p.get("queue")) + _as_list(p.get("provider_chain")))
            for p in _as_list(manifest.get("planned"))
        )
    )
    active_provider = _norm_str(snapshot.get("active_video_provider") or flow_obj.get("active_provider")).lower()
    flow_active = bool(
        flow_obj.get("active_session") is True
        or flow_obj.get("is_active") is True
        or flow_tabs_open
        or manifest_targets_flow
        or "flow" in active_provider
    )

    return {
        "configured": bool(flow_obj or raw_accounts or flow_tabs_open),
        "flow_active": flow_active,
        "flow_tabs_open": flow_tabs_open,
        "raw_accounts": raw_accounts,
        "active_raw": active_raw,
        "preferred_raw": preferred_raw,
        "worker_targets": _as_list(flow_obj.get("workerTargets")),
        "cfg_video_min": cfg_video_min,
        "cfg_image_min": cfg_image_min,
        "fallback_accounts_in_manifest": [
            str(x)
            for p in _as_list(manifest.get("planned"))
            if isinstance(p, dict)
            for x in _as_list(p.get("fallback_chain"))
        ],
    }


def audit_gemini_and_flow_rotation(snapshot: dict[str, Any]) -> dict[str, Any]:
    gem = _extract_gemini_state(snapshot)
    fl = _extract_flow_state(snapshot)
    findings: list[dict[str, Any]] = []

    healthy_gem = gem["healthy_profiles"]
    exhausted_gem = gem["exhausted_profiles"]
    active_gem = gem["active_profile"]

    # 1. Gemini Web Pro u/0..u/9 sequential order check
    gem_order_valid = True
    if active_gem and healthy_gem and active_gem != healthy_gem[0]:
        gem_order_valid = False
        findings.append(_finding(
            "GEMINI_ROTATION_OUT_OF_ORDER",
            "warning",
            "account_rotation",
            f"Gemini Web Pro đang dùng {active_gem} trong khi {healthy_gem[0]} vẫn chưa cạn lượt (phải xoay tuần tự u/0 → u/9).",
            remediation=f"Ưu tiên chạy cạn {healthy_gem[0]} trước khi chuyển sang {active_gem}.",
            details={"active": active_gem, "expected_first_healthy": healthy_gem[0]},
        ))

    # 2. Gemini Web Pro u/0..u/9 must be exhausted BEFORE opening Google Flow
    exhausted_all_before_flow = True
    if fl["flow_active"] and len(healthy_gem) > 0:
        exhausted_all_before_flow = False
        findings.append(_finding(
            "PREMATURE_FLOW_ACTIVATION_GEMINI_NOT_EXHAUSTED",
            "violation",
            "account_rotation",
            f"Đã mở/kích hoạt Google Flow trong khi Gemini Web Pro vẫn còn {len(healthy_gem)} nick chưa cạn: {', '.join(healthy_gem)}.",
            remediation=f"Xoay cạn 100% Gemini Web Pro ({', '.join(healthy_gem)}) trước khi mở sang Google Flow.",
            details={"healthy_gemini_profiles": healthy_gem, "flow_tabs_open": fl["flow_tabs_open"]},
        ))

    # 3. Google Flow: auto-exclude capcut274 + switch when video < 20 or image < 5
    if fl["cfg_video_min"] is not None and fl["cfg_video_min"] < FLOW_VIDEO_MIN_CREDITS:
        findings.append(_finding(
            "FLOW_VIDEO_THRESHOLD_TOO_LOW",
            "violation",
            "account_rotation",
            f"Ngưỡng đổi nick video trên Flow đang là {fl['cfg_video_min']} (< {FLOW_VIDEO_MIN_CREDITS}).",
            remediation=f"Đặt ngưỡng đổi nick bắt buộc: video < {FLOW_VIDEO_MIN_CREDITS}, image < {FLOW_IMAGE_MIN_CREDITS}.",
        ))
    if fl["cfg_image_min"] is not None and fl["cfg_image_min"] < FLOW_IMAGE_MIN_CREDITS:
        findings.append(_finding(
            "FLOW_IMAGE_THRESHOLD_TOO_LOW",
            "violation",
            "account_rotation",
            f"Ngưỡng đổi nick ảnh trên Flow đang là {fl['cfg_image_min']} (< {FLOW_IMAGE_MIN_CREDITS}).",
            remediation=f"Đặt ngưỡng đổi nick bắt buộc: video < {FLOW_VIDEO_MIN_CREDITS}, image < {FLOW_IMAGE_MIN_CREDITS}.",
        ))

    excluded_accounts: list[dict[str, Any]] = []
    below_threshold_accounts: list[dict[str, Any]] = []
    eligible_accounts: list[dict[str, Any]] = []
    active_account_rec: dict[str, Any] | None = None
    active_excluded_hit = False

    for idx, acc in enumerate(fl["raw_accounts"]):
        if isinstance(acc, str):
            acc_obj: dict[str, Any] = {"email": acc}
        elif isinstance(acc, dict):
            acc_obj = acc
        else:
            continue

        aid = _norm_str(acc_obj.get("id"))
        email = _norm_str(acc_obj.get("email") or acc_obj.get("account") or acc_obj.get("name") or acc_obj.get("prefix") or f"flow-{idx + 1}")
        label = email or aid
        is_active = bool(
            acc_obj.get("active") is True
            or (fl["active_raw"] and fl["active_raw"].lower() in {aid.lower(), email.lower()})
        )

        if _is_excluded_capcut274(email) or _is_excluded_capcut274(aid) or _is_excluded_capcut274(acc_obj.get("name")):
            excluded_accounts.append({
                "account": label,
                "reason": "AUTO_EXCLUDED_CAPCUT274",
                "was_active": is_active,
            })
            if is_active:
                active_excluded_hit = True
            continue

        generic_credits = _to_int_or_none(acc_obj.get("credits"))
        video_credits = _to_int_or_none(
            acc_obj.get("video_credits") if acc_obj.get("video_credits") is not None else (
                acc_obj.get("credits_video") if acc_obj.get("credits_video") is not None else acc_obj.get("videoCredits")
            )
        )
        image_credits = _to_int_or_none(
            acc_obj.get("image_credits") if acc_obj.get("image_credits") is not None else (
                acc_obj.get("credits_image") if acc_obj.get("credits_image") is not None else acc_obj.get("imageCredits")
            )
        )
        if video_credits is None:
            video_credits = generic_credits
        if image_credits is None:
            image_credits = generic_credits

        low_video = video_credits is not None and video_credits < FLOW_VIDEO_MIN_CREDITS
        low_image = image_credits is not None and image_credits < FLOW_IMAGE_MIN_CREDITS
        explicit_ex = acc_obj.get("exhausted") is True

        rec = {
            "account": label,
            "id": aid or label,
            "video_credits": video_credits,
            "image_credits": image_credits,
            "active": is_active,
        }
        if is_active:
            active_account_rec = rec

        if low_video or low_image or explicit_ex:
            reasons = []
            if low_video:
                reasons.append(f"video_credits={video_credits} < {FLOW_VIDEO_MIN_CREDITS}")
            if low_image:
                reasons.append(f"image_credits={image_credits} < {FLOW_IMAGE_MIN_CREDITS}")
            if explicit_ex and not reasons:
                reasons.append("marked_exhausted")
            below_threshold_accounts.append({**rec, "reasons": reasons})
        else:
            eligible_accounts.append(rec)

    # Check preferredEmail, workerTargets, and manifest fallback_chain for capcut274
    capcut_refs: list[str] = []
    if _is_excluded_capcut274(fl["preferred_raw"]):
        capcut_refs.append(f"preferredEmail={fl['preferred_raw']}")
    if _is_excluded_capcut274(fl["active_raw"]):
        capcut_refs.append(f"active={fl['active_raw']}")
    for wt in fl["worker_targets"]:
        if isinstance(wt, dict) and _is_excluded_capcut274(wt.get("email") or wt.get("account")):
            capcut_refs.append(f"workerTarget={wt.get('email') or wt.get('account')}")
    for fb in fl["fallback_accounts_in_manifest"]:
        if _is_excluded_capcut274(fb):
            capcut_refs.append(f"manifest={fb}")

    if active_excluded_hit or capcut_refs:
        findings.append(_finding(
            "FLOW_EXCLUDED_ACCOUNT_CAPCUT274_ACTIVE",
            "violation",
            "account_rotation",
            "Tài khoản capcut274 nằm trong danh sách tự động loại nhưng vẫn đang được gắn ưu tiên/hoạt động.",
            remediation="Loại bỏ capcut274 khỏi danh sách xoay vòng và chuyển sang nick Google Flow hợp lệ còn điểm.",
            details={"references": sorted(set(capcut_refs)), "excluded": excluded_accounts},
        ))

    switch_recommended_to = eligible_accounts[0]["account"] if eligible_accounts else None
    switch_actions: list[dict[str, Any]] = []

    if active_excluded_hit and switch_recommended_to:
        switch_actions.append({
            "action": "switch_flow_account",
            "from_account": fl["active_raw"] or "capcut274",
            "to_account": switch_recommended_to,
            "reason": "AUTO_EXCLUDED_CAPCUT274",
        })

    if active_account_rec and any(b["account"] == active_account_rec["account"] for b in below_threshold_accounts):
        b_item = next(b for b in below_threshold_accounts if b["account"] == active_account_rec["account"])
        findings.append(_finding(
            "FLOW_ACCOUNT_SWITCH_REQUIRED",
            "violation",
            "account_rotation",
            f"Nick Flow đang dùng '{active_account_rec['account']}' dưới ngưỡng điểm ({', '.join(b_item['reasons'])}).",
            remediation=(
                f"Đổi ngay sang '{switch_recommended_to}'."
                if switch_recommended_to
                else "Không còn nick Flow nào đạt ngưỡng video >= 20 & image >= 5; chuyển dự phòng Sora/Muse."
            ),
            details={"from": active_account_rec["account"], "to": switch_recommended_to, "reasons": b_item["reasons"]},
        ))
        switch_actions.append({
            "action": "switch_flow_account",
            "from_account": active_account_rec["account"],
            "to_account": switch_recommended_to,
            "reason": "; ".join(b_item["reasons"]),
        })
    elif below_threshold_accounts and not eligible_accounts and fl["flow_active"]:
        findings.append(_finding(
            "FLOW_ALL_ACCOUNTS_BELOW_THRESHOLD",
            "violation",
            "account_rotation",
            "Mọi tài khoản Google Flow đều dưới ngưỡng (video < 20 hoặc image < 5) hoặc bị loại.",
            remediation="Chuyển sang dự phòng Sora hoặc Muse (vẫn truyền referenceNodeIds).",
        ))

    return {
        "gemini_web_pro": {
            "configured": gem["configured"],
            "ordered_profiles": list(GEMINI_ORDERED_PROFILES),
            "known_profiles": gem["known_profiles"],
            "healthy_profiles": healthy_gem,
            "exhausted_profiles": exhausted_gem,
            "active_profile": active_gem,
            "exhausted_all_before_flow": exhausted_all_before_flow,
            "order_valid": gem_order_valid,
        },
        "google_flow": {
            "configured": fl["configured"],
            "flow_active": fl["flow_active"],
            "thresholds": {"video_min": FLOW_VIDEO_MIN_CREDITS, "image_min": FLOW_IMAGE_MIN_CREDITS},
            "excluded_accounts": excluded_accounts,
            "below_threshold_accounts": below_threshold_accounts,
            "eligible_accounts": eligible_accounts,
            "active_account": active_account_rec["account"] if active_account_rec else (fl["active_raw"] or None),
            "switch_recommended_to": switch_recommended_to,
            "switch_actions": switch_actions,
        },
        "findings": findings,
    }


# ---------------------------------------------------------------------------
# Part C: Read-Only Live Port Probe (--probe-live, timeout=1.5s)
# ---------------------------------------------------------------------------


def default_http_get(url: str, timeout: float = PROBE_TIMEOUT_S) -> tuple[int, str]:
    req = urllib.request.Request(url, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read(256 * 1024).decode("utf-8", errors="replace")
        return int(resp.getcode() or 200), raw


def probe_live_services(
    enabled: bool,
    http_getter: Callable[[str, float], tuple[int, str]] | None = None,
    timeout_s: float = PROBE_TIMEOUT_S,
) -> dict[str, Any]:
    if not enabled:
        return {
            "probed": False,
            "timeout_s": timeout_s,
            "services": {
                k: {
                    "name": spec["name"],
                    "port": spec["port"],
                    "url": spec["probe_urls"][0],
                    "alive": None,
                    "status_code": None,
                    "error": None,
                }
                for k, spec in SERVICE_SPECS.items()
            },
            "missing_services": [],
            "safe_startup_commands": [],
            "live_cdp_tabs": [],
        }

    getter = http_getter or default_http_get
    services_out: dict[str, Any] = {}
    missing_services: list[str] = []
    safe_startup_commands: list[dict[str, Any]] = []
    live_cdp_tabs: list[dict[str, Any]] = []

    for svc_key, spec in SERVICE_SPECS.items():
        alive = False
        status_code: int | None = None
        used_url = spec["probe_urls"][0]
        last_err: str | None = None
        payload_preview = ""

        for url in spec["probe_urls"]:
            used_url = url
            try:
                code, body = getter(url, timeout_s)
                status_code = code
                if 200 <= code < 500:
                    alive = True
                    payload_preview = body[:200]
                    last_err = None
                    break
                last_err = f"HTTP {code}"
            except Exception as exc:
                last_err = str(exc)

        services_out[svc_key] = {
            "name": spec["name"],
            "port": spec["port"],
            "url": used_url,
            "alive": alive,
            "status_code": status_code,
            "error": last_err if not alive else None,
            "sample": payload_preview if alive else "",
        }
        if not alive:
            missing_services.append(svc_key)
            safe_startup_commands.append({
                "service": svc_key,
                "name": spec["name"],
                "port": spec["port"],
                "command": spec["safe_start_command"],
                "alt_command": spec["alt_start_command"],
                "note": spec["note"],
                "zero_taskkill_verified": not bool(FORBIDDEN_KILL_CMD_RE.search(spec["safe_start_command"])),
            })

    # Read-only inspect live tabs if Brave CDP :9333 is alive
    if services_out["brave_cdp"]["alive"]:
        try:
            code, raw = getter(SERVICE_SPECS["brave_cdp"]["tabs_url"], timeout_s)
            if code == 200:
                parsed = json.loads(raw)
                if isinstance(parsed, list):
                    live_cdp_tabs = [
                        t for t in parsed
                        if isinstance(t, dict) and t.get("type", "page") == "page"
                    ]
        except Exception:
            pass

    return {
        "probed": True,
        "timeout_s": timeout_s,
        "services": services_out,
        "missing_services": missing_services,
        "safe_startup_commands": safe_startup_commands,
        "live_cdp_tabs": live_cdp_tabs,
    }


# ---------------------------------------------------------------------------
# Combined Doctor Pipeline
# ---------------------------------------------------------------------------


def diagnose_all(
    snapshot: dict[str, Any],
    max_parallel_tabs: int = DEFAULT_MAX_PARALLEL_TABS,
    probe_live: bool = False,
    http_getter: Callable[[str, float], tuple[int, str]] | None = None,
) -> dict[str, Any]:
    if not isinstance(snapshot, dict):
        raise DoctorInputError("Snapshot JSON phải là một JSON object ({...}).")

    live_probe = probe_live_services(enabled=probe_live, http_getter=http_getter, timeout_s=PROBE_TIMEOUT_S)
    canvas_res = diagnose_canvas_nodes(snapshot)
    cdp_res = audit_brave_cdp(
        snapshot,
        max_parallel_tabs=max_parallel_tabs,
        live_tabs_observed=live_probe.get("live_cdp_tabs"),
    )
    gpt_res = audit_chatgpt_htpm(snapshot)
    rot_res = audit_gemini_and_flow_rotation(snapshot)

    all_findings: list[dict[str, Any]] = (
        canvas_res["findings"]
        + cdp_res["findings"]
        + gpt_res["findings"]
        + rot_res["findings"]
    )
    for svc_key in live_probe["missing_services"]:
        spec = SERVICE_SPECS[svc_key]
        all_findings.append(_finding(
            f"SERVICE_OFFLINE_{svc_key.upper()}",
            "warning",
            "live_probe",
            f"Dịch vụ {spec['name']} (127.0.0.1:{spec['port']}) chưa mở.",
            remediation=spec["safe_start_command"],
        ))

    violations = [f for f in all_findings if f["severity"] == "violation"]
    warnings = [f for f in all_findings if f["severity"] == "warning"]

    if violations:
        overall_status = "CRITICAL_VIOLATION"
    elif warnings or canvas_res["cleanup_node_ids"] or cdp_res["cdp_close_commands"] or live_probe["missing_services"]:
        overall_status = "ACTION_NEEDED"
    else:
        overall_status = "HEALTHY"

    recommended_actions: list[str] = []
    if canvas_res["cleanup_node_ids"]:
        recommended_actions.append(
            f"Dọn {len(canvas_res['cleanup_node_ids'])} node khỏi Infinite Canvas bằng cleanup_exported_canvas_nodes()."
        )
    if cdp_res["cdp_close_commands"]:
        recommended_actions.append(
            f"Đóng êm {len(cdp_res['cdp_close_commands'])} tab nền trùng lặp qua Brave CDP Target.closeTarget."
        )
    if gpt_res["remediation_calls"]:
        recommended_actions.append(
            f"Xóa {len(gpt_res['remediation_calls'])} đoạn chat tạm HTPM qua window.__chatgptUi.deleteCurrentConversation()."
        )
    for sw in rot_res["google_flow"]["switch_actions"]:
        recommended_actions.append(
            f"Đổi nick Flow từ {sw['from_account']} sang {sw['to_account'] or 'Sora/Muse'} ({sw['reason']})."
        )
    for st in live_probe["safe_startup_commands"]:
        recommended_actions.append(f"Khởi động {st['name']} (:{st['port']}): {st['command']}")

    # Strip live_cdp_tabs from probe sub-dict if large, keep summary count
    live_probe_out = {k: v for k, v in live_probe.items() if k != "live_cdp_tabs"}
    live_probe_out["live_cdp_tabs_count"] = len(live_probe.get("live_cdp_tabs", []))

    return {
        "schema": SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "safety_policy": {
            "safe_mode": "ABSOLUTE_READ_ONLY_PLAN",
            "zero_taskkill": True,
            "zero_stop_process": True,
            "preserves_user_tabs": True,
            "max_parallel_tabs_policy": max_parallel_tabs,
            "hard_max_parallel_tabs": HARD_MAX_PARALLEL_TABS,
        },
        "overall_status": overall_status,
        "summary": {
            "total_violations": len(violations),
            "total_warnings": len(warnings),
            "orphaned_exported_nodes_count": len(canvas_res["orphaned_exported_nodes"]),
            "cleanup_nodes_count": len(canvas_res["cleanup_node_ids"]),
            "projected_remaining_nodes": canvas_res["projected_remaining_nodes"],
            "bring_to_front_violations": cdp_res["bring_to_front_violation_count"],
            "chatgpt_htpm_compliant": gpt_res["htpm_project_locked"] and gpt_res["delete_current_conversation_enabled"],
            "gemini_exhausted_before_flow": rot_res["gemini_web_pro"]["exhausted_all_before_flow"],
            "flow_capcut274_excluded": not any(
                f["code"] == "FLOW_EXCLUDED_ACCOUNT_CAPCUT274_ACTIVE" for f in violations
            ),
            "missing_services_count": len(live_probe["missing_services"]),
        },
        "canvas_janitor": canvas_res,
        "brave_cdp_audit": cdp_res,
        "chatgpt_htpm_audit": gpt_res,
        "account_rotation_audit": rot_res,
        "live_ports_probe": live_probe_out,
        "violations": violations,
        "warnings": warnings,
        "recommended_actions": recommended_actions,
    }


def _verify_plan_contains_zero_kill_commands(plan: dict[str, Any]) -> bool:
    serialized = json.dumps(plan, ensure_ascii=False)
    # Check command fields & remediation strings specifically (not descriptive safety_policy keys)
    targets: list[str] = []
    for cmd in _as_list(_as_dict(plan.get("live_ports_probe")).get("safe_startup_commands")):
        if isinstance(cmd, dict):
            targets.append(_norm_str(cmd.get("command")))
            targets.append(_norm_str(cmd.get("alt_command")))
    for act in _as_list(plan.get("recommended_actions")):
        targets.append(_norm_str(act))
    for pyc in _as_list(_as_dict(_as_dict(plan.get("canvas_janitor")).get("cleanup_commands")).get("python_calls")):
        if isinstance(pyc, dict):
            targets.append(_norm_str(pyc.get("python_snippet")))
    for cdp_c in _as_list(_as_dict(plan.get("brave_cdp_audit")).get("cdp_close_commands")):
        if isinstance(cdp_c, dict):
            targets.append(_norm_str(cdp_c.get("cdp_method")))
    _ = serialized  # keep JSON roundtrip verified
    return not any(FORBIDDEN_KILL_CMD_RE.search(t) for t in targets)


# ---------------------------------------------------------------------------
# Offline Deterministic Self-Test (>= 15 test cases)
# ---------------------------------------------------------------------------


def run_self_test() -> int:
    checks: list[tuple[str, bool]] = []

    # 1. Canvas Janitor: orphaned exported nodes + helper cleanup -> keeps 1 export:folder root
    snap1 = {
        "canvas": {
            "nodes": [
                {"id": "exp-root", "type": "export:folder", "title": "Xuất file"},
                {"id": "img-1", "type": "image", "title": "ref_s01", "metadata": {"status": "success", "content": "data:image/png;base64,AAA"}},
                {"id": "cfg-1", "type": "config", "title": "CFG_s01"},
                {"id": "vid-1", "type": "video", "title": "vid_s01", "metadata": {"status": "success"}},
            ],
            "connections": [
                {"fromNodeId": "cfg-1", "toNodeId": "img-1"},
                {"fromNodeId": "img-1", "toNodeId": "vid-1"},
            ],
        },
        "export_manifest": {
            "items": [
                {"nodeId": "img-1", "path": "C:/AI/full studio/canvas/exports/img1.png"},
                {"nodeId": "vid-1", "path": "C:/AI/full studio/canvas/exports/vid1.mp4"},
            ]
        },
    }
    p1 = diagnose_all(snap1)
    cj1 = p1["canvas_janitor"]
    checks.append((
        "T01 canvas janitor orphaned exported + 1 root",
        [x["id"] for x in cj1["orphaned_exported_nodes"]] == ["img-1", "vid-1"]
        and cj1["cleanup_node_ids"] == ["img-1", "cfg-1", "vid-1"]
        and cj1["projected_remaining_nodes"] == 1
        and cj1["is_lean_single_root"] is True
        and cj1["cleanup_commands"]["python_calls"][0]["function"] == "cleanup_exported_canvas_nodes"
        and cj1["cleanup_commands"]["agent_api_calls"][0]["body"]["name"] == "canvas_delete_nodes",
    ))

    # 2. Canvas Janitor: protects running nodes and their feeding reference images
    snap2 = {
        "nodes": [
            {"id": "exp-root", "type": "export:folder"},
            {"id": "img-ref", "type": "image", "exported": True},
            {"id": "vid-running", "type": "video", "metadata": {"status": "running"}},
            {"id": "vid-done", "type": "video", "exported": True},
        ],
        "connections": [{"fromNodeId": "img-ref", "toNodeId": "vid-running"}],
    }
    cj2 = diagnose_canvas_nodes(snap2)
    checks.append((
        "T02 canvas protects running node & its ref dependency",
        "vid-running" in cj2["in_flight_protected_nodes"]
        and "img-ref" in cj2["in_flight_protected_nodes"]
        and "vid-running" not in cj2["cleanup_node_ids"]
        and "img-ref" not in cj2["cleanup_node_ids"]
        and cj2["cleanup_node_ids"] == ["vid-done"],
    ))

    # 3. Canvas Janitor: explicit root_node_id + error nodes + high RAM bloat risk
    snap3 = {
        "root_node_id": "master-char",
        "nodes": [
            {"id": "master-char", "type": "image", "metadata": {"status": "success", "content": "x" * (3 * 1024 * 1024)}},
            {"id": "vid-err", "type": "video", "metadata": {"status": "error", "error": "timeout"}},
            {"id": "vid-ok", "type": "video", "metadata": {"status": "success", "exported": True}},
        ],
    }
    cj3 = diagnose_canvas_nodes(snap3)
    checks.append((
        "T03 explicit root_node_id + error cleanup + RAM bloat",
        cj3["root_node_ids"] == ["master-char"]
        and cj3["cleanup_node_ids"] == ["vid-err", "vid-ok"]
        and cj3["projected_remaining_nodes"] == 1
        and cj3["ram_bloat_risk"] in {"MEDIUM", "HIGH"},
    ))

    # 4. Canvas Janitor: missing export:folder / root warns NO_ROOT_NODE_ON_CANVAS
    snap4 = {
        "nodes": [
            {"id": "v1", "type": "video", "exported": True},
            {"id": "v2", "type": "video", "exported": True},
        ]
    }
    cj4 = diagnose_canvas_nodes(snap4)
    checks.append((
        "T04 missing root node warning when no export:folder",
        len(cj4["orphaned_exported_nodes"]) == 2
        and any(f["code"] == "NO_ROOT_NODE_ON_CANVAS" for f in cj4["findings"]),
    ))

    # 5. Canvas Janitor: > 50 nodes chunked cleanly into 2 cleanup API batches
    snap5 = {
        "nodes": [{"id": "exp-root", "type": "export:folder"}] + [
            {"id": f"v-{i:03d}", "type": "video", "exported": True} for i in range(65)
        ]
    }
    cj5 = diagnose_canvas_nodes(snap5)
    checks.append((
        "T05 cleanup batching >50 nodes",
        len(cj5["cleanup_node_ids"]) == 65
        and len(cj5["cleanup_commands"]["python_calls"]) == 2
        and len(cj5["cleanup_commands"]["python_calls"][0]["node_ids"]) == 50
        and len(cj5["cleanup_commands"]["python_calls"][1]["node_ids"]) == 15,
    ))

    # 6. Brave CDP: 100% createBackgroundPage + 0% bringToFront + user tabs preserved
    snap6 = {
        "brave_cdp": {
            "tabs": [
                {"id": "u1", "url": "https://chat.zalo.me/", "owner": "user"},
                {"id": "a1", "url": HTPM_PROJECT_URL, "created_via": "createBackgroundPage", "background": True, "bring_to_front_called": False, "busy": True},
                {"id": "a2", "url": "https://gemini.google.com/u/0/videos", "created_via": "createBackgroundPage", "background": True, "bring_to_front_count": 0, "busy": True},
            ]
        }
    }
    cdp6 = audit_brave_cdp(snap6, max_parallel_tabs=4)
    checks.append((
        "T06 brave CDP 100% createBackgroundPage & 0% bringToFront",
        cdp6["create_background_page_compliance_pct"] == 100.0
        and cdp6["bring_to_front_violation_count"] == 0
        and cdp6["user_personal_tabs_count"] == 1
        and len(cdp6["findings"]) == 0,
    ))

    # 7. Brave CDP: bringToFront mouse-steal violation caught
    snap7 = {
        "brave_cdp": {
            "tabs": [
                {"id": "t-steal", "url": "https://flow.google.com/project/1", "created_via": "createBackgroundPage", "bring_to_front_called": True},
            ],
            "driver_audit": {"bring_to_front_calls": 2},
        }
    }
    cdp7 = audit_brave_cdp(snap7, max_parallel_tabs=4)
    checks.append((
        "T07 catch bringToFront mouse stealing",
        cdp7["bring_to_front_violation_count"] >= 1
        and any(f["code"] == "BRING_TO_FRONT_MOUSE_STEAL_DETECTED" for f in cdp7["findings"]),
    ))

    # 8. Brave CDP: newPage (non-background) violation caught
    snap8 = {
        "brave_cdp": {
            "tabs": [
                {"id": "t-fg", "url": "https://gemini.google.com/u/1/videos", "created_via": "newPage", "background": False},
            ]
        }
    }
    cdp8 = audit_brave_cdp(snap8, max_parallel_tabs=4)
    checks.append((
        "T08 catch non-createBackgroundPage (newPage)",
        cdp8["create_background_page_compliance_pct"] == 0.0
        and any(f["code"] == "TAB_NOT_CREATED_VIA_CREATE_BACKGROUND_PAGE" for f in cdp8["findings"]),
    ))

    # 9. Brave CDP: parallel tabs exceeding --max-parallel-tabs 4 and hard cap 5
    snap9 = {
        "brave_cdp": {
            "tabs": [
                {"id": f"f{i}", "url": f"https://flow.google.com/project/{i}", "created_via": "createBackgroundPage", "busy": True}
                for i in range(5)
            ]
        }
    }
    cdp9a = audit_brave_cdp(snap9, max_parallel_tabs=4)
    cdp9b = audit_brave_cdp(snap9, max_parallel_tabs=7)
    checks.append((
        "T09 parallel tab limit (>4 & >hard cap 5)",
        any(f["code"] == "PARALLEL_TABS_EXCEED_LIMIT" for f in cdp9a["findings"])
        and cdp9b["max_parallel_tabs_effective"] == 5
        and any(f["code"] == "HARD_MAX_PARALLEL_TABS_EXCEEDED" for f in cdp9b["findings"]),
    ))

    # 10. Brave CDP: safe idle duplicate cleanup preserves busy & user tabs, 0% taskkill
    snap10 = {
        "brave_cdp": {
            "tabs": [
                {"id": "zalo", "url": "https://chat.zalo.me/", "owner": "user"},
                {"id": "flow-busy", "url": "https://flow.google.com/project/busy", "created_via": "createBackgroundPage", "busy": True},
                {"id": "flow-idle-1", "url": "https://flow.google.com/project/p1", "created_via": "createBackgroundPage", "busy": False},
                {"id": "flow-idle-2", "url": "https://flow.google.com/project/p2", "created_via": "createBackgroundPage", "busy": False},
                {"id": "blank-1", "url": "about:blank"},
            ]
        }
    }
    cdp10 = audit_brave_cdp(snap10, max_parallel_tabs=4)
    close_ids10 = {c["id"] for c in cdp10["idle_duplicate_tabs_to_close_cdp"]}
    checks.append((
        "T10 idle duplicate CDP close preserves user & busy tabs",
        close_ids10 == {"flow-idle-2", "blank-1"}
        and "zalo" not in close_ids10
        and "flow-busy" not in close_ids10,
    ))

    # 11. ChatGPT HTPM: compliant config & tabs
    snap11 = {
        "chatgpt": {
            "project_id": HTPM_PROJECT_ID,
            "project_url": HTPM_PROJECT_URL,
            "deleteCurrentConversation": True,
            "keepChat": False,
        },
        "tabs": [
            {"id": "g1", "url": HTPM_PROJECT_URL, "created_via": "createBackgroundPage"},
            {"id": "g2", "url": HTPM_PROJECT_URL, "created_via": "createBackgroundPage"},
        ],
    }
    gpt11 = audit_chatgpt_htpm(snap11)
    checks.append((
        "T11 chatgpt HTPM compliant + deleteCurrentConversation=True",
        gpt11["htpm_project_locked"] is True
        and gpt11["delete_current_conversation_enabled"] is True
        and len(gpt11["findings"]) == 0,
    ))

    # 12. ChatGPT HTPM: wrong project ID + missing deleteCurrentConversation + leftover /c/ tab
    snap12 = {
        "chatgpt": {
            "project_id": "g-p-6b03c9b49b68819188e93910a01de7b1",
            "deleteCurrentConversation": False,
        },
        "tabs": [
            {"id": "g-left", "url": "https://chatgpt.com/c/12345678-aaaa-bbbb-cccc-1234567890ab", "downloaded": True, "conversation_deleted": False},
        ],
    }
    gpt12 = audit_chatgpt_htpm(snap12)
    codes12 = {f["code"] for f in gpt12["findings"]}
    checks.append((
        "T12 catch wrong HTPM project, disabled delete flag & leftover /c/",
        {"CHATGPT_NOT_IN_HTPM_PROJECT", "CHATGPT_DELETE_CURRENT_CONVERSATION_NOT_ENABLED", "CHATGPT_TEMP_CHAT_NOT_DELETED"} <= codes12
        and len(gpt12["remediation_calls"]) == 1,
    ))

    # 13. Gemini Web Pro u/0..u/9 NOT exhausted before opening Google Flow -> violation
    snap13 = {
        "gemini_web": {
            "accounts": [{"prefix": f"u/{i}", "exhausted": i < 8} for i in range(10)]
        },
        "google_flow": {
            "active_session": True,
            "accounts": [{"email": "hangndna@gmail.com", "video_credits": 120, "image_credits": 40, "active": True}],
        },
    }
    rot13 = audit_gemini_and_flow_rotation(snap13)
    checks.append((
        "T13 catch premature Google Flow before Gemini u/8..u/9 exhausted",
        rot13["gemini_web_pro"]["exhausted_all_before_flow"] is False
        and rot13["gemini_web_pro"]["healthy_profiles"] == ["u/8", "u/9"]
        and any(f["code"] == "PREMATURE_FLOW_ACTIVATION_GEMINI_NOT_EXHAUSTED" for f in rot13["findings"]),
    ))

    # 14. Gemini Web Pro all exhausted -> Flow allowed; also detect out-of-order Gemini usage
    snap14a = {
        "gemini_web": {"accounts": [{"prefix": f"u/{i}", "exhausted": True} for i in range(10)]},
        "google_flow": {
            "active_session": True,
            "accounts": [{"email": "hangndna@gmail.com", "video_credits": 100, "image_credits": 25, "active": True}],
        },
    }
    snap14b = {
        "gemini_web": {
            "activePrefix": "u/3",
            "accounts": [{"prefix": f"u/{i}", "exhausted": i == 0} for i in range(10)],
        }
    }
    rot14a = audit_gemini_and_flow_rotation(snap14a)
    rot14b = audit_gemini_and_flow_rotation(snap14b)
    checks.append((
        "T14 gemini all-exhausted allows Flow & detects out-of-order",
        rot14a["gemini_web_pro"]["exhausted_all_before_flow"] is True
        and rot14b["gemini_web_pro"]["order_valid"] is False
        and any(f["code"] == "GEMINI_ROTATION_OUT_OF_ORDER" for f in rot14b["findings"]),
    ))

    # 15. Google Flow auto-excludes capcut274 / capcutvid274 & recommends hangndna
    snap15 = {
        "gemini_web": {"accounts": [{"prefix": f"u/{i}", "exhausted": True} for i in range(10)]},
        "google_flow": {
            "active_session": True,
            "preferredEmail": "capcut274@gmail.com",
            "accounts": [
                {"email": "capcut274@gmail.com", "video_credits": 500, "image_credits": 100, "active": True},
                {"email": "capcutvid274@gmail.com", "video_credits": 300, "image_credits": 50},
                {"email": "hangndna@gmail.com", "video_credits": 150, "image_credits": 30},
            ],
        },
    }
    rot15 = audit_gemini_and_flow_rotation(snap15)
    fl15 = rot15["google_flow"]
    checks.append((
        "T15 auto-exclude capcut274 & switch to hangndna",
        len(fl15["excluded_accounts"]) == 2
        and [a["account"] for a in fl15["eligible_accounts"]] == ["hangndna@gmail.com"]
        and fl15["switch_recommended_to"] == "hangndna@gmail.com"
        and any(f["code"] == "FLOW_EXCLUDED_ACCOUNT_CAPCUT274_ACTIVE" for f in rot15["findings"]),
    ))

    # 16. Google Flow credit threshold switch: video < 20 or image < 5 (exact boundary 20 & 5 passes)
    snap16a = {
        "gemini_web": {"accounts": [{"prefix": f"u/{i}", "exhausted": True} for i in range(10)]},
        "google_flow": {
            "active_session": True,
            "accounts": [
                {"email": "low_vid@gmail.com", "video_credits": 19, "image_credits": 50, "active": True},
                {"email": "low_img@gmail.com", "video_credits": 100, "image_credits": 4},
                {"email": "exact_ok@gmail.com", "video_credits": 20, "image_credits": 5},
            ],
        },
    }
    rot16a = audit_gemini_and_flow_rotation(snap16a)
    fl16a = rot16a["google_flow"]
    checks.append((
        "T16 flow threshold switch video<20 or image<5; 20 & 5 exact OK",
        len(fl16a["below_threshold_accounts"]) == 2
        and [a["account"] for a in fl16a["eligible_accounts"]] == ["exact_ok@gmail.com"]
        and fl16a["switch_recommended_to"] == "exact_ok@gmail.com"
        and any(f["code"] == "FLOW_ACCOUNT_SWITCH_REQUIRED" for f in rot16a["findings"]),
    ))

    # 17. Read-only --probe-live with mocked offline HTTP getter (verifies timeout 1.5s & safe startup commands)
    seen_timeouts: list[float] = []

    def mock_http_get(url: str, timeout: float) -> tuple[int, str]:
        seen_timeouts.append(timeout)
        if ":17371/" in url:
            return 200, '{"ok": true}'
        raise ConnectionRefusedError("mock offline")

    lp17 = probe_live_services(enabled=True, http_getter=mock_http_get)
    checks.append((
        "T17 offline mocked --probe-live timeout=1.5s & startup cmds",
        lp17["probed"] is True
        and all(t == 1.5 for t in seen_timeouts)
        and lp17["services"]["canvas_agent"]["alive"] is True
        and lp17["missing_services"] == ["brave_cdp", "voice_studio"]
        and len(lp17["safe_startup_commands"]) == 2
        and all(c["zero_taskkill_verified"] for c in lp17["safe_startup_commands"]),
    ))

    # 18. Safety policy + full CLI UTF-8 roundtrip via temp files
    with tempfile.TemporaryDirectory() as td:
        snap_path = Path(td) / "snapshot_vi.json"
        out_path = Path(td) / "doctor_plan.json"
        snap_payload = {
            "canvas": {
                "nodes": [
                    {"id": "exp-0", "type": "export:folder", "title": "Xuất file"},
                    {"id": "img-a", "type": "image", "title": "Chị Hằng HTPM", "metadata": {"status": "success", "exported": True}},
                ]
            },
            "brave_cdp": {
                "tabs": [{"id": "t1", "url": HTPM_PROJECT_URL, "created_via": "createBackgroundPage", "busy": False}]
            },
            "chatgpt": {"project_id": HTPM_PROJECT_ID, "deleteCurrentConversation": True},
            "gemini_web": {"accounts": [{"prefix": f"u/{i}", "exhausted": True} for i in range(10)]},
            "google_flow": {
                "active_session": True,
                "accounts": [{"email": "hangndna@gmail.com", "video_credits": 80, "image_credits": 15, "active": True}],
            },
        }
        snap_path.write_text(json.dumps(snap_payload, ensure_ascii=False), encoding="utf-8")
        rc = main([
            "--snapshot-json", str(snap_path),
            "--max-parallel-tabs", "4",
            "--out-plan-json", str(out_path),
        ])
        written = json.loads(out_path.read_text(encoding="utf-8"))
        checks.append((
            "T18 CLI roundtrip UTF-8 + 0% taskkill/Stop-Process",
            rc == 0
            and written["summary"]["cleanup_nodes_count"] == 1
            and written["summary"]["chatgpt_htpm_compliant"] is True
            and written["safety_policy"]["zero_taskkill"] is True
            and written["safety_policy"]["zero_stop_process"] is True
            and _verify_plan_contains_zero_kill_commands(written)
            and _verify_plan_contains_zero_kill_commands(diagnose_all({}, probe_live=True, http_getter=mock_http_get)),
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
        description="V14 Infinite Canvas × Brave CDP Doctor & Node Janitor (Safe Read-Only Planner)"
    )
    ap.add_argument("--snapshot-json", help="Đường dẫn file JSON snapshot trạng thái Canvas / CDP / Accounts")
    ap.add_argument("--probe-live", action="store_true", help="Đọc HTTP GET (timeout 1.5s) kiểm tra cổng :17371, :9333, :3900")
    ap.add_argument("--max-parallel-tabs", type=int, default=DEFAULT_MAX_PARALLEL_TABS, help="Giới hạn tab song song (mặc định 4, trần 5)")
    ap.add_argument("--out-plan-json", help="Đường dẫn file JSON xuất kế hoạch chẩn đoán & dọn sạch")
    ap.add_argument("--self-test", action="store_true", help="Chạy >= 15 test cases offline tất định")

    args = ap.parse_args(argv)
    if args.self_test:
        return run_self_test()

    if not args.snapshot_json and not args.probe_live:
        ap.error("Cần truyền --snapshot-json và/hoặc --probe-live (hoặc --self-test)")

    try:
        if args.snapshot_json:
            p = Path(args.snapshot_json)
            if not p.is_file():
                raise DoctorInputError(f"Không tìm thấy snapshot JSON: {p}")
            snapshot = json.loads(p.read_text(encoding="utf-8-sig"))
        else:
            snapshot = {}

        plan = diagnose_all(
            snapshot=snapshot,
            max_parallel_tabs=args.max_parallel_tabs,
            probe_live=args.probe_live,
        )
        out_text = json.dumps(plan, ensure_ascii=False, indent=2)
        if args.out_plan_json:
            out_p = Path(args.out_plan_json)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(out_text, encoding="utf-8")
            s = plan["summary"]
            print(
                f"PLAN_WRITTEN {out_p} status={plan['overall_status']} "
                f"cleanup={s['cleanup_nodes_count']} violations={s['total_violations']} "
                f"warnings={s['total_warnings']} missing_services={s['missing_services_count']}"
            )
        else:
            print(out_text)
        return 0
    except (DoctorInputError, OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
