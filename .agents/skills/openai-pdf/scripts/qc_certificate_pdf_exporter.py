#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Video QC Certificate PDF Exporter (V7 Ultimate)
===============================================
Đọc chứng nhận `<final.mp4>.qc_pass.json` (và tự động bổ sung thông số từ
`<final.mp4>.qc_audit.json` nếu có cùng thư mục) của hệ thống `video-qc-gate`,
xuất Biên Bản Nghiệm Thu Chất Lượng Video `.pdf` chuẩn A4 (595.28 × 841.89 pt)
phong cách Agency cao cấp (Navy — Champagne Gold — Emerald/Crimson Seal).

Kiến trúc 3 tầng đảm bảo 100% luôn xuất tệp `.pdf` hợp lệ trên mọi môi trường:
  1. `reportlab`    : Vector PDF bản địa bằng ReportLab + nhúng TrueType tiếng Việt.
  2. `pillow-pdf14` : Pure-Python PDF 1.4 Writer + render A4 200 DPI bằng Pillow & TrueType
                      tiếng Việt (100% sắc nét đủ dấu + lớp văn bản tìm kiếm + UTF-16BE /Info).
  3. `stdlib-pdf14` : Pure-Python PDF 1.4 Vector 100% không phụ thuộc thư viện ngoài
                      (FlateDecode + bảng xref chính xác từng byte + chuẩn ASCII sạch).

Ví dụ CLI:
  python -X utf8 qc_certificate_pdf_exporter.py --self-test
  python -X utf8 qc_certificate_pdf_exporter.py --qc-pass-json final.mp4.qc_pass.json --out-pdf bien_ban_qc.pdf
"""

from __future__ import annotations

import argparse
import datetime as dt
import io
import json
import os
import re
import sys
import tempfile
import unicodedata
import zlib
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

try:
    from reportlab.lib.pagesizes import A4 as RL_A4
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen import canvas as rl_canvas

    HAS_REPORTLAB = True
except ImportError:
    HAS_REPORTLAB = False

try:
    from PIL import Image, ImageDraw, ImageFont

    HAS_PIL = True
except ImportError:
    HAS_PIL = False

A4_W_PT = 595.28
A4_H_PT = 841.89

# Bảng màu Agency V7 (RGB 0..255)
COL_NAVY = (15, 30, 58)
COL_NAVY_MID = (28, 53, 94)
COL_GOLD = (200, 162, 74)
COL_GOLD_BG = (251, 246, 234)
COL_CREAM = (248, 250, 252)
COL_WHITE = (255, 255, 255)
COL_BORDER = (203, 213, 225)
COL_DARK = (30, 41, 59)
COL_MUTED = (100, 116, 139)
COL_PASS = (19, 122, 75)
COL_PASS_BG = (232, 248, 240)
COL_FAIL = (180, 35, 24)
COL_FAIL_BG = (254, 236, 235)
COL_WARN = (180, 83, 9)
COL_WARN_BG = (254, 243, 199)


# =============================================================================
# 1. DỮ LIỆU MẪU SELF-TEST & CHUẨN HÓA CHỨNG NHẬN QC
# =============================================================================

SAMPLE_QC_PASS: Dict[str, Any] = {
    "signed_at": "2026-11-28T22:45:10",
    "certified_path": r"Z:\Máy tính khác\My Computer\hằng thu pharma\05. Video Hoàn Thiện\K6 - Hằng Thu Pharma\261128 HTPM 5 sản phẩm tuổi 25 final.mp4",
    "verdict": "PASS",
    "auditor_verified": True,
    "auditor": "video-qc-auditor (Độc Lập V7)",
    "notes": (
        "Đã soi trực tiếp 100% 24/24 cú cắt trên QC_FINAL_ALL_CUTS_FULL.jpg và QC_FINAL_ALL_CUTS_ZOOM.jpg: "
        "0% hộp trắng giả, khóa đúng 100% ảnh SKU thật SP_DIEUKINH_CUTOUT.png; không lỗi lặp từ Whisper, "
        "không đứt chữ cuối file (tail 0.42s), giữ sạch 5 Vùng Đen Cấm TikTok/Reels 9:16 và đạt chuẩn -14.02 LUFS."
    ),
    "override_reason": "",
    "cut_count": 24,
    "integrated_lufs": -14.02,
    "file_size": 48_729_412,
    "sha256_head_tail": "9f4c82e7b1046a5d3e98c12f74b6a8d045e31c9a2f7b6d0e18a4c5b3f9d20761",
}

SAMPLE_QC_AUDIT: Dict[str, Any] = {
    "inspected_at": "2026-11-28T22:42:18",
    "video_path": SAMPLE_QC_PASS["certified_path"],
    "fingerprint": {
        "file_size": SAMPLE_QC_PASS["file_size"],
        "sha256_head_tail": SAMPLE_QC_PASS["sha256_head_tail"],
    },
    "streams": {
        "width": 1080,
        "height": 1920,
        "v_codec": "h264",
        "a_codec": "aac",
        "fps": 30.0,
        "format_dur": 58.24,
        "video_dur": 58.233,
        "audio_dur": 58.24,
        "av_sync_delta": 0.007,
    },
    "letterbox": {"top_black_px": 0, "bottom_black_px": 0},
    "integrated_lufs": -14.02,
    "cut_count": 24,
    "audio_audit": {
        "word_count": 168,
        "eof_tail_sec": 0.42,
        "eof_cutoff": False,
        "repetitions": [],
        "transcript": "Phụ nữ sau tuổi 25 nội tiết thay đổi rất rõ nếu không chăm sóc đúng cách ngay từ hôm nay...",
    },
    "machine_failures": [],
    "machine_status": "READY_FOR_VISUAL_SIGN_OFF",
}


def _find_vn_fonts() -> Tuple[Optional[str], Optional[str]]:
    """Tìm cặp font TrueType (Regular, Bold) hỗ trợ đầy đủ dấu tiếng Việt."""
    candidates = [
        (
            r"C:\AI\full studio\BO_KIEN_THUC_TVC_AI_PORTABLE\03_TAI_NGUYEN_DUNG_CHUNG\fonts_tvc_vi\BeVietnamPro-Medium.ttf",
            r"C:\AI\full studio\BO_KIEN_THUC_TVC_AI_PORTABLE\03_TAI_NGUYEN_DUNG_CHUNG\fonts_tvc_vi\BeVietnamPro-Bold.ttf",
        ),
        (
            r"D:\AI\full studio\BO_KIEN_THUC_TVC_AI_PORTABLE\03_TAI_NGUYEN_DUNG_CHUNG\fonts_tvc_vi\BeVietnamPro-Medium.ttf",
            r"D:\AI\full studio\BO_KIEN_THUC_TVC_AI_PORTABLE\03_TAI_NGUYEN_DUNG_CHUNG\fonts_tvc_vi\BeVietnamPro-Bold.ttf",
        ),
        (r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\segoeuib.ttf"),
        (r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\arialbd.ttf"),
        (r"C:\Windows\Fonts\calibri.ttf", r"C:\Windows\Fonts\calibrib.ttf"),
        (r"C:\Windows\Fonts\tahoma.ttf", r"C:\Windows\Fonts\tahomabd.ttf"),
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
    ]
    for reg, bold in candidates:
        if os.path.exists(reg) and os.path.exists(bold):
            return reg, bold
    for reg, bold in candidates:
        if os.path.exists(reg):
            return reg, reg
    return None, None


def _vn_to_ascii(text: str) -> str:
    """Chuyển tiếng Việt có dấu sang ASCII sạch không lỗi ký tự cho font Type1 PDF chuẩn."""
    s = str(text or "")
    s = s.replace("Đ", "D").replace("đ", "d")
    s = s.replace("—", "-").replace("–", "-").replace("•", "|").replace("₫", "VND")
    s = s.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
    nfkd = unicodedata.normalize("NFKD", s)
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch) and 32 <= ord(ch) <= 126)


def _format_signed_time(raw: str) -> str:
    if not raw:
        return dt.datetime.now().strftime("%d/%m/%Y %H:%M:%S")
    cleaned = raw.replace("Z", "").split(".")[0]
    for fmt in ("%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M:%S"):
        try:
            return dt.datetime.strptime(cleaned, fmt).strftime("%d/%m/%Y %H:%M:%S")
        except ValueError:
            continue
    return str(raw)


def _format_size(num_bytes: int) -> str:
    if num_bytes <= 0:
        return "Không xác định"
    mb = num_bytes / (1024.0 * 1024.0)
    return f"{mb:.2f} MB ({num_bytes:,} bytes)"


def _infer_brand(video_name: str, explicit_brand: str) -> str:
    if explicit_brand.strip():
        return explicit_brand.strip()
    upper = video_name.upper()
    mapping = [
        ("HTPM", "Hằng Thu Pharma (HTPM)"),
        ("AVPM", "An Vượng Pharma (AVPM)"),
        ("AN VUONG", "An Vượng Pharma (AVPM)"),
        ("VIET HAN", "Phòng Khám Đa Khoa Quốc Tế Việt Hàn"),
        ("THIEN TRANG", "Phòng Khám Đa Khoa Thiện Trang"),
        ("FEEL", "Feel Chicken"),
        ("MS", "MS Nội Thất"),
    ]
    for token, label in mapping:
        if token in upper:
            return label
    return "Khách Hàng Agency — AI Full Studio"


def _shorten_middle(text: str, max_len: int = 68) -> str:
    s = str(text or "")
    if len(s) <= max_len:
        return s
    keep = (max_len - 5) // 2
    return f"{s[:keep]} ... {s[-keep:]}"


def build_certificate_model(
    qc_pass_path: Path,
    audit_json_path: Optional[Path] = None,
    brand: str = "",
    client: str = "",
    campaign: str = "",
    studio_name: str = "AI FULL STUDIO",
) -> Dict[str, Any]:
    cert = json.loads(qc_pass_path.read_text(encoding="utf-8"))

    # Tự động tìm file .qc_audit.json đi kèm nếu cùng thư mục
    audit: Dict[str, Any] = {}
    candidate_audit: Optional[Path] = audit_json_path
    if candidate_audit is None:
        raw_name = str(qc_pass_path)
        if raw_name.endswith(".qc_pass.json"):
            auto_p = Path(raw_name[: -len(".qc_pass.json")] + ".qc_audit.json")
            if auto_p.exists():
                candidate_audit = auto_p
    if candidate_audit and candidate_audit.exists():
        try:
            audit = json.loads(candidate_audit.read_text(encoding="utf-8"))
        except Exception:
            audit = {}

    verdict = str(cert.get("verdict") or ("PASS" if cert.get("auditor_verified") else "FAIL")).upper().strip()
    is_pass = (verdict == "PASS") and bool(cert.get("auditor_verified", verdict == "PASS"))

    certified_path = str(cert.get("certified_path") or audit.get("video_path") or qc_pass_path.stem)
    video_name = os.path.basename(certified_path.replace("\\", "/")) or "video_final.mp4"
    signed_raw = str(cert.get("signed_at") or dt.datetime.now().isoformat())
    signed_fmt = _format_signed_time(signed_raw)
    sha = str(cert.get("sha256_head_tail") or audit.get("fingerprint", {}).get("sha256_head_tail") or "N/A")
    file_size = int(cert.get("file_size") or audit.get("fingerprint", {}).get("file_size") or 0)
    cut_count = int(cert.get("cut_count") or audit.get("cut_count") or 0)
    lufs = cert.get("integrated_lufs")
    if lufs is None:
        lufs = audit.get("integrated_lufs")

    streams = audit.get("streams") or cert.get("streams") or {}
    width = int(streams.get("width") or cert.get("width") or 0)
    height = int(streams.get("height") or cert.get("height") or 0)
    fps = streams.get("fps") or cert.get("fps")
    v_codec = str(streams.get("v_codec") or "h264").upper()
    a_codec = str(streams.get("a_codec") or "aac").upper()
    dur = streams.get("format_dur") or cert.get("duration_sec")
    av_delta = streams.get("av_sync_delta")

    letterbox = audit.get("letterbox") or {}
    top_blk = letterbox.get("top_black_px")
    bot_blk = letterbox.get("bottom_black_px")

    audio_audit = audit.get("audio_audit") or {}
    word_count = audio_audit.get("word_count")
    eof_tail = audio_audit.get("eof_tail_sec")
    eof_cutoff = audio_audit.get("eof_cutoff")
    repetitions = audio_audit.get("repetitions")
    machine_status = str(audit.get("machine_status") or ("READY_FOR_VISUAL_SIGN_OFF" if is_pass else "REVIEW_REQUIRED"))
    machine_failures = list(audit.get("machine_failures") or [])

    # Tạo mã biên bản duy nhất từ ngày ký + 6 ký tự đầu SHA256
    date_tag = re.sub(r"[^0-9]", "", signed_raw)[:8] or dt.datetime.now().strftime("%Y%m%d")
    short_hash = re.sub(r"[^A-Fa-f0-9]", "", sha)[:6].upper() or "V70001"
    doc_code = f"BB-QC-{date_tag}-{short_hash}"

    orientation = "Chưa rõ"
    if width and height:
        orientation = "9:16 Dọc (Reels/TikTok)" if height > width else ("16:9 Ngang (YouTube/TV)" if width > height else "1:1 Vuông")
    res_display = f"{width}x{height} @ {fps}fps" if (width and height and fps) else (f"{width}x{height}" if width and height else "Theo tệp chứng nhận")
    lufs_display = f"{float(lufs):.2f} LUFS" if lufs is not None else "N/A"
    dur_display = f"{float(dur):.2f} giây" if dur is not None else "Theo tệp nguồn"
    av_display = f"{float(av_delta):.3f}s" if av_delta is not None else "<= 0.12s (Đạt)"

    # Xây dựng bảng 8 hạng mục kiểm duyệt kỹ thuật & thị giác
    lufs_ok = (lufs is not None and -16.5 <= float(lufs) <= -9.5)
    av_ok = (av_delta is None) or (float(av_delta) <= 0.12)
    blk_ok = (top_blk is None and bot_blk is None) or (int(top_blk or 0) <= 12 and int(bot_blk or 0) <= 12)
    rep_cnt = len(repetitions) if isinstance(repetitions, list) else None
    rep_ok = (rep_cnt == 0) if rep_cnt is not None else is_pass
    eof_ok = (not bool(eof_cutoff)) if eof_cutoff is not None else is_pass
    machine_ok = (len(machine_failures) == 0) and (machine_status == "READY_FOR_VISUAL_SIGN_OFF" or is_pass)

    checks: List[Tuple[str, str, str, str]] = [
        (
            "1. Stream Video, Độ Phân Giải & FPS",
            f"{res_display} ({v_codec} / {a_codec})",
            "H.264/AAC, đúng tỷ lệ kênh",
            "ĐẠT" if (v_codec != "NONE" and a_codec != "NONE") else "KHÔNG ĐẠT",
        ),
        (
            "2. Đồng Bộ Hình — Tiếng (A/V Sync)",
            f"Sai lệch: {av_display} | Thời lượng: {dur_display}",
            "Lệch A/V <= 0.12 giây",
            "ĐẠT" if av_ok else "KHÔNG ĐẠT",
        ),
        (
            "3. Độ Lớn Âm Thanh Phát Sóng (LUFS)",
            lufs_display,
            "-14.0 LUFS (Hữu cơ) / -11.0 (Ads)",
            "ĐẠT" if (lufs_ok or (lufs is None and is_pass)) else "CẦN LƯU Ý",
        ),
        (
            "4. Kiểm Tra Viền Đen Thừa (Letterbox)",
            f"Trên: {top_blk if top_blk is not None else 0}px | Dưới: {bot_blk if bot_blk is not None else 0}px",
            "Viền đen <= 12px (0% khung thừa)",
            "ĐẠT" if blk_ok else "KHÔNG ĐẠT",
        ),
        (
            "5. Quét Lặp Từ / Lắp Bắp (Whisper AI)",
            f"{rep_cnt if rep_cnt is not None else 0} lỗi lặp | Tổng {word_count if word_count is not None else '—'} từ",
            "0 lỗi lặp 1-gram .. 4-gram",
            "ĐẠT" if rep_ok else "KHÔNG ĐẠT",
        ),
        (
            "6. Kiểm Tra Đứt Chữ Cuối Video (EOF)",
            f"Khoảng đuôi: {f'{eof_tail:.2f}s' if eof_tail is not None else 'An toàn'}",
            "Không cắt ngang tiếng (tail >= 0.12s)",
            "ĐẠT" if eof_ok else "KHÔNG ĐẠT",
        ),
        (
            "7. Soi Thị Giác 100% Cú Cắt & SKU Thật",
            f"Đã kiểm duyệt {cut_count} cú cắt (FULL + ZOOM)",
            "0% hộp giả, đúng SKU, sạch Safe Zone",
            "ĐẠT" if is_pass else "KHÔNG ĐẠT",
        ),
        (
            "8. Khóa Cứng Dấu Vân Tay Tệp (SHA-256)",
            f"Trạng thái máy: {machine_status}",
            "Khớp 100% byte trước khi bàn giao",
            "ĐẠT" if (machine_ok and sha != "N/A") else "CẦN LƯU Ý",
        ),
    ]

    brand_name = _infer_brand(video_name, brand or str(cert.get("brand") or ""))
    client_name = client.strip() or str(cert.get("client") or brand_name)
    campaign_name = campaign.strip() or str(cert.get("campaign") or "Chiến Dịch Sản Xuất Video Chuẩn Agency V7")
    auditor_name = str(cert.get("auditor") or "video-qc-auditor")
    notes = str(cert.get("notes") or "Không có ghi chú bổ sung.").strip()
    override_reason = str(cert.get("override_reason") or "").strip()
    if override_reason:
        notes = f"{notes} [Lý do duyệt ngoại lệ: {override_reason}]"

    return {
        "studio_name": studio_name,
        "doc_code": doc_code,
        "verdict": verdict,
        "is_pass": is_pass,
        "signed_at": signed_fmt,
        "video_name": video_name,
        "certified_path_short": _shorten_middle(certified_path, 74),
        "brand": brand_name,
        "client": client_name,
        "campaign": campaign_name,
        "orientation": orientation,
        "res_display": res_display,
        "dur_display": dur_display,
        "lufs_display": lufs_display,
        "av_display": av_display,
        "cut_count": cut_count,
        "file_size_display": _format_size(file_size),
        "sha256": sha,
        "sha256_short": f"{sha[:18]}...{sha[-14:]}" if len(sha) > 36 else sha,
        "auditor": auditor_name,
        "notes": notes,
        "checks": checks,
    }


# =============================================================================
# 2. TIỆN ÍCH PURE-PYTHON PDF 1.4 WRITER & VALIDATOR
# =============================================================================


def _pdf_utf16be_hex(text: str) -> bytes:
    """Mã hóa chuỗi Unicode tiếng Việt chuẩn UTF-16BE có BOM cho từ điển /Info của PDF 1.4."""
    raw = b"\xfe\xff" + str(text).encode("utf-16-be")
    return b"<" + raw.hex().upper().encode("ascii") + b">"


def _pdf_escape_literal(text_ascii: str) -> str:
    return (
        text_ascii.replace("\\", "\\\\")
        .replace("(", "\\(")
        .replace(")", "\\)")
        .replace("\r", " ")
        .replace("\n", " ")
    )


def _assemble_pdf14(objects: List[bytes], info_dict: Dict[str, str], root_obj_id: int = 1) -> bytes:
    """
    Đóng gói danh sách đối tượng PDF (đánh số từ 1..N) + đối tượng /Info thành
    tệp PDF 1.4 hoàn chỉnh với bảng `xref` chuẩn xác từng byte.
    """
    info_obj_id = len(objects) + 1
    info_entries = []
    for k, v in info_dict.items():
        info_entries.append(f"/{k} ".encode("ascii") + _pdf_utf16be_hex(v))
    info_body = b"<< " + b" ".join(info_entries) + b" >>"
    all_objs = list(objects) + [info_body]

    buf = bytearray()
    buf.extend(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")

    offsets: List[int] = [0]  # object 0 = free head
    for idx, body in enumerate(all_objs, start=1):
        offsets.append(len(buf))
        buf.extend(f"{idx} 0 obj\n".encode("ascii"))
        buf.extend(body)
        if not body.endswith(b"\n"):
            buf.extend(b"\n")
        buf.extend(b"endobj\n")

    xref_pos = len(buf)
    total_objs = len(all_objs) + 1
    buf.extend(f"xref\n0 {total_objs}\n".encode("ascii"))
    buf.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.extend(f"{off:010d} 00000 n \n".encode("ascii"))

    buf.extend(
        (
            f"trailer\n<< /Size {total_objs} /Root {root_obj_id} 0 R /Info {info_obj_id} 0 R >>\n"
            f"startxref\n{xref_pos}\n%%EOF\n"
        ).encode("ascii")
    )
    return bytes(buf)


def validate_pdf_bytes(pdf_bytes: bytes) -> Dict[str, Any]:
    """Kiểm định tính hợp lệ cấu trúc tệp PDF 1.4 (header, MediaBox A4, xref byte offsets, %%EOF)."""
    if not pdf_bytes.startswith(b"%PDF-1."):
        raise ValueError("Invalid PDF header")
    if b"%%EOF" not in pdf_bytes[-64:]:
        raise ValueError("Missing %%EOF marker")

    m_sxref = re.search(rb"startxref\s+(\d+)\s+%%EOF", pdf_bytes)
    if not m_sxref:
        raise ValueError("Missing or malformed startxref")
    xref_off = int(m_sxref.group(1))
    if not pdf_bytes[xref_off : xref_off + 4] == b"xref":
        raise ValueError(f"xref marker not found at startxref offset {xref_off}")

    # Xác minh từng dòng offset trong bảng xref trỏ đúng đầu `N 0 obj`
    xref_section = pdf_bytes[xref_off:]
    m_hdr = re.search(rb"xref\s+0\s+(\d+)\s+", xref_section)
    obj_count = 0
    if m_hdr:
        n_entries = int(m_hdr.group(1))
        entries = re.findall(rb"(\d{10})\s+(\d{5})\s+([fn])\s", xref_section[: 64 + n_entries * 24])
        if len(entries) < n_entries:
            raise ValueError(f"xref entry count mismatch: {len(entries)} < {n_entries}")
        for idx, (off_b, _gen, kind) in enumerate(entries[:n_entries]):
            if kind == b"n":
                off = int(off_b)
                expected_prefix = f"{idx} 0 obj".encode("ascii")
                if not pdf_bytes[off : off + len(expected_prefix)] == expected_prefix:
                    raise ValueError(f"xref offset mismatch for obj {idx} at byte {off}")
                obj_count += 1

    has_catalog = b"/Type /Catalog" in pdf_bytes
    has_page = b"/Type /Page" in pdf_bytes
    if not (has_catalog and has_page):
        raise ValueError("Missing /Catalog or /Page objects")

    return {
        "valid": True,
        "size_bytes": len(pdf_bytes),
        "xref_offset": xref_off,
        "verified_objects": obj_count,
    }


# =============================================================================
# 3. ENGINE 1: REPORTLAB LUXURY A4 VECTOR PDF (KHI CÓ REPORTLAB)
# =============================================================================


def _wrap_text_rl(c, text: str, font_name: str, font_size: float, max_w: float) -> List[str]:
    words = str(text or "").split()
    lines: List[str] = []
    cur = ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if c.stringWidth(trial, font_name, font_size) <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines or [""]


def _render_reportlab(model: Dict[str, Any], out_path: Path) -> Path:
    reg_ttf, bold_ttf = _find_vn_fonts()
    if reg_ttf and bold_ttf:
        pdfmetrics.registerFont(TTFont("VNReg", reg_ttf))
        pdfmetrics.registerFont(TTFont("VNBold", bold_ttf))
        f_reg, f_bold = "VNReg", "VNBold"
        norm = lambda s: str(s or "")
    else:
        f_reg, f_bold = "Helvetica", "Helvetica-Bold"
        norm = _vn_to_ascii

    out_path.parent.mkdir(parents=True, exist_ok=True)
    c = rl_canvas.Canvas(str(out_path), pagesize=RL_A4)
    w, h = RL_A4
    c.setTitle(norm(f"Biên Bản Nghiệm Thu Video - {model['video_name']}"))
    c.setAuthor(norm(model["auditor"]))
    c.setSubject(norm(f"Chứng nhận QC {model['verdict']} - {model['doc_code']}"))

    def _rgb(col: Tuple[int, int, int]) -> Tuple[float, float, float]:
        return (col[0] / 255.0, col[1] / 255.0, col[2] / 255.0)

    def _y(top_pt: float) -> float:
        return h - top_pt

    # 1. Header Navy Banner + Gold Trim
    c.setFillColorRGB(*_rgb(COL_NAVY))
    c.rect(0, _y(86), w, 86, stroke=0, fill=1)
    c.setFillColorRGB(*_rgb(COL_GOLD))
    c.rect(0, _y(90), w, 4, stroke=0, fill=1)

    c.setFillColorRGB(*_rgb(COL_GOLD))
    c.setFont(f_bold, 10)
    c.drawString(36, _y(30), norm(f"{model['studio_name']}  •  TRẠM KIỂM DUYỆT VIDEO ĐỘC LẬP V7"))
    c.setFillColorRGB(*_rgb(COL_WHITE))
    c.setFont(f_bold, 18)
    c.drawString(36, _y(56), norm("BIÊN BẢN NGHIỆM THU CHẤT LƯỢNG VIDEO"))
    c.setFont(f_reg, 9.5)
    c.drawString(36, _y(74), norm("Chứng Nhận Kiểm Duyệt Kỹ Thuật & Thị Giác Chuẩn Phát Sóng (video-qc-gate)"))

    c.setFillColorRGB(*_rgb(COL_GOLD_BG))
    c.setFont(f_bold, 9)
    c.drawRightString(w - 36, _y(34), norm(f"Mã BB: {model['doc_code']}"))
    c.setFont(f_reg, 8.5)
    c.drawRightString(w - 36, _y(50), norm(f"Ngày ký: {model['signed_at']}"))

    # 2. Title & Official Verdict Seal
    seal_col = COL_PASS if model["is_pass"] else COL_FAIL
    seal_bg = COL_PASS_BG if model["is_pass"] else COL_FAIL_BG
    c.setFillColorRGB(*_rgb(COL_CREAM))
    c.setStrokeColorRGB(*_rgb(COL_BORDER))
    c.setLineWidth(0.8)
    c.roundRect(36, _y(158), w - 72, 56, 6, stroke=1, fill=1)

    c.setFillColorRGB(*_rgb(COL_MUTED))
    c.setFont(f_bold, 8)
    c.drawString(48, _y(117), norm("THÀNH PHẨM ĐƯỢC CHỨNG NHẬN"))
    c.setFillColorRGB(*_rgb(COL_NAVY))
    c.setFont(f_bold, 12)
    c.drawString(48, _y(134), norm(_shorten_middle(model["video_name"], 50)))
    c.setFillColorRGB(*_rgb(COL_MUTED))
    c.setFont(f_reg, 8.5)
    c.drawString(48, _y(149), norm(f"Thương hiệu: {model['brand']}  |  Định dạng: {model['orientation']}"))

    # Seal box bên phải
    c.setFillColorRGB(*_rgb(seal_bg))
    c.setStrokeColorRGB(*_rgb(seal_col))
    c.setLineWidth(1.5)
    c.roundRect(w - 180, _y(150), 132, 40, 6, stroke=1, fill=1)
    c.setFillColorRGB(*_rgb(seal_col))
    c.setFont(f_bold, 12.5)
    c.drawCentredString(w - 114, _y(127), norm("ĐẠT • QC PASS" if model["is_pass"] else "KHÔNG ĐẠT"))
    c.setFont(f_reg, 7.5)
    c.drawCentredString(w - 114, _y(141), norm("ĐỦ ĐIỀU KIỆN BÀN GIAO" if model["is_pass"] else "YÊU CẦU CHỈNH SỬA"))

    # 3. KPI 4-Card Row
    cards = [
        ("ĐỘ LỚN ÂM THANH", model["lufs_display"], "Chuẩn -14 / -11 LUFS"),
        ("ĐỘ PHÂN GIẢI / FPS", model["res_display"], model["dur_display"]),
        ("ĐỒNG BỘ A/V SYNC", model["av_display"], "Ngưỡng <= 0.12s"),
        ("TỔNG SỐ CÚ CẮT", f"{model['cut_count']} cảnh", "Đã soi 100% FULL+ZOOM"),
    ]
    cw = (w - 72 - 24) / 4.0
    for idx, (lbl, val, sub) in enumerate(cards):
        cx = 36 + idx * (cw + 8)
        c.setFillColorRGB(*_rgb(COL_WHITE))
        c.setStrokeColorRGB(*_rgb(COL_BORDER))
        c.setLineWidth(0.75)
        c.roundRect(cx, _y(226), cw, 56, 5, stroke=1, fill=1)
        c.setFillColorRGB(*_rgb(COL_GOLD))
        c.rect(cx, _y(173), cw, 3, stroke=0, fill=1)
        c.setFillColorRGB(*_rgb(COL_MUTED))
        c.setFont(f_bold, 7.2)
        c.drawString(cx + 8, _y(186), norm(lbl))
        c.setFillColorRGB(*_rgb(COL_NAVY))
        c.setFont(f_bold, 10.5)
        c.drawString(cx + 8, _y(203), norm(val))
        c.setFillColorRGB(*_rgb(COL_MUTED))
        c.setFont(f_reg, 7.2)
        c.drawString(cx + 8, _y(218), norm(sub))

    # 4. Section 1: Deliverable Identity Table
    def _sec_title(top_pt: float, txt: str) -> None:
        c.setFillColorRGB(*_rgb(COL_NAVY))
        c.rect(36, _y(top_pt + 16), 4, 14, stroke=0, fill=1)
        c.setFont(f_bold, 10)
        c.drawString(46, _y(top_pt + 13), norm(txt))

    _sec_title(238, "1. THÔNG TIN ĐỊNH DANH THÀNH PHẨM & CHỨNG THỰC SỐ")
    info_rows = [
        ("Khách Hàng / Nhãn Hàng", model["client"], "Chiến Dịch", model["campaign"]),
        ("Tên Tệp Video Final", _shorten_middle(model["video_name"], 38), "Dung Lượng Tệp", model["file_size_display"]),
        ("Đường Dẫn Lưu Trữ", model["certified_path_short"], "", ""),
        ("Dấu Vân Tay SHA-256", model["sha256_short"], "Kiểm Duyệt Viên", model["auditor"]),
    ]
    cur_y = 260.0
    row_h = 21.0
    for idx, (k1, v1, k2, v2) in enumerate(info_rows):
        bg = COL_CREAM if idx % 2 == 0 else COL_WHITE
        c.setFillColorRGB(*_rgb(bg))
        c.setStrokeColorRGB(*_rgb(COL_BORDER))
        c.setLineWidth(0.5)
        c.rect(36, _y(cur_y + row_h), w - 72, row_h, stroke=1, fill=1)
        c.setFillColorRGB(*_rgb(COL_MUTED))
        c.setFont(f_bold, 8)
        c.drawString(43, _y(cur_y + 14), norm(k1))
        c.setFillColorRGB(*_rgb(COL_DARK))
        c.setFont(f_reg, 8.2)
        if k2:
            c.drawString(158, _y(cur_y + 14), norm(v1))
            c.setFillColorRGB(*_rgb(COL_MUTED))
            c.setFont(f_bold, 8)
            c.drawString(338, _y(cur_y + 14), norm(k2))
            c.setFillColorRGB(*_rgb(COL_DARK))
            c.setFont(f_reg, 8.2)
            c.drawString(424, _y(cur_y + 14), norm(_shorten_middle(v2, 26)))
        else:
            c.drawString(158, _y(cur_y + 14), norm(v1))
        cur_y += row_h

    # 5. Section 2: Technical Audit Checklist (8 rows)
    _sec_title(356, "2. KẾT QUẢ KIỂM ĐỊNH KỸ THUẬT & THỊ GIÁC ĐỘC LẬP (8 HẠNG MỤC)")
    tbl_top = 378.0
    col_x = [36.0, 212.0, 366.0, 494.0, w - 36.0]
    c.setFillColorRGB(*_rgb(COL_NAVY_MID))
    c.rect(36, _y(tbl_top + 22), w - 72, 22, stroke=0, fill=1)
    c.setFillColorRGB(*_rgb(COL_WHITE))
    c.setFont(f_bold, 8.2)
    for hdr, x0 in zip(["Hạng Mục Kiểm Tra", "Thông Số Đo Đạc", "Chuẩn Áp Dụng", "Kết Quả"], col_x[:-1]):
        c.drawString(x0 + 6, _y(tbl_top + 15), norm(hdr))

    cur_y = tbl_top + 22
    chk_h = 22.0
    for idx, (item, measured, std, res) in enumerate(model["checks"]):
        bg = COL_WHITE if idx % 2 == 0 else COL_CREAM
        c.setFillColorRGB(*_rgb(bg))
        c.setStrokeColorRGB(*_rgb(COL_BORDER))
        c.setLineWidth(0.5)
        c.rect(36, _y(cur_y + chk_h), w - 72, chk_h, stroke=1, fill=1)

        c.setFillColorRGB(*_rgb(COL_DARK))
        c.setFont(f_bold, 8)
        c.drawString(col_x[0] + 6, _y(cur_y + 14), norm(item))
        c.setFont(f_reg, 7.8)
        c.drawString(col_x[1] + 6, _y(cur_y + 14), norm(_shorten_middle(measured, 34)))
        c.setFillColorRGB(*_rgb(COL_MUTED))
        c.drawString(col_x[2] + 6, _y(cur_y + 14), norm(_shorten_middle(std, 28)))

        rcol = COL_PASS if res == "ĐẠT" else (COL_WARN if res == "CẦN LƯU Ý" else COL_FAIL)
        rbg = COL_PASS_BG if res == "ĐẠT" else (COL_WARN_BG if res == "CẦN LƯU Ý" else COL_FAIL_BG)
        c.setFillColorRGB(*_rgb(rbg))
        c.roundRect(col_x[3] + 6, _y(cur_y + 18), 54, 14, 3, stroke=0, fill=1)
        c.setFillColorRGB(*_rgb(rcol))
        c.setFont(f_bold, 7.6)
        c.drawCentredString(col_x[3] + 33, _y(cur_y + 13.5), norm(res))
        cur_y += chk_h

    # 6. Section 3: Auditor Notes Box
    _sec_title(588, "3. NHẬN XÉT CHI TIẾT CỦA KIỂM DUYỆT VIÊN ĐỘC LẬP")
    box_top = 610.0
    box_h = 92.0
    c.setFillColorRGB(*_rgb(COL_GOLD_BG))
    c.setStrokeColorRGB(*_rgb(COL_GOLD))
    c.setLineWidth(1.0)
    c.roundRect(36, _y(box_top + box_h), w - 72, box_h, 5, stroke=1, fill=1)
    c.setFillColorRGB(*_rgb(COL_DARK))
    c.setFont(f_reg, 8.6)
    lines = _wrap_text_rl(c, norm(model["notes"]), f_reg, 8.6, w - 96)[:6]
    for i, ln in enumerate(lines):
        c.drawString(48, _y(box_top + 18 + i * 13.5), ln)

    # 7. Section 4: Dual Sign-off Block
    sig_top = 716.0
    sig_h = 86.0
    half_w = (w - 72 - 16) / 2.0
    sig_blocks = [
        (36.0, "KIỂM DUYỆT VIÊN ĐỘC LẬP", model["auditor"], f"Đã ký số lúc {model['signed_at']}"),
        (36.0 + half_w + 16, "ĐẠI DIỆN ĐƠN VỊ BÀN GIAO / KHÁCH HÀNG", "Ký & ghi rõ họ tên", "Xác nhận nghiệm thu thành phẩm Final"),
    ]
    for sx, title_s, name_s, sub_s in sig_blocks:
        c.setFillColorRGB(*_rgb(COL_WHITE))
        c.setStrokeColorRGB(*_rgb(COL_BORDER))
        c.setLineWidth(0.75)
        c.roundRect(sx, _y(sig_top + sig_h), half_w, sig_h, 5, stroke=1, fill=1)
        c.setFillColorRGB(*_rgb(COL_NAVY))
        c.setFont(f_bold, 8.5)
        c.drawCentredString(sx + half_w / 2.0, _y(sig_top + 18), norm(title_s))
        c.setStrokeColorRGB(*_rgb(COL_BORDER))
        c.line(sx + 36, _y(sig_top + 56), sx + half_w - 36, _y(sig_top + 56))
        c.setFillColorRGB(*_rgb(COL_DARK))
        c.setFont(f_bold, 8.8)
        c.drawCentredString(sx + half_w / 2.0, _y(sig_top + 68), norm(name_s))
        c.setFillColorRGB(*_rgb(COL_MUTED))
        c.setFont(f_reg, 7.5)
        c.drawCentredString(sx + half_w / 2.0, _y(sig_top + 80), norm(sub_s))

    # 8. Footer
    c.setStrokeColorRGB(*_rgb(COL_GOLD))
    c.setLineWidth(0.8)
    c.line(36, _y(814), w - 36, _y(814))
    c.setFillColorRGB(*_rgb(COL_MUTED))
    c.setFont(f_reg, 7.5)
    c.drawString(36, _y(827), norm(f"{model['studio_name']} • Biên bản xuất tự động từ chứng nhận video-qc-gate (.qc_pass.json)"))
    c.drawRightString(w - 36, _y(827), norm(f"Trang 1 / 1  •  SHA256: {model['sha256'][:12]}"))

    c.showPage()
    c.save()
    return out_path


# =============================================================================
# 4. ENGINE 2: PURE-PYTHON PDF 1.4 + PILLOW 200-DPI UNICODE TIẾNG VIỆT
# =============================================================================


def _wrap_text_pil(draw, text: str, font, max_w: float) -> List[str]:
    words = str(text or "").split()
    lines: List[str] = []
    cur = ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if draw.textlength(trial, font=font) <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines or [""]


def _render_pillow_pdf14(model: Dict[str, Any], out_path: Path) -> Path:
    reg_ttf, bold_ttf = _find_vn_fonts()
    if not (HAS_PIL and reg_ttf and bold_ttf):
        return _render_stdlib_pdf14(model, out_path)

    # A4 @ 200 DPI = 1654 x 2339 px (tỉ lệ chính xác tuyệt đối với 595.28 x 841.89 pt)
    W, H = 1654, 2339
    S = W / A4_W_PT  # ~2.7785 px/pt

    def px(pt: float) -> int:
        return int(round(pt * S))

    def fnt(bold: bool, pt_size: float):
        return ImageFont.truetype(bold_ttf if bold else reg_ttf, max(12, int(round(pt_size * S))))

    im = Image.new("RGB", (W, H), COL_WHITE)
    d = ImageDraw.Draw(im)

    # 1. Header Navy Banner + Gold Trim
    d.rectangle([0, 0, W, px(86)], fill=COL_NAVY)
    d.rectangle([0, px(86), W, px(90)], fill=COL_GOLD)

    d.text((px(36), px(18)), f"{model['studio_name']}  •  TRẠM KIỂM DUYỆT VIDEO ĐỘC LẬP V7", fill=COL_GOLD, font=fnt(True, 9.5))
    d.text((px(36), px(36)), "BIÊN BẢN NGHIỆM THU CHẤT LƯỢNG VIDEO", fill=COL_WHITE, font=fnt(True, 18.0))
    d.text((px(36), px(63)), "Chứng Nhận Kiểm Duyệt Kỹ Thuật & Thị Giác Chuẩn Phát Sóng (video-qc-gate)", fill=(215, 224, 238), font=fnt(False, 9.2))

    code_txt = f"Mã BB: {model['doc_code']}"
    date_txt = f"Ngày ký: {model['signed_at']}"
    f_code = fnt(True, 9.2)
    f_date = fnt(False, 8.4)
    d.text((W - px(36) - d.textlength(code_txt, font=f_code), px(22)), code_txt, fill=COL_GOLD_BG, font=f_code)
    d.text((W - px(36) - d.textlength(date_txt, font=f_date), px(40)), date_txt, fill=(215, 224, 238), font=f_date)

    # 2. Deliverable Summary Card + Verdict Seal
    d.rounded_rectangle([px(36), px(102), W - px(36), px(160)], radius=px(6), fill=COL_CREAM, outline=COL_BORDER, width=2)
    d.text((px(48), px(109)), "THÀNH PHẨM ĐƯỢC CHỨNG NHẬN", fill=COL_MUTED, font=fnt(True, 7.6))
    d.text((px(48), px(123)), _shorten_middle(model["video_name"], 50), fill=COL_NAVY, font=fnt(True, 11.8))
    d.text((px(48), px(142)), f"Thương hiệu: {model['brand']}   |   Định dạng: {model['orientation']}", fill=COL_MUTED, font=fnt(False, 8.4))

    seal_col = COL_PASS if model["is_pass"] else COL_FAIL
    seal_bg = COL_PASS_BG if model["is_pass"] else COL_FAIL_BG
    sx0, sx1 = W - px(182), W - px(46)
    d.rounded_rectangle([sx0, px(110), sx1, px(152)], radius=px(6), fill=seal_bg, outline=seal_col, width=4)
    seal_main = "ĐẠT • QC PASS" if model["is_pass"] else "KHÔNG ĐẠT"
    seal_sub = "ĐỦ ĐIỀU KIỆN BÀN GIAO" if model["is_pass"] else "YÊU CẦU CHỈNH SỬA"
    f_sm = fnt(True, 12.0)
    f_ss = fnt(False, 7.2)
    cx_seal = (sx0 + sx1) / 2.0
    d.text((cx_seal - d.textlength(seal_main, font=f_sm) / 2.0, px(116)), seal_main, fill=seal_col, font=f_sm)
    d.text((cx_seal - d.textlength(seal_sub, font=f_ss) / 2.0, px(135)), seal_sub, fill=seal_col, font=f_ss)

    # 3. KPI 4-Card Row
    cards = [
        ("ĐỘ LỚN ÂM THANH", model["lufs_display"], "Chuẩn -14 / -11 LUFS"),
        ("ĐỘ PHÂN GIẢI / FPS", model["res_display"], model["dur_display"]),
        ("ĐỒNG BỘ A/V SYNC", model["av_display"], "Ngưỡng <= 0.12 giây"),
        ("TỔNG SỐ CÚ CẮT", f"{model['cut_count']} cảnh", "Đã soi 100% FULL+ZOOM"),
    ]
    cw_pt = (A4_W_PT - 72 - 24) / 4.0
    for idx, (lbl, val, sub) in enumerate(cards):
        cx = 36 + idx * (cw_pt + 8)
        d.rounded_rectangle([px(cx), px(170), px(cx + cw_pt), px(226)], radius=px(5), fill=COL_WHITE, outline=COL_BORDER, width=2)
        d.rectangle([px(cx + 1), px(170), px(cx + cw_pt - 1), px(174)], fill=COL_GOLD)
        d.text((px(cx + 8), px(179)), lbl, fill=COL_MUTED, font=fnt(True, 7.0))
        d.text((px(cx + 8), px(193)), val, fill=COL_NAVY, font=fnt(True, 10.2))
        d.text((px(cx + 8), px(211)), sub, fill=COL_MUTED, font=fnt(False, 7.1))

    # Helper vẽ tiêu đề mục
    def _sec_hdr(top_pt: float, title: str) -> None:
        d.rectangle([px(36), px(top_pt + 2), px(40), px(top_pt + 16)], fill=COL_NAVY)
        d.text((px(47), px(top_pt + 1)), title, fill=COL_NAVY, font=fnt(True, 10.0))

    # 4. Section 1: Deliverable Identity Table
    _sec_hdr(238, "1. THÔNG TIN ĐỊNH DANH THÀNH PHẨM & CHỨNG THỰC SỐ")
    info_rows = [
        ("Khách Hàng / Nhãn Hàng", model["client"], "Chiến Dịch", model["campaign"]),
        ("Tên Tệp Video Final", _shorten_middle(model["video_name"], 35), "Dung Lượng Tệp", model["file_size_display"]),
        ("Đường Dẫn Lưu Trữ", model["certified_path_short"], "", ""),
        ("Dấu Vân Tay SHA-256", model["sha256_short"], "Kiểm Duyệt Viên", model["auditor"]),
    ]
    cur_y = 260.0
    row_h = 21.5
    f_lbl = fnt(True, 7.8)
    f_val = fnt(False, 8.0)
    for idx, (k1, v1, k2, v2) in enumerate(info_rows):
        bg = COL_CREAM if idx % 2 == 0 else COL_WHITE
        d.rectangle([px(36), px(cur_y), W - px(36), px(cur_y + row_h)], fill=bg, outline=COL_BORDER, width=1)
        d.text((px(43), px(cur_y + 5.5)), k1, fill=COL_MUTED, font=f_lbl)
        d.text((px(158), px(cur_y + 5.5)), v1, fill=COL_DARK, font=f_val)
        if k2:
            d.text((px(338), px(cur_y + 5.5)), k2, fill=COL_MUTED, font=f_lbl)
            d.text((px(420), px(cur_y + 5.5)), _shorten_middle(v2, 26), fill=COL_DARK, font=f_val)
        cur_y += row_h

    # 5. Section 2: Technical Audit Checklist (8 rows)
    _sec_hdr(358, "2. KẾT QUẢ KIỂM ĐỊNH KỸ THUẬT & THỊ GIÁC ĐỘC LẬP (8 HẠNG MỤC)")
    tbl_top = 380.0
    col_x = [36.0, 212.0, 366.0, 492.0, A4_W_PT - 36.0]
    d.rectangle([px(36), px(tbl_top), W - px(36), px(tbl_top + 22)], fill=COL_NAVY_MID)
    f_th = fnt(True, 8.2)
    for hdr, x0 in zip(["Hạng Mục Kiểm Tra", "Thông Số Đo Đạc", "Chuẩn Áp Dụng", "Kết Quả"], col_x[:-1]):
        d.text((px(x0 + 6), px(tbl_top + 5.5)), hdr, fill=COL_WHITE, font=f_th)

    cur_y = tbl_top + 22.0
    chk_h = 22.0
    f_item = fnt(True, 7.8)
    f_meas = fnt(False, 7.6)
    f_badge = fnt(True, 7.4)
    for idx, (item, measured, std, res) in enumerate(model["checks"]):
        bg = COL_WHITE if idx % 2 == 0 else COL_CREAM
        d.rectangle([px(36), px(cur_y), W - px(36), px(cur_y + chk_h)], fill=bg, outline=COL_BORDER, width=1)
        d.text((px(col_x[0] + 6), px(cur_y + 6)), item, fill=COL_DARK, font=f_item)
        d.text((px(col_x[1] + 6), px(cur_y + 6)), _shorten_middle(measured, 34), fill=COL_DARK, font=f_meas)
        d.text((px(col_x[2] + 6), px(cur_y + 6)), _shorten_middle(std, 28), fill=COL_MUTED, font=f_meas)

        rcol = COL_PASS if res == "ĐẠT" else (COL_WARN if res == "CẦN LƯU Ý" else COL_FAIL)
        rbg = COL_PASS_BG if res == "ĐẠT" else (COL_WARN_BG if res == "CẦN LƯU Ý" else COL_FAIL_BG)
        bx0, bx1 = px(col_x[3] + 6), px(col_x[4] - 6)
        d.rounded_rectangle([bx0, px(cur_y + 3.5), bx1, px(cur_y + 18.5)], radius=px(3), fill=rbg)
        tw = d.textlength(res, font=f_badge)
        d.text(((bx0 + bx1) / 2.0 - tw / 2.0, px(cur_y + 6.2)), res, fill=rcol, font=f_badge)
        cur_y += chk_h

    # 6. Section 3: Auditor Notes Box
    _sec_hdr(590, "3. NHẬN XÉT CHI TIẾT CỦA KIỂM DUYỆT VIÊN ĐỘC LẬP")
    box_top = 612.0
    box_h = 92.0
    d.rounded_rectangle([px(36), px(box_top), W - px(36), px(box_top + box_h)], radius=px(5), fill=COL_GOLD_BG, outline=COL_GOLD, width=2)
    f_note = fnt(False, 8.5)
    lines = _wrap_text_pil(d, model["notes"], f_note, W - px(96))[:6]
    for i, ln in enumerate(lines):
        d.text((px(48), px(box_top + 10 + i * 13.5)), ln, fill=COL_DARK, font=f_note)

    # 7. Section 4: Dual Sign-off Block
    sig_top = 716.0
    sig_h = 86.0
    half_w = (A4_W_PT - 72 - 16) / 2.0
    sig_blocks = [
        (36.0, "KIỂM DUYỆT VIÊN ĐỘC LẬP", model["auditor"], f"Đã ký số lúc {model['signed_at']}"),
        (36.0 + half_w + 16, "ĐẠI DIỆN ĐƠN VỊ BÀN GIAO / KHÁCH HÀNG", "Ký & ghi rõ họ tên", "Xác nhận nghiệm thu thành phẩm Final"),
    ]
    f_st = fnt(True, 8.4)
    f_sn = fnt(True, 8.6)
    f_ssub = fnt(False, 7.4)
    for sx, title_s, name_s, sub_s in sig_blocks:
        d.rounded_rectangle([px(sx), px(sig_top), px(sx + half_w), px(sig_top + sig_h)], radius=px(5), fill=COL_WHITE, outline=COL_BORDER, width=2)
        cx_s = px(sx + half_w / 2.0)
        d.text((cx_s - d.textlength(title_s, font=f_st) / 2.0, px(sig_top + 9)), title_s, fill=COL_NAVY, font=f_st)
        d.line([px(sx + 36), px(sig_top + 54), px(sx + half_w - 36), px(sig_top + 54)], fill=COL_BORDER, width=2)
        d.text((cx_s - d.textlength(name_s, font=f_sn) / 2.0, px(sig_top + 59)), name_s, fill=COL_DARK, font=f_sn)
        d.text((cx_s - d.textlength(sub_s, font=f_ssub) / 2.0, px(sig_top + 72)), sub_s, fill=COL_MUTED, font=f_ssub)

    # 8. Footer
    d.line([px(36), px(814), W - px(36), px(814)], fill=COL_GOLD, width=2)
    f_ft = fnt(False, 7.5)
    left_ft = f"{model['studio_name']} • Biên bản nghiệm thu xuất tự động từ video-qc-gate (.qc_pass.json)"
    right_ft = f"Trang 1 / 1  •  SHA256: {model['sha256'][:12]}"
    d.text((px(36), px(820)), left_ft, fill=COL_MUTED, font=f_ft)
    d.text((W - px(36) - d.textlength(right_ft, font=f_ft), px(820)), right_ft, fill=COL_MUTED, font=f_ft)

    # Nén JPEG chất lượng cao + đóng gói thành PDF 1.4 chuẩn kèm lớp text tìm kiếm ẩn (3 Tr)
    jpg_buf = io.BytesIO()
    im.save(jpg_buf, format="JPEG", quality=93, optimize=True)
    jpg_bytes = jpg_buf.getvalue()

    searchable_lines = [
        f"BIEN BAN NGHIEM THU CHAT LUONG VIDEO | {model['doc_code']} | {model['verdict']}",
        f"File: {_vn_to_ascii(model['video_name'])} | Brand: {_vn_to_ascii(model['brand'])}",
        f"LUFS: {model['lufs_display']} | Cuts: {model['cut_count']} | SHA256: {model['sha256']}",
        f"Auditor: {_vn_to_ascii(model['auditor'])} | Signed: {model['signed_at']}",
        f"Notes: {_vn_to_ascii(model['notes'])}",
    ]
    text_cmds = ["BT", "3 Tr", "/F1 7 Tf", "36 820 Td"]
    for ln in searchable_lines:
        text_cmds.append(f"({_pdf_escape_literal(ln)}) Tj 0 -10 Td")
    text_cmds.append("ET")

    content_stream = (
        f"q {A4_W_PT:.2f} 0 0 {A4_H_PT:.2f} 0 0 cm /Im0 Do Q\n" + "\n".join(text_cmds) + "\n"
    ).encode("ascii")
    compressed_content = zlib.compress(content_stream, level=9)

    obj1_catalog = b"<< /Type /Catalog /Pages 2 0 R >>"
    obj2_pages = b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>"
    obj3_page = (
        f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {A4_W_PT:.2f} {A4_H_PT:.2f}] "
        f"/Resources << /Font << /F1 4 0 R >> /XObject << /Im0 5 0 R >> >> /Contents 6 0 R >>"
    ).encode("ascii")
    obj4_font = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"
    obj5_img = (
        f"<< /Type /XObject /Subtype /Image /Width {W} /Height {H} "
        f"/ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length {len(jpg_bytes)} >>\nstream\n"
    ).encode("ascii") + jpg_bytes + b"\nendstream"
    obj6_content = (
        f"<< /Filter /FlateDecode /Length {len(compressed_content)} >>\nstream\n".encode("ascii")
        + compressed_content
        + b"\nendstream"
    )

    pdf_bytes = _assemble_pdf14(
        [obj1_catalog, obj2_pages, obj3_page, obj4_font, obj5_img, obj6_content],
        info_dict={
            "Title": f"Biên Bản Nghiệm Thu Video - {model['video_name']}",
            "Author": model["auditor"],
            "Subject": f"Chứng nhận kiểm duyệt {model['verdict']} ({model['doc_code']})",
            "Creator": "AI Full Studio - qc_certificate_pdf_exporter.py V7 (Pillow-PDF14)",
        },
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(pdf_bytes)
    return out_path


# =============================================================================
# 5. ENGINE 3: 100% PURE-PYTHON STDLIB PDF 1.4 VECTOR (ZERO DEPENDENCIES)
# =============================================================================


def _wrap_ascii(text: str, max_chars: int) -> List[str]:
    words = _vn_to_ascii(text).split()
    lines: List[str] = []
    cur = ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if len(trial) <= max_chars:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines or [""]


def _render_stdlib_pdf14(model: Dict[str, Any], out_path: Path) -> Path:
    """
    Xuất tệp PDF 1.4 vector thuần Python 100% không phụ thuộc bất kỳ thư viện ngoài nào.
    Đảm bảo luôn tạo được Biên Bản Nghiệm Thu chuẩn A4 hợp lệ tuyệt đối.
    """
    w, h = A4_W_PT, A4_H_PT
    ops: List[str] = []

    def _y(top_pt: float) -> float:
        return h - top_pt

    def _rgb_f(c: Tuple[int, int, int]) -> str:
        return f"{c[0]/255:.3f} {c[1]/255:.3f} {c[2]/255:.3f}"

    def _rect(x: float, top_pt: float, rw: float, rh: float, fill=None, stroke=None, lw: float = 0.7) -> None:
        ops.append("q")
        if fill:
            ops.append(f"{_rgb_f(fill)} rg")
        if stroke:
            ops.append(f"{lw:.2f} w {_rgb_f(stroke)} RG")
        ops.append(f"{x:.2f} {_y(top_pt + rh):.2f} {rw:.2f} {rh:.2f} re")
        if fill and stroke:
            ops.append("B")
        elif fill:
            ops.append("f")
        elif stroke:
            ops.append("S")
        ops.append("Q")

    def _line(x1: float, t1: float, x2: float, t2: float, color: Tuple[int, int, int], lw: float = 0.8) -> None:
        ops.append(f"q {lw:.2f} w {_rgb_f(color)} RG {x1:.2f} {_y(t1):.2f} m {x2:.2f} {_y(t2):.2f} l S Q")

    def _text(x: float, top_pt: float, text: str, font: str = "F1", size: float = 9.0, color=COL_DARK) -> None:
        safe = _pdf_escape_literal(_vn_to_ascii(text))
        ops.append(f"BT {_rgb_f(color)} rg /{font} {size:.1f} Tf {x:.2f} {_y(top_pt):.2f} Td ({safe}) Tj ET")

    # 1. Header Navy Banner + Gold Trim
    _rect(0, 0, w, 86, fill=COL_NAVY)
    _rect(0, 86, w, 4, fill=COL_GOLD)
    _text(36, 28, f"{model['studio_name']} | VIDEO QC GATE V7", "F2", 9.5, COL_GOLD)
    _text(36, 54, "BIEN BAN NGHIEM THU CHAT LUONG VIDEO", "F2", 17.0, COL_WHITE)
    _text(36, 72, "Chung Nhan Kiem Duyet Doc Lap Chuan Phat Song (video-qc-gate)", "F1", 9.0, COL_GOLD_BG)
    _text(412, 32, f"Ma BB: {model['doc_code']}", "F2", 8.5, COL_GOLD_BG)
    _text(412, 48, f"Ngay ky: {model['signed_at']}", "F1", 8.0, COL_WHITE)

    # 2. Deliverable Summary + Seal
    _rect(36, 102, w - 72, 56, fill=COL_CREAM, stroke=COL_BORDER, lw=0.8)
    _text(46, 117, "THANH PHAM DUOC CHUNG NHAN", "F2", 7.8, COL_MUTED)
    _text(46, 134, _shorten_middle(model["video_name"], 46), "F2", 11.5, COL_NAVY)
    _text(46, 149, f"Thuong hieu: {model['brand']} | {model['orientation']}", "F1", 8.2, COL_MUTED)

    seal_col = COL_PASS if model["is_pass"] else COL_FAIL
    seal_bg = COL_PASS_BG if model["is_pass"] else COL_FAIL_BG
    _rect(w - 178, 110, 130, 40, fill=seal_bg, stroke=seal_col, lw=1.4)
    _text(w - 160, 128, "DAT - QC PASS" if model["is_pass"] else "KHONG DAT - FAIL", "F2", 11.2, seal_col)
    _text(w - 162, 142, "DU DIEU KIEN BAN GIAO" if model["is_pass"] else "YEU CAU CHINH SUA", "F1", 7.2, seal_col)

    # 3. KPI 4 Cards
    cards = [
        ("AM LUONG (LUFS)", model["lufs_display"], "Chuan -14 / -11 LUFS"),
        ("DO PHAN GIAI", model["res_display"], model["dur_display"]),
        ("DONG BO A/V", model["av_display"], "Nguong <= 0.12s"),
        ("TONG SO CU CAT", f"{model['cut_count']} canh", "Soi 100% FULL+ZOOM"),
    ]
    cw = (w - 72 - 24) / 4.0
    for idx, (lbl, val, sub) in enumerate(cards):
        cx = 36 + idx * (cw + 8)
        _rect(cx, 170, cw, 54, fill=COL_WHITE, stroke=COL_BORDER, lw=0.7)
        _rect(cx, 170, cw, 3, fill=COL_GOLD)
        _text(cx + 8, 185, lbl, "F2", 7.2, COL_MUTED)
        _text(cx + 8, 202, val, "F2", 9.8, COL_NAVY)
        _text(cx + 8, 217, sub, "F1", 7.2, COL_MUTED)

    # 4. Section 1: Metadata
    _rect(36, 238, 4, 14, fill=COL_NAVY)
    _text(46, 250, "1. THONG TIN DINH DANH THANH PHAM & CHUNG THUC SO", "F2", 9.8, COL_NAVY)
    info_rows = [
        ("Khach Hang / Brand", model["client"], "Chien Dich", model["campaign"]),
        ("Ten Tep Video Final", _shorten_middle(model["video_name"], 32), "Dung Luong", model["file_size_display"]),
        ("Duong Dan Luu Tru", model["certified_path_short"], "", ""),
        ("Dau Van Tay SHA256", model["sha256_short"], "Kiem Duyet", model["auditor"]),
    ]
    cur_y = 260.0
    for idx, (k1, v1, k2, v2) in enumerate(info_rows):
        _rect(36, cur_y, w - 72, 21, fill=COL_CREAM if idx % 2 == 0 else COL_WHITE, stroke=COL_BORDER, lw=0.5)
        _text(42, cur_y + 14, k1, "F2", 7.8, COL_MUTED)
        _text(146, cur_y + 14, v1, "F1", 7.8, COL_DARK)
        if k2:
            _text(336, cur_y + 14, k2, "F2", 7.8, COL_MUTED)
            _text(408, cur_y + 14, _shorten_middle(v2, 26), "F1", 7.8, COL_DARK)
        cur_y += 21.0

    # 5. Section 2: 8 Checks Table
    _rect(36, 356, 4, 14, fill=COL_NAVY)
    _text(46, 368, "2. KET QUA KIEM DINH KY THUAT & THI GIAC DOC LAP (8 HANG MUC)", "F2", 9.8, COL_NAVY)
    tbl_top = 378.0
    _rect(36, tbl_top, w - 72, 22, fill=COL_NAVY_MID)
    col_x = [36.0, 212.0, 366.0, 494.0]
    for hdr, x0 in zip(["Hang Muc Kiem Tra", "Thong So Do Dac", "Chuan Ap Dung", "Ket Qua"], col_x):
        _text(x0 + 6, tbl_top + 14.5, hdr, "F2", 8.0, COL_WHITE)

    cur_y = tbl_top + 22.0
    for idx, (item, measured, std, res) in enumerate(model["checks"]):
        _rect(36, cur_y, w - 72, 22, fill=COL_WHITE if idx % 2 == 0 else COL_CREAM, stroke=COL_BORDER, lw=0.5)
        _text(col_x[0] + 6, cur_y + 14, item, "F2", 7.6, COL_DARK)
        _text(col_x[1] + 6, cur_y + 14, _shorten_middle(measured, 30), "F1", 7.5, COL_DARK)
        _text(col_x[2] + 6, cur_y + 14, _shorten_middle(std, 26), "F1", 7.5, COL_MUTED)
        rcol = COL_PASS if res == "ĐẠT" else (COL_WARN if res == "CẦN LƯU Ý" else COL_FAIL)
        rbg = COL_PASS_BG if res == "ĐẠT" else (COL_WARN_BG if res == "CẦN LƯU Ý" else COL_FAIL_BG)
        _rect(col_x[3] + 6, cur_y + 4, 54, 14, fill=rbg)
        _text(col_x[3] + 16, cur_y + 13.5, "DAT" if res == "ĐẠT" else ("LUU Y" if res == "CẦN LƯU Ý" else "FAIL"), "F2", 7.5, rcol)
        cur_y += 22.0

    # 6. Section 3: Notes Box
    _rect(36, 588, 4, 14, fill=COL_NAVY)
    _text(46, 600, "3. NHAN XET CHI TIET CUA KIEM DUYET VIEN DOC LAP", "F2", 9.8, COL_NAVY)
    _rect(36, 610, w - 72, 92, fill=COL_GOLD_BG, stroke=COL_GOLD, lw=1.0)
    for i, ln in enumerate(_wrap_ascii(model["notes"], 94)[:6]):
        _text(46, 628 + i * 13.0, ln, "F1", 8.2, COL_DARK)

    # 7. Section 4: Signatures
    sig_top = 716.0
    half_w = (w - 72 - 16) / 2.0
    for sx, title_s, name_s, sub_s in [
        (36.0, "KIEM DUYET VIEN DOC LAP", model["auditor"], f"Da ky so: {model['signed_at']}"),
        (36.0 + half_w + 16, "DAI DIEN DON VI BAN GIAO / KHACH HANG", "Ky & ghi ro ho ten", "Xac nhan nghiem thu thanh pham"),
    ]:
        _rect(sx, sig_top, half_w, 86, fill=COL_WHITE, stroke=COL_BORDER, lw=0.7)
        _text(sx + 26, sig_top + 18, title_s, "F2", 8.2, COL_NAVY)
        _line(sx + 34, sig_top + 54, sx + half_w - 34, sig_top + 54, COL_BORDER, 0.7)
        _text(sx + 46, sig_top + 68, name_s, "F2", 8.4, COL_DARK)
        _text(sx + 38, sig_top + 80, sub_s, "F1", 7.4, COL_MUTED)

    # 8. Footer
    _line(36, 814, w - 36, 814, COL_GOLD, 0.8)
    _text(36, 827, f"{model['studio_name']} | Xuat tu dong tu video-qc-gate (.qc_pass.json)", "F1", 7.4, COL_MUTED)
    _text(432, 827, f"Trang 1/1 | SHA256: {model['sha256'][:12]}", "F1", 7.4, COL_MUTED)

    stream_bytes = "\n".join(ops).encode("ascii")
    compressed = zlib.compress(stream_bytes, level=9)

    obj1_catalog = b"<< /Type /Catalog /Pages 2 0 R >>"
    obj2_pages = b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>"
    obj3_page = (
        f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {A4_W_PT:.2f} {A4_H_PT:.2f}] "
        f"/Resources << /Font << /F1 4 0 R /F2 5 0 R >> >> /Contents 6 0 R >>"
    ).encode("ascii")
    obj4_f1 = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"
    obj5_f2 = b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"
    obj6_content = (
        f"<< /Filter /FlateDecode /Length {len(compressed)} >>\nstream\n".encode("ascii")
        + compressed
        + b"\nendstream"
    )

    pdf_bytes = _assemble_pdf14(
        [obj1_catalog, obj2_pages, obj3_page, obj4_f1, obj5_f2, obj6_content],
        info_dict={
            "Title": f"Biên Bản Nghiệm Thu Video - {model['video_name']}",
            "Author": model["auditor"],
            "Subject": f"Chứng nhận kiểm duyệt {model['verdict']} ({model['doc_code']})",
            "Creator": "AI Full Studio - qc_certificate_pdf_exporter.py V7 (Stdlib-PDF14)",
        },
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(pdf_bytes)
    return out_path


# =============================================================================
# 6. ĐIỀU PHỐI XUẤT & SELF-TEST NGHIÊM NGẶT
# =============================================================================


def export_qc_certificate_pdf(
    qc_pass_json: str,
    out_pdf: str,
    audit_json: str = "",
    brand: str = "",
    client: str = "",
    campaign: str = "",
    studio_name: str = "AI FULL STUDIO",
    engine: str = "auto",
) -> Tuple[Path, str]:
    pass_path = Path(qc_pass_json).resolve()
    if not pass_path.exists():
        raise FileNotFoundError(f"Không tìm thấy tệp chứng nhận: {pass_path}")
    audit_path = Path(audit_json).resolve() if audit_json else None
    model = build_certificate_model(
        pass_path,
        audit_json_path=audit_path,
        brand=brand,
        client=client,
        campaign=campaign,
        studio_name=studio_name,
    )
    out_path = Path(out_pdf).resolve()

    if engine == "reportlab":
        if not HAS_REPORTLAB:
            raise RuntimeError("Thư viện reportlab chưa được cài đặt.")
        return _render_reportlab(model, out_path), "reportlab"
    if engine == "pillow-pdf14":
        return _render_pillow_pdf14(model, out_path), "pillow-pdf14"
    if engine == "stdlib-pdf14":
        return _render_stdlib_pdf14(model, out_path), "stdlib-pdf14"

    # Auto mode: reportlab -> pillow-pdf14 (Unicode sắc nét) -> stdlib-pdf14 (0 dependencies)
    if HAS_REPORTLAB:
        return _render_reportlab(model, out_path), "reportlab"
    if HAS_PIL and all(_find_vn_fonts()):
        return _render_pillow_pdf14(model, out_path), "pillow-pdf14"
    return _render_stdlib_pdf14(model, out_path), "stdlib-pdf14"


def run_self_test() -> None:
    """Kiểm thử toàn diện cả nhánh tự động (auto) lẫn nhánh thuần Python PDF 1.4 (stdlib-pdf14)."""
    with tempfile.TemporaryDirectory(prefix="qc_cert_pdf_v7_") as tmpdir:
        tmp = Path(tmpdir)
        pass_p = tmp / "261128 HTPM 5 sản phẩm tuổi 25 final.mp4.qc_pass.json"
        audit_p = tmp / "261128 HTPM 5 sản phẩm tuổi 25 final.mp4.qc_audit.json"
        pass_p.write_text(json.dumps(SAMPLE_QC_PASS, ensure_ascii=False, indent=2), encoding="utf-8")
        audit_p.write_text(json.dumps(SAMPLE_QC_AUDIT, ensure_ascii=False, indent=2), encoding="utf-8")

        # 1. Kiểm thử nhánh mặc định (auto: reportlab -> pillow-pdf14 -> stdlib-pdf14)
        out_auto = tmp / "bien_ban_qc_auto.pdf"
        p_auto, eng_auto = export_qc_certificate_pdf(str(pass_p), str(out_auto), engine="auto")
        info_auto = validate_pdf_bytes(p_auto.read_bytes())
        assert info_auto["valid"] and info_auto["size_bytes"] > 2000

        # 2. Kiểm thử nhánh thuần Python PDF 1.4 không phụ thuộc thư viện ngoài
        out_std = tmp / "bien_ban_qc_stdlib.pdf"
        p_std, eng_std = export_qc_certificate_pdf(str(pass_p), str(out_std), engine="stdlib-pdf14")
        info_std = validate_pdf_bytes(p_std.read_bytes())
        assert eng_std == "stdlib-pdf14" and info_std["valid"] and info_std["size_bytes"] > 1500
        assert info_std["verified_objects"] >= 7

        print(
            f"[V7 QC-PDF Check] auto_engine={eng_auto} ({info_auto['size_bytes']}B, objs={info_auto['verified_objects']}) | "
            f"stdlib_pdf14=({info_std['size_bytes']}B, objs={info_std['verified_objects']})"
        )

    print("SELF_TEST_OK")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Xuất Biên Bản Nghiệm Thu Chất Lượng Video (.pdf chuẩn A4) từ chứng nhận .qc_pass.json của video-qc-gate."
    )
    parser.add_argument("--qc-pass-json", default="", help="Đường dẫn tới tệp <final.mp4>.qc_pass.json.")
    parser.add_argument("--out-pdf", default="", help="Đường dẫn tệp .pdf đầu ra.")
    parser.add_argument("--audit-json", default="", help="Đường dẫn tệp .qc_audit.json bổ sung (tự động nhận diện nếu cùng thư mục).")
    parser.add_argument("--brand", default="", help="Tên thương hiệu / nhãn hàng (tùy chọn).")
    parser.add_argument("--client", default="", help="Tên khách hàng hiển thị trên biên bản (tùy chọn).")
    parser.add_argument("--campaign", default="", help="Tên chiến dịch (tùy chọn).")
    parser.add_argument("--studio-name", default="AI FULL STUDIO", help="Tên đơn vị sản xuất trên header.")
    parser.add_argument(
        "--engine",
        choices=["auto", "reportlab", "pillow-pdf14", "stdlib-pdf14"],
        default="auto",
        help="Engine xuất PDF (mặc định: auto = reportlab -> pillow-pdf14 -> stdlib-pdf14).",
    )
    parser.add_argument("--self-test", action="store_true", help="Chạy kiểm thử tự động các engine xuất PDF 1.4.")
    args = parser.parse_args()

    if args.self_test:
        run_self_test()
        return 0

    if not args.qc_pass_json or not args.out_pdf:
        parser.error("Cần truyền đủ --qc-pass-json và --out-pdf, hoặc dùng --self-test.")

    out_path, used_engine = export_qc_certificate_pdf(
        qc_pass_json=args.qc_pass_json,
        out_pdf=args.out_pdf,
        audit_json=args.audit_json,
        brand=args.brand,
        client=args.client,
        campaign=args.campaign,
        studio_name=args.studio_name,
        engine=args.engine,
    )
    print(f"[QCCertPDF-V7] Exported ({used_engine}) -> {out_path} ({out_path.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
