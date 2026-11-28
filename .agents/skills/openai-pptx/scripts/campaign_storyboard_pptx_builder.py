#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
campaign_storyboard_pptx_builder.py  —  Studio V7
===================================================
Sinh file PowerPoint .pptx chuẩn Studio (mở trực tiếp bằng PowerPoint / Google Slides):
  • Slide 1: Cover chiến dịch (Tiêu đề, Thương hiệu, Khách hàng, Ngày lập)
  • Slide 2: Mục tiêu & Hook 3 Tầng (Pain / Desire / Contrarian)
  • Slide 3+: Storyboard Phân cảnh TVC/Phim (bảng phân trang tự động tối đa 5 cảnh/slide)
  • Slide 4+: KPI Dự kiến (thẻ KPI tự động phân trang)

CLI:
    python campaign_storyboard_pptx_builder.py --spec-json spec.json --out-pptx output.pptx
    python campaign_storyboard_pptx_builder.py --self-test

Ưu tiên dùng `python-pptx` nếu có sẵn; tự động dự phòng sang xuất OOXML `.pptx` zip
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
# Detect python-pptx availability
# ---------------------------------------------------------------------------
_HAS_PYTHON_PPTX = False
try:
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
    from pptx.util import Inches, Pt
    _HAS_PYTHON_PPTX = True
except ImportError:
    pass

_XML_FORBIDDEN_RE = re.compile(r"[^\t\n\r\x20-\uD7FF\uE000-\uFFFD\U00010000-\U0010FFFF]")
_FONT_FAMILY = "Arial"

# ---------------------------------------------------------------------------
# Default demo spec
# ---------------------------------------------------------------------------
DEFAULT_SPEC: dict[str, Any] = {
    "campaign": {
        "title": "Chiến Dịch TVC Mùa Đông 2026",
        "subtitle": "An Vượng Pharma — Vì Sức Khỏe Gia Đình Việt",
        "client": "An Vượng Pharma (AVPM)",
        "brand": "An Vượng Pharma",
        "date": datetime.now().strftime("%d/%m/%Y"),
        "producer": "Full Studio AI",
        "duration_seconds": 45,
        "aspect_ratio": "9:16",
        "fps": 30,
    },
    "objectives": [
        "Tăng nhận diện thương hiệu An Vượng Pharma trên TikTok & Facebook Reels",
        "Truyền tải USP cốt lõi: 100% thảo dược thiên nhiên, sản xuất chuẩn GMP quốc tế",
        "Thúc đẩy chuyển đổi đơn hàng qua Landing Page & gian hàng chính hãng",
    ],
    "hooks": {
        "pain": {
            "label": "Tầng 1 — Nỗi Đau (Pain Hook)",
            "hook": '"Mùa đông da khô nứt, đề kháng suy giảm — bạn đang chăm sai cách?"',
            "insight": "80% phụ nữ 25-45 gặp tình trạng khô da & mệt mỏi giao mùa.",
        },
        "desire": {
            "label": "Tầng 2 — Khao Khát (Desire Hook)",
            "hook": '"Làn da ẩm mịn, cơ thể nhẹ nhõm suốt mùa đông chỉ với 1 thói quen mỗi ngày."',
            "insight": "Nhu cầu giải pháp chăm sóc tiện lợi tại nhà tăng 340% vào tháng 11.",
        },
        "contrarian": {
            "label": "Tầng 3 — Ngược Đám Đông (Contrarian Hook)",
            "hook": '"Đừng chỉ bôi ngoài da — bí quyết giữ ẩm thực sự bắt đầu từ bên trong."',
            "insight": "Xu hướng dưỡng nhan & tăng đề kháng từ gốc tăng trưởng 25% YoY.",
        },
    },
    "storyboard": [
        {
            "scene": "1",
            "time": "0s - 3s",
            "visual": "Cận tay mở hộp sản phẩm An Vượng trên bàn gỗ sáng.\nClose-up 45°, Micro-Zoom 1.00 -> 1.06.",
            "audio": "Hook text vàng-đen vùng an toàn + SFX: Airy Whoosh (-110ms) & Pop (0ms).",
        },
        {
            "scene": "2",
            "time": "3s - 15s",
            "visual": "Medium shot Chuyên gia Dược sĩ ngồi bàn tư vấn, Circle PiP minh họa.\nKhóa khung hình gốc, nền tách RVM.",
            "audio": 'VO: "An Vượng Pharma chiết xuất 100% thảo dược..."\nSFX: Click nhẹ (0ms) theo thẻ thành phần.',
        },
        {
            "scene": "3",
            "time": "15s - 32s",
            "visual": "Split B-Roll 2 lớp: dây chuyền GMP | cận cảnh viên nang.\nSlow-Mo 0.7x, Mask chéo 103°.",
            "audio": 'VO: "...sản xuất chuẩn GMP quốc tế."\nSFX: Riser metallic + Soft Ping (+1 semitone).',
        },
        {
            "scene": "4",
            "time": "32s - 45s",
            "visual": "End Card sản phẩm PNG thật, logo, hotline & QR ưu đãi.\nIris Wipe in 0.20s, khóa safe-zone 9:16.",
            "audio": 'VO: "An Vượng Pharma — Vì sức khỏe Việt."\nSFX: Chime kết + BGM fade-out (-14.0 LUFS).',
        },
    ],
    "kpi": [
        {"metric": "Lượt xem (Views)", "target": "500.000+", "channel": "TikTok & Reels"},
        {"metric": "Tỷ lệ xem hết (VTR)", "target": "> 45%", "channel": "TikTok Ads"},
        {"metric": "CTR Landing Page", "target": "> 2.5%", "channel": "Facebook Ads"},
        {"metric": "Đơn hàng chuyển đổi", "target": "200+ đơn/tháng", "channel": "Shopee & Web"},
        {"metric": "Chi phí/Đơn (CPA)", "target": "< 85.000 VNĐ", "channel": "Tổng chiến dịch"},
    ],
}

# Color palette (Studio Navy & Gold)
_DARK_BG = "0D1B2A"
_CARD_BG = "1A2940"
_ACCENT_GOLD = "FFD400"
_ACCENT_BLUE = "2E75B6"
_WHITE = "FFFFFF"
_LIGHT_ROW = "F0F4F8"
_TEXT_DARK = "1E293B"
_MUTED_LIGHT = "A8B8CC"
_HOOK_COLORS = ("E74C3C", "27AE60", "8E44AD")


# ============================================================================
#  SHARED NORMALIZATION
# ============================================================================
def _clean_text(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).replace("\r\n", "\n").replace("\r", "\n")
    return _XML_FORBIDDEN_RE.sub("", text)


def _chunked(items: list[Any], size: int) -> list[list[Any]]:
    if not items:
        return [[]]
    return [items[i : i + size] for i in range(0, len(items), size)]


def _normalize_spec(raw_spec: dict[str, Any] | None) -> dict[str, Any]:
    src = raw_spec if isinstance(raw_spec, dict) else DEFAULT_SPEC
    camp_raw = src.get("campaign") if isinstance(src.get("campaign"), dict) else {}
    campaign = {
        "title": _clean_text(camp_raw.get("title") or src.get("title") or DEFAULT_SPEC["campaign"]["title"]),
        "subtitle": _clean_text(camp_raw.get("subtitle") or camp_raw.get("client") or DEFAULT_SPEC["campaign"]["subtitle"]),
        "client": _clean_text(camp_raw.get("client") or src.get("client") or "Khách hàng Studio"),
        "brand": _clean_text(camp_raw.get("brand") or src.get("brand") or "Studio Brand"),
        "date": _clean_text(camp_raw.get("date") or datetime.now().strftime("%d/%m/%Y")),
        "producer": _clean_text(camp_raw.get("producer") or "Full Studio AI"),
        "duration_seconds": camp_raw.get("duration_seconds", 45),
        "aspect_ratio": _clean_text(camp_raw.get("aspect_ratio") or "9:16"),
        "fps": camp_raw.get("fps", 30),
    }

    obj_raw = src.get("objectives") if isinstance(src.get("objectives"), list) else []
    objectives = [_clean_text(o) for o in obj_raw if _clean_text(o)]

    hooks_raw = src.get("hooks")
    hooks: list[dict[str, str]] = []
    if isinstance(hooks_raw, dict):
        for key, fallback_label in (
            ("pain", "Tầng 1 — Nỗi Đau (Pain Hook)"),
            ("desire", "Tầng 2 — Khao Khát (Desire Hook)"),
            ("contrarian", "Tầng 3 — Ngược Đám Đông (Contrarian Hook)"),
        ):
            item = hooks_raw.get(key) if isinstance(hooks_raw.get(key), dict) else {}
            hooks.append({
                "label": _clean_text(item.get("label") or fallback_label),
                "hook": _clean_text(item.get("hook") or item.get("text") or ""),
                "insight": _clean_text(item.get("insight") or item.get("reason") or ""),
            })
    elif isinstance(hooks_raw, list):
        for idx, item in enumerate(hooks_raw[:3], 1):
            if isinstance(item, dict):
                hooks.append({
                    "label": _clean_text(item.get("label") or f"Hook Tầng {idx}"),
                    "hook": _clean_text(item.get("hook") or item.get("text") or ""),
                    "insight": _clean_text(item.get("insight") or ""),
                })
            else:
                hooks.append({"label": f"Hook Tầng {idx}", "hook": _clean_text(item), "insight": ""})

    sb_raw = src.get("storyboard") if isinstance(src.get("storyboard"), list) else []
    storyboard: list[dict[str, str]] = []
    for idx, sc in enumerate(sb_raw, 1):
        if not isinstance(sc, dict):
            continue
        storyboard.append({
            "scene": _clean_text(sc.get("scene") or sc.get("stt") or idx),
            "time": _clean_text(sc.get("time") or sc.get("duration") or ""),
            "visual": _clean_text(sc.get("visual") or sc.get("camera") or ""),
            "audio": _clean_text(sc.get("audio") or sc.get("script") or ""),
        })

    kpi_raw = src.get("kpi") if isinstance(src.get("kpi"), list) else []
    kpis: list[dict[str, str]] = []
    for item in kpi_raw:
        if not isinstance(item, dict):
            continue
        kpis.append({
            "metric": _clean_text(item.get("metric") or item.get("name") or ""),
            "target": _clean_text(item.get("target") or item.get("value") or ""),
            "channel": _clean_text(item.get("channel") or item.get("note") or ""),
        })

    return {
        "campaign": campaign,
        "objectives": objectives,
        "hooks": hooks,
        "storyboard": storyboard,
        "kpi": kpis,
    }


# ============================================================================
#  BUILDER 1 — python-pptx
# ============================================================================
def _build_with_python_pptx(data: dict[str, Any], out_path: str) -> str:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank_layout = prs.slide_layouts[6]
    campaign = data["campaign"]

    def _set_bg(slide: Any, hex_color: str) -> None:
        fill = slide.background.fill
        fill.solid()
        fill.fore_color.rgb = RGBColor.from_string(hex_color)

    def _add_textbox(slide: Any, left: float, top: float, width: float, height: float,
                     text: str, *, font_size: int = 18, bold: bool = False,
                     color: str = _WHITE, align: Any = PP_ALIGN.LEFT) -> None:
        box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
        tf = box.text_frame
        tf.word_wrap = True
        tf.margin_left = Inches(0.05)
        tf.margin_right = Inches(0.05)
        tf.margin_top = Inches(0.03)
        tf.margin_bottom = Inches(0.03)
        lines = text.split("\n")
        for idx, line in enumerate(lines):
            p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
            p.text = line
            p.alignment = align
            p.font.name = _FONT_FAMILY
            p.font.size = Pt(font_size)
            p.font.bold = bold
            p.font.color.rgb = RGBColor.from_string(color)

    # ── SLIDE 1: COVER ────────────────────────────────────────────
    s1 = prs.slides.add_slide(blank_layout)
    _set_bg(s1, _DARK_BG)
    bar = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.6), Inches(3.05), Inches(12.133), Inches(0.06))
    bar.fill.solid()
    bar.fill.fore_color.rgb = RGBColor.from_string(_ACCENT_GOLD)
    bar.line.fill.background()

    _add_textbox(s1, 1.166, 1.35, 11.0, 1.4, campaign["title"],
                 font_size=40, bold=True, color=_ACCENT_GOLD, align=PP_ALIGN.CENTER)
    _add_textbox(s1, 1.166, 3.35, 11.0, 0.9, campaign["subtitle"],
                 font_size=22, color=_WHITE, align=PP_ALIGN.CENTER)
    _add_textbox(
        s1, 1.166, 5.45, 11.0, 0.8,
        f"{campaign['client']}  •  {campaign['date']}  •  {campaign['producer']}\n"
        f"Master: {campaign['duration_seconds']}s  •  {campaign['aspect_ratio']} @ {campaign['fps']}fps",
        font_size=14, color=_MUTED_LIGHT, align=PP_ALIGN.CENTER,
    )

    # ── SLIDE 2: MỤC TIÊU & HOOK 3 TẦNG ──────────────────────────
    s2 = prs.slides.add_slide(blank_layout)
    _set_bg(s2, _DARK_BG)
    _add_textbox(s2, 0.6, 0.35, 12.1, 0.6, "MỤC TIÊU CHIẾN DỊCH",
                 font_size=26, bold=True, color=_ACCENT_GOLD)

    obj_text = "\n".join(f"•  {o}" for o in data["objectives"]) or "•  Triển khai chiến dịch truyền thông đồng bộ"
    _add_textbox(s2, 0.6, 1.05, 12.1, 2.0, obj_text, font_size=16, color=_WHITE)

    _add_textbox(s2, 0.6, 3.25, 12.1, 0.6, "HOOK 3 TẦNG (PAIN / DESIRE / CONTRARIAN)",
                 font_size=22, bold=True, color=_ACCENT_GOLD)

    card_w, gap = 3.81, 0.35
    for idx, hook in enumerate(data["hooks"][:3]):
        x = 0.6 + idx * (card_w + gap)
        y = 3.95
        hc = _HOOK_COLORS[idx % len(_HOOK_COLORS)]
        card = s2.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(card_w), Inches(3.0))
        card.fill.solid()
        card.fill.fore_color.rgb = RGBColor.from_string(_CARD_BG)
        card.line.color.rgb = RGBColor.from_string(hc)
        card.line.width = Pt(2)

        _add_textbox(s2, x + 0.18, y + 0.16, card_w - 0.36, 0.5, hook["label"],
                     font_size=13, bold=True, color=hc)
        _add_textbox(s2, x + 0.18, y + 0.72, card_w - 0.36, 1.15, hook["hook"],
                     font_size=13, color=_WHITE)
        _add_textbox(s2, x + 0.18, y + 2.0, card_w - 0.36, 0.85, hook["insight"],
                     font_size=11, color=_MUTED_LIGHT)

    # ── SLIDE 3+: STORYBOARD PHÂN CẢNH ────────────────────────────
    sb_pages = _chunked(data["storyboard"], 5)
    for page_idx, sb_chunk in enumerate(sb_pages):
        s_sb = prs.slides.add_slide(blank_layout)
        _set_bg(s_sb, _DARK_BG)
        suffix = "" if page_idx == 0 else f" (tiếp {page_idx + 1}/{len(sb_pages)})"
        _add_textbox(s_sb, 0.6, 0.3, 12.1, 0.6, f"STORYBOARD PHÂN CẢNH TVC / PHIM{suffix}",
                     font_size=26, bold=True, color=_ACCENT_GOLD)

        rows_n = len(sb_chunk) + 1
        tbl_shape = s_sb.shapes.add_table(rows_n, 4, Inches(0.6), Inches(1.05), Inches(12.133), Inches(5.9))
        tbl = tbl_shape.table
        for ci, w in enumerate((0.9, 1.5, 4.9, 4.833)):
            tbl.columns[ci].width = Inches(w)

        headers = ("Cảnh", "Thời gian", "Hình ảnh & Góc máy", "Lời thoại & Micro-SFX")
        for ci, htxt in enumerate(headers):
            cell = tbl.cell(0, ci)
            cell.text = htxt
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            cell.fill.fore_color.rgb = RGBColor.from_string(_ACCENT_BLUE)
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER
            p.font.name = _FONT_FAMILY
            p.font.size = Pt(12)
            p.font.bold = True
            p.font.color.rgb = RGBColor.from_string(_WHITE)

        for ri, sc in enumerate(sb_chunk, 1):
            row_fill = _LIGHT_ROW if ri % 2 == 1 else _WHITE
            vals = (sc["scene"], sc["time"], sc["visual"], sc["audio"])
            aligns = (PP_ALIGN.CENTER, PP_ALIGN.CENTER, PP_ALIGN.LEFT, PP_ALIGN.LEFT)
            for ci, (val, aln) in enumerate(zip(vals, aligns)):
                cell = tbl.cell(ri, ci)
                cell.text = val
                cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                cell.fill.solid()
                cell.fill.fore_color.rgb = RGBColor.from_string(row_fill)
                for p in cell.text_frame.paragraphs:
                    p.alignment = aln
                    p.font.name = _FONT_FAMILY
                    p.font.size = Pt(11)
                    p.font.color.rgb = RGBColor.from_string(_TEXT_DARK)

    # ── SLIDE 4+: KPI DỰ KIẾN ─────────────────────────────────────
    kpi_pages = _chunked(data["kpi"], 6)
    for page_idx, kpi_chunk in enumerate(kpi_pages):
        s_kpi = prs.slides.add_slide(blank_layout)
        _set_bg(s_kpi, _DARK_BG)
        suffix = "" if page_idx == 0 else f" (tiếp {page_idx + 1}/{len(kpi_pages)})"
        _add_textbox(s_kpi, 0.6, 0.3, 12.1, 0.6, f"KPI DỰ KIẾN CHIẾN DỊCH{suffix}",
                     font_size=26, bold=True, color=_ACCENT_GOLD)

        k_w, k_gap = 3.81, 0.35
        for idx, kpi in enumerate(kpi_chunk):
            col = idx % 3
            row = idx // 3
            x = 0.6 + col * (k_w + k_gap)
            y = 1.25 + row * 2.85
            card = s_kpi.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(k_w), Inches(2.45))
            card.fill.solid()
            card.fill.fore_color.rgb = RGBColor.from_string(_CARD_BG)
            card.line.color.rgb = RGBColor.from_string(_ACCENT_BLUE)
            card.line.width = Pt(1.5)

            _add_textbox(s_kpi, x + 0.2, y + 0.2, k_w - 0.4, 0.5, kpi["metric"],
                         font_size=14, bold=True, color=_ACCENT_GOLD, align=PP_ALIGN.CENTER)
            _add_textbox(s_kpi, x + 0.2, y + 0.8, k_w - 0.4, 0.85, kpi["target"],
                         font_size=26, bold=True, color=_WHITE, align=PP_ALIGN.CENTER)
            _add_textbox(s_kpi, x + 0.2, y + 1.75, k_w - 0.4, 0.45, kpi["channel"],
                         font_size=12, color=_MUTED_LIGHT, align=PP_ALIGN.CENTER)

    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    prs.save(out_path)
    return out_path


# ============================================================================
#  BUILDER 2 — Pure OOXML zip fallback (zero external dependencies)
# ============================================================================
def _in(inches: float) -> int:
    return int(round(inches * 914400))


_SLIDE_W = _in(13.333)
_SLIDE_H = _in(7.5)


def _xml_escape(text: str) -> str:
    return (
        _clean_text(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _ooxml_rect(sp_id: int, name: str, x: int, y: int, cx: int, cy: int,
                *, fill_hex: str, border_hex: str | None = None,
                border_emu: int = 19050, rounded: bool = False) -> str:
    geom = "roundRect" if rounded else "rect"
    ln_xml = (
        f'<a:ln w="{border_emu}"><a:solidFill><a:srgbClr val="{border_hex}"/></a:solidFill></a:ln>'
        if border_hex
        else "<a:ln><a:noFill/></a:ln>"
    )
    return (
        f'<p:sp><p:nvSpPr><p:cNvPr id="{sp_id}" name="{_xml_escape(name)}"/>'
        f'<p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
        f'<p:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
        f'<a:prstGeom prst="{geom}"><a:avLst/></a:prstGeom>'
        f'<a:solidFill><a:srgbClr val="{fill_hex}"/></a:solidFill>{ln_xml}</p:spPr>'
        '<p:txBody><a:bodyPr/><a:lstStyle/><a:p/></p:txBody></p:sp>'
    )


def _ooxml_textbox(sp_id: int, name: str, x: int, y: int, cx: int, cy: int,
                   text: str, *, font_pt: int = 18, bold: bool = False,
                   color: str = _WHITE, align: str = "l") -> str:
    sz = font_pt * 100
    b_attr = ' b="1"' if bold else ""
    paras = ""
    for line in text.split("\n"):
        paras += (
            f'<a:p><a:pPr algn="{align}"/>'
            f'<a:r><a:rPr lang="vi-VN" sz="{sz}"{b_attr} dirty="0">'
            f'<a:solidFill><a:srgbClr val="{color}"/></a:solidFill>'
            f'<a:latin typeface="{_FONT_FAMILY}"/><a:cs typeface="{_FONT_FAMILY}"/></a:rPr>'
            f'<a:t>{_xml_escape(line)}</a:t></a:r></a:p>'
        )
    return (
        f'<p:sp><p:nvSpPr><p:cNvPr id="{sp_id}" name="{_xml_escape(name)}"/>'
        f'<p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
        f'<p:spPr><a:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
        '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/><a:ln><a:noFill/></a:ln></p:spPr>'
        f'<p:txBody><a:bodyPr wrap="square" rtlCol="0"/><a:lstStyle/>{paras}</p:txBody></p:sp>'
    )


def _ooxml_ppt_table(sp_id: int, name: str, x: int, y: int, cx: int, cy: int,
                     col_widths_emu: list[int], rows: list[dict[str, Any]]) -> str:
    grid = "".join(f'<a:gridCol w="{w}"/>' for w in col_widths_emu)
    tr_xml: list[str] = []
    row_h = max(_in(0.45), cy // max(1, len(rows)))
    for row in rows:
        tcs: list[str] = []
        fill_hex = row["fill"]
        txt_hex = row["color"]
        bold = row["bold"]
        sz = row["font_pt"] * 100
        b_attr = ' b="1"' if bold else ""
        for val, align in zip(row["cells"], row["aligns"]):
            paras = ""
            for line in str(val).split("\n"):
                paras += (
                    f'<a:p><a:pPr algn="{align}"/>'
                    f'<a:r><a:rPr lang="vi-VN" sz="{sz}"{b_attr} dirty="0">'
                    f'<a:solidFill><a:srgbClr val="{txt_hex}"/></a:solidFill>'
                    f'<a:latin typeface="{_FONT_FAMILY}"/><a:cs typeface="{_FONT_FAMILY}"/></a:rPr>'
                    f'<a:t>{_xml_escape(line)}</a:t></a:r></a:p>'
                )
            tcs.append(
                f'<a:tc><a:txBody><a:bodyPr/><a:lstStyle/>{paras}</a:txBody>'
                f'<a:tcPr anchor="ctr" marL="91440" marR="91440" marT="45720" marB="45720">'
                f'<a:lnL w="12700"><a:solidFill><a:srgbClr val="CBD5E1"/></a:solidFill></a:lnL>'
                f'<a:lnR w="12700"><a:solidFill><a:srgbClr val="CBD5E1"/></a:solidFill></a:lnR>'
                f'<a:lnT w="12700"><a:solidFill><a:srgbClr val="CBD5E1"/></a:solidFill></a:lnT>'
                f'<a:lnB w="12700"><a:solidFill><a:srgbClr val="CBD5E1"/></a:solidFill></a:lnB>'
                f'<a:solidFill><a:srgbClr val="{fill_hex}"/></a:solidFill></a:tcPr></a:tc>'
            )
        tr_xml.append(f'<a:tr h="{row_h}">{"".join(tcs)}</a:tr>')

    return (
        f'<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="{sp_id}" name="{_xml_escape(name)}"/>'
        '<p:cNvGraphicFramePr><a:graphicFrameLocks noGrp="1"/></p:cNvGraphicFramePr><p:nvPr/></p:nvGraphicFramePr>'
        f'<p:xfrm><a:off x="{x}" y="{y}"/><a:ext cx="{cx}" cy="{cy}"/></p:xfrm>'
        '<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/table">'
        f'<a:tbl><a:tblPr firstRow="1" bandRow="1"/><a:tblGrid>{grid}</a:tblGrid>{"".join(tr_xml)}</a:tbl>'
        '</a:graphicData></a:graphic></p:graphicFrame>'
    )


def _wrap_slide(shapes_xml: str, bg_color: str = _DARK_BG) -> str:
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        f'<p:cSld><p:bg><p:bgPr><a:solidFill><a:srgbClr val="{bg_color}"/></a:solidFill><a:effectLst/></p:bgPr></p:bg>'
        '<p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
        f'<p:grpSpPr/>{shapes_xml}</p:spTree></p:cSld>'
        '<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>'
    )


def _build_fallback(data: dict[str, Any], out_path: str) -> str:
    """Build complete .pptx as valid ECMA-376 OOXML zip without external dependencies."""
    campaign = data["campaign"]
    slides_xml: list[str] = []

    # ── Slide 1: Cover
    sp = 2
    s1_shapes = [
        _ooxml_rect(sp, "GoldBar", _in(0.6), _in(3.05), _in(12.133), _in(0.06), fill_hex=_ACCENT_GOLD),
        _ooxml_textbox(sp + 1, "Title", _in(1.166), _in(1.35), _in(11.0), _in(1.4),
                       campaign["title"], font_pt=40, bold=True, color=_ACCENT_GOLD, align="ctr"),
        _ooxml_textbox(sp + 2, "Subtitle", _in(1.166), _in(3.35), _in(11.0), _in(0.9),
                       campaign["subtitle"], font_pt=22, color=_WHITE, align="ctr"),
        _ooxml_textbox(
            sp + 3, "Meta", _in(1.166), _in(5.45), _in(11.0), _in(0.8),
            f"{campaign['client']}  •  {campaign['date']}  •  {campaign['producer']}\n"
            f"Master: {campaign['duration_seconds']}s  •  {campaign['aspect_ratio']} @ {campaign['fps']}fps",
            font_pt=14, color=_MUTED_LIGHT, align="ctr",
        ),
    ]
    slides_xml.append(_wrap_slide("".join(s1_shapes)))

    # ── Slide 2: Objectives & 3-Tier Hooks
    sp = 2
    obj_text = "\n".join(f"•  {o}" for o in data["objectives"]) or "•  Triển khai chiến dịch truyền thông đồng bộ"
    s2_shapes = [
        _ooxml_textbox(sp, "ObjTitle", _in(0.6), _in(0.35), _in(12.1), _in(0.6),
                       "MỤC TIÊU CHIẾN DỊCH", font_pt=26, bold=True, color=_ACCENT_GOLD),
        _ooxml_textbox(sp + 1, "ObjList", _in(0.6), _in(1.05), _in(12.1), _in(2.0),
                       obj_text, font_pt=16, color=_WHITE),
        _ooxml_textbox(sp + 2, "HookTitle", _in(0.6), _in(3.25), _in(12.1), _in(0.6),
                       "HOOK 3 TẦNG (PAIN / DESIRE / CONTRARIAN)", font_pt=22, bold=True, color=_ACCENT_GOLD),
    ]
    sp += 3
    card_w, gap = 3.81, 0.35
    for idx, hook in enumerate(data["hooks"][:3]):
        x = 0.6 + idx * (card_w + gap)
        y = 3.95
        hc = _HOOK_COLORS[idx % len(_HOOK_COLORS)]
        s2_shapes.append(_ooxml_rect(sp, f"HookCard{idx}", _in(x), _in(y), _in(card_w), _in(3.0),
                                     fill_hex=_CARD_BG, border_hex=hc, border_emu=25400, rounded=True))
        s2_shapes.append(_ooxml_textbox(sp + 1, f"HookLabel{idx}", _in(x + 0.18), _in(y + 0.16), _in(card_w - 0.36), _in(0.5),
                                        hook["label"], font_pt=13, bold=True, color=hc))
        s2_shapes.append(_ooxml_textbox(sp + 2, f"HookText{idx}", _in(x + 0.18), _in(y + 0.72), _in(card_w - 0.36), _in(1.15),
                                        hook["hook"], font_pt=13, color=_WHITE))
        s2_shapes.append(_ooxml_textbox(sp + 3, f"HookInsight{idx}", _in(x + 0.18), _in(y + 2.0), _in(card_w - 0.36), _in(0.85),
                                        hook["insight"], font_pt=11, color=_MUTED_LIGHT))
        sp += 4
    slides_xml.append(_wrap_slide("".join(s2_shapes)))

    # ── Slide 3+: Storyboard Table
    sb_pages = _chunked(data["storyboard"], 5)
    for page_idx, sb_chunk in enumerate(sb_pages):
        suffix = "" if page_idx == 0 else f" (tiếp {page_idx + 1}/{len(sb_pages)})"
        rows_data: list[dict[str, Any]] = [{
            "cells": ["Cảnh", "Thời gian", "Hình ảnh & Góc máy", "Lời thoại & Micro-SFX"],
            "aligns": ["ctr", "ctr", "ctr", "ctr"],
            "fill": _ACCENT_BLUE,
            "color": _WHITE,
            "bold": True,
            "font_pt": 12,
        }]
        for ri, sc in enumerate(sb_chunk, 1):
            rows_data.append({
                "cells": [sc["scene"], sc["time"], sc["visual"], sc["audio"]],
                "aligns": ["ctr", "ctr", "l", "l"],
                "fill": _LIGHT_ROW if ri % 2 == 1 else _WHITE,
                "color": _TEXT_DARK,
                "bold": False,
                "font_pt": 11,
            })
        sb_shapes = [
            _ooxml_textbox(2, "SBTitle", _in(0.6), _in(0.3), _in(12.1), _in(0.6),
                           f"STORYBOARD PHÂN CẢNH TVC / PHIM{suffix}", font_pt=26, bold=True, color=_ACCENT_GOLD),
            _ooxml_ppt_table(3, "SBTable", _in(0.6), _in(1.05), _in(12.133), _in(5.9),
                             [_in(0.9), _in(1.5), _in(4.9), _in(4.833)], rows_data),
        ]
        slides_xml.append(_wrap_slide("".join(sb_shapes)))

    # ── Slide 4+: KPI Cards
    kpi_pages = _chunked(data["kpi"], 6)
    for page_idx, kpi_chunk in enumerate(kpi_pages):
        suffix = "" if page_idx == 0 else f" (tiếp {page_idx + 1}/{len(kpi_pages)})"
        kpi_shapes = [
            _ooxml_textbox(2, "KPITitle", _in(0.6), _in(0.3), _in(12.1), _in(0.6),
                           f"KPI DỰ KIẾN CHIẾN DỊCH{suffix}", font_pt=26, bold=True, color=_ACCENT_GOLD),
        ]
        sp = 3
        k_w, k_gap = 3.81, 0.35
        for idx, kpi in enumerate(kpi_chunk):
            col = idx % 3
            row = idx // 3
            x = 0.6 + col * (k_w + k_gap)
            y = 1.25 + row * 2.85
            kpi_shapes.append(_ooxml_rect(sp, f"KPICard{idx}", _in(x), _in(y), _in(k_w), _in(2.45),
                                          fill_hex=_CARD_BG, border_hex=_ACCENT_BLUE, border_emu=19050, rounded=True))
            kpi_shapes.append(_ooxml_textbox(sp + 1, f"KPIMetric{idx}", _in(x + 0.2), _in(y + 0.2), _in(k_w - 0.4), _in(0.5),
                                             kpi["metric"], font_pt=14, bold=True, color=_ACCENT_GOLD, align="ctr"))
            kpi_shapes.append(_ooxml_textbox(sp + 2, f"KPITarget{idx}", _in(x + 0.2), _in(y + 0.8), _in(k_w - 0.4), _in(0.85),
                                             kpi["target"], font_pt=26, bold=True, color=_WHITE, align="ctr"))
            kpi_shapes.append(_ooxml_textbox(sp + 3, f"KPIChannel{idx}", _in(x + 0.2), _in(y + 1.75), _in(k_w - 0.4), _in(0.45),
                                             kpi["channel"], font_pt=12, color=_MUTED_LIGHT, align="ctr"))
            sp += 4
        slides_xml.append(_wrap_slide("".join(kpi_shapes)))

    slide_count = len(slides_xml)
    overrides = "\n".join(
        f'  <Override PartName="/ppt/slides/slide{i}.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
        for i in range(1, slide_count + 1)
    )
    content_types = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>
  <Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>
  <Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>
  <Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>
  <Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>
{overrides}
</Types>"""

    root_rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>
</Relationships>"""

    slide_ids = "\n".join(f'    <p:sldId id="{255 + i}" r:id="rId{i + 1}"/>' for i in range(1, slide_count + 1))
    presentation_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
                xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
                xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" saveSubsetFonts="1">
  <p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>
  <p:sldIdLst>
{slide_ids}
  </p:sldIdLst>
  <p:sldSz cx="{_SLIDE_W}" cy="{_SLIDE_H}"/>
  <p:notesSz cx="{_SLIDE_H}" cy="{_SLIDE_W}"/>
</p:presentation>"""

    pres_rels_items = [
        '  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>'
    ] + [
        f'  <Relationship Id="rId{i + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide{i}.xml"/>'
        for i in range(1, slide_count + 1)
    ]
    pres_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
        + "\n".join(pres_rels_items)
        + "\n</Relationships>"
    )

    theme_xml = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="StudioV7">
  <a:themeElements>
    <a:clrScheme name="StudioV7">
      <a:dk1><a:srgbClr val="{_DARK_BG}"/></a:dk1><a:lt1><a:srgbClr val="{_WHITE}"/></a:lt1>
      <a:dk2><a:srgbClr val="{_TEXT_DARK}"/></a:dk2><a:lt2><a:srgbClr val="{_LIGHT_ROW}"/></a:lt2>
      <a:accent1><a:srgbClr val="{_ACCENT_BLUE}"/></a:accent1><a:accent2><a:srgbClr val="{_ACCENT_GOLD}"/></a:accent2>
      <a:accent3><a:srgbClr val="E74C3C"/></a:accent3><a:accent4><a:srgbClr val="27AE60"/></a:accent4>
      <a:accent5><a:srgbClr val="8E44AD"/></a:accent5><a:accent6><a:srgbClr val="F39C12"/></a:accent6>
      <a:hlink><a:srgbClr val="{_ACCENT_BLUE}"/></a:hlink><a:folHlink><a:srgbClr val="{_MUTED_LIGHT}"/></a:folHlink>
    </a:clrScheme>
    <a:fontScheme name="StudioV7">
      <a:majorFont><a:latin typeface="{_FONT_FAMILY}"/><a:ea typeface=""/><a:cs typeface="{_FONT_FAMILY}"/></a:majorFont>
      <a:minorFont><a:latin typeface="{_FONT_FAMILY}"/><a:ea typeface=""/><a:cs typeface="{_FONT_FAMILY}"/></a:minorFont>
    </a:fontScheme>
    <a:fmtScheme name="StudioV7">
      <a:fillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:fillStyleLst>
      <a:lnStyleLst><a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln><a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln><a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln></a:lnStyleLst>
      <a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle></a:effectStyleLst>
      <a:bgFillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:bgFillStyleLst>
    </a:fmtScheme>
  </a:themeElements>
</a:theme>"""

    slide_master = f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sldMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
             xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
             xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
  <p:cSld>
    <p:bg><p:bgPr><a:solidFill><a:srgbClr val="{_DARK_BG}"/></a:solidFill><a:effectLst/></p:bgPr></p:bg>
    <p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/></p:spTree>
  </p:cSld>
  <p:clrMap bg1="dk1" tx1="lt1" bg2="dk2" tx2="lt2" accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" hlink="hlink" folHlink="folHlink"/>
  <p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst>
  <p:txStyles><p:titleStyle/><p:bodyStyle/><p:otherStyle/></p:txStyles>
</p:sldMaster>"""

    slide_layout = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
             xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
             xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" type="blank" preserve="1">
  <p:cSld name="Blank"><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/></p:spTree></p:cSld>
  <p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>
</p:sldLayout>"""

    core_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/">'
        f'<dc:title>{_xml_escape(campaign["title"])}</dc:title>'
        f'<dc:creator>{_xml_escape(campaign["producer"])}</dc:creator>'
        "</cp:coreProperties>"
    )

    slide_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
        "</Relationships>"
    )

    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("docProps/core.xml", core_xml)
        zf.writestr("ppt/presentation.xml", presentation_xml)
        zf.writestr("ppt/_rels/presentation.xml.rels", pres_rels)
        zf.writestr("ppt/theme/theme1.xml", theme_xml)
        zf.writestr("ppt/slideMasters/slideMaster1.xml", slide_master)
        zf.writestr(
            "ppt/slideMasters/_rels/slideMaster1.xml.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/>'
            "</Relationships>",
        )
        zf.writestr("ppt/slideLayouts/slideLayout1.xml", slide_layout)
        zf.writestr(
            "ppt/slideLayouts/_rels/slideLayout1.xml.rels",
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="../slideMasters/slideMaster1.xml"/>'
            "</Relationships>",
        )
        for i, sxml in enumerate(slides_xml, 1):
            zf.writestr(f"ppt/slides/slide{i}.xml", sxml)
            zf.writestr(f"ppt/slides/_rels/slide{i}.xml.rels", slide_rels_xml)

    return out_path


# ============================================================================
#  PUBLIC API & VERIFICATION
# ============================================================================
def build_pptx(spec: dict[str, Any] | None = None, out_path: str | None = None,
               *, force_ooxml: bool = False) -> str:
    """Build the .pptx file using python-pptx (if available) or pure OOXML fallback."""
    data = _normalize_spec(spec)
    if out_path is None:
        out_path = os.path.join(tempfile.gettempdir(), "studio_v7_campaign_storyboard.pptx")
    if _HAS_PYTHON_PPTX and not force_ooxml:
        return _build_with_python_pptx(data, out_path)
    return _build_fallback(data, out_path)


def _verify_pptx_zip(path: str) -> tuple[int, int]:
    """Validate zip structure, XML well-formedness, and slide content."""
    assert os.path.isfile(path), f"Output file not found: {path}"
    assert zipfile.is_zipfile(path), f"Not a valid ZIP archive: {path}"
    with zipfile.ZipFile(path, "r") as zf:
        names = zf.namelist()
        assert "[Content_Types].xml" in names, "Missing [Content_Types].xml"
        assert "ppt/presentation.xml" in names, "Missing ppt/presentation.xml"
        slide_files = sorted(n for n in names if n.startswith("ppt/slides/slide") and n.endswith(".xml"))
        assert len(slide_files) >= 4, f"Expected >= 4 slides, found {len(slide_files)}"
        for name in names:
            if name.endswith(".xml") or name.endswith(".rels"):
                ET.fromstring(zf.read(name))
        all_slide_text = "".join(zf.read(sf).decode("utf-8") for sf in slide_files)
        for expected in ("MỤC TIÊU", "HOOK 3 TẦNG", "STORYBOARD", "KPI"):
            assert expected in all_slide_text, f"Missing expected Vietnamese slide content '{expected}' in {path}"
    return len(slide_files), os.path.getsize(path)


def _self_test() -> bool:
    """Run self-test validating both active engine and pure-OOXML fallback."""
    with tempfile.TemporaryDirectory(prefix="pptx_selftest_") as tmp:
        try:
            primary_out = os.path.join(tmp, "selftest_primary.pptx")
            build_pptx(spec=None, out_path=primary_out, force_ooxml=False)
            p_slides, p_size = _verify_pptx_zip(primary_out)

            fallback_out = os.path.join(tmp, "selftest_ooxml_fallback.pptx")
            build_pptx(spec=None, out_path=fallback_out, force_ooxml=True)
            f_slides, f_size = _verify_pptx_zip(fallback_out)

            engine = "python-pptx + pure-OOXML" if _HAS_PYTHON_PPTX else "pure-OOXML"
            print(
                f"[PPTX] Engine: {engine} | Primary: {p_slides} slides ({p_size:,} bytes) | "
                f"Fallback OOXML: {f_slides} slides ({f_size:,} bytes)"
            )
            print("SELF_TEST_OK")
            return True
        except Exception as exc:
            print(f"SELF_TEST_FAIL: {exc}", file=sys.stderr)
            return False


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Studio V7 — Sinh file PowerPoint .pptx Cover + Hook 3 Tầng + Storyboard + KPI"
    )
    parser.add_argument("--spec-json", type=str, default=None,
                        help="Đường dẫn file JSON chứa thông số chiến dịch (mặc định: dùng demo spec)")
    parser.add_argument("--out-pptx", type=str, default=None,
                        help="Đường dẫn file .pptx đầu ra")
    parser.add_argument("--self-test", action="store_true",
                        help="Chạy kiểm thử tự động, in SELF_TEST_OK nếu thành công")
    args = parser.parse_args()

    if args.self_test:
        sys.exit(0 if _self_test() else 1)

    spec = None
    if args.spec_json:
        with open(args.spec_json, "r", encoding="utf-8") as f:
            spec = json.load(f)

    result = build_pptx(spec=spec, out_path=args.out_pptx)
    print(f"OK — Đã tạo: {result}")


if __name__ == "__main__":
    main()
