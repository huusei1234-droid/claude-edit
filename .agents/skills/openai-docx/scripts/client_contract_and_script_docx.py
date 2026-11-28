#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
client_contract_and_script_docx.py  —  Studio V7
=================================================
Sinh file Word .docx chuẩn Studio (mở trực tiếp bằng Microsoft Word / Google Docs):
  • Trang bìa thông tin dự án
  • Phần 1: Kịch bản Quay Dựng 3 Cột (Cảnh / Hình ảnh & Góc máy / Lời thoại & Micro-SFX)
  • Phần 2: Đề xuất Báo giá chi tiết (VNĐ, VAT, Ghi chú)
  • Phần 3: Hợp đồng Dịch vụ Sản xuất Video chuẩn tiếng Việt có dấu + Bảng chữ ký

CLI:
    python client_contract_and_script_docx.py --spec-json spec.json --out-docx output.docx
    python client_contract_and_script_docx.py --self-test

Ưu tiên dùng `python-docx` nếu có sẵn; tự động dự phòng sang xuất OOXML `.docx` zip
thuần 100% chuẩn ECMA-376 (không phụ thuộc thư viện ngoài).
"""
from __future__ import annotations

import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import re
import sys
import tempfile
from typing import Any
from xml.etree import ElementTree as ET
import zipfile

for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors=_stream.errors)

# ---------------------------------------------------------------------------
# Detect python-docx availability
# ---------------------------------------------------------------------------
_HAS_PYTHON_DOCX = False
try:
    from docx import Document
    from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement, parse_xml
    from docx.oxml.ns import nsdecls, qn
    from docx.shared import Inches, Pt, RGBColor
    _HAS_PYTHON_DOCX = True
except ImportError:
    pass

# Strip control characters disallowed in XML 1.0
_XML_FORBIDDEN_RE = re.compile(r"[^\t\n\r\x20-\uD7FF\uE000-\uFFFD\U00010000-\U0010FFFF]")
_FONT_FAMILY = "Arial"

# ---------------------------------------------------------------------------
# Default demo spec (used by --self-test and when --spec-json is omitted)
# ---------------------------------------------------------------------------
DEFAULT_SPEC: dict[str, Any] = {
    "project": {
        "title": "Hồ Sơ Sản Xuất TVC An Vượng Pharma Mùa Đông 2026",
        "client": "Công ty TNHH Dược phẩm An Vượng (AVPM)",
        "brand": "An Vượng Pharma",
        "date": datetime.now().strftime("%d/%m/%Y"),
        "director": "Nguyễn Thị Hằng",
        "producer": "Full Studio AI",
        "duration_seconds": 45,
        "aspect_ratio": "9:16",
        "fps": 30,
    },
    "scenes": [
        {
            "scene": "1",
            "time": "00:00 - 00:03",
            "visual": (
                "Cận tay mở hộp sản phẩm An Vượng trên bàn gỗ sáng, ánh sáng ven ấm.\n"
                "Góc máy: Close-up 45°, Micro-Zoom 1.00 -> 1.06."
            ),
            "script": (
                '"Mùa đông này, làn da và sức đề kháng của bạn cần được bảo vệ từ bên trong."\n'
                "Micro-SFX: Airy Whoosh (-110ms) + Pop bọt nhẹ (0ms) khi hiện Hook."
            ),
        },
        {
            "scene": "2",
            "time": "00:03 - 00:15",
            "visual": (
                "Chuyên gia Dược sĩ ngồi bàn tư vấn, khung Circle PiP kết hợp B-Roll thành phần.\n"
                "Góc máy: Medium shot eye-level, giữ nguyên khung hình gốc 100%."
            ),
            "script": (
                '"An Vượng Pharma chiết xuất 100% thảo dược chuẩn hóa, an toàn dùng mỗi ngày."\n'
                "Micro-SFX: Click cơ học nhẹ (0ms) theo từng điểm chạm nhãn thành phần."
            ),
        },
        {
            "scene": "3",
            "time": "00:15 - 00:32",
            "visual": (
                "Split B-Roll 2 lớp: trái dây chuyền GMP quốc tế; phải cận cảnh viên nang thực tế.\n"
                "Góc máy: Slow-Motion 0.7x, Mask chéo 103° mềm viền 0.45."
            ),
            "script": (
                '"Sản xuất trên dây chuyền đạt chuẩn GMP, kiểm định chất lượng nghiêm ngặt từng lô."\n'
                "Micro-SFX: Riser nhẹ build-up + Soft Ping (+1 semitone)."
            ),
        },
        {
            "scene": "4",
            "time": "00:32 - 00:45",
            "visual": (
                "End Card thương hiệu: sản phẩm thật PNG sắc nét, logo An Vượng, hotline và ưu đãi.\n"
                "Góc máy: Static khóa vùng an toàn 9:16, Iris Wipe vào 0.20s."
            ),
            "script": (
                '"An Vượng Pharma — Đồng hành chăm sóc sức khỏe gia đình Việt."\n'
                "Micro-SFX: Chime kết + BGM fade-out 1.5s (-14.0 LUFS)."
            ),
        },
    ],
    "quotation": {
        "currency": "VNĐ",
        "items": [
            {"service": "Nghiên cứu USP & viết kịch bản TVC 45s (kèm 3 Hook)", "unit": "Gói", "qty": 1, "unit_price": 3500000},
            {"service": "Quay phim thực tế tại Studio (1 ngày, 2 máy 4K)", "unit": "Ngày", "qty": 1, "unit_price": 12000000},
            {"service": "Dựng hậu kỳ Motion Graphics + Tách nền + Micro-SFX", "unit": "Gói", "qty": 1, "unit_price": 8000000},
            {"service": "Thu âm Voiceover chuẩn Broadcast (-14.0 LUFS)", "unit": "Bài", "qty": 1, "unit_price": 2000000},
            {"service": "Chỉnh màu 3D LUT + QC Frame & Xuất Master 16:9 / 9:16", "unit": "Gói", "qty": 1, "unit_price": 3000000},
        ],
        "vat_percent": 10,
        "notes": "Báo giá có hiệu lực 15 ngày kể từ ngày phát hành. Thanh toán 50% khi ký hợp đồng, 50% khi nghiệm thu bản Master.",
    },
    "contract": {
        "contract_no": "01/2026/HĐSX-FULLSTUDIO",
        "location": "Hà Nội",
        "party_a": "Công ty TNHH Dược phẩm An Vượng",
        "party_a_address": "Số 12 Phạm Văn Đồng, Cầu Giấy, Hà Nội",
        "party_a_rep": "Ông Trần Văn Minh — Giám đốc",
        "party_b": "Full Studio AI",
        "party_b_address": "36 Phan Chu Trinh, Hoàn Kiếm, Hà Nội",
        "party_b_rep": "Bà Nguyễn Thị Hằng — Giám đốc Sáng tạo",
        "scope": (
            "Sản xuất 01 TVC quảng cáo thời lượng 45 giây (định dạng dọc 9:16 @ 30fps và bản ngang 16:9), "
            "bao gồm: xây dựng kịch bản 3 cột, tổ chức quay phim, dựng hậu kỳ Motion Graphics, "
            "lồng tiếng Voiceover, phối âm Micro-SFX, chỉnh màu và xuất bản Master đạt chuẩn QC."
        ),
        "timeline_days": 14,
        "warranty_days": 30,
    },
}


# ============================================================================
#  SHARED DATA NORMALIZATION & HELPERS
# ============================================================================
def _clean_text(value: Any) -> str:
    """Convert any value to XML-1.0-safe normalized string."""
    if value is None:
        return ""
    text = str(value).replace("\r\n", "\n").replace("\r", "\n")
    return _XML_FORBIDDEN_RE.sub("", text)


def _to_number(value: Any, default: float = 0.0) -> float:
    """Safely parse numeric value from int/float/string."""
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        cleaned = value.strip().replace(".", "").replace(",", "")
        try:
            return float(cleaned)
        except ValueError:
            return default
    return default


def _fmt_money(amount: int | float, currency: str = "VNĐ") -> str:
    """Format number as Vietnamese currency string (e.g., 12.000.000 VNĐ)."""
    formatted = f"{round(amount):,}".replace(",", ".")
    return f"{formatted} {currency}".strip()


def _normalize_spec(raw_spec: dict[str, Any] | None) -> dict[str, Any]:
    """Normalize input JSON spec with safe defaults and precomputed totals."""
    src = raw_spec if isinstance(raw_spec, dict) else DEFAULT_SPEC
    proj_raw = src.get("project") if isinstance(src.get("project"), dict) else {}
    project = {
        "title": _clean_text(proj_raw.get("title") or src.get("title") or DEFAULT_SPEC["project"]["title"]),
        "client": _clean_text(proj_raw.get("client") or src.get("client") or "Khách hàng Studio"),
        "brand": _clean_text(proj_raw.get("brand") or src.get("brand") or proj_raw.get("client") or "Studio Brand"),
        "date": _clean_text(proj_raw.get("date") or datetime.now().strftime("%d/%m/%Y")),
        "director": _clean_text(proj_raw.get("director") or "Đạo diễn Studio"),
        "producer": _clean_text(proj_raw.get("producer") or "Full Studio AI"),
        "duration_seconds": proj_raw.get("duration_seconds", 45),
        "aspect_ratio": _clean_text(proj_raw.get("aspect_ratio") or "9:16"),
        "fps": proj_raw.get("fps", 30),
    }

    scenes_raw = src.get("scenes") if isinstance(src.get("scenes"), list) else []
    scenes: list[dict[str, str]] = []
    for idx, sc in enumerate(scenes_raw, 1):
        if not isinstance(sc, dict):
            continue
        scene_no = _clean_text(sc.get("scene") or sc.get("stt") or sc.get("id") or idx)
        scene_time = _clean_text(sc.get("time") or sc.get("duration") or "")
        scene_label = f"Cảnh {scene_no}" if scene_no.isdigit() else scene_no
        if scene_time:
            scene_label = f"{scene_label}\n({scene_time})"
        visual = _clean_text(sc.get("visual") or sc.get("image_angle") or sc.get("camera") or "")
        script = _clean_text(sc.get("script") or sc.get("audio") or sc.get("dialogue") or "")
        scenes.append({"scene_label": scene_label, "visual": visual, "script": script})

    quot_raw = src.get("quotation") if isinstance(src.get("quotation"), dict) else {}
    currency = _clean_text(quot_raw.get("currency") or "VNĐ")
    items_raw = quot_raw.get("items") if isinstance(quot_raw.get("items"), list) else []
    items: list[dict[str, Any]] = []
    subtotal = 0.0
    for item in items_raw:
        if not isinstance(item, dict):
            continue
        qty = _to_number(item.get("qty", 1), 1.0)
        unit_price = _to_number(item.get("unit_price", 0), 0.0)
        amount = item.get("amount")
        line_total = _to_number(amount, qty * unit_price) if amount is not None else qty * unit_price
        subtotal += line_total
        qty_str = str(int(qty)) if qty == int(qty) else f"{qty:g}"
        items.append({
            "service": _clean_text(item.get("service") or item.get("name") or ""),
            "unit": _clean_text(item.get("unit") or "Gói"),
            "qty": qty_str,
            "unit_price": unit_price,
            "amount": line_total,
        })

    vat_pct = _to_number(quot_raw.get("vat_percent", 10), 10.0)
    vat_pct_str = str(int(vat_pct)) if vat_pct == int(vat_pct) else f"{vat_pct:g}"
    vat_amount = round(subtotal * vat_pct / 100.0)
    total = round(subtotal + vat_amount)
    notes = _clean_text(quot_raw.get("notes") or "")

    ctr_raw = src.get("contract") if isinstance(src.get("contract"), dict) else {}
    contract = {
        "contract_no": _clean_text(ctr_raw.get("contract_no") or "01/2026/HĐSX-STUDIO"),
        "location": _clean_text(ctr_raw.get("location") or "Hà Nội"),
        "party_a": _clean_text(ctr_raw.get("party_a") or project["client"]),
        "party_a_address": _clean_text(ctr_raw.get("party_a_address") or "(Theo thông tin đăng ký doanh nghiệp Bên A)"),
        "party_a_rep": _clean_text(ctr_raw.get("party_a_rep") or "Đại diện Bên A"),
        "party_b": _clean_text(ctr_raw.get("party_b") or project["producer"]),
        "party_b_address": _clean_text(ctr_raw.get("party_b_address") or "36 Phan Chu Trinh, Hoàn Kiếm, Hà Nội"),
        "party_b_rep": _clean_text(ctr_raw.get("party_b_rep") or project["director"]),
        "scope": _clean_text(ctr_raw.get("scope") or f"Sản xuất sản phẩm video cho chiến dịch {project['title']}."),
        "timeline_days": int(_to_number(ctr_raw.get("timeline_days", 14), 14)),
        "warranty_days": int(_to_number(ctr_raw.get("warranty_days", 30), 30)),
    }

    return {
        "project": project,
        "scenes": scenes,
        "quotation": {
            "currency": currency,
            "items": items,
            "subtotal": round(subtotal),
            "vat_pct": vat_pct_str,
            "vat_amount": vat_amount,
            "total": total,
            "notes": notes,
        },
        "contract": contract,
        "has_contract": bool(ctr_raw) or raw_spec is None,
    }


def _contract_clauses(data: dict[str, Any]) -> list[tuple[str, str]]:
    """Build structured contract clauses shared across both DOCX engines."""
    q = data["quotation"]
    c = data["contract"]
    cur = q["currency"]
    return [
        ("Điều 1: Nội dung và phạm vi công việc", c["scope"]),
        (
            "Điều 2: Thời gian thực hiện",
            f"Tổng thời gian thực hiện là {c['timeline_days']} ngày làm việc kể từ ngày hai bên ký hợp đồng "
            "và Bên A bàn giao đầy đủ tư liệu sản phẩm, hình ảnh thương hiệu theo yêu cầu.",
        ),
        (
            "Điều 3: Giá trị hợp đồng và phương thức thanh toán",
            f"Tổng giá trị hợp đồng trọn gói: {_fmt_money(q['total'], cur)} "
            f"(đã bao gồm thuế VAT {q['vat_pct']}%).\n"
            "• Đợt 1: Thanh toán 50% giá trị hợp đồng ngay sau khi ký kết.\n"
            "• Đợt 2: Thanh toán 50% giá trị còn lại ngay khi hai bên ký biên bản nghiệm thu bản Master.",
        ),
        (
            "Điều 4: Bảo hành và hỗ trợ chỉnh sửa",
            f"Bên B hỗ trợ chỉnh sửa hậu kỳ (cắt gọt nhịp, chữ, cân màu nhẹ) trong phạm vi kịch bản đã duyệt "
            f"trong vòng {c['warranty_days']} ngày kể từ ngày nghiệm thu. Các yêu cầu phát sinh quay mới hoặc đổi kịch bản "
            "sẽ được hai bên thống nhất bằng phụ lục riêng.",
        ),
        (
            "Điều 5: Quyền sở hữu trí tuệ và bàn giao",
            "Sau khi hoàn tất nghĩa vụ thanh toán 100%, Bên A được toàn quyền sở hữu, phát hành và khai thác "
            "thương mại đối với video Master trên mọi nền tảng số theo thỏa thuận.",
        ),
        (
            "Điều 6: Điều khoản chung",
            "Hợp đồng có hiệu lực kể từ ngày ký và được lập thành 02 bản có giá trị pháp lý như nhau, mỗi bên giữ 01 bản. "
            "Mọi tranh chấp phát sinh ưu tiên giải quyết bằng thương lượng trên tinh thần hợp tác.",
        ),
    ]


# ============================================================================
#  BUILDER 1 — python-docx
# ============================================================================
def _set_cell_shading(cell: Any, fill_hex: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tc_pr.append(shd)


def _set_cell_margins(cell: Any, top: int = 100, bottom: int = 100, left: int = 130, right: int = 130) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_mar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tc_mar.append(node)
    tc_pr.append(tc_mar)


def _set_table_borders(table: Any, color: str = "D9D9D9", sz: str = "4") -> None:
    tbl_pr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:left w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:right w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:insideH w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:insideV w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        "</w:tblBorders>"
    )
    tbl_pr.append(borders)


def _set_row_flags(row: Any, *, header: bool = False, cant_split: bool = True) -> None:
    tr_pr = row._tr.get_or_add_trPr()
    if header:
        tr_pr.append(OxmlElement("w:tblHeader"))
    if cant_split:
        tr_pr.append(OxmlElement("w:cantSplit"))


def _style_run(run: Any, *, size_pt: float = 10.5, bold: bool = False,
               italic: bool = False, color: tuple[int, int, int] = (0, 0, 0)) -> None:
    run.bold = bold
    run.italic = italic
    run.font.name = _FONT_FAMILY
    run.font.size = Pt(size_pt)
    run.font.color.rgb = RGBColor(*color)
    r_pr = run._element.get_or_add_rPr()
    r_fonts = r_pr.find(qn("w:rFonts"))
    if r_fonts is None:
        r_fonts = OxmlElement("w:rFonts")
        r_pr.insert(0, r_fonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        r_fonts.set(qn(attr), _FONT_FAMILY)


def _fill_cell(cell: Any, text: str, *, width: Any = None, bold: bool = False,
               size_pt: float = 10.0, align: Any = WD_ALIGN_PARAGRAPH.LEFT,
               color: tuple[int, int, int] = (0, 0, 0), fill_hex: str | None = None) -> None:
    cell.text = ""
    cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
    if width is not None:
        cell.width = width
    _set_cell_margins(cell)
    if fill_hex:
        _set_cell_shading(cell, fill_hex)
    p = cell.paragraphs[0]
    p.alignment = align
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.line_spacing = 1.15
    run = p.add_run(text)
    _style_run(run, size_pt=size_pt, bold=bold, color=color)


def _build_with_python_docx(data: dict[str, Any], out_path: str) -> str:
    """Build .docx using python-docx with full table borders, repeating headers & Vietnamese fonts."""
    doc = Document()

    # Standard Letter 8.5 x 11 inches with balanced margins (6.9 in printable width)
    for section in doc.sections:
        section.page_width = Inches(8.5)
        section.page_height = Inches(11.0)
        section.top_margin = Inches(0.8)
        section.bottom_margin = Inches(0.8)
        section.left_margin = Inches(0.8)
        section.right_margin = Inches(0.8)

    normal_style = doc.styles["Normal"]
    normal_style.font.name = _FONT_FAMILY
    normal_style.font.size = Pt(11)
    normal_style.font.color.rgb = RGBColor(0, 0, 0)

    proj = data["project"]
    quot = data["quotation"]
    scenes = data["scenes"]
    contract = data["contract"]
    cur = quot["currency"]

    # ── COVER BLOCK ──────────────────────────────────────────────
    p_kicker = doc.add_paragraph()
    p_kicker.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_kicker.paragraph_format.space_before = Pt(72)
    p_kicker.paragraph_format.space_after = Pt(10)
    _style_run(p_kicker.add_run("HỒ SƠ ĐỀ XUẤT SẢN XUẤT & HỢP ĐỒNG STUDIO V7"),
               size_pt=10.5, bold=True, color=(80, 80, 80))

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_after = Pt(14)
    _style_run(p_title.add_run(proj["title"]), size_pt=20, bold=True, color=(0, 0, 0))

    p_sub = doc.add_paragraph()
    p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_sub.paragraph_format.space_after = Pt(8)
    _style_run(
        p_sub.add_run(f"Khách hàng: {proj['client']}   |   Ngày lập: {proj['date']}"),
        size_pt=11, color=(0, 0, 0),
    )

    p_meta = doc.add_paragraph()
    p_meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_meta.paragraph_format.space_after = Pt(18)
    _style_run(
        p_meta.add_run(
            f"Đạo diễn: {proj['director']}   |   Đơn vị sản xuất: {proj['producer']}\n"
            f"Thông số Master: {proj['duration_seconds']}s  •  Khung hình {proj['aspect_ratio']} @ {proj['fps']}fps"
        ),
        size_pt=10, color=(60, 60, 60),
    )

    doc.add_page_break()

    # ── PHẦN 1: KỊCH BẢN QUAY DỰNG 3 CỘT ─────────────────────────
    p_h1 = doc.add_paragraph()
    p_h1.paragraph_format.space_before = Pt(4)
    p_h1.paragraph_format.space_after = Pt(10)
    p_h1.paragraph_format.keep_with_next = True
    _style_run(p_h1.add_run("PHẦN 1: KỊCH BẢN QUAY DỰNG 3 CỘT"), size_pt=14, bold=True, color=(0, 0, 0))

    if scenes:
        tbl1 = doc.add_table(rows=1, cols=3)
        tbl1.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl1.autofit = False
        _set_table_borders(tbl1)
        col_widths_1 = [Inches(1.1), Inches(2.9), Inches(2.9)]
        headers_1 = ["Cảnh", "Hình ảnh & Góc máy", "Lời thoại & Micro-SFX"]

        _set_row_flags(tbl1.rows[0], header=True, cant_split=True)
        for idx, (cell, hdr) in enumerate(zip(tbl1.rows[0].cells, headers_1)):
            _fill_cell(
                cell, hdr, width=col_widths_1[idx], bold=True, size_pt=10.5,
                align=WD_ALIGN_PARAGRAPH.CENTER, color=(255, 255, 255), fill_hex="1F3864",
            )

        for r_idx, sc in enumerate(scenes):
            row = tbl1.add_row()
            _set_row_flags(row, cant_split=True)
            fill = "F2F6FA" if r_idx % 2 == 0 else "FFFFFF"
            _fill_cell(row.cells[0], sc["scene_label"], width=col_widths_1[0], bold=True,
                       size_pt=10, align=WD_ALIGN_PARAGRAPH.CENTER, fill_hex=fill)
            _fill_cell(row.cells[1], sc["visual"], width=col_widths_1[1], size_pt=10,
                       align=WD_ALIGN_PARAGRAPH.LEFT, fill_hex=fill)
            _fill_cell(row.cells[2], sc["script"], width=col_widths_1[2], size_pt=10,
                       align=WD_ALIGN_PARAGRAPH.LEFT, fill_hex=fill)

    doc.add_page_break()

    # ── PHẦN 2: ĐỀ XUẤT BÁO GIÁ ───────────────────────────────────
    p_h2 = doc.add_paragraph()
    p_h2.paragraph_format.space_before = Pt(4)
    p_h2.paragraph_format.space_after = Pt(10)
    p_h2.paragraph_format.keep_with_next = True
    _style_run(p_h2.add_run("PHẦN 2: ĐỀ XUẤT BÁO GIÁ SẢN XUẤT"), size_pt=14, bold=True, color=(0, 0, 0))

    items = quot["items"]
    if items:
        tbl2 = doc.add_table(rows=1, cols=5)
        tbl2.alignment = WD_TABLE_ALIGNMENT.CENTER
        tbl2.autofit = False
        _set_table_borders(tbl2)
        col_widths_2 = [Inches(0.55), Inches(3.35), Inches(0.75), Inches(0.60), Inches(1.65)]
        headers_2 = ["STT", "Hạng mục dịch vụ", "Đơn vị", "SL", "Thành tiền"]

        _set_row_flags(tbl2.rows[0], header=True, cant_split=True)
        for idx, (cell, hdr) in enumerate(zip(tbl2.rows[0].cells, headers_2)):
            _fill_cell(
                cell, hdr, width=col_widths_2[idx], bold=True, size_pt=10.5,
                align=WD_ALIGN_PARAGRAPH.CENTER, color=(255, 255, 255), fill_hex="2E75B6",
            )

        for r_idx, item in enumerate(items, 1):
            row = tbl2.add_row()
            _set_row_flags(row, cant_split=True)
            fill = "F2F7FB" if r_idx % 2 == 1 else "FFFFFF"
            vals = [str(r_idx), item["service"], item["unit"], item["qty"], _fmt_money(item["amount"], cur)]
            aligns = [
                WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.LEFT,
                WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.RIGHT,
            ]
            for c_idx, (val, aln) in enumerate(zip(vals, aligns)):
                _fill_cell(row.cells[c_idx], val, width=col_widths_2[c_idx],
                           size_pt=10, align=aln, fill_hex=fill)

        for label, val, is_total in [
            ("Tạm tính", _fmt_money(quot["subtotal"], cur), False),
            (f"Thuế VAT ({quot['vat_pct']}%)", _fmt_money(quot["vat_amount"], cur), False),
            ("TỔNG CỘNG THANH TOÁN", _fmt_money(quot["total"], cur), True),
        ]:
            row = tbl2.add_row()
            _set_row_flags(row, cant_split=True)
            fill = "EBF3FA" if is_total else "FFFFFF"
            merged = row.cells[0].merge(row.cells[3])
            _fill_cell(merged, label, width=Inches(5.25), bold=True,
                       size_pt=10.5 if is_total else 10, align=WD_ALIGN_PARAGRAPH.RIGHT, fill_hex=fill)
            _fill_cell(row.cells[4], val, width=col_widths_2[4], bold=is_total,
                       size_pt=11 if is_total else 10, align=WD_ALIGN_PARAGRAPH.RIGHT, fill_hex=fill)

    if quot["notes"]:
        p_note = doc.add_paragraph()
        p_note.paragraph_format.space_before = Pt(10)
        _style_run(p_note.add_run(f"Ghi chú: {quot['notes']}"), size_pt=9.5, italic=True, color=(70, 70, 70))

    # ── PHẦN 3: HỢP ĐỒNG DỊCH VỤ ──────────────────────────────────
    if data["has_contract"]:
        doc.add_page_break()
        p_h3 = doc.add_paragraph()
        p_h3.paragraph_format.space_before = Pt(4)
        p_h3.paragraph_format.space_after = Pt(4)
        _style_run(p_h3.add_run("PHẦN 3: HỢP ĐỒNG DỊCH VỤ SẢN XUẤT VIDEO"), size_pt=14, bold=True, color=(0, 0, 0))

        p_no = doc.add_paragraph()
        p_no.paragraph_format.space_after = Pt(10)
        _style_run(p_no.add_run(f"Số hợp đồng: {contract['contract_no']}"), size_pt=10.5, italic=True, color=(60, 60, 60))

        def _add_p(text: str, *, bold: bool = False, size_pt: float = 10.5, after: float = 4) -> None:
            p = doc.add_paragraph()
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(after)
            p.paragraph_format.line_spacing = 1.2
            _style_run(p.add_run(text), size_pt=size_pt, bold=bold, color=(0, 0, 0))

        _add_p(f"Hôm nay, ngày {proj['date']}, tại {contract['location']}, hai bên thống nhất ký kết hợp đồng gồm:", after=8)
        _add_p("BÊN A (Bên thuê sản xuất):", bold=True, after=2)
        _add_p(f"• Tên đơn vị: {contract['party_a']}", after=2)
        _add_p(f"• Địa chỉ: {contract['party_a_address']}", after=2)
        _add_p(f"• Người đại diện: {contract['party_a_rep']}", after=8)

        _add_p("BÊN B (Đơn vị sản xuất):", bold=True, after=2)
        _add_p(f"• Tên đơn vị: {contract['party_b']}", after=2)
        _add_p(f"• Địa chỉ: {contract['party_b_address']}", after=2)
        _add_p(f"• Người đại diện: {contract['party_b_rep']}", after=10)

        for heading_txt, body_txt in _contract_clauses(data):
            _add_p(heading_txt, bold=True, after=2)
            _add_p(body_txt, after=8)

        sig_tbl = doc.add_table(rows=3, cols=2)
        sig_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
        sig_tbl.autofit = False
        _set_table_borders(sig_tbl, color="D9D9D9", sz="4")
        for row_idx, (left_txt, right_txt, is_b) in enumerate([
            ("ĐẠI DIỆN BÊN A", "ĐẠI DIỆN BÊN B", True),
            ("(Ký, ghi rõ họ tên và đóng dấu)", "(Ký, ghi rõ họ tên và đóng dấu)", False),
            (
                f"\n\n\n{contract['party_a_rep'].split('—')[0].strip()}",
                f"\n\n\n{contract['party_b_rep'].split('—')[0].strip()}",
                True,
            ),
        ]):
            _set_row_flags(sig_tbl.rows[row_idx], cant_split=True)
            _fill_cell(sig_tbl.rows[row_idx].cells[0], left_txt, width=Inches(3.45),
                       bold=is_b, size_pt=10.5, align=WD_ALIGN_PARAGRAPH.CENTER)
            _fill_cell(sig_tbl.rows[row_idx].cells[1], right_txt, width=Inches(3.45),
                       bold=is_b, size_pt=10.5, align=WD_ALIGN_PARAGRAPH.CENTER)

    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    doc.save(out_path)
    return out_path


# ============================================================================
#  BUILDER 2 — Pure OOXML zip fallback (zero external dependencies)
# ============================================================================
_DOCX_CONTENT_TYPES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
  <Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
  <Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>
</Types>"""

_DOCX_ROOT_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>
</Relationships>"""

_DOCX_WORD_RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>"""

_DOCX_STYLES = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
  <w:style w:type="paragraph" w:default="1" w:styleId="Normal">
    <w:name w:val="Normal"/>
    <w:rPr>
      <w:rFonts w:ascii="{_FONT_FAMILY}" w:hAnsi="{_FONT_FAMILY}" w:cs="{_FONT_FAMILY}" w:eastAsia="{_FONT_FAMILY}"/>
      <w:color w:val="000000"/>
      <w:sz w:val="22"/><w:szCs w:val="22"/>
    </w:rPr>
  </w:style>
</w:styles>"""


def _xml_escape(text: str) -> str:
    return (
        _clean_text(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _ooxml_runs(text: str, *, bold: bool = False, italic: bool = False,
                size_half_pt: int = 21, color: str = "000000") -> str:
    rpr_parts = [
        f'<w:rFonts w:ascii="{_FONT_FAMILY}" w:hAnsi="{_FONT_FAMILY}" w:cs="{_FONT_FAMILY}" w:eastAsia="{_FONT_FAMILY}"/>',
        f'<w:color w:val="{color}"/>',
        f'<w:sz w:val="{size_half_pt}"/><w:szCs w:val="{size_half_pt}"/>',
    ]
    if bold:
        rpr_parts.append("<w:b/>")
    if italic:
        rpr_parts.append("<w:i/>")
    rpr = "".join(rpr_parts)
    lines = text.split("\n")
    parts: list[str] = []
    for idx, line in enumerate(lines):
        if idx > 0:
            parts.append("<w:r><w:br/></w:r>")
        parts.append(f'<w:r><w:rPr>{rpr}</w:rPr><w:t xml:space="preserve">{_xml_escape(line)}</w:t></w:r>')
    return "".join(parts)


def _ooxml_para(text: str, *, bold: bool = False, italic: bool = False,
                size_half_pt: int = 21, align: str = "left", color: str = "000000",
                before: int = 40, after: int = 80, keep_next: bool = False) -> str:
    jc = {"left": "left", "center": "center", "right": "right"}.get(align, "left")
    keep_xml = "<w:keepNext/>" if keep_next else ""
    runs = _ooxml_runs(text, bold=bold, italic=italic, size_half_pt=size_half_pt, color=color)
    return (
        f'<w:p><w:pPr>{keep_xml}<w:spacing w:before="{before}" w:after="{after}" w:line="276" w:lineRule="auto"/>'
        f'<w:jc w:val="{jc}"/></w:pPr>{runs}</w:p>'
    )


def _ooxml_cell(text: str, *, width_twips: int, bold: bool = False, size_half_pt: int = 20,
                fill: str | None = None, color: str = "000000", align: str = "left",
                grid_span: int = 1) -> str:
    tc_pr = f'<w:tcPr><w:tcW w:w="{width_twips}" w:type="dxa"/>'
    if grid_span > 1:
        tc_pr += f'<w:gridSpan w:val="{grid_span}"/>'
    if fill:
        tc_pr += f'<w:shd w:val="clear" w:color="auto" w:fill="{fill}"/>'
    tc_pr += (
        '<w:tcMar><w:top w:w="100" w:type="dxa"/><w:left w:w="130" w:type="dxa"/>'
        '<w:bottom w:w="100" w:type="dxa"/><w:right w:w="130" w:type="dxa"/></w:tcMar>'
        '<w:vAlign w:val="center"/></w:tcPr>'
    )
    para = _ooxml_para(text, bold=bold, size_half_pt=size_half_pt, align=align, color=color, before=30, after=30)
    return f"<w:tc>{tc_pr}{para}</w:tc>"


def _ooxml_table(col_widths: list[int], rows_xml: list[str]) -> str:
    total_w = sum(col_widths)
    grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in col_widths)
    tbl_pr = (
        f'<w:tblPr><w:tblW w:w="{total_w}" w:type="dxa"/><w:jc w:val="center"/>'
        '<w:tblBorders>'
        '<w:top w:val="single" w:sz="4" w:space="0" w:color="D9D9D9"/>'
        '<w:left w:val="single" w:sz="4" w:space="0" w:color="D9D9D9"/>'
        '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="D9D9D9"/>'
        '<w:right w:val="single" w:sz="4" w:space="0" w:color="D9D9D9"/>'
        '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="D9D9D9"/>'
        '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="D9D9D9"/>'
        "</w:tblBorders></w:tblPr>"
    )
    return f"<w:tbl>{tbl_pr}<w:tblGrid>{grid}</w:tblGrid>{''.join(rows_xml)}</w:tbl>"


def _build_fallback(data: dict[str, Any], out_path: str) -> str:
    """Build complete .docx as valid ECMA-376 OOXML zip without external dependencies."""
    proj = data["project"]
    quot = data["quotation"]
    scenes = data["scenes"]
    contract = data["contract"]
    cur = quot["currency"]
    page_break = '<w:p><w:r><w:br w:type="page"/></w:r></w:p>'

    body: list[str] = [
        _ooxml_para("HỒ SƠ ĐỀ XUẤT SẢN XUẤT & HỢP ĐỒNG STUDIO V7", bold=True, size_half_pt=21, align="center", color="505050", before=1440, after=200),
        _ooxml_para(proj["title"], bold=True, size_half_pt=40, align="center", color="000000", before=0, after=280),
        _ooxml_para(f"Khách hàng: {proj['client']}   |   Ngày lập: {proj['date']}", size_half_pt=22, align="center", color="000000", after=160),
        _ooxml_para(
            f"Đạo diễn: {proj['director']}   |   Đơn vị sản xuất: {proj['producer']}\n"
            f"Thông số Master: {proj['duration_seconds']}s  •  Khung hình {proj['aspect_ratio']} @ {proj['fps']}fps",
            size_half_pt=20, align="center", color="3C3C3C", after=360,
        ),
        page_break,
        _ooxml_para("PHẦN 1: KỊCH BẢN QUAY DỰNG 3 CỘT", bold=True, size_half_pt=28, color="000000", before=80, after=200, keep_next=True),
    ]

    if scenes:
        widths_1 = [1584, 4176, 4176]  # 9936 twips = 6.9 in
        rows_1 = [
            "<w:tr><w:trPr><w:tblHeader/><w:cantSplit/></w:trPr>"
            + _ooxml_cell("Cảnh", width_twips=widths_1[0], bold=True, size_half_pt=21, fill="1F3864", color="FFFFFF", align="center")
            + _ooxml_cell("Hình ảnh & Góc máy", width_twips=widths_1[1], bold=True, size_half_pt=21, fill="1F3864", color="FFFFFF", align="center")
            + _ooxml_cell("Lời thoại & Micro-SFX", width_twips=widths_1[2], bold=True, size_half_pt=21, fill="1F3864", color="FFFFFF", align="center")
            + "</w:tr>"
        ]
        for idx, sc in enumerate(scenes):
            fill = "F2F6FA" if idx % 2 == 0 else "FFFFFF"
            rows_1.append(
                "<w:tr><w:trPr><w:cantSplit/></w:trPr>"
                + _ooxml_cell(sc["scene_label"], width_twips=widths_1[0], bold=True, size_half_pt=20, fill=fill, align="center")
                + _ooxml_cell(sc["visual"], width_twips=widths_1[1], size_half_pt=20, fill=fill, align="left")
                + _ooxml_cell(sc["script"], width_twips=widths_1[2], size_half_pt=20, fill=fill, align="left")
                + "</w:tr>"
            )
        body.append(_ooxml_table(widths_1, rows_1))

    body.append(page_break)
    body.append(_ooxml_para("PHẦN 2: ĐỀ XUẤT BÁO GIÁ SẢN XUẤT", bold=True, size_half_pt=28, color="000000", before=80, after=200, keep_next=True))

    items = quot["items"]
    if items:
        widths_2 = [792, 4824, 1080, 864, 2376]  # 9936 twips
        rows_2 = [
            "<w:tr><w:trPr><w:tblHeader/><w:cantSplit/></w:trPr>"
            + _ooxml_cell("STT", width_twips=widths_2[0], bold=True, size_half_pt=21, fill="2E75B6", color="FFFFFF", align="center")
            + _ooxml_cell("Hạng mục dịch vụ", width_twips=widths_2[1], bold=True, size_half_pt=21, fill="2E75B6", color="FFFFFF", align="center")
            + _ooxml_cell("Đơn vị", width_twips=widths_2[2], bold=True, size_half_pt=21, fill="2E75B6", color="FFFFFF", align="center")
            + _ooxml_cell("SL", width_twips=widths_2[3], bold=True, size_half_pt=21, fill="2E75B6", color="FFFFFF", align="center")
            + _ooxml_cell("Thành tiền", width_twips=widths_2[4], bold=True, size_half_pt=21, fill="2E75B6", color="FFFFFF", align="center")
            + "</w:tr>"
        ]
        for idx, item in enumerate(items, 1):
            fill = "F2F7FB" if idx % 2 == 1 else "FFFFFF"
            rows_2.append(
                "<w:tr><w:trPr><w:cantSplit/></w:trPr>"
                + _ooxml_cell(str(idx), width_twips=widths_2[0], size_half_pt=20, fill=fill, align="center")
                + _ooxml_cell(item["service"], width_twips=widths_2[1], size_half_pt=20, fill=fill, align="left")
                + _ooxml_cell(item["unit"], width_twips=widths_2[2], size_half_pt=20, fill=fill, align="center")
                + _ooxml_cell(item["qty"], width_twips=widths_2[3], size_half_pt=20, fill=fill, align="center")
                + _ooxml_cell(_fmt_money(item["amount"], cur), width_twips=widths_2[4], size_half_pt=20, fill=fill, align="right")
                + "</w:tr>"
            )
        span_w = sum(widths_2[:4])
        for label, val, is_total in [
            ("Tạm tính", _fmt_money(quot["subtotal"], cur), False),
            (f"Thuế VAT ({quot['vat_pct']}%)", _fmt_money(quot["vat_amount"], cur), False),
            ("TỔNG CỘNG THANH TOÁN", _fmt_money(quot["total"], cur), True),
        ]:
            fill = "EBF3FA" if is_total else "FFFFFF"
            rows_2.append(
                "<w:tr><w:trPr><w:cantSplit/></w:trPr>"
                + _ooxml_cell(label, width_twips=span_w, bold=True, size_half_pt=21 if is_total else 20,
                              fill=fill, align="right", grid_span=4)
                + _ooxml_cell(val, width_twips=widths_2[4], bold=is_total, size_half_pt=22 if is_total else 20,
                              fill=fill, align="right")
                + "</w:tr>"
            )
        body.append(_ooxml_table(widths_2, rows_2))

    if quot["notes"]:
        body.append(_ooxml_para(f"Ghi chú: {quot['notes']}", italic=True, size_half_pt=19, color="464646", before=180, after=120))

    if data["has_contract"]:
        body.append(page_break)
        body.append(_ooxml_para("PHẦN 3: HỢP ĐỒNG DỊCH VỤ SẢN XUẤT VIDEO", bold=True, size_half_pt=28, color="000000", before=80, after=80))
        body.append(_ooxml_para(f"Số hợp đồng: {contract['contract_no']}", italic=True, size_half_pt=21, color="3C3C3C", after=180))
        body.append(_ooxml_para(f"Hôm nay, ngày {proj['date']}, tại {contract['location']}, hai bên thống nhất ký kết hợp đồng gồm:", after=140))
        body.append(_ooxml_para("BÊN A (Bên thuê sản xuất):", bold=True, after=40))
        body.append(_ooxml_para(f"• Tên đơn vị: {contract['party_a']}", after=40))
        body.append(_ooxml_para(f"• Địa chỉ: {contract['party_a_address']}", after=40))
        body.append(_ooxml_para(f"• Người đại diện: {contract['party_a_rep']}", after=140))
        body.append(_ooxml_para("BÊN B (Đơn vị sản xuất):", bold=True, after=40))
        body.append(_ooxml_para(f"• Tên đơn vị: {contract['party_b']}", after=40))
        body.append(_ooxml_para(f"• Địa chỉ: {contract['party_b_address']}", after=40))
        body.append(_ooxml_para(f"• Người đại diện: {contract['party_b_rep']}", after=180))

        for heading_txt, body_txt in _contract_clauses(data):
            body.append(_ooxml_para(heading_txt, bold=True, after=40, keep_next=True))
            body.append(_ooxml_para(body_txt, after=140))

        sig_widths = [4968, 4968]
        sig_rows = [
            "<w:tr><w:trPr><w:cantSplit/></w:trPr>"
            + _ooxml_cell("ĐẠI DIỆN BÊN A", width_twips=sig_widths[0], bold=True, size_half_pt=21, align="center")
            + _ooxml_cell("ĐẠI DIỆN BÊN B", width_twips=sig_widths[1], bold=True, size_half_pt=21, align="center")
            + "</w:tr>",
            "<w:tr><w:trPr><w:cantSplit/></w:trPr>"
            + _ooxml_cell("(Ký, ghi rõ họ tên và đóng dấu)", width_twips=sig_widths[0], size_half_pt=20, align="center")
            + _ooxml_cell("(Ký, ghi rõ họ tên và đóng dấu)", width_twips=sig_widths[1], size_half_pt=20, align="center")
            + "</w:tr>",
            "<w:tr><w:trPr><w:cantSplit/></w:trPr>"
            + _ooxml_cell(f"\n\n\n{contract['party_a_rep'].split('—')[0].strip()}", width_twips=sig_widths[0], bold=True, size_half_pt=21, align="center")
            + _ooxml_cell(f"\n\n\n{contract['party_b_rep'].split('—')[0].strip()}", width_twips=sig_widths[1], bold=True, size_half_pt=21, align="center")
            + "</w:tr>",
        ]
        body.append(_ooxml_table(sig_widths, sig_rows))

    sect_pr = (
        '<w:sectPr>'
        '<w:pgSz w:w="12240" w:h="15840"/>'
        '<w:pgMar w:top="1152" w:right="1152" w:bottom="1152" w:left="1152" w:header="720" w:footer="720" w:gutter="0"/>'
        '</w:sectPr>'
    )
    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f'<w:body>{"".join(body)}{sect_pr}</w:body></w:document>'
    )
    core_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/">'
        f'<dc:title>{_xml_escape(proj["title"])}</dc:title>'
        f'<dc:creator>{_xml_escape(proj["producer"])}</dc:creator>'
        "</cp:coreProperties>"
    )

    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", _DOCX_CONTENT_TYPES)
        zf.writestr("_rels/.rels", _DOCX_ROOT_RELS)
        zf.writestr("docProps/core.xml", core_xml)
        zf.writestr("word/_rels/document.xml.rels", _DOCX_WORD_RELS)
        zf.writestr("word/document.xml", document_xml)
        zf.writestr("word/styles.xml", _DOCX_STYLES)

    return out_path


# ============================================================================
#  PUBLIC API & VERIFICATION
# ============================================================================
def build_docx(spec: dict[str, Any] | None = None, out_path: str | None = None,
               *, force_ooxml: bool = False) -> str:
    """Build the .docx file using python-docx (if available) or pure OOXML fallback."""
    data = _normalize_spec(spec)
    if out_path is None:
        out_path = os.path.join(tempfile.gettempdir(), "studio_v7_script_contract.docx")
    if _HAS_PYTHON_DOCX and not force_ooxml:
        return _build_with_python_docx(data, out_path)
    return _build_fallback(data, out_path)


def _verify_docx_zip(path: str) -> int:
    """Validate zip structure, XML well-formedness, and key Vietnamese content."""
    assert os.path.isfile(path), f"Output file not found: {path}"
    assert zipfile.is_zipfile(path), f"Not a valid ZIP archive: {path}"
    with zipfile.ZipFile(path, "r") as zf:
        names = zf.namelist()
        assert "[Content_Types].xml" in names, "Missing [Content_Types].xml"
        assert "word/document.xml" in names, "Missing word/document.xml"
        for name in names:
            if name.endswith(".xml") or name.endswith(".rels"):
                ET.fromstring(zf.read(name))
        doc_xml = zf.read("word/document.xml").decode("utf-8")
        for expected in ("KỊCH BẢN", "BÁO GIÁ", "HỢP ĐỒNG"):
            assert expected in doc_xml, f"Missing expected Vietnamese section '{expected}' in {path}"
    return os.path.getsize(path)


def _self_test() -> bool:
    """Run self-test validating both active engine and pure-OOXML fallback."""
    with tempfile.TemporaryDirectory(prefix="docx_selftest_") as tmp:
        try:
            primary_out = os.path.join(tmp, "selftest_primary.docx")
            build_docx(spec=None, out_path=primary_out, force_ooxml=False)
            primary_size = _verify_docx_zip(primary_out)

            fallback_out = os.path.join(tmp, "selftest_ooxml_fallback.docx")
            build_docx(spec=None, out_path=fallback_out, force_ooxml=True)
            fallback_size = _verify_docx_zip(fallback_out)

            engine = "python-docx + pure-OOXML" if _HAS_PYTHON_DOCX else "pure-OOXML"
            print(
                f"[DOCX] Engine: {engine} | Primary: {primary_size:,} bytes | "
                f"Fallback OOXML: {fallback_size:,} bytes"
            )
            print("SELF_TEST_OK")
            return True
        except Exception as exc:
            print(f"SELF_TEST_FAIL: {exc}", file=sys.stderr)
            return False


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Studio V7 — Sinh file Word .docx Kịch bản 3 cột + Báo giá + Hợp đồng"
    )
    parser.add_argument("--spec-json", type=str, default=None,
                        help="Đường dẫn file JSON chứa thông số dự án (mặc định: dùng demo spec)")
    parser.add_argument("--out-docx", type=str, default=None,
                        help="Đường dẫn file .docx đầu ra")
    parser.add_argument("--self-test", action="store_true",
                        help="Chạy kiểm thử tự động, in SELF_TEST_OK nếu thành công")
    args = parser.parse_args()

    if args.self_test:
        sys.exit(0 if _self_test() else 1)

    spec = None
    if args.spec_json:
        with open(args.spec_json, "r", encoding="utf-8") as f:
            spec = json.load(f)

    result = build_docx(spec=spec, out_path=args.out_docx)
    print(f"OK — Đã tạo: {result}")


if __name__ == "__main__":
    main()
